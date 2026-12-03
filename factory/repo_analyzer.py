"""Repository analyzer for cloning pallets/click, verifying commits, and extracting AST summaries."""

from __future__ import annotations

import ast
import os
import subprocess
import sys
from pathlib import Path

from factory.schemas import ModuleSummary, RepoAnalysis


def _run_cmd(cmd: list[str], cwd: Path | None = None, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        env=merged_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def ensure_repo_cloned(
    repo_url: str,
    cache_dir: str | Path,
    base_commit: str,
) -> Path:
    """Clone repo if needed and check out the exact 40-char base_commit."""
    repo_path = Path(cache_dir).resolve()
    if not (repo_path / ".git").exists():
        repo_path.parent.mkdir(parents=True, exist_ok=True)
        res = _run_cmd(["git", "clone", "--quiet", repo_url, str(repo_path)])
        if res.returncode != 0:
            raise RuntimeError(f"Failed to clone {repo_url}: {res.stderr.strip()}")

    # Ensure clean state at base_commit
    _run_cmd(["git", "reset", "--hard", "HEAD"], cwd=repo_path)
    _run_cmd(["git", "clean", "-fd"], cwd=repo_path)
    res = _run_cmd(["git", "checkout", "--force", base_commit], cwd=repo_path)
    if res.returncode != 0:
        # Try fetching tags/commits if shallow or stale
        _run_cmd(["git", "fetch", "--all", "--tags", "--quiet"], cwd=repo_path)
        res = _run_cmd(["git", "checkout", "--force", base_commit], cwd=repo_path)
        if res.returncode != 0:
            raise RuntimeError(f"Failed to checkout {base_commit}: {res.stderr.strip()}")

    head_res = _run_cmd(["git", "rev-parse", "HEAD"], cwd=repo_path)
    actual_sha = head_res.stdout.strip()
    if actual_sha != base_commit:
        raise RuntimeError(f"HEAD mismatch: expected {base_commit}, got {actual_sha}")

    return repo_path


def extract_ast_summaries(repo_path: Path) -> list[ModuleSummary]:
    """Extract AST summaries for all Python modules under src/click/."""
    src_dir = repo_path / "src" / "click"
    summaries: list[ModuleSummary] = []
    if not src_dir.exists():
        return summaries

    for py_file in sorted(src_dir.glob("*.py")):
        source = py_file.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(source, filename=str(py_file))
        except SyntaxError:
            continue

        classes: list[str] = []
        functions: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                methods = [
                    n.name
                    for n in node.body
                    if isinstance(n, ast.FunctionDef) and not n.name.startswith("__")
                ]
                classes.append(f"{node.name}({', '.join(methods[:6])})")
            elif isinstance(node, ast.FunctionDef):
                functions.append(node.name)

        doc = ast.get_docstring(tree) or ""
        summaries.append(
            ModuleSummary(
                path=f"src/click/{py_file.name}",
                classes=classes,
                functions=functions,
                line_count=len(source.splitlines()),
                docstring=doc.splitlines()[0] if doc else "",
            )
        )
    return summaries


def run_baseline_pytest(
    repo_path: Path,
    python_exe: str | None = None,
    max_collect: int = 40,
) -> tuple[int, int, list[str]]:
    """Run baseline pytest on the untouched repository and collect passing node IDs."""
    py = python_exe or sys.executable
    env = {"PYTHONPATH": str(repo_path / "src")}

    # Run full pytest with -v to capture individual passing node IDs
    res = _run_cmd(
        [py, "-m", "pytest", "tests", "-v", "--tb=no", "-q"],
        cwd=repo_path,
        env=env,
    )

    passed_ids: list[str] = []
    passed_count = 0
    failed_count = 0

    for line in res.stdout.splitlines():
        line_stripped = line.strip()
        if " PASSED" in line_stripped and "::" in line_stripped:
            node_id = line_stripped.split(" PASSED", 1)[0].strip()
            passed_ids.append(node_id)
            passed_count += 1
        elif " FAILED" in line_stripped and "::" in line_stripped:
            failed_count += 1

    # Fallback if summary line has counts
    if passed_count == 0 and res.returncode == 0:
        collect_res = _run_cmd(
            [py, "-m", "pytest", "tests", "--collect-only", "-q"],
            cwd=repo_path,
            env=env,
        )
        for line in collect_res.stdout.splitlines():
            s = line.strip()
            if s.startswith("tests/") and "::" in s:
                passed_ids.append(s)
        passed_count = len(passed_ids)

    return passed_count, failed_count, passed_ids[:max_collect] if max_collect else passed_ids


def analyze_repo(
    repo_url: str,
    cache_dir: str | Path,
    base_commit: str,
    base_tag: str = "8.5.1",
    python_exe: str | None = None,
) -> RepoAnalysis:
    """Clone/verify repo, run baseline pytest, and extract AST summaries."""
    repo_path = ensure_repo_cloned(repo_url, cache_dir, base_commit)
    modules = extract_ast_summaries(repo_path)
    passed, failed, node_ids = run_baseline_pytest(repo_path, python_exe=python_exe, max_collect=0)
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    return RepoAnalysis(
        repo_url=repo_url,
        local_path=str(repo_path),
        base_tag=base_tag,
        base_commit=base_commit,
        python_version=py_ver,
        baseline_passed=passed,
        baseline_failed=failed,
        baseline_test_ids=node_ids,
        modules=modules,
    )
