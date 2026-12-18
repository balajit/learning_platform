from __future__ import annotations

import gzip
import hashlib
import json
import os

import pymupdf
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
from scripts.build_notation_source_oracle import (
    bind_source_elements_to_p2,
    build_oracle,
)

_FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "fixtures" / "notation_pdf_generator"
_SUITE_PATH = _FIXTURE_ROOT / "controlled_suite.json"
_ORACLE_PATH = _FIXTURE_ROOT / "expected_results.json"
_EXPECTED_SOURCE_EVIDENCE_PATH = _FIXTURE_ROOT / "expected_source_evidence.json.gz"
_EXPECTED_SOURCE_IDENTITY_PATH = _FIXTURE_ROOT / "expected_source_identity.json"
_REAL_PDF_PATH = Path(__file__).resolve().parents[1] / "unit" / "fixtures" / "pdfs" / "AP_Physics_1_Review2.pdf"
_V2_CANDIDATE_SUITE_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs" / "chatgpt" / "testdata" / "m2-03-v2-candidate"
    / "controlled_suite_v2_candidate.json"
)



def _assert_matrix_brackets_enclose_both_rows(pdf_path: Path) -> None:
    """Verify bracket geometry encloses both matrix rows in the generated PDF."""
    document = pymupdf.open(pdf_path)
    try:
        spans = [
            span
            for block in document[0].get_text("dict")["blocks"]
            if block.get("type") == 0
            for line in block.get("lines", [])
            for span in line.get("spans", [])
        ]
        left = next(span for span in spans if span["text"] == "[")
        right = next(span for span in spans if span["text"] == "]")
        rows = [span for span in spans if span["text"] in {"1   0", "0   1"}]
        assert len(rows) == 2
        top = min(span["bbox"][1] for span in rows)
        bottom = max(span["bbox"][3] for span in rows)
        for bracket in (left, right):
            assert bracket["bbox"][1] <= top
            assert bracket["bbox"][3] >= bottom
        assert left["bbox"][2] < min(span["bbox"][0] for span in rows)
        assert right["bbox"][0] > max(span["bbox"][2] for span in rows)
    finally:
        document.close()




def _assert_partial_off_page_text_v2_pdf_layout(pdf_path: Path) -> None:
    document = pymupdf.open(pdf_path)
    try:
        page = document[0]
        assert page.rotation == 90
        assert tuple(round(value, 2) for value in page.cropbox) == (0.0, 0.0, 280.0, 200.0)
        spans = [
            span
            for block in page.get_text("dict")["blocks"]
            if block.get("type") == 0
            for line in block.get("lines", [])
            for span in line.get("spans", [])
        ]
        visible = next(span for span in spans if span["text"] == "e")
        assert page.get_text().strip() == "e"
        assert abs(visible["origin"][0] - 275.0) <= 0.25
        assert abs(visible["origin"][1] - 195.0) <= 0.25
        assert visible["bbox"][0] < 280.0 < visible["bbox"][2]
        font = pymupdf.Font("helv")
        next_character_x = 275.0 + font.text_length("e", fontsize=12)
        assert next_character_x > 280.0
    finally:
        document.close()


def _assert_algebra_powers_v2_pdf_layout(pdf_path: Path) -> None:
    """Assert source-derived superscript placement in the generated v2 PDF."""
    document = pymupdf.open(pdf_path)
    try:
        spans: list[tuple[str, list[dict[str, Any]]]] = []
        for block in document[0].get_text("rawdict")["blocks"]:
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    chars = span.get("chars", [])
                    spans.append(("".join(char["c"] for char in chars), chars))

        expression_chars = next(
            chars for text, chars in spans if text == "v = u + 2as"
        )
        base_v = expression_chars[0]["bbox"]
        equals = expression_chars[2]["bbox"]
        base_u = expression_chars[4]["bbox"]
        plus = expression_chars[6]["bbox"]
        superscripts = sorted(
            (chars[0]["bbox"] for text, chars in spans if text == "2"),
            key=lambda bounds: bounds[0],
        )
        assert len(superscripts) == 2, (
            f"expected two separately rendered superscript glyphs; found {len(superscripts)}"
        )
        v_power, u_power = superscripts

        def overlaps_horizontally(left: tuple, right: tuple) -> bool:
            return left[0] < right[2] and left[2] > right[0]

        assert overlaps_horizontally(v_power, base_v)
        assert v_power[2] < equals[0], "v superscript must not sit over the equality operator"
        assert overlaps_horizontally(u_power, base_u)
        assert u_power[2] < plus[0], "u superscript must not sit over the plus operator"
        assert v_power[1] < base_v[1] and v_power[3] < base_v[3]
        assert u_power[1] < base_u[1] and u_power[3] < base_u[3]
    finally:
        document.close()


