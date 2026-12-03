"""FastAPI backend for Coding Task Factory dashboard."""

from __future__ import annotations

import asyncio
import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel

from factory.pipeline import (
    export_evidence,
    load_packaged_tasks,
    load_settings,
    run_full_pipeline,
    validate_existing_tasks,
)
from factory.schemas import CATEGORY_LABELS, PipelineRun
from factory.validator import find_harbor_executable, is_docker_available

app = FastAPI(title="Coding Task Factory — Harbor v0.25.x", version="0.1.0")

_STATE_LOCK = threading.Lock()
_CURRENT_RUN: PipelineRun | None = None
_IS_RUNNING = False


class GenerateRequest(BaseModel):
    provider: str | None = None
    prefer_docker: bool = True


def _load_persisted_run() -> PipelineRun | None:
    cfg = load_settings()
    report_path = Path(cfg["validation_evidence_dir"]) / "report.json"
    if report_path.exists():
        try:
            return PipelineRun.model_validate_json(report_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    tasks = load_packaged_tasks(cfg["generated_tasks_dir"])
    if not tasks:
        return None
    return PipelineRun(
        run_id="disk-snapshot",
        started_at=datetime.now(timezone.utc).isoformat(),
        status="snapshot",
        repo_url=cfg["repo_url"],
        base_commit=cfg["base_commit"],
        base_tag=cfg["base_tag"],
        llm_provider=cfg["llm_provider"],
        tasks=tasks,
    )


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_path = Path(__file__).parent / "static" / "index.html"
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


@app.get("/api/status")
def get_status() -> dict[str, Any]:
    with _STATE_LOCK:
        run = _CURRENT_RUN or _load_persisted_run()
        running = _IS_RUNNING
    return {
        "is_running": running,
        "docker_available": is_docker_available(),
        "harbor_installed": find_harbor_executable() is not None,
        "category_labels": {k.value: v for k, v in CATEGORY_LABELS.items()},
        "run": run.model_dump() if run else None,
    }


@app.post("/api/generate")
def trigger_generate(req: GenerateRequest) -> dict[str, str]:
    global _IS_RUNNING, _CURRENT_RUN
    with _STATE_LOCK:
        if _IS_RUNNING:
            raise HTTPException(status_code=409, detail="Pipeline is already running.")
        _IS_RUNNING = True
        cfg = load_settings()
        _CURRENT_RUN = PipelineRun(
            run_id="starting",
            started_at=datetime.now(timezone.utc).isoformat(),
            status="running",
            repo_url=cfg["repo_url"],
            base_commit=cfg["base_commit"],
            base_tag=cfg["base_tag"],
            llm_provider=req.provider or cfg["llm_provider"],
            logs=["Initializing Coding Task Factory pipeline..."],
        )

    def _worker() -> None:
        global _IS_RUNNING, _CURRENT_RUN
        try:
            def _on_log(msg: str) -> None:
                with _STATE_LOCK:
                    if _CURRENT_RUN is not None:
                        _CURRENT_RUN.logs.append(msg)

            result = run_full_pipeline(
                llm_provider=req.provider,
                prefer_docker=req.prefer_docker,
                on_log=_on_log,
            )
            with _STATE_LOCK:
                _CURRENT_RUN = result
        except Exception as exc:
            with _STATE_LOCK:
                if _CURRENT_RUN is not None:
                    _CURRENT_RUN.status = "failed"
                    _CURRENT_RUN.logs.append(f"ERROR: {exc}")
        finally:
            with _STATE_LOCK:
                _IS_RUNNING = False

    threading.Thread(target=_worker, daemon=True).start()
    return {"status": "started"}


@app.post("/api/validate")
def trigger_validate(req: GenerateRequest) -> dict[str, Any]:
    global _IS_RUNNING, _CURRENT_RUN
    with _STATE_LOCK:
        if _IS_RUNNING:
            raise HTTPException(status_code=409, detail="Pipeline is already running.")
        _IS_RUNNING = True

    try:
        cfg = load_settings()
        specs = load_packaged_tasks(cfg["generated_tasks_dir"])
        if not specs:
            raise HTTPException(status_code=404, detail="No generated tasks found.")
        results = validate_existing_tasks(
            tasks_dir=cfg["generated_tasks_dir"],
            prefer_docker=req.prefer_docker,
        )
        run = PipelineRun(
            run_id="validated",
            started_at=datetime.now(timezone.utc).isoformat(),
            finished_at=datetime.now(timezone.utc).isoformat(),
            status="completed" if all(v.status == "PASSED" for v in results) else "completed_with_failures",
            repo_url=cfg["repo_url"],
            base_commit=cfg["base_commit"],
            base_tag=cfg["base_tag"],
            llm_provider=cfg["llm_provider"],
            tasks=specs,
            validations=results,
            logs=[f"Validated {len(results)} Harbor packages."],
        )
        export_evidence(run, cfg["validation_evidence_dir"])
        with _STATE_LOCK:
            _CURRENT_RUN = run
        return {"status": run.status, "validations": [v.model_dump() for v in results]}
    finally:
        with _STATE_LOCK:
            _IS_RUNNING = False


@app.post("/api/export")
def trigger_export() -> dict[str, str]:
    cfg = load_settings()
    with _STATE_LOCK:
        run = _CURRENT_RUN or _load_persisted_run()
    if run is None:
        raise HTTPException(status_code=404, detail="No pipeline run available to export.")
    report_path, summary_path = export_evidence(run, cfg["validation_evidence_dir"])
    return {
        "report_path": str(report_path),
        "summary_path": str(summary_path),
        "summary_markdown": summary_path.read_text(encoding="utf-8"),
    }


@app.get("/api/logs/stream")
async def stream_logs() -> StreamingResponse:
    async def event_gen():
        last_idx = 0
        while True:
            with _STATE_LOCK:
                logs = list(_CURRENT_RUN.logs) if _CURRENT_RUN else []
                running = _IS_RUNNING
            while last_idx < len(logs):
                yield f"data: {json.dumps({'line': logs[last_idx]})}\n\n"
                last_idx += 1
            if not running and last_idx >= len(logs):
                yield f"data: {json.dumps({'done': True})}\n\n"
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(event_gen(), media_type="text/event-stream")
