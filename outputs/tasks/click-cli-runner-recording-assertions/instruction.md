# Feature Specification: Structured Invocation Recording and Snapshot Assertions in `CliRunner`

## 1. Goal & Motivation

Testing command-line interfaces built with Click often involves invoking commands via `CliRunner.invoke()`, checking exit codes, and inspecting stdout/stderr outputs. Currently, test suites rely on manual assertions (`assert result.exit_code == 0`, `assert "foo" in result.output`, etc.), which can lead to repetitive boilerplate, vague failure messages, and difficult-to-maintain tests when verifying multi-step CLI workflows or exact execution histories.

This feature introduces first-class structured assertion helpers and invocation recording directly into `CliRunner`:
1. **Assertion Helpers**: Methods on `CliRunner` (`assert_success`, `assert_failure`) that provide clean, descriptive error messages containing full invocation context (exit code, output, arguments, exceptions) when assertions fail.
2. **Invocation Recording**: A context manager (`record_invocations()`) that tracks all sequential executions of `runner.invoke()` into an ordered history of `InvocationRecord` objects. This enables robust testing of multi-command workflows and conversational CLIs.

---

## 2. Exact Public API Specification

All changes reside in `src/click/testing.py`.

### 2.1. `InvocationRecord` (Class / Dataclass)
A lightweight container representing a single invocation performed via `CliRunner.invoke()`.

**Attributes:**
- `command`: The `BaseCommand` instance or callable being invoked.
- `args`: Sequence of arguments/options passed (tuple or list of strings).
- `input`: The input provided to the command (`str`, `bytes`, or `None`).
- `exit_code`: The integer exit code returned by the command execution.
- `output`: The captured combined stdout/stderr output (`str`).
- `exception`: The exception instance raised during invocation if `catch_exceptions=False` (or stored if captured), or `None`.

---

### 2.2. `CliRunner` Additions

#### `CliRunner.assert_success(result, *, message=None)`
Asserts that a given invocation `result` succeeded.

- **Parameters:**
  - `result` (`Result`): The result object returned by `runner.invoke()`.
  - `message` (`str | None`, optional): Custom description or prefix included in the `AssertionError` message if the check fails.
- **Behavior:**
  - Asserts `result.exit_code == 0`.
  - If `result.exit_code != 0`, raises an `AssertionError` detailing the failure, including the exit code, exception (if any), and full output.
- **Returns:** `None`

---

#### `CliRunner.assert_failure(result, *, exit_code=None, message=None)`
Asserts that a given invocation `result` failed.

- **Parameters:**
  - `result` (`Result`): The result object returned by `runner.invoke()`.
  - `exit_code` (`int | None`, optional): If provided, asserts that `result.exit_code == exit_code`. If `None`, asserts that `result.exit_code != 0`.
  - `message` (`str | None`, optional): Custom description or prefix included in the `AssertionError` message if the check fails.
- **Behavior:**
  - Asserts non-zero exit code (or exact match if `exit_code` is specified).
  - Raises `AssertionError` with detailed output and context if the condition is not met.
- **Returns:** `None`

---

#### `CliRunner.record_invocations()`
A context manager method on `CliRunner` that records all calls to `runner.invoke()` made within its block.

- **Behavior:**
  - Returns a mutable list container (or iterable view) that populates with `InvocationRecord` instances in chronological order for every `runner.invoke()` call executed inside the `with` block.
  - Nesting or reusing the runner outside the context manager does not record invocations unless inside an active `record_invocations()` block.
- **Returns:** A list-like object (or list) of `InvocationRecord` instances updated in real time.

---

## 3. Detailed Behavioral Rules

1. **Integration with `CliRunner.invoke()`**:
   - Whether invoked inside or outside a `record_invocations()` block, `runner.invoke()` functions normally.
   - When inside a `record_invocations()` context, every completed invocation constructs an `InvocationRecord` and appends it to the active recording list.

2. **Exception Handling**:
   - If `catch_exceptions=False` is passed to `invoke()` and an exception is raised, the resulting exception object must be captured on the `InvocationRecord.exception` field (and result if applicable), and `exit_code` should reflect the exception exit behavior or set appropriately.

3. **Error Message Formatting**:
   - `AssertionError` messages raised by `assert_success` and `assert_failure` must clearly display:
     - The expected condition vs. actual exit code.
     - The arguments passed to the command.
     - The captured output stream.

---

## 4. Concrete Usage Examples

### Python Usage

```python
from click.testing import CliRunner
import click

@click.command()
@click.option("--name", prompt="Your name")
def hello(name):
    click.echo(f"Hello {name}!")

runner = CliRunner()

# 1. Using assert_success / assert_failure
result = runner.invoke(hello, input="World\n")
runner.assert_success(result)

bad_result = runner.invoke(hello, args=["--invalid"], input="World\n")
runner.assert_failure(bad_result, exit_code=2)


# 2. Recording multiple invocations
@click.group()
def cli():
    pass

@cli.command()
def step1():
    click.echo("one")

@cli.command()
def step2():
    click.echo("two")

with runner.record_invocations() as history:
    runner.invoke(cli, ["step1"])
    runner.invoke(cli, ["step2"])

assert len(history) == 2
runner.assert_success(history[0])
assert "one" in history[0].output
assert "two" in history[1].output
```

---

## 5. Acceptance Criteria & Local Verification

To verify your implementation locally, run the pytest test suite:

```bash
pytest tests/test_testing.py
```

### Acceptance Checklist
- [ ] `CliRunner.assert_success()` passes on zero exit codes and raises a descriptive `AssertionError` on non-zero exit codes.
- [ ] `CliRunner.assert_failure()` validates non-zero exit codes generally or matches a specific expected `exit_code` integer.
- [ ] `CliRunner.record_invocations()` context manager accurately tracks a timeline sequence of multiple `invoke()` calls into structured `InvocationRecord` instances.
- [ ] All existing Click test suites pass without regression.
