"""Assemble generated task artifacts into strict Harbor 0.25.x task packages."""

from __future__ import annotations

import json
import os
import stat
from pathlib import Path
from typing import Any

import tomli_w

from task_factory.schemas import GeneratedTaskArtifacts, RepoManifest

VERIFIER_RUN_TESTS_PY = r'''#!/usr/bin/env python3
"""Harbor verifier runner implementing the Track 1 reward formula.

Reward specification:
- If ANY pass_to_pass regression test fails -> reward = 0.0
- Else if ALL fail_to_pass feature tests pass -> reward = 1.0
- Else -> reward = passing_feature_tests / total_feature_tests
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
APP_DIR = Path("/app")
LOGS_DIR = Path("/logs/verifier")


def _run_node_ids(node_ids: list[str], env: dict[str, str]) -> dict[str, bool]:
    """Run pytest for a list of node IDs and return {node_id: passed}."""
    if not node_ids:
        return {}

    results: dict[str, bool] = {}
    # Run pytest with -v --tb=short and parse PASSED / FAILED lines,
    # falling back to individual runs only if collection crashes.
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-v", "--tb=short", *node_ids],
        cwd=str(APP_DIR),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    output = proc.stdout + "\n" + proc.stderr
    # Exit code 2 means pytest collection failed (e.g. ImportError on unpatched nop repo)
    if proc.returncode == 2 and " PASSED" not in output:
        return {node_id: False for node_id in node_ids}
    for node_id in node_ids:
        if f"{node_id} PASSED" in output:
            results[node_id] = True
        elif f"{node_id} FAILED" in output or f"{node_id} ERROR" in output:
            results[node_id] = False
        else:
            # Fallback: run single node ID for unambiguous exit code
            single = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", node_id],
                cwd=str(APP_DIR),
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            results[node_id] = single.returncode == 0
    return results


def compute_reward(
    fail_to_pass_results: dict[str, bool],
    pass_to_pass_results: dict[str, bool],
) -> float:
    """Compute Track 1 reward strictly per Hackathon specification."""
    if any(not passed for passed in pass_to_pass_results.values()):
        return 0.0
    total_f2p = len(fail_to_pass_results)
    if total_f2p == 0:
        return 0.0
    passed_f2p = sum(1 for passed in fail_to_pass_results.values() if passed)
    if passed_f2p == total_f2p:
        return 1.0
    return round(passed_f2p / total_f2p, 6)


def main() -> int:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)

    # Copy feature test file into /app/tests/test_feature.py
    src_feature = TESTS_DIR / "test_feature.py"
    dst_feature = APP_DIR / "tests" / "test_feature.py"
    shutil.copy2(src_feature, dst_feature)

    fail_to_pass: list[str] = json.loads(
        (TESTS_DIR / "fail_to_pass.json").read_text(encoding="utf-8")
    )
    pass_to_pass: list[str] = json.loads(
        (TESTS_DIR / "pass_to_pass.json").read_text(encoding="utf-8")
    )

    env = dict(os.environ)
    env["PYTHONPATH"] = str(APP_DIR / "src")

    p2p_results = _run_node_ids(pass_to_pass, env)
    f2p_results = _run_node_ids(fail_to_pass, env)

    reward = compute_reward(f2p_results, p2p_results)

    (LOGS_DIR / "reward.txt").write_text(f"{reward}\n", encoding="utf-8")
    report = {
        "reward": reward,
        "fail_to_pass": {
            "total": len(f2p_results),
            "passed": sum(1 for v in f2p_results.values() if v),
            "results": f2p_results,
        },
        "pass_to_pass": {
            "total": len(p2p_results),
            "passed": sum(1 for v in p2p_results.values() if v),
            "results": p2p_results,
        },
    }
    (LOGS_DIR / "results.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Verifier complete. Reward={reward}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''

VERIFIER_TEST_SH = """#!/usr/bin/env bash
set -euo pipefail

python3 /tests/run_tests.py
"""

ORACLE_SOLVE_SH = """#!/usr/bin/env bash
set -euo pipefail

cd /app
git apply /solution/solution.patch
"""


def _make_executable(path: Path) -> None:
    mode = path.stat().st_mode
    path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def render_dockerfile(manifest: RepoManifest) -> str:
    """Render environment/Dockerfile pinning pallets/click to exact base_commit."""
    return f"""FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \\
    PYTHONUNBUFFERED=1 \\
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \\
    git \\
    patch \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone {manifest.repo_url} /app \\
    && git checkout --force {manifest.base_commit} \\
    && git clean -fd

RUN pip install --upgrade pip \\
    && pip install -e . pytest

CMD ["bash"]
"""


def render_task_toml(artifacts: GeneratedTaskArtifacts, manifest: RepoManifest) -> str:
    """Render Harbor 0.25.x compatible task.toml with base_commit and metadata."""
    spec = artifacts.spec
    data: dict[str, Any] = {
        "version": "1.0",
        "metadata": {
            "author_name": "Innodata Track 1 Click Task Factory",
            "author_email": "task-factory@local",
            "difficulty": spec.difficulty,
            "category": "feature-development",
            "tags": ["python", "click", "cli", spec.axis.value],
            "repo": manifest.repo_name,
            "repo_url": manifest.repo_url,
            "base_commit": manifest.base_commit,
            "base_tag": manifest.base_tag,
            "license": manifest.license,
            "task_id": spec.task_id,
            "title": spec.title,
        },
        "verifier": {
            "timeout_sec": 300.0,
        },
        "agent": {
            "timeout_sec": 600.0,
        },
        "environment": {
            "build_timeout_sec": 600.0,
            "cpus": 2,
            "memory_mb": 2048,
            "storage_mb": 4096,
        },
    }
    return tomli_w.dumps(data)


def package_harbor_task(
    artifacts: GeneratedTaskArtifacts,
    manifest: RepoManifest,
    tasks_root: Path,
) -> Path:
    """Write a complete Harbor 0.25.x task package directory."""
    task_dir = tasks_root / artifacts.spec.task_id
    env_dir = task_dir / "environment"
    sol_dir = task_dir / "solution"
    tests_dir = task_dir / "tests"

    for d in (task_dir, env_dir, sol_dir, tests_dir):
        d.mkdir(parents=True, exist_ok=True)

    # 1. instruction.md
    (task_dir / "instruction.md").write_text(
        artifacts.instruction_md.strip() + "\n", encoding="utf-8"
    )

    # 2. task.toml
    (task_dir / "task.toml").write_text(
        render_task_toml(artifacts, manifest), encoding="utf-8"
    )

    # 3. environment/Dockerfile
    (env_dir / "Dockerfile").write_text(
        render_dockerfile(manifest), encoding="utf-8"
    )

    # 4. solution/
    (sol_dir / "solution.patch").write_text(
        artifacts.solution_patch, encoding="utf-8"
    )
    solve_sh = sol_dir / "solve.sh"
    solve_sh.write_text(ORACLE_SOLVE_SH, encoding="utf-8")
    _make_executable(solve_sh)

    # 5. tests/
    (tests_dir / "test_feature.py").write_text(
        artifacts.test_feature_py, encoding="utf-8"
    )
    (tests_dir / "fail_to_pass.json").write_text(
        json.dumps(artifacts.fail_to_pass, indent=2) + "\n", encoding="utf-8"
    )
    (tests_dir / "pass_to_pass.json").write_text(
        json.dumps(artifacts.pass_to_pass, indent=2) + "\n", encoding="utf-8"
    )
    run_tests_py = tests_dir / "run_tests.py"
    run_tests_py.write_text(VERIFIER_RUN_TESTS_PY, encoding="utf-8")
    _make_executable(run_tests_py)

    test_sh = tests_dir / "test.sh"
    test_sh.write_text(VERIFIER_TEST_SH, encoding="utf-8")
    _make_executable(test_sh)

    # Optional metadata snapshot for easy inspection/debugging (not read by agent)
    (task_dir / ".factory_spec.json").write_text(
        artifacts.spec.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    return task_dir
