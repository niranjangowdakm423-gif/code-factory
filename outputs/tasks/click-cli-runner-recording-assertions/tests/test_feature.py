from __future__ import annotations

import pytest
import click
from click.testing import CliRunner, InvocationRecord


@click.command()
@click.option("--name", default="World", help="Who to greet.")
def hello(name: str) -> str:
    click.echo(f"Hello {name}!")
    return name


@click.command()
def fail_cmd() -> None:
    click.echo("Something went wrong", err=True)
    raise click.ClickException("Boom")


@click.command()
def error_cmd() -> None:
    raise ValueError("Unexpected error")


def test_assert_success_happy_path() -> None:
    runner = CliRunner()
    result = runner.invoke(hello, ["--name", "Alice"])
    runner.assert_success(result)
    runner.assert_success(result, message="Custom message")


def test_assert_success_failure_raises() -> None:
    runner = CliRunner()
    result = runner.invoke(fail_cmd)
    with pytest.raises(AssertionError) as exc_info:
        runner.assert_success(result, message="Check greeting")
    msg = str(exc_info.value)
    assert "Check greeting" in msg
    assert "exit code 1" in msg
    assert "Something went wrong" in msg


def test_assert_failure_happy_path() -> None:
    runner = CliRunner()
    result = runner.invoke(fail_cmd)
    runner.assert_failure(result)
    runner.assert_failure(result, exit_code=1)
    runner.assert_failure(result, exit_code=1, message="Expected failure")


def test_assert_failure_unexpected_success() -> None:
    runner = CliRunner()
    result = runner.invoke(hello)
    with pytest.raises(AssertionError) as exc_info:
        runner.assert_failure(result)
    assert "exit code was 0" in str(exc_info.value)

    with pytest.raises(AssertionError) as exc_info2:
        runner.assert_failure(result, exit_code=2)
    assert "exit code was 0" in str(exc_info2.value)


def test_record_invocations_basic() -> None:
    @click.group()
    def cli() -> None:
        pass

    @cli.command()
    def step1() -> None:
        click.echo("one")

    @cli.command()
    def step2() -> None:
        click.echo("two")

    cli.add_command(step1)
    cli.add_command(step2)

    runner = CliRunner()
    with runner.record_invocations() as history:
        r1 = runner.invoke(cli, ["step1"])
        r2 = runner.invoke(cli, ["step2"])

    assert len(history) == 2
    assert isinstance(history[0], InvocationRecord)
    assert isinstance(history[1], InvocationRecord)
    assert history[0].exit_code == 0
    assert "one" in history[0].output
    assert "two" in history[1].output

    runner.assert_success(history[0])
    runner.assert_success(history[1])


def test_record_invocations_nesting() -> None:
    runner = CliRunner()
    with runner.record_invocations() as history1:
        runner.invoke(hello, ["--name", "A"])
        with runner.record_invocations() as history2:
            runner.invoke(hello, ["--name", "B"])
            assert len(history2) == 1
            assert "Hello B!" in history2[0].output
        assert len(history1) == 2
        assert "Hello A!" in history1[0].output
        assert "Hello B!" in history1[1].output


def test_record_invocations_outside_is_empty() -> None:
    runner = CliRunner()
    runner.invoke(hello)
    # Outside context manager, no invocations are recorded globally on runner
    assert runner._invocation_records is None


def test_record_invocations_with_exceptions() -> None:
    runner = CliRunner()
    with runner.record_invocations() as history:
        result = runner.invoke(error_cmd, catch_exceptions=True)

    assert len(history) == 1
    assert history[0].exit_code == 1
    assert history[0].exception is not None
    assert isinstance(history[0].exception, ValueError)
    runner.assert_failure(history[0], exit_code=1)


def test_invocation_record_repr() -> None:
    record = InvocationRecord(
        command=hello,
        args=["--name", "Bob"],
        input=None,
        exit_code=0,
        output="Hello Bob!\n",
        exception=None,
    )
    assert repr(record) == "<InvocationRecord exit_code=0 args=['--name', 'Bob']>"
