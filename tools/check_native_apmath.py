"""Read-only native AP_Math checkout gate; never fetch, build or approve sources."""
import argparse
import json
import re
import subprocess
from pathlib import Path

from agent1.core import now
from agent2.core import digest, local


def inspect_native(root, checkout, expected_commit=None):
    root = root.resolve()
    checkout = local(root, str(checkout))
    snapshot = root / "data/ardupilot/libraries/AP_Math"
    issues = []
    required = [".git", "waf", "wscript", "libraries/AP_HAL", "modules/gtest",
                "libraries/AP_Math/tests/test_segment_intersection.cpp"]
    for name in required:
        if not (checkout / name).exists():
            issues.append({"code": "missing_dependency", "path": name})
    if not expected_commit or not re.fullmatch(r"[0-9a-f]{40}", expected_commit):
        issues.append({"code": "commit_pin", "reason": "Supply a reviewed full 40-character upstream commit SHA"})

    def git(*args):
        result = subprocess.run(["git", "-C", str(checkout), *args], capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=30)
        if result.returncode:
            raise ValueError(result.stderr.strip())
        return result.stdout.rstrip("\r\n")

    head, submodules = None, []
    if (checkout / ".git").exists():
        try:
            if Path(git("rev-parse", "--show-toplevel")).resolve() != checkout:
                raise ValueError("Checkout is not its own Git root")
            head = git("rev-parse", "HEAD")
            if head != expected_commit:
                issues.append({"code": "commit_mismatch", "actual": head, "expected": expected_commit})
            dirty = git("status", "--porcelain", "--untracked-files=normal")
            if dirty:
                issues.append({"code": "dirty_checkout", "status": dirty})
            submodules = git("submodule", "status", "--recursive").splitlines()
            if not submodules:
                issues.append({"code": "submodules", "reason": "No pinned submodule inventory found"})
            for line in submodules:
                if not line.startswith(" "):
                    issues.append({"code": "submodules", "reason": line})
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            issues.append({"code": "git", "reason": str(error)})
    compared = []
    sources = sorted(p for p in snapshot.rglob("*") if p.is_file() and p.suffix in {".h", ".hpp", ".c", ".cpp"})
    if not sources:
        issues.append({"code": "snapshot", "reason": "No original AP_Math source baseline found"})
    for source in sources:
        relative = source.relative_to(snapshot)
        target = checkout / "libraries/AP_Math" / relative
        original_hash = digest(source)
        actual_hash = digest(target) if target.is_file() else None
        compared.append({"source": relative.as_posix(), "snapshot_sha256": original_hash, "checkout_sha256": actual_hash})
        if actual_hash != original_hash:
            issues.append({"code": "source_mismatch", "path": relative.as_posix(),
                           "reason": "Do not reuse existing requirement/evidence identity against different source bytes"})
    return {"created": now(), "checkout": str(checkout), "expected_commit": expected_commit, "actual_commit": head,
            "status": "preflight_passed" if not issues else "blocked", "issues": issues,
            "compared_sources": compared, "submodules": submodules,
            "scope": "Source/dependency preflight only; no build, execution, requirement approval or coverage claim"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--expected-commit")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = inspect_native(args.root, args.checkout, args.expected_commit)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
        print(json.dumps({"status": result["status"], "issues": len(result["issues"]),
                          "compared_sources": len(result["compared_sources"])}, indent=2))
    else:
        print(json.dumps(result, indent=2))
    if result["status"] != "preflight_passed":
        parser.exit(1)


if __name__ == "__main__":
    main()
