from __future__ import annotations

import gzip
import json
import os
from pathlib import Path
from typing import Any

import pytest

from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.mapper.archive_adapter import ArchiveToMapperAdapter
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import map_capture_observations
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    SpatialObservation,
    build_page_spatial_map,
)
from scripts.generate_notation_test_pdfs import generate_suite

_FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "notation_pdf_generator"
_SUITE_PATH = _FIXTURE_ROOT / "controlled_suite.json"
_ORACLE_PATH = _FIXTURE_ROOT / "expected_results.json"
_EXPECTED_SOURCE_EVIDENCE_PATH = _FIXTURE_ROOT / "expected_source_evidence.json.gz"
_EXPECTED_SOURCE_IDENTITY_PATH = _FIXTURE_ROOT / "expected_source_identity.json"
_REAL_PDF_PATH = Path(__file__).resolve().parents[1] / "unit" / "fixtures" / "pdfs" / "AP_Physics_1_Review2.pdf"


def _limits(
    *,
    max_pages: int = 5,
    max_text_bytes: int = 100_000,
    max_drawings_per_page: int = 500,
    max_image_bytes: int = 2_000_000,
    max_temp_storage_bytes: int = 10_000_000,
    max_page_seconds: float = 60.0,
    max_document_seconds: float = 120.0,
    max_document_worker_rss_bytes: int = 1_000_000_000,
) -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=max_pages,
        max_text_bytes=max_text_bytes,
        max_drawings_per_page=max_drawings_per_page,
        max_image_bytes=max_image_bytes,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=max_page_seconds,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=max_document_seconds,
        max_document_worker_rss_bytes=max_document_worker_rss_bytes,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=max_temp_storage_bytes,
        max_retries=0,
        page_chunk_size=1,
    )


def _evidence_matches(
    observation: SpatialObservation,
    descriptor: dict[str, Any],
) -> bool:
    if observation.kind != descriptor["kind"]:
        return False
    expected_text = descriptor.get("text")
    if expected_text is not None and (
        observation.text is None or expected_text not in observation.text
    ):
        return False
    expected_component = descriptor.get("provider_component_kind")
    if expected_component is not None and (
        observation.attributes.get("provider_component_kind") != expected_component
    ):
        return False
    expected_bounds = descriptor.get("expected_bounds")
    expected_bounds_any_of = descriptor.get("expected_bounds_any_of")
    if expected_bounds is not None or expected_bounds_any_of is not None:
        if observation.bounds is None:
            return False
        candidates = (
            [expected_bounds]
            if expected_bounds is not None
            else expected_bounds_any_of
        )
        tolerance = float(descriptor.get("bounds_tolerance", 0.25))
        if not any(
            len(candidate) == 4
            and all(
                abs(observation.bounds[index] - float(candidate[index])) <= tolerance
                for index in range(4)
            )
            for candidate in candidates
        ):
            return False
    expected_coordinate_space = descriptor.get("expected_coordinate_space")
    if expected_coordinate_space is not None and (
        observation.coordinate_space != expected_coordinate_space
        or observation.bounds is None
    ):
        return False
    return True


def _qualify_source_evidence(
    page_map: PageSpatialMap,
    source_index: Any,
    expected_page: dict[str, Any],
    *,
    case_id: str,
    archive_id: str,
) -> list[dict[str, Any]]:
    entries_by_key = {entry.identity_key: entry for entry in source_index.entries}
    ledger: list[dict[str, Any]] = []
    for descriptor in expected_page.get("source_evidence", []):
        matches = [
            item for item in page_map.observations
            if _evidence_matches(item, descriptor)
        ]
        minimum = descriptor.get("minimum_matches", 1)
        assert len(matches) >= minimum, (
            f"expected at least {minimum} source observations for {descriptor}; "
            f"found {len(matches)}"
        )
        expected_bounds_any_of = descriptor.get("expected_bounds_any_of")
        expected_bounds = descriptor.get("expected_bounds")
        if expected_bounds_any_of is not None:
            expected_count = len(expected_bounds_any_of)
        elif expected_bounds is not None:
            expected_count = 1
        else:
            expected_count = None
        if expected_count is not None:
            assert len(matches) == expected_count, (
                f"expected exactly {expected_count} geometry-qualified "
                f"observations for {descriptor}; found {len(matches)}"
            )
        for observation in matches:
            if observation.kind == "drawing_component":
                assert observation.bounds is not None, (
                    f"drawing component has no measurable geometry: {descriptor}"
                )
                assert observation.coordinate_space == (
                    "mupdf-top-left-y-down-unrotated"
                )
            entry = entries_by_key[observation.locator.p2_identity_key]
            assert entry.reference_kind == "source_address"
            assert entry.source_address is not None
            assert entry.source_address.stable_id == observation.source_address_id
            assert observation.locator.evidence_location is not None
            assert observation.locator.evidence_location in entry.evidence_locations
            assert observation.observation_id
            if observation.kind in {
                "text_character", "text_trace_character", "drawing_component", "bboxlog_event",
            }:
                assert observation.locator.nested_path
            ledger.append({
                "case_id": case_id,
                "archive_id": archive_id,
                "source_index_sha256": source_index.index_sha256,
                "oracle_selector": descriptor,
                "page_number": observation.page_number,
                "observation_id": observation.observation_id,
                "kind": observation.kind,
                "p2_identity_key": list(observation.locator.p2_identity_key),
                "evidence_location": observation.locator.evidence_location.model_dump(mode="json"),
                "nested_path": list(observation.locator.nested_path),
                "source_address_id": observation.source_address_id,
                "text": observation.text,
                "bounds": observation.bounds,
                "coordinate_space": observation.coordinate_space,
            })
    return ledger


