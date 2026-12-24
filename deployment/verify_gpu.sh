#!/usr/bin/env bash
set -euo pipefail
echo "OS:"; uname -a
echo "Architecture:"; uname -m
echo "Python:"; python3 --version
echo "GPU:"; nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
echo "Ollama:"; if command -v ollama >/dev/null 2>&1; then ollama --version; else echo "not installed yet"; fi
echo "Private API:"; if curl --fail --silent --show-error http://127.0.0.1:11435/api/version; then echo; else echo "not running yet"; fi
