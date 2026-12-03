"""Automated AST mutation testing to prove generated feature tests catch broken implementations."""

from __future__ import annotations

import ast
import copy
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from rich.console import Console

from task_factory.schemas import MutantOutcome, MutationReport

console = Console()


@dataclass
class MutantCandidate:
    file_path: str
    line_number: int
    description: str
    mutated_source: str


def _parse_patch_changed_lines(patch_text: str) -> dict[str, set[int]]:
    """Extract {relative_file_path: set_of_added_line_numbers} from a unified git diff."""
    changed: dict[str, set[int]] = {}
    current_file: str | None = None
    current_line = 0

    for raw_line in patch_text.splitlines():
        if raw_line.startswith("+++ b/"):
            current_file = raw_line[6:].strip()
            changed.setdefault(current_file, set())
        elif raw_line.startswith("@@ "):
            m = re.search(r"\+(\d+)", raw_line)
            if m:
                current_line = int(m.group(1))
        elif current_file is not None:
            if raw_line.startswith("+") and not raw_line.startswith("+++"):
                changed[current_file].add(current_line)
                current_line += 1
            elif raw_line.startswith("-") and not raw_line.startswith("---"):
                continue
            else:
                current_line += 1

    return changed


def generate_ast_mutants(
    source: str,
    rel_path: str,
    target_lines: set[int],
    max_mutants: int = 5,
) -> list[MutantCandidate]:
    """Generate targeted AST mutations strictly on lines introduced/modified by the patch."""
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError:
        return []

    mutants: list[MutantCandidate] = []
    nodes_to_mutate: list[tuple[int, str, int]] = []

    # Walk with node index so we can mutate a deep copy cleanly
    for idx, node in enumerate(ast.walk(tree)):
        lineno = getattr(node, "lineno", None)
        if lineno is None or lineno not in target_lines:
            continue

        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            op = node.ops[0]
            if isinstance(op, (ast.Eq, ast.NotEq, ast.Is, ast.IsNot, ast.In, ast.NotIn, ast.Lt, ast.Gt, ast.LtE, ast.GtE)):
                nodes_to_mutate.append((idx, f"Invert comparison operator at line {lineno}", lineno))
        elif isinstance(node, ast.If):
            nodes_to_mutate.append((idx, f"Negate if-condition at line {lineno}", lineno))
        elif isinstance(node, ast.BoolOp) and isinstance(node.op, (ast.And, ast.Or)):
            nodes_to_mutate.append((idx, f"Flip boolean operator (and/or) at line {lineno}", lineno))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            nodes_to_mutate.append((idx, f"Flip boolean constant {node.value} at line {lineno}", lineno))
        elif isinstance(node, ast.Return) and node.value is not None:
            nodes_to_mutate.append((idx, f"Replace return value with None at line {lineno}", lineno))

    seen_sources: set[str] = {source}
    mutated_lines: set[int] = set()
    # First pass: at most 1 mutant per distinct line for broad coverage
    ordered_nodes = sorted(nodes_to_mutate, key=lambda x: x[2])
    for pass_num in (1, 2):
        for target_idx, desc, lineno in ordered_nodes:
            if len(mutants) >= max_mutants:
                break
            if pass_num == 1 and lineno in mutated_lines:
                continue
            tree_copy = copy.deepcopy(tree)
            for cur_idx, node in enumerate(ast.walk(tree_copy)):
                if cur_idx != target_idx:
                    continue
                if isinstance(node, ast.Compare) and len(node.ops) == 1:
                    op = node.ops[0]
                    flip_map = {
                        ast.Eq: ast.NotEq,
                        ast.NotEq: ast.Eq,
                        ast.Is: ast.IsNot,
                        ast.IsNot: ast.Is,
                        ast.In: ast.NotIn,
                        ast.NotIn: ast.In,
                        ast.Lt: ast.GtE,
                        ast.GtE: ast.Lt,
                        ast.Gt: ast.LtE,
                        ast.LtE: ast.Gt,
                    }
                    new_op_cls = flip_map.get(type(op))
                    if new_op_cls:
                        node.ops[0] = new_op_cls()
                elif isinstance(node, ast.If):
                    node.test = ast.UnaryOp(op=ast.Not(), operand=node.test)
                elif isinstance(node, ast.BoolOp):
                    node.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
                elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
                    node.value = not node.value
                elif isinstance(node, ast.Return):
                    node.value = ast.Constant(value=None)
                break

            try:
                ast.fix_missing_locations(tree_copy)
                mutated = ast.unparse(tree_copy) + "\n"
            except Exception:
                continue

            if mutated not in seen_sources:
                seen_sources.add(mutated)
                mutated_lines.add(lineno)
                mutants.append(
                    MutantCandidate(
                        file_path=rel_path,
                        line_number=lineno,
                        description=desc,
                        mutated_source=mutated,
                    )
                )

    return mutants