@pytest.mark.integration
@pytest.mark.e2e
def test_generated_adversarial_suite_qualifies_through_normal_v1_capture_and_mapping(
    tmp_path: Path,
) -> None:
    generated = generate_suite(_SUITE_PATH, tmp_path / "generated")
    oracle = json.loads(_ORACLE_PATH.read_text(encoding="utf-8"))
    assert oracle["suite_id"] == generated.suite_id
    assert oracle["oracle_version"] == "1.2"

    expected_by_id = {item["case_id"]: item for item in oracle["cases"]}
    assert set(expected_by_id) == {item.case_id for item in generated.cases}
    evidence_ledger: list[dict[str, Any]] = []

    for generated_case in generated.cases:
        pdf_path = tmp_path / "generated" / generated_case.pdf_path
        limits = _limits()
        admitted = admit_source(
            pdf_path,
            staging_directory=tmp_path / f"admitted-{generated_case.case_id}",
            limits=limits,
        )
        capture_run = capture_pdf_to_archive(
            admitted,
            profile=create_pymupdf_capture_profile(limits),
            archive_directory=tmp_path / f"archive-{generated_case.case_id}",
        )
        archive = load_capture_archive(capture_run.archive_path)
        source_index = build_source_observation_index(archive)
        mapped = map_capture_observations(
            ArchiveToMapperAdapter().to_mapper_input(archive)
        )
        assert mapped.document.metadata.extraction is not None
        assert mapped.document.metadata.extraction.archive_id == archive.archive_id
        assert mapped.document.metadata.extraction.page_count == generated_case.page_count
        assert mapped.mapping_report.archive_id == archive.archive_id

        spatial_maps = {
            page_number: build_page_spatial_map(archive, source_index, page_number)
            for page_number in range(1, archive.manifest.expected_page_count + 1)
        }
        expected_case = expected_by_id[generated_case.case_id]
        for expected_page in expected_case["pages"]:
            page_number = expected_page["page_number"]
            page_map = spatial_maps[page_number]
            assert page_map.page_status == "captured", (
                "page capture did not qualify: "
                f"outcomes={[item.model_dump(mode='json') for item in archive.manifest.page_outcomes]!r}; "
                f"page_observations={archive.evidence.page_observations!r}"
            )
            observed_kinds = {item.kind for item in page_map.observations}
            assert set(expected_page["required_observation_kinds"]) <= observed_kinds

            span_text = [
                item.text for item in page_map.observations
                if item.kind == "text_span" and item.text is not None
            ]
            for expected_text in expected_page["required_span_text"]:
                assert any(expected_text in observed for observed in span_text), (
                    f"{generated_case.case_id} page {page_number} lost expected "
                    f"source text {expected_text!r}; observed={span_text!r}"
                )

            minimum_components = expected_page.get("minimum_drawing_components")
            if minimum_components is not None:
                component_count = sum(
                    item.kind == "drawing_component" for item in page_map.observations
                )
                assert component_count >= minimum_components

            expected_rotation = expected_page.get("expected_rotation_degrees")
            if expected_rotation is not None:
                assert page_map.page_frame is not None
                assert page_map.page_frame.rotation_degrees == expected_rotation

            if expected_page.get("expected_crop_box"):
                assert page_map.page_frame is not None
                assert page_map.page_frame.crop_box_pdf is not None

            overflow_element = expected_page.get("expected_textbox_overflow_element")
            if overflow_element is not None:
                rendered = {
                    item.element_id: item for item in generated_case.pages[page_number - 1].elements
                }
                assert rendered[overflow_element].status == "textbox_overflow"

            evidence_ledger.extend(
                _qualify_source_evidence(
                    page_map,
                    source_index,
                    expected_page,
                    case_id=generated_case.case_id,
                    archive_id=archive.archive_id,
                )
            )

        # Expected notation outcomes are an independent future Stage 4_M oracle.
        # This test deliberately validates only generation and P1/P2 evidence;
        # it does not pretend that the current V1 mapper is a math recognizer.
        assert expected_case["expected_outcome"] in {
            "capture_smoke_only", "recognized", "recognized_with_profile",
            "ambiguous", "non_notation", "insufficient_evidence",
        }

    ledger_path = Path(os.environ.get(
        "LP_NOTATION_EVIDENCE_LEDGER_PATH",
        str(tmp_path / "source_evidence_ledger.json"),
    ))
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(
        json.dumps({
            "ledger_version": "1.1",
            "suite_id": generated.suite_id,
            "oracle_version": oracle["oracle_version"],
            "evidence": evidence_ledger,
        }, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    assert ledger_path.is_file()
    assert evidence_ledger
    assert all(item["p2_identity_key"] for item in evidence_ledger)
    assert all(item["archive_id"] and item["source_index_sha256"] for item in evidence_ledger)
    observation_ids = [item["observation_id"] for item in evidence_ledger]
    assert len(observation_ids) == len(set(observation_ids))

    expected_source_evidence = json.loads(
        gzip.decompress(_EXPECTED_SOURCE_EVIDENCE_PATH.read_bytes())
    )
    assert expected_source_evidence["baseline_version"] == "1.0"
    assert expected_source_evidence["suite_id"] == generated.suite_id
    identity_baseline = json.loads(_EXPECTED_SOURCE_IDENTITY_PATH.read_text(encoding="utf-8"))
    assert identity_baseline["baseline_version"] == "1.1"
    assert identity_baseline["suite_id"] == generated.suite_id
    assert identity_baseline["oracle_version"] == oracle["oracle_version"]
    identity_cases = identity_baseline["cases"]
    expected_source_cases = expected_source_evidence["cases"]
    assert set(identity_cases) == set(expected_source_cases)
    actual_source_cases: dict[str, list[dict[str, Any]]] = {}
    parent_observations: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for item in evidence_ledger:
        assert item["source_address_id"] == item["p2_identity_key"][1]
        assert item["evidence_location"]["role"] == "identity"
        assert item["evidence_location"]["section"] == "mapper_input"
        actual_source_cases.setdefault(item["case_id"], []).append({
            "page_number": item["page_number"],
            "kind": item["kind"],
            "observation_id": item["observation_id"],
            "p2_identity_key": item["p2_identity_key"],
            "evidence_location_path": item["evidence_location"]["path"],
            "nested_path": item["nested_path"],
        })
        parent_observations.setdefault(
            tuple(item["p2_identity_key"]), []
        ).append(item)
    assert set(actual_source_cases) == set(expected_source_cases)
    for case_id, actual_items in actual_source_cases.items():
        expected_case = expected_source_cases[case_id]
        expected_identity = identity_cases[case_id]
        case_items = [item for item in evidence_ledger if item["case_id"] == case_id]
        assert {item["archive_id"] for item in case_items} == {
            expected_identity["archive_id"]
        }
        assert {item["source_index_sha256"] for item in case_items} == {
            expected_identity["source_index_sha256"]
        }
        assert len(case_items) == expected_identity["observation_count"]
        actual_items.sort(
            key=lambda item: (
                item["page_number"], item["kind"], item["observation_id"]
            )
        )
        assert actual_items == expected_case["evidence"], (
            f"{case_id} P2 identities/evidence locations/nested locators drifted"
        )
    for observations in parent_observations.values():
        if len(observations) > 1:
            nested_paths = [tuple(item["nested_path"]) for item in observations]
            assert len(nested_paths) == len(set(nested_paths))



@pytest.mark.integration
@pytest.mark.e2e
@pytest.mark.slow
def test_real_physics_pdf_smoke_through_normal_v1_capture_and_mapping(
    tmp_path: Path,
) -> None:
    limits = _limits(
        max_pages=100,
        max_text_bytes=2_000_000,
        max_drawings_per_page=5_000,
        max_image_bytes=20_000_000,
        max_temp_storage_bytes=100_000_000,
        max_page_seconds=120.0,
        max_document_seconds=900.0,
        max_document_worker_rss_bytes=2_000_000_000,
    )
    admitted = admit_source(
        _REAL_PDF_PATH,
        staging_directory=tmp_path / "admitted-real",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "real-capture-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    source_index = build_source_observation_index(archive)
    mapped = map_capture_observations(ArchiveToMapperAdapter().to_mapper_input(archive))

    assert archive.manifest.expected_page_count > 1
    assert mapped.mapping_report.archive_id == archive.archive_id
    captured_pages = [
        outcome.page_index + 1
        for outcome in archive.manifest.page_outcomes
        if outcome.status == "captured"
    ]
    assert captured_pages, "real PDF produced no successfully captured pages"
    spatial_map = build_page_spatial_map(archive, source_index, captured_pages[0])
    assert spatial_map.page_status == "captured"
    assert spatial_map.observations


@pytest.mark.integration
@pytest.mark.e2e
def test_m1c_generator_input_is_checked_against_canonical_document_and_projection_gaps(
    tmp_path: Path,
) -> None:
    """Qualify canonical page invariants and make unsupported paint scopes explicit.

    The generator input is the expected construction contract. The PDF then
    traverses normal admission, capture, archive reload and mapper projection.
    This gate does not treat archive-only drawing evidence as canonical
    preservation: unsupported drawing contexts must remain explicitly
    unsupported in the mapper report.
    """
    suite = {
        "schema_version": "1.1",
        "suite_id": "m1c-canonical-projection-gate-v1",
        "cases": [{
            "case_id": "nested_paint_scopes",
            "pages": [{
                "width": 240,
                "height": 160,
                "rotation": 0,
                "elements": [
                    {
                        "kind": "text",
                        "element_id": "page-label",
                        "text": "Canonical page contract",
                        "x": 24,
                        "y": 32,
                        "fontsize": 12,
                    },
                    {
                        "kind": "clip",
                        "element_id": "outer-clip",
                        "path": [[20, 42], [220, 42], [220, 142], [20, 142]],
                        "children": [{
                            "kind": "transparency_group",
                            "element_id": "isolated-group",
                            "isolated": True,
                            "knockout": False,
                            "children": [{
                                "kind": "rect",
                                "element_id": "group-painted-rect",
                                "rect": [30, 55, 180, 125],
                                "fill": {"red": 0.2, "green": 0.4, "blue": 0.8},
                                "color": None,
                                "width": 0.5,
                            }],
                        }],
                    },
                ],
            }],
        }],
    }
    suite_path = tmp_path / "m1c_suite.json"
    suite_path.write_text(json.dumps(suite), encoding="utf-8")
    generated = generate_suite(suite_path, tmp_path / "generated")
    generated_case = generated.cases[0]
    pdf_path = tmp_path / "generated" / generated_case.pdf_path

    limits = _limits()
    admitted = admit_source(
        pdf_path,
        staging_directory=tmp_path / "admitted",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    mapper_input = ArchiveToMapperAdapter().to_mapper_input(archive)
    mapped = map_capture_observations(mapper_input)
    canonical = mapped.document

    # These are semantics the current CanonicalDocument mapper does support.
    assert canonical.metadata.page_count == 1
    assert canonical.metadata.extraction is not None
    assert canonical.metadata.extraction.archive_id == archive.archive_id
    assert canonical.metadata.extraction.extraction_status == "complete"
    assert len(canonical.pages) == 1
    page = canonical.pages[0]
    expected_page = suite["cases"][0]["pages"][0]
    assert page.page_number == 1
    assert page.geometry.width == pytest.approx(expected_page["width"])
    assert page.geometry.height == pytest.approx(expected_page["height"])
    assert page.geometry.rotation == expected_page["rotation"]
    assert canonical.reading_order.status == "not_established"

    # Every source element in mapper input must have an explicit mapping
    # disposition. No archive observation may be silently counted as canonical.
    report_by_source = {
        item.source_reference_id: item
        for item in mapped.mapping_report.observations
    }
    page_input = mapper_input.pages[0]
    assert page_input.source_address.stable_id in report_by_source
    assert {
        item.stable_id for item in page_input.source_elements
    } <= set(report_by_source)

    spatial_map = build_page_spatial_map(
        archive,
        build_source_observation_index(archive),
        1,
    )
    assert spatial_map.page_status == "captured"
    context_observations = [
        item for item in spatial_map.observations
        if item.kind == "drawing_context"
    ]
    assert context_observations, "generated nested scopes were not observable in P1/P2"

    unsupported_context_ids = {
        item.source_address_id for item in context_observations
    }
    assert unsupported_context_ids <= set(report_by_source)
    for source_id in unsupported_context_ids:
        disposition = report_by_source[source_id]
        assert disposition.disposition == "unsupported_by_mapping_contract"
        assert not disposition.canonical_target_ids

    # The expected outcome is deliberately explicit: page-level canonical
    # invariants pass, while clip/group visual semantics remain outside the
    # current canonical mapper contract. This prevents an archive-only pass
    # from being misreported as full M1-C canonical preservation.
    assert canonical.nodes == []
    assert canonical.roots == []
    assert canonical.reading_order.node_ids == []
