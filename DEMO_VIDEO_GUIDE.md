# Walkthrough Demo Video — Complete Teammate Recording Guide (Track 1)

**Target Length:** 2.5 to 3.5 minutes  
**No frontend needed!** Track 1 is a backend/CLI automation pipeline — judges just want to see the pipeline running, the 5 generated Harbor task packages, and the validation + mutation testing proof.

---

## Step 0: Quick Setup on Your Laptop (5 Minutes)

### Option A — Full Live Demo *(Recommended — best score!)*
Open a terminal (PowerShell on Windows, or Terminal on Mac/Linux) and run:

```bash
git clone https://github.com/niranjangowdakm423-gif/code-factory.git
cd code-factory
python -m venv .venv
```

Activate the virtual environment:
- **Windows (PowerShell):** `.venv\Scripts\Activate.ps1`
- **Mac / Linux:** `source .venv/bin/activate`

Install the project:
```bash
pip install -e .
```

*(Only needed if you run Scene 3 live with the LLM)*: Copy `.env.example` to `.env` and paste the team's `GEMINI_API_KEY` inside `.env`. **Never open `.env` while recording!**

### Option B — Zero-Setup Fallback *(If you don't want to install Python)*
You can record directly in your **browser** on [github.com/niranjangowdakm423-gif/code-factory](https://github.com/niranjangowdakm423-gif/code-factory) + your **Google Slides PPT**, walking through `src/task_factory/`, `outputs/tasks/`, and `outputs/VALIDATION_EVIDENCE.md` using the exact narration below!

---

## Before You Hit Record (Checklist)
1. **Screen Recorder:**
   - **Easiest (Windows/Mac/Linux):** [loom.com](https://www.loom.com) (free Chrome extension, records screen + mic automatically and gives you a shareable link!)
   - **Windows built-in:** `Win + G` (Xbox Game Bar) or OBS Studio.
   - **Mac built-in:** `Cmd + Shift + 5` (turn on Microphone in Options).
2. **Pre-open these 4 tabs** (in VS Code or on GitHub in Chrome):
   - `outputs/tasks/click-cli-runner-recording-assertions/instruction.md`
   - `outputs/tasks/click-cli-runner-recording-assertions/task.toml`
   - `outputs/tasks/click-cli-runner-recording-assertions/solution/solution.patch`
   - `outputs/VALIDATION_EVIDENCE.md`
3. **Zoom in** (`Ctrl + +` / `Cmd + +`) so text is big and easy for judges to read.
4. Keep `.env` **closed** so no API key appears on screen.

---

## Scene-by-Scene Script (What to Show + Word-for-Word Narration)

### Scene 1 — Intro & What We Built *(0:00 – 0:25)*
- **What to show:** The GitHub repo (`code-factory`) or your PPT Slide 1–2 / VS Code folder tree.
- **What to say:**
  > *"Hi everyone! Today I'll walk you through our submission for Innodata AI Hackathon Track 1: Coding Task Factory. Instead of manually writing benchmark tasks, we built an automated Python pipeline for `pallets/click` at release `8.5.1` (commit `cf19179e`). With a single command, our factory analyzes Click's codebase using Python AST, generates 5 genuinely different feature-development tasks in Harbor `0.25.0` format, automatically self-repairs any test failures, and verifies test strength using AST mutation testing."*

---

### Scene 2 — Harbor CLI & Unit Tests *(0:25 – 0:45)*
- **What to show:** Switch to your **Terminal**.
- **Commands to run:**
  ```bash
  harbor --version
  pytest -v tests/
  ```
- **What to say:**
  > *"First, let's verify our environment. We have Harbor `0.25.0` installed, and running our pipeline's unit tests passes 4 out of 4 checks — validating our JSON parser, patch line tracker, AST mutator, Harbor package structure, and the Track 1 reward formula."*

---

### Scene 3 — Running the Task Factory Live *(0:45 – 1:30)*
- **What to show:** Stay in your **Terminal**.
- **Command to run (fast ~5s demo showing all 5 tasks cleanly):**
  ```bash
  task-factory run --num-tasks 5 --output-dir outputs --resume --skip-baseline
  ```
  *(Or to watch it generate 1 brand-new task live in ~25 seconds: `task-factory run --num-tasks 1 --output-dir demo_out --skip-baseline`)*
- **What to say:**
  > *"Now let's run `task-factory run`. First, it checks out `pallets/click` at exact commit `cf19179e` where all 2,459 upstream tests pass. Next, our 5-axis ideator proposes one novel feature per Click subsystem and automatically rejects any symbol that already exists upstream. For each task, the generator writes a standalone `instruction.md`, applies surgical edits inside an isolated `git worktree` to build a clean `solution.patch`, and verifies that `nop` scores `0.0` and `oracle` scores `1.0`. If a test fails, our self-repair loop feeds the exact `pytest` traceback back to the LLM — and if needed, automatically re-ideates a cleaner feature on that axis."*

---

### Scene 4 — Inspecting the 5 Generated Harbor `0.25.0` Packages *(1:30 – 2:15)*
- **What to show:** Run `ls outputs/tasks/` (or `dir outputs\tasks\` on Windows), then click through your 3 pre-opened tabs: `instruction.md`, `task.toml`, and `solution.patch`.
- **What to say:**
  > *"Here are all 5 generated Harbor packages under `outputs/tasks/`. Each targets a completely different subsystem of Click: `@click.envvar_prefix` for option semantics, `KeyValueParamType` for the type system, `Group` lifecycle hooks, multi-column help formatting, and `CliRunner` invocation recording — so there's zero rewording or superficial variation. Inside each package, you can see the exact Harbor `0.25.0` structure: a self-contained `instruction.md` that is the only file the evaluated AI sees, `task.toml` with the 40-character `base_commit`, a `Dockerfile`, `solution/solve.sh` + `solution.patch`, and `tests/` with `fail_to_pass.json`, `pass_to_pass.json`, and our reward verifier."*

---

### Scene 5 — Live AST Mutation Testing *(2:15 – 2:50)*
- **What to show:** Switch back to your **Terminal**.
- **Command to run:**
  ```bash
  task-factory mutate --tasks-dir outputs/tasks --output-dir outputs
  ```
- **What to say while it runs (~15 seconds):**
  > *"To prove our generated tests actually catch broken implementations, our pipeline includes automated AST mutation testing. It mutates only the lines introduced by `solution.patch` — like flipping `if` conditions or altering return values — and runs the feature test suite against each mutant. Across our 5 tasks, our tests kill 17 out of 25 mutants, including 100% on `click-cli-runner-recording-assertions` and 80% on both `click-envvar-prefix-decorator` and `click-group-lifecycle-hooks`."*

---

### Scene 6 — Final Validation Evidence & Wrap-Up *(2:50 – 3:10)*
- **What to show:** Open `outputs/VALIDATION_EVIDENCE.md` and scroll through the summary table.
- **What to say:**
  > *"Finally, the factory compiles `VALIDATION_EVIDENCE.md` and `validation_report.json` automatically. All 5 tasks pass Harbor `0.25.0` schema validation, achieve `0.0` on `nop` and `1.0` on `oracle` across 36 new feature tests and 1,586 upstream regression checks, and run at zero cost using the free-tier Gemini API. Everything is live and reproducible in our GitHub repo. Thank you for watching!"*

---

## Step 7: Share the Video Link
- **If using Loom:** Just click **Copy Link** after stopping the recording!
- **If using Google Drive:** Upload the video → right-click → **Share** → **Anyone with the link (Viewer)** → **Copy Link**.
- **If using YouTube:** Upload at [studio.youtube.com](https://studio.youtube.com) → set visibility to **Unlisted** → copy link.
