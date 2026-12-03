#!/usr/bin/env bash
set -uo pipefail

mkdir -p /logs/verifier
cd /app

# Copy feature test suite into /app/tests so node IDs resolve cleanly
cp /tests/test_feature_structured_help_export.py /app/tests/test_feature_structured_help_export.py

python3 - <<'PY'
import json
import subprocess
import sys
from pathlib import Path

fail_to_pass = json.loads(Path("/tests/fail_to_pass.json").read_text(encoding="utf-8"))
pass_to_pass = json.loads(Path("/tests/pass_to_pass.json").read_text(encoding="utf-8"))

def run_nodes(nodes: list[str]) -> tuple[int, int]:
    if not nodes:
        return 0, 0
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", *nodes, "-v", "--tb=short"],
        cwd="/app",
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    passed = 0
    for line in proc.stdout.splitlines():
        if " PASSED" in line and "::" in line:
            passed += 1
    return passed, len(nodes)

p2p_passed, p2p_total = run_nodes(pass_to_pass)
f2p_passed, f2p_total = run_nodes(fail_to_pass)

if p2p_total > 0 and p2p_passed < p2p_total:
    reward = 0.0
elif f2p_total == 0:
    reward = 0.0
elif f2p_passed == f2p_total and p2p_passed == p2p_total:
    reward = 1.0
else:
    reward = round(f2p_passed / f2p_total, 4)

Path("/logs/verifier/reward.txt").write_text(f"{reward}\n", encoding="utf-8")
print(f"VERIFIER_SUMMARY p2p={p2p_passed}/{p2p_total} f2p={f2p_passed}/{f2p_total} reward={reward}")
PY
