# Feature: Add `@click.envvar_prefix` Decorator for Command Options

## 1. Goal & Motivation

CLI applications frequently need to support environment variables for all configuration options following a strict convention (e.g., all environment variables starting with `MYAPP_`). Currently, Click developers must manually repeat `envvar='...'` on every single `@click.option()` definition. This becomes repetitive and error-prone as CLIs grow in size.

This task introduces a new `@click.envvar_prefix` decorator. When applied to a Click `Command` or `Group`, it automatically assigns standardized environment variable names (e.g., `PREFIX_OPTION_NAME`) to all options on that command based on a shared prefix.

---

## 2. Exact Public API Specification

### Decorator Definition

Add the following decorator in `src/click/decorators.py` and export it in `src/click/__init__.py`:

```python
def envvar_prefix(
    prefix: str,
    separator: str = "_",
    transform: t.Callable[[str], str] = lambda x: x.upper(),
    override: bool = False,
) -> t.Callable[[t.Union[Command, t.Callable[..., t.Any]]], Command]:
    ...
```

#### Parameters
- **`prefix`** (`str`): The string prefix to prepend to environment variable names (e.g., `"MYAPP"`).
- **`separator`** (`str`, default: `"_"`): The string separator placed between the prefix and the option name.
- **`transform`** (`t.Callable[[str], str]`, default: `lambda x: x.upper()`): A callable that transforms the extracted option name string (e.g., converting it to uppercase, lowercase, etc.).
- **`override`** (`bool`, default: `False`): If `True`, overwrites any `envvar` that was already explicitly set on individual options. If `False`, existing explicit `envvar` settings are preserved.

---

## 3. Detailed Behavioral Rules

1. **Target Attachment**:
   - The decorator can be applied to an already-created `click.Command` / `click.Group` object or used as a decorator on a function decorated with `@click.command()` or `@click.group()`.
   - The decorator must process all option parameters (`click.Option`) attached to the command's `.params` list.

2. **Option Name Derivation**:
   - For each option, Click determines the base option name used for the environment variable:
     1. If the option has a long name (e.g., `--foo-bar` or `--port`), strip all leading hyphens (resulting in `"foo-bar"` or `"port"`).
     2. If the option has *only* short names (e.g., `-p`), strip the leading hyphen (resulting in `"p"`).
   - The derived option name string is then passed to the `transform` callable, and combined as:
     $$\text{prefix} + \text{separator} + \text{transform}(\text{option\_name})$$
     *(Note: Any hyphens in option names like `foo-bar` remain as part of the option name unless transformed otherwise by a custom `transform`, though standard transforms or shells might handle them; standard Click behavior permits hyphens or converts them, but our decorator simply applies `transform` to the stripped name string).*

3. **Exclusions & Preservation**:
   - **Arguments**: `click.Argument` instances are ignored. Environment variable prefixes apply strictly to options.
   - **Existing Envvars**: If an option already has an `envvar` attribute set (i.e., `option.envvar` is not `None`), it is skipped *unless* `override=True`.

---

## 4. Edge Cases & Error Handling

- **Mixed Options**: Commands with a mix of options having explicit `envvar`s, options without `envvar`s, and positional arguments will correctly process only the qualifying options.
- **Custom Transforms**: Custom functions like `str.lower` or custom string munging functions function correctly without raising unexpected exceptions.
- **Multiple Decorators / Order**: When stacked with `@click.command()`, `@click.envvar_prefix` can be placed either above or below `@click.command()`, provided it ultimately resolves against the resulting `Command` object (standard Click decorator behavior).

---

## 5. Concrete Usage Examples

### Python Usage

```python
import click

@click.command()
@click.envvar_prefix("MYAPP")
@click.option("--host", default="localhost")
@click.option("--port", type=int, default=8080, envvar="EXPLICIT_PORT")
@click.option("--debug/--no-debug", default=False)
def cli(host, port, debug):
    click.echo(f"Host: {host}, Port: {port}, Debug: {debug}")

if __name__ == "__main__":
    cli()
```

#### Behavior of the above example:
- `--host` did not have an `envvar`, so it receives `MYAPP_HOST`.
- `--port` had an explicit `envvar="EXPLICIT_PORT"`, which is **preserved** because `override=False` by default.
- `--debug` did not have an `envvar`, so it receives `MYAPP_DEBUG`.

If `override=True` is passed:
```python
@click.envvar_prefix("MYAPP", override=True)
```
- `--port` would have its `envvar` overwritten with `MYAPP_PORT`.

### Custom Separator and Transform Example

```python
@click.command()
@click.envvar_prefix("myapp", separator="-", transform=str.lower)
@click.option("--db-url")
def cli(db_url):
    ...
```
- `--db-url` receives the environment variable `myapp-db-url`.

---

## 6. Acceptance Criteria & Verification

You can verify your implementation locally by running pytest:

```bash
pytest
```

Ensure you write comprehensive unit tests covering:
1. Standard prefix generation (`MYAPP_OPTION`) for long and short options.
2. Preservation of explicit `envvar` values when `override=False`.
3. Overwriting explicit `envvar` values when `override=True`.
4. Custom separators and custom transform functions (e.g., lowercasing).
5. Correct handling on both `click.command()` and `click.group()`.
6. Verification that arguments (`click.Argument`) are ignored and unaffected.
