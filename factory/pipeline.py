"""End-to-end pipeline orchestration and evidence export."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv

from factory.harbor_packager import package_harbor_task
from factory.repo_analyzer import analyze_repo
from factory.schemas import (
    CATEGORY_LABELS,
    HarborConfig,
    PipelineRun,
    TaskSpec,
    ValidationResult,
)
from factory.task_generator import generate_tasks, repair_task
from factory.validator import validate_task, validate_with_repair


def load_settings() -> dict[str, str]:
    """Load configuration from .env and environment variables."""
    load_dotenv()
    return {
        "llm_provider": os.getenv("LLM_PROVIDER", "builtin"),
        "repo_url": os.getenv("TARGET_REPO_URL", "https://github.com/pallets/click"),
        "base_tag": os.getenv("BASE_TAG", "8.5.1"),
        "base_commit": os.getenv(
            "BASE_COMMIT", "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
        ),
        "repo_cache_dir": os.getenv("REPO_CACHE_DIR", ".cache/click"),
        "generated_tasks_dir": os.getenv("GENERATED_TASKS_DIR", "generated_tasks"),
        "validation_evidence_dir": os.getenv(
            "VALIDATION_EVIDENCE_DIR", "validation_evidence"
        ),
    }


def run_full_pipeline(
    llm_provider: str | None = None,
    prefer_docker: bool = True,
    on_log: Callable[[str], None] | None = None,
    python_exe: str | None = None,
) -> PipelineRun:
    """Run repo analysis, 5-task generation, Harbor packaging, validation, and evidence export."""
    cfg = load_settings()
    provider = llm_provider or cfg["llm_provider"]
    logs: list[str] = []

    def log(msg: str) -> None:
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        entry = f"[{ts}] {msg}"
        logs.append(entry)
        if on_log:
            on_log(entry)

    run = PipelineRun(
        run_id=uuid.uuid4().hex[:10],
        started_at=datetime.now(timezone.utc).isoformat(),
        status="running",
        repo_url=cfg["repo_url"],
        base_commit=cfg["base_commit"],
        base_tag=cfg["base_tag"],
        llm_provider=provider,
        logs=logs,
    )

    try:
        log(f"Analyzing {cfg['repo_url']} at {cfg['base_tag']} ({cfg['base_commit'][:12]})...")
        analysis = analyze_repo(
            repo_url=cfg["repo_url"],
            cache_dir=cfg["repo_cache_dir"],
            base_commit=cfg["base_commit"],
            base_tag=cfg["base_tag"],
            python_exe=python_exe,
        )
        run.baseline_tests_passed = analysis.baseline_passed
        log(
            f"Baseline verified: {analysis.baseline_passed} tests passed, "
            f"{len(analysis.modules)} modules indexed in src/click/."
        )

        log(f"Generating 5 distinct feature tasks (provider={provider})...")
        specs = generate_tasks(analysis, llm_provider=provider)
        log(f"Generated {len(specs)} candidate task packages; security guardrails passed.")

        out_root = Path(cfg["generated_tasks_dir"])
        out_root.mkdir(parents=True, exist_ok=True)
        cache_path = Path(cfg["repo_cache_dir"]).resolve()

        validated_specs: list[TaskSpec] = []
        validations: list[ValidationResult] = []

        for spec in specs:
            log(f"Packaging & validating {spec.task_id} ({CATEGORY_LABELS[spec.category]})...")
            final_spec, val = validate_with_repair(
                spec=spec,
                output_root=out_root,
                base_repo_cache=cache_path,
                repair_fn=lambda s, err: repair_task(s, err, llm_provider=provider),
                max_retries=3,
                prefer_docker=prefer_docker,
                python_exe=python_exe,
            )
            validated_specs.append(final_spec)
            validations.append(val)
            log(
                f"  -> {spec.task_id}: status={val.status}, nop={val.nop_reward}, "
                f"oracle={val.oracle_reward}, mutation={'PASS' if val.mutation_result.passed else 'FAIL'}, "
                f"mode={val.harbor_mode}, latency={val.latency_sec}s"
            )

        run.tasks = validated_specs
        run.validations = validations
        run.status = (
            "completed"
            if all(v.status == "PASSED" for v in validations)
            else "completed_with_failures"
        )
        run.finished_at = datetime.now(timezone.utc).isoformat()

        evidence_dir = Path(cfg["validation_evidence_dir"])
        export_evidence(run, evidence_dir)
        log(f"Exported validation evidence to {evidence_dir}/report.json and SUMMARY.md.")
        return run

    except Exception as exc:
        run.status = "failed"
        run.finished_at = datetime.now(timezone.utc).isoformat()
        log(f"Pipeline error: {exc}")
        raise


def load_packaged_tasks(tasks_dir: str | Path = "generated_tasks") -> list[TaskSpec]:
    """Load packaged TaskSpec objects from generated_tasks/ on disk."""
    root = Path(tasks_dir)
    if not root.exists():
        return []
    import tomllib

    specs: list[TaskSpec] = []
    for task_dir in sorted(root.iterdir()):
        if not task_dir.is_dir() or not (task_dir / "task.toml").exists():
            continue
        toml_data = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
        task_meta = toml_data.get("task", {})
        meta = toml_data.get("metadata", {})
        env_meta = toml_data.get("environment", {})

        test_files = list((task_dir / "tests").glob("test_feature_*.py"))
        test_file = test_files[0] if test_files else None
        fail_to_pass = json.loads(
            (task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8")
        )
        pass_to_pass = json.loads(
            (task_dir / "tests" / "pass_to_pass.json").read_text(encoding="utf-8")
        )
        from factory.schemas import FeatureCategory

        cat_val = task_meta.get("category", "option_validation")
        specs.append(
            TaskSpec(
                task_id=task_meta.get("id", task_dir.name),
                slug=task_dir.name.split("_", 2)[-1],
                title=task_meta.get("title", task_dir.name),
                category=FeatureCategory(cat_val),
                target_files=[],
                instruction_md=(task_dir / "instruction.md").read_text(encoding="utf-8"),
                fix_patch=(task_dir / "solution" / "fix.patch").read_text(encoding="utf-8"),
                test_file_name=test_file.name if test_file else "test_feature.py",
                test_code=test_file.read_text(encoding="utf-8") if test_file else "",
                fail_to_pass=fail_to_pass,
                pass_to_pass=pass_to_pass,
                harbor_config=HarborConfig(
                    repo=task_meta.get("repo", "https://github.com/pallets/click"),
                    base_commit=task_meta.get("base_commit", ""),
                    language=task_meta.get("language", "python"),
                    license=task_meta.get("license", "BSD-3-Clause"),
                    difficulty=meta.get("difficulty", "medium"),
                    tags=meta.get("tags", []),
                    cpus=env_meta.get("cpus", 2),
                    memory_mb=env_meta.get("memory_mb", 2048),
                    storage_mb=env_meta.get("storage_mb", 10240),
                ),
                security_checked=True,
            )
        )
    return specs


def validate_existing_tasks(
    tasks_dir: str | Path = "generated_tasks",
    prefer_docker: bool = True,
    python_exe: str | None = None,
) -> list[ValidationResult]:
    """Validate all packaged Harbor tasks currently in generated_tasks/."""
    cfg = load_settings()
    specs = load_packaged_tasks(tasks_dir)
    cache_path = Path(cfg["repo_cache_dir"]).resolve()
    results: list[ValidationResult] = []
    for spec in specs:
        task_dir = Path(tasks_dir) / spec.task_id
        results.append(
            validate_task(
                spec=spec,
                task_dir=task_dir,
                base_repo_cache=cache_path,
                prefer_docker=prefer_docker,
                python_exe=python_exe,
            )
        )
    return results


def export_evidence(run: PipelineRun, evidence_dir: str | Path = "validation_evidence") -> tuple[Path, Path]:
    """Write report.json and SUMMARY.md for hackathon submission."""
    out = Path(evidence_dir)
    out.mkdir(parents=True, exist_ok=True)

    report_path = out / "report.json"
    report_path.write_text(
        run.model_dump_json(indent=2),
        encoding="utf-8",
    )

    lines = [
        "# Coding Task Factory — Validation Evidence Report",
        "",
        f"- **Run ID**: `{run.run_id}`",
        f"- **Target Repo**: `{run.repo_url}`",
        f"- **Base Tag / Commit**: `{run.base_tag}` (`{run.base_commit}`)",
        f"- **LLM Provider**: `{run.llm_provider}`",
        f"- **Baseline Regression Suite**: {run.baseline_tests_passed} passed",
        f"- **Started**: {run.started_at}",
        f"- **Finished**: {run.finished_at or 'N/A'}",
        "",
        "## Harbor `nop` vs `oracle` Validation Matrix",
        "",
        "| Task ID | Category | `nop` Reward | `oracle` Reward | Regression (pass_to_pass) | Feature (fail_to_pass) | Mutation Check | Mode | Latency | Status |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- | :---: | :---: |",
    ]
    for v in run.validations:
        mut = "PASS" if v.mutation_result.passed else "FAIL"
        lines.append(
            f"| `{v.task_id}` | {CATEGORY_LABELS[v.category]} | "
            f"`{v.nop_reward}` | `{v.oracle_reward}` | "
            f"{v.oracle_passed_regression}/{v.oracle_total_regression} | "
            f"{v.oracle_passed_feature}/{v.oracle_total_feature} | "
            f"{mut} | `{v.harbor_mode}` | {v.latency_sec}s | **{v.status}** |"
        )

    lines.extend(["", "## Mutation Testing Details", ""])
    for v in run.validations:
        m = v.mutation_result
        lines.append(
            f"- **{v.task_id}** (`{m.mutated_file}:{m.mutated_line}`): "
            f"{m.mutation_description} -> {m.details or ('Caught' if m.tests_caught_fault else 'Missed')}"
        )

    summary_path = out / "SUMMARY.md"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path, summary_path
