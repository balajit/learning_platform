from __future__ import annotations

import hashlib
import json
import os
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationResolver,
    build_source_observation_index,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import build_page_spatial_map


_FIXTURE_ROOT = (
    Path(__file__).resolve().parents[1] / "unit" / "fixtures" / "pdfs"
)
_FIXTURES = (
    (
        "e_equations.pdf",
        366_753,
        "780f457a53fc6fad960002f33cd1cf4742cbfa6ec8ffdbdfcdaaf86ad84409a7",
    ),
    (
        "chem_p12.pdf",
        311_854,
        "24700179f5a8697015399ca20d06fb38f97ee5395c89abdb64d4b52cf08da0d1",
    ),
    (
        "t_quantities.pdf",
        436_824,
        "e42e4a0d4dc8a13a471225c92d148725b666de2a6e81d6bfc6d7b127d56f8767",
    ),
    (
        "bigler_p314.pdf",
        384_719,
        "7ecf2699a73d859799af1feb4e1cfbe43bcfc18227a59d131726367f11f85e43",
    ),
    (
        "t_periodic.pdf",
        260_384,
        "dfd48fcd06cf7488669cf64a7c7016834ceb11191e7190b7e9a8b607410b066d",
    ),
    (
        "a2_p09.pdf",
        438_277,
        "2cf64007efb498af9ffb6d99022a352ff8c0edd9b435d079bbd8d45f95d54a11",
    ),
    (
        "a2_p19.pdf",
        226_617,
        "c4f232dd0c780a468e431a67594547e3408ef1cc5e8147158d605a6d791dcea4",
    ),
)


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=1,
        max_text_bytes=2_000_000,
        max_drawings_per_page=5_000,
        max_image_bytes=5_000_000,
        max_image_width=6_000,
        max_image_height=6_000,
        max_image_pixels=36_000_000,
        max_page_seconds=120.0,
        max_worker_rss_bytes=768_000_000,
        max_document_seconds=180.0,
        max_document_worker_rss_bytes=1_500_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=100_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