# These five v1 fixtures were explicitly invalidated by the owner decision record
# (docs/chatgpt/reviews/eqb-04-eqb-09-owner-decision-proposal-20261218.md).
# Keep their P1/P2 rows in the diagnostic ledger, but do not treat their v1
# expected-source identities as qualification gold. Corrected v2 fixtures must
# earn their own source-evidence baselines.
_OWNER_INVALIDATED_V1_CASES = {
    "fraction_competing_bars": "v1 contains one bar, not competing bars",
    "vector_arrow_ambiguous": "v1 arrow geometry rejected by owner",
    "chemistry_charge_script": "v1 script attachment/source geometry rejected by owner",
}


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
    equation_suite_path = (
        Path(__file__).resolve().parents[1]
        / "fixtures" / "notation_recognition_oracle" / "generated_equation_suite.json"
    )
    source_oracle = build_oracle(
        _SUITE_PATH,
        _ORACLE_PATH,
        equation_suite_path,
        equation_suite_path.with_name("equation_corpus.tex"),
        semantic_adjudication_path=equation_suite_path.with_name("m2-03-independent-ai-semantic-adjudication.json"),
    )
    source_oracle_by_id = {item["case_id"]: item for item in source_oracle["cases"]}
    evidence_ledger: list[dict[str, Any]] = []
    source_addressed_cases: list[dict[str, Any]] = []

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
        source_case = source_oracle_by_id[generated_case.case_id]
        if generated_case.case_id == "matrix_ambiguous":
            _assert_matrix_brackets_enclose_both_rows(pdf_path)
        bound_pages = []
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
            observed_records = [{
                "observation_id": item.observation_id,
                "kind": item.kind,
                "text": item.text,
                "bounds": item.bounds,
                "origin": item.origin,
                "source_order": list(item.source_order),
                "attributes": item.attributes,
                "coordinate_space": item.coordinate_space,
                "source_address_id": item.source_address_id,
                "p2_identity_key": list(item.locator.p2_identity_key),
                "evidence_location": (
                    item.locator.evidence_location.model_dump(mode="json")
                    if item.locator.evidence_location is not None else None
                ),
                "nested_path": list(item.locator.nested_path),
                "page_number": item.page_number,
            } for item in page_map.observations]
            source_page = source_case["pages"][page_number - 1]
            generated_elements = {
                item.element_id: item
                for item in generated_case.pages[page_number - 1].elements
            }
            for source_element in source_page["elements"]:
                source_element["generator_render_status"] = generated_elements[
                    source_element["source_element_id"]
                ].status
            bind_source_elements_to_p2(
                source_page["elements"],
                observed_records,
                archive_id=archive.archive_id,
                source_index_sha256=source_index.index_sha256,
            )
            if generated_case.case_id == "mixed_math_table_layout":
                bound_by_id = {
                    item["source_element_id"]: item for item in source_page["elements"]
                }
                if "overlap-box" in bound_by_id:
                    for source_id in ("overlap-box", "diagram-node", "diagram-connector", "tiny-image"):
                        assert bound_by_id[source_id]["p1_p2_binding"]["status"] == "observed"
                    assert bound_by_id["tiny-image"]["p1_p2_binding"]["locator_granularity"] == "image_occurrence_destination_rectangle"
                if "intentional-overflow" in bound_by_id:
                    assert bound_by_id["intentional-overflow"]["pdf_render_disposition"] == "expected_not_rendered_due_to_textbox_overflow"
                if "partially-off-page" in bound_by_id:
                    crop_box = page_map.page_frame.crop_box_pdf
                    source_position = bound_by_id["partially-off-page"]["authoritative_generation_input"]
                    assert crop_box is not None
                    assert source_position["x"] > crop_box[2]
                    assert source_position["y"] > crop_box[3]
                    bound_by_id["partially-off-page"]["pdf_render_disposition"] = "expected_not_visible_outside_cropbox"
                    assert bound_by_id["partially-off-page"]["p1_p2_binding"]["status"] == "absent"
            if generated_case.case_id == "chemistry_formula":
                reaction = next(item for item in source_page["elements"] if item["source_element_id"] == "chemical-reaction")
                assert reaction["p1_p2_binding"]["status"] == "observed"
                assert reaction["p1_p2_binding"]["locator_granularity"] == "ordered_text_spans_and_run_baselines"
            if generated_case.case_id == "footnote_ambiguous":
                marker = next(item for item in source_page["elements"] if item["source_element_id"] == "footnote-marker")
                assert source_case["expected_outcome"] == "ambiguous"
                assert marker["p1_p2_binding"]["status"] == "observed"
                assert marker.get("semantic_attachment") is None
            bound_pages.append(source_page)

        bound_elements = [
            element for page in bound_pages for element in page["elements"]
        ]
        binding_statuses = [element["p1_p2_binding"]["status"] for element in bound_elements]
        expected_non_emission_dispositions = {
            "expected_not_rendered_due_to_textbox_overflow",
            "expected_not_visible_outside_cropbox",
            "partially_visible_due_to_cropbox",
        }
        unaccounted_elements = [
            element for element in bound_elements
            if element["p1_p2_binding"]["status"] != "observed"
            and element.get("pdf_render_disposition") not in expected_non_emission_dispositions
        ]
        all_source_outputs_accounted = bool(bound_elements) and not unaccounted_elements
        source_addressed_cases.append({
            "case_id": generated_case.case_id,
            "corpus": "adversarial",
            "source_pdf": generated_case.pdf_path,
            "source_pdf_sha256": generated_case.pdf_sha256,
            "generation_source_sha256": source_case["generation_source_sha256"],
            "generation_source_case": source_case["generation_source_case"],
            "expected_outcome": source_case["expected_outcome"],
            "expected_notation_family": source_case["expected_notation_family"],
            "expected_owner_context": source_case["expected_owner_context"],
            "owner_context_provenance": source_case["owner_context_provenance"],
            "canonical_owner_path": source_case["canonical_owner_path"],
            "canonical_owner_path_status": source_case["canonical_owner_path_status"],
            "owner_context_qualification_status": source_case["owner_context_qualification_status"],
            "adjudication": source_case["adjudication"],
            "capture_profile": archive.manifest.profile.model_dump(mode="json"),
            "runtime": archive.manifest.runtime.model_dump(mode="json"),
            "page_frames": {
                str(page_number): page_map.page_frame.model_dump(mode="json")
                for page_number, page_map in spatial_maps.items()
                if page_map.page_frame is not None
            },
            "archive_id": archive.archive_id,
            "source_index_sha256": source_index.index_sha256,
            "render_validation": {
                "status": (
                    "supported" if all_source_outputs_accounted
                    else "partial" if any(status in {"observed", "partial"} for status in binding_statuses)
                    else "unresolved"
                ),
                "support_basis": "source-element-to-P1/P2-observation-correspondence",
                "recognition_accuracy_claimed": False,
                "source_element_count": len(bound_elements),
                "binding_status_counts": {
                    status: binding_statuses.count(status)
                    for status in sorted(set(binding_statuses))
                },
                "discrepancies": [
                    {
                        "source_element_id": element["source_element_id"],
                        "status": element["p1_p2_binding"]["status"],
                        "reason": element["p1_p2_binding"]["reason"],
                    }
                    for element in unaccounted_elements
                ],
            },
            "pages": bound_pages,
        })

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
    source_oracle_path = Path(os.environ.get(
        "LP_NOTATION_ADVERSARIAL_SOURCE_ORACLE_PATH",
        str(tmp_path / "source_addressed_adversarial_oracle.json"),
    ))
    source_oracle_path.write_text(
        json.dumps({
            "schema_version": source_oracle["schema_version"],
            "oracle_basis": source_oracle["oracle_basis"],
            "cases": source_addressed_cases,
        }, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    assert len(source_addressed_cases) == len(generated.cases)
    assert all(case["pages"] for case in source_addressed_cases)
    assert all(case["adjudication"]["status"] == "pending_independent_review" for case in source_addressed_cases)
    assert all(case["capture_profile"] and case["runtime"] for case in source_addressed_cases)
    assert all(
        element["semantic_expectations"]["adjudication_status"] == "pending_independent_review"
        for case in source_addressed_cases
        for page in case["pages"]
        for element in page["elements"]
    )
    assert all(
        len(element["token_bindings"]) == len(element["tokens"])
        and element["p1_p2_binding"]["archive_id"] == case["archive_id"]
        and element["p1_p2_binding"]["source_index_sha256"] == case["source_index_sha256"]
        for case in source_addressed_cases
        for page in case["pages"]
        for element in page["elements"]
    )
    assert evidence_ledger
    assert all(item["p2_identity_key"] for item in evidence_ledger)
    assert all(item["archive_id"] and item["source_index_sha256"] for item in evidence_ledger)
    expected_source_evidence = json.loads(
        gzip.decompress(_EXPECTED_SOURCE_EVIDENCE_PATH.read_bytes())
    )
    assert expected_source_evidence["baseline_version"] == "1.2"
    assert expected_source_evidence["suite_id"] == generated.suite_id
    identity_baseline = json.loads(_EXPECTED_SOURCE_IDENTITY_PATH.read_text(encoding="utf-8"))
    assert identity_baseline["baseline_version"] == "1.4"
    # The generator version is embedded in PDF creator metadata and therefore
    # participates in the source-PDF hashes used by P2 identity keys.
    assert identity_baseline["generator_version"] == generated.generator_version
    assert identity_baseline["suite_id"] == generated.suite_id
    assert identity_baseline["oracle_version"] == oracle["oracle_version"]
    assert identity_baseline["capture_profile"] == {
        "profile_id": archive.manifest.profile.profile_id,
        "profile_version": archive.manifest.profile.profile_version,
    }
    assert identity_baseline["runtime"] == archive.manifest.runtime.model_dump(mode="json")
    identity_cases = identity_baseline["cases"]
    expected_source_cases = expected_source_evidence["cases"]
    assert set(identity_cases) == set(expected_source_cases)

    invalid_v1_case_ids = set(_OWNER_INVALIDATED_V1_CASES)
    assert invalid_v1_case_ids <= set(expected_source_cases)
    evidence_by_observation_id: dict[str, list[dict[str, Any]]] = {}
    for item in evidence_ledger:
        evidence_by_observation_id.setdefault(item["observation_id"], []).append(item)
    duplicate_observation_rows = {
        observation_id: items
        for observation_id, items in evidence_by_observation_id.items()
        if len(items) > 1
    }
    duplicate_case_ids = {
        item["case_id"]
        for items in duplicate_observation_rows.values()
        for item in items
    }
    # A P2 observation may satisfy several distinct source selectors. This is
    # selector overlap, not duplicate source identity: all repeated rows must
    # resolve to the same case, source address, identity key and nested locator.
    for items in duplicate_observation_rows.values():
        assert len({item["case_id"] for item in items}) == 1
        assert len({item["source_address_id"] for item in items}) == 1
        assert len({json.dumps(item["p2_identity_key"], sort_keys=True) for item in items}) == 1
        assert len({json.dumps(item["evidence_location"], sort_keys=True) for item in items}) == 1
        assert len({json.dumps(item["nested_path"], sort_keys=True) for item in items}) == 1
        assert len({json.dumps(item["oracle_selector"], sort_keys=True) for item in items}) == len(items)
    qualifying_evidence_ledger = []
    seen_qualifying_observations: set[tuple[str, str]] = set()
    for item in evidence_ledger:
        key = (item["case_id"], item["observation_id"])
        if item["case_id"] not in invalid_v1_case_ids and key not in seen_qualifying_observations:
            qualifying_evidence_ledger.append(item)
            seen_qualifying_observations.add(key)
    qualifying_observation_ids = [
        item["observation_id"] for item in qualifying_evidence_ledger
    ]
    assert len(qualifying_observation_ids) == len(set(qualifying_observation_ids))
    evidence_row_keys = [
        (
            item["case_id"],
            json.dumps(item["oracle_selector"], sort_keys=True),
            item["observation_id"],
        )
        for item in evidence_ledger
    ]
    assert len(evidence_row_keys) == len(set(evidence_row_keys))
    actual_source_cases: dict[str, list[dict[str, Any]]] = {}
    parent_observations: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    seen_case_observations: set[tuple[str, str]] = set()
    for item in evidence_ledger:
        assert item["source_address_id"] == item["p2_identity_key"][1]
        assert item["evidence_location"]["role"] == "identity"
        assert item["evidence_location"]["section"] == "mapper_input"
        case_observation = (item["case_id"], item["observation_id"])
        if case_observation in seen_case_observations:
            continue
        seen_case_observations.add(case_observation)
        actual_source_cases.setdefault(item["case_id"], []).append({
            "page_number": item["page_number"],
            "kind": item["kind"],
            "observation_id": item["observation_id"],
            "p2_identity_key": item["p2_identity_key"],
            "evidence_location_path": item["evidence_location"]["path"],
            "nested_path": item["nested_path"],
        })
        if item["case_id"] not in invalid_v1_case_ids:
            parent_observations.setdefault(
                tuple(item["p2_identity_key"]), []
            ).append(item)
    assert set(actual_source_cases) == set(expected_source_cases)
    for case_id, actual_items in actual_source_cases.items():
        expected_case = expected_source_cases[case_id]
        expected_identity = identity_cases[case_id]
        case_items_by_observation = {}
        for item in evidence_ledger:
            if item["case_id"] == case_id:
                case_items_by_observation.setdefault(item["observation_id"], item)
        case_items = list(case_items_by_observation.values())
        if case_id in invalid_v1_case_ids:
            # Retain the complete v1 evidence for diagnosis, but do not compare
            # an owner-invalidated visual fixture against its obsolete gold.
            assert case_items, f"{case_id} v1 diagnostic evidence was not retained"
            continue
        # Qualify observation identities and provenance before comparing archive
        # and index digests, which also encode the capture profile/runtime.
        assert len(case_items) == expected_identity["observation_count"]
        actual_items.sort(
            key=lambda item: (
                item["page_number"], item["kind"], item["observation_id"]
            )
        )
        assert actual_items == expected_case["evidence"], (
            f"{case_id} P2 identities/evidence locations/nested locators drifted"
        )
        actual_index_hashes = {item["source_index_sha256"] for item in case_items}
        assert actual_index_hashes == {expected_identity["source_index_sha256"]}, (
            f"{case_id} source-index identity drift: "
            f"expected={expected_identity['source_index_sha256']}, "
            f"actual={sorted(actual_index_hashes)}"
        )
        actual_archive_ids = {item["archive_id"] for item in case_items}
        assert actual_archive_ids == {expected_identity["archive_id"]}, (
            f"{case_id} archive identity drift: "
            f"expected={expected_identity['archive_id']}, "
            f"actual={sorted(actual_archive_ids)}"
        )
    for observations in parent_observations.values():
        if len(observations) > 1:
            nested_paths = [tuple(item["nested_path"]) for item in observations]
            assert len(nested_paths) == len(set(nested_paths))

    excluded_v1_details = {}
    for case_id, reason in _OWNER_INVALIDATED_V1_CASES.items():
        case_items = [item for item in evidence_ledger if item["case_id"] == case_id]
        case_observation_ids = {item["observation_id"] for item in case_items}
        excluded_v1_details[case_id] = {
            "reason": reason,
            "expected_v1_observation_count": identity_cases[case_id]["observation_count"],
            "actual_evidence_rows": len(case_items),
            "actual_unique_observation_count": len(case_observation_ids),
            "duplicate_observation_ids": sorted(
                observation_id
                for observation_id, items in duplicate_observation_rows.items()
                if any(item["case_id"] == case_id for item in items)
            ),
        }
    qualification_summary = {
        "summary_version": "1.0",
        "suite_id": generated.suite_id,
        "head_sha": os.environ.get("GITHUB_SHA"),
        "workflow_run_id": os.environ.get("GITHUB_RUN_ID"),
        "status": "partial",
        "qualified_case_ids": sorted(set(expected_source_cases) - invalid_v1_case_ids),
        "excluded_owner_invalidated_v1_cases": excluded_v1_details,
        "total_evidence_rows": len(evidence_ledger),
        "unique_observation_ids": len(evidence_by_observation_id),
        "duplicate_observation_ids": {
            observation_id: sorted({item["case_id"] for item in items})
            for observation_id, items in duplicate_observation_rows.items()
        },
        "qualified_evidence_rows": len(qualifying_evidence_ledger),
        "qualified_unique_observation_ids": len(set(qualifying_observation_ids)),
        "qualified_source_evidence_baseline": "exact_match",
        "qualification_boundary": (
            "Three owner-invalidated v1 fixtures remain diagnostic-only; "
            "their corrected v2 candidates have exact source correspondence, while semantic/production acceptance remains separate."
        ),
    }
    summary_path = Path(os.environ.get(
        "LP_NOTATION_QUALIFICATION_SUMMARY_PATH",
        str(tmp_path / "m2_03_qualification_summary.json"),
    ))
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(
        json.dumps(qualification_summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )





@pytest.mark.integration
@pytest.mark.e2e
def test_latex_equation_corpus_exports_p1_p2_source_locator_inventory(
    tmp_path: Path,
) -> None:
    """Capture every generated equation PDF and bind its source oracle to P1/P2.

    Token bindings retain the granularity actually supported by the capture;
    unresolved glyph-level correspondence is represented explicitly.
    """
    equation_suite_path = (
        Path(__file__).resolve().parents[1]
        / "fixtures"
        / "notation_recognition_oracle"
        / "generated_equation_suite.json"
    )
    equation_suite = json.loads(equation_suite_path.read_text(encoding="utf-8"))
    equation_case_ids = {item["case_id"] for item in equation_suite["cases"]}
    assert equation_case_ids
    selected_cases = list(equation_suite["cases"])
    assert {item["case_id"] for item in selected_cases} == equation_case_ids

    source_oracle = build_oracle(
        _SUITE_PATH,
        _ORACLE_PATH,
        equation_suite_path,
        equation_suite_path.with_name("equation_corpus.tex"),
    )
    source_oracle_by_id = {item["case_id"]: item for item in source_oracle["cases"]}
    generated = generate_suite(equation_suite_path, tmp_path / "equation-pdfs")
    generated_by_id = {item.case_id: item for item in generated.cases}
    ledger_cases: list[dict[str, Any]] = []

    for case_id in sorted(equation_case_ids):
        generated_case = generated_by_id[case_id]
        pdf_path = tmp_path / "equation-pdfs" / generated_case.pdf_path
        limits = _limits()
        admitted = admit_source(
            pdf_path,
            staging_directory=tmp_path / f"equation-admitted-{case_id}",
            limits=limits,
        )
        capture_run = capture_pdf_to_archive(
            admitted,
            profile=create_pymupdf_capture_profile(limits),
            archive_directory=tmp_path / f"equation-archive-{case_id}",
        )
        archive = load_capture_archive(capture_run.archive_path)
        source_index = build_source_observation_index(archive)
        page_map = build_page_spatial_map(archive, source_index, 1)
        assert page_map.page_status == "captured"
        assert page_map.page_frame is not None

        observations = []
        for observation in page_map.observations:
            locator = observation.locator
            observations.append({
                "observation_id": observation.observation_id,
                "kind": observation.kind,
                "text": observation.text,
                "bounds": observation.bounds,
                "coordinate_space": observation.coordinate_space,
                "source_address_id": observation.source_address_id,
                "p2_identity_key": list(locator.p2_identity_key),
                "evidence_location": (
                    locator.evidence_location.model_dump(mode="json")
                    if locator.evidence_location is not None else None
                ),
                "nested_path": list(locator.nested_path),
                "attributes": observation.attributes,
            })

        source_case = source_oracle_by_id[case_id]
        element_bindings = bind_source_elements_to_p2(
            source_case["pages"][0]["elements"],
            observations,
            archive_id=archive.archive_id,
            source_index_sha256=source_index.index_sha256,
        )
        bound_elements = source_case["pages"][0]["elements"]
        binding_statuses = [
            element["p1_p2_binding"]["status"] for element in bound_elements
        ]
        expected_non_emission_dispositions = {
            "expected_not_rendered_due_to_textbox_overflow",
            "expected_not_visible_outside_cropbox",
            "partially_visible_due_to_cropbox",
        }
        unaccounted_elements = [
            element for element in bound_elements
            if element["p1_p2_binding"]["status"] != "observed"
            and element.get("pdf_render_disposition") not in expected_non_emission_dispositions
        ]
        all_source_outputs_accounted = bool(bound_elements) and not unaccounted_elements
        ledger_cases.append({
            "case_id": case_id,
            "render_validation": {
                "status": (
                    "supported" if all_source_outputs_accounted
                    else "partial" if any(
                        status in {"observed", "partial"} for status in binding_statuses
                    ) else "unresolved"
                ),
                "support_basis": "source-element-to-P1/P2-observation-correspondence",
                "recognition_accuracy_claimed": False,
                "source_element_count": len(binding_statuses),
                "binding_status_counts": {
                    status: binding_statuses.count(status)
                    for status in sorted(set(binding_statuses))
                },
                "discrepancies": [
                    {
                        "source_element_id": element["source_element_id"],
                        "status": element["p1_p2_binding"]["status"],
                        "reason": element["p1_p2_binding"]["reason"],
                    }
                    for element in unaccounted_elements
                ],
            },
            "source_pdf": generated_case.pdf_path,
            "source_pdf_sha256": generated_case.pdf_sha256,
            "generation_source_case": source_case["generation_source_case"],
            "generation_source_sha256": source_case["generation_source_sha256"],
            "generation_suite_sha256": source_case["generation_suite_sha256"],
            "latex_generation_source": source_case.get("latex_generation_source"),
            "archive_id": archive.archive_id,
            "source_index_sha256": source_index.index_sha256,
            "capture_profile": archive.manifest.profile.model_dump(mode="json"),
            "runtime": archive.manifest.runtime.model_dump(mode="json"),
            "page_frame": page_map.page_frame.model_dump(mode="json"),
            "observations": observations,
            "source_elements": source_case["pages"][0]["elements"],
            "element_binding_count": len(element_bindings),
            "adjudication": source_case["adjudication"],
            "expected_outcome": source_case["expected_outcome"],
            "expected_notation_family": source_case["expected_notation_family"],
            "expected_owner_context": source_case["expected_owner_context"],
            "owner_context_provenance": source_case["owner_context_provenance"],
            "canonical_owner_path": source_case["canonical_owner_path"],
            "canonical_owner_path_status": source_case["canonical_owner_path_status"],
        })

    ledger_path = Path(os.environ.get(
        "LP_NOTATION_EQUATION_SOURCE_LEDGER_PATH",
        str(tmp_path / "equation_source_locator_inventory.json"),
    ))
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    ledger_path.write_text(
        json.dumps({
            "ledger_version": "1.0",
            "suite_id": generated.suite_id,
            "suite_input_sha256": generated.input_sha256,
            "inventory_kind": "source_derived_oracle_with_p1_p2_bindings",
            "oracle_schema_version": source_oracle["schema_version"],
            "oracle_basis": source_oracle["oracle_basis"],
            "limitations": source_oracle["limitations"],
            "cases": ledger_cases,
        }, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    assert len(ledger_cases) == len(equation_case_ids) == len(generated.cases)
    assert all(case["observations"] for case in ledger_cases)
    assert all(case["source_elements"] for case in ledger_cases)
    assert all(case["element_binding_count"] == len(case["source_elements"]) for case in ledger_cases)
    assert all(case["adjudication"]["status"] == "pending_independent_review" for case in ledger_cases)
    assert all(case["expected_outcome"] == "pending_independent_adjudication" for case in ledger_cases)
    assert all(case["expected_owner_context"] == "standalone" for case in ledger_cases)
    assert all(case["render_validation"]["recognition_accuracy_claimed"] is False for case in ledger_cases)
    script_case = next(case for case in ledger_cases if case["case_id"] == "scripts_accents_and_primes")
    assert script_case["render_validation"]["status"] == "partial"
    assert script_case["render_validation"]["binding_status_counts"]["absent"] == 1
    assert script_case["render_validation"]["discrepancies"] == [{
        "source_element_id": "x_sub",
        "status": "absent",
        "reason": "No P2 text span equals the complete generator source string; substring matches are not accepted.",
    }]
    assert all(
        element["semantic_expectations"]["adjudication_status"] == "pending_independent_review"
        for case in ledger_cases
        for element in case["source_elements"]
    )
    assert all(
        len(element["token_bindings"]) == len(element["tokens"])
        for case in ledger_cases
        for element in case["source_elements"]
    )
    assert all(
        element["p1_p2_binding"]["archive_id"] == case["archive_id"]
        and element["p1_p2_binding"]["source_index_sha256"] == case["source_index_sha256"]
        for case in ledger_cases
        for element in case["source_elements"]
    )
    assert all(
        observation["p2_identity_key"]
        for case in ledger_cases
        for observation in case["observations"]
    )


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
def test_committed_two_page_latex_pdf_captures_exact_page_character_evidence(
    tmp_path: Path,
) -> None:
    """Exercise the committed imported-LaTeX PDF through the real P1/P2 path."""
    pdf_path = (
        Path(__file__).resolve().parents[2]
        / "docs" / "chatgpt" / "testdata" / "latex.pdf"
    )
    assert pdf_path.is_file(), f"committed LaTeX fixture is missing: {pdf_path}"
    limits = _limits(max_pages=2)
    admitted = admit_source(
        pdf_path,
        staging_directory=tmp_path / "latex-admitted",
        limits=limits,
    )
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "latex-archive",
    )
    archive = load_capture_archive(capture_run.archive_path)
    assert archive.manifest.expected_page_count == 2
    assert all(item.status == "captured" for item in archive.manifest.page_outcomes)

    source_index = build_source_observation_index(archive)
    mapped = map_capture_observations(
        ArchiveToMapperAdapter().to_mapper_input(archive)
    )
    assert mapped.document.metadata.extraction is not None
    assert mapped.document.metadata.extraction.archive_id == archive.archive_id
    assert mapped.mapping_report.archive_id == archive.archive_id

    for page_number in (1, 2):
        page_map = build_page_spatial_map(archive, source_index, page_number)
        characters = [
            item for item in page_map.observations
            if item.kind == "text_character"
        ]
        assert characters, f"latex.pdf page {page_number} has no captured text characters"
        assert all(item.source_address_id for item in characters)
        assert all(item.locator.nested_path for item in characters)
        assert all(item.locator.p2_identity_key[0] == "source" for item in characters)


@pytest.mark.integration
@pytest.mark.e2e
def test_m2_03_v2_candidate_suite_binds_to_p1_p2_without_semantic_claims(
    tmp_path: Path,
) -> None:
    candidate_suite = json.loads(_V2_CANDIDATE_SUITE_PATH.read_text(encoding="utf-8"))
    candidate_ids = {item["case_id"] for item in candidate_suite["cases"]}
    pending_outcomes_path = tmp_path / "v2-candidate-pending-outcomes.json"
    pending_outcomes_path.write_text(
        json.dumps({
            "schema_version": "1.0",
            "suite_id": candidate_suite["suite_id"],
            "cases": [],
        }, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    equation_suite_path = (
        Path(__file__).resolve().parents[1]
        / "fixtures" / "notation_recognition_oracle" / "generated_equation_suite.json"
    )
    source_oracle = build_oracle(
        _V2_CANDIDATE_SUITE_PATH,
        pending_outcomes_path,
        equation_suite_path,
        equation_suite_path.with_name("equation_corpus.tex"),
        allow_pending_adjudication=True,
    )
    source_oracle_by_id = {
        item["case_id"]: item for item in source_oracle["cases"]
        if item["case_id"] in candidate_ids
    }
    assert set(source_oracle_by_id) == candidate_ids

    generated = generate_suite(_V2_CANDIDATE_SUITE_PATH, tmp_path / "candidate-meta")
    candidate_pdf_dir = Path(os.environ.get(
        "LP_NOTATION_V2_CANDIDATE_PDF_DIR",
        str(tmp_path / "v2-candidate-pdfs"),
    ))
    candidate_source_cases = []
    for generated_case in generated.cases:
        pdf_path = candidate_pdf_dir / generated_case.pdf_path
        if generated_case.case_id == "algebra_powers_and_precedence_v2":
            _assert_algebra_powers_v2_pdf_layout(pdf_path)
        if generated_case.case_id == "partially_off_page_text_v2":
            _assert_partial_off_page_text_v2_pdf_layout(pdf_path)
        assert pdf_path.is_file(), f"CI-generated candidate PDF is missing: {pdf_path}"
        pdf_sha256 = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        assert pdf_sha256 == generated_case.pdf_sha256, (
            f"{generated_case.case_id} candidate PDF differs from deterministic generation"
        )
        limits = _limits()
        admitted = admit_source(
            pdf_path,
            staging_directory=tmp_path / f"v2-admitted-{generated_case.case_id}",
            limits=limits,
        )
        capture_run = capture_pdf_to_archive(
            admitted,
            profile=create_pymupdf_capture_profile(limits),
            archive_directory=tmp_path / f"v2-archive-{generated_case.case_id}",
        )
        archive = load_capture_archive(capture_run.archive_path)
        source_index = build_source_observation_index(archive)
        mapped = map_capture_observations(
            ArchiveToMapperAdapter().to_mapper_input(archive)
        )
        assert mapped.document.metadata.extraction is not None
        assert mapped.document.metadata.extraction.archive_id == archive.archive_id
        assert mapped.mapping_report.archive_id == archive.archive_id

        source_case = source_oracle_by_id[generated_case.case_id]
        assert source_case["expected_outcome"] == "pending_independent_adjudication"
        assert source_case["expected_outcome_provenance"] is None
        bound_pages = []
        for page_number, source_page in enumerate(source_case["pages"], start=1):
            page_map = build_page_spatial_map(archive, source_index, page_number)
            assert page_map.page_status == "captured"
            if generated_case.case_id == "partially_off_page_text_v2":
                clipped = next(item for item in source_page["elements"] if item["source_element_id"] == "clipped-text")
                clipped["pdf_clipping_expected"] = True
                clipped["page_crop_box_pdf"] = list(page_map.page_frame.crop_box_pdf)
            observed_records = [{
                "observation_id": item.observation_id,
                "kind": item.kind,
                "text": item.text,
                "bounds": item.bounds,
                "origin": item.origin,
                "source_order": list(item.source_order),
                "attributes": item.attributes,
                "coordinate_space": item.coordinate_space,
                "source_address_id": item.source_address_id,
                "p2_identity_key": list(item.locator.p2_identity_key),
                "evidence_location": (
                    item.locator.evidence_location.model_dump(mode="json")
                    if item.locator.evidence_location is not None else None
                ),
                "nested_path": list(item.locator.nested_path),
                "page_number": item.page_number,
            } for item in page_map.observations]
            bind_source_elements_to_p2(
                source_page["elements"],
                observed_records,
                archive_id=archive.archive_id,
                source_index_sha256=source_index.index_sha256,
            )
            bound_pages.append(source_page)

        bound_elements = [
            element for page in bound_pages for element in page["elements"]
        ]
        binding_statuses = [
            element["p1_p2_binding"]["status"] for element in bound_elements
        ]
        binding_counts = {
            status: binding_statuses.count(status)
            for status in sorted(set(binding_statuses))
        }
        discrepancies = [
            {
                "source_element_id": element["source_element_id"],
                "status": element["p1_p2_binding"]["status"],
                "reason": element["p1_p2_binding"]["reason"],
            }
            for element in bound_elements
            if element["p1_p2_binding"]["status"] != "observed"
        ]
        candidate_source_cases.append({
            "case_id": generated_case.case_id,
            "source_pdf_sha256": pdf_sha256,
            "generation_suite_sha256": source_case["generation_suite_sha256"],
            "archive_id": archive.archive_id,
            "source_index_sha256": source_index.index_sha256,
            "capture_profile": archive.manifest.profile.model_dump(mode="json"),
            "runtime": archive.manifest.runtime.model_dump(mode="json"),
            "render_validation": {
                "status": "supported" if binding_statuses and all(
                    status == "observed" for status in binding_statuses
                ) else "partial" if any(
                    status in {"observed", "partial"} for status in binding_statuses
                ) else "unresolved",
                "support_basis": "source-element-to-P1/P2-observation-correspondence",
                "recognition_accuracy_claimed": False,
                "semantic_adjudication": "not_performed",
                "source_element_count": len(bound_elements),
                "binding_status_counts": binding_counts,
                "discrepancies": discrepancies,
            },
            "pages": bound_pages,
        })

    candidate_oracle = {
        "schema_version": "1.0",
        "suite_id": generated.suite_id,
        "oracle_basis": "source-addressing-only; no semantic expected outcomes",
        "semantic_adjudication": "not_performed",
        "cases": candidate_source_cases,
    }
    oracle_path = Path(os.environ.get(
        "LP_NOTATION_V2_CANDIDATE_SOURCE_ORACLE_PATH",
        str(tmp_path / "v2_candidate_source_oracle.json"),
    ))
    oracle_path.parent.mkdir(parents=True, exist_ok=True)
    oracle_path.write_text(
        json.dumps(candidate_oracle, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
    )
    assert len(candidate_source_cases) == len(candidate_ids)
    assert all(
        case["render_validation"]["status"] in {"supported", "partial"}
        for case in candidate_source_cases
    )
    clipped_case = next(case for case in candidate_source_cases if case["case_id"] == "partially_off_page_text_v2")
    clipped_element = clipped_case["pages"][0]["elements"][0]
    assert clipped_case["render_validation"]["status"] == "partial"
    assert clipped_element["p1_p2_binding"]["status"] == "partial"
    assert clipped_element["pdf_render_disposition"] == "partially_visible_due_to_cropbox"
    assert clipped_element["token_bindings"][0]["status"] == "partially_observed_at_exact_character_positions"
    assert clipped_element["token_bindings"][0]["source_range"] == [0, 1]
    assert clipped_element["token_bindings"][0]["unobserved_source_range"] == [1, 4]
