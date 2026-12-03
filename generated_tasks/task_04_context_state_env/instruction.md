# Feature: Context Typed State Store & Hierarchical Env Resolution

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
