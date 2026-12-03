"""Harbor v0.25.x task packager for Coding Task Factory."""

from __future__ import annotations

import json
import os
from pathlib import Path

from factory.schemas import HarborConfig, TaskSpec


def _write_lf(path: Path, content: str, executable: bool = False) -> None:
    """Write text with Unix LF line endings (required for Docker shell scripts)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n")
    path.write_bytes(normalized.encode("utf-8"))
    if executable:
        try:
            os.chmod(path, 0o755)
        except OSError:
            pass


def render_task_toml(spec: TaskSpec) -> str:
    """Render a Harbor v0.25.x compliant task.toml manifest."""
    cfg: HarborConfig = spec.harbor_config
    tags_toml = json.dumps(cfg.tags)
    return f"""version = "{cfg.version}"

[task]
name = "pallets-click/{spec.task_id}"
id = "{spec.task_id}"
title = {json.dumps(spec.title)}
repo = "{cfg.repo}"
base_commit = "{cfg.base_commit}"
language = "{cfg.language}"
license = "{cfg.license}"
category = "{spec.category.value}"

[metadata]
author_name = "Coding Task Factory"
difficulty = "{cfg.difficulty}"
category = "{spec.category.value}"
tags = {tags_toml}

[verifier]
timeout_sec = {cfg.verifier_timeout_sec}

[agent]
timeout_sec = {cfg.agent_timeout_sec}

[environment]
build_timeout_sec = 600.0
cpus = {cfg.cpus}
memory_mb = {cfg.memory_mb}
storage_mb = {cfg.storage_mb}
allow_internet = false
"""


def render_dockerfile(base_commit: str, repo_url: str = "https://github.com/pallets/click.git") -> str:
    """Render environment/Dockerfile using python:3.11-slim at exact base_commit."""
    return f"""FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \\
    git \\
    build-essential \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone {repo_url} /app \\
    && git checkout --force {base_commit}

RUN pip install --no-cache-dir -e . pytest
"""


def render_solve_sh() -> str:
    """Render solution/solve.sh that cleanly applies /solution/fix.patch."""
    return """#!/usr/bin/env bash
set -euo pipefail

cd /app
git apply --whitespace=nowarn /solution/fix.patch
"""


def render_run_tests_sh(test_file_name: str) -> str:
    """Render tests/run-tests.sh used by Harbor verifier to compute reward."""
    return f"""#!/usr/bin/env bash
set -uo pipefail

mkdir -p /logs/verifier
cd /app

# Copy feature test suite into /app/tests so node IDs resolve cleanly
cp /tests/{test_file_name} /app/tests/{test_file_name}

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

Path("/logs/verifier/reward.txt").write_text(f"{{reward}}\\n", encoding="utf-8")
print(f"VERIFIER_SUMMARY p2p={{p2p_passed}}/{{p2p_total}} f2p={{f2p_passed}}/{{f2p_total}} reward={{reward}}")
PY
"""


def package_harbor_task(spec: TaskSpec, output_root: str | Path) -> Path:
    """Write a complete Harbor v0.25.x task directory for the given TaskSpec."""
    task_dir = Path(output_root) / spec.task_id
    task_dir.mkdir(parents=True, exist_ok=True)

    # 1. instruction.md
    _write_lf(task_dir / "instruction.md", spec.instruction_md.rstrip() + "\n")

    # 2. solution/solve.sh & solution/fix.patch
    patch_text = spec.fix_patch if spec.fix_patch.endswith("\n") else spec.fix_patch + "\n"
    _write_lf(task_dir / "solution" / "fix.patch", patch_text)
    _write_lf(task_dir / "solution" / "solve.sh", render_solve_sh(), executable=True)

    # 3. tests/
    _write_lf(task_dir / "tests" / spec.test_file_name, spec.test_code.rstrip() + "\n")
    _write_lf(
        task_dir / "tests" / "fail_to_pass.json",
        json.dumps(spec.fail_to_pass, indent=2) + "\n",
    )
    _write_lf(
        task_dir / "tests" / "pass_to_pass.json",
        json.dumps(spec.pass_to_pass, indent=2) + "\n",
    )
    run_tests_script = render_run_tests_sh(spec.test_file_name)
    _write_lf(
        task_dir / "tests" / "run-tests.sh",
        run_tests_script,
        executable=True,
    )
    # Harbor 0.25.x discovers tests/test.sh by default
    _write_lf(
        task_dir / "tests" / "test.sh",
        run_tests_script,
        executable=True,
    )

    # 4. environment/Dockerfile
    repo_git = spec.harbor_config.repo
    if not repo_git.endswith(".git"):
        repo_git = f"{repo_git}.git"
    _write_lf(
        task_dir / "environment" / "Dockerfile",
        render_dockerfile(spec.harbor_config.base_commit, repo_git),
    )

    # 5. task.toml
    _write_lf(task_dir / "task.toml", render_task_toml(spec))

    return task_dir
