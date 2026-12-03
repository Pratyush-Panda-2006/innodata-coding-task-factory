"""Multi-stage LLM + deterministic feature task generator with security guardrails."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import httpx

from factory._builtin_blueprints import BLUEPRINTS, FeatureBlueprint
from factory.schemas import (
    CATEGORY_LABELS,
    FeatureCategory,
    HarborConfig,
    RepoAnalysis,
    TaskSpec,
)

FORBIDDEN_PATTERNS: list[tuple[str, str]] = [
    (r"\bimport\s+(requests|httpx|aiohttp|urllib\.request)\b", "External HTTP client import"),
    (r"\bfrom\s+(requests|httpx|aiohttp|urllib\.request)\b", "External HTTP client import"),
    (r"\bsocket\.(create_connection|connect)\b", "Raw socket network connection"),
    (r"\b(ANTHROPIC_API_KEY|OPENAI_API_KEY|GEMINI_API_KEY|AWS_SECRET_ACCESS_KEY)\b", "Credential access"),
    (r"\bos\.system\s*\(", "Unsafe os.system invocation"),
    (r"\bsubprocess\.[a-zA-Z_]+\([^)]*shell\s*=\s*True", "Shell=True subprocess execution"),
    (r"\b(eval|exec)\s*\(", "Dynamic eval/exec execution"),
]


def check_security_and_scope(spec: TaskSpec) -> tuple[bool, list[str]]:
    """Reject any task requiring external network access, credentials, or leaking solution."""
    notes: list[str] = []
    combined_code = f"{spec.fix_patch}\n{spec.test_code}"
    for pattern, desc in FORBIDDEN_PATTERNS:
        if re.search(pattern, combined_code):
            notes.append(f"Security violation: {desc}")

    # Check instruction.md does not leak test filenames or solution patch details
    inst_lower = spec.instruction_md.lower()
    if "test_feature_" in inst_lower or "fix.patch" in inst_lower or "solve.sh" in inst_lower:
        notes.append("Scope violation: instruction.md references internal test/solution filenames")

    return len(notes) == 0, notes


def _sample_pass_to_pass(analysis: RepoAnalysis, limit: int = 12) -> list[str]:
    """Select a diverse, deterministic subset of passing baseline tests across click modules."""
    if not analysis.baseline_test_ids:
        return [
            "tests/test_basic.py::test_ensure_object",
            "tests/test_options.py::test_prefixes",
            "tests/test_context.py::test_ensure_context_objects",
        ]
    # Pick evenly spaced tests across different test files
    by_file: dict[str, list[str]] = {}
    for node_id in analysis.baseline_test_ids:
        fname = node_id.split("::", 1)[0]
        by_file.setdefault(fname, []).append(node_id)

    selected: list[str] = []
    files = sorted(by_file.keys())
    idx = 0
    while len(selected) < limit and files:
        progressed = False
        for f in files:
            if idx < len(by_file[f]):
                selected.append(by_file[f][idx])
                progressed = True
                if len(selected) >= limit:
                    break
        if not progressed:
            break
        idx += 1
    return selected


def _build_git_diff_from_edits(
    base_repo: Path,
    bp: FeatureBlueprint,
) -> str:
    """Apply blueprint edits to a temporary copy of base_repo and capture clean `git diff`."""
    with tempfile.TemporaryDirectory(prefix=f"diff_{bp.slug}_") as tmp_dir:
        work = Path(tmp_dir) / "repo"
        shutil.copytree(base_repo, work, dirs_exist_ok=True)
        for edit in bp.edits:
            fpath = work / edit.rel_path
            text = fpath.read_text(encoding="utf-8")
            if edit.target not in text:
                raise RuntimeError(
                    f"Blueprint {bp.task_id}: target snippet not found in {edit.rel_path}"
                )
            updated = text.replace(edit.target, edit.replacement, 1)
            fpath.write_bytes(updated.replace("\r\n", "\n").encode("utf-8"))

        proc = subprocess.run(
            ["git", "diff", "--no-color"],
            cwd=str(work),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
        return proc.stdout


def generate_builtin_tasks(analysis: RepoAnalysis) -> list[TaskSpec]:
    """Synthesize 5 distinct, verified feature tasks across all 5 categories."""
    base_repo = Path(analysis.local_path)
    p2p = _sample_pass_to_pass(analysis, limit=12)
    specs: list[TaskSpec] = []

    for bp in BLUEPRINTS:
        fix_patch = _build_git_diff_from_edits(base_repo, bp)
        fail_to_pass = [f"{bp.test_file_name}::{name}" for name in bp.fail_to_pass_names]
        spec = TaskSpec(
            task_id=bp.task_id,
            slug=bp.slug,
            title=bp.title,
            category=bp.category,
            target_files=bp.target_files,
            instruction_md=bp.instruction_md,
            fix_patch=fix_patch,
            test_file_name=Path(bp.test_file_name).name,
            test_code=bp.test_code,
            fail_to_pass=fail_to_pass,
            pass_to_pass=p2p,
            harbor_config=HarborConfig(
                repo=analysis.repo_url,
                base_commit=analysis.base_commit,
                tags=["python", "cli", "click", bp.category.value],
            ),
        )
        ok, notes = check_security_and_scope(spec)
        spec.security_checked = ok
        spec.security_notes = notes
        if not ok:
            raise RuntimeError(f"Task {spec.task_id} failed security check: {notes}")
        specs.append(spec)

    return specs


def _call_llm(provider: str, system_prompt: str, user_prompt: str) -> str:
    """Call configured LLM provider (anthropic, openai, gemini) via HTTPS REST."""
    provider = provider.lower().strip()
    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set")
        model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": model,
                "max_tokens": 4096,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
            timeout=120.0,
        )
        resp.raise_for_status()
        return resp.json()["content"][0]["text"]

    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set")
        model = os.getenv("OPENAI_MODEL", "gpt-4o")
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.2,
            },
            timeout=120.0,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    if provider == "gemini":
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set")
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-pro")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        resp = httpx.post(
            url,
            json={
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"parts": [{"text": user_prompt}]}],
            },
            timeout=120.0,
        )
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]

    raise ValueError(f"Unsupported LLM provider: {provider}")


def _has_api_key(provider: str) -> bool:
    p = provider.lower().strip()
    if p == "anthropic":
        return bool(os.getenv("ANTHROPIC_API_KEY", "").strip())
    if p == "openai":
        return bool(os.getenv("OPENAI_API_KEY", "").strip())
    if p == "gemini":
        return bool(os.getenv("GEMINI_API_KEY", "").strip())
    return False


def _extract_json_block(text: str) -> dict | list:
    """Extract JSON object or array from an LLM response."""
    match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    raw = match.group(1).strip() if match else text.strip()
    return json.loads(raw)


def generate_tasks(
    analysis: RepoAnalysis,
    llm_provider: str = "builtin",
) -> list[TaskSpec]:
    """Generate 5 substantively different feature tasks using LLM or builtin mode."""
    provider = llm_provider.lower().strip()
    if provider == "builtin" or not _has_api_key(provider):
        return generate_builtin_tasks(analysis)

    # Multi-stage LLM pipeline
    ast_overview = "\n".join(
        f"- {m.path} ({m.line_count} lines): classes={m.classes[:5]}, funcs={m.functions[:6]}"
        for m in analysis.modules
    )
    categories_desc = "\n".join(
        f"{i+1}. {cat.value}: {CATEGORY_LABELS[cat]}"
        for i, cat in enumerate(FeatureCategory)
    )

    stage1_prompt = (
        f"Target repository: {analysis.repo_url} (tag {analysis.base_tag}, commit {analysis.base_commit}).\n"
        f"Module AST Summary:\n{ast_overview}\n\n"
        f"Propose 5 distinct, non-bugfix, non-trivial NEW features, one for each category:\n{categories_desc}\n\n"
        "Return a JSON array of 5 objects with keys: "
        "`slug`, `title`, `category` (exact enum value), `target_files` (list of src/click/*.py paths), `summary`."
    )
    proposals_raw = _call_llm(
        provider,
        "You are a senior Python library architect designing Harbor benchmark feature tasks for pallets/click.",
        stage1_prompt,
    )
    proposals = _extract_json_block(proposals_raw)
    p2p = _sample_pass_to_pass(analysis, limit=12)
    base_repo = Path(analysis.local_path)
    specs: list[TaskSpec] = []

    for idx, prop in enumerate(proposals[:5], start=1):
        slug = re.sub(r"[^a-z0-9_]+", "_", prop["slug"].lower()).strip("_")
        task_id = f"task_{idx:02d}_{slug}"
        category = FeatureCategory(prop["category"])
        target_files = prop["target_files"]
        file_snippets = "\n\n".join(
            f"### {tf}\n```python\n{(base_repo / tf).read_text(encoding='utf-8')[:12000]}\n```"
            for tf in target_files
            if (base_repo / tf).exists()
        )

        stage2_prompt = (
            f"Implement feature '{prop['title']}' ({category.value}) for pallets/click.\n"
            f"Summary: {prop['summary']}\n\n"
            f"Relevant source files:\n{file_snippets}\n\n"
            "Return a JSON object with:\n"
            "- `instruction_md`: detailed developer specification (DO NOT mention test filenames or solution files)\n"
            "- `fix_patch`: valid unified git diff against base_commit modifying src/click/ files\n"
            "- `test_code`: complete pytest suite using click.testing.CliRunner\n"
            "- `test_names`: list of pytest function names in test_code"
        )
        gen_raw = _call_llm(
            provider,
            "You are an expert Python engineer. Output valid JSON only.",
            stage2_prompt,
        )
        gen = _extract_json_block(gen_raw)
        test_file_name = f"test_feature_{slug}.py"
        fail_to_pass = [f"tests/{test_file_name}::{name}" for name in gen["test_names"]]
        spec = TaskSpec(
            task_id=task_id,
            slug=slug,
            title=prop["title"],
            category=category,
            target_files=target_files,
            instruction_md=gen["instruction_md"],
            fix_patch=gen["fix_patch"],
            test_file_name=test_file_name,
            test_code=gen["test_code"],
            fail_to_pass=fail_to_pass,
            pass_to_pass=p2p,
            harbor_config=HarborConfig(
                repo=analysis.repo_url,
                base_commit=analysis.base_commit,
                tags=["python", "cli", "click", category.value],
            ),
        )
        ok, notes = check_security_and_scope(spec)
        spec.security_checked = ok
        spec.security_notes = notes
        if not ok:
            raise RuntimeError(f"Generated task {task_id} failed security check: {notes}")
        specs.append(spec)

    return specs


def repair_task(spec: TaskSpec, error_trace: str, llm_provider: str = "builtin") -> TaskSpec:
    """Self-repair a failing TaskSpec using the validation failure trace."""
    provider = llm_provider.lower().strip()
    if provider == "builtin" or not _has_api_key(provider):
        return spec

    prompt = (
        f"The Harbor validation for task `{spec.task_id}` ({spec.title}) failed.\n"
        f"Error trace:\n```\n{error_trace}\n```\n\n"
        f"Current `fix_patch`:\n```diff\n{spec.fix_patch}\n```\n\n"
        f"Current `test_code`:\n```python\n{spec.test_code}\n```\n\n"
        "Return a JSON object with repaired `fix_patch` and `test_code` so that "
        "nop reward is 0.0 and oracle reward is 1.0."
    )
    repaired_raw = _call_llm(
        provider,
        "You are debugging a Harbor benchmark task. Output valid JSON with keys fix_patch and test_code.",
        prompt,
    )
    repaired = _extract_json_block(repaired_raw)
    return spec.model_copy(
        update={
            "fix_patch": repaired.get("fix_patch", spec.fix_patch),
            "test_code": repaired.get("test_code", spec.test_code),
        }
    )
