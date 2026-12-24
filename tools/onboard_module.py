"""Create a hash-pinned draft module contract for new software without approvals."""
import argparse
from pathlib import Path

from agent1.core import atomic_json, now
from agent2.core import digest, identifier, local


def onboard(store, name, sources, output):
    identifier(name)
    if output.exists():
        raise ValueError("Output already exists")
    paths = [local(store, source) for source in sources]
    result = {"module": name, "review_status": "draft", "reviewer": "pending", "review_rationale": "Specify dependencies, interfaces, expected outputs and comparison policy",
              "sources": [p.relative_to(store).as_posix() for p in paths],
              "source_hashes": {p.relative_to(store).as_posix(): digest(p) for p in paths}, "bindings": {}}
    atomic_json(output, result)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("name"); p.add_argument("sources", nargs="+"); p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    onboard(Path.cwd().resolve(), a.name, a.sources, a.output)
    print(a.output)
