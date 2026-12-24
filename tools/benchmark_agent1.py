"""Sequential real Ollama generation; immutable run inputs and all attempts retained."""
import argparse
import hashlib
import json
import platform
import subprocess
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from agent1.core import atomic_json, content_revision, generate_candidate, load_json, now, resolve_evidence_source, validate_evidence
from agent1.ollama import OllamaClient
from agent2.core import identifier


def benchmark(store, run_id, model, endpoint, requirement_ids=None, runtime_options=None):
    client = OllamaClient(endpoint, **(runtime_options or {}))
    run = store / "outputs/agent1/runs" / identifier(run_id)
    if run.exists():
        raise ValueError("Use a new run ID; prior attempts must be preserved")
    paths = sorted((store / "data/requirements/records").glob("*.json"))
    requirements = [load_json(p) for p in paths if not requirement_ids or p.stem in requirement_ids]
    if requirement_ids and set(requirement_ids) != {r["requirement_id"] for r in requirements}:
        raise ValueError("Unknown requirement ID")
    if not requirements:
        raise ValueError("No requirements selected")
    for req in requirements:
        if req["review_status"] != "approved" or req["revision"] != content_revision(req):
            raise ValueError(f"Unapproved or stale requirement {req['requirement_id']}")
    # Query the same validated loopback endpoint as generation; no network proxies.
    opener = build_opener(ProxyHandler({}))
    with opener.open(endpoint.rstrip("/") + "/api/tags", timeout=10) as response:
        inventory = json.load(response)
    matches = [m for m in inventory.get("models", []) if m.get("name") == model or m.get("model") == model]
    if not matches or not matches[0].get("digest"):
        raise ValueError("Exact local model and digest must appear in /api/tags")
    manifest = {"run_id": run_id, "started": now(), "model": matches[0], "platform": platform.platform(),
                "method": "real-local-ollama", "status": "running", "attempts": [],
                "prompt_code_sha256": hashlib.sha256((Path(__file__).parents[1] / "agent1/core.py").read_bytes()).hexdigest(),
                "runtime_code_sha256": hashlib.sha256((Path(__file__).parents[1] / "agent1/ollama.py").read_bytes()).hexdigest()}
    run.mkdir(parents=True)
    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=uuid,name,memory.total,memory.used,utilization.gpu", "--format=csv"],
                             capture_output=True, text=True, timeout=15)
        manifest["gpu_inventory"] = gpu.stdout or gpu.stderr
    except (OSError, subprocess.TimeoutExpired) as error:
        manifest["gpu_inventory"] = str(error)
    atomic_json(run / "manifest.json", manifest)
    for req in requirements:
        atomic_json(run / "inputs" / f"{req['requirement_id']}.json", req)
        try:
            evidence = [load_json(store / "data/evidence" / f"{eid}.json") for eid in req["evidence_ids"]]
            for item in evidence:
                validate_evidence(item)
                resolve_evidence_source(store, item)
                atomic_json(run / "evidence" / f"{item['evidence_id']}.json", item)
            test = generate_candidate(store, req, evidence, client, model, run_id)
            manifest["attempts"].append({"requirement_id": req["requirement_id"], "test_id": test["test_id"], "status": "valid_candidate"})
        except Exception as error:
            manifest["attempts"].append({"requirement_id": req["requirement_id"], "status": "failed", "error": str(error)})
        atomic_json(run / "manifest.json", manifest)
    try:
        with opener.open(endpoint.rstrip("/") + "/api/tags", timeout=10) as response:
            final_inventory = json.load(response)
        same = any(m.get("digest") == matches[0]["digest"] and (m.get("name") == model or m.get("model") == model)
                   for m in final_inventory.get("models", []))
        manifest["model_digest_unchanged"] = same
        manifest["status"] = "completed_with_failures" if any(x["status"] == "failed" for x in manifest["attempts"]) else "completed"
        if not same:
            manifest.update(status="failed", error="Model tag/digest changed during the batch")
    except Exception as error:
        manifest.update(status="failed", error=f"Final model identity check failed: {error}")
    manifest["finished"] = now()
    atomic_json(run / "manifest.json", manifest)
    return manifest


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--store", type=Path, default=Path.cwd())
    p.add_argument("--run-id", required=True)
    p.add_argument("--model", default="qwen3:14b")
    p.add_argument("--ollama-url", default="http://127.0.0.1:11435")
    p.add_argument("--requirement", action="append")
    p.add_argument("--num-ctx", type=int, default=4096)
    p.add_argument("--num-predict", type=int, default=1536)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--keep-alive", type=int, default=0, help="Seconds to keep model loaded; record cold/warm runs separately")
    a = p.parse_args()
    try:
        result = benchmark(a.store.resolve(), a.run_id, a.model, a.ollama_url, a.requirement,
                           {"num_ctx": a.num_ctx, "num_predict": a.num_predict, "timeout": a.timeout, "keep_alive": a.keep_alive})
        print(json.dumps(result, indent=2, ensure_ascii=True))
        if result["status"] != "completed":
            p.exit(1)
    except (OSError, ValueError) as error:
        p.exit(1, f"Benchmark: {error}\n")


if __name__ == "__main__":
    main()
