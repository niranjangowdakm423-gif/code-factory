# Task: Add `KeyValueParamType` for Parsing Structured Key-Value Pair Parameters

## 1. Goal & Motivation
Command-line interfaces frequently need to accept structured configuration data, environment variable overrides, labels, or metadata directly from the command line (e.g., `--label env=prod --label tier=backend` or `--config timeout=30,retries=3`). Currently, Click developers must write boilerplate custom parameter types or manual string splitting and error handling in callback functions.

To solve this, we are introducing a new parameter type, `KeyValueParamType` (along with a convenient helper / alias), in `click.types`. This parameter type parses strings formatted as key-value pairs (e.g., `key=value`) into Python dictionaries or lists of tuples, supporting type conversion for both keys and values, custom delimiters, and strict validation.

---

## 2. Exact Public API Specification

### Location
- Module: `click.types`
- Exported in: `click.types`, `click.__init__`, and available via `click.TYPES`.

### Class: `KeyValueParamType`
`KeyValueParamType` inherits from `click.ParamType`.

```python
import typing as t
from .types import ParamType
from .core import Context, Parameter

class KeyValueParamType(ParamType):
    name = "key-value"

    def __init__(
        self,
        value_type: t.Optional[ParamType] = None,
        key_type: t.Optional[ParamType] = None,
        pair_separator: str = ",",
        kv_separator: str = "=",
        multiple_values: bool = False,
        return_type: t.Type[t.Union[dict, list]] = dict,
        duplicates: str = "overwrite",
    ) -> None:
        ...
```

#### Parameters of `__init__`:
1. `value_type` (`t.Optional[ParamType]`): The Click parameter type used to convert the value part of each pair. If `None`, defaults to `StringParamType()` (or `click.STRING`).
2. `key_type` (`t.Optional[ParamType]`): The Click parameter type used to convert the key part of each pair. If `None`, defaults to `StringParamType()` (or `click.STRING`).
3. `pair_separator` (`str`): The string used to separate multiple key-value pairs when provided within a single input string. Defaults to `','`.
4. `kv_separator` (`str`): The string used to separate the key from the value within a single pair. Defaults to `'='`.
5. `multiple_values` (`bool`): 
   - If `False`: Expects at most one key-value pair per input string. If multiple pairs are found (separated by `pair_separator`), raises a `BadParameter`.
   - If `True`: Allows multiple key-value pairs separated by `pair_separator`.
6. `return_type` (`t.Type[t.Union[dict, list]]`): 
   - `dict` (default): Returns a Python `dict`.
   - `list`: Returns a `list` of `(key, value)` tuples (useful if duplicate keys are permitted or ordering needs to be preserved).
7. `duplicates` (`str`): Controls behavior when duplicate keys are encountered (only applies when `return_type` is `dict`):
   - `'overwrite'` (default): The later key-value pair overwrites the earlier one.
   - `'error'`: Raises a `BadParameter` when a duplicate key is encountered.
   - `'ignore'`: Keeps the first occurrence and ignores subsequent duplicates.

#### Methods:
- `convert(self, value: t.Any, param: t.Optional[Parameter], ctx: t.Optional[Context]) -> t.Union[t.Dict[t.Any, t.Any], t.List[t.Tuple[t.Any, t.Any]]]:`
  - Parses and converts the input `value`.
  - If `value` is already of the expected return type (e.g., a `dict` or `list` passed programmatically), it should be validated and its internal key/value types converted, or returned directly if valid.
  - If parsing or type conversion fails, raises `click.BadParameter` with a clear, informative error message.

---

## 3. Detailed Behavioral Rules & Interactions

1. **Input Handling & Multiple Sources**:
   - Click options and arguments can receive inputs via command-line strings, environment variables, or default values. `KeyValueParamType` must correctly parse raw string inputs from any of these sources.
   - If `nargs > 1` or `multiple=True` is set on the `click.option` or `click.argument`, Click handles aggregating multiple CLI flags or arguments. `KeyValueParamType` focuses on parsing the individual string tokens it receives.

2. **Metavar Generation**:
   - `KeyValueParamType` should provide a sensible `get_metavar` output (e.g., `KEY=VALUE` or customizable based on `kv_separator` and `pair_separator`) so that help pages render cleanly.

3. **Type Conversion Delegation**:
   - For each extracted key and value substring, `KeyValueParamType` must invoke `key_type.convert(k_str, param, ctx)` and `value_type.convert(v_str, param, ctx)`. This ensures that nested types (like `click.INT`, `click.BOOL`, `click.Choice`, or custom `ParamType`s) work seamlessly and inherit their respective error handling.

---

## 4. Explicit Edge Cases & Error Messages

- **Malformed Pairs (Missing `kv_separator`)**:
  - If a pair string does not contain the `kv_separator` (e.g., `"invalid_pair"`), raise `click.BadParameter` indicating invalid format.
- **Empty Keys or Values**:
  - If a key or value is empty (e.g., `"=value"` or `"key="`), handle according to type conversion or raise `click.BadParameter` if the underlying type disallows empty values.
- **Multiple Pairs when `multiple_values=False`**:
  - If `multiple_values=False` and the input contains the `pair_separator` (e.g., `"a=1,b=2"`), raise `click.BadParameter`.
- **Type Conversion Failures**:
  - If `key_type=click.INT` and the user passes `"abc=1"`, catch any `BadParameter` or conversion error raised by `key_type.convert` and re-raise/wrap it as a clean `click.BadParameter` specifying which key or value failed conversion.
- **Duplicate Keys (`duplicates='error'`)**:
  - If `duplicates='error'` and duplicate keys are provided (e.g., `"a=1,a=2"`), raise `click.BadParameter`.

---

## 5. Concrete Usage Examples

### Python API Usage
```python
import click
from click.types import KeyValueParamType

# Basic dictionary parsing
kv_type = KeyValueParamType()
result = kv_type.convert("name=alice,role=admin", None, None)
assert result == {"name": "alice", "role": "admin"}

# With custom types (integer values)
int_kv = KeyValueParamType(value_type=click.INT, multiple_values=True)
result = int_kv.convert("timeout=30,retries=3", None, None)
assert result == {"timeout": 30, "retries": 3}
```

### CLI Usage
```python
import click

@click.command()
@click.option(
    "--config",
    type=KeyValueParamType(value_type=click.INT, multiple_values=True),
    help="Configuration overrides as key=value pairs.",
)
def cli(config):
    click.echo(f"Config: {config}")

if __name__ == "__main__":
    cli()
```

Executing the CLI:
```bash
$ python cli.py --config timeout=60,retries=5
Config: {'timeout': 60, 'retries': 5}

$ python cli.py --config invalid_format
Error: Invalid value for '--config': 'invalid_format' is not a valid key-value pair (missing '=').
```

---

## 6. Acceptance Criteria & Local Verification

1. **Implementation**:
   - `KeyValueParamType` is fully implemented in `click.types` and exported in `click`.
2. **Robustness**:
   - Correctly parses single and multiple key-value pairs with default and custom separators (`kv_separator`, `pair_separator`).
   - Supports dict and list return types, and duplicate key handling policies (`'overwrite'`, `'error'`, `'ignore'`).
   - Integrates cleanly with nested `ParamType` instances (`INT`, `FLOAT`, `BOOL`, `Choice`, etc.).
3. **Verification**:
   - Run the test suite locally using `pytest`:
     ```bash
     pytest
     ```
   - Ensure all new unit tests covering edge cases, error messages, and CLI integration pass successfully without regression in existing Click tests.
