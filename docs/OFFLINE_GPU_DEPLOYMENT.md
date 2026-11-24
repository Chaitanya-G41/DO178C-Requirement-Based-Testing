# Offline college GPU deployment

This workflow assumes a Windows laptop, an SSH-accessible college login server, and a GPU compute server reached from the login server. Replace example hosts and paths; never commit credentials.

## 1. Inspect the GPU server

On the **college login server**:

```bash
ssh your_gpu_account@gpu-host
```

On the **GPU server**, run the read-only inventory before choosing a model:

```bash
bash deployment/verify_gpu.sh
echo "$SHELL"
df -h .
```

Record OS, architecture, Python, CUDA driver, GPU name/VRAM, Ollama version, storage quota, scheduler rules, and whether long-running user processes are permitted. If the cluster uses Slurm/PBS or a managed Ollama service, use that mechanism instead of starting a background service yourself.

## 2. Prepare the transfer on the internet-connected Windows laptop

From the **Windows laptop project directory**:

```powershell
python -m pip download --dest wheelhouse --requirement requirements.txt
powershell -ExecutionPolicy Bypass -File deployment\package.ps1
Get-FileHash -Algorithm SHA256 dist\do178c-agent01-*.zip
```

Obtain the approved Linux Ollama runtime and chosen official GGUF/Safetensors model on an authorized internet-connected machine. Keep the runtime version, model card, license, original URL, filename, and SHA-256 checksum in the transfer manifest. Do not use `ollama pull` on the offline server.

The package script includes project code, schemas, durable data, SQLite indexes, outputs, tests and deployment material while Git exclusions keep virtual environments, caches, secrets and local model blobs out. Transfer model weights separately because they are large.

## 3. Transfer through the login server

Configure the institution-approved PuTTY/WinSCP SSH tunnel. In WinSCP, upload the ZIP, `.sha256`, wheelhouse, Ollama runtime, model files, licenses and their checksum manifest to a private directory on the **login server**. Then, on the login server:

```bash
scp do178c-agent01-*.zip do178c-agent01-*.zip.sha256 your_gpu_account@gpu-host:~/transfer/
scp -r wheelhouse ollama-package model-package your_gpu_account@gpu-host:~/transfer/
```

## 4. Verify and install without root

On the **GPU server**:

```bash
cd ~/transfer
sha256sum -c do178c-agent01-*.zip.sha256
sha256sum -c model-package/SHA256SUMS
mkdir -p ~/do178c-agent01
unzip do178c-agent01-*.zip -d ~/do178c-agent01
cd ~/do178c-agent01
bash deployment/offline_install.sh
```

Install the approved Ollama binary under a user-owned directory such as `~/.local/bin`; do not modify system packages. Export `OLLAMA_HOST=127.0.0.1:11434`, `OLLAMA_NO_CLOUD=1`, and a private `OLLAMA_MODELS` directory. Bind only to loopback.

For an approved GGUF model, copy `deployment/Modelfile.gguf.example`, set the verified local model path, then run on the **GPU server**:

```bash
ollama create agent1-qwen -f deployment/Modelfile.gguf
ollama show agent1-qwen
ollama run agent1-qwen 'Return only {"offline":true}'
```

Ollama imports an already-quantized GGUF; it does not quantize the file during import. Preserve the source weight checksum and the resulting local model information.

## 5. Acceptance smoke test

On the **GPU server**:

```bash
source .venv/bin/activate
python agent0.py index
python agent0.py query segment_intersection --top-k 1
python agent1.py list-requirements --status approved
python agent1.py generate REQ-ID --evidence data/evidence/EVIDENCE_ID.json --model agent1-qwen --run-id gpu-smoke-001
```

Then perform a human review with `review-test` and run `export`. Confirm raw responses, validated candidates, reviews, evaluation JSON/CSV, and Agent 2 export survive process restart. Do not describe this as a passed GPU benchmark until it has actually run.

## 6. Safe synchronization

Before an incremental laptop-to-GPU upload, compare Git status and checksums on both sides. Transfer into a staging directory, inspect differences, then copy selected files. Do not recursively overwrite a modified working tree.

GPU to login server:

```bash
tar -czf agent1-results-RUN_ID.tgz outputs/agent1/runs/RUN_ID
sha256sum agent1-results-RUN_ID.tgz > agent1-results-RUN_ID.tgz.sha256
scp agent1-results-RUN_ID.tgz* your_login_account@login-host:~/results/
```

Download those files from the login server using WinSCP, verify the checksum on the **Windows laptop**, and extract into a new staging directory. For server-side code changes, create a Git commit or `git format-patch`; inspect and apply it locally instead of overwriting files. GitHub is not required.
