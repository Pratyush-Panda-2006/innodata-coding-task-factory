"""Unit tests for Coding Task Factory, Harbor v0.25.x packager, and FastAPI backend."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from fastapi.testclient import TestClient
from harbor.models.task.config import TaskConfig
from harbor.models.task.paths import TaskPaths

from factory.harbor_packager import package_harbor_task
from factory.schemas import FeatureCategory, HarborConfig, TaskSpec
from factory.task_generator import check_security_and_scope
from web.app import app


def _sample_spec() -> TaskSpec:
    return TaskSpec(
        task_id="task_01_sample_feature",
        slug="sample_feature",
        title="Sample Feature",
        category=FeatureCategory.OPTION_VALIDATION,
        target_files=["src/click/core.py"],
        instruction_md="# Sample Feature\n\nImplement a new CLI option rule.",
        fix_patch="diff --git a/src/click/core.py b/src/click/core.py\n--- a/src/click/core.py\n+++ b/src/click/core.py\n",
        test_file_name="test_feature_sample_feature.py",
        test_code="def test_sample():\n    assert True\n",
        fail_to_pass=["tests/test_feature_sample_feature.py::test_sample"],
        pass_to_pass=["tests/test_basic.py::test_ensure_object"],
        harbor_config=HarborConfig(base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"),
    )


def test_harbor_packager_outputs_valid_v025_structure(tmp_path: Path) -> None:
    spec = _sample_spec()
    task_dir = package_harbor_task(spec, tmp_path)

    tp = TaskPaths(task_dir)
    assert tp.instruction_path.exists()
    assert tp.solve_path.exists()
    assert tp.discovered_test_path is not None
    assert (task_dir / "tests" / "run-tests.sh").exists()
    assert (task_dir / "tests" / "fail_to_pass.json").exists()
    assert (task_dir / "tests" / "pass_to_pass.json").exists()
    assert (task_dir / "solution" / "fix.patch").exists()
    assert (task_dir / "environment" / "Dockerfile").exists()

    cfg = TaskConfig.model_validate(tomllib.loads(tp.config_path.read_text(encoding="utf-8")))
    assert cfg.task.name == "pallets-click/task_01_sample_feature"
    assert cfg.metadata["category"] == "option_validation"
    assert json.loads((task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8")) == spec.fail_to_pass


def test_security_guardrail_blocks_network_and_leaks() -> None:
    bad_network = _sample_spec().model_copy(update={"test_code": "import requests\nrequests.get('http://x')\n"})
    ok, notes = check_security_and_scope(bad_network)
    assert not ok
    assert any("External HTTP" in n for n in notes)

    bad_leak = _sample_spec().model_copy(update={"instruction_md": "Check test_feature_x.py for details."})
    ok2, notes2 = check_security_and_scope(bad_leak)
    assert not ok2
    assert any("Scope violation" in n for n in notes2)


def test_fastapi_endpoints_and_newsprint_frontend() -> None:
    client = TestClient(app)
    root = client.get("/")
    assert root.status_code == 200
    assert "THE TASK FACTORY CHRONICLE" in root.text

    status = client.get("/api/status")
    assert status.status_code == 200
    payload = status.json()
    assert len(payload["run"]["tasks"]) == 5
    assert all(v["status"] == "PASSED" for v in payload["run"]["validations"])

    summary_dl = client.get("/api/evidence/summary")
    assert summary_dl.status_code == 200
    report_dl = client.get("/api/evidence/report")
    assert report_dl.status_code == 200
