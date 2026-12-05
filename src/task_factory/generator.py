"""Generate instruction.md, reference patch, and feature tests with isolated pre-check & LLM self-repair."""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from rich.console import Console

from task_factory.llm_client import LLMClient
from task_factory.schemas import FeatureSpec, GeneratedTaskArtifacts, RepoManifest

console = Console()

SPEC_WRITER_SYSTEM_PROMPT = """You are writing `instruction.md` for an AI coding benchmark task (Harbor framework) on `pallets/click`.

Rules:
- `instruction.md` is the ONLY file the evaluated coding agent sees.
- It MUST be completely self-contained, unambiguous, and specify:
  1. Goal & motivation (clear, realistic feature description)
  2. Exact public API specification (exact function/method/class/parameter names, types, defaults, return values, and exceptions)
  3. Detailed behavioral rules and interactions with existing Click features
  4. Explicit edge cases and error messages/types
  5. Concrete usage examples (CLI & Python)
  6. Acceptance criteria & how to verify locally with `pytest`
- Do NOT mention internal test filenames or leak the reference patch.
- Do NOT reference external URLs or network resources.
- Write clean, crisp GitHub-flavored Markdown.
"""

CODE_GEN_SYSTEM_PROMPT = """You are a senior Python maintainer implementing a new feature and comprehensive pytest suite for `pallets/click`.

Rules:
1. Follow Click's exact coding conventions, typing annotations, and backwards-compatibility guarantees.
2. Do NOT break any existing Click behavior or tests.
3. Output your edits and test file using EXACTLY these XML-style tags (no JSON escaping needed!):

<edit path="src/click/some_file.py">
<search>
exact verbatim existing lines from the file (must match uniquely!)
</search>
<replace>
exact replacement lines
</replace>
</edit>

(Repeat <edit> blocks for every surgical edit needed across target files.)

<test_file>
# Complete standalone pytest module for tests/test_feature.py
# Include 6-10 thorough tests covering happy paths, CliRunner invocations,
# edge cases, and error conditions of the NEW feature.
# IMPORTANT:
# - Do NOT include pure backwards-compatibility tests that don't use the new feature
#   (existing Click regression tests already cover backwards compatibility).
# - Every single test MUST exercise the NEW feature so 100% of them FAIL on the unpatched repo.
# - Remember: Click's CliRunner().invoke() catches exceptions by default; pass catch_exceptions=False
#   if asserting with pytest.raises(...).
</test_file>

4. Do NOT wrap the XML tags in markdown code fences. Keep raw Python code directly inside <search>, <replace>, and <test_file>.
"""


def _parse_code_gen_response(raw: str) -> tuple[list[dict[str, str]], str]:
    """Parse <edit path="..."><search>...</search><replace>...</replace></edit> and <test_file>...</test_file>."""
    edits: list[dict[str, str]] = []
    # Split by <edit tags so a malformed tag in one block can NEVER bleed into the next block
    chunks = re.split(r'(?=<edit\s+path=")', raw)
    block_pattern = re.compile(
        r'^<edit\s+path="([^"]+)"\s*>\s*'
        r'<search>\r?\n?(.*?)\r?\n?</search>\s*'
        r'<replace>\r?\n?(.*?)\r?\n?</replace>\s*</edit>',
        flags=re.DOTALL,
    )
    for chunk in chunks:
        if not chunk.lstrip().startswith("<edit "):
            continue
        match = block_pattern.match(chunk.lstrip())
        if not match:
            continue
        search_txt = match.group(2)
        replace_txt = match.group(3)
        # Reject any block that still contains stray XML delimiter tags
        if any(tag in replace_txt for tag in ("<edit ", "</edit>", "<search>", "</search>", "<replace>")):
            continue
        edits.append(
            {
                "path": match.group(1).strip(),
                "search": search_txt,
                "replace": replace_txt,
            }
        )

    test_match = re.search(
        r"<test_file>\r?\n?(.*?)\r?\n?</test_file>",
        raw,
        flags=re.DOTALL,
    )
    test_py = test_match.group(1).strip() + "\n" if test_match else ""
    return edits, test_py


