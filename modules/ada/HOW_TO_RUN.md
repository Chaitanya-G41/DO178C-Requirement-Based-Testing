# Ada interoperability experiment

On Linux with GNAT and Clang available:

1. `python -m tools.prepare_apmath_slice`
2. `bash modules/ada/build_and_compare.sh`

Cross-platform alternative: `python -m tools.ada_experiment --llvm-bin LLVM_BIN --gnat-bin GNAT_BIN --run-id NEW_ID`. It preserves compile/link/version logs and separate C++/Ada results. Both routes require the prepared slice.

The Ada package imports the scalar C ABI from the same AP_Math bridge as the C++ runner. No source-language translation is performed. The experiment checks three independently specified distance vectors in both executables; logs/results go under `outputs/ada/`. These are engineering smoke cases, not human-approved Agent 1 tests.

Check ABI/toolchain compatibility before extending types. This script does not measure Ada coverage. LLVM coverage of C++ does not establish coverage of Ada statements; use a verified Ada coverage tool for that scope.
