#!/usr/bin/env bash
# Run the existing ArduPilot segment-intersection unit test with LLVM MC/DC.
# Usage: bash tools/run_ap_math_mcdc.sh data/ardupilot-full
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
source_arg="${1:-}"
if [[ -z "$source_arg" ]]; then
  echo "Usage: bash tools/run_ap_math_mcdc.sh data/ardupilot-full" >&2
  exit 2
fi
full="$(cd "$source_arg" && pwd -P)"
case "$full" in
  "$repo"/*) ;;
  *) echo "Full ArduPilot checkout must be inside this repository" >&2; exit 2 ;;
esac
for tool in clang clang++ llvm-profdata llvm-cov sha256sum; do
  command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 2; }
done
for required in "$full/libraries/AP_HAL" "$full/modules" "$full/libraries/AP_Math/tests/test_segment_intersection.cpp" "$full/waf"; do
  [[ -e "$required" ]] || { echo "Incomplete checkout: $required" >&2; exit 2; }
done

snapshot="$repo/data/ardupilot/libraries/AP_Math"
for rel in vector2.cpp vector2.h tests/test_segment_intersection.cpp; do
  old="$(sha256sum "$snapshot/$rel" | cut -d' ' -f1)"
  new="$(sha256sum "$full/libraries/AP_Math/$rel" | cut -d' ' -f1)"
  [[ "$old" == "$new" ]] || { echo "Source differs from pilot snapshot: $rel" >&2; exit 2; }
done

run="$repo/outputs/coverage/apmath-segment-$(date -u +%Y%m%dT%H%M%SZ)"
[[ ! -e "$run" ]] || { echo "Run already exists: $run" >&2; exit 2; }
mkdir -p "$run"
clang++ --version > "$run/clang-version.txt"
llvm-cov --version > "$run/llvm-cov-version.txt"
git -C "$full" rev-parse HEAD > "$run/ardupilot-commit.txt"
sha256sum "$full/libraries/AP_Math/vector2.cpp" > "$run/vector2.sha256"

export CC=clang CXX=clang++
export CFLAGS="${CFLAGS:-} -fprofile-instr-generate -fcoverage-mapping -fcoverage-mcdc"
export CXXFLAGS="${CXXFLAGS:-} -fprofile-instr-generate -fcoverage-mapping -fcoverage-mcdc"
export LDFLAGS="${LDFLAGS:-} -fprofile-instr-generate"
(
  cd "$full"
  ./waf configure --board=linux --debug 2>&1 | tee "$run/configure.log"
  ./waf --targets tests/test_segment_intersection -v 2>&1 | tee "$run/build.log"
)
binary="$full/build/linux/tests/test_segment_intersection"
[[ -x "$binary" ]] || { echo "Test binary not found: $binary" >&2; exit 1; }

LLVM_PROFILE_FILE="$run/segment.profraw" "$binary" 2>&1 | tee "$run/test.log"
[[ -s "$run/segment.profraw" ]] || { echo "No raw LLVM profile written" >&2; exit 1; }
llvm-profdata merge -sparse "$run/segment.profraw" -o "$run/segment.profdata"
llvm-cov show "$binary" -instr-profile="$run/segment.profdata" \
  --show-mcdc --show-branches=count \
  "$full/libraries/AP_Math/vector2.cpp" > "$run/vector2-mcdc.txt"
llvm-cov report "$binary" -instr-profile="$run/segment.profdata" \
  --show-mcdc-summary "$full/libraries/AP_Math/vector2.cpp" > "$run/vector2-summary.txt"
llvm-cov export "$binary" -instr-profile="$run/segment.profdata" \
  "$full/libraries/AP_Math/vector2.cpp" > "$run/vector2-coverage.json"
sha256sum "$binary" > "$run/test-binary.sha256"
echo "Saved coverage artifacts to $run"
