import click
from click.formatting import HelpFormatter


def test_write_dl_three_columns_feature():
    formatter = HelpFormatter()
    rows = [
        ("NAME", "TYPE", "DEFAULT"),
        ("timeout", "int", "30"),
        ("host", "string", "localhost"),
        ("verbose", "bool", "false"),
    ]
    formatter.write_dl(rows, col_max=20, col_spacing=3, ncols=3)
    output = formatter.getvalue()

    assert "NAME" in output
    assert "TYPE" in output
    assert "DEFAULT" in output
    assert "timeout" in output
    assert "int" in output
    assert "30" in output
    assert "host" in output
    assert "string" in output
    assert "localhost" in output


def test_write_dl_row_length_mismatches_fewer_feature():
    formatter = HelpFormatter()
    rows = [
        ("short",),
        ("another", "value"),
    ]
    formatter.write_dl(rows, col_max=20, col_spacing=2, ncols=3)
    output = formatter.getvalue()
    assert "short" in output
    assert "another" in output
    assert "value" in output


def test_write_dl_row_length_mismatches_more_feature():
    formatter = HelpFormatter()
    rows = [
        ("col1", "col2", "col3", "col4"),
    ]
    formatter.write_dl(rows, col_max=20, col_spacing=2, ncols=2)
    output = formatter.getvalue()
    assert "col1" in output
    assert "col2" in output
    assert "col3" in output
    assert "col4" in output


def test_write_dl_empty_rows_feature():
    formatter = HelpFormatter()
    formatter.write_dl([], col_max=20, col_spacing=2, ncols=3)
    assert formatter.getvalue() == ""


def test_write_dl_four_columns_wrapping_feature():
    formatter = HelpFormatter()
    rows = [
        ("CMD", "ALIAS", "CATEGORY", "DESCRIPTION"),
        ("run", "r", "exec", "Execute the main application loop and start worker threads."),
    ]
    formatter.write_dl(rows, col_max=15, col_spacing=2, ncols=4)
    output = formatter.getvalue()
    assert "CMD" in output
    assert "ALIAS" in output
    assert "CATEGORY" in output
    assert "DESCRIPTION" in output
    assert "Execute the main" in output


def test_write_dl_custom_ncols_parameter_feature():
    formatter = HelpFormatter()
    rows = [
        ("alpha", "beta"),
    ]
    formatter.write_dl(rows, col_max=10, col_spacing=2, ncols=5)
    output = formatter.getvalue()
    assert "alpha" in output
    assert "beta" in output
