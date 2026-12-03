import click
from click.testing import CliRunner


def test_group_command_aliases_invoke():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["d", "dep"])
    @click.option("--env", default="prod")
    def deploy(env):
        click.echo(f"deploy:{env}")

    runner = CliRunner()
    for name in ("deploy", "d", "dep"):
        res = runner.invoke(cli, [name, "--env", "staging"])
        assert res.exit_code == 0
        assert res.output.strip() == "deploy:staging"


def test_group_help_displays_aliases_without_duplicates():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["ls", "l"])
    def list_items():
        """List all items."""

    runner = CliRunner()
    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "list-items (ls, l)" in res.output


def test_group_before_and_after_command_hooks():
    events = []

    @click.group()
    def cli():
        pass

    @cli.before_command
    def log_before(ctx):
        events.append(f"before:{ctx.info_name}")

    @cli.after_command
    def log_after(ctx, result):
        events.append(f"after:{ctx.info_name}:{result}")

    @cli.command(aliases=["r"])
    def run():
        events.append("body")
        return 42

    runner = CliRunner()
    res = runner.invoke(cli, ["r"])
    assert res.exit_code == 0
    assert events == ["before:r", "body", "after:r:42"]


def test_add_command_with_aliases():
    @click.command()
    def status():
        click.echo("healthy")

    @click.group()
    def cli():
        pass

    cli.add_command(status, aliases=["st"])
    runner = CliRunner()
    res = runner.invoke(cli, ["st"])
    assert res.exit_code == 0
    assert res.output.strip() == "healthy"
