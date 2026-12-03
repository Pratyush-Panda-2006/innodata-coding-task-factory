"""CLI entrypoint for Coding Task Factory."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import click

from factory.pipeline import (
    export_evidence,
    load_packaged_tasks,
    load_settings,
    run_full_pipeline,
    validate_existing_tasks,
)
from factory.schemas import PipelineRun


@click.group()
def cli() -> None:
    """Coding Task Factory — Harbor v0.25.x task generator for pallets/click."""


@cli.command()
@click.option(
    "--count",
    default=5,
    type=int,
    show_default=True,
    help="Number of distinct feature tasks to generate (up to 5).",
)
@click.option(
    "--provider",
    default=None,
    help="LLM provider (anthropic, openai, gemini, builtin). Defaults to LLM_PROVIDER env.",
)
@click.option(
    "--no-docker",
    is_flag=True,
    default=False,
    help="Skip Harbor Docker CLI even if Docker daemon is running.",
)
def generate(count: int, provider: str | None, no_docker: bool) -> None:
    """Analyze pallets/click, generate Harbor v0.25.x tasks, and validate them."""
    run = run_full_pipeline(
        llm_provider=provider,
        prefer_docker=not no_docker,
        on_log=click.echo,
    )
    if count < len(run.validations):
        run.validations = run.validations[:count]
        run.tasks = run.tasks[:count]
    passed = sum(1 for v in run.validations if v.status == "PASSED")
    click.echo(f"\nCompleted run {run.run_id}: {passed}/{len(run.validations)} tasks PASSED.")
    if passed != len(run.validations):
        raise SystemExit(1)


@cli.command()
@click.option("--tasks-dir", default="generated_tasks", help="Directory containing Harbor tasks.")
@click.option("--no-docker", is_flag=True, default=False, help="Skip Harbor Docker CLI.")
def validate(tasks_dir: str, no_docker: bool) -> None:
    """Validate all existing Harbor task packages in generated_tasks/."""
    results = validate_existing_tasks(tasks_dir=tasks_dir, prefer_docker=not no_docker)
    if not results:
        click.echo(f"No packaged tasks found in {tasks_dir}.")
        raise SystemExit(1)

    for v in results:
        click.echo(
            f"{v.task_id}: status={v.status} nop={v.nop_reward} oracle={v.oracle_reward} "
            f"mutation={'PASS' if v.mutation_result.passed else 'FAIL'} mode={v.harbor_mode}"
        )
    if not all(v.status == "PASSED" for v in results):
        raise SystemExit(1)


@cli.command("export-evidence")
@click.option("--tasks-dir", default="generated_tasks")
@click.option("--out-dir", default="validation_evidence")
@click.option("--no-docker", is_flag=True, default=False)
def export_evidence_cmd(tasks_dir: str, out_dir: str, no_docker: bool) -> None:
    """Run validation and export report.json + SUMMARY.md to validation_evidence/."""
    cfg = load_settings()
    specs = load_packaged_tasks(tasks_dir)
    results = validate_existing_tasks(tasks_dir=tasks_dir, prefer_docker=not no_docker)
    run = PipelineRun(
        run_id="export",
        started_at=datetime.now(timezone.utc).isoformat(),
        finished_at=datetime.now(timezone.utc).isoformat(),
        status="completed" if all(v.status == "PASSED" for v in results) else "completed_with_failures",
        repo_url=cfg["repo_url"],
        base_commit=cfg["base_commit"],
        base_tag=cfg["base_tag"],
        llm_provider=cfg["llm_provider"],
        tasks=specs,
        validations=results,
    )
    report_path, summary_path = export_evidence(run, out_dir)
    click.echo(f"Wrote {report_path} and {summary_path}")


if __name__ == "__main__":
    cli()
