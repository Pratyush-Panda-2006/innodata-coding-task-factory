# Feature: Option Mutual Exclusivity & Co-Requirement Constraints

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
