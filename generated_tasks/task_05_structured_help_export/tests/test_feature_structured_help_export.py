import json
import click
from click.testing import CliRunner


def test_help_format_json_output():
    @click.command(help="Process input files.")
    @click.help_format_option()
    @click.option("--count", type=int, default=1, help="Number of items.")
    @click.argument("src")
    def cli(count, src):
        pass

    runner = CliRunner()
    res = runner.invoke(cli, ["--help-format", "json"])
    assert res.exit_code == 0
    payload = json.loads(res.output)
    assert payload["name"] == "cli"
    assert payload["help"] == "Process input files."
    assert any(o["name"] == "count" for o in payload["options"])
    assert any(a["name"] == "src" for a in payload["arguments"])


def test_help_format_markdown_output():
    @click.group(help="Manage deployments.")
    @click.help_format_option()
    def cli():
        pass

    @cli.command(help="Deploy service.")
    def deploy():
        pass

    runner = CliRunner()
    res = runner.invoke(cli, ["--help-format", "markdown"])
    assert res.exit_code == 0
    assert "# cli" in res.output
    assert "## Usage" in res.output
    assert "## Commands" in res.output
    assert "`deploy`" in res.output


def test_help_data_excludes_hidden_options_and_commands():
    @click.group()
    def cli():
        pass

    @cli.command(hidden=True)
    def secret():
        pass

    @cli.command()
    def visible():
        pass

    with click.Context(cli, info_name="cli") as ctx:
        data = cli.get_help_data(ctx)
        cmd_names = [c["name"] for c in data["commands"]]
        assert "visible" in cmd_names
        assert "secret" not in cmd_names
