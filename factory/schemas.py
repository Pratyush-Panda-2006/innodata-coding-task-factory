"""Pydantic schemas for Coding Task Factory."""

from __future__ import annotations

from enum import Enum
from pydantic import BaseModel, Field


class FeatureCategory(str, Enum):
    """Five distinct architectural categories enforced across generated tasks."""

    OPTION_VALIDATION = "option_validation"
    PARAM_TYPE_COERCION = "param_type_coercion"
    GROUP_ROUTING_HOOKS = "group_routing_hooks"
    CONTEXT_STATE_CONFIG = "context_state_config"
    HELP_FORMATTER_OUTPUT = "help_formatter_output"


CATEGORY_LABELS: dict[FeatureCategory, str] = {
    FeatureCategory.OPTION_VALIDATION: "Option / Parameter Validation & Mutual Exclusivity",
    FeatureCategory.PARAM_TYPE_COERCION: "ParamType Subclass & Type-Coercion Pipeline",
    FeatureCategory.GROUP_ROUTING_HOOKS: "Command Group Routing, Aliasing & Lifecycle Hooks",
    FeatureCategory.CONTEXT_STATE_CONFIG: "Context State Propagation & Env/Config Resolution",
    FeatureCategory.HELP_FORMATTER_OUTPUT: "Help Formatter & Structured CLI Output",
}


class ModuleSummary(BaseModel):
    """AST summary of a Python module in src/click/."""

    path: str
    classes: list[str] = Field(default_factory=list)
    functions: list[str] = Field(default_factory=list)
    line_count: int = 0
    docstring: str = ""


class RepoAnalysis(BaseModel):
    """Analysis result for the cloned target repository."""

    repo_url: str
    local_path: str
    base_tag: str
    base_commit: str
    python_version: str
    baseline_passed: int
    baseline_failed: int
    baseline_test_ids: list[str] = Field(default_factory=list)
    modules: list[ModuleSummary] = Field(default_factory=list)


class HarborConfig(BaseModel):
    """Metadata and resource configuration written to task.toml (Harbor v0.25.x)."""

    version: str = "1.0"
    repo: str = "https://github.com/pallets/click"
    base_commit: str
    language: str = "python"
    license: str = "BSD-3-Clause"
    difficulty: str = "medium"
    category: str = "feature-development"
    tags: list[str] = Field(default_factory=lambda: ["python", "cli", "click", "feature"])
    agent_timeout_sec: float = 600.0
    verifier_timeout_sec: float = 300.0
    cpus: int = 2
    memory_mb: int = 2048
    storage_mb: int = 10240


class TaskSpec(BaseModel):
    """Complete specification of a generated feature-development task."""

    task_id: str
    slug: str
    title: str
    category: FeatureCategory
    target_files: list[str]
    instruction_md: str
    fix_patch: str
    test_file_name: str
    test_code: str
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    harbor_config: HarborConfig
    security_checked: bool = False
    security_notes: list[str] = Field(default_factory=list)


class MutationResult(BaseModel):
    """Result of lightweight mutation testing on the patched lines."""

    passed: bool
    mutated_file: str
    mutated_line: int | None = None
    mutation_description: str
    tests_caught_fault: bool
    details: str = ""


class ValidationResult(BaseModel):
    """Validation outcome for nop vs oracle runs + mutation check."""

    task_id: str
    slug: str
    category: FeatureCategory
    nop_reward: float
    oracle_reward: float
    nop_passed_regression: int
    nop_total_regression: int
    nop_failed_feature: int
    nop_total_feature: int
    oracle_passed_regression: int
    oracle_total_regression: int
    oracle_passed_feature: int
    oracle_total_feature: int
    mutation_result: MutationResult
    harbor_mode: str = "local-verifier"
    repair_attempts: int = 0
    latency_sec: float = 0.0
    status: str = "FAILED"
    nop_log: str = ""
    oracle_log: str = ""
    errors: list[str] = Field(default_factory=list)


class PipelineRun(BaseModel):
    """End-to-end pipeline execution state and results."""

    run_id: str
    started_at: str
    finished_at: str | None = None
    status: str = "running"
    repo_url: str
    base_commit: str
    base_tag: str
    llm_provider: str
    baseline_tests_passed: int = 0
    tasks: list[TaskSpec] = Field(default_factory=list)
    validations: list[ValidationResult] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
