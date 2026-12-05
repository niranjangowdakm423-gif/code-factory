#!/usr/bin/env python3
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
