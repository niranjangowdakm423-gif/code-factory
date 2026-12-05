# Task: Add Multi-Column Definition List Support to `HelpFormatter`

## Goal & Motivation

Click's `HelpFormatter` class provides the foundational machinery for rendering command-line help pages, option descriptions, and structured text output. Currently, its definition list method (`write_dl`) is strictly hardcoded to handle 2-column definitions (typically `(term, help)` pairs).

Many advanced CLIs, configuration inspectors, status reporters, and custom help formatters require multi-column structured outputs (e.g., listing an option name, its short flag, its environment variable, its default value, and its description across 4 or 5 aligned columns). 

Your task is to extend `HelpFormatter.write_dl` to support arbitrary column counts (`ncols`), customizable maximum column widths (`col_max`), and column spacing (`col_spacing`), while maintaining 100% backward compatibility with existing 2-tuple `(term, help)` usage.

---

## Exact Public API Specification

Modify `HelpFormatter.write_dl` in `src/click/formatting.py` with the following signature and behavior:

```python
def write_dl(
    self,
    rows: t.Iterable[t.Sequence[str]],
    col_max: int = 30,
    col_spacing: int = 2,
    ncols: int = 2,
) -> None:
```

### Parameters
- **`rows`**: An iterable containing rows, where each row is a sequence (e.g., `tuple` or `list`) of string cells.
- **`col_max`**: The maximum width allowed for any single column (default: `30`). If a cell's content exceeds `col_max`, it must wrap or be constrained according to standard Click formatting rules.
- **`col_spacing`**: The number of spaces separating adjacent columns (default: `2`).
- **`ncols`**: The expected number of columns per row (default: `2`).

### Return Value
- Returns `None`. Writes directly to the internal buffer of the `HelpFormatter` instance via `self.write()`.

---

## Detailed Behavioral Rules & Edge Cases

1. **Backward Compatibility**:
   - Calling `write_dl(rows)` with standard 2-tuples like `[("--help", "Show this message and exit.")]` must continue to behave identically to the existing implementation, outputting perfectly aligned 2-column help text.

2. **Row Length Mismatches**:
   - **Fewer items than `ncols`**: If a row contains fewer items than `ncols` (e.g., a row with 1 item when `ncols=3`), missing cells must be treated as empty strings `""` without raising `IndexError`.
   - **More items than `ncols`**: If a row contains more items than `ncols`, excess items should either be handled gracefully or aligned according to the first `ncols` columns (or handled up to the row length if `ncols` is dynamically accommodated, but adherence to the explicit `ncols` parameter layout is required).

3. **Column Width Calculation**:
   - The formatter must dynamically calculate column widths based on the contents of the rows, subject to the `col_max` constraint and the total available width in the formatter (if applicable).
   - The last column in a multi-column row layout should typically expand to fill remaining space or wrap cleanly without trailing padding issues, consistent with Click's standard help formatting.

4. **Empty Iterables**:
   - If `rows` is empty (e.g., `[]`), `write_dl` must return safely without writing anything or raising formatting exceptions.

---

## Concrete Usage Examples

### Python Usage

```python
import click

formatter = click.HelpFormatter()

# 3-column configuration / status listing
rows = [
    ("NAME", "TYPE", "DEFAULT"),
    ("timeout", "int", "30"),
    ("host", "string", "localhost"),
    ("verbose", "bool", "false"),
]

with formatter.section("Configuration Options"):
    formatter.write_dl(rows, col_max=20, col_spacing=3, ncols=3)

print(formatter.getvalue())
```

**Expected Output Structure:**
```
Configuration Options:
  NAME      TYPE    DEFAULT  
  timeout   int     30       
  host      string  localhost
  verbose   bool    false    
```

---

## Acceptance Criteria & Local Verification

Your implementation will be tested against a suite of unit tests using `pytest`. 

### How to Verify Locally
Run pytest on the formatting test suite:
```bash
pytest tests/test_formatting.py
```

### Checklist for Success
1. `HelpFormatter.write_dl` accepts `ncols`, `col_max`, and `col_spacing` parameters with correct defaults.
2. Supports iterables of multi-item tuples/lists when `ncols > 2`.
3. Rows with fewer items than `ncols` are padded with empty strings successfully.
4. Existing tests in Click pass successfully with zero regressions in standard help output, option formatting, and command formatting.
