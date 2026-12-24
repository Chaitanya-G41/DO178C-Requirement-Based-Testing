# Agent 1 in one minute

Approved EARS: `data/requirements/records/`. Drafts: `data/requirements/ap_math_drafts/`. Validation code: `ears_validator.py`. Workflow: `core.py`, commands: `cli.py`.

On the GPU server, start the private service using `deployment/serve_private.sh`, then:

`python -m tools.benchmark_agent1 --run-id qwen-baseline-01 --requirement REQ-APMATH-018`

Omit `--requirement` to generate for every approved requirement. Default model is `qwen3:14b`, endpoint `127.0.0.1:11435`. Exact local model digest is required. Run `python -m tools.map_sources` after transferring the bundle; it verifies relocated source bytes without changing evidence IDs or approved requirement revisions. A run records inputs, evidence, model inventory, prompts, all responses/failures and timings. Nothing is automatically approved. Adjust `--num-ctx`, `--num-predict`, `--timeout` and `--keep-alive` in a new run when benchmarking; request settings are retained in raw response metadata.

Inspect `outputs/agent1/runs/RUN/candidates/`. Use `python agent1.py review-test RUN TEST correct approved --reviewer NAME --rationale REASON` only after reviewing a ready case. Blocked or incomplete cases cannot be approved. `python agent1.py export RUN` exports current, ready, approved tests. A later rejection/edit or requirement change removes them from the next export. The current authored AP_Math run remains pending test review.

To resolve blockers, edit a copy of the candidate JSON and import it with `python agent1.py revise-test RUN REVISED.json --editor NAME --rationale REASON`. Original candidate/edit history is retained and approval resets to pending. `python -m tools.summarize_agent1 outputs/agent1/runs/RUN` reports attempts and human outcomes.
