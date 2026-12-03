import pytest
import click
from click.types import KeyValueParamType
from click.testing import CliRunner

def test_key_value_basic_dict():
    kv = KeyValueParamType(multiple_values=True)
    result = kv.convert("name=alice,role=admin", None, None)
    assert result == {"name": "alice", "role": "admin"}

def test_key_value_custom_types_and_separators():
    kv = KeyValueParamType(
        key_type=click.INT,
        value_type=click.FLOAT,
        pair_separator=";",
        kv_separator=":",
        multiple_values=True,
    )
    result = kv.convert("1:1.5;2:2.75", None, None)
    assert result == {1: 1.5, 2: 2.75}

def test_key_value_list_return_type():
    kv = KeyValueParamType(
        multiple_values=True,
        return_type=list,
    )
    result = kv.convert("a=1,b=2,a=3", None, None)
    assert result == [("a", "1"), ("b", "2"), ("a", "3")]

def test_key_value_duplicates_handling():
    kv_err = KeyValueParamType(multiple_values=True, duplicates="error", value_type=click.INT)
    with pytest.raises(click.BadParameter):
        kv_err.convert("a=1,a=2", None, None)

    kv_ign = KeyValueParamType(multiple_values=True, duplicates="ignore", value_type=click.INT)
    assert kv_ign.convert("a=1,a=2,b=3", None, None) == {"a": 1, "b": 3}

    kv_ovw = KeyValueParamType(multiple_values=True, duplicates="overwrite", value_type=click.INT)
    assert kv_ovw.convert("a=1,a=2", None, None) == {"a": 2}

def test_key_value_missing_separator_error():
    kv = KeyValueParamType()
    with pytest.raises(click.BadParameter) as excinfo:
        kv.convert("invalid_pair", None, None)
    assert "missing '='" in str(excinfo.value)

def test_key_value_multiple_pairs_not_allowed():
    kv = KeyValueParamType(multiple_values=False)
    with pytest.raises(click.BadParameter) as excinfo:
        kv.convert("a=1,b=2", None, None)
    assert "multiple_values=False" in str(excinfo.value)

def test_key_value_type_conversion_failure():
    kv = KeyValueParamType(key_type=click.INT)
    with pytest.raises(click.BadParameter):
        kv.convert("abc=123", None, None)

def test_cli_integration():
    @click.command()
    @click.option(
        "--config",
        type=KeyValueParamType(value_type=click.INT, multiple_values=True),
    )
    def cli(config):
        click.echo(f"Config: {config}")

    runner = CliRunner()
    result = runner.invoke(cli, ["--config", "timeout=60,retries=5"])
    assert result.exit_code == 0
    assert "Config: {'timeout': 60, 'retries': 5}" in result.output

    result_runner = runner.invoke(cli, ["--config", "bad_format"])
    assert result_runner.exit_code != 0
    assert "Error: Invalid value for '--config'" in result_runner.output
