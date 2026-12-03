"""Built-in deterministic feature blueprints for pallets/click 8.5.1 (one per category)."""

from __future__ import annotations

from dataclasses import dataclass

from factory.schemas import FeatureCategory


@dataclass(frozen=True)
class FileEdit:
    rel_path: str
    target: str
    replacement: str


@dataclass(frozen=True)
class FeatureBlueprint:
    task_id: str
    slug: str
    title: str
    category: FeatureCategory
    target_files: list[str]
    instruction_md: str
    edits: list[FileEdit]
    test_file_name: str
    test_code: str
    fail_to_pass_names: list[str]


BLUEPRINTS: list[FeatureBlueprint] = [
    # ------------------------------------------------------------------
    # 1. Option / Parameter Validation & Mutual Exclusivity
    # ------------------------------------------------------------------
    FeatureBlueprint(
        task_id="task_01_option_exclusivity",
        slug="option_exclusivity",
        title="Option Mutual Exclusivity and Co-Requirement Constraints",
        category=FeatureCategory.OPTION_VALIDATION,
        target_files=["src/click/core.py"],
        instruction_md="""# Feature: Option Mutual Exclusivity & Co-Requirement Constraints

## Overview
Add declarative parameter dependency and mutual-exclusivity validation to `click.Option` so CLI authors can express `exclusive_with` and `required_with` constraints directly on `@click.option(...)` / `click.Option(...)` without writing repetitive custom callbacks.

## Requirements
1. **`click.Option.__init__` parameters**:
   - Add `exclusive_with: cabc.Sequence[str] | None = None` (stored as `tuple[str, ...]`, defaulting to `()`).
   - Add `required_with: cabc.Sequence[str] | None = None` (stored as `tuple[str, ...]`, defaulting to `()`).
   - Store them as `self.exclusive_with` and `self.required_with` on `Option`.
2. **Info dict**:
   - Include `"exclusive_with": self.exclusive_with` and `"required_with": self.required_with` in `Option.to_info_dict()`.
3. **Validation in `Command.parse_args(ctx, args)`**:
   - After all parameters are parsed and `UNSET` sentinels are converted to `None`:
   - Determine whether an option was explicitly provided by checking `ctx.get_parameter_source(param.name)`. Only options whose source is NOT `None` and NOT `ParameterSource.DEFAULT` count as explicitly provided (so default values never trigger false conflicts).
   - If an explicitly provided `Option` has `exclusive_with`, and any named peer parameter in `exclusive_with` was also explicitly provided, raise `click.UsageError` with a clear message mentioning both parameter names.
   - If an explicitly provided `Option` has `required_with`, and any named peer parameter in `required_with` was NOT explicitly provided (its source is `None` or `ParameterSource.DEFAULT`), raise `click.UsageError` with a clear message mentioning both parameter names.
   - Skip constraint enforcement when `ctx.resilient_parsing` is `True` (e.g., shell completion).
""",
        edits=[
            FileEdit(
                rel_path="src/click/core.py",
                target="""        ctx.args = args
        ctx._opt_prefixes.update(parser._opt_prefixes)
        return args""",
                replacement="""        if not ctx.resilient_parsing:
            self._validate_option_constraints(ctx)

        ctx.args = args
        ctx._opt_prefixes.update(parser._opt_prefixes)
        return args

    def _validate_option_constraints(self, ctx: Context) -> None:
        \"\"\"Enforce Option.exclusive_with and Option.required_with constraints.\"\"\"
        params = self.get_params(ctx)

        def _is_explicit(param_name: str | None) -> bool:
            if not param_name:
                return False
            src = ctx.get_parameter_source(param_name)
            return src is not None and src != ParameterSource.DEFAULT

        for param in params:
            if not isinstance(param, Option) or not _is_explicit(param.name):
                continue
            for other in param.exclusive_with:
                if _is_explicit(other):
                    raise UsageError(
                        f"Illegal usage: option '{param.name}' is mutually exclusive with '{other}'.",
                        ctx=ctx,
                    )
            for req in param.required_with:
                if not _is_explicit(req):
                    raise UsageError(
                        f"Illegal usage: option '{param.name}' requires '{req}'.",
                        ctx=ctx,
                    )""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""    show_choices: bool
    show_envvar: bool

    def __init__(
        self,
        param_decls: cabc.Sequence[str] | None = None,
        show_default: bool | str | None = None,
        prompt: bool | str = False,
        confirmation_prompt: bool | str = False,
        prompt_required: bool = True,
        hide_input: bool = False,
        is_flag: bool | None = None,
        flag_value: t.Any = UNSET,
        multiple: bool = False,
        count: bool = False,
        allow_from_autoenv: bool = True,
        type: types.ParamType[t.Any] | t.Any | None = None,
        help: str | None = None,
        hidden: bool = False,
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        **attrs: t.Any,
    ) -> None:""",
                replacement="""    show_choices: bool
    show_envvar: bool
    exclusive_with: tuple[str, ...]
    required_with: tuple[str, ...]

    def __init__(
        self,
        param_decls: cabc.Sequence[str] | None = None,
        show_default: bool | str | None = None,
        prompt: bool | str = False,
        confirmation_prompt: bool | str = False,
        prompt_required: bool = True,
        hide_input: bool = False,
        is_flag: bool | None = None,
        flag_value: t.Any = UNSET,
        multiple: bool = False,
        count: bool = False,
        allow_from_autoenv: bool = True,
        type: types.ParamType[t.Any] | t.Any | None = None,
        help: str | None = None,
        hidden: bool = False,
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        exclusive_with: cabc.Sequence[str] | None = None,
        required_with: cabc.Sequence[str] | None = None,
        **attrs: t.Any,
    ) -> None:""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""        self.show_choices = show_choices
        self.show_envvar = show_envvar""",
                replacement="""        self.show_choices = show_choices
        self.show_envvar = show_envvar
        self.exclusive_with = tuple(exclusive_with) if exclusive_with else ()
        self.required_with = tuple(required_with) if required_with else ()""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""            count=self.count,
            hidden=self.hidden,
        )""",
                replacement="""            count=self.count,
            hidden=self.hidden,
            exclusive_with=self.exclusive_with,
            required_with=self.required_with,
        )""",
            ),
        ],
        test_file_name="tests/test_feature_option_exclusivity.py",
        test_code="""import click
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
""",
        fail_to_pass_names=[
            "test_exclusive_with_allows_single_option",
            "test_exclusive_with_rejects_both_options",
            "test_exclusive_with_ignores_default_values",
            "test_required_with_enforces_dependency",
            "test_option_to_info_dict_exposes_constraints",
        ],
    ),
    # ------------------------------------------------------------------
    # 2. ParamType Subclass & Type-Coercion Pipeline
    # ------------------------------------------------------------------
    FeatureBlueprint(
        task_id="task_02_duration_param_type",
        slug="duration_param_type",
        title="DurationParamType for Human-Readable Time Spans",
        category=FeatureCategory.PARAM_TYPE_COERCION,
        target_files=["src/click/types.py", "src/click/__init__.py"],
        instruction_md="""# Feature: `DurationParamType` and `click.DURATION`

## Overview
Add a built-in `DurationParamType(ParamType)` class and `DURATION` singleton to `click.types` (and export both at top-level `click.DurationParamType` and `click.DURATION`) to parse human-readable duration strings into `datetime.timedelta` (or float seconds).

## Requirements
1. **Supported Input Formats**:
   - Single-unit strings: `"500ms"`, `"30s"`, `"5m"`, `"2h"`, `"1d"`, `"1w"` (case-insensitive, whitespace trimmed).
   - Decimal values with units: `"1.5h"`, `"2.5m"`.
   - Compound durations: `"1h30m"`, `"2d4h15m30s"`.
   - Plain numeric strings or `int`/`float` values (interpreted as seconds, e.g., `"12.5"` -> 12.5 seconds).
   - Existing `datetime.timedelta` instances should pass through (subject to bounds/negative validation).
2. **Configuration Options on `DurationParamType.__init__`**:
   - `as_timedelta: bool = True` — when `True`, returns `datetime.timedelta`; when `False`, returns `float` total seconds.
   - `min: datetime.timedelta | float | None = None` — inclusive lower bound.
   - `max: datetime.timedelta | float | None = None` — inclusive upper bound.
   - `allow_negative: bool = False` — if `False`, negative durations fail with `BadParameter`.
3. **Error Handling & Introspection**:
   - Invalid syntax, empty strings, unknown units, negative values (when `allow_negative=False`), or out-of-range values must call `self.fail(...)` raising `click.BadParameter`.
   - `name` attribute should be `"duration"`.
   - `to_info_dict()` should include `"as_timedelta"`, `"allow_negative"`, `"min"`, and `"max"` (serialized as float seconds or `None`).
""",
        edits=[
            FileEdit(
                rel_path="src/click/types.py",
                target="""#: A UUID parameter.
UUID: t.Final[UUIDParameterType] = UUIDParameterType()""",
                replacement="""class DurationParamType(ParamType[t.Any]):
    \"\"\"Converts human-readable duration strings (e.g. ``'1h30m'``, ``'500ms'``,
    ``'45s'``) or numeric seconds into :class:`datetime.timedelta` or float seconds.
    \"\"\"

    name = "duration"

    _UNIT_SECONDS: t.ClassVar[dict[str, float]] = {
        "ms": 0.001,
        "s": 1.0,
        "m": 60.0,
        "h": 3600.0,
        "d": 86400.0,
        "w": 604800.0,
    }

    def __init__(
        self,
        as_timedelta: bool = True,
        min: t.Any = None,
        max: t.Any = None,
        allow_negative: bool = False,
    ) -> None:
        from datetime import timedelta

        self.as_timedelta = as_timedelta
        self.allow_negative = allow_negative
        self.min: float | None = (
            min.total_seconds() if isinstance(min, timedelta) else (float(min) if min is not None else None)
        )
        self.max: float | None = (
            max.total_seconds() if isinstance(max, timedelta) else (float(max) if max is not None else None)
        )

    def to_info_dict(self) -> dict[str, t.Any]:
        info = super().to_info_dict()
        info.update(
            as_timedelta=self.as_timedelta,
            allow_negative=self.allow_negative,
            min=self.min,
            max=self.max,
        )
        return info

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> t.Any:
        import re
        from datetime import timedelta

        if isinstance(value, timedelta):
            total_seconds = value.total_seconds()
        elif isinstance(value, (int, float)) and not isinstance(value, bool):
            total_seconds = float(value)
        elif isinstance(value, str):
            raw = value.strip().lower()
            if not raw:
                self.fail("Duration cannot be empty.", param, ctx)

            sign = 1.0
            if raw[0] in ("+", "-"):
                if raw[0] == "-":
                    sign = -1.0
                raw = raw[1:].strip()

            try:
                total_seconds = sign * float(raw)
            except ValueError:
                token_re = re.compile(r"(\\d+(?:\\.\\d+)?)\\s*(ms|s|m|h|d|w)")
                pos = 0
                total = 0.0
                for match in token_re.finditer(raw):
                    if raw[pos : match.start()].strip():
                        self.fail(f"{value!r} is not a valid duration.", param, ctx)
                    num_str, unit = match.groups()
                    total += float(num_str) * self._UNIT_SECONDS[unit]
                    pos = match.end()
                if pos == 0 or raw[pos:].strip():
                    self.fail(f"{value!r} is not a valid duration.", param, ctx)
                total_seconds = sign * total
        else:
            self.fail(f"{value!r} is not a valid duration.", param, ctx)

        if not self.allow_negative and total_seconds < 0:
            self.fail(f"Duration {value!r} cannot be negative.", param, ctx)
        if self.min is not None and total_seconds < self.min:
            self.fail(f"Duration {value!r} is smaller than minimum {self.min}s.", param, ctx)
        if self.max is not None and total_seconds > self.max:
            self.fail(f"Duration {value!r} exceeds maximum {self.max}s.", param, ctx)

        return timedelta(seconds=total_seconds) if self.as_timedelta else total_seconds


#: A UUID parameter.
UUID: t.Final[UUIDParameterType] = UUIDParameterType()

#: A duration parameter.
DURATION: t.Final[DurationParamType] = DurationParamType()""",
            ),
            FileEdit(
                rel_path="src/click/__init__.py",
                target="""from .types import DateTime as DateTime
from .types import File as File""",
                replacement="""from .types import DateTime as DateTime
from .types import DURATION as DURATION
from .types import DurationParamType as DurationParamType
from .types import File as File""",
            ),
        ],
        test_file_name="tests/test_feature_duration_param_type.py",
        test_code="""from datetime import timedelta
import click
from click.testing import CliRunner


def test_duration_single_and_compound_units():
    @click.command()
    @click.option("--timeout", type=click.DURATION)
    def cli(timeout):
        click.echo(f"{int(timeout.total_seconds())}")

    runner = CliRunner()
    assert runner.invoke(cli, ["--timeout", "30s"]).output.strip() == "30"
    assert runner.invoke(cli, ["--timeout", "1h30m15s"]).output.strip() == "5415"
    assert runner.invoke(cli, ["--timeout", "2d"]).output.strip() == "172800"


def test_duration_milliseconds_and_float_seconds():
    dtype = click.DurationParamType(as_timedelta=False)
    assert dtype.convert("500ms", None, None) == 0.5
    assert dtype.convert("1.5m", None, None) == 90.0
    assert dtype.convert("12.5", None, None) == 12.5


def test_duration_bounds_validation():
    @click.command()
    @click.option(
        "--wait",
        type=click.DurationParamType(min=timedelta(seconds=5), max=timedelta(minutes=2)),
    )
    def cli(wait):
        click.echo(str(wait.total_seconds()))

    runner = CliRunner()
    assert runner.invoke(cli, ["--wait", "10s"]).exit_code == 0
    assert runner.invoke(cli, ["--wait", "2s"]).exit_code == 2
    assert runner.invoke(cli, ["--wait", "5m"]).exit_code == 2


def test_duration_rejects_negative_and_invalid_units():
    @click.command()
    @click.option("--ttl", type=click.DURATION)
    def cli(ttl):
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, ["--ttl", "-5s"]).exit_code == 2
    assert runner.invoke(cli, ["--ttl", "10x"]).exit_code == 2
    assert runner.invoke(cli, ["--ttl", ""]).exit_code == 2


def test_duration_allow_negative_and_info_dict():
    dtype = click.DurationParamType(as_timedelta=True, allow_negative=True, min=-10, max=60)
    assert dtype.convert("-5s", None, None) == timedelta(seconds=-5)
    info = dtype.to_info_dict()
    assert info["name"] == "duration"
    assert info["allow_negative"] is True
    assert info["min"] == -10.0
    assert info["max"] == 60.0
""",
        fail_to_pass_names=[
            "test_duration_single_and_compound_units",
            "test_duration_milliseconds_and_float_seconds",
            "test_duration_bounds_validation",
            "test_duration_rejects_negative_and_invalid_units",
            "test_duration_allow_negative_and_info_dict",
        ],
    ),
    # ------------------------------------------------------------------
    # 3. Command Group Routing, Aliasing & Lifecycle Hooks
    # ------------------------------------------------------------------
    FeatureBlueprint(
        task_id="task_03_group_aliases_hooks",
        slug="group_aliases_hooks",
        title="Command Group Subcommand Aliasing and Lifecycle Hooks",
        category=FeatureCategory.GROUP_ROUTING_HOOKS,
        target_files=["src/click/core.py"],
        instruction_md="""# Feature: Group Subcommand Aliasing & Lifecycle Hooks

## Overview
Extend `click.Group` with first-class subcommand aliasing and `before_command` / `after_command` lifecycle hooks.

## Requirements
1. **Subcommand Aliasing**:
   - `Group.add_command(cmd, name=None, aliases=None)` accepts an optional `aliases: cabc.Sequence[str] | None = None`.
   - `@group.command(..., aliases=[...])` and `@group.group(..., aliases=[...])` forward `aliases` to `add_command`.
   - `Group.get_command(ctx, cmd_name)` resolves registered aliases to the canonical `Command` object.
   - `Group.format_commands(ctx, formatter)` displays aliases alongside the canonical command name, e.g. `deploy (d, dep)`.
   - `Group.list_commands(ctx)` continues to return only canonical command names (no duplicate entries for aliases).
2. **Lifecycle Hooks**:
   - Add `@group.before_command` decorator (registers a callable `fn(ctx)` invoked right before the resolved subcommand's `invoke(sub_ctx)` runs).
   - Add `@group.after_command` decorator (registers a callable `fn(ctx, result)` invoked right after the resolved subcommand's `invoke(sub_ctx)` returns, receiving the subcommand `Context` and return value).
   - Multiple `before_command` and `after_command` hooks execute in registration order.
   - Hooks work for standard single-subcommand group invocations (`not self.chain`).
""",
        edits=[
            FileEdit(
                rel_path="src/click/core.py",
                target="""        self.commands = commands""",
                replacement="""        self.commands = commands
        self._aliases: dict[str, str] = {}
        self._command_aliases: dict[str, list[str]] = {}
        self._before_command_hooks: list[t.Callable[[Context], t.Any]] = []
        self._after_command_hooks: list[t.Callable[[Context, t.Any], t.Any]] = []""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""    def add_command(self, cmd: Command, name: str | None = None) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd""",
                replacement="""    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd
        if aliases:
            alias_list = list(aliases)
            self._command_aliases[name] = alias_list
            for alias in alias_list:
                self._aliases[alias] = name""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""        if self.command_class and kwargs.get("cls") is None:
            kwargs["cls"] = self.command_class

        def decorator(f: t.Callable[..., t.Any]) -> Command:
            cmd: Command = command(*args, **kwargs)(f)
            self.add_command(cmd)
            return cmd""",
                replacement="""        aliases = kwargs.pop("aliases", None)

        if self.command_class and kwargs.get("cls") is None:
            kwargs["cls"] = self.command_class

        def decorator(f: t.Callable[..., t.Any]) -> Command:
            cmd: Command = command(*args, **kwargs)(f)
            self.add_command(cmd, aliases=aliases)
            return cmd""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""        if self.group_class is not None and kwargs.get("cls") is None:
            if self.group_class is type:
                kwargs["cls"] = type(self)
            else:
                kwargs["cls"] = self.group_class

        def decorator(f: t.Callable[..., t.Any]) -> Group:
            cmd: Group = group(*args, **kwargs)(f)
            self.add_command(cmd)
            return cmd""",
                replacement="""        aliases = kwargs.pop("aliases", None)

        if self.group_class is not None and kwargs.get("cls") is None:
            if self.group_class is type:
                kwargs["cls"] = type(self)
            else:
                kwargs["cls"] = self.group_class

        def decorator(f: t.Callable[..., t.Any]) -> Group:
            cmd: Group = group(*args, **kwargs)(f)
            self.add_command(cmd, aliases=aliases)
            return cmd""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        return self.commands.get(cmd_name)""",
                replacement="""    def before_command(
        self, f: t.Callable[[Context], t.Any]
    ) -> t.Callable[[Context], t.Any]:
        \"\"\"Register a lifecycle hook called before a subcommand is invoked.\"\"\"
        self._before_command_hooks.append(f)
        return f

    def after_command(
        self, f: t.Callable[[Context, t.Any], t.Any]
    ) -> t.Callable[[Context, t.Any], t.Any]:
        \"\"\"Register a lifecycle hook called after a subcommand returns.\"\"\"
        self._after_command_hooks.append(f)
        return f

    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        if cmd_name in self.commands:
            return self.commands[cmd_name]
        canonical = self._aliases.get(cmd_name)
        if canonical is not None:
            return self.commands.get(canonical)
        return None""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""            commands.append((subcommand, cmd))""",
                replacement="""            aliases = self._command_aliases.get(subcommand)
            display_name = f"{subcommand} ({', '.join(aliases)})" if aliases else subcommand
            commands.append((display_name, cmd))""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""                sub_ctx = cmd.make_context(cmd_name, args, parent=ctx)
                with sub_ctx:
                    return _process_result(sub_ctx.command.invoke(sub_ctx))""",
                replacement="""                sub_ctx = cmd.make_context(cmd_name, args, parent=ctx)
                with sub_ctx:
                    for hook in self._before_command_hooks:
                        hook(sub_ctx)
                    rv = sub_ctx.command.invoke(sub_ctx)
                    for hook in self._after_command_hooks:
                        hook(sub_ctx, rv)
                    return _process_result(rv)""",
            ),
        ],
        test_file_name="tests/test_feature_group_aliases_hooks.py",
        test_code="""import click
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
        \"\"\"List all items.\"\"\"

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
""",
        fail_to_pass_names=[
            "test_group_command_aliases_invoke",
            "test_group_help_displays_aliases_without_duplicates",
            "test_group_before_and_after_command_hooks",
            "test_add_command_with_aliases",
        ],
    ),
    # ------------------------------------------------------------------
    # 4. Context State Propagation & Env/Config Resolution
    # ------------------------------------------------------------------
    FeatureBlueprint(
        task_id="task_04_context_state_env",
        slug="context_state_env",
        title="Context Typed State Store and Hierarchical Env Resolution",
        category=FeatureCategory.CONTEXT_STATE_CONFIG,
        target_files=["src/click/core.py"],
        instruction_md="""# Feature: Context Typed State Store & Hierarchical Env Resolution

## Overview
Add a clean, non-destructive state store (`set_state`, `get_state`, `require_state`) and a hierarchical environment variable resolver (`resolve_envvar`) to `click.Context` so nested subcommands can safely share typed configuration without mutating `ctx.obj`.

## Requirements
1. **Typed State Store on `click.Context`**:
   - Each `Context` maintains its own local `_state: dict[str, t.Any]`.
   - `ctx.set_state(key: str, value: t.Any) -> None`: sets `key` in the current context's `_state` (does not mutate parent contexts).
   - `ctx.get_state(key: str, default: t.Any = None, inherit: bool = True) -> t.Any`: returns the value from `self._state` if present; if `inherit=True`, walks up `self.parent` until found, else returns `default`.
   - `ctx.require_state(key: str, expected_type: type[T] | None = None, inherit: bool = True) -> T`: retrieves the state using `get_state` (with a sentinel); raises `LookupError` if missing, or `TypeError` if `expected_type` is provided and `not isinstance(value, expected_type)`.
2. **Hierarchical Environment Variable Resolution**:
   - `ctx.resolve_envvar(name: str, default: str | None = None, environ: cabc.Mapping[str, str] | None = None) -> str | None`:
     - Builds candidate prefixes from `ctx.auto_envvar_prefix` and ancestor `info_name`s or prefixes:
       - Specifically, if `self.auto_envvar_prefix` is set, checks `f"{self.auto_envvar_prefix}_{name}".upper().replace("-", "_")` in `environ` (defaulting to `os.environ`).
       - Walks up `self.parent` contexts checking their `auto_envvar_prefix` as fallbacks if not found in the child's prefix, and finally falls back to `name.upper().replace("-", "_")` if no prefix is set anywhere, returning `default` if none are present.
""",
        edits=[
            FileEdit(
                rel_path="src/click/core.py",
                target="""        self.obj = obj
        self._meta = getattr(parent, "meta", {})""",
                replacement="""        self.obj = obj
        self._meta = getattr(parent, "meta", {})
        self._state: dict[str, t.Any] = {}""",
            ),
            FileEdit(
                rel_path="src/click/core.py",
                target="""    def to_info_dict(self) -> dict[str, t.Any]:""",
                replacement="""    def set_state(self, key: str, value: t.Any) -> None:
        \"\"\"Store a value in this context's local state dictionary.\"\"\"
        self._state[key] = value

    def get_state(
        self, key: str, default: t.Any = None, inherit: bool = True
    ) -> t.Any:
        \"\"\"Retrieve a state value, optionally walking parent contexts.\"\"\"
        cur: Context | None = self
        while cur is not None:
            if key in cur._state:
                return cur._state[key]
            if not inherit:
                break
            cur = cur.parent
        return default

    def require_state(
        self,
        key: str,
        expected_type: type[t.Any] | None = None,
        inherit: bool = True,
    ) -> t.Any:
        \"\"\"Retrieve a required state value, raising LookupError or TypeError.\"\"\"
        sentinel = object()
        cur: Context | None = self
        value: t.Any = sentinel
        while cur is not None:
            if key in cur._state:
                value = cur._state[key]
                break
            if not inherit:
                break
            cur = cur.parent
        if value is sentinel:
            raise LookupError(f"Missing required context state key: {key!r}")
        if expected_type is not None and not isinstance(value, expected_type):
            raise TypeError(
                f"Context state {key!r} expected {expected_type.__name__}, "
                f"got {type(value).__name__}"
            )
        return value

    def resolve_envvar(
        self,
        name: str,
        default: str | None = None,
        environ: cabc.Mapping[str, str] | None = None,
    ) -> str | None:
        \"\"\"Resolve an environment variable along the context hierarchy.\"\"\"
        env = os.environ if environ is None else environ
        norm = name.upper().replace("-", "_")
        cur: Context | None = self
        has_prefix = False
        while cur is not None:
            if cur.auto_envvar_prefix:
                has_prefix = True
                candidate = f"{cur.auto_envvar_prefix}_{norm}".upper().replace("-", "_")
                if candidate in env:
                    return env[candidate]
            cur = cur.parent
        if not has_prefix and norm in env:
            return env[norm]
        return default

    def to_info_dict(self) -> dict[str, t.Any]:""",
            ),
        ],
        test_file_name="tests/test_feature_context_state_env.py",
        test_code="""import pytest
import click
from click.testing import CliRunner


def test_context_state_inheritance_and_isolation():
    @click.group()
    @click.pass_context
    def cli(ctx):
        ctx.set_state("tenant", "acme")
        ctx.set_state("retries", 3)

    @cli.command()
    @click.pass_context
    def child(ctx):
        # Override in child should not mutate parent
        ctx.set_state("retries", 5)
        assert ctx.get_state("tenant") == "acme"
        assert ctx.get_state("retries") == 5
        assert ctx.parent.get_state("retries") == 3
        assert ctx.get_state("tenant", inherit=False) is None
        click.echo(f"{ctx.get_state('tenant')}:{ctx.get_state('retries')}")

    runner = CliRunner()
    res = runner.invoke(cli, ["child"])
    assert res.exit_code == 0
    assert res.output.strip() == "acme:5"


def test_context_require_state_checks_missing_and_type():
    @click.command()
    def cmd():
        pass

    with click.Context(cmd) as ctx:
        with pytest.raises(LookupError):
            ctx.require_state("db_url")

        ctx.set_state("port", "not-an-int")
        with pytest.raises(TypeError):
            ctx.require_state("port", expected_type=int)

        ctx.set_state("port", 5432)
        assert ctx.require_state("port", expected_type=int) == 5432


def test_context_resolve_envvar_hierarchy():
    @click.group()
    def root():
        pass

    @root.command()
    def sub():
        pass

    env = {
        "MYAPP_API_KEY": "root-key",
        "MYAPP_SUB_TIMEOUT": "15",
    }
    with click.Context(root, info_name="root", auto_envvar_prefix="MYAPP") as parent_ctx:
        with click.Context(sub, info_name="sub", parent=parent_ctx, auto_envvar_prefix="MYAPP_SUB") as child_ctx:
            assert child_ctx.resolve_envvar("timeout", environ=env) == "15"
            assert child_ctx.resolve_envvar("api-key", environ=env) == "root-key"
            assert child_ctx.resolve_envvar("missing", default="fallback", environ=env) == "fallback"
""",
        fail_to_pass_names=[
            "test_context_state_inheritance_and_isolation",
            "test_context_require_state_checks_missing_and_type",
            "test_context_resolve_envvar_hierarchy",
        ],
    ),
    # ------------------------------------------------------------------
    # 5. Help Formatter & Structured CLI Output
    # ------------------------------------------------------------------
    FeatureBlueprint(
        task_id="task_05_structured_help_export",
        slug="structured_help_export",
        title="Structured JSON & Markdown Help Export",
        category=FeatureCategory.HELP_FORMATTER_OUTPUT,
        target_files=["src/click/core.py", "src/click/decorators.py", "src/click/__init__.py"],
        instruction_md="""# Feature: Structured JSON & Markdown Help Export

## Overview
Enable Click commands and groups to export their help metadata as structured JSON or Markdown documentation, plus provide a `@click.help_format_option()` decorator for CLI consumers.

## Requirements
1. **`Command.get_help_data(self, ctx: Context) -> dict[str, t.Any]`**:
   - Returns a JSON-serializable dictionary describing the command:
     - `"name"`: `ctx.info_name or self.name`
     - `"usage"`: `self.get_usage(ctx).strip()`
     - `"help"`: cleaned help text (before `\f`, or `""` if `None`)
     - `"options"`: list of dicts for non-hidden `Option` parameters (`name`, `opts`, `secondary_opts`, `type`, `required`, `default`, `help`)
     - `"arguments"`: list of dicts for `Argument` parameters (`name`, `type`, `required`, `nargs`, `help`)
     - `"commands"`: (if `isinstance(self, Group)`) list of dicts (`name`, `help`) for non-hidden subcommands
2. **`Command.format_help_json(self, ctx: Context, indent: int = 2) -> str`**:
   - Serializes `self.get_help_data(ctx)` using `json.dumps(..., indent=indent)`.
3. **`Command.format_help_markdown(self, ctx: Context) -> str`**:
   - Renders a clean Markdown document containing:
     - `# <name>` heading
     - Help description paragraph (if present)
     - `## Usage` fenced code block
     - `## Options` table or bullet list (if options exist)
     - `## Arguments` list (if arguments exist)
     - `## Commands` list (if subcommands exist)
4. **`@click.help_format_option(*param_decls, **kwargs)`** in `click.decorators` (exported as `click.help_format_option`):
   - Adds an eager `--help-format` option accepting `Choice(["text", "json", "markdown"], case_sensitive=False)`.
   - When passed on the CLI, prints `ctx.get_help()` (`text`), `ctx.command.format_help_json(ctx)` (`json`), or `ctx.command.format_help_markdown(ctx)` (`markdown`) and exits with `ctx.exit()`.
""",
        edits=[
            FileEdit(
                rel_path="src/click/core.py",
                target="""    def format_help(self, ctx: Context, formatter: HelpFormatter) -> None:""",
                replacement="""    def get_help_data(self, ctx: Context) -> dict[str, t.Any]:
        \"\"\"Return structured help metadata for JSON/Markdown export.\"\"\"
        help_text = ""
        if self.help is not None:
            help_text = inspect.cleandoc(self.help).partition("\\f")[0].strip()

        options_data: list[dict[str, t.Any]] = []
        arguments_data: list[dict[str, t.Any]] = []

        for param in self.get_params(ctx):
            if isinstance(param, Option):
                if param.hidden:
                    continue
                default_val = param._hide_unset(param._resolve_lazy_default(param.default))
                if callable(default_val):
                    default_val = repr(default_val)
                options_data.append(
                    {
                        "name": param.name,
                        "opts": list(param.opts),
                        "secondary_opts": list(param.secondary_opts),
                        "type": param.type.name,
                        "required": param.required,
                        "default": default_val,
                        "help": param.help or "",
                    }
                )
            elif isinstance(param, Argument):
                arguments_data.append(
                    {
                        "name": param.name,
                        "type": param.type.name,
                        "required": param.required,
                        "nargs": param.nargs,
                        "help": param.help or "",
                    }
                )

        data: dict[str, t.Any] = {
            "name": ctx.info_name or self.name or "",
            "usage": self.get_usage(ctx).strip(),
            "help": help_text,
            "options": options_data,
            "arguments": arguments_data,
        }

        if isinstance(self, Group):
            cmds: list[dict[str, str]] = []
            for sub_name in self.list_commands(ctx):
                sub_cmd = self.get_command(ctx, sub_name)
                if sub_cmd is None or sub_cmd.hidden:
                    continue
                cmds.append(
                    {
                        "name": sub_name,
                        "help": sub_cmd.get_short_help_str(),
                    }
                )
            data["commands"] = cmds

        return data

    def format_help_json(self, ctx: Context, indent: int = 2) -> str:
        \"\"\"Render structured help metadata as a JSON string.\"\"\"
        import json

        return json.dumps(self.get_help_data(ctx), indent=indent, default=str)

    def format_help_markdown(self, ctx: Context) -> str:
        \"\"\"Render structured help metadata as Markdown documentation.\"\"\"
        data = self.get_help_data(ctx)
        lines: list[str] = [f"# {data['name']}"]
        if data["help"]:
            lines.extend(["", data["help"]])
        lines.extend(["", "## Usage", "", "```", data["usage"], "```"])

        if data["arguments"]:
            lines.extend(["", "## Arguments", ""])
            for arg in data["arguments"]:
                req = " (required)" if arg["required"] else ""
                desc = f" — {arg['help']}" if arg["help"] else ""
                lines.append(f"- `{arg['name']}` (`{arg['type']}`){req}{desc}")

        if data["options"]:
            lines.extend(["", "## Options", ""])
            for opt in data["options"]:
                flags = ", ".join(f"`{f}`" for f in [*opt["opts"], *opt["secondary_opts"]])
                desc = f" — {opt['help']}" if opt["help"] else ""
                lines.append(f"- {flags} (`{opt['type']}`){desc}")

        if data.get("commands"):
            lines.extend(["", "## Commands", ""])
            for cmd in data["commands"]:
                desc = f" — {cmd['help']}" if cmd["help"] else ""
                lines.append(f"- `{cmd['name']}`{desc}")

        return "\\n".join(lines)

    def format_help(self, ctx: Context, formatter: HelpFormatter) -> None:""",
            ),
            FileEdit(
                rel_path="src/click/decorators.py",
                target="""    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)""",
                replacement="""    kwargs.setdefault("callback", show_help)

    return option(*param_decls, **kwargs)


def help_format_option(*param_decls: str, **kwargs: t.Any) -> t.Callable[[FC], FC]:
    \"\"\"Pre-configured ``--help-format`` option supporting ``text``, ``json``,
    and ``markdown`` output formats.
    \"\"\"
    from .types import Choice

    def show_formatted_help(ctx: Context, param: Parameter, value: str | None) -> None:
        if not value or ctx.resilient_parsing:
            return
        fmt = value.lower()
        if fmt == "json":
            echo(ctx.command.format_help_json(ctx), color=ctx.color)
        elif fmt == "markdown":
            echo(ctx.command.format_help_markdown(ctx), color=ctx.color)
        else:
            echo(ctx.get_help(), color=ctx.color)
        ctx.exit()

    if not param_decls:
        param_decls = ("--help-format",)

    kwargs.setdefault("type", Choice(["text", "json", "markdown"], case_sensitive=False))
    kwargs.setdefault("expose_value", False)
    kwargs.setdefault("is_eager", True)
    kwargs.setdefault("help", _("Show help in the specified format and exit."))
    kwargs.setdefault("callback", show_formatted_help)

    return option(*param_decls, **kwargs)""",
            ),
            FileEdit(
                rel_path="src/click/__init__.py",
                target="""from .decorators import help_option as help_option""",
                replacement="""from .decorators import help_format_option as help_format_option
from .decorators import help_option as help_option""",
            ),
        ],
        test_file_name="tests/test_feature_structured_help_export.py",
        test_code="""import json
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
""",
        fail_to_pass_names=[
            "test_help_format_json_output",
            "test_help_format_markdown_output",
            "test_help_data_excludes_hidden_options_and_commands",
        ],
    ),
]
