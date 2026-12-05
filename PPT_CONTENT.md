# Innodata AI Hackathon — Track 1 Presentation Content (Slide-by-Slide)

> **Instructions for Teammates:** Copy-paste each slide's content directly into the Google Slides template. Replace `[Your Team Name]` and `[Your Team Leader Name]` on Slide 1, and update the final 2 rows of Slide 10's table once the final validation run finishes.

---

## Slide 1 — Title Slide
- **Team Name:** `[Your Team Name]`
- **Problem Statement:** Track 1 — Coding Task Factory (Automated Feature-Development Benchmark Pipeline for `pallets/click` on Harbor `0.25.x`)
- **Team Leader Name:** `[Your Team Leader Name]`
- **Subtitle:** *Automated, Self-Healing Feature Task Generation, Containerized Harbor Validation & AST Mutation Testing*

---

## Slide 2 — Brief About the Idea
**One-Line Pitch:**
An automated, end-to-end **Coding Task Factory** that reads a pinned open-source repository (`pallets/click` v8.5.1, commit `cf19179e...`) and autonomously produces **5 substantively different, Harbor `0.25.x`-compliant feature-development task packages** — complete with standalone specs, clean `git diff` reference patches, pytest suites, Dockerfiles, and AST mutation proofs.

**Key Highlights:**
- **Zero Hand-Crafting:** Runs from a single CLI command (`task-factory run`) starting from a verified clean commit where all **2,459** upstream Click tests pass.
- **True Behavioral Diversity:** Generates 5 distinct new features across **5 orthogonal Click subsystems** — never bug fixes, upstream duplicates, or surface rewordings.
- **Built-in Quality Gates:** Automatically validates `nop` (reward `0.0`) and `oracle` (reward `1.0`) behavior, self-repairs failures using `pytest` diagnostics, and proves test-suite strength via **AST mutation testing**.

---

## Slide 3 — Opportunity & USP

### How is it different from existing ideas?
- Most benchmarks are **manually authored** (slow, expensive, prone to bias/leakage) or use **naive single-shot LLM prompting** (producing broken patches, flaky tests, or already-existing features).
- Our factory combines **AST-driven repository analysis**, **5-axis subsystem partitioning**, **isolated `git worktree` verification**, **automated LLM self-repair + re-ideation**, and **AST mutation testing**.

### How does it solve the problem?
- Eliminates manual bottleneck and guarantees **repeatability**: every generated task is automatically compiled, patched, regression-tested against upstream Click tests, and packaged for Harbor `0.25.x`.
- Prevents **data leakage** by keeping `instruction.md` strictly self-contained (zero test/patch leaks) and verifying every proposed symbol does not already exist upstream.

### USP (Unique Selling Propositions)
1. **5-Axis Orthogonal Variation Engine:** Guarantees genuine behavioral diversity across Parameter Semantics, Type System, Group Lifecycle, Help/Diagnostics, and Testing/Completion.
2. **Two-Tier Self-Healing Loop:** Automatically repairs code/test failures using live `pytest` tracebacks — and auto-re-ideates a cleaner feature on the same axis if a spec proves intractable.
3. **AST Mutation Testing Built In:** Injects deliberate bugs into lines touched by `solution.patch` to prove generated feature tests actually catch broken implementations.
4. **$0 Operating Cost:** Runs on free-tier LLM APIs (Google Gemini `gemini-3.5-flash-lite`, Groq, or OpenRouter) with automatic rate-limit backoff.

---

## Slide 4 — List of Features Offered
*(Tip: Arrange these as 6 icon cards in a 2×3 grid)*

1. **AST Repository Analyzer & Baseline Verifier**
   - Clones `pallets/click` at exact 40-char `base_commit`, verifies clean git state & 100% passing baseline suite (2,459 tests), and extracts module/class/method manifests.
2. **5-Axis Feature Ideator + Novelty Gate**
   - Generates 1 novel feature per orthogonal subsystem and automatically rejects bug fixes or symbols already present upstream.
3. **Zero-Escape Code & Test Generator**
   - Uses structured XML `<edit>` / `<test_file>` blocks (avoiding JSON escaping failures) and isolated `git worktree` diffs to guarantee clean `solution.patch` files.
