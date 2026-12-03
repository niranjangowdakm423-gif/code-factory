# Track 1 Validation Evidence Report

## Run Metadata
- **Target Repository:** `pallets/click`
- **Base Tag:** `8.5.1`
- **Base Commit:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **LLM Provider / Model:** `gemini` / `gemini-3.5-flash-lite`
- **LLM Usage:** 14 calls (566,965 prompt tokens, 33,165 completion tokens)

## Validation Matrix Summary

| Task ID | Axis | Fail->Pass | Pass->Pass | Repairs | Local Pre-Check | Harbor `nop` | Harbor `oracle` | Mutation Kill Rate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `click-mutually-exclusive-options` | `option_semantics` | 6 | 0 | 5 | FAIL | PENDING (Docker) | PENDING (Docker) | N/A |
| `click-composite-key-value-type` | `type_system` | 8 | 676 | 4 | PASS | PENDING (Docker) | PENDING (Docker) | 3/5 (60.0%) |
| `click-group-lifecycle-hooks` | `group_lifecycle` | 6 | 143 | 1 | PASS | PENDING (Docker) | PENDING (Docker) | 0/5 (0.0%) |
| `click-categorized-option-help` | `help_diagnostics` | 0 | 0 | 5 | FAIL | PENDING (Docker) | PENDING (Docker) | N/A |
| `click-cli-runner-recording-assertions` | `completion_testing` | 9 | 45 | 0 | PASS | PENDING (Docker) | PENDING (Docker) | 5/5 (100.0%) |

## Per-Task Details

### `click-mutually-exclusive-options` — Mutually Exclusive Option Groups
- **Package Path:** `outputs/tasks/click-mutually-exclusive-options`
- **Target Files:** `src/click/core.py`, `src/click/decorators.py`, `src/click/exceptions.py`

### `click-composite-key-value-type` — Add KeyValueParamType for parsing structured key-value pair parameters
- **Package Path:** `outputs/tasks/click-composite-key-value-type`
- **Target Files:** `src/click/types.py`, `src/click/__init__.py`
- **Mutation Testing:** 3/5 killed (60.0%)
  - `click-composite-key-value-type-m1` [KILLED]: src/click/types.py:1338 — Negate if-condition at line 1338
  - `click-composite-key-value-type-m2` [KILLED]: src/click/types.py:1343 — Replace return value with None at line 1343
  - `click-composite-key-value-type-m3` [SURVIVED]: src/click/types.py:1349 — Negate if-condition at line 1349
  - `click-composite-key-value-type-m4` [SURVIVED]: src/click/types.py:1351 — Replace return value with None at line 1351
  - `click-composite-key-value-type-m5` [KILLED]: src/click/types.py:1359 — Negate if-condition at line 1359

### `click-group-lifecycle-hooks` — Add Pre- and Post-Execution Lifecycle Hooks to Command Groups
- **Package Path:** `outputs/tasks/click-group-lifecycle-hooks`
- **Target Files:** `src/click/core.py`, `src/click/decorators.py`
- **Mutation Testing:** 0/5 killed (0.0%)
  - `click-group-lifecycle-hooks-m1` [SURVIVED]: src/click/core.py:2101 — Negate if-condition at line 2101
  - `click-group-lifecycle-hooks-m2` [SURVIVED]: src/click/core.py:2109 — Negate if-condition at line 2109
  - `click-group-lifecycle-hooks-m3` [SURVIVED]: src/click/core.py:2062 — Negate if-condition at line 2062
  - `click-group-lifecycle-hooks-m4` [SURVIVED]: src/click/core.py:2073 — Replace return value with None at line 2073
  - `click-group-lifecycle-hooks-m5` [SURVIVED]: src/click/core.py:2101 — Invert comparison operator at line 2101

### `click-categorized-option-help` — Categorized and Sectioned Option Help Groups
- **Package Path:** `outputs/tasks/click-categorized-option-help`
- **Target Files:** `src/click/core.py`, `src/click/formatting.py`

### `click-cli-runner-recording-assertions` — Structured Invocation Recording and Snapshot Assertions in CliRunner
- **Package Path:** `outputs/tasks/click-cli-runner-recording-assertions`
- **Target Files:** `src/click/testing.py`
- **Mutation Testing:** 5/5 killed (100.0%)
  - `click-cli-runner-recording-assertions-m1` [KILLED]: src/click/testing.py:256 — Negate if-condition at line 256
  - `click-cli-runner-recording-assertions-m2` [KILLED]: src/click/testing.py:264 — Replace return value with None at line 264
  - `click-cli-runner-recording-assertions-m3` [KILLED]: src/click/testing.py:778 — Negate if-condition at line 778
  - `click-cli-runner-recording-assertions-m4` [KILLED]: src/click/testing.py:790 — Replace return value with None at line 790
  - `click-cli-runner-recording-assertions-m5` [KILLED]: src/click/testing.py:801 — Negate if-condition at line 801
