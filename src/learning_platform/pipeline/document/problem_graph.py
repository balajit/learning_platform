"""Source-backed worked-problem graph records for M4.

The graph records observed relationships only. It never solves, reorders, or
repairs source material.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping


_BOUNDARY_HEADING_RE = re.compile(
    r"^(?:worked\s+)?(?:example|problem|solution)"
    r"(?:\s+(?:[A-Za-z]|\d+))?\s*[:.)-]?\s*$",
    re.IGNORECASE,
)
_BOUNDARY_LABEL_RE = re.compile(
    r"^(?:worked\s+)?(?:example|problem|solution)\s+(?:[A-Za-z]|\d+)"
    r"\s*[:.)-]\s+",
    re.IGNORECASE,
)


def _unique(values: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    result: list[str] = []
    for value in values:
        value = str(value)
        if value and value not in result:
            result.append(value)
    return tuple(result)


def _node_text(node: Mapping[str, Any]) -> str:
    content = node.get("content") or {}
    if content.get("type") == "equation":
        return str(content.get("latex") or "")
    text = content.get("text") or ""
    if isinstance(text, dict):
        return "".join(str(run.get("text", "")) for run in text.get("runs", ()))
    return str(text)


def _node_references(node: Mapping[str, Any]) -> tuple[str, ...]:
    references: list[str] = []
    metadata = node.get("metadata") or {}
    for key in ("source_references", "extraction_source_references"):
        references.extend(str(item) for item in metadata.get(key, ()) or ())
    content = node.get("content") or {}
    text = content.get("text") or {}
    if isinstance(text, dict):
        for run in text.get("runs", ()) or ():
            references.extend(
                str(item)
                for item in (run.get("metadata") or {}).get("source_references", ()) or ()
            )
    return _unique(references)


def _inline_equation_references(node: Mapping[str, Any]) -> tuple[str, ...]:
    content = node.get("content") or {}
    text = content.get("text") or {}
    if not isinstance(text, dict):
        return ()
    references: list[str] = []
    for index, run in enumerate(text.get("runs", ()) or ()):
        metadata = run.get("metadata") or {}
        if not metadata.get("math"):
            continue
        references.append(f"{node.get('id', 'node')}:inline-equation:{index}")
    return tuple(references)


def problem_boundary_marker(node: Mapping[str, Any]) -> str | None:
    """Return an explicit source marker, never an incidental keyword match.

    Headings are structural evidence. Paragraph labels are accepted only when
    they begin with a numbered/lettered problem marker and a delimiter. Plain
    prose containing words such as ``finding`` or ``solution`` is not a
    boundary signal.
    """
    content_type = (node.get("content") or {}).get("type")
    text = " ".join(_node_text(node).split())
    if content_type == "heading" and _BOUNDARY_HEADING_RE.fullmatch(text):
        return text.casefold()
    if content_type == "paragraph" and _BOUNDARY_LABEL_RE.match(text):
        return text.split(":", 1)[0].strip().casefold()
    return None


def source_backed_problem_groups(
    nodes: list[dict],
) -> tuple[tuple[str, tuple[dict, ...]], ...]:
    """Group only content inside explicit, ownership-compatible boundaries.

    A marker starts a problem scope and the next heading, explicit marker,
    table/figure, column change, or large vertical gap closes it. This is a
    conservative association contract: unsupported or ambiguous content is
    left as ordinary canonical content instead of being assigned to a graph.
    """
    groups: list[tuple[str, tuple[dict, ...]]] = []
    current_id: str | None = None
    current: list[dict] = []
    current_column: object = None
    current_page: object = None
    last_bottom: float | None = None

    def finish() -> None:
        nonlocal current_id, current, current_column, current_page, last_bottom
        if current_id is not None:
            equation_present = any(
                (node.get("content") or {}).get("type") == "equation"
                or _inline_equation_references(node)
                for node in current
            )
            if equation_present and len(current) > 1:
                groups.append((current_id, tuple(current)))
        current_id = None
        current = []
        current_column = None
        current_page = None
        last_bottom = None

    for node in nodes:
        content_type = (node.get("content") or {}).get("type")
        marker = problem_boundary_marker(node)
        if marker is not None:
            finish()
            current_id = f"problem:{node.get('page', 0)}:{node.get('id', marker)}"
            current = [node]
            current_column = node.get("column_no")
            current_page = node.get("page")
            node.setdefault("metadata", {})["problem_boundary"] = {
                "id": current_id,
                "marker": marker,
                "evidence": list(_node_references(node)),
            }
            last_bottom = float((node.get("bbox") or {}).get("y", 0.0)) + float(
                (node.get("bbox") or {}).get("height", 0.0)
            )
            continue
        if current_id is None:
            continue
        if content_type in {"heading", "figure", "table"}:
            finish()
            continue
        if node.get("column_no") != current_column:
            finish()
            continue
        if node.get("page") != current_page:
            finish()
            continue
        bbox = node.get("bbox") or {}
        top = float(bbox.get("y", 0.0))
        if last_bottom is not None and top - last_bottom > 96.0:
            finish()
            continue
        current.append(node)
        node.setdefault("metadata", {})["problem_boundary"] = {
            "id": current_id,
            "evidence": list(_node_references(node)),
        }
        last_bottom = top + float(bbox.get("height", 0.0))
    finish()
    return tuple(groups)


@dataclass(frozen=True, slots=True)
class ProblemRelationship:
    """One observed or explicitly unresolved edge between source-backed steps."""

    source_step_id: str
    target_step_id: str
    kind: str
    status: str = "observed"
    source_references: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "source_step_id": self.source_step_id,
            "target_step_id": self.target_step_id,
            "kind": self.kind,
            "status": self.status,
            "source_references": list(self.source_references),
            "diagnostics": list(self.diagnostics),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ProblemRelationship:
        return cls(
            source_step_id=str(value.get("source_step_id", "")),
            target_step_id=str(value.get("target_step_id", "")),
            kind=str(value.get("kind", "")),
            status=str(value.get("status", "unresolved")),
            source_references=tuple(str(item) for item in value.get("source_references", ())),
            diagnostics=tuple(str(item) for item in value.get("diagnostics", ())),
        )


@dataclass(frozen=True, slots=True)
class ProblemStep:
    """One ordered source-backed worked-problem step."""

    step_id: str
    order: int
    kind: str
    source_references: tuple[str, ...] = ()
    prose_references: tuple[str, ...] = ()
    equation_references: tuple[str, ...] = ()
    content: str = ""
    variable_bindings: tuple[tuple[str, str], ...] = ()
    unit_bindings: tuple[tuple[str, str], ...] = ()
    status: str = "observed"
    diagnostics: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "step_id": self.step_id,
            "order": self.order,
            "kind": self.kind,
            "source_references": list(self.source_references),
            "prose_references": list(self.prose_references),
            "equation_references": list(self.equation_references),
            "content": self.content,
            "variable_bindings": {key: value for key, value in self.variable_bindings},
            "unit_bindings": {key: value for key, value in self.unit_bindings},
            "status": self.status,
            "diagnostics": list(self.diagnostics),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ProblemStep:
        return cls(
            step_id=str(value.get("step_id", "")),
            order=int(value.get("order", 0)),
            kind=str(value.get("kind", "unresolved")),
            source_references=tuple(str(item) for item in value.get("source_references", ())),
            prose_references=tuple(str(item) for item in value.get("prose_references", ())),
            equation_references=tuple(str(item) for item in value.get("equation_references", ())),
            content=str(value.get("content", "")),
            variable_bindings=tuple(
                sorted(
                    (str(key), str(item))
                    for key, item in (value.get("variable_bindings") or {}).items()
                )
            ),
            unit_bindings=tuple(
                sorted(
                    (str(key), str(item))
                    for key, item in (value.get("unit_bindings") or {}).items()
                )
            ),
            status=str(value.get("status", "unresolved")),
            diagnostics=tuple(str(item) for item in value.get("diagnostics", ())),
        )


@dataclass(frozen=True, slots=True)
class ProblemSolution:
    """Deterministic ordered graph for a fully or partially worked problem."""

    steps: tuple[ProblemStep, ...] = ()
    relationships: tuple[ProblemRelationship, ...] = ()
    source_references: tuple[str, ...] = ()
    status: str = "observed"
    schema_version: str = "1"

    def __post_init__(self) -> None:
        ids = [step.step_id for step in self.steps]
        if any(not value for value in ids):
            raise ValueError("problem steps require stable source-backed identifiers")
        if len(ids) != len(set(ids)):
            raise ValueError("problem step identifiers must be unique")
        object.__setattr__(
            self,
            "steps",
            tuple(sorted(self.steps, key=lambda step: (step.order, step.step_id))),
        )
        derived_references = (
            *self.source_references,
            *(reference for step in self.steps for reference in step.source_references),
            *(
                reference
                for relationship in self.relationships
                for reference in relationship.source_references
            ),
        )
        object.__setattr__(self, "source_references", _unique(derived_references))
        aggregate = self._aggregate_status()
        if self.status == "observed" and aggregate != "observed":
            object.__setattr__(self, "status", aggregate)

    def _aggregate_status(self) -> str:
        if not self.steps:
            return "unresolved"
        if any(step.status != "observed" for step in self.steps):
            return "partial"
        if any(relationship.status != "observed" for relationship in self.relationships):
            return "partial"
        return "observed"

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "source_references": list(self.source_references),
            "steps": [step.to_dict() for step in self.steps],
            "relationships": [item.to_dict() for item in self.relationships],
        }

    def to_json(self) -> str:
        return json.dumps(
            self.to_dict(), ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ProblemSolution:
        return cls(
            steps=tuple(ProblemStep.from_dict(item) for item in value.get("steps", ())),
            relationships=tuple(
                ProblemRelationship.from_dict(item) for item in value.get("relationships", ())
            ),
            source_references=tuple(str(item) for item in value.get("source_references", ())),
            status=str(value.get("status", "unresolved")),
            schema_version=str(value.get("schema_version", "1")),
        )


def build_problem_solution(
    steps: tuple[ProblemStep, ...] | list[ProblemStep],
    relationships: tuple[ProblemRelationship, ...] | list[ProblemRelationship] = (),
) -> ProblemSolution:
    """Build a graph from explicit records without inferring missing edges."""
    step_ids = {step.step_id for step in steps}
    normalized: list[ProblemRelationship] = []
    for relationship in relationships:
        if (
            relationship.source_step_id not in step_ids
            or relationship.target_step_id not in step_ids
        ):
            normalized.append(
                ProblemRelationship(
                    relationship.source_step_id,
                    relationship.target_step_id,
                    relationship.kind,
                    "unresolved",
                    relationship.source_references,
                    (*relationship.diagnostics, "missing-step-reference"),
                )
            )
        else:
            normalized.append(relationship)
    return ProblemSolution(tuple(steps), tuple(normalized))


__all__ = [
    "ProblemRelationship",
    "ProblemSolution",
    "ProblemStep",
    "build_problem_solution",
]
