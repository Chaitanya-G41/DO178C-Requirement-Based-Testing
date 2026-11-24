#!/usr/bin/env bash
set -euo pipefail
echo "OS:"; uname -a
echo "Architecture:"; uname -m
echo "Python:"; python3 --version
echo "GPU:"; nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader
echo "Ollama:"; ollama --version
curl --fail --silent --show-error http://127.0.0.1:11434/api/tags