def run_mutation_testing(
    repo_dir: Path,
    base_commit: str,
    task_dir: Path,
    max_mutants: int = 5,
) -> MutationReport:
    """Run AST mutation testing on a packaged Harbor task's solution.patch."""
    task_id = task_dir.name
    patch_path = (task_dir / "solution" / "solution.patch").resolve()
    test_feature_path = (task_dir / "tests" / "test_feature.py").resolve()

    patch_text = patch_path.read_text(encoding="utf-8")
    changed_lines_map = _parse_patch_changed_lines(patch_text)

    tmp_root = Path(tempfile.mkdtemp(prefix=f"mut-{task_id}-"))
    worktree = tmp_root / "repo"

    try:
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(worktree), base_commit],
            cwd=str(repo_dir),
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "apply", str(patch_path)],
            cwd=str(worktree),
            check=True,
            capture_output=True,
            text=True,
        )
        shutil.copy2(test_feature_path, worktree / "tests" / "test_feature.py")

        candidates: list[MutantCandidate] = []
        for rel_path, lines in changed_lines_map.items():
            if not rel_path.endswith(".py"):
                continue
            target_file = worktree / rel_path
            if not target_file.exists():
                continue
            src = target_file.read_text(encoding="utf-8")
            remaining = max_mutants - len(candidates)
            if remaining <= 0:
                break
            candidates.extend(generate_ast_mutants(src, rel_path, lines, max_mutants=remaining))

        env = dict(os.environ)
        env["PYTHONPATH"] = str(worktree / "src")

        outcomes: list[MutantOutcome] = []
        for i, cand in enumerate(candidates, start=1):
            target_file = worktree / cand.file_path
            original = target_file.read_text(encoding="utf-8")
            try:
                target_file.write_text(cand.mutated_source, encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, "-m", "pytest", "-q", "-x", "tests/test_feature.py"],
                    cwd=str(worktree),
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                killed = proc.returncode != 0
                outcomes.append(
                    MutantOutcome(
                        mutant_id=f"{task_id}-m{i}",
                        file_path=cand.file_path,
                        line_number=cand.line_number,
                        description=cand.description,
                        killed=killed,
                        exit_code=proc.returncode,
                    )
                )
            finally:
                target_file.write_text(original, encoding="utf-8")

        total = len(outcomes)
        killed_count = sum(1 for o in outcomes if o.killed)
        kill_rate = round((killed_count / total) * 100.0, 1) if total > 0 else 0.0
        console.print(
            f"  [cyan]Mutation testing ({task_id}):[/cyan] "
            f"{killed_count}/{total} mutants killed ({kill_rate}%)"
        )
        return MutationReport(
            task_id=task_id,
            total_mutants=total,
            killed_mutants=killed_count,
            kill_rate=kill_rate,
            mutants=outcomes,
        )
    finally:
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree)],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
            check=False,
        )
        shutil.rmtree(tmp_root, ignore_errors=True)
