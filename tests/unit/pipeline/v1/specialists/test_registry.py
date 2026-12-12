from types import SimpleNamespace

from learning_platform.pipeline.v1.specialists.contracts import SpecialistProposal
from learning_platform.pipeline.v1.specialists.registry import (
    SpecialistDescriptor,
    SpecialistProbe,
    SpecialistRegistry,
    SpecialistRunner,
)


def test_registry_runs_overlapping_specialists_in_stable_order():
    registry = SpecialistRegistry()
    registry.register(SpecialistDescriptor(
        specialist_id="vector",
        probe=lambda _index, page: SpecialistProposal(
            specialist_id="vector", page_number=page, status="applicable",
            evidence_source_ids=("vector-observation",), reasons=("vector facet present",),
        ),
    ))
    registry.register(SpecialistDescriptor(
        specialist_id="text",
        probe=lambda _index, page: SpecialistProposal(
            specialist_id="text", page_number=page, status="applicable",
            evidence_source_ids=("text-span",), reasons=("text spans present",),
        ),
    ))
    proposals = SpecialistProbe(registry).probe_page(SimpleNamespace(), 3)
    assert tuple(item.specialist_id for item in proposals) == ("text", "vector")
    assert all(item.status == "applicable" for item in proposals)


def test_registry_rejects_duplicate_specialist_identity():
    registry = SpecialistRegistry()
    descriptor = SpecialistDescriptor(
        specialist_id="text",
        probe=lambda _index, page: SpecialistProposal(
            specialist_id="text", page_number=page, status="not_applicable",
        ),
    )
    registry.register(descriptor)
    try:
        registry.register(descriptor)
    except ValueError as exc:
        assert "already registered" in str(exc)
    else:
        raise AssertionError("duplicate specialist registration must fail")


def test_missing_implementation_is_not_reported_as_not_applicable():
    registry = SpecialistRegistry()
    registry.register(SpecialistDescriptor(
        specialist_id="image", probe=None, source_element_types=("image_occurrence",),
    ))
    index = SimpleNamespace(
        entries=[SimpleNamespace(
            reference_kind="source_address",
            source_address=SimpleNamespace(
                page_number=2, element_type="image_occurrence", stable_id="image-1",
            ),
        )],
        coverage=[],
    )
    proposal = SpecialistProbe(registry).probe_page(index, 2)[0]
    assert proposal.status == "not_implemented"
    assert proposal.evidence_source_ids == ("image-1",)


def test_probe_rejects_wrong_page_returned_by_specialist():
    registry = SpecialistRegistry()
    registry.register(SpecialistDescriptor(
        specialist_id="bad",
        probe=lambda _index, _page: SpecialistProposal(
            specialist_id="bad", page_number=9, status="not_applicable",
        ),
    ))
    try:
        SpecialistProbe(registry).probe_page(SimpleNamespace(), 2)
    except ValueError as exc:
        assert "another page" in str(exc)
    else:
        raise AssertionError("probe must reject cross-page proposals")


def test_runner_executes_one_specialist_without_owning_document_creation():
    shared_inputs = object()
    expected_result = object()
    registry = SpecialistRegistry()
    registry.register(SpecialistDescriptor(
        specialist_id="text", probe=None,
        execute=lambda inputs: expected_result if inputs is shared_inputs else None,
    ))
    result = SpecialistRunner(registry).run("text", shared_inputs)
    assert result is expected_result


def test_runner_does_not_fabricate_an_unimplemented_specialist():
    registry = SpecialistRegistry()
    registry.register(SpecialistDescriptor(specialist_id="tables", probe=None))
    try:
        SpecialistRunner(registry).run("tables", object())
    except NotImplementedError as exc:
        assert "tables" in str(exc)
    else:
        raise AssertionError("unimplemented specialist execution must fail explicitly")
