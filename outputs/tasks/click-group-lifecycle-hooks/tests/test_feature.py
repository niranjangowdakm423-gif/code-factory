import click
from click.testing import CliRunner
import pytest

def test_group_hooks_direct_invocation():
    events = []

    def before(ctx):
        events.append(f"before:{ctx.info_name}")

    def after(ctx):
        events.append(f"after:{ctx.info_name}")

    @click.group(before_invoke=before, after_invoke=after)
    def cli():
        pass

    @cli.command()
    def sub():
        events.append("sub")

    runner = CliRunner()
    result = runner.invoke(cli, ["sub"])
    assert result.exit_code == 0
    assert events == ["before:cli", "sub", "after:cli"]

def test_decorator_group_hooks():
    output = []

    @click.group(
        before_invoke=lambda ctx: output.append("setup"),
        after_invoke=lambda ctx: output.append("teardown"),
    )
    def cli():
        pass

    @cli.command()
    def run():
        output.append("run")

    runner = CliRunner()
    result = runner.invoke(cli, ["run"])
    assert result.exit_code == 0
    assert output == ["setup", "run", "teardown"]

def test_nested_group_hooks_hierarchy():
    log = []

    @click.group(
        before_invoke=lambda ctx: log.append("root_before"),
        after_invoke=lambda ctx: log.append("root_after"),
    )
    def root():
        pass

    @root.group(
        before_invoke=lambda ctx: log.append("child_before"),
        after_invoke=lambda ctx: log.append("child_after"),
    )
    def child():
        pass

    @child.command()
    def action():
        log.append("action")

    runner = CliRunner()
    result = runner.invoke(root, ["child", "action"])
    assert result.exit_code == 0
    assert log == [
        "root_before",
        "child_before",
        "action",
        "child_after",
        "root_after",
    ]

def test_before_invoke_error_short_circuiting():
    events = []

    def bad_before(ctx):
        events.append("before_failed")
        raise click.UsageError("Setup failed!")

    @click.group(
        before_invoke=bad_before,
        after_invoke=lambda ctx: events.append("should_not_run_after"),
    )
    def cli():
        pass

    @cli.command()
    def sub():
        events.append("should_not_run_sub")

    runner = CliRunner()
    result = runner.invoke(cli, ["sub"])
    assert result.exit_code != 0
    assert "Setup failed!" in result.output
    assert events == ["before_failed"]

def test_invoke_without_command_hooks():
    events = []

    @click.group(
        invoke_without_command=True,
        before_invoke=lambda ctx: events.append("group_before"),
        after_invoke=lambda ctx: events.append("group_after"),
    )
    @click.pass_context
    def cli(ctx):
        events.append("group_callback")

    runner = CliRunner()
    result = runner.invoke(cli, [])
    assert result.exit_code == 0
    assert events == ["group_before", "group_callback", "group_after"]

def test_after_invoke_skipped_on_subcommand_exception():
    events = []

    @click.group(
        before_invoke=lambda ctx: events.append("before"),
        after_invoke=lambda ctx: events.append("after"),
    )
    def cli():
        pass

    @cli.command()
    def fail():
        events.append("sub_fail")
        raise ValueError("Boom")

    runner = CliRunner()
    with pytest.raises(ValueError, match="Boom"):
        runner.invoke(cli, ["fail"], catch_exceptions=False)

    assert "before" in events
    assert "sub_fail" in events
    assert "after" not in events