def _canonical_digest(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _resolve_locator_value(
    entry: Any,
    resolved_values: tuple[Any, ...],
    evidence_location: Any,
    nested_path: tuple[str | int, ...],
) -> Any:
    try:
        location_index = entry.evidence_locations.index(evidence_location)
    except ValueError as exc:
        raise AssertionError(
            "derived locator evidence location is not declared by its P2 parent"
        ) from exc
    assert location_index < len(resolved_values)
    value = resolved_values[location_index]
    for component in nested_path:
        if isinstance(value, Mapping):
            assert isinstance(component, str)
            value = value[component]
        elif isinstance(value, (list, tuple)):
            assert isinstance(component, int)
            value = value[component]
        else:
            raise AssertionError(
                f"nested path {nested_path!r} traverses non-container {type(value).__name__}"
            )
    return value


def _source_atom_inventory(page_map: Any) -> dict[str, Any]:
    """Inventory leaf source atoms without inventing semantic ownership.

    Parent text spans/drawing records are structural containers when their
    nested character/path-item observations are present. Text trace and bboxlog
    are retained separately as corroborating provider facets, not double-counted
    as additional content atoms.
    """
    text_character_parents = {
        item.locator.p2_identity_key
        for item in page_map.observations
        if item.kind == "text_character"
    }
    drawing_component_parents = {
        item.locator.p2_identity_key
        for item in page_map.observations
        if item.kind == "drawing_component"
    }
    atoms: list[dict[str, Any]] = []
    contextual: list[dict[str, Any]] = []
    corroborating: list[dict[str, Any]] = []
    structural_counts: Counter[str] = Counter()

    for item in page_map.observations:
        kind = item.kind
        is_atom = kind in {
            "text_character", "drawing_component",
            "image_occurrence", "image_resource",
        }
        if kind == "text_span":
            if item.locator.p2_identity_key in text_character_parents:
                structural_counts["text_span"] += 1
            else:
                is_atom = True
        elif kind == "drawing":
            if item.locator.p2_identity_key in drawing_component_parents:
                structural_counts["drawing"] += 1
            else:
                is_atom = True
        elif kind == "text_block":
            structural_counts["text_block"] += 1
        elif kind == "drawing_context":
            contextual.append({
                "observation_id": item.observation_id,
                "kind": kind,
                "p2_identity_key": list(item.locator.p2_identity_key),
                "evidence_location": item.locator.evidence_location.model_dump(mode="json"),
                "nested_path": list(item.locator.nested_path),
                "source_address_id": item.source_address_id,
                "attributes": item.attributes,
                "disposition": "contextual_evidence_not_content_atom",
            })
        elif kind in {"text_trace_character", "bboxlog_event"}:
            corroborating.append({
                "observation_id": item.observation_id,
                "kind": kind,
                "p2_identity_key": list(item.locator.p2_identity_key),
                "evidence_location": item.locator.evidence_location.model_dump(mode="json"),
                "nested_path": list(item.locator.nested_path),
                "text": item.text,
                "bounds": item.bounds,
                "coordinate_space": item.coordinate_space,
                "disposition": "corroborating_facet_not_independent_content_atom",
            })

        if is_atom:
            atoms.append({
                "observation_id": item.observation_id,
                "kind": kind,
                "p2_identity_key": list(item.locator.p2_identity_key),
                "evidence_location": item.locator.evidence_location.model_dump(mode="json"),
                "nested_path": list(item.locator.nested_path),
                "source_address_id": item.source_address_id,
                "text": item.text,
                "bounds": item.bounds,
                "coordinate_space": item.coordinate_space,
                "disposition": "unresolved",
                "disposition_reason": (
                    "Exact source atom is inventoried and P2-resolvable; "
                    "fixture outcome ownership has not yet been independently adjudicated."
                ),
            })

    atom_ids = [item["observation_id"] for item in atoms]
    if len(atom_ids) != len(set(atom_ids)):
        raise AssertionError("source atom inventory contains duplicate observation identities")
    total_observation_count = len(page_map.observations)
    classified_observation_count = (
        len(atoms) + len(contextual) + len(corroborating)
        + sum(structural_counts.values())
    )
    return {
        "total_observation_count": total_observation_count,
        "classified_observation_count": classified_observation_count,
        "unclassified_observation_count": (
            total_observation_count - classified_observation_count
        ),
        "atoms": atoms,
        "contextual_observations": contextual,
        "corroborating_observations": corroborating,
        "structural_observation_counts": dict(sorted(structural_counts.items())),
        "atom_counts": dict(sorted(Counter(item["kind"] for item in atoms).items())),
    }


def _capture_and_index(
    *,
    source_path: Path,
    admitted: Any,
    profile: Any,
    archive_root: Path,
    capture_number: int,
) -> dict[str, Any]:
    archive_directory = (
        archive_root / source_path.stem / f"capture-{capture_number}"
    )
    archive_directory.parent.mkdir(parents=True, exist_ok=True)
    capture_run = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=archive_directory,
    )
    archive = load_capture_archive(capture_run.archive_path)
    archive.verify()

    assert archive.manifest.expected_page_count == 1
    assert len(archive.manifest.page_outcomes) == 1
    page_outcome = archive.manifest.page_outcomes[0]
    page_envelope = archive.evidence.page_observations[0]

    source_index = build_source_observation_index(archive)
    resolved = SourceObservationResolver().resolve_entries(archive, source_index)
    expected_entry_keys = {entry.identity_key for entry in source_index.entries}
    assert set(resolved) == expected_entry_keys
    for entry in source_index.entries:
        values = resolved[entry.identity_key]
        assert len(values) == len(entry.evidence_locations)
        assert all(value is not None for value in values)

    page_map = build_page_spatial_map(archive, source_index, 1)
    source_atom_inventory = _source_atom_inventory(page_map)
    assert source_atom_inventory["unclassified_observation_count"] == 0
    assert page_map.archive_id == archive.archive_id
    assert page_map.source_index_sha256 == source_index.index_sha256
    assert page_map.page_status == page_outcome.status

    entries_by_key = {entry.identity_key: entry for entry in source_index.entries}
    nested_counts: Counter[str] = Counter()
    locator_records: list[dict[str, Any]] = []
    for observation in page_map.observations:
        locator = observation.locator
        entry = entries_by_key[locator.p2_identity_key]
        assert locator.evidence_location in entry.evidence_locations
        assert locator.p2_identity_key in resolved
        nested_value = _resolve_locator_value(
            entry,
            resolved[locator.p2_identity_key],
            locator.evidence_location,
            locator.nested_path,
        )
        assert nested_value is not None

        if locator.nested_path:
            nested_counts[observation.kind] += 1
        if observation.kind == "text_character":
            assert entry.source_address is not None
            assert locator.p2_identity_key == ("source", entry.source_address.stable_id)
            assert isinstance(nested_value, Mapping)
            assert nested_value.get("c") == observation.text
        elif observation.kind == "drawing_component":
            assert entry.source_address is not None
            assert locator.p2_identity_key == ("source", entry.source_address.stable_id)
            assert isinstance(nested_value, (list, tuple))
            component_kind = (
                nested_value[0]
                if nested_value and isinstance(nested_value[0], str)
                else None
            )
            assert component_kind == observation.attributes.get(
                "provider_component_kind"
            )
        elif observation.kind == "text_trace_character":
            assert isinstance(nested_value, (list, tuple))
            if observation.unicode_codepoint is not None:
                assert nested_value[0] == observation.unicode_codepoint
        elif observation.kind == "bboxlog_event":
            assert isinstance(nested_value, (list, tuple))

        locator_records.append({
            "observation_id": observation.observation_id,
            "kind": observation.kind,
            "p2_identity_key": list(locator.p2_identity_key),
            "evidence_location": locator.evidence_location.model_dump(mode="json"),
            "nested_path": list(locator.nested_path),
            "bounds": observation.bounds,
            "coordinate_space": observation.coordinate_space,
        })

    rawdict = page_envelope.get("text_rawdict")
    raw_blocks = rawdict.get("blocks", []) if isinstance(rawdict, Mapping) else []
    text_blocks = [
        block for block in raw_blocks
        if isinstance(block, Mapping) and block.get("type", 0) == 0
    ]
    rawdict_counts = {
        "blocks": len(raw_blocks) if isinstance(raw_blocks, list) else 0,
        "text_blocks": len(text_blocks),
        "lines": sum(
            len(block.get("lines", []))
            for block in text_blocks
            if isinstance(block.get("lines", []), list)
        ),
        "spans": sum(
            len(line.get("spans", []))
            for block in text_blocks
            for line in block.get("lines", [])
            if isinstance(line, Mapping)
            and isinstance(line.get("spans", []), list)
        ),
        "characters": sum(
            len(span.get("chars", []))
            for block in text_blocks
            for line in block.get("lines", [])
            if isinstance(line, Mapping)
            for span in line.get("spans", [])
            if isinstance(span, Mapping)
            and isinstance(span.get("chars", []), list)
        ),
    }
    texttrace = page_envelope.get("texttrace")
    bboxlog = page_envelope.get("bboxlog")
    texttrace_records = texttrace if isinstance(texttrace, list) else []
    bboxlog_events = bboxlog if isinstance(bboxlog, list) else []
    texttrace_character_count = sum(
        len(item.get("chars", []))
        for item in texttrace_records
        if isinstance(item, Mapping) and isinstance(item.get("chars", []), list)
    )

    source_type_counts = Counter(
        entry.source_address.element_type
        for entry in source_index.entries
        if entry.source_address is not None
    )
    table_evidence = page_envelope.get("tables")
    table_attempts = (
        table_evidence.get("attempts", [])
        if isinstance(table_evidence, Mapping) else []
    )
    document_facts = (
        archive.evidence.document_observations[0]
        if archive.evidence.document_observations else {}
    )
    navigation = document_facts.get("navigation", {})
    navigation = navigation if isinstance(navigation, Mapping) else {}
    metadata = document_facts.get("metadata", {})
    metadata = metadata if isinstance(metadata, Mapping) else {}
    layout_lists = document_facts.get("layout_lists", [])
    page_facet_counts = {
        "geometry": {
            "page_frames": int(isinstance(page_envelope.get("geometry"), Mapping)),
        },
        "text": rawdict_counts,
        "images": {
            "resources": source_type_counts["image_resource"],
            "occurrences": source_type_counts["image_occurrence"],
            "asset_payloads": len(archive.assets),
        },
        "drawings": {
            "records": source_type_counts["drawing"],
            "components": nested_counts["drawing_component"],
        },
        "links": {"records": source_type_counts["link"]},
        "annotations": {"records": source_type_counts["annotation"]},
        "widgets": {"records": source_type_counts["widget"]},
        "texttrace": {
            "records": len(texttrace_records),
            "characters": texttrace_character_count,
        },
        "bboxlog": {"events": len(bboxlog_events)},
        "tables": {
            "attempts": len(table_attempts),
            "successful_attempts": sum(
                item.get("status") == "available"
                for item in table_attempts if isinstance(item, Mapping)
            ),
            "failed_attempts": sum(
                item.get("status") == "failed"
                for item in table_attempts if isinstance(item, Mapping)
            ),
            "native_table_candidates": sum(
                int(item.get("table_count") or 0)
                for item in table_attempts
                if isinstance(item, Mapping)
                and isinstance(item.get("table_count"), int)
            ),
        },
    }
    document_facet_counts = {
        "metadata": {"fields": len(metadata)},
        "navigation": {
            "outline_entries": len(navigation.get("outline", []))
            if isinstance(navigation.get("outline", []), list) else 0,
        },
        "page_labels": {
            "labels": len(navigation.get("page_labels", []))
            if isinstance(navigation.get("page_labels", []), list) else 0,
        },
        "layout_lists": {
            "groups": len(layout_lists) if isinstance(layout_lists, list) else 0,
        },
        "ocr": {"records": 0, "supported": False},
    }
    coverage = [
        item.model_dump(mode="json")
        for item in source_index.coverage
    ]
    page_facets = [
        {
            **item,
            "counts": page_facet_counts.get(item["facet_name"], {}),
        }
        for item in coverage
        if item["scope_kind"] == "page" and item["page_number"] == 1
    ]
    document_facets = [
        {
            **item,
            "counts": document_facet_counts.get(item["facet_name"], {}),
        }
        for item in coverage if item["scope_kind"] == "document"
    ]
    declared_facet_names = (
        set(archive.manifest.profile.required_facets)
        | set(archive.manifest.profile.optional_facets)
        | set(archive.manifest.profile.unsupported_facets)
    )
    coverage_facet_names = {item["facet_name"] for item in coverage}
    assert declared_facet_names.issubset(coverage_facet_names)
    if page_outcome.status == "captured":
        assert coverage_facet_names == declared_facet_names
        assert not source_index.findings
    assert all(item["status"] is not None for item in coverage)
    index_findings = [
        item.model_dump(mode="json") for item in source_index.findings
    ]

    replay_payload = {
        "archive_id": archive.archive_id,
        "manifest_id": archive.manifest_id,
        "evidence_sha256": archive.manifest.evidence_sha256,
        "source_index_sha256": source_index.index_sha256,
        "page_outcome": page_outcome.model_dump(mode="json"),
        "coverage": coverage,
        "index_findings": index_findings,
        "locators": locator_records,
        "source_atoms": source_atom_inventory["atoms"],
        "contextual_observations": source_atom_inventory["contextual_observations"],
        "corroborating_observations": source_atom_inventory["corroborating_observations"],
    }
    replay_digest = _canonical_digest(replay_payload)

    return {
        "capture_number": capture_number,
        "archive_path": str(capture_run.archive_path),
        "archive_id": archive.archive_id,
        "manifest_id": archive.manifest_id,
        "evidence_sha256": archive.manifest.evidence_sha256,
        "source_identity_sha256": archive.manifest.source_identity.sha256,
        "profile": {
            "profile_id": archive.manifest.profile.profile_id,
            "profile_version": archive.manifest.profile.profile_version,
            "api_calls": list(archive.manifest.profile.api_calls),
            "text_flags": list(archive.manifest.profile.text_flags),
            "sort_text": archive.manifest.profile.sort_text,
            "text_page_reuse": archive.manifest.profile.text_page_reuse,
            "normalization_policy": archive.manifest.profile.normalization_policy,
            "required_facets": list(archive.manifest.profile.required_facets),
            "optional_facets": list(archive.manifest.profile.optional_facets),
            "unsupported_facets": list(archive.manifest.profile.unsupported_facets),
            "table_attempts": list(archive.manifest.profile.table_attempts or ()),
            "execution_mode": archive.manifest.profile.execution_mode,
        },
        "runtime": archive.manifest.runtime.model_dump(mode="json"),
        "page_outcome": page_outcome.model_dump(mode="json"),
        "page_failures": page_envelope.get("failures", []),
        "page_facets": page_facets,
        "document_facets": document_facets,
        "rawdict_counts": rawdict_counts,
        "texttrace_counts": {
            "records": len(texttrace_records),
            "characters": texttrace_character_count,
        },
        "bboxlog_counts": {"events": len(bboxlog_events)},
        "p2": {
            "index_sha256": source_index.index_sha256,
            "entry_count": len(source_index.entries),
            "resolved_entry_count": len(resolved),
            "source_address_entry_count": sum(
                entry.reference_kind == "source_address"
                for entry in source_index.entries
            ),
            "asset_entry_count": sum(
                entry.reference_kind == "asset" for entry in source_index.entries
            ),
            "facet_collection_entry_count": sum(
                entry.reference_kind == "facet_collection"
                for entry in source_index.entries
            ),
            "source_element_type_counts": dict(sorted(source_type_counts.items())),
            "findings": index_findings,
            "undeclared_facet_names": sorted(
                coverage_facet_names - declared_facet_names
            ),
        },
        "source_atom_inventory": source_atom_inventory,
        "spatial_map": {
            "page_status": page_map.page_status,
            "observation_count": len(page_map.observations),
            "nested_locator_counts": dict(sorted(nested_counts.items())),
            "frame": (
                page_map.page_frame.model_dump(mode="json")
                if page_map.page_frame is not None else None
            ),
            "locators": locator_records,
        },
        "archive_reload_and_p2_replay_sha256": replay_digest,
        "archive_reload_verified": True,
    }


