# Innodata AI Hackathon — Track 1: Coding Task Factory (`pallets/click`)

An automated **Coding Task Factory** pipeline that ingests a local clone of [`pallets/click`](https://github.com/pallets/click) checked out at a stable release commit (`8.5.1`, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces **5 distinct, substantively different feature-development task packages** in strict **Harbor `0.25.x`** format.

---

## Features
- **Clean Baseline Verification:** Clones/checks out `pallets/click` at `base_commit`, verifies clean git state, and confirms the full upstream `pytest` suite passes before generation.
- **5-Axis Task Variation Engine:** Uses Python AST analysis of `src/click/` to propose 5 genuinely distinct features across 5 orthogonal subsystems (`option_semantics`, `type_system`, `group_lifecycle`, `help_diagnostics`, `completion_testing`) with automated upstream-symbol novelty checks.
- **Free-Tier LLM Support:** Provider-agnostic OpenAI-compatible client with automatic rate-limit backoff supporting **Google Gemini API (Free Tier)**, **Groq (Free Tier)**, **OpenRouter (`:free` models)**, or any custom OpenAI-compatible endpoint.
- **Isolated Worktree Pre-Check & Self-Repair Loop:** Generates clean `git diff` patches and verifies `nop=fail` / `oracle=pass` in isolated git worktrees, automatically repairing failures up to 3 times before Docker packaging.
- **Strict Harbor `0.25.x` Packaging & Validation:** Emits `instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh` + `solution.patch`, and `tests/` (`test.sh`, `run_tests.py`, `test_feature.py`, `fail_to_pass.json`, `pass_to_pass.json`), then runs Harbor's `nop` (reward `0.0`) and `oracle` (reward `1.0`) checks in Docker.
- **AST Mutation Testing:** Automatically injects targeted AST mutations into lines touched by `solution.patch` to prove each generated test suite catches broken implementations.

---

## Quick Start

### 1. Prerequisites
- Python `3.11+`
- Git
- Docker Engine (running locally for Harbor `nop` / `oracle` validation)
- A free LLM API key (e.g., [Google AI Studio `GEMINI_API_KEY`](https://aistudio.google.com/), [Groq `GROQ_API_KEY`](https://console.groq.com/), or [OpenRouter `OPENROUTER_API_KEY`](https://openrouter.ai/))

### 2. Install
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -e .
```

Verify Harbor CLI:
```bash
harbor --version
```

### 3. Configure Your Free LLM API Key
```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY (or GROQ_API_KEY / OPENROUTER_API_KEY)
```

### 4. Run the Full Pipeline (End-to-End)
```bash
task-factory run --num-tasks 5 --output-dir outputs
```

### 5. Run Standalone Validation or Mutation Testing
```bash
# Harbor nop (0.0) & oracle (1.0) Docker checks
task-factory validate --tasks-dir outputs/tasks --output-dir outputs

# AST mutation testing across all generated tasks
task-factory mutate --tasks-dir outputs/tasks --output-dir outputs
```

### 6. Run Pipeline Unit Tests
```bash
pytest tests/
```

---

## Output Directory Layout
```text
outputs/
├── repo_manifest.json          # AST analysis & baseline verification snapshot
├── validation_report.json      # Machine-readable metrics for all 5 tasks
├── VALIDATION_EVIDENCE.md      # Human-readable validation matrix & mutation kill rates
├── harbor_runs/                # Raw Harbor nop & oracle Docker run logs
└── tasks/
    └── <task_id>/
        ├── instruction.md
        ├── task.toml
        ├── environment/Dockerfile
        ├── solution/
        │   ├── solve.sh
        │   └── solution.patch
        └── tests/
            ├── test.sh
            ├── run_tests.py
            ├── test_feature.py
            ├── fail_to_pass.json
            └── pass_to_pass.json
```
