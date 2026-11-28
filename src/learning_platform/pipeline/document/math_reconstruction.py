"""Additive serialization and outcome contract for mathematical reconstruction.

This module deliberately delegates parsing and LaTeX rendering to
``math_helper``. It records what the existing parser observed without treating
fallback text or a nonempty projection as structural success.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum

from learning_platform.pipeline.document.math_helper import MathNode, MathToken, parse_equation


class MathReconstructionStatus(StrEnum):
    """Explicit outcomes for one mathematical reconstruction attempt."""

    RECONSTRUCTED = "reconstructed"
    RECONSTRUCTED_WITH_WARNINGS = "reconstructed_with_warnings"
    PARTIALLY_RECONSTRUCTED = "partially_reconstructed"
    PRESERVED_UNRESOLVED = "preserved_unresolved"
    UNRESOLVED = "unresolved"
    UNSUPPORTED = "unsupported"
    EXTRACTION_FAILURE = "extraction_failure"


_STATUS_VALUES = frozenset(status.value for status in MathReconstructionStatus)


def _ordered_unique(values) -> tuple[str, ...]:
    result: list[str] = []
    for value in values or ():
        if value is not None and value not in result:
            result.append(str(value))
    return tuple(result)


def _json_value(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(key): _json_value(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    return None


def _token_ownership(tokens: tuple[MathToken, ...]) -> tuple[dict[str, object], ...]:
    return tuple(
        {
            "bound_to": token.bound_to,
            "claimed_by": _json_value(token.claimed_by),
            "group": token.group,
            "token_index": index,
        }
        for index, token in enumerate(tokens)
    )


@dataclass(frozen=True, slots=True)
class MathReconstructionResult:
    """Serializable reconstruction result with explicit uncertainty."""

    status: str
    node: MathNode | None = None
    latex: str = ""
    fallback_text: str = ""
    warnings: tuple[str, ...] = ()
    unsupported_constructs: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()
    source_references: tuple[str, ...] = ()
    transformation_ids: tuple[str, ...] = ()
    tokens: tuple[dict[str, object], ...] = ()
    token_ownership: tuple[dict[str, object], ...] = ()

    def __post_init__(self) -> None:
        if self.status not in _STATUS_VALUES:
            raise ValueError(f"unsupported math reconstruction status: {self.status!r}")
        object.__setattr__(self, "warnings", _ordered_unique(self.warnings))
        object.__setattr__(self, "unsupported_constructs",
                           _ordered_unique(self.unsupported_constructs))
        object.__setattr__(self, "diagnostics", _ordered_unique(self.diagnostics))
        object.__setattr__(self, "source_references",
                           _ordered_unique(self.source_references))
        object.__setattr__(self, "transformation_ids",
                           _ordered_unique(self.transformation_ids))

    def to_dict(self) -> dict[str, object]:
        """Return deterministic, JSON-compatible reconstruction evidence."""
        return {
            "diagnostics": list(self.diagnostics),
            "fallback_text": self.fallback_text,
            "latex": self.latex,
            "node": self.node.to_dict() if self.node is not None else None,
            "source_references": list(self.source_references),
            "status": self.status,
            "token_ownership": [dict(row) for row in self.token_ownership],
            "tokens": [dict(token) for token in self.tokens],
            "transformation_ids": list(self.transformation_ids),
            "unsupported_constructs": list(self.unsupported_constructs),
            "warnings": list(self.warnings),
        }

    def to_json(self) -> str:
        """Return canonical JSON suitable for stable evidence comparisons."""
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"))


def reconstruct_equation(
    tokens: list[MathToken] | tuple[MathToken, ...],
    bars=(),
    *,
    fallback_text: str = "",
    status: str | MathReconstructionStatus | None = None,
    warnings=(),
    unsupported_constructs=(),
    diagnostics=(),
    source_references=(),
    transformation_ids=(),
) -> MathReconstructionResult:
    """Parse once and retain an explicit outcome plus source ownership.

    ``status`` is an analyst/provider assertion for cases such as unsupported
    constructs or extraction failure. Without one, this function derives only
    the narrow statuses supported by the existing parser result.
    """
    token_tuple = tuple(tokens)
    requested_status = status.value if isinstance(status, MathReconstructionStatus) else status
    if requested_status in {
        MathReconstructionStatus.EXTRACTION_FAILURE.value,
        MathReconstructionStatus.UNSUPPORTED.value,
        MathReconstructionStatus.UNRESOLVED.value,
        MathReconstructionStatus.PRESERVED_UNRESOLVED.value,
    }:
        node = None
    else:
        try:
            node = parse_equation(list(token_tuple), bars=bars)
        except Exception as exc:  # noqa: BLE001 - preserve parser failure explicitly
            node = None
            requested_status = MathReconstructionStatus.EXTRACTION_FAILURE.value
            diagnostics = (*diagnostics, type(exc).__name__)

    if requested_status is None:
        if node is None:
            result_status = MathReconstructionStatus.PRESERVED_UNRESOLVED.value
        elif warnings:
            result_status = MathReconstructionStatus.RECONSTRUCTED_WITH_WARNINGS.value
        else:
            result_status = MathReconstructionStatus.RECONSTRUCTED.value
    else:
        result_status = requested_status

    refs = _ordered_unique((*source_references,
                            *(ref for token in token_tuple for ref in token.source_references)))
    transforms = _ordered_unique((*transformation_ids,
                                  *(item for token in token_tuple
                                    for item in token.transformation_ids)))
    serialized_tokens = tuple(token.to_dict(index) for index, token in enumerate(token_tuple))
    return MathReconstructionResult(
        status=result_status,
        node=node,
        latex=node.to_latex() if node is not None else "",
        fallback_text=fallback_text,
        warnings=tuple(warnings),
        unsupported_constructs=tuple(unsupported_constructs),
        diagnostics=tuple(diagnostics),
        source_references=refs,
        transformation_ids=transforms,
        tokens=serialized_tokens,
        token_ownership=_token_ownership(token_tuple),
    )


__all__ = [
    "MathReconstructionResult",
    "MathReconstructionStatus",
    "reconstruct_equation",
]
