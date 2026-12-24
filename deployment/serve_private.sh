#!/usr/bin/env bash
set -euo pipefail
: "${CUDA_VISIBLE_DEVICES:?Set the authorized GPU UUID}"
: "${OLLAMA_MODELS:?Set a private model directory}"
[[ "${AGENT1_GPU_AUTHORIZED:-no}" == yes ]] || { echo 'Allocation has not been authorized'; exit 1; }
[[ "$CUDA_VISIBLE_DEVICES" == GPU-* && "$CUDA_VISIBLE_DEVICES" != *','* && "$CUDA_VISIBLE_DEVICES" != *REPLACE* ]] || exit 1
actual="$(nvidia-smi -i "$CUDA_VISIBLE_DEVICES" --query-gpu=uuid --format=csv,noheader)"
[[ "$actual" == "$CUDA_VISIBLE_DEVICES" ]] || { echo 'GPU UUID could not be verified'; exit 1; }
nvidia-smi -i "$actual" --query-gpu=name,memory.free,utilization.gpu --format=csv
python3 - <<'PY'
import socket
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 11435))
PY
export CUDA_VISIBLE_DEVICES OLLAMA_MODELS
export OLLAMA_HOST=127.0.0.1:11435 OLLAMA_NO_CLOUD=1
export OLLAMA_NUM_PARALLEL=1 OLLAMA_MAX_LOADED_MODELS=1 OLLAMA_MAX_QUEUE=1
export OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_FLASH_ATTENTION=1 OLLAMA_KV_CACHE_TYPE=q8_0 OLLAMA_KEEP_ALIVE=0
exec ollama serve
