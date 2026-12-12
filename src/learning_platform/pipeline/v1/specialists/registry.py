"""Small, explainable specialist registry and page-evidence probe."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationIndex,
)
from learning_platform.pipeline.v1.specialists.contracts import SpecialistProposal

ProbeFunction = Callable[[SourceObservationIndex, int], SpecialistProposal]
ExecutionFunction = Callable[[Any], Any]


@dataclass(frozen=True, slots=True)
class SpecialistDescriptor:
    """One independently registered family probe."""

    specialist_id: str
    probe: ProbeFunction | None = None
    execute: ExecutionFunction | None = None
    version: str = "1.0"
    source_element_types: tuple[str, ...] = ()
    facet_names: tuple[str, ...] = ()


@dataclass(slots=True)
class SpecialistRegistry:
    """Registry with deterministic ordering and duplicate-ID rejection."""

    _descriptors: dict[str, SpecialistDescriptor] = field(default_factory=dict)

    def register(self, descriptor: SpecialistDescriptor) -> None:
        if descriptor.specialist_id in self._descriptors:
            raise ValueError(f"specialist already registered: {descriptor.specialist_id}")
        self._descriptors[descriptor.specialist_id] = descriptor

    def get(self, specialist_id: str) -> SpecialistDescriptor:
        try:
            return self._descriptors[specialist_id]
        except KeyError as exc:
            raise KeyError(f"unknown specialist: {specialist_id}") from exc

    @property
    def specialist_ids(self) -> tuple[str, ...]:
        return tuple(sorted(self._descriptors))

    def descriptor(self, specialist_id: str) -> SpecialistDescriptor:
        return self.get(specialist_id)


class SpecialistRunner:
    """Invoke one registered specialist against caller-owned shared inputs."""

    def __init__(self, registry: SpecialistRegistry) -> None:
        self._registry = registry

    def run(self, specialist_id: str, inputs: Any) -> Any:
        descriptor = self._registry.get(specialist_id)
        if descriptor.execute is None:
            raise NotImplementedError(
                f"specialist implementation is not registered: {specialist_id}"
            )
        return descriptor.execute(inputs)


class SpecialistProbe:
    """Run all registered probes; overlapping applicability is intentionally allowed."""

    def __init__(self, registry: SpecialistRegistry) -> None:
        self._registry = registry

    def probe_page(
        self, source_index: SourceObservationIndex, page_number: int
    ) -> tuple[SpecialistProposal, ...]:
        if page_number < 1:
            raise ValueError("page_number must be a physical page number")
        proposals: list[SpecialistProposal] = []
        for specialist_id in self._registry.specialist_ids:
            descriptor = self._registry.descriptor(specialist_id)
            if descriptor.probe is not None:
                proposals.append(descriptor.probe(source_index, page_number))
                continue
            source_ids = tuple(sorted(
                item.source_address.stable_id
                for item in source_index.entries
                if item.reference_kind == "source_address"
                and item.source_address is not None
                and item.source_address.page_number == page_number
                and item.source_address.element_type in descriptor.source_element_types
            ))
            coverage = [
                item for item in source_index.coverage
                if item.scope_kind == "page" and item.page_number == page_number
                and item.facet_name in descriptor.facet_names
            ]
            status: Literal["not_implemented", "unsupported", "unavailable", "not_applicable"]
            if source_ids:
                status, reason = (
                    "not_implemented",
                    "matching source evidence exists but no implementation is registered",
                )
            elif any(item.status == "unsupported" for item in coverage):
                status, reason = "unsupported", "capture profile does not support this evidence family"
            elif any(item.status in {"unavailable", "capture_failed", "not_checked", None} for item in coverage):
                status, reason = "unavailable", "required evidence was not successfully captured"
            elif coverage and all(item.status in {"checked_absent", "not_applicable"} for item in coverage):
                status, reason = "not_applicable", "capture completed and reported no matching evidence"
            else:
                status, reason = "unavailable", "no evidence or conclusive facet outcome is available"
            proposals.append(SpecialistProposal(
                specialist_id=specialist_id, page_number=page_number,
                status=status, evidence_source_ids=source_ids, reasons=(reason,),
            ))
        if any(item.page_number != page_number for item in proposals):
            raise ValueError("specialist probe returned a proposal for another page")
        return tuple(proposals)
