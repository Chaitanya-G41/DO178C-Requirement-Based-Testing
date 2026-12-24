"""Replayable host execution. Harness commands come from reviewed local config."""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import time
from copy import deepcopy
from pathlib import Path

from agent1.core import Agent1Error, atomic_json, content_revision, load_json, now, parse_json, resolve_evidence_source, validate_evidence, validate_schema


class Agent2Error(ValueError):
    pass


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}", value):
        raise Agent2Error("Use an alphanumeric run or artifact ID with underscores/hyphens")
    return value


def local(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise Agent2Error(f"Path escapes store: {value}")
    return path


def command(argv, cwd, log, timeout=120, env=None):
    started = time.monotonic()
    record = {"argv": [str(x) for x in argv], "cwd": str(cwd), "timestamp": now()}
    try:
        result = subprocess.run(record["argv"], cwd=cwd, env=env, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=timeout)
        record.update(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr)
    except subprocess.TimeoutExpired as error:
        record.update(returncode=None, stdout=str(error.stdout or ""), stderr=str(error.stderr or ""), error="timeout")
    except OSError as error:
        record.update(returncode=None, stdout="", stderr=str(error), error="launch_failed")
    record["seconds"] = time.monotonic() - started
    atomic_json(log, record)
    return record


def checked(argv, cwd, log, timeout=120, env=None):
    result = command(argv, cwd, log, timeout, env)
    if result["returncode"] != 0:
        raise Agent2Error(f"Command failed; inspect {log}: {result['stderr'][-1200:]}")
    return result["stdout"]


def tools(bin_dir=None):
    if bin_dir:
        bin_dir = Path(bin_dir).resolve()
    result = {}
    for name in ("clang++", "llvm-profdata", "llvm-cov"):
        path = shutil.which(name, path=str(bin_dir)) if bin_dir else shutil.which(name)
        if not path:
            raise Agent2Error(f"Missing {name}; supply --llvm-bin or add matching LLVM tools to PATH")
        result[name] = str(Path(path).resolve())
    return result


def doctor(bin_dir=None):
    found = {}
    for name in ("clang++", "llvm-profdata", "llvm-cov", "gnatmake", "ollama"):
        path = shutil.which(name, path=str(bin_dir)) if bin_dir and name.startswith(("clang", "llvm")) else shutil.which(name)
        found[name] = path
    return {"tools": found, "llvm_available": all(found[x] for x in ("clang++", "llvm-profdata", "llvm-cov")),
            "note": "Tool presence is not a build or GPU inference result."}


def finite_number(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def compare(actual, expected, policy):
    """Typed comparisons; never execute natural-language predicates or Python eval."""
    if "fields" in policy and not (isinstance(actual, dict) and isinstance(expected, dict)):
        return False
    if "elements" in policy and not (isinstance(actual, list) and isinstance(expected, list)):
        return False
    if isinstance(actual, dict) or isinstance(expected, dict):
        fields = policy.get("fields")
        return (isinstance(actual, dict) and isinstance(expected, dict) and actual.keys() == expected.keys()
                and (fields is None or fields.keys() == expected.keys())
                and all(compare(actual[key], expected[key], fields[key] if fields is not None else policy) for key in actual))
    if isinstance(actual, list) or isinstance(expected, list):
        elements = policy.get("elements")
        return (isinstance(actual, list) and isinstance(expected, list) and len(actual) == len(expected)
                and (elements is None or len(elements) == len(expected))
                and all(compare(a, e, elements[i] if elements is not None else policy) for i, (a, e) in enumerate(zip(actual, expected))))
    kind = policy.get("kind", "exact")
    numeric = finite_number
    if kind == "exact":
        if (isinstance(actual, float) and not math.isfinite(actual)) or (isinstance(expected, float) and not math.isfinite(expected)):
            return False
        return type(actual) is type(expected) and actual == expected
    if not numeric(actual) or not numeric(expected):
        return False
    absolute, relative = policy.get("absolute", 0), policy.get("relative", 0)
    if not numeric(absolute) or not numeric(relative) or absolute < 0 or relative < 0:
        raise Agent2Error("Comparison tolerances must be finite and non-negative")
    if kind == "approx":
        return math.isclose(actual, expected, abs_tol=absolute, rel_tol=relative)
    if kind == "upper_bound":
        return actual <= expected + absolute
    raise Agent2Error(f"Unsupported comparator {kind}")


def verify_case(store, test):
    validate_schema(test, "test-case-v1.schema.json")
    identifier(test["test_id"])
    for field in ("test_inputs", "expected_outputs"):
        names = [item["name"] for item in test[field]]
        if len(names) != len(set(names)):
            raise Agent2Error(f"Duplicate names in {field}")
    if (test["review_status"] != "approved" or test["execution_readiness"] != "ready"
            or test["missing_information"] or test["assumptions"]):
        raise Agent2Error("Test is not approved and executable")
    req = load_json(store / "data/requirements/records" / f"{test['requirement_id']}.json")
    validate_schema(req, "requirement-v1.schema.json")
    if req["revision"] != content_revision(req) or req["revision"] != test["requirement_revision"] or req["review_status"] != "approved":
        raise Agent2Error("Requirement has changed or is not approved")
    if not set(test["evidence_ids"]) <= set(req["evidence_ids"]):
        raise Agent2Error("Test evidence is not linked to its requirement")
    for eid in test["evidence_ids"]:
        ev = load_json(store / "data/evidence" / f"{eid}.json")
        validate_evidence(ev)
        resolve_evidence_source(store, ev)
    if any(x["value"] is None for x in test["expected_outputs"]):
        raise Agent2Error("Expected output is unresolved")
    return req


def bind_case(test, config):
    """Validate the supported stateless ABI before building or launching a harness."""
    if test["initial_state"] is not None or test["expected_state_transitions"]:
        raise Agent2Error("Stateful tests need an explicit state setup/observation adapter; stateless execution is unsupported")
    binding = config["bindings"].get(test["requirement_id"])
    if not binding or not binding["entry"].strip():
        raise Agent2Error("No reviewed harness binding for this requirement")
    values = {x["name"]: x["value"] for x in test["test_inputs"]}
    if len(values) != len(test["test_inputs"]) or set(values) != set(binding["inputs"]):
        raise Agent2Error("Test inputs must match the binding exactly; no extra or missing input names")
    contracts = binding.get("input_contracts")
    if contracts is not None:
        if set(contracts) != set(values):
            raise Agent2Error("Typed input contracts must cover every bound input")
        for name, value in values.items():
            contract = contracts[name]
            kind, dtype = contract["kind"], contract["numeric_type"]
            if kind == "vector":
                if not isinstance(value, list) or len(value) != contract.get("length"):
                    raise Agent2Error(f"Input {name} has the wrong vector dimension")
                items = value
            else:
                if isinstance(value, list) or "length" in contract:
                    raise Agent2Error(f"Input {name} requires a scalar contract")
                items = [value]
            if (kind == "boolean") != (dtype == "boolean"):
                raise Agent2Error(f"Input {name} has an inconsistent Boolean contract")
            for item in items:
                if dtype == "boolean":
                    valid = type(item) is bool
                elif dtype == "int32":
                    valid = type(item) is int and -(2**31) <= item < 2**31
                else:
                    valid = type(item) in (int, float) and finite_number(item)
                    if valid and dtype == "float32":
                        try:
                            valid = math.isfinite(struct.unpack("f", struct.pack("f", item))[0])
                        except (OverflowError, struct.error):
                            valid = False
                if not valid:
                    raise Agent2Error(f"Input {name} is incompatible with {dtype}")
    args = []
    for field in binding["inputs"]:
        value = values[field]
        flattened = value if isinstance(value, list) else [value]
        if not flattened:
            raise Agent2Error("Empty input vectors require a dedicated adapter")
        for item in flattened:
            if isinstance(item, bool):
                args.append(str(int(item)))
            elif finite_number(item):
                args.append(str(item))
            else:
                raise Agent2Error("Harness inputs must be concrete finite scalars/vectors")
    for expected in test["expected_outputs"]:
        policy = binding["comparators"].get(expected["name"])
        if expected["value"] is None or not policy or not compare(expected["value"], expected["value"], policy):
            raise Agent2Error("Expected output is incompatible with the configured comparator")
    return binding, args


def verify_artifacts(run):
    """Verify a saved run's file inventory, not its authenticity or certification."""
    run = run.resolve()
    inventory = load_json(run / "artifacts.json")
    if not isinstance(inventory, dict) or not isinstance(inventory.get("files"), dict) or not all(
            isinstance(name, str) and isinstance(sha, str) and re.fullmatch(r"[0-9a-f]{64}", sha)
            for name, sha in inventory["files"].items()):
        raise Agent2Error("Malformed artifact inventory")
    problems = []
    for name, expected in inventory["files"].items():
        try:
            path = local(run, name)
            if digest(path) != expected:
                problems.append({"path": name, "reason": "digest mismatch"})
        except (OSError, ValueError) as error:
            problems.append({"path": name, "reason": str(error)})
    required = {"manifest.json"}
    if not required <= set(inventory["files"]):
        problems.append({"reason": "Inventory does not contain a manifest"})
    actual = {p.relative_to(run).as_posix() for p in run.rglob("*") if p.is_file() and p.name != "artifacts.json"}
    unexpected = sorted(actual - set(inventory["files"]))
    problems.extend({"path": name, "reason": "untracked artifact"} for name in unexpected)
    return {"status": "verified" if not problems else "invalid", "checked_files": len(inventory["files"]),
            "problems": problems, "scope": "Saved-byte consistency only; not a signed attestation or a new execution"}


def coverage(binary, profiles, run, llvm, sources):
    if not profiles:
        raise Agent2Error("No LLVM raw profiles; instrumentation was not effective")
    prof = run / "merged.profdata"
    checked([llvm["llvm-profdata"], "merge", "-sparse", *profiles, "-o", prof], run, run / "merge.json")
    args = [str(binary), f"-instr-profile={prof}", *map(str, sources)]
    raw = checked([llvm["llvm-cov"], "export", *args], run, run / "coverage-export-command.json")
    report = json.loads(raw)
    atomic_json(run / "coverage.json", report)
    # llvm-cov export can emit the whole binary even with positional sources.
    # Keep that raw report, but derive measurement scope by exact physical paths.
    selected = {Path(p).resolve() for p in sources}
    scoped = deepcopy(report)
    found = set()
    for group in scoped.get("data", []):
        group["files"] = [f for f in group.get("files", []) if Path(f["filename"]).resolve() in selected]
        found.update(Path(f["filename"]).resolve() for f in group["files"])
        group["functions"] = [f for f in group.get("functions", []) if any(Path(p).resolve() in selected for p in f.get("filenames", []))]
        group.pop("totals", None)  # Raw binary totals are not totals for this subset.
    if found != selected:
        raise Agent2Error(f"Requested coverage sources absent from LLVM mapping: {sorted(str(p) for p in selected-found)}")
    scoped["measurement_scope"] = [str(p) for p in sorted(selected)]
    atomic_json(run / "coverage-scoped.json", scoped)
    text = checked([llvm["llvm-cov"], "show", *args, "--show-mcdc", "--show-branches=count"], run, run / "coverage-show-command.json")
    (run / "coverage.txt").write_text(text, encoding="utf-8")
    checked([llvm["llvm-cov"], "report", *args, "--show-mcdc-summary"], run, run / "coverage-summary-command.json")
    return scoped


def trace_report(tests, results, report):
    """Preserve LLVM format, map source conditions; do not invent independence pairs."""
    links = [{"requirement_id": t["requirement_id"], "requirement_revision": t["requirement_revision"],
              "test_id": t["test_id"], "result": next((r["status"] for r in results if r["test_id"] == t["test_id"]), "not_run")}
             for t in tests]
    gaps, conditions = [], []
    for group in (report or {}).get("data", []):
        for file in group.get("files", []):
            source = file["filename"]
            sha = digest(source) if Path(source).is_file() else "unavailable"
            lines = file.get("summary", {}).get("lines", {})
            if lines.get("count", 0) > lines.get("covered", 0):
                gaps.append({"source": source, "status": "gap", "explanation": f"{lines['count']-lines['covered']} selected source lines were not covered; inspect the scoped report and coverage.txt."})
            for branch in file.get("branches", []):
                cid = "COND-" + hashlib.sha256(f"{sha}:{branch[:4]}".encode()).hexdigest()[:16]
                conditions.append({"condition_id": cid, "source": source, "span": branch[:4], "raw_branch": branch})
                missing_outcome = len(branch) >= 6 and (branch[4] == 0 or branch[5] == 0)
                gaps.append({"decision_id": None, "condition_id": cid, "source": source, "span": branch[:4],
                             "linked_requirement": None, "observed_test_ids": [], "missing_independence_pair": None,
                             "status": "gap" if missing_outcome else "unverified",
                             "explanation": ("At least one branch outcome was not observed. " if missing_outcome else "") + "Branch-to-requirement mapping is unreviewed. Raw true/false counts are retained; a branch entry alone does not define an additional MC/DC obligation."})
    for r in results:
        if r["status"] != "passed":
            gaps.append({"test_id": r["test_id"], "linked_requirement": r["requirement_id"],
                         "status": r["status"], "explanation": r.get("reason", "Observed output did not match the approved oracle")})
    by_req = {}
    for link in links:
        by_req.setdefault(link["requirement_id"], []).append(link["test_id"])
    return {"requirement_to_tests": by_req, "test_to_requirement": {x["test_id"]: x["requirement_id"] for x in links},
            "links": links, "conditions": conditions, "gaps": gaps,
            "coverage_interpretation": "LLVM raw metrics retained. Branch counts do not establish MC/DC independence pairs."}


def execute(store, suite_path, config_path, run_id, bin_dir=None):
    store = store.resolve()
    run = store / "outputs/agent2/runs" / identifier(run_id)
    if run.exists():
        raise Agent2Error("Run exists; use a new run ID")
    suite, config = load_json(suite_path), load_json(config_path)
    validate_schema(suite, "agent2-suite-v1.schema.json")
    validate_schema(config, "module-v1.schema.json")
    tests = suite["tests"]
    if not tests:
        raise Agent2Error("Empty test export; review executable Agent 1 cases first")
    for test in tests:
        validate_schema(test, "test-case-v1.schema.json")
        identifier(test["test_id"])
    if len({t["test_id"] for t in tests}) != len(tests):
        raise Agent2Error("Duplicate test IDs")
    llvm = tools(bin_dir)
    run.mkdir(parents=True)
    manifest = {"schema_version": "1.0.0", "run_id": run_id, "started": now(), "status": "running",
                "module": config["module"],
                "suite_sha256": digest(suite_path), "config_sha256": digest(config_path), "sources": {}, "tools": {}}
    project = Path(__file__).resolve().parents[1]
    manifest["implementation_hashes"] = {name: digest(project / name) for name in ("agent2/core.py", "agent2/mcdc.py", "agent2/report.py", "agent2/cli.py", "agent1/core.py")}
    manifest["schema_hashes"] = {p.name: digest(p) for p in (project / "schemas").glob("*.json")}
    atomic_json(run / "manifest.json", manifest)
    results = []
    try:
        atomic_json(run / "inputs.json", suite)
        atomic_json(run / "config.json", config)
        for name, executable in llvm.items():
            manifest["tools"][name] = checked([executable, "--version"], store, run / f"{name}-version.json")
        matches = [re.search(r"version (\d+\.\d+(?:\.\d+)?)", v) for v in manifest["tools"].values()]
        if any(match is None for match in matches):
            raise Agent2Error("Could not identify every LLVM tool version")
        versions = [match.group(1) for match in matches]
        if len(set(versions)) != 1:
            raise Agent2Error(f"LLVM tool versions differ: {versions}")
        sources = [local(store, x) for x in config["sources"]]
        tracked = {local(store, name): sha for name, sha in config["source_hashes"].items()}
        coverage_sources = [local(store, x) for x in config.get("coverage_sources", config["sources"])]
        if not set(coverage_sources) <= set(tracked):
            raise Agent2Error("Every coverage source must have a reviewed hash")
        manifest["coverage_sources"] = [str(p) for p in coverage_sources]
        if not set(sources) <= set(tracked):
            raise Agent2Error("Every compilation source must have a reviewed hash")
        for source, expected in tracked.items():
            sha = digest(source)
            if expected != sha:
                raise Agent2Error(f"Source hash absent or changed: {source}; review/update module config")
            manifest["sources"][str(source)] = sha
        from .mcdc import project_span
        for mapping in config.get("source_mappings", []):
            generated = local(store, mapping["generated_source"])
            original = local(store, mapping["original_source"])
            if generated not in tracked or original not in tracked:
                raise Agent2Error("Generated and original source projections must both have reviewed hashes")
            if mapping["generated_last"] < mapping["generated_first"]:
                raise Agent2Error("Invalid source projection range")
            project_span(str(generated), [mapping["generated_first"], 1, mapping["generated_last"], 1], config, store)
        if config["review_status"] != "approved" or not config.get("reviewer", "").strip() or not config.get("review_rationale", "").strip():
            raise Agent2Error("Harness bindings and comparator policies require reviewer and rationale")
        prepared = {}
        for test in tests:
            try:
                requirement = verify_case(store, test)
                binding, args = bind_case(test, config)
                prepared[test["test_id"]] = (requirement, binding, args)
            except (Agent2Error, Agent1Error, OSError, ValueError, KeyError) as error:
                results.append({"test_id": test["test_id"], "requirement_id": test["requirement_id"],
                                "status": "blocked", "reason": str(error)})
        atomic_json(run / "preflight.json", {"ready_test_ids": list(prepared), "blocked": results})
        atomic_json(run / "results.json", results)
        if not prepared:
            trace = trace_report(tests, results, None)
            atomic_json(run / "traceability.json", trace)
            manifest.update(status="completed_with_gaps", coverage_status="unavailable", reported_gap_count=len(trace["gaps"]),
                            result_counts={s: sum(r["status"] == s for r in results) for s in ("passed", "failed", "blocked", "error")})
            return manifest
        binary = run / ("harness.exe" if os.name == "nt" else "harness")
        flags = ["-std=c++17", "-O0", "-g", "-fprofile-instr-generate", "-fcoverage-mapping", "-fcoverage-mcdc"]
        include_args = [f"-I{local(store, p)}" for p in config.get("include_dirs", [])]
        if config.get("build_commands"):
            if not config.get("binary"):
                raise Agent2Error("Custom builds require an explicit binary path")
            substitutions = {"{root}": str(store), "{run}": str(run), "{clang++}": llvm["clang++"]}
            def expand(value):
                for key, replacement in substitutions.items():
                    value = value.replace(key, replacement)
                return value
            binary = local(store, expand(config["binary"]))
            if not binary.is_relative_to(run):
                raise Agent2Error("Custom build binary must be inside the fresh run directory to prevent stale-binary reuse")
            c_compiler = Path(llvm["clang++"]).with_name("clang.exe" if os.name == "nt" else "clang")
            if not c_compiler.is_file():
                raise Agent2Error("Custom native builds also require clang beside clang++")
            env = dict(os.environ, CC=str(c_compiler), CXX=llvm["clang++"],
                       CFLAGS=" ".join(flags[3:]), CXXFLAGS=" ".join(flags), LDFLAGS="-fprofile-instr-generate")
            for index, argv in enumerate(config["build_commands"]):
                checked([expand(x) for x in argv], store, run / f"build-{index}.json", timeout=300, env=env)
        else:
            checked([llvm["clang++"], *flags, *config.get("compiler_flags", []), *include_args, *sources, "-o", binary],
                    store, run / "build.json", timeout=300)
        manifest["binary_sha256"] = digest(binary)
        profiles = []
        for test in tests:
            tid = identifier(test["test_id"])
            if tid not in prepared:
                continue
            result = {"test_id": tid, "requirement_id": test["requirement_id"], "status": "blocked"}
            try:
                # Revalidate immediately before execution as well as before build.
                requirement = verify_case(store, test)
                binding, args = bind_case(test, config)
                if digest(binary) != manifest["binary_sha256"]:
                    raise Agent2Error("Executable changed after build")
                atomic_json(run / "requirements" / f"{requirement['requirement_id']}.json", requirement)
                for eid in test["evidence_ids"]:
                    atomic_json(run / "evidence" / f"{eid}.json", load_json(store / "data/evidence" / f"{eid}.json"))
                case = run / "tests" / tid
                case.mkdir(parents=True)
                profile = case / "execution.profraw"
                env = dict(os.environ, LLVM_PROFILE_FILE=str(profile))
                # Portable Windows toolchains ship runtime DLLs beside clang++.
                env["PATH"] = str(Path(llvm["clang++"]).parent) + os.pathsep + env.get("PATH", "")
                result["status"] = "error"  # From here a malformed harness response is an execution error.
                record = command([binary, binding["entry"], *args], store, case / "process.json", config.get("timeout", 10), env)
                result["seconds"] = record["seconds"]
                if record["returncode"] != 0:
                    result.update(status="error", reason=record.get("error", f"Harness exit {record['returncode']}"))
                else:
                    observed = parse_json(record["stdout"])
                    if not isinstance(observed, dict):
                        raise Agent2Error("Harness response must be a JSON object of named outputs")
                    assertions = []
                    for expected in test["expected_outputs"]:
                        name = expected["name"]
                        policy = binding["comparators"][name]
                        assertions.append({"output": name, "expected": expected["value"], "actual": observed[name],
                                           "policy": policy, "passed": compare(observed[name], expected["value"], policy)})
                    result.update(status="passed" if all(a["passed"] for a in assertions) else "failed", assertions=assertions)
                if profile.is_file() and profile.stat().st_size:
                    # Each test retains its own profile and LLVM export for attribution.
                    coverage(binary, [profile], case, llvm, coverage_sources)
                    if result["status"] in {"passed", "failed"}:
                        profiles.append(profile)
                else:
                    reason = result.get("reason")
                    result.update(status="error", reason=(reason + "; " if reason else "") + "Missing LLVM profile")
            except (Agent2Error, Agent1Error, OSError, ValueError, KeyError) as error:
                result.update(status="blocked" if result["status"] == "blocked" else "error", reason=str(error))
            validate_schema(result, "execution-result-v1.schema.json")
            results.append(result)
            atomic_json(run / "results.json", results)
        report = coverage(binary, profiles, run, llvm, coverage_sources) if profiles else None
        trace = trace_report(tests, results, report)
        if report:
            from .mcdc import analyze, reconcile_trace
            analysis = analyze(report, run, config, tests, store)
            atomic_json(run / "mcdc.json", analysis)
            trace = reconcile_trace(trace, analysis)
        for gap in trace["gaps"]:
            validate_schema(gap, "gap-report-v1.schema.json")
        atomic_json(run / "traceability.json", trace)
        manifest["reported_gap_count"] = len(trace["gaps"])
        manifest["coverage_status"] = "unavailable" if report is None else "gaps_remaining" if trace["gaps"] else "no_reported_gaps"
        manifest["profile_policy"] = "Only passed/failed assertion executions contribute to aggregate coverage; error profiles remain raw diagnostic evidence"
        for source, sha in tracked.items():
            if digest(source) != sha:
                raise Agent2Error(f"Source changed during execution: {source}")
        if digest(binary) != manifest["binary_sha256"]:
            raise Agent2Error("Executable changed during execution")
        manifest.update(status="completed" if all(r["status"] == "passed" for r in results) else "completed_with_gaps",
                        result_counts={s: sum(r["status"] == s for r in results) for s in ("passed", "failed", "blocked", "error")})
    except Exception as error:
        manifest.update(status="failed", error=str(error))
        raise
    finally:
        manifest["finished"] = now()
        atomic_json(run / "manifest.json", manifest)
        from .report import render
        try:
            render(run)
        except (OSError, ValueError, KeyError, TypeError) as error:
            manifest["report_error"] = str(error)
            atomic_json(run / "manifest.json", manifest)
        inventory = {p.relative_to(run).as_posix(): digest(p) for p in run.rglob("*") if p.is_file() and p.name != "artifacts.json"}
        atomic_json(run / "artifacts.json", {"files": inventory, "scope": "Unsigned saved artifact inventory; not certification evidence"})
    return manifest