4. **Automated Self-Repair & Re-Ideation Loop**
   - Feeds exact `pytest` tracebacks and verbatim file excerpts back to the LLM to self-heal before Docker packaging.
5. **Strict Harbor `0.25.x` Packager & Validator**
   - Emits `task.toml`, `instruction.md`, `environment/Dockerfile`, `solution/solve.sh`, and `tests/` (`fail_to_pass.json`, `pass_to_pass.json`, Track 1 reward verifier) and runs `harbor run -a nop` (`0.0`) & `-a oracle` (`1.0`).
6. **AST Mutation Testing & Evidence Reporter**
   - Generates targeted AST mutants (condition flips, comparison inversions, return-value mutations) and compiles `VALIDATION_EVIDENCE.md` + `validation_report.json`.

---

## Slide 5 — Process Flow Diagram
*(Tip: Draw as a left-to-right / top-to-bottom flowchart with 6 clean boxes + a feedback arrow)*

```text
[1. Repo Snapshot & AST Scan]
   pallets/click @ v8.5.1 (cf19179e...)
   Verify clean git + 2,459 baseline tests pass
        │
        ▼
[2. 5-Axis Diverse Feature Ideation + Novelty Gate]
   Option Semantics | Type System | Group Lifecycle | Help/Diagnostics | Testing/Completion
        │
        ▼
[3. Spec (instruction.md) + Patch + Pytest Generation]
   Surgical edits in isolated git worktree -> clean git diff (solution.patch)
        │
        ▼
[4. Local Sandbox Pre-Check] ──(Fail)──► [LLM Self-Repair / Axis Re-Ideation] ──┐
   nop = 0% feature pass, 100% regression pass                                  │
   oracle = 100% feature pass, 100% regression pass                             │
        │ (Pass) ◄──────────────────────────────────────────────────────────────┘
        ▼
[5. Harbor 0.25.x Packager & Docker Validation]
   harbor run -a nop (reward = 0.0)  &  harbor run -a oracle (reward = 1.0)
        │
        ▼
[6. AST Mutation Testing & Evidence Report]
   Mutate patched lines -> Verify tests kill mutants -> VALIDATION_EVIDENCE.md
```

---

## Slide 6 — CLI Interface & Task Package Structure (Wireframe / Mock)
*(Tip: Place a dark terminal mockup on the left and the Harbor folder tree on the right)*

**Left — Single-Command CLI (`task-factory`):**
```bash
$ task-factory run --num-tasks 5 --output-dir outputs
Click Task Factory | LLM: gemini/gemini-3.5-flash-lite | Target: pallets/click@8.5.1
Repository ready: pallets/click @ cf19179e8e2fd54c601378cec9e0d21bb12b6fb1

┌───────────────────────────────────────┬────────────────────┬───────┬────────┬──────────┐
│ Task ID                               │ Axis               │ nop   │ oracle │ Mutation │
├───────────────────────────────────────┼────────────────────┼───────┼────────┼──────────┤
│ click-envvar-prefix-decorator         │ option_semantics   │  0.0  │  1.0   │  80.0%   │
│ click-composite-key-value-type        │ type_system        │  0.0  │  1.0   │  40.0%   │
│ click-group-lifecycle-hooks           │ group_lifecycle    │  0.0  │  1.0   │  80.0%   │
│ click-structured-dl-columns           │ help_diagnostics   │  0.0  │  1.0   │  40.0%   │
│ click-cli-runner-recording-assertions │ completion_testing │  0.0  │  1.0   │ 100.0%   │
└───────────────────────────────────────┴────────────────────┴───────┴────────┴──────────┘
```

**Right — Generated Harbor `0.25.x` Package:**
```text
outputs/tasks/<task_id>/
├── instruction.md          # Standalone spec (only file AI agent sees)
├── task.toml               # Harbor 0.25.x metadata + 40-char base_commit
├── environment/
│   └── Dockerfile          # Pinned pallets/click @ cf19179e... + pytest
├── solution/
│   ├── solve.sh            # Oracle entrypoint (git apply)
│   └── solution.patch      # Clean unified git diff
└── tests/
    ├── test.sh             # Verifier entrypoint
    ├── run_tests.py        # Track 1 reward calculator -> /logs/verifier/reward.txt
    ├── test_feature.py     # New fail_to_pass feature tests
    ├── fail_to_pass.json   # SWE-bench style feature test node IDs
    └── pass_to_pass.json   # Upstream Click regression test node IDs
```

