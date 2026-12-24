import argparse
import json
from pathlib import Path

from .core import Agent2Error, doctor, execute, identifier, verify_artifacts


def main(argv=None):
    parser = argparse.ArgumentParser(description="Agent 2 host execution and LLVM evidence")
    parser.add_argument("--store", type=Path, default=Path.cwd())
    parser.add_argument("--llvm-bin", type=Path)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("doctor")
    p = sub.add_parser("verify", help="Check saved artifact hashes without rerunning or approving")
    p.add_argument("run_id")
    p = sub.add_parser("run")
    p.add_argument("suite", type=Path)
    p.add_argument("--config", required=True, type=Path)
    p.add_argument("--run-id", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "doctor":
            result = doctor(args.llvm_bin)
        elif args.command == "verify":
            result = verify_artifacts(args.store / "outputs/agent2/runs" / identifier(args.run_id))
        else:
            result = execute(args.store, args.suite, args.config, args.run_id, args.llvm_bin)
        print(json.dumps(result, indent=2, ensure_ascii=True))
        if result.get("status") not in (None, "completed", "verified"):
            parser.exit(1)
    except (Agent2Error, OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Agent 2: {error}\n")


if __name__ == "__main__":
    main()
