import os
import click
from click.testing import CliRunner

def test_envvar_prefix_basic_and_short_options(monkeypatch):
    monkeypatch.setenv("MYAPP_HOST", "env-host")
    monkeypatch.setenv("MYAPP_PORT", "9090")
    monkeypatch.setenv("MYAPP_VERBOSE", "verbose-val")

    @click.command()
    @click.envvar_prefix("MYAPP")
    @click.option("--host", default="localhost")
    @click.option("--port", type=int, default=8080)
    @click.option("-v", "--verbose", default="quiet")
    def cli(host, port, verbose):
        click.echo(f"Host: {host}, Port: {port}, Verbose: {verbose}")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "Host: env-host, Port: 9090, Verbose: verbose-val" in result.output


def test_envvar_prefix_override_false_preserves_explicit(monkeypatch):
    monkeypatch.setenv("MYAPP_PORT", "9090")
    monkeypatch.setenv("EXPLICIT_PORT", "7070")

    @click.command()
    @click.envvar_prefix("MYAPP", override=False)
    @click.option("--port", type=int, default=8080, envvar="EXPLICIT_PORT")
    def cli(port):
        click.echo(f"Port: {port}")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "Port: 7070" in result.output


def test_envvar_prefix_override_true_overwrites_explicit(monkeypatch):
    monkeypatch.setenv("MYAPP_PORT", "9090")
    monkeypatch.setenv("EXPLICIT_PORT", "7070")

    @click.command()
    @click.envvar_prefix("MYAPP", override=True)
    @click.option("--port", type=int, default=8080, envvar="EXPLICIT_PORT")
    def cli(port):
        click.echo(f"Port: {port}")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "Port: 9090" in result.output


def test_envvar_prefix_custom_separator_and_transform(monkeypatch):
    monkeypatch.setenv("myapp-db-url", "sqlite:///test.db")

    @click.command()
    @click.envvar_prefix("myapp", separator="-", transform=str.lower)
    @click.option("--db-url")
    def cli(db_url):
        click.echo(f"DB: {db_url}")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "DB: sqlite:///test.db" in result.output


def test_envvar_prefix_on_click_group_and_subcommands(monkeypatch):
    monkeypatch.setenv("GROUP_DEBUG", "true")
    monkeypatch.setenv("SUB_TIMEOUT", "30")

    @click.group()
    @click.envvar_prefix("GROUP")
    @click.option("--debug/--no-debug", default=False)
    def cli(debug):
        click.echo(f"Group Debug: {debug}")

    @cli.command()
    @click.envvar_prefix("SUB")
    @click.option("--timeout", type=int, default=10)
    def sub(timeout):
        click.echo(f"Sub Timeout: {timeout}")

    runner = CliRunner()
    result = runner.invoke(cli, ["sub"])
    assert result.exit_code == 0
    assert "Group Debug: True" in result.output
    assert "Sub Timeout: 30" in result.output


def test_envvar_prefix_ignores_arguments(monkeypatch):
    monkeypatch.setenv("MYAPP_ARG", "should-be-ignored")
    monkeypatch.setenv("MYAPP_OPT", "from-env")

    @click.command()
    @click.envvar_prefix("MYAPP")
    @click.argument("arg", default="default-arg")
    @click.option("--opt", default="default-opt")
    def cli(arg, opt):
        click.echo(f"Arg: {arg}, Opt: {opt}")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "Arg: default-arg, Opt: from-env" in result.output


def test_envvar_prefix_applied_directly_to_command_object(monkeypatch):
    monkeypatch.setenv("DIRECT_VALUE", "works")

    @click.command()
    @click.option("--value")
    def cli(value):
        click.echo(f"Value: {value}")

    click.envvar_prefix("DIRECT")(cli)

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert "Value: works" in result.output
