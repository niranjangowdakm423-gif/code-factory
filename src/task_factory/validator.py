"""Automated Harbor 0.25.x Docker validation runner (nop + oracle)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from rich.console import Console

from task_factory.schemas import HarborRunOutcome

console = Console()


def check_harbor_and_docker() -> tuple[bool, str]:
    """Verify Docker daemon and Harbor CLI are available."""
    if not shutil.which("docker"):
        return False, "Docker CLI not found on PATH. Install Docker Engine to run Harbor validation."
    docker_info = subprocess.run(
        ["docker", "info"], text=True, capture_output=True, check=False
    )
    if docker_info.returncode != 0:
        return False, f"Docker daemon is not reachable:\n{docker_info.stderr.strip()}"

    harbor_bin = shutil.which("harbor") or str(Path(sys.executable).parent / "harbor")
    if not Path(harbor_bin).exists() and not shutil.which("harbor"):
        return False, "Harbor CLI not found. Install with `pip install 'harbor==0.25.*'`."
    return True, harbor_bin


def _extract_reward_from_output(out_dir: Path, stdout: str, stderr: str) -> float | None:
    """Locate reward from Harbor's output directory (reward.txt / result.json) or CLI stdout."""
    # 1. Check for verifier/reward.txt inside out_dir
    for reward_txt in sorted(out_dir.rglob("reward.txt")):
        raw = reward_txt.read_text(encoding="utf-8").strip()
        try:
            return float(raw)
        except ValueError:
            pass

    # 2. Check for result.json files written by Harbor
    for res_json in sorted(out_dir.rglob("result.json")):
        try:
            data = json.loads(res_json.read_text(encoding="utf-8"))
        except Exception:
            continue
        # Harbor trial result.json typically stores verifier_result.rewards.reward or mean_reward
        vr = data.get("verifier_result") or {}
        rewards = vr.get("rewards") or {}
        if isinstance(rewards, dict) and "reward" in rewards and rewards["reward"] is not None:
            return float(rewards["reward"])
        if "reward" in data and data["reward"] is not None:
            return float(data["reward"])

    # 3. Fallback: regex parse stdout
    combined = stdout + "\n" + stderr
    match = re.search(r"(?:reward|mean_reward)\s*[:=]\s*([0-9]+(?:\.[0-9]+)?)", combined, re.IGNORECASE)
    if match:
        return float(match.group(1))
    return None


def run_harbor_check(
    task_dir: Path,
    agent: str,
    expected_reward: float,
    out_dir: Path,
    harbor_bin: str = "harbor",
) -> HarborRunOutcome:
    """Execute exact Hackathon Harbor validation command for `nop` or `oracle`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        harbor_bin,
        "run",
        "-p",
        str(task_dir),
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
    ]
    cmd_str = " ".join(cmd)
    console.print(f"[cyan]Running Harbor {agent} check:[/cyan] {cmd_str}")

    start = time.monotonic()
    proc = subprocess.run(cmd, text=True, capture_output=True, check=False)
    duration = round(time.monotonic() - start, 2)

    # Save raw CLI logs for validation evidence
    (out_dir / f"{agent}_stdout.log").write_text(proc.stdout, encoding="utf-8")
    (out_dir / f"{agent}_stderr.log").write_text(proc.stderr, encoding="utf-8")

    reward = _extract_reward_from_output(out_dir, proc.stdout, proc.stderr)
    passed = reward is not None and abs(reward - expected_reward) < 1e-6

    error_summary = ""
    if not passed:
        error_summary = (
            f"Expected reward={expected_reward}, got reward={reward}, "
            f"exit_code={proc.returncode}. Tail stderr: {proc.stderr[-500:].strip()}"
        )
        console.print(f"  [red]Harbor {agent} FAILED:[/red] {error_summary}")
    else:
        console.print(
            f"  [green]Harbor {agent} PASSED:[/green] reward={reward} ({duration}s)"
        )

    return HarborRunOutcome(
        agent=agent,
        command=cmd_str,
        exit_code=proc.returncode,
        reward=reward,
        expected_reward=expected_reward,
        passed=passed,
        duration_sec=duration,
        output_dir=str(out_dir),
        error_summary=error_summary,
    )


def validate_task_with_harbor(
    task_dir: Path,
    harbor_runs_root: Path,
    harbor_bin: str = "harbor",
) -> tuple[HarborRunOutcome, HarborRunOutcome]:
    """Run both `nop` (expect 0.0) and `oracle` (expect 1.0) Harbor checks."""
    task_id = task_dir.name
    nop_outcome = run_harbor_check(
        task_dir=task_dir,
        agent="nop",
        expected_reward=0.0,
        out_dir=harbor_runs_root / task_id / "nop",
        harbor_bin=harbor_bin,
    )
    oracle_outcome = run_harbor_check(
        task_dir=task_dir,
        agent="oracle",
        expected_reward=1.0,
        out_dir=harbor_runs_root / task_id / "oracle",
        harbor_bin=harbor_bin,
    )
    return nop_outcome, oracle_outcome
