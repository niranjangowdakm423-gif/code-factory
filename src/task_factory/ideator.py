"""Diverse feature ideation across 5 orthogonal Click subsystems with novelty checks."""

from __future__ import annotations

import json
import re
from typing import Any

from rich.console import Console

from task_factory.llm_client import LLMClient
from task_factory.schemas import (
    AXIS_DESCRIPTIONS,
    FeatureSpec,
    RepoManifest,
    VariationAxis,
)

console = Console()

IDEATOR_SYSTEM_PROMPT = """You are a principal Python library architect designing realistic, high-quality
feature-development benchmark tasks for `pallets/click` (a CLI toolkit).

Strict Rules:
1. Every task MUST be a **new feature** or **substantive behavior extension** — NEVER a bug fix, refactor, or cosmetic rename.
2. Proposed features MUST NOT already exist upstream in `pallets/click` at this commit.
3. Each task MUST be cleanly implementable in 1–3 files under `src/click/` with ~40–180 lines of clean Python,
   zero new third-party dependencies, and 100% backwards compatibility with all existing Click tests.
4. Every task MUST have an unambiguous, concrete public API contract (exact class/method/parameter names,
   default values, error types, and edge-case rules) so an independent developer reading only the spec
   can implement it identically.
5. Tasks must NEVER require network access, real credentials, or external system binaries.
6. Return valid JSON only.
"""


