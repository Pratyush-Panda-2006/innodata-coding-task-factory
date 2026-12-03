# Feature: `DurationParamType` and `click.DURATION`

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
