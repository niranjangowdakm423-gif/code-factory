# Technical Explanation — Track 1: Coding Task Factory (`pallets/click`)

## 1. System Architecture & Design Decisions
The pipeline is designed for **automated repeatability** over manual task crafting. Given a pinned commit of `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), it executes 8 deterministic stages:

1. **Repository Snapshot & Baseline Verification (`repo_analyzer.py`):**
   - Clones or resets `pallets/click` to the exact 40-character `base_commit` and verifies a clean git working tree.
   - Runs the upstream `pytest` suite to guarantee all existing tests pass before any task generation.
   - Parses `src/click/*.py` via Python's `ast` module to extract a compact `RepoManifest` (modules, public classes, methods, functions, and existing test files).
2. **5-Axis Diverse Feature Ideation (`ideator.py`):**
   - Prevents superficial rewording by assigning each of the 5 tasks to an **orthogonal architectural subsystem**:
     1. `option_semantics` (`core.py`, `decorators.py`, `parser.py`)
     2. `type_system` (`types.py`, `__init__.py`)
     3. `group_lifecycle` (`core.py`, `decorators.py`)
     4. `help_diagnostics` (`formatting.py`, `core.py`, `exceptions.py`)
     5. `completion_testing` (`shell_completion.py`, `testing.py`)
   - Enforces a **Novelty & Validity Gate** that rejects bug-fix proposals, invalid paths, duplicate titles/IDs, or newly proposed symbols that already exist in `pallets/click`.
3. **Self-Contained Spec & Implementation Generation (`generator.py`):**
   - Generates `instruction.md` first as a standalone public API specification (never leaking internal test filenames or patch details).
   - Generates surgical search/replace edits and `tests/test_feature.py`, then applies them in an isolated temporary `git worktree` at `base_commit` to produce a guaranteed-clean unified `solution.patch` via `git diff`.
4. **Local Pre-Check & Automated Self-Repair Loop (`generator.py`):**
   - Before invoking Docker, verifies in an isolated worktree that:
     - Every test in `tests/test_feature.py` fails on the unpatched `base_commit` (strict `fail_to_pass`).
     - Selected upstream regression tests pass on `base_commit` (`pass_to_pass`).
     - Both `fail_to_pass` and `pass_to_pass` pass 100% after applying `solution.patch`.
   - On failure, feeds exact `pytest` / edit diagnostics back to the LLM (up to 3 retries) so issues are resolved automatically without manual hand-editing.
5. **Harbor `0.25.x` Task Packaging (`packager.py`):**
   - Emits strict Harbor `0.25.x` task directories containing `instruction.md`, `task.toml` (with `base_commit`, repo metadata, timeouts, resource limits), `environment/Dockerfile`, `solution/solve.sh` + `solution.patch`, and `tests/` (`test.sh`, `run_tests.py`, `test_feature.py`, `fail_to_pass.json`, `pass_to_pass.json`).
   - `tests/run_tests.py` implements the exact Track 1 reward formula: `0.0` if any regression test fails; `1.0` if all feature tests pass; otherwise `passing_feature_tests / total_feature_tests`.
6. **Harbor Docker Validation (`validator.py`):**
   - Runs `harbor run -p <task_dir> -a nop -k 1 -o <out_dir>/nop --no-delete -y` (asserting reward `0.0`) and `harbor run -p <task_dir> -a oracle -k 1 -o <out_dir>/oracle --no-delete -y` (asserting reward `1.0`).
7. **AST Mutation Testing (`mutator.py`):**
   - Parses lines added/modified by `solution.patch`, generates targeted AST mutants (comparison inversions, boolean flips, negated `if` guards, altered return values), and verifies `tests/test_feature.py` kills the mutants.
8. **Evidence Reporting (`reporter.py`):**
   - Emits `outputs/validation_report.json` and `outputs/VALIDATION_EVIDENCE.md`.

## 2. Core Assumptions
- `pallets/click` at tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) is compatible with Python 3.12 and passes all upstream `pytest` tests offline once installed.
- Generated tasks require zero external network access, zero new third-party dependencies, and zero real credentials.
- Docker Engine is available on the host when executing Harbor validation (`task-factory validate` or `task-factory run`).

## 3. Declared Models, APIs & Tools
- **LLM Client:** OpenAI-compatible HTTP client (`openai` Python SDK) with exponential-backoff rate-limit handling.
- **Supported Free-Tier Models:**
  - Google Gemini API Free Tier (`gemini-3.5-flash-lite` via Google AI Studio)
  - Groq Free Tier (`llama-3.3-70b-versatile`)
  - OpenRouter Free Tier (`qwen/qwen3-coder:free`)
- **Evaluation Framework:** Harbor `0.25.x` (`harbor==0.25.*`) + Docker.
- **Test & Analysis Tools:** Python `ast`, `pytest`, `git worktree`, `pydantic`, `tomli-w`, `rich`.
- **Reused Components:** Upstream `pallets/click` repository and its existing `pytest` suite (`pass_to_pass` regression suites).
