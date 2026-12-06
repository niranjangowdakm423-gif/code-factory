"""Command-line interface for the pallets/click Coding Task Factory."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from task_factory.config import DEFAULT_BASE_COMMIT, DEFAULT_BASE_TAG, FactoryConfig
from task_factory.generator import generate_task_artifacts
from task_factory.ideator import ideate_features, ideate_single_axis
from task_factory.llm_client import LLMClient
from task_factory.mutator import run_mutation_testing
from task_factory.packager import package_harbor_task
from task_factory.repo_analyzer import analyze_repository, ensure_repo_at_commit
from task_factory.reporter import write_validation_reports
from task_factory.schemas import FactoryReport, FeatureSpec, TaskValidationReport
from task_factory.validator import check_harbor_and_docker, validate_task_with_harbor

console = Console()


def cmd_run(args: argparse.Namespace) -> int:
    config = FactoryConfig(
        base_tag=args.base_tag,
        base_commit=args.base_commit,
        repo_dir=Path(args.repo_dir),
        output_dir=Path(args.output_dir),
        num_tasks=args.num_tasks,
        max_repair_attempts=args.max_repairs,
        max_mutants_per_task=args.max_mutants,
        llm_provider=args.provider or "",
        llm_model=args.model or "",
    )

    llm = LLMClient(config)
    console.print(
        f"[bold green]Click Task Factory[/bold green] | "
        f"LLM: [cyan]{llm.provider}/{llm.model}[/cyan] | "
        f"Target: [cyan]{config.repo_name}@{config.base_tag}[/cyan]"
    )

    # Stage 1 & 2: Repo snapshot, baseline pytest, AST analysis
    repo_dir, manifest = analyze_repository(config, run_baseline=not args.skip_baseline)
    config.output_dir.mkdir(parents=True, exist_ok=True)
    (config.output_dir / "repo_manifest.json").write_text(
        manifest.model_dump_json(indent=2) + "\n", encoding="utf-8"
    )

    # Load previous validation report if --resume is set
    prev_passed_by_axis: dict[str, TaskValidationReport] = {}
    prev_passed_by_id: dict[str, TaskValidationReport] = {}
    prev_llm_calls = 0
    prev_prompt_tokens = 0
    prev_completion_tokens = 0
    prev_report_path = config.output_dir / "validation_report.json"
    if args.resume and prev_report_path.exists():
        try:
            prev_data = FactoryReport.model_validate_json(
                prev_report_path.read_text(encoding="utf-8")
            )
            prev_llm_calls = prev_data.total_llm_calls
            prev_prompt_tokens = prev_data.total_prompt_tokens
            prev_completion_tokens = prev_data.total_completion_tokens
            for item in prev_data.tasks:
                if item.local_precheck_passed and Path(item.package_dir).exists():
                    prev_passed_by_id[item.task_id] = item
                    prev_passed_by_axis[item.axis] = item
        except Exception:
            pass

    # Stage 3: Diverse feature ideation (or load pre-ideated specs, skipping already-passed axes on --resume)
    if args.specs_file:
        raw_specs = json.loads(Path(args.specs_file).read_text(encoding="utf-8"))
        specs = [FeatureSpec.model_validate(item) for item in raw_specs][: config.num_tasks]
        console.print(f"[cyan]Loaded {len(specs)} pre-ideated specs from {args.specs_file}[/cyan]")
    else:
        from task_factory.schemas import VariationAxis

        specs = []
        for idx, axis in enumerate(list(VariationAxis)[: config.num_tasks], start=1):
            if axis.value in prev_passed_by_axis:
                reused_dir = Path(prev_passed_by_axis[axis.value].package_dir)
                spec_snap = reused_dir / ".factory_spec.json"
                if spec_snap.exists():
                    specs.append(FeatureSpec.model_validate_json(spec_snap.read_text(encoding="utf-8")))
                    continue
            console.print(f"[cyan]Ideating task {idx}/{config.num_tasks} [{axis.value}]...[/cyan]")
            specs.append(ideate_single_axis(llm, manifest, axis, prior_specs=specs))
        (config.output_dir / "ideated_specs.json").write_text(
            json.dumps([s.model_dump() for s in specs], indent=2) + "\n",
            encoding="utf-8",
        )

    # Check Docker/Harbor readiness once
    can_run_harbor = False
    harbor_bin = "harbor"
    if not args.skip_harbor:
        can_run_harbor, msg = check_harbor_and_docker()
        if can_run_harbor:
            harbor_bin = msg
        else:
            console.print(f"[yellow]Skipping Harbor Docker validation: {msg}[/yellow]")

    tasks_root = config.output_dir / "tasks"
    harbor_runs_root = config.output_dir / "harbor_runs"
    task_reports: list[TaskValidationReport] = []

    # Stages 4, 5, 6, 7 per task (with automatic re-ideation fallback on axis failure)
    all_seen_specs: list[FeatureSpec] = list(specs)
    for spec in specs:
        if spec.task_id in prev_passed_by_id:
            console.print(f"[green]Reusing already-passed task:[/green] {spec.task_id}")
            task_reports.append(prev_passed_by_id[spec.task_id])
            continue

        current_spec = spec
        artifacts = generate_task_artifacts(
            llm=llm,
            repo_dir=repo_dir,
            manifest=manifest,
            spec=current_spec,
            max_repair_attempts=config.max_repair_attempts,
        )
        reideate_round = 0
        while not artifacts.local_precheck_passed and reideate_round < 2:
            reideate_round += 1
            console.print(
                f"[yellow]Re-ideating axis {current_spec.axis.value} "
                f"(fallback round {reideate_round}/2)...[/yellow]"
            )
            current_spec = ideate_single_axis(
                llm=llm,
                manifest=manifest,
                axis=current_spec.axis,
                prior_specs=all_seen_specs,
                extra_guidance=(
                    "Prefer a clean, well-scoped feature in 1-2 smaller modules "
                    "(e.g., src/click/parser.py, src/click/formatting.py, src/click/exceptions.py, "
                    "src/click/termui.py, or src/click/decorators.py) rather than complex edits "
                    "across src/click/core.py."
                ),
            )
            all_seen_specs.append(current_spec)
            artifacts = generate_task_artifacts(
                llm=llm,
                repo_dir=repo_dir,
                manifest=manifest,
                spec=current_spec,
                max_repair_attempts=config.max_repair_attempts,
            )

        spec = current_spec
        task_dir = package_harbor_task(artifacts, manifest, tasks_root)

        nop_res = None
        oracle_res = None
        if can_run_harbor and artifacts.local_precheck_passed:
            nop_res, oracle_res = validate_task_with_harbor(
                task_dir=task_dir,
                harbor_runs_root=harbor_runs_root,
                harbor_bin=harbor_bin,
            )

        mut_report = None
        if not args.skip_mutation and artifacts.local_precheck_passed:
            mut_report = run_mutation_testing(
                repo_dir=repo_dir,
                base_commit=manifest.base_commit,
                task_dir=task_dir,
                max_mutants=config.max_mutants_per_task,
            )

        task_reports.append(
            TaskValidationReport(
                task_id=spec.task_id,
                title=spec.title,
                axis=spec.axis.value,
                target_files=spec.target_files,
                fail_to_pass_count=len(artifacts.fail_to_pass),
                pass_to_pass_count=len(artifacts.pass_to_pass),
                repair_attempts=artifacts.repair_attempts,
                local_precheck_passed=artifacts.local_precheck_passed,
                nop_result=nop_res,
                oracle_result=oracle_res,
                mutation_report=mut_report,
                package_dir=str(task_dir),
            )
        )

    # Stage 8: Emit reports
    report = FactoryReport(
        repo_name=manifest.repo_name,
        base_tag=manifest.base_tag,
        base_commit=manifest.base_commit,
        llm_provider=llm.stats.provider,
        llm_model=llm.stats.model,
        total_llm_calls=prev_llm_calls + llm.stats.calls,
        total_prompt_tokens=prev_prompt_tokens + llm.stats.prompt_tokens,
        total_completion_tokens=prev_completion_tokens + llm.stats.completion_tokens,
        tasks=task_reports,
    )
    json_path, md_path = write_validation_reports(report, config.output_dir)

    table = Table(title="Task Factory Summary")
    table.add_column("Task ID")
    table.add_column("Axis")
    table.add_column("Pre-Check")
    table.add_column("Harbor nop")
    table.add_column("Harbor oracle")
    table.add_column("Mutation")
    for t in task_reports:
        table.add_row(
            t.task_id,
            t.axis,
            "PASS" if t.local_precheck_passed else "FAIL",
            str(t.nop_result.reward) if t.nop_result else "SKIPPED",
            str(t.oracle_result.reward) if t.oracle_result else "SKIPPED",
            f"{t.mutation_report.kill_rate}%" if t.mutation_report else "SKIPPED",
        )
    console.print(table)
    console.print(f"[green]Reports written to:[/green] {json_path} and {md_path}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    ok, msg = check_harbor_and_docker()
    if not ok:
        console.print(f"[red]{msg}[/red]")
        return 1
    harbor_bin = msg
    tasks_dir = Path(args.tasks_dir)
    out_root = Path(args.output_dir) / "harbor_runs"

    task_dirs = sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "task.toml").exists())
    if not task_dirs:
        console.print(f"[red]No Harbor task directories found in {tasks_dir}[/red]")
        return 1

    all_ok = True
    results_by_id = {}
    for td in task_dirs:
        nop_res, oracle_res = validate_task_with_harbor(td, out_root, harbor_bin=harbor_bin)
        results_by_id[td.name] = (nop_res, oracle_res)
        if not (nop_res.passed and oracle_res.passed):
            all_ok = False

    # Update validation_report.json and VALIDATION_EVIDENCE.md if an existing report is present
    output_dir = Path(args.output_dir)
    report_path = output_dir / "validation_report.json"
    if report_path.exists():
        try:
            report = FactoryReport.model_validate_json(report_path.read_text(encoding="utf-8"))
            for item in report.tasks:
                if item.task_id in results_by_id:
                    item.nop_result, item.oracle_result = results_by_id[item.task_id]
            json_path, md_path = write_validation_reports(report, output_dir)
            console.print(f"[green]Updated reports:[/green] {json_path} and {md_path}")
        except Exception as exc:
            console.print(f"[yellow]Could not update validation reports: {exc}[/yellow]")

    return 0 if all_ok else 1


def cmd_mutate(args: argparse.Namespace) -> int:
    config = FactoryConfig(
        base_tag=args.base_tag,
        base_commit=args.base_commit,
        repo_dir=Path(args.repo_dir),
    )
    repo_dir, commit_sha = ensure_repo_at_commit(config)
    tasks_dir = Path(args.tasks_dir)
    task_dirs = sorted(p for p in tasks_dir.iterdir() if p.is_dir() and (p / "task.toml").exists())
    if not task_dirs:
        console.print(f"[red]No Harbor task directories found in {tasks_dir}[/red]")
        return 1

    results = []
    for td in task_dirs:
        rep = run_mutation_testing(repo_dir, commit_sha, td, max_mutants=args.max_mutants)
        results.append(rep.model_dump())

    out_path = Path(args.output_dir) / "mutation_report.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    console.print(f"[green]Mutation report saved to {out_path}[/green]")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="task-factory",
        description="Automated Coding Task Factory for pallets/click (Harbor 0.25.x)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Run the full task factory pipeline end-to-end")
    p_run.add_argument("--repo-dir", default="repos/click", help="Local clone directory for pallets/click")
    p_run.add_argument("--base-tag", default=DEFAULT_BASE_TAG, help="Release tag (default: 8.5.1)")
    p_run.add_argument("--base-commit", default=DEFAULT_BASE_COMMIT, help="Exact 40-char commit hash")
    p_run.add_argument("--output-dir", default="outputs", help="Output directory for tasks & reports")
    p_run.add_argument("--num-tasks", type=int, default=5, help="Number of distinct tasks to generate (1-5)")
    p_run.add_argument("--max-repairs", type=int, default=3, help="Max LLM self-repair attempts per task")
    p_run.add_argument("--max-mutants", type=int, default=5, help="Max AST mutants per task")
    p_run.add_argument("--provider", default="", help="LLM provider: gemini, groq, openrouter, custom")
    p_run.add_argument("--model", default="", help="Override default model name for the provider")
    p_run.add_argument("--specs-file", default="", help="Optional path to pre-ideated specs JSON")
    p_run.add_argument("--resume", action="store_true", help="Reuse tasks that already passed pre-check")
    p_run.add_argument("--skip-baseline", action="store_true", help="Skip initial full baseline pytest run")
    p_run.add_argument("--skip-harbor", action="store_true", help="Skip Harbor Docker nop/oracle checks")
    p_run.add_argument("--skip-mutation", action="store_true", help="Skip AST mutation testing")
    p_run.set_defaults(func=cmd_run)

    p_val = sub.add_parser("validate", help="Run Harbor nop + oracle Docker checks on generated tasks")
    p_val.add_argument("--tasks-dir", default="outputs/tasks", help="Directory containing Harbor task packages")
    p_val.add_argument("--output-dir", default="outputs", help="Directory for Harbor run logs")
    p_val.set_defaults(func=cmd_validate)

    p_mut = sub.add_parser("mutate", help="Run AST mutation testing on generated tasks")
    p_mut.add_argument("--repo-dir", default="repos/click", help="Local clone directory for pallets/click")
    p_mut.add_argument("--base-tag", default=DEFAULT_BASE_TAG)
    p_mut.add_argument("--base-commit", default=DEFAULT_BASE_COMMIT)
    p_mut.add_argument("--tasks-dir", default="outputs/tasks")
    p_mut.add_argument("--output-dir", default="outputs")
    p_mut.add_argument("--max-mutants", type=int, default=5)
    p_mut.set_defaults(func=cmd_mutate)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
