"""Repository snapshot, baseline verification, and AST analysis for pallets/click."""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

from rich.console import Console

from task_factory.config import FactoryConfig
from task_factory.schemas import ModuleInfo, RepoManifest

console = Console()


def _run(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        check=check,
    )


def ensure_repo_at_commit(config: FactoryConfig) -> tuple[Path, str]:
    """Ensure local clone of pallets/click exists, is clean, and is checked out at base_commit."""
    repo_dir = config.repo_dir.resolve()

    if not (repo_dir / ".git").exists():
        repo_dir.parent.mkdir(parents=True, exist_ok=True)
        console.print(f"[cyan]Cloning {config.repo_url} -> {repo_dir}...[/cyan]")
        _run(["git", "clone", config.repo_url, str(repo_dir)])

    # Resolve desired commit (tag or full SHA)
    target_ref = config.base_commit or config.base_tag
    rev_check = _run(["git", "cat-file", "-t", target_ref], cwd=repo_dir, check=False)
    if rev_check.returncode != 0:
        _run(["git", "fetch", "--tags", "origin"], cwd=repo_dir)

    commit_sha = _run(
        ["git", "rev-parse", f"{target_ref}^{{commit}}"], cwd=repo_dir
    ).stdout.strip()
    if len(commit_sha) != 40:
        raise RuntimeError(f"Expected 40-char commit hash, got: {commit_sha!r}")

    # Checkout cleanly at base_commit
    _run(["git", "checkout", "--force", commit_sha], cwd=repo_dir)
    _run(["git", "clean", "-fd"], cwd=repo_dir)

    status = _run(["git", "status", "--porcelain"], cwd=repo_dir).stdout.strip()
    if status:
        raise RuntimeError(f"Repository is not clean at {commit_sha}:\n{status}")

    console.print(f"[green]Repository ready:[/green] {config.repo_name} @ {commit_sha}")
    return repo_dir, commit_sha


def verify_baseline_tests(repo_dir: Path, python_exe: str | None = None) -> tuple[bool, int]:
    """Install click editable into current/target env and verify baseline pytest passes."""
    py = python_exe or sys.executable
    console.print("[cyan]Installing target repo in editable mode & running baseline pytest...[/cyan]")
    _run([py, "-m", "pip", "install", "-q", "--no-deps", "-e", str(repo_dir)])

    proc = _run([py, "-m", "pytest", "-q", "--tb=short"], cwd=repo_dir, check=False)
    passed = proc.returncode == 0

    # Count collected tests from pytest output or --collect-only
    collect = _run(
        [py, "-m", "pytest", "--collect-only", "-q"], cwd=repo_dir, check=False
    )
    node_ids = [
        line.strip()
        for line in collect.stdout.splitlines()
        if "::" in line and not line.startswith("=")
    ]
    if not passed:
        console.print(f"[red]Baseline tests failed![/red]\n{proc.stdout[-1500:]}\n{proc.stderr[-500:]}")
    else:
        console.print(f"[green]Baseline pytest passed ({len(node_ids)} tests).[/green]")
    return passed, len(node_ids)


def analyze_repository(config: FactoryConfig, run_baseline: bool = True) -> tuple[Path, RepoManifest]:
    """Analyze pallets/click at base_commit and return (repo_dir, RepoManifest)."""
    repo_dir, commit_sha = ensure_repo_at_commit(config)

    baseline_passed = True
    baseline_test_count = 0
    if run_baseline:
        baseline_passed, baseline_test_count = verify_baseline_tests(repo_dir)
        if not baseline_passed:
            raise RuntimeError(
                f"Baseline test suite failed at {commit_sha}. "
                "Track 1 requires starting from a commit where all existing tests pass."
            )

    modules: list[ModuleInfo] = []
    public_symbols: set[str] = set()

    src_click_dir = repo_dir / "src" / "click"
    for py_file in sorted(src_click_dir.glob("*.py")):
        rel_path = py_file.relative_to(repo_dir).as_posix()
        source = py_file.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=rel_path)

        classes: list[str] = []
        functions: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                if not node.name.startswith("_"):
                    methods = [
                        item.name
                        for item in node.body
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and not item.name.startswith("_")
                    ]
                    classes.append(f"{node.name}({', '.join(methods[:12])})")
                    public_symbols.add(node.name)
                    for m in methods:
                        public_symbols.add(f"{node.name}.{m}")
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):
                    functions.append(node.name)
                    public_symbols.add(node.name)

        doc = (ast.get_docstring(tree) or "").strip().splitlines()
        summary = doc[0] if doc else ""
        modules.append(
            ModuleInfo(
                path=rel_path,
                line_count=len(source.splitlines()),
                classes=classes,
                functions=functions,
                summary=summary,
            )
        )

    test_files = sorted(
        p.relative_to(repo_dir).as_posix()
        for p in (repo_dir / "tests").glob("test_*.py")
    )

    manifest = RepoManifest(
        repo_name=config.repo_name,
        repo_url=config.repo_url,
        base_commit=commit_sha,
        base_tag=config.base_tag,
        license=config.repo_license,
        modules=modules,
        test_files=test_files,
        baseline_test_count=baseline_test_count,
        baseline_passed=baseline_passed,
        public_symbols=sorted(public_symbols),
    )
    return repo_dir, manifest
