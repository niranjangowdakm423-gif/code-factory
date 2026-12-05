"""Pydantic schemas for the Coding Task Factory pipeline."""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class VariationAxis(str, Enum):
    """Five orthogonal Click subsystems ensuring substantive behavioral diversity."""

    OPTION_SEMANTICS = "option_semantics"
    TYPE_SYSTEM = "type_system"
    GROUP_LIFECYCLE = "group_lifecycle"
    HELP_DIAGNOSTICS = "help_diagnostics"
    COMPLETION_TESTING = "completion_testing"


AXIS_DESCRIPTIONS: dict[VariationAxis, dict[str, Any]] = {
    VariationAxis.OPTION_SEMANTICS: {
        "label": "Core Parameter & Option Semantics",
        "primary_files": ["src/click/decorators.py", "src/click/__init__.py"],
        "regression_tests": ["tests/test_options.py", "tests/test_command_decorators.py"],
        "guidance": (
            "Introduce a new public option-semantics decorator in `src/click/decorators.py` "
            "(and export it in `src/click/__init__.py`) built cleanly on Click's public Command/Option/Context APIs "
            "(e.g., declarative option constraint/validation decorator, deprecated-option decorator with warning/replacement, "
            "or scoped environment-variable prefix decorator for command options). "
            "Keep target_files strictly to `src/click/decorators.py` and `src/click/__init__.py`."
        ),
    },
    VariationAxis.TYPE_SYSTEM: {
        "label": "Type System & Value Coercion",
        "primary_files": ["src/click/types.py", "src/click/__init__.py"],
        "regression_tests": ["tests/test_types.py", "tests/test_options.py"],
        "guidance": (
            "Introduce a new ParamType or type-conversion behavior (e.g., structured/composite "
            "type parsing, range/unit coercion, strict pattern/mapping type) with clear "
            "BadParameter diagnostics and shell-completion integration."
        ),
    },
    VariationAxis.GROUP_LIFECYCLE: {
        "label": "Command Group Routing & Execution Lifecycle",
        "primary_files": ["src/click/core.py", "src/click/decorators.py"],
        "regression_tests": ["tests/test_command_decorators.py", "tests/test_context.py", "tests/test_chain.py"],
        "guidance": (
            "Introduce a new Group/Command/Context execution or dispatch capability "
            "(e.g., subcommand aliasing/suggestion policy, lifecycle hooks, fallback dispatch, "
            "or context-scoped execution controls)."
        ),
    },
    VariationAxis.HELP_DIAGNOSTICS: {
        "label": "Help Formatting, Exceptions & Terminal Output",
        "primary_files": ["src/click/formatting.py", "src/click/exceptions.py"],
        "regression_tests": ["tests/test_formatting.py", "tests/test_basic.py"],
        "guidance": (
            "Introduce a new help-formatting capability in `HelpFormatter` (`src/click/formatting.py`) "
            "(e.g., structured tables, bordered callout boxes, aligned key-value definition lists, or "
            "custom section headers/footers) OR enhanced error-diagnostics in `src/click/exceptions.py` "
            "(e.g., structured error hints, suggestion formatting, or JSON error serialization). "
            "Keep target_files focused on formatting.py and/or exceptions.py."
        ),
    },
    VariationAxis.COMPLETION_TESTING: {
        "label": "Shell Completion or CliRunner Testing Capabilities",
        "primary_files": ["src/click/shell_completion.py", "src/click/testing.py"],
        "regression_tests": ["tests/test_shell_completion.py", "tests/test_testing.py"],
        "guidance": (
            "Introduce a new capability in shell completion (e.g., completion filtering, "
            "metadata/grouping, custom completion directives) OR CliRunner testing "
            "(e.g., structured invocation history, env/filesystem snapshot assertions, "
            "or deterministic stream/timing controls)."
        ),
    },
}


class ModuleInfo(BaseModel):
    path: str
    line_count: int
    classes: list[str] = Field(default_factory=list)
    functions: list[str] = Field(default_factory=list)
    summary: str = ""


class RepoManifest(BaseModel):
    repo_name: str
    repo_url: str
    base_commit: str
    base_tag: str
    license: str
    modules: list[ModuleInfo] = Field(default_factory=list)
    test_files: list[str] = Field(default_factory=list)
    baseline_test_count: int = 0
    baseline_passed: bool = False
    public_symbols: list[str] = Field(default_factory=list)


class FeatureSpec(BaseModel):
    task_id: str = Field(..., description="Lowercase kebab-case unique identifier, e.g. click-option-groups")
    axis: VariationAxis
    title: str
    behavioral_summary: str
    target_files: list[str]
    new_public_symbols: list[str] = Field(default_factory=list)
    public_api_contract: str
    edge_cases: list[str]
    acceptance_criteria: list[str]
    regression_test_files: list[str]
    difficulty: str = "medium"


class GeneratedTaskArtifacts(BaseModel):
    spec: FeatureSpec
    instruction_md: str
    solution_patch: str
    test_feature_py: str
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    repair_attempts: int = 0
    local_precheck_passed: bool = False
    local_precheck_notes: list[str] = Field(default_factory=list)


class HarborRunOutcome(BaseModel):
    agent: str
    command: str
    exit_code: int
    reward: float | None = None
    expected_reward: float
    passed: bool = False
    duration_sec: float = 0.0
    output_dir: str = ""
    error_summary: str = ""


class MutantOutcome(BaseModel):
    mutant_id: str
    file_path: str
    line_number: int
    description: str
    killed: bool
    exit_code: int


class MutationReport(BaseModel):
    task_id: str
    total_mutants: int = 0
    killed_mutants: int = 0
    kill_rate: float = 0.0
    mutants: list[MutantOutcome] = Field(default_factory=list)


class TaskValidationReport(BaseModel):
    task_id: str
    title: str
    axis: str
    target_files: list[str]
    fail_to_pass_count: int
    pass_to_pass_count: int
    repair_attempts: int
    local_precheck_passed: bool
    nop_result: HarborRunOutcome | None = None
    oracle_result: HarborRunOutcome | None = None
    mutation_report: MutationReport | None = None
    package_dir: str


class FactoryReport(BaseModel):
    repo_name: str
    base_tag: str
    base_commit: str
    llm_provider: str
    llm_model: str
    total_llm_calls: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    tasks: list[TaskValidationReport] = Field(default_factory=list)
