"""Harbor v0.25.x & local isolated validator with mutation testing and self-repair loop."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

from factory.harbor_packager import package_harbor_task
from factory.schemas import MutationResult, TaskSpec, ValidationResult


def is_docker_available() -> bool:
    """Check whether Docker daemon is running and reachable."""
    try:
        res = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return res.returncode == 0 and bool(res.stdout.strip())
    except Exception:
        return False


def find_harbor_executable() -> list[str] | None:
    """Return command prefix to invoke harbor CLI, or None if unavailable."""
    harbor_bin = shutil.which("harbor")
    if harbor_bin:
        return [harbor_bin]
    # Check inside current Python venv Scripts/bin
    venv_harbor = Path(sys.executable).parent / ("harbor.exe" if os.name == "nt" else "harbor")
    if venv_harbor.exists():
        return [str(venv_harbor)]
    return None


def _run_pytest_nodes(
    repo_dir: Path,
    nodes: list[str],
    python_exe: str | None = None,
) -> tuple[int, int, str]:
    """Run specific pytest node IDs in repo_dir and return (passed, total, output)."""
    if not nodes:
        return 0, 0, ""
    py = python_exe or sys.executable
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_dir / "src")
    proc = subprocess.run(
        [py, "-m", "pytest", *nodes, "-v", "--tb=short"],
        cwd=str(repo_dir),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    output = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    passed = 0
    for line in proc.stdout.splitlines():
        if " PASSED" in line and "::" in line:
            passed += 1
    return passed, len(nodes), output


def _compute_reward(p2p_passed: int, p2p_total: int, f2p_passed: int, f2p_total: int) -> float:
    """Compute Harbor verifier reward: 1.0 if all pass, 0.0 if any regression fails, else proportional."""
    if p2p_total > 0 and p2p_passed < p2p_total:
        return 0.0
    if f2p_total == 0:
        return 0.0
    if f2p_passed == f2p_total and p2p_passed == p2p_total:
        return 1.0
    return round(f2p_passed / f2p_total, 4)


def _run_mutation_check(
    work_dir: Path,
    fix_patch: str,
    fail_to_pass: list[str],
    python_exe: str | None = None,
) -> MutationResult:
    """Introduce a deliberate fault into patched lines and verify fail_to_pass catches it."""
    # Find target file and added lines from unified diff
    current_file: str | None = None
    candidate_lines: list[tuple[str, str]] = []
    for raw_line in fix_patch.splitlines():
        if raw_line.startswith("+++ b/"):
            current_file = raw_line[6:].strip()
        elif raw_line.startswith("+") and not raw_line.startswith("+++"):
            content = raw_line[1:]
            stripped = content.strip()
            if (
                current_file
                and current_file.startswith("src/click/")
                and stripped
                and not stripped.startswith("#")
                and not stripped.startswith('"""')
                and not stripped.startswith("'''")
                and not stripped.startswith("@")
                and not stripped.startswith("from ")
                and not stripped.startswith("import ")
            ):
                if (
                    stripped.startswith("return ")
                    or stripped.startswith("raise ")
                    or stripped.startswith("if ")
                    or "=" in stripped
                ):
                    candidate_lines.append((current_file, content))

    if not candidate_lines:
        return MutationResult(
            passed=False,
            mutated_file="",
            mutation_description="No mutable statement found in patch",
            tests_caught_fault=False,
        )

    # Prefer mutating a 'return ' or 'raise ' or 'if ' line
    target_rel, target_line = next(
        (
            (f, l)
            for f, l in candidate_lines
            if l.strip().startswith(("return ", "raise ", "if "))
        ),
        candidate_lines[0],
    )
    target_path = work_dir / target_rel
    original_text = target_path.read_text(encoding="utf-8")
    lines = original_text.splitlines()

    mutated_line_num: int | None = None
    mutation_desc = ""
    indent = target_line[: len(target_line) - len(target_line.lstrip())]
    stripped = target_line.strip()

    for idx, line in enumerate(lines):
        if line == target_line:
            mutated_line_num = idx + 1
            if stripped.startswith("return "):
                lines[idx] = f"{indent}return None  # MUTATION"
                mutation_desc = f"Replaced `{stripped}` with `return None`"
            elif stripped.startswith("raise "):
                lines[idx] = f"{indent}pass  # MUTATION"
                mutation_desc = f"Suppressed `{stripped}` with `pass`"
            elif stripped.startswith("if "):
                lines[idx] = f"{indent}if False:  # MUTATION"
                mutation_desc = f"Forced `{stripped}` condition to `False`"
            else:
                lines[idx] = f"{indent}pass  # MUTATION"
                mutation_desc = f"Removed statement `{stripped}`"
            break

    if mutated_line_num is None:
        return MutationResult(
            passed=False,
            mutated_file=target_rel,
            mutation_description="Could not locate patched line in file",
            tests_caught_fault=False,
        )

    try:
        target_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        passed, total, out = _run_pytest_nodes(work_dir, fail_to_pass, python_exe=python_exe)
        caught = passed < total
        return MutationResult(
            passed=caught,
            mutated_file=target_rel,
            mutated_line=mutated_line_num,
            mutation_description=mutation_desc,
            tests_caught_fault=caught,
            details=f"{total - passed}/{total} feature tests failed under mutation",
        )
    finally:
        target_path.write_text(original_text, encoding="utf-8")


