"""Wrapper equivalence smoke experiment; independent oracle and results retained."""
import json
import math
import subprocess
import sys
from pathlib import Path

results = []
for values, expected in [([0, 0, 3, 4], 5), ([2, -3, 2, -3], 0), ([-3, -4, 0, 0], 5)]:
    row = {"inputs": values, "expected": expected, "scope": "engineering smoke vectors; not approved operational tests"}
    for name, exe in zip(("cpp", "ada"), sys.argv[1:3]):
        p = subprocess.run([exe, "distance", *map(str, values)], capture_output=True, text=True, timeout=10)
        row[name] = {"returncode": p.returncode, "stdout": p.stdout, "stderr": p.stderr}
        row[name]["passed"] = p.returncode == 0 and math.isclose(json.loads(p.stdout)["result"], expected, abs_tol=1e-6, rel_tol=1e-6)
    results.append(row)
Path(sys.argv[3]).write_text(json.dumps(results, indent=2), encoding="utf-8")
sys.exit(0 if all(r[k]["passed"] for r in results for k in ("cpp", "ada")) else 1)
