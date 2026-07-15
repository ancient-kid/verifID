"""Shared, source-agnostic cleaning helpers used by every adapter.

Twibot-20 stores every value as a string with a trailing space and uses the
literal ``"None"`` for missing data (e.g. ``"136 "``, ``"None "``,
``"False "``). The Chrome extension emits native JSON types but may deliver
compact human strings (``"70.6M"``) or a coarse ``"Joined September 2009"``
hint. These functions centralize all of that coercion so the adapters stay
declarative and the two sources converge on identical typed values.

All functions are pure and total: given junk they return a sensible empty
value (``""``/``None``) rather than raising, so a single malformed field never
aborts a whole record.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

__all__ = [
    "clean_text",
    "clean_optional_str",
    "to_bool",
    "to_optional_int",
    "parse_compact_number",
    "parse_twitter_datetime",
    "parse_joined_hint",
]

# Sentinels that mean "absent" once whitespace is stripped.
_NULLISH: frozenset[str] = frozenset({"", "none", "null", "nan"})

_MONTH_ABBR: dict[str, int] = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH_FULL: dict[str, int] = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11,
    "december": 12,
}

_COMPACT_NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([kmb])?", re.IGNORECASE)
_COMPACT_MULTIPLIER: dict[str, int] = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}
_JOINED_PREFIX_RE = re.compile(r"^\s*joined\s+", re.IGNORECASE)


def _raw_str(value: object) -> str:
    """Return a whitespace-stripped string form of any value.

    Args:
        value: Any value; ``None`` becomes an empty string.

    Returns:
        The stripped string representation.
    """
    if value is None:
        return ""
    return str(value).strip()


def _is_nullish(stripped: str) -> bool:
    """Report whether a stripped string represents a missing value.

    Args:
        stripped: An already-stripped string.

    Returns:
        True if the string is empty or a null sentinel (case-insensitive).
    """
    return stripped.lower() in _NULLISH


def clean_text(value: object) -> str:
    """Clean a free-text field, mapping missing values to an empty string.

    Suitable for bio, display name, and tweet text, where "absent" is best
    represented as ``""``.

    Args:
        value: The raw field value.

    Returns:
        The cleaned text, or ``""`` if the value is missing/null.
    """
    stripped = _raw_str(value)
    return "" if _is_nullish(stripped) else stripped


def clean_optional_str(value: object) -> str | None:
    """Clean an optional string field, mapping missing values to ``None``.

    Suitable for avatar URL and similar fields where absence is meaningful.

    Args:
        value: The raw field value.

    Returns:
        The cleaned string, or ``None`` if missing/null.
    """
    stripped = _raw_str(value)
    return None if _is_nullish(stripped) else stripped


def to_bool(value: object) -> bool:
    """Coerce a raw value to a boolean.

    Accepts native booleans and the string encodings Twitter/Twibot use
    (``"True"``/``"False"``, ``"1"``/``"0"``).

    Args:
        value: The raw field value.

    Returns:
        The boolean interpretation; missing/unknown values yield ``False``.
    """
    if isinstance(value, bool):
        return value
    return _raw_str(value).lower() in {"true", "1", "yes"}


def to_optional_int(value: object) -> int | None:
    """Coerce a raw value to a non-negative-friendly integer, or ``None``.

    Handles native numbers and plain digit strings (with optional commas). For
    human-formatted compact numbers (``"70.6M"``) use
    :func:`parse_compact_number` instead.

    Args:
        value: The raw field value.

    Returns:
        The integer value, or ``None`` if missing/unparseable.
    """
    if isinstance(value, bool):  # guard: bool is a subclass of int
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    stripped = _raw_str(value)
    if _is_nullish(stripped):
        return None
    try:
        return int(float(stripped.replace(",", "")))
    except ValueError:
        return None


def parse_compact_number(value: object) -> int | None:
    """Parse a possibly compact numeric string such as ``"70.6M"`` or ``"1,234"``.

    Mirrors the extension's own compact-number parsing so DOM-sourced counts and
    dataset counts land on the same integers.

    Args:
        value: The raw field value (native number or human string).

    Returns:
        The integer value, or ``None`` if missing/unparseable.
    """
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return int(value)
    stripped = _raw_str(value).replace(",", "")
    if _is_nullish(stripped):
        return None
    match = _COMPACT_NUMBER_RE.search(stripped)
    if match is None:
        return None
    magnitude = float(match.group(1))
    suffix = (match.group(2) or "").lower()
    return round(magnitude * _COMPACT_MULTIPLIER.get(suffix, 1))


def parse_twitter_datetime(value: object) -> datetime | None:
    """Parse Twitter's ``created_at`` format, e.g. ``"Tue Feb 04 12:13:10 +0000 2020"``.

    Parsing is locale-independent (month names are matched via an internal
    table) so it behaves identically on any host.

    Args:
        value: The raw ``created_at`` field.

    Returns:
        A timezone-aware :class:`datetime`, or ``None`` if unparseable.
    """
    stripped = _raw_str(value)
    if _is_nullish(stripped):
        return None
    parts = stripped.split()
    if len(parts) != 6:
        return None
    _weekday, month_token, day, clock, offset, year = parts
    month = _MONTH_ABBR.get(month_token.lower())
    if month is None:
        return None
    try:
        hour, minute, second = (int(piece) for piece in clock.split(":"))
        tzinfo = _parse_utc_offset(offset)
        return datetime(int(year), month, int(day), hour, minute, second, tzinfo=tzinfo)
    except (ValueError, TypeError):
        return None


def parse_joined_hint(value: object) -> datetime | None:
    """Parse the extension's coarse join hint, e.g. ``"Joined September 2009"``.

    Only month and year are available from the profile header, so the day
    defaults to the 1st. This granularity gap is negligible for the
    multi-year-old accounts that dominate account-age features.

    Args:
        value: The raw hint (with or without a leading "Joined").

    Returns:
        A UTC :class:`datetime` at the first of the month, or ``None`` if
        unparseable.
    """
    stripped = _JOINED_PREFIX_RE.sub("", _raw_str(value))
    if _is_nullish(stripped):
        return None
    tokens = stripped.split()
    if len(tokens) != 2:
        return None
    month = _MONTH_FULL.get(tokens[0].lower()) or _MONTH_ABBR.get(tokens[0].lower())
    if month is None:
        return None
    try:
        return datetime(int(tokens[1]), month, 1, tzinfo=timezone.utc)
    except ValueError:
        return None


def _parse_utc_offset(offset: str) -> timezone:
    """Convert a ``"+0000"``/``"-0530"`` style offset into a ``timezone``.

    Args:
        offset: A signed four-digit UTC offset.

    Returns:
        The corresponding fixed-offset timezone.

    Raises:
        ValueError: If the offset is malformed.
    """
    if len(offset) != 5 or offset[0] not in "+-":
        raise ValueError(f"Malformed UTC offset: {offset!r}")
    sign = 1 if offset[0] == "+" else -1
    hours, minutes = int(offset[1:3]), int(offset[3:5])
    return timezone(sign * timedelta(hours=hours, minutes=minutes))
