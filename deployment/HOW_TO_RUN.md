# College GPU handoff

Run `bash deployment/verify_gpu.sh`. Set the college-assigned `CUDA_VISIBLE_DEVICES=GPU-...`, `OLLAMA_MODELS` and `AGENT1_GPU_AUTHORIZED=yes` in a private shell, then `bash deployment/serve_private.sh`. It validates that UUID directly, rather than assuming physical GPU index 2. The service listens on loopback port 11435.

Load the chosen model on that service and run `python -m tools.benchmark_agent1 --run-id NEW_ID`. See `agent1/HOW_TO_RUN.md` for one-requirement smoke runs. Record the exact downloaded model license/digest and scheduler allocation. No GPU server credentials or LDRA entitlement are supplied in this repository.

Package with `python -m tools.package_project dist/NEW_BUNDLE.zip --include-artifacts`. Paths inside the ZIP remain repository-relative, including data/. Local Windows toolchains are excluded. After extracting on Linux, install native tools/dependencies (or provide wheelhouse/ for offline_install.sh), then run `python -m tools.map_sources` to verify transferred evidence sources. Do not copy a Windows virtualenv to Linux.

Artifact-inclusive bundles retain recorded object/binary files so their saved inventories can be checked; Windows evidence binaries are not Linux executables. Use server-native toolchains and fresh run IDs for replay. Never reinterpret an old report as a run on the receiving machine.