@pytest.mark.integration
@pytest.mark.e2e
def test_seven_candidate_fixtures_capture_reload_and_resolve_through_p2(
    tmp_path: Path,
) -> None:
    limits = _limits()
    profile = create_pymupdf_capture_profile(limits)
    contract_path = (
        Path(__file__).resolve().parents[2]
        / "docs" / "chatgpt" / "testdata"
        / "p4_m1a_fixture_outcome_contract.json"
    )
    outcome_contract = json.loads(contract_path.read_text(encoding="utf-8"))
    accounting_contract = outcome_contract["accounting_contract"]
    allowed_atom_dispositions = set(accounting_contract["allowed_dispositions"])
    allowed_atom_observation_kinds = set(accounting_contract["observation_kinds"])
    contracts_by_fixture = {
        item["fixture"]: item for item in outcome_contract["fixtures"]
    }
    assert set(contracts_by_fixture) == {item[0] for item in _FIXTURES}
    for fixture_contract in contracts_by_fixture.values():
        outcome_ids = [
            item["id"] for item in fixture_contract["downstream_outcomes"]
        ]
        assert outcome_ids and len(outcome_ids) == len(set(outcome_ids))
        assert fixture_contract["source_atom_mapping_status"] in {
            "pending_owner_adjudication", "qualified"
        }
        transcription_reference = fixture_contract.get("transcription_reference")
        if transcription_reference is not None:
            assert (Path(__file__).resolve().parents[2] / transcription_reference).is_file()
    archive_root = Path(os.environ.get(
        "LP_M1A_ARCHIVE_ROOT",
        str(tmp_path / "m1a-archives"),
    ))
    archive_root.mkdir(parents=True, exist_ok=True)
    ledger_path = Path(os.environ.get(
        "LP_M1A_LEDGER_PATH",
        str(tmp_path / "m1a-source-facet-ledger.json"),
    ))
    ledger_path.parent.mkdir(parents=True, exist_ok=True)

    ledger: dict[str, Any] = {
        "ledger_version": "2.0",
        "qualification": "M1-A P1/P2 capture, provenance and source-atom inventory; outcome ownership mapping is not yet qualified",
        "fixture_scope": "one physical page per candidate PDF; whole-page capture and leaf-atom inventory",
        "visual_region_adjudication": (
            "Owner review is referenced from the fixture outcome contract; this run "
            "does not assert region geometry or use regions as semantic owners."
        ),
        "outcome_contract_path": str(contract_path.relative_to(
            Path(__file__).resolve().parents[2]
        )),
        "outcome_contract_schema_version": outcome_contract["schema_version"],
        "outcome_mapping_status": "inventory_only; exact owner mapping remains pending",
        "capture_profile": {
            "profile_id": profile.profile_id,
            "profile_version": profile.profile_version,
        },
        "fixtures": [],
    }
    failures: list[str] = []
    corpus_nested_counts: Counter[str] = Counter()

    def write_ledger() -> None:
        ledger_path.write_text(
            json.dumps(
                ledger,
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

    for filename, expected_size, expected_sha256 in _FIXTURES:
        source_path = _FIXTURE_ROOT / filename
        fixture_record: dict[str, Any] = {
            "fixture": filename,
            "physical_page_numbers": [1],
            "candidate_purpose": {
                "e_equations.pdf": "equation/prose boundaries and display-layout controls",
                "chem_p12.pdf": "chemistry notation",
                "t_quantities.pdf": "quantity/unit notation and superscripted-unit negative controls",
                "bigler_p314.pdf": "framed panels and table-rule/underline/fraction-bar negative controls",
                "t_periodic.pdf": "locally rotated/discontiguous chart content and graphic ownership controls",
                "a2_p09.pdf": "table-bearing page and cell-owner evidence",
                "a2_p19.pdf": "table-bearing page and cell-owner evidence",
            }[filename],
            "visual_region_status": contracts_by_fixture[filename]["visual_review"],
            "outcome_contract": contracts_by_fixture[filename],
        }
        try:
            source_bytes = source_path.read_bytes()
            actual_sha256 = hashlib.sha256(source_bytes).hexdigest()
            assert len(source_bytes) == expected_size, (
                f"{filename} byte length changed: {len(source_bytes)} != {expected_size}"
            )
            assert actual_sha256 == expected_sha256, (
                f"{filename} SHA-256 changed: {actual_sha256} != {expected_sha256}"
            )
            assert contracts_by_fixture[filename]["source_sha256"] == actual_sha256
            admitted = admit_source(
                source_path,
                staging_directory=archive_root / "admitted" / source_path.stem,
                limits=limits,
            )
            assert admitted.identity.sha256 == actual_sha256

            first = _capture_and_index(
                source_path=source_path,
                admitted=admitted,
                profile=profile,
                archive_root=archive_root,
                capture_number=1,
            )
            second = _capture_and_index(
                source_path=source_path,
                admitted=admitted,
                profile=profile,
                archive_root=archive_root,
                capture_number=2,
            )
            for capture in (first, second):
                for atom in capture["source_atom_inventory"]["atoms"]:
                    assert atom["kind"] in allowed_atom_observation_kinds
                    assert atom["disposition"] in allowed_atom_dispositions
                    assert atom["p2_identity_key"]
                    assert atom["evidence_location"]
            first_counts = first["spatial_map"]["nested_locator_counts"]
            second_counts = second["spatial_map"]["nested_locator_counts"]
            corpus_nested_counts.update(
                first_counts
                if first["page_outcome"]["status"] == "captured"
                else second_counts
            )

            deterministic = (
                first["archive_id"] == second["archive_id"]
                and first["manifest_id"] == second["manifest_id"]
                and first["evidence_sha256"] == second["evidence_sha256"]
                and first["p2"]["index_sha256"] == second["p2"]["index_sha256"]
                and first["page_facets"] == second["page_facets"]
                and first["document_facets"] == second["document_facets"]
                and first["archive_reload_and_p2_replay_sha256"]
                == second["archive_reload_and_p2_replay_sha256"]
                and first["source_atom_inventory"]["atoms"]
                == second["source_atom_inventory"]["atoms"]
            )
            fixture_record["source"] = {
                "byte_length": len(source_bytes),
                "sha256": actual_sha256,
            }
            fixture_record["captures"] = [first, second]
            atoms = first["source_atom_inventory"]["atoms"]
            atom_counts = first["source_atom_inventory"]["atom_counts"]
            unresolved_atom_count = sum(
                item["disposition"] == "unresolved" for item in atoms
            )
            assert len(atoms) == len({
                item["observation_id"] for item in atoms
            })
            assert all(item["disposition"] in allowed_atom_dispositions for item in atoms)
            fixture_record["source_atom_accounting"] = {
                "status": (
                    "inventory_complete_mapping_pending"
                    if unresolved_atom_count else "inventory_complete_all_dispositions_recorded"
                ),
                "atom_count": len(atoms),
                "unresolved_atom_count": unresolved_atom_count,
                "total_observation_count": (
                    first["source_atom_inventory"]["total_observation_count"]
                ),
                "classified_observation_count": (
                    first["source_atom_inventory"]["classified_observation_count"]
                ),
                "unclassified_observation_count": (
                    first["source_atom_inventory"]["unclassified_observation_count"]
                ),
                "atom_counts": atom_counts,
                "structural_observation_counts": (
                    first["source_atom_inventory"]["structural_observation_counts"]
                ),
                "contextual_observation_count": len(
                    first["source_atom_inventory"]["contextual_observations"]
                ),
                "corroborating_observation_count": len(
                    first["source_atom_inventory"]["corroborating_observations"]
                ),
                "atoms": atoms,
                "contextual_observations": (
                    first["source_atom_inventory"]["contextual_observations"]
                ),
                "corroborating_observations": (
                    first["source_atom_inventory"]["corroborating_observations"]
                ),
            }
            fixture_record["outcome_mapping_status"] = (
                contracts_by_fixture[filename]["source_atom_mapping_status"]
            )
            fixture_record["deterministic_replay"] = {
                "passed": deterministic,
                "first_replay_sha256": first["archive_reload_and_p2_replay_sha256"],
                "second_replay_sha256": second["archive_reload_and_p2_replay_sha256"],
            }
            fixture_record["status"] = (
                "capture_p2_qualified" if (
                    first["page_outcome"]["status"] == "captured"
                    and second["page_outcome"]["status"] == "captured"
                    and first["p2"]["resolved_entry_count"] == first["p2"]["entry_count"]
                    and second["p2"]["resolved_entry_count"] == second["p2"]["entry_count"]
                    and deterministic
                ) else "failed"
            )
            if fixture_record["status"] != "capture_p2_qualified":
                failures.append(
                    f"{filename}: one or both captures failed or replay was nondeterministic"
                )
        except Exception as exc:
            fixture_record["status"] = "failed"
            fixture_record["error"] = f"{type(exc).__name__}: {exc}"
            failures.append(f"{filename}: {fixture_record['error']}")
        ledger["fixtures"].append(fixture_record)
        write_ledger()

    ledger["corpus_nested_locator_counts"] = dict(sorted(corpus_nested_counts.items()))
    ledger["qualified_fixture_count"] = sum(
        item.get("status") == "capture_p2_qualified" for item in ledger["fixtures"]
    )
    ledger["source_atom_count"] = sum(
        item.get("source_atom_accounting", {}).get("atom_count", 0)
        for item in ledger["fixtures"]
    )
    ledger["unresolved_source_atom_count"] = sum(
        item.get("source_atom_accounting", {}).get("unresolved_atom_count", 0)
        for item in ledger["fixtures"]
    )
    ledger["outcome_mapped_fixture_count"] = sum(
        item.get("outcome_mapping_status") == "qualified"
        for item in ledger["fixtures"]
    )
    ledger["source_atom_accounting_status"] = (
        "complete_inventory_with_unresolved_owner_mapping"
        if ledger["source_atom_count"] == ledger["unresolved_source_atom_count"]
        else "mixed_dispositions_require_review"
    )
    ledger["failed_fixture_count"] = len(failures)
    capture_p2_passed = (
        not failures and len(ledger["fixtures"]) == len(_FIXTURES)
        and corpus_nested_counts["text_character"] > 0
        and corpus_nested_counts["drawing_component"] > 0
    )
    ledger["capture_p2_status"] = "passed" if capture_p2_passed else "failed"
    ledger["status"] = (
        "capture_p2_passed_outcome_mapping_pending"
        if capture_p2_passed else "failed"
    )
    ledger["failures"] = failures
    write_ledger()

    assert len(ledger["fixtures"]) == len(_FIXTURES)
    assert not failures, "; ".join(failures)
    assert corpus_nested_counts["text_character"] > 0
    assert corpus_nested_counts["drawing_component"] > 0