---

## Slide 7 — System Architecture Diagram
*(Tip: Show 4 horizontal layers: Input Layer -> Factory Core -> Verification Sandbox -> Deliverables)*

- **Layer 1 — Input & Config (`config.py`, `repo_analyzer.py`)**
  - Local clone of `pallets/click` @ `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`)
  - Python `ast` symbol/module extractor + baseline `pytest` runner
- **Layer 2 — Generation & Self-Healing (`llm_client.py`, `ideator.py`, `generator.py`)**
  - Provider-agnostic OpenAI-compatible LLM client (Gemini Free Tier / Groq / OpenRouter) with exponential backoff
  - 5-Axis Ideator + Upstream Novelty Gate + Self-Repair & Re-Ideation Engine
- **Layer 3 — Packaging & Verification (`packager.py`, `validator.py`, `mutator.py`)**
  - Isolated `git worktree` pre-check -> Harbor `0.25.0` Packager -> Docker `harbor run` (`nop` / `oracle`) -> AST Mutator
- **Layer 4 — Outputs & Reporting (`reporter.py`, `cli.py`)**
  - 5 inspectable Harbor task directories, `validation_report.json`, `VALIDATION_EVIDENCE.md`, Harbor logs

---

## Slide 8 — Technologies Used
- **Core Language & Tooling:** Python 3.12, `pydantic`, `tomli-w`, `rich`, `python-dotenv`
- **Target Repository:** `pallets/click` v8.5.1 (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, BSD-3-Clause, `pytest`)
- **Evaluation & Sandboxing:** **Harbor Framework `0.25.0`** (`harbor==0.25.*`) + **Docker Engine**
- **LLM Integration:** OpenAI-compatible SDK (`openai`) using **Google Gemini API Free Tier** (`gemini-3.5-flash-lite`), with plug-and-play support for **Groq** and **OpenRouter** free models
- **Program Analysis & Verification:** Python `ast` (repo manifest + AST mutation testing), `git worktree` (isolated patch generation & pre-checks), `pytest` (unit + regression suites)

---

## Slide 9 — Estimated Implementation Cost
- **Total Monetary Cost:** **$0 (100% Free & Open-Source)**
  - **LLM Inference:** Free-tier Google AI Studio API (`gemini-3.5-flash-lite`) with built-in rate-limit throttling & retry backoff (~25–35 API calls per full 5-task factory run).
  - **Infrastructure:** Local Linux/Docker machine running lightweight `python:3.12-slim` containers.
  - **Frameworks & Libraries:** 100% open-source (`Harbor`, `pytest`, `Click`, `Pydantic`, `Rich`).
- **Scalability:** Plug-and-play provider config allows scaling to higher-throughput models or additional repositories with zero architectural changes.

---

## Slide 10 — Hackathon Deliverables & Validation Summary
**All 5 Track 1 Deliverables Covered:**
1. **Runnable Source Code:** Clean Python package (`click-task-factory`), `pyproject.toml`, `README.md`, **4/4** passing unit tests (`pytest tests/`).
2. **5 Inspectable Harbor `0.25.0` Task Packages:** All 5 pinned to `pallets/click` commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` across 5 orthogonal Click subsystems (**36** new `fail_to_pass` tests, **1,586** `pass_to_pass` regression checks, **5/5** Harbor `Task()` schema validated).
3. **Validation Evidence:** **5/5** tasks verified **`nop = 0.0`** and **`oracle = 1.0`**, **17/25 (68%)** AST mutants killed (up to **100% / 5 of 5**), plus documented self-repair & re-ideation metrics in `outputs/VALIDATION_EVIDENCE.md`.
4. **Technical Explanation:** Full architecture, assumptions, declared models/tools, and 5-axis variation strategy in `TECHNICAL_EXPLANATION.md`.
5. **Walkthrough Demo:** End-to-end video demonstrating `task-factory run`, Harbor validation, mutation testing, and inspecting generated packages.
