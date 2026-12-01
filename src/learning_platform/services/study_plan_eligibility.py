"""Shared Study Plan eligibility rules for generation and validation."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import TypeVar

RecordT = TypeVar("RecordT")


def select_plan_eligible_units(
    records: Iterable[RecordT],
    *,
    unit_type: Callable[[RecordT], str],
    content_bearing: Callable[[RecordT], bool],
    children: Callable[[RecordT], Iterable[object]],
) -> tuple[list[RecordT], bool]:
    """Select normal teachable units or explicit degraded leaf modules.

    Normal eligibility is limited to LESSON/TOPIC. Only when none exist are
    content-bearing leaf MODULE records selected in degraded mode. COURSE
    records are never eligible.
    """
    records_list = list(records)
    normal = [record for record in records_list if unit_type(record) in {"lesson", "topic"}]
    if normal:
        return normal, False

    degraded = [
        record
        for record in records_list
        if unit_type(record) == "module" and content_bearing(record) and not list(children(record))
    ]
    return degraded, bool(degraded)
