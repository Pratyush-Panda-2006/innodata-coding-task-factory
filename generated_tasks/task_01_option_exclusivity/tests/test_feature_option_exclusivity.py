import click
from click.testing import CliRunner


def test_exclusive_with_allows_single_option():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, exclusive_with=["yaml"])
    @click.option("--yaml", "as_yaml", is_flag=True, exclusive_with=["as_json"])
    def cli(as_json, as_yaml):
        click.echo(f"json={as_json},yaml={as_yaml}")

    runner = CliRunner()
    res = runner.invoke(cli, ["--json"])
    assert res.exit_code == 0
    assert res.output.strip() == "json=True,yaml=False"


def test_exclusive_with_rejects_both_options():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, exclusive_with=["as_yaml"])
    @click.option("--yaml", "as_yaml", is_flag=True, exclusive_with=["as_json"])
    def cli(as_json, as_yaml):
        click.echo("ok")

    runner = CliRunner()
    res = runner.invoke(cli, ["--json", "--yaml"])
    assert res.exit_code == 2
    assert "mutually exclusive" in res.output


def test_exclusive_with_ignores_default_values():
    @click.command()
    @click.option("--format", "fmt", default="text", exclusive_with=["raw"])
    @click.option("--raw", is_flag=True, exclusive_with=["fmt"])
    def cli(fmt, raw):
        click.echo(f"{fmt}:{raw}")

    runner = CliRunner()
    res = runner.invoke(cli, ["--raw"])
    assert res.exit_code == 0
    assert res.output.strip() == "text:True"


def test_required_with_enforces_dependency():
    @click.command()
    @click.option("--ssl-cert", required_with=["ssl_key"])
    @click.option("--ssl-key")
    def cli(ssl_cert, ssl_key):
        click.echo(f"{ssl_cert}:{ssl_key}")

    runner = CliRunner()
    fail_res = runner.invoke(cli, ["--ssl-cert", "cert.pem"])
    assert fail_res.exit_code == 2
    assert "requires" in fail_res.output

    ok_res = runner.invoke(cli, ["--ssl-cert", "cert.pem", "--ssl-key", "key.pem"])
    assert ok_res.exit_code == 0
    assert ok_res.output.strip() == "cert.pem:key.pem"


def test_option_to_info_dict_exposes_constraints():
    opt = click.Option(["--a"], exclusive_with=["b"], required_with=["c"])
    info = opt.to_info_dict()
    assert info["exclusive_with"] == ("b",)
    assert info["required_with"] == ("c",)
