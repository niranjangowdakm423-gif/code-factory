"""Unit tests for the Click Coding Task Factory pipeline components."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from task_factory.llm_client import extract_json_object
from task_factory.mutator import _parse_patch_changed_lines, generate_ast_mutants
from task_factory.packager import package_harbor_task
from task_factory.schemas import (
    FeatureSpec,
    GeneratedTaskArtifacts,
    RepoManifest,
    VariationAxis,
)


def test_extract_json_object_handles_fences_and_prose() -> None:
    raw = 'Here is the result:\n```json\n{"task_id": "click-demo", "count": 5}\n```\nDone!'
    assert extract_json_object(raw) == {"task_id": "click-demo", "count": 5}


def test_parse_patch_changed_lines() -> None:
    patch = """diff --git a/src/click/types.py b/src/click/types.py
--- a/src/click/types.py
+++ b/src/click/types.py
@@ -10,3 +10,5 @@
 existing = 1
+added_one = 2
+added_two = 3
 existing = 4
"""
    changed = _parse_patch_changed_lines(patch)
    assert changed["src/click/types.py"] == {11, 12}


def test_generate_ast_mutants_targets_only_changed_lines() -> None:
    source = (
        "def unchanged(x):\n"
        "    if x == 1:\n"
        "        return True\n"
        "    return False\n"
        "\n"
        "def added_feature(val):\n"
        "    if val == 42:\n"
        "        return True\n"
        "    return False\n"
    )
    mutants = generate_ast_mutants(source, "src/click/types.py", {7, 8, 9}, max_mutants=5)
    assert len(mutants) >= 2
    assert all(m.line_number in {7, 8, 9} for m in mutants)
    assert all(m.mutated_source != source for m in mutants)


def test_package_harbor_task_structure_and_reward_formula(tmp_path: Path) -> None:
    manifest = RepoManifest(
        repo_name="pallets/click",
        repo_url="https://github.com/pallets/click.git",
        base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        base_tag="8.5.1",
        license="BSD-3-Clause",
    )
    spec = FeatureSpec(
        task_id="click-sample-feature",
        axis=VariationAxis.TYPE_SYSTEM,
        title="Sample ParamType",
        behavioral_summary="Adds a sample ParamType.",
        target_files=["src/click/types.py"],
        new_public_symbols=["SampleType"],
        public_api_contract="class SampleType(ParamType): ...",
        edge_cases=["Empty input"],
        acceptance_criteria=["Converts valid strings"],
        regression_test_files=["tests/test_types.py"],
    )
    artifacts = GeneratedTaskArtifacts(
        spec=spec,
        instruction_md="# Sample Feature\n\nImplement SampleType.",
        solution_patch="diff --git a/src/click/types.py b/src/click/types.py\n",
        test_feature_py="def test_sample():\n    assert True\n",
        fail_to_pass=["tests/test_feature.py::test_sample"],
        pass_to_pass=["tests/test_types.py::test_basic"],
        repair_attempts=0,
        local_precheck_passed=True,
    )

    task_dir = package_harbor_task(artifacts, manifest, tmp_path / "tasks")

    # Verify all required Harbor 0.25.x files exist
    assert (task_dir / "instruction.md").is_file()
    assert (task_dir / "task.toml").is_file()
    assert (task_dir / "environment" / "Dockerfile").is_file()
    assert (task_dir / "solution" / "solve.sh").is_file()
    assert (task_dir / "solution" / "solution.patch").is_file()
    assert (task_dir / "tests" / "test.sh").is_file()
    assert (task_dir / "tests" / "run_tests.py").is_file()
    assert (task_dir / "tests" / "test_feature.py").is_file()
    assert json.loads((task_dir / "tests" / "fail_to_pass.json").read_text()) == [
        "tests/test_feature.py::test_sample"
    ]
    assert json.loads((task_dir / "tests" / "pass_to_pass.json").read_text()) == [
        "tests/test_types.py::test_basic"
    ]

    # Verify base_commit is recorded in task.toml & Dockerfile
    toml_text = (task_dir / "task.toml").read_text()
    assert "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" in toml_text
    assert "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1" in (task_dir / "environment" / "Dockerfile").read_text()

    # Verify reward formula in generated tests/run_tests.py
    ns: dict[str, object] = {"__file__": str(task_dir / "tests" / "run_tests.py")}
    exec((task_dir / "tests" / "run_tests.py").read_text(), ns)
    compute_reward = ns["compute_reward"]
    assert compute_reward({"a": True, "b": True}, {"r1": True}) == 1.0
    assert compute_reward({"a": True, "b": False}, {"r1": True}) == 0.5
    assert compute_reward({"a": False, "b": False}, {"r1": True}) == 0.0
    assert compute_reward({"a": True, "b": True}, {"r1": False}) == 0.0
