#!/usr/bin/env bash
set -euo pipefail
# Run on Linux with ABI-compatible GNAT/GCC and Clang toolchains.
repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd -P)"
slice="$repo/outputs/adapters/ap_math"
out="$repo/outputs/ada/$(date -u +%Y%m%dT%H%M%SZ)"
test -f "$slice/distance_source.inc" || { echo 'Run python -m tools.prepare_apmath_slice first'; exit 2; }
mkdir -p "$out"
clang++ --version > "$out/clang-version.txt"
gnatmake --version > "$out/gnat-version.txt"
clang++ -std=c++17 -c "$slice/bridge.cpp" -I"$slice" -o "$out/bridge.o"
clang++ -std=c++17 "$slice/runner.cpp" "$out/bridge.o" -o "$out/cpp_distance"
cd "$out"
gnatmake -I"$repo/modules/ada" "$repo/modules/ada/ada_distance.adb" -o "$out/ada_distance" -largs "$out/bridge.o" -lstdc++ -lm
python3 "$repo/modules/ada/compare_wrappers.py" "$out/cpp_distance" "$out/ada_distance" "$out/results.json"
