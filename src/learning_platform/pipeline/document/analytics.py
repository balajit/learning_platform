"""Contribution analytics for special-case passes. No behavior change.

Usage: decorate a special-case pass with @track("name"), and call
record(name, key, n) inside for merges/splits/flags. All state is
in-memory; dump() returns a JSON-able summary. Disabled by default
unless enabled (env LEARNING_PLATFORM_ANALYTICS=1 or enable() call)
so normal runs pay ~zero cost.
"""

from __future__ import annotations

import functools
import os
from collections import Counter

_calls: Counter = Counter()
_events: Counter = Counter()
_enabled = os.environ.get("LEARNING_PLATFORM_ANALYTICS", "") == "1"


def enable() -> None:
    global _enabled
    _enabled = True


def reset() -> None:
    _calls.clear()
    _events.clear()


def record(name: str, key: str, n: int = 1) -> None:
    if not _enabled:
        return
    _events[f"{name}.{key}"] += n


def track(name: str):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            if _enabled:
                _calls[name] += 1
            return fn(*args, **kwargs)

        wrapper._analytics_name = name
        return wrapper

    return deco


def dump() -> dict:
    return {"calls": dict(_calls), "events": dict(_events)}