def _run_harbor_cli(
    task_dir: Path,
    agent: str,
    out_dir: Path,
) -> tuple[float | None, str]:
    """Run `harbor run -p <task_dir> -a <agent> -k 1 -o <out_dir> --no-delete -y`."""
    harbor_cmd = find_harbor_executable()
    if not harbor_cmd:
        return None, "harbor CLI not found"
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        *harbor_cmd,
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=600,
        check=False,
    )
    log = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    # Search for reward.txt or result.json under out_dir
    for reward_file in out_dir.rglob("reward.txt"):
        try:
            return float(reward_file.read_text(encoding="utf-8").strip()), log
        except ValueError:
            pass
    for res_file in out_dir.rglob("result.json"):
        try:
            data = json.loads(res_file.read_text(encoding="utf-8"))
            if "reward" in data:
                return float(data["reward"]), log
        except Exception:
            pass
    return None, log


def validate_task(
    spec: TaskSpec,
    task_dir: Path,
    base_repo_cache: Path,
    harbor_out_root: Path | None = None,
    prefer_docker: bool = True,
    python_exe: str | None = None,
) -> ValidationResult:
    """Validate a packaged Harbor task for nop=0.0, oracle=1.0, and mutation testing."""
    t0 = time.perf_counter()
    errors: list[str] = []

    with tempfile.TemporaryDirectory(prefix=f"ctf_{spec.slug}_") as tmp_str:
        work_dir = Path(tmp_str) / "repo"
        shutil.copytree(base_repo_cache, work_dir, dirs_exist_ok=True)

        # Copy feature test into work_dir/tests/
        test_dest = work_dir / "tests" / spec.test_file_name
        test_dest.write_text(spec.test_code, encoding="utf-8")

        # 1. NOP check (untouched repo + new feature tests)
        nop_p2p_pass, nop_p2p_total, nop_p2p_log = _run_pytest_nodes(
            work_dir, spec.pass_to_pass, python_exe=python_exe
        )
        nop_f2p_pass, nop_f2p_total, nop_f2p_log = _run_pytest_nodes(
            work_dir, spec.fail_to_pass, python_exe=python_exe
        )
        nop_reward = _compute_reward(nop_p2p_pass, nop_p2p_total, nop_f2p_pass, nop_f2p_total)
        nop_log = f"=== PASS_TO_PASS ({nop_p2p_pass}/{nop_p2p_total}) ===\n{nop_p2p_log}\n=== FAIL_TO_PASS ({nop_f2p_pass}/{nop_f2p_total}) ===\n{nop_f2p_log}"

        if nop_p2p_pass < nop_p2p_total:
            errors.append(f"NOP regression failure: {nop_p2p_pass}/{nop_p2p_total} passed")
        if nop_f2p_pass > 0:
            errors.append(f"NOP feature tests unexpectedly passed: {nop_f2p_pass}/{nop_f2p_total}")

        # 2. ORACLE check (apply fix.patch and re-run)
        patch_file = Path(tmp_str) / "fix.patch"
        patch_file.write_bytes(spec.fix_patch.replace("\r\n", "\n").encode("utf-8"))
        apply_proc = subprocess.run(
            ["git", "apply", "--whitespace=nowarn", str(patch_file)],
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if apply_proc.returncode != 0:
            errors.append(f"git apply failed: {apply_proc.stderr.strip()}")
            oracle_p2p_pass, oracle_p2p_total = 0, len(spec.pass_to_pass)
            oracle_f2p_pass, oracle_f2p_total = 0, len(spec.fail_to_pass)
            oracle_reward = 0.0
            oracle_log = apply_proc.stderr
            mutation_res = MutationResult(
                passed=False,
                mutated_file="",
                mutation_description="Skipped due to git apply failure",
                tests_caught_fault=False,
            )
        else:
            oracle_p2p_pass, oracle_p2p_total, oracle_p2p_log = _run_pytest_nodes(
                work_dir, spec.pass_to_pass, python_exe=python_exe
            )
            oracle_f2p_pass, oracle_f2p_total, oracle_f2p_log = _run_pytest_nodes(
                work_dir, spec.fail_to_pass, python_exe=python_exe
            )
            oracle_reward = _compute_reward(
                oracle_p2p_pass, oracle_p2p_total, oracle_f2p_pass, oracle_f2p_total
            )
            oracle_log = f"=== PASS_TO_PASS ({oracle_p2p_pass}/{oracle_p2p_total}) ===\n{oracle_p2p_log}\n=== FAIL_TO_PASS ({oracle_f2p_pass}/{oracle_f2p_total}) ===\n{oracle_f2p_log}"

            if oracle_reward != 1.0:
                errors.append(
                    f"Oracle reward expected 1.0, got {oracle_reward} "
                    f"(p2p={oracle_p2p_pass}/{oracle_p2p_total}, f2p={oracle_f2p_pass}/{oracle_f2p_total})"
                )

            # 3. Mutation Testing Check
            mutation_res = _run_mutation_check(
                work_dir, spec.fix_patch, spec.fail_to_pass, python_exe=python_exe
            )
            if not mutation_res.passed:
                errors.append(f"Mutation test failed: {mutation_res.mutation_description}")

    harbor_mode = "local-verifier"
    if prefer_docker and is_docker_available() and find_harbor_executable():
        harbor_mode = "harbor-docker"
        out_base = harbor_out_root or (task_dir.parent / ".harbor_runs" / spec.task_id)
        h_nop, h_nop_log = _run_harbor_cli(task_dir, "nop", out_base / "nop")
        h_ora, h_ora_log = _run_harbor_cli(task_dir, "oracle", out_base / "oracle")
        if h_nop is not None:
            nop_reward = h_nop
            nop_log = h_nop_log + "\n" + nop_log
        if h_ora is not None:
            oracle_reward = h_ora
            oracle_log = h_ora_log + "\n" + oracle_log
        if h_nop != 0.0:
            errors.append(f"Harbor Docker nop reward={h_nop} (expected 0.0)")
        if h_ora != 1.0:
            errors.append(f"Harbor Docker oracle reward={h_ora} (expected 1.0)")

    latency = round(time.perf_counter() - t0, 2)
    passed_all = (
        nop_reward == 0.0
        and oracle_reward == 1.0
        and mutation_res.passed
        and len(errors) == 0
    )

    return ValidationResult(
        task_id=spec.task_id,
        slug=spec.slug,
        category=spec.category,
        nop_reward=nop_reward,
        oracle_reward=oracle_reward,
        nop_passed_regression=nop_p2p_pass,
        nop_total_regression=nop_p2p_total,
        nop_failed_feature=nop_f2p_total - nop_f2p_pass,
        nop_total_feature=nop_f2p_total,
        oracle_passed_regression=oracle_p2p_pass,
        oracle_total_regression=oracle_p2p_total,
        oracle_passed_feature=oracle_f2p_pass,
        oracle_total_feature=oracle_f2p_total,
        mutation_result=mutation_res,
        harbor_mode=harbor_mode,
        latency_sec=latency,
        status="PASSED" if passed_all else "FAILED",
        nop_log=nop_log,
        oracle_log=oracle_log,
        errors=errors,
    )


def validate_with_repair(
    spec: TaskSpec,
    output_root: Path,
    base_repo_cache: Path,
    repair_fn: Callable[[TaskSpec, str], TaskSpec] | None = None,
    max_retries: int = 3,
    prefer_docker: bool = True,
    python_exe: str | None = None,
) -> tuple[TaskSpec, ValidationResult]:
    """Package and validate a task, running the self-repair loop up to max_retries if needed."""
    current_spec = spec
    attempts = 0
    while True:
        task_dir = package_harbor_task(current_spec, output_root)
        result = validate_task(
            current_spec,
            task_dir=task_dir,
            base_repo_cache=base_repo_cache,
            prefer_docker=prefer_docker,
            python_exe=python_exe,
        )
        result.repair_attempts = attempts
        if result.status == "PASSED" or repair_fn is None or attempts >= max_retries:
            return current_spec, result

        attempts += 1
        trace = "\n".join(result.errors) + "\n" + result.oracle_log[-3000:]
        current_spec = repair_fn(current_spec, trace)
