# Task: Add Pre- and Post-Execution Lifecycle Hooks to Command Groups

## Goal & Motivation

CLI applications built with Click frequently organize commands into hierarchical `Group` structures (e.g., resource management groups like `git remote` or cloud CLI tools). Authors of these CLIs often need to execute shared setup logic (such as initializing database connections, loading configuration files, performing authentication checks, or setting up logging) and teardown logic (closing connections, cleaning up temp files) across all subcommands belonging to a group. 

Currently, achieving this requires repetitive boilerplate code, manually wrapping callbacks, or duplicating code across every subcommand. 

To solve this, we are introducing declarative pre-execution and post-execution lifecycle hooks (`before_invoke` and `after_invoke`) directly on Click `Group` objects and the `@click.group()` decorator. These hooks execute automatically around subcommand invocation (or direct group invocation when `invoke_without_command=True`), passing the active `Context` object.

---

## Public API Specification

### 1. `Group.__init__`

Update `click.core.Group.__init__` to accept two new optional parameters:

```python
def __init__(
    self,
    name: t.Optional[str] = None,
    commands: t.Optional[t.Union[t.Mapping[str, Command], t.List[Command]]] = None,
    # ... existing parameters ...
    before_invoke: t.Optional[t.Callable[..., t.Any]] = None,
    after_invoke: t.Optional[t.Callable[..., t.Any]] = None,
    **attrs: t.Any,
) -> t.Any:
```

- **`before_invoke`**: A callable that is invoked before any subcommand (or the group itself when `invoke_without_command=True`) runs. It accepts the current `Context` object `ctx` as its first argument (i.e., `before_invoke(ctx)`).
- **`after_invoke`**: A callable that is invoked after the subcommand (or group) completes successfully. It accepts the current `Context` object `ctx` as its first argument (i.e., `after_invoke(ctx)`).

Store these as instance attributes on the `Group` object: `self.before_invoke` and `self.after_invoke`.

### 2. `@click.group` Decorator

Update `click.decorators.group` (and any underlying decorator factories) to forward `before_invoke` and `after_invoke` parameters to the instantiated `Group` (or custom group class):

```python
def group(
    name: t.Optional[str] = None,
    cls: t.Optional[t.Type[Group]] = None,
    *,
    before_invoke: t.Optional[t.Callable[..., t.Any]] = None,
    after_invoke: t.Optional[t.Callable[..., t.Any]] = None,
    **attrs: t.Any,
) -> t.Callable[[t.Callable[..., t.Any]], Group]:
```

---

## Detailed Behavioral Rules

1. **Execution Order**:
   - When a subcommand is invoked under a group:
     1. Context is set up and group/subcommand options/arguments are parsed.
     2. Group's `before_invoke(ctx)` is called.
     3. Subcommand's callback/invocation runs.
     4. Group's `after_invoke(ctx)` is called.
   - If `before_invoke` raises an exception (e.g., `click.UsageError`, `click.BadParameter`, or any standard Python exception), subcommand execution is immediately aborted, `after_invoke` is skipped, and the exception propagates normally.

2. **Nested Groups**:
   - When subcommands are nested across multiple groups (e.g., `root_group -> child_group -> subcommand`), hooks execute in a hierarchical onion structure:
     1. Root group `before_invoke`
     2. Child group `before_invoke`
     3. Subcommand execution
     4. Child group `after_invoke`
     5. Root group `after_invoke`

3. **`invoke_without_command=True`**:
   - If a group is configured with `invoke_without_command=True` and is invoked directly without specifying a subcommand, `before_invoke` must run before the group's own callback, and `after_invoke` must run after the group's callback completes successfully.

4. **Exception Handling in `after_invoke`**:
   - `after_invoke` is intended to run upon successful completion of the command/subcommand. If the subcommand raises an exception, normal error handling takes place, and `after_invoke` is skipped (similar to standard teardown lifecycle hooks).

---

## Concrete Usage Examples

### CLI Usage Example

```python
import click

@click.group(
    before_invoke=lambda ctx: print("=> Setting up group environment"),
    after_invoke=lambda ctx: print("=> Tearing down group environment")
)
def cli():
    pass

@cli.command()
def sync():
    print("Running sync command...")

if __name__ == "__main__":
    cli()
```

**Output when running `python cli.py sync`**:
```text
=> Setting up group environment
Running sync command...
=> Tearing down group environment
```

### Python API Example

```python
from click.core import Group, Context, Command
from click.testing import CliRunner

def setup_hook(ctx: Context):
    ctx.obj = {"db": "connected"}

def teardown_hook(ctx: Context):
    # cleanup resource using ctx.obj
    pass

group = Group(name="app", before_invoke=setup_hook, after_invoke=teardown_hook)

@group.command(name="status")
def status_cmd():
    click.echo("Status OK")

runner = CliRunner()
result = runner.invoke(group, ["status"])
assert "Status OK" in result.output
```

---

## Acceptance Criteria & Local Verification

Verify your implementation locally using `pytest`:

1. **Direct Invocation**: Ensure `before_invoke` and `after_invoke` are called with the `Context` object when a group subcommand runs.
2. **Decorator Support**: Ensure `@click.group(before_invoke=..., after_invoke=...)` correctly attaches the callables to the resulting `Group` instance.
3. **Nesting Hierarchy**: Verify that nested groups execute `before_invoke` in outer-to-inner order and `after_invoke` in inner-to-outer order.
4. **Error Short-Circuiting**: Verify that if `before_invoke` raises a `click.UsageError` or other exception, the subcommand and `after_invoke` do not execute.
5. **Direct Group Execution**: Verify `before_invoke` and `after_invoke` run when `invoke_without_command=True` is used.

Run your test suite with:
```bash
pytest
```