def _sanitize_task_id(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", raw.lower()).strip("-")
    if not slug.startswith("click-"):
        slug = f"click-{slug}"
    return slug[:60]


def _manifest_summary_text(manifest: RepoManifest) -> str:
    lines = [
        f"Repository: {manifest.repo_name} (tag {manifest.base_tag}, commit {manifest.base_commit[:12]})",
        f"Existing test files: {', '.join(manifest.test_files)}",
        "Modules under src/click/:",
    ]
    for mod in manifest.modules:
        cls_str = "; ".join(mod.classes[:10]) if mod.classes else "none"
        fn_str = ", ".join(mod.functions[:15]) if mod.functions else "none"
        lines.append(f"- {mod.path} ({mod.line_count} lines) | Classes: {cls_str} | Funcs: {fn_str}")
    return "\n".join(lines)


def _check_novelty_and_validity(
    spec: FeatureSpec,
    manifest: RepoManifest,
    seen_ids: set[str],
    seen_titles: set[str],
) -> list[str]:
    """Return a list of validation issues (empty list means valid)."""
    issues: list[str] = []
    valid_src_paths = {m.path for m in manifest.modules}
    valid_test_paths = set(manifest.test_files)
    existing_symbols = set(manifest.public_symbols)

    if spec.task_id in seen_ids:
        issues.append(f"Duplicate task_id: {spec.task_id}")
    if spec.title.lower() in seen_titles:
        issues.append(f"Duplicate title: {spec.title}")

    for tf in spec.target_files:
        if tf not in valid_src_paths:
            issues.append(f"Invalid target_file not in src/click/: {tf}")

    if not spec.target_files:
        issues.append("target_files must not be empty")

    for rf in spec.regression_test_files:
        if rf not in valid_test_paths:
            issues.append(f"Invalid regression_test_file: {rf}")

    # Check if any newly proposed top-level symbol already exists in click
    for sym in spec.new_public_symbols:
        if sym in existing_symbols:
            issues.append(f"Proposed new symbol '{sym}' already exists upstream in pallets/click")

    lowered = f"{spec.title} {spec.behavioral_summary}".lower()
    if any(kw in lowered for kw in ("fix bug", "bugfix", "fix crash", "fix issue")):
        issues.append("Task appears to be a bug fix rather than a new feature")

    return issues


def ideate_single_axis(
    llm: LLMClient,
    manifest: RepoManifest,
    axis: VariationAxis,
    prior_specs: list[FeatureSpec],
    extra_guidance: str = "",
    max_attempts: int = 2,
) -> FeatureSpec:
    """Ideate a single novel FeatureSpec for a specific orthogonal axis."""
    manifest_text = _manifest_summary_text(manifest)
    axis_meta = AXIS_DESCRIPTIONS[axis]
    seen_ids = {s.task_id for s in prior_specs}
    seen_titles = {s.title.lower() for s in prior_specs}
    prior_summary = (
        "\n".join(
            f"- {s.task_id} ({s.axis.value}): {s.title} -> {s.behavioral_summary}"
            for s in prior_specs
        )
        or "None yet."
    )

    feedback = ""
    for attempt in range(1, max_attempts + 1):
        user_prompt = f"""{manifest_text}

Already selected or previously failed tasks (your new task MUST be completely distinct in behavior, API, and user workflow):
{prior_summary}

Target Subsystem Axis: `{axis.value}` — {axis_meta['label']}
Suggested primary files: {', '.join(axis_meta['primary_files'])}
Suggested regression test files: {', '.join(axis_meta['regression_tests'])}
Axis guidance: {axis_meta['guidance']}
{f'Additional constraint: {extra_guidance}' if extra_guidance else ''}
{f'Previous attempt had issues to fix: {feedback}' if feedback else ''}

Return a single JSON object with exact keys:
{{
  "task_id": "click-<short-kebab-name>",
  "title": "Concise realistic feature title",
  "behavioral_summary": "2-3 sentences describing the new behavior and why CLI authors want it",
  "target_files": ["src/click/..."],
  "new_public_symbols": ["NewClassOrParamOrMethodName"],
  "public_api_contract": "Exact Python signatures, parameter names, defaults, return types, exceptions, and interaction rules",
  "edge_cases": ["Edge case 1", "Edge case 2", "Edge case 3", "Edge case 4"],
  "acceptance_criteria": ["Concrete testable requirement 1", "Requirement 2", "Requirement 3", "Requirement 4"],
  "regression_test_files": ["tests/test_...py"],
  "difficulty": "medium"
}}"""
        data: dict[str, Any] = llm.chat_json(IDEATOR_SYSTEM_PROMPT, user_prompt, temperature=0.45)
        data["axis"] = axis.value
        data["task_id"] = _sanitize_task_id(str(data.get("task_id", f"click-{axis.value}")))
        if not data.get("regression_test_files"):
            data["regression_test_files"] = axis_meta["regression_tests"]

        valid_tests = set(manifest.test_files)
        filtered_reg = [f for f in data["regression_test_files"] if f in valid_tests]
        data["regression_test_files"] = filtered_reg or [
            f for f in axis_meta["regression_tests"] if f in valid_tests
        ]

        spec = FeatureSpec.model_validate(data)
        issues = _check_novelty_and_validity(spec, manifest, seen_ids, seen_titles)
        if not issues:
            console.print(f"  [green]Accepted:[/green] {spec.task_id} — {spec.title}")
            return spec

        feedback = "; ".join(issues)
        console.print(
            f"  [yellow]Attempt {attempt} rejected ({feedback}); retrying...[/yellow]"
        )

    raise RuntimeError(
        f"Failed to ideate a valid feature for axis {axis.value} after "
        f"{max_attempts} attempts: {feedback}"
    )


def ideate_features(
    llm: LLMClient,
    manifest: RepoManifest,
    num_tasks: int = 5,
    max_attempts_per_axis: int = 2,
) -> list[FeatureSpec]:
    """Generate `num_tasks` substantively distinct FeatureSpecs across orthogonal axes."""
    all_axes = list(VariationAxis)
    selected_axes = all_axes[:num_tasks]

    accepted: list[FeatureSpec] = []
    for idx, axis in enumerate(selected_axes, start=1):
        axis_meta = AXIS_DESCRIPTIONS[axis]
        console.print(
            f"[cyan]Ideating task {idx}/{len(selected_axes)} "
            f"[{axis.value}: {axis_meta['label']}]...[/cyan]"
        )
        spec = ideate_single_axis(
            llm=llm,
            manifest=manifest,
            axis=axis,
            prior_specs=accepted,
            max_attempts=max_attempts_per_axis,
        )
        accepted.append(spec)

    return accepted
