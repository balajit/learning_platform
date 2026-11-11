"""Shared text helpers."""

from __future__ import annotations


def truncate(value: object, limit: int = 1024) -> tuple[str, bool]:
    """Coerce ``value`` to ``str`` and cap at ``limit`` chars.

    Returns ``(text, was_truncated)`` so callers can record loss explicitly
    instead of silently slicing with ``[:N]``.
    """
    text = "" if value is None else str(value)
    if len(text) > limit:
        return text[:limit], True
    return text, False