def _run(cmd: list[str], cwd: Path, check: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        text=True,
        capture_output=True,
        check=check,
    )


def _read_target_context(repo_dir: Path, target_files: list[str], max_chars_per_file: int = 160000) -> str:
    """Read target source files verbatim so LLM <search> blocks match exactly."""
    chunks: list[str] = []
    for rel in target_files:
        path = repo_dir / rel
        if not path.exists():
            continue
        content = path.read_text(encoding="utf-8")
        if len(content) > max_chars_per_file:
            # Keep head + tail to stay within free-tier context windows while preserving exports/imports
            head = content[: max_chars_per_file // 2]
            tail = content[-(max_chars_per_file // 2) :]
            content = f"{head}\n# ... [middle truncated for context window] ...\n{tail}"
        chunks.append(f"=== FILE: {rel} ===\n{content}\n=== END FILE: {rel} ===")
    return "\n\n".join(chunks)


def _apply_search_replace_edits(worktree_dir: Path, file_edits: list[dict[str, str]]) -> list[str]:
    """Apply search/replace edits in-place in the temporary worktree. Returns list of errors."""
    errors: list[str] = []
    for i, edit in enumerate(file_edits):
        rel = edit.get("path", "")
        search = edit.get("search", "")
        replace = edit.get("replace", "")
        if not rel or not search:
            errors.append(f"Edit #{i}: missing 'path' or 'search'")
            continue
        file_path = worktree_dir / rel
        if not file_path.exists():
            errors.append(f"Edit #{i}: file not found: {rel}")
            continue
        text = file_path.read_text(encoding="utf-8")
        count = text.count(search)
        if count == 1:
            file_path.write_text(text.replace(search, replace, 1), encoding="utf-8")
            continue
        if count > 1:
            snippet = search[:120].replace("\n", "\\n")
            errors.append(f"Edit #{i} ({rel}): search text matched {count} times (must be unique): {snippet!r}")
            continue

        # Fallback: line-by-line trailing-whitespace-tolerant unique match
        file_lines = text.splitlines(keepends=True)
        search_lines = [ln.rstrip() for ln in search.splitlines()]
        matches: list[int] = []
        n = len(search_lines)
        if n > 0:
            for start_idx in range(0, len(file_lines) - n + 1):
                window = [file_lines[start_idx + j].rstrip() for j in range(n)]
                if window == search_lines:
                    matches.append(start_idx)
        if len(matches) == 1:
            idx = matches[0]
            rep_text = replace if replace.endswith("\n") else replace + "\n"
            new_lines = file_lines[:idx] + [rep_text] + file_lines[idx + n :]
            file_path.write_text("".join(new_lines), encoding="utf-8")
            continue

        snippet = search[:120].replace("\n", "\\n")
        # Help the LLM self-repair by locating the closest anchor line in the file
        hint = ""
        anchor_candidates = [ln.strip() for ln in search.splitlines() if len(ln.strip()) >= 12]
        for anchor in anchor_candidates[:3]:
            for line_idx, fline in enumerate(file_lines):
                if anchor in fline:
                    lo = max(0, line_idx - 5)
                    hi = min(len(file_lines), line_idx + 30)
                    excerpt = "".join(file_lines[lo:hi])
                    hint = f"\nExact verbatim lines around `{anchor}` in {rel} (lines {lo + 1}-{hi}):\n{excerpt}"
                    break
            if hint:
                break
        errors.append(f"Edit #{i} ({rel}): search text not found verbatim: {snippet!r}{hint}")
    return errors


def _collect_pytest_node_ids(worktree_dir: Path, test_paths: list[str], python_exe: str) -> list[str]:
    proc = _run([python_exe, "-m", "pytest", "--collect-only", "-q", *test_paths], cwd=worktree_dir)
    return [
        line.strip()
        for line in proc.stdout.splitlines()
        if "::" in line and not line.startswith("=")
    ]


def _run_local_precheck(
    repo_dir: Path,
    base_commit: str,
    spec: FeatureSpec,
    file_edits: list[dict[str, str]],
    test_feature_py: str,
) -> tuple[bool, str, list[str], list[str], str]:
    """
    Validate edits & tests in an isolated temporary git worktree.

    Returns:
      (passed, solution_patch, fail_to_pass_ids, pass_to_pass_ids, diagnostic_message)
    """
    py = sys.executable
    tmp_root = Path(tempfile.mkdtemp(prefix=f"tf-{spec.task_id}-"))
    worktree = tmp_root / "repo"

    try:
        add_proc = _run(
            ["git", "worktree", "add", "--detach", str(worktree), base_commit],
            cwd=repo_dir,
        )
        if add_proc.returncode != 0:
            return False, "", [], [], f"git worktree add failed: {add_proc.stderr}"

        # Put PYTHONPATH=worktree/src so pytest imports click from THIS worktree, not repo_dir!
        env_cmd_prefix = [py, "-m", "pytest"]

        def run_pytest(args: list[str]) -> subprocess.CompletedProcess[str]:
            env = dict(**__import__("os").environ)
            env["PYTHONPATH"] = str(worktree / "src")
            return subprocess.run(
                env_cmd_prefix + args,
                cwd=str(worktree),
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )

        # 1. Apply reference implementation edits & verify Python syntax
        edit_errors = _apply_search_replace_edits(worktree, file_edits)
        if edit_errors:
            return False, "", [], [], "Edit application errors:\n" + "\n".join(edit_errors)

        import ast as _ast
        for edit in file_edits:
            rel = edit.get("path", "")
            if rel.endswith(".py"):
                p = worktree / rel
                if p.exists():
                    try:
                        _ast.parse(p.read_text(encoding="utf-8"), filename=rel)
                    except SyntaxError as exc:
                        return False, "", [], [], f"SyntaxError in edited {rel} line {exc.lineno}: {exc.msg}"

        diff_proc = _run(["git", "diff", "--", "src/"], cwd=worktree)
        solution_patch = diff_proc.stdout
        if not solution_patch.strip():
            return False, "", [], [], "Generated solution.patch is empty (no changes under src/)."

        # 2. Write test_feature.py & collect fail_to_pass on the PATCHED worktree
        feature_test_path = worktree / "tests" / "test_feature.py"
        feature_test_path.write_text(test_feature_py, encoding="utf-8")

        collect_feat = run_pytest(["--collect-only", "-q", "tests/test_feature.py"])
        if collect_feat.returncode != 0:
            return (
                False,
                solution_patch,
                [],
                [],
                f"Feature test collection failed on patched repo:\n{collect_feat.stdout[-2000:]}\n{collect_feat.stderr[-500:]}",
            )
        fail_to_pass = [
            line.strip()
            for line in collect_feat.stdout.splitlines()
            if "::" in line and not line.startswith("=")
        ]
        if len(fail_to_pass) < 4:
            return (
                False,
                solution_patch,
                fail_to_pass,
                [],
                f"Expected at least 4 feature tests, only collected {len(fail_to_pass)}.",
            )

        # 3. Oracle pre-check on PATCHED repo: feature tests + regression tests MUST ALL PASS
        oracle_feat = run_pytest(["-v", "--tb=short", "tests/test_feature.py"])
        if oracle_feat.returncode != 0:
            return (
                False,
                solution_patch,
                fail_to_pass,
                [],
                f"Oracle feature tests failed:\n{oracle_feat.stdout[-4500:]}\n{oracle_feat.stderr[-500:]}",
            )

        reg_files = [f for f in spec.regression_test_files if (worktree / f).exists()]
        if not reg_files:
            reg_files = ["tests/test_basic.py"]
        collect_reg = run_pytest(["--collect-only", "-q", *reg_files])
        pass_to_pass = [
            line.strip()
            for line in collect_reg.stdout.splitlines()
            if "::" in line and not line.startswith("=")
        ]
        oracle_reg = run_pytest(["-q", "--tb=short", *reg_files])
        if oracle_reg.returncode != 0:
            return (
                False,
                solution_patch,
                fail_to_pass,
                pass_to_pass,
                f"Oracle regression tests failed:\n{oracle_reg.stdout[-2500:]}\n{oracle_reg.stderr[-500:]}",
            )

        # 4. Revert src/ to UNPATCHED base_commit and run NOP pre-check
        _run(["git", "checkout", "--", "src/"], cwd=worktree, check=True)

        nop_feat = run_pytest(["-v", "--tb=short", "tests/test_feature.py"])
        if nop_feat.returncode == 0:
            return (
                False,
                solution_patch,
                fail_to_pass,
                pass_to_pass,
                "NOP pre-check failed: tests/test_feature.py PASSED on unpatched base_commit! "
                "Every feature test must fail before the patch is applied.",
            )
        # Partition tests/test_feature.py into true fail_to_pass vs pass_to_pass
        # (e.g., if a default/disabled-mode test passes on both unpatched and patched).
        passed_on_nop_set: set[str] = set()
        for line in nop_feat.stdout.splitlines():
            if " PASSED" in line and "tests/test_feature.py::" in line:
                node_id = line.strip().split(" PASSED")[0].strip()
                passed_on_nop_set.add(node_id)

        true_fail_to_pass = [nid for nid in fail_to_pass if nid not in passed_on_nop_set]
        if len(true_fail_to_pass) < 4:
            return (
                False,
                solution_patch,
                true_fail_to_pass,
                pass_to_pass,
                f"NOP pre-check failed: only {len(true_fail_to_pass)} feature tests failed on unpatched repo "
                f"(need at least 4). Already passing on nop:\n" + "\n".join(sorted(passed_on_nop_set)),
            )
        fail_to_pass = true_fail_to_pass
        # Keep any passing-on-nop tests as additional regression checks in pass_to_pass
        for extra_p2p in sorted(passed_on_nop_set):
            if extra_p2p not in pass_to_pass:
                pass_to_pass.append(extra_p2p)

        nop_reg = run_pytest(["-q", "--tb=short", *reg_files])
        if nop_reg.returncode != 0:
            return (
                False,
                solution_patch,
                fail_to_pass,
                pass_to_pass,
                f"Regression tests failed on unpatched repo:\n{nop_reg.stdout[-1500:]}",
            )

        return True, solution_patch, fail_to_pass, pass_to_pass, "Local pre-check passed (nop=fail, oracle=pass)."
    finally:
        _run(["git", "worktree", "remove", "--force", str(worktree)], cwd=repo_dir)
        shutil.rmtree(tmp_root, ignore_errors=True)


def generate_task_artifacts(
    llm: LLMClient,
    repo_dir: Path,
    manifest: RepoManifest,
    spec: FeatureSpec,
    max_repair_attempts: int = 3,
) -> GeneratedTaskArtifacts:
    """Generate instruction.md, solution.patch, and test_feature.py with automated self-repair."""
    console.print(f"[cyan]Generating artifacts for {spec.task_id} ({spec.title})...[/cyan]")

    # Step 1: Generate standalone instruction.md
    instruction_prompt = f"""Write `instruction.md` for this feature-development task on `pallets/click` (v{manifest.base_tag}).

Task ID: {spec.task_id}
Title: {spec.title}
Summary: {spec.behavioral_summary}
Public API Contract:
{spec.public_api_contract}

Edge Cases:
{chr(10).join(f'- {e}' for e in spec.edge_cases)}

Acceptance Criteria:
{chr(10).join(f'- {c}' for c in spec.acceptance_criteria)}

Target modules (for context): {', '.join(spec.target_files)}
"""
    instruction_md = llm.chat(SPEC_WRITER_SYSTEM_PROMPT, instruction_prompt, temperature=0.2)

    # Step 2: Load source files & generate implementation + tests with self-repair loop
    source_context = _read_target_context(repo_dir, spec.target_files)
    notes: list[str] = []
    last_error = ""
    last_edits: list[dict[str, str]] = []
    last_test_py = ""
    last_patch = ""
    fail_to_pass: list[str] = []
    pass_to_pass: list[str] = []

    for attempt in range(0, max_repair_attempts + 1):
        if attempt == 0:
            code_prompt = f"""Implement the feature described in `instruction.md` on `pallets/click` and write `tests/test_feature.py`.

--- instruction.md ---
{instruction_md}
--- end instruction.md ---

--- Relevant Repository Source Files ---
{source_context}
--- End Source Files ---

Respond using ONLY <edit path="..."><search>...</search><replace>...</replace></edit> blocks and a single <test_file>...</test_file> block."""
        else:
            first_line = (last_error.splitlines()[0] if last_error else "unknown")[:140]
            console.print(
                f"  [yellow]Self-repair attempt {attempt}/{max_repair_attempts} for {spec.task_id} "
                f"({first_line})...[/yellow]"
            )
            prev_edits_text = last_patch if last_patch.strip() else "\n".join(
                f"File: {e.get('path')}\nSEARCH:\n{e.get('search', '')[:400]}\nREPLACE:\n{e.get('replace', '')[:400]}"
                for e in last_edits[:6]
            )
            code_prompt = f"""Your previous implementation/tests for `{spec.task_id}` failed automated pre-check.

--- Failure Diagnostic ---
{last_error}
--- End Diagnostic ---

--- Your Previous Patch / Edits ---
{prev_edits_text[:12000]}
--- End Previous Patch / Edits ---

--- Your Previous tests/test_feature.py ---
{last_test_py[:12000]}
--- End Previous tests/test_feature.py ---

--- instruction.md ---
{instruction_md}
--- end instruction.md ---

--- Relevant Repository Source Files (ORIGINAL UNPATCHED) ---
{source_context}
--- End Source Files ---

Fix the exact bug shown in the diagnostic above and output the complete corrected <edit> blocks (applied to the ORIGINAL UNPATCHED source files) and <test_file> block.
Remember:
- Keep every <search> block concise (5-12 exact verbatim lines from the ORIGINAL UNPATCHED file) so it matches uniquely.
- Every test in <test_file> MUST fail on the unpatched repo and pass on the patched repo.
- All existing Click regression tests MUST continue to pass.
"""

        raw_response = llm.chat(CODE_GEN_SYSTEM_PROMPT, code_prompt, temperature=0.15, max_tokens=16384)
        last_edits, last_test_py = _parse_code_gen_response(raw_response)

        if not last_edits or not last_test_py.strip():
            diag = (
                f"Parser extracted {len(last_edits)} <edit> blocks and "
                f"{len(last_test_py.strip())} chars of <test_file>. "
                "You must provide at least one <edit> block and a complete <test_file> block."
            )
            notes.append(f"Attempt {attempt}: {diag}")
            last_error = diag
            continue

        passed, patch, f2p, p2p, diag = _run_local_precheck(
            repo_dir, manifest.base_commit, spec, last_edits, last_test_py
        )
        notes.append(f"Attempt {attempt}: {diag[:300]}")
        last_patch = patch
        fail_to_pass = f2p
        pass_to_pass = p2p
        last_error = diag

        if passed:
            console.print(
                f"  [green]Pre-check passed for {spec.task_id}[/green] "
                f"({len(fail_to_pass)} fail_to_pass, {len(pass_to_pass)} pass_to_pass, "
                f"repairs={attempt})"
            )
            return GeneratedTaskArtifacts(
                spec=spec,
                instruction_md=instruction_md,
                solution_patch=last_patch,
                test_feature_py=last_test_py,
                fail_to_pass=fail_to_pass,
                pass_to_pass=pass_to_pass,
                repair_attempts=attempt,
                local_precheck_passed=True,
                local_precheck_notes=notes,
            )

    console.print(f"  [red]Pre-check failed after {max_repair_attempts} repairs for {spec.task_id}.[/red]")
    return GeneratedTaskArtifacts(
        spec=spec,
        instruction_md=instruction_md,
        solution_patch=last_patch,
        test_feature_py=last_test_py,
        fail_to_pass=fail_to_pass,
        pass_to_pass=pass_to_pass,
        repair_attempts=max_repair_attempts,
        local_precheck_passed=False,
        local_precheck_notes=notes,
    )
