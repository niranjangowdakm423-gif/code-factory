"""Generate machine-readable JSON and human-readable Markdown validation evidence reports."""

from __future__ import annotations

from pathlib import Path

from task_factory.schemas import FactoryReport


def write_validation_reports(report: FactoryReport, output_dir: Path) -> tuple[Path, Path]:
    """Write outputs/validation_report.json and outputs/VALIDATION_EVIDENCE.md."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "validation_report.json"
    md_path = output_dir / "VALIDATION_EVIDENCE.md"

    json_path.write_text(report.model_dump_json(indent=2) + "\n", encoding="utf-8")

    lines: list[str] = [
        "# Track 1 Validation Evidence Report",
        "",
        "## Run Metadata",
        f"- **Target Repository:** `{report.repo_name}`",
        f"- **Base Tag:** `{report.base_tag}`",
        f"- **Base Commit:** `{report.base_commit}`",
        f"- **LLM Provider / Model:** `{report.llm_provider}` / `{report.llm_model}`",
        f"- **LLM Usage:** {report.total_llm_calls} calls "
        f"({report.total_prompt_tokens:,} prompt tokens, "
        f"{report.total_completion_tokens:,} completion tokens)",
        "",
        "## Validation Matrix Summary",
        "",
        "| Task ID | Axis | Fail->Pass | Pass->Pass | Repairs | Local Pre-Check | Harbor `nop` | Harbor `oracle` | Mutation Kill Rate |",
        "| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for t in report.tasks:
        nop_str = (
            f"{t.nop_result.reward} ({'PASS' if t.nop_result.passed else 'FAIL'})"
            if t.nop_result
            else "PENDING (Docker)"
        )
        oracle_str = (
            f"{t.oracle_result.reward} ({'PASS' if t.oracle_result.passed else 'FAIL'})"
            if t.oracle_result
            else "PENDING (Docker)"
        )
        mut_str = (
            f"{t.mutation_report.killed_mutants}/{t.mutation_report.total_mutants} "
            f"({t.mutation_report.kill_rate}%)"
            if t.mutation_report
            else "N/A"
        )
        lines.append(
            f"| `{t.task_id}` | `{t.axis}` | {t.fail_to_pass_count} | {t.pass_to_pass_count} | "
            f"{t.repair_attempts} | {'PASS' if t.local_precheck_passed else 'FAIL'} | "
            f"{nop_str} | {oracle_str} | {mut_str} |"
        )

    lines.append("")
    lines.append("## Per-Task Details")
    lines.append("")
    for t in report.tasks:
        lines.append(f"### `{t.task_id}` — {t.title}")
        lines.append(f"- **Package Path:** `{t.package_dir}`")
        lines.append(f"- **Target Files:** {', '.join(f'`{f}`' for f in t.target_files)}")
        if t.nop_result:
            lines.append(f"- **Harbor `nop`:** `{t.nop_result.command}` -> reward `{t.nop_result.reward}` ({t.nop_result.duration_sec}s)")
            if t.nop_result.error_summary:
                lines.append(f"  - Error: {t.nop_result.error_summary}")
        if t.oracle_result:
            lines.append(f"- **Harbor `oracle`:** `{t.oracle_result.command}` -> reward `{t.oracle_result.reward}` ({t.oracle_result.duration_sec}s)")
            if t.oracle_result.error_summary:
                lines.append(f"  - Error: {t.oracle_result.error_summary}")
        if t.mutation_report and t.mutation_report.mutants:
            lines.append(
                f"- **Mutation Testing:** {t.mutation_report.killed_mutants}/"
                f"{t.mutation_report.total_mutants} killed ({t.mutation_report.kill_rate}%)"
            )
            for m in t.mutation_report.mutants:
                status = "KILLED" if m.killed else "SURVIVED"
                lines.append(f"  - `{m.mutant_id}` [{status}]: {m.file_path}:{m.line_number} — {m.description}")
        lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path
