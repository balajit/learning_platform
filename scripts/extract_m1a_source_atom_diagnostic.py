#!/usr/bin/env python3
"""Create a compact, reviewable extract from an M1-A source-atom ledger.

The input ledger and capture archives are treated as immutable source evidence.
This utility deliberately omits the two full capture payloads and duplicated
spatial-map locator lists while retaining atom identities and their exact P2
locators, fixture outcome contracts, and replay/qualification summaries.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


_EXTRACT_SCHEMA_VERSION = "1.0"
_REQUIRED_LEDGER_VERSION = "2.0"
_REQUIRED_FIXTURE_FIELDS = (
    "fixture",
    "source",
    "status",
    "outcome_contract",
    "captures",
    "source_atom_accounting",
    "outcome_mapping_status",
    "deterministic_replay",
)


class LedgerFormatError(ValueError):
    """Raised when the input is not a supported M1-A ledger."""


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise LedgerFormatError(f"{label} must be a JSON object")
    return value


def _require_list(value: Any, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise LedgerFormatError(f"{label} must be a JSON array")
    return value


def _require_fields(
    value: dict[str, Any],
    fields: tuple[str, ...],
    label: str,
) -> None:
    missing = [field for field in fields if field not in value]
    if missing:
        raise LedgerFormatError(
            f"{label} is missing required field(s): {', '.join(missing)}"
        )


def _capture_summary(capture: Any, label: str) -> dict[str, Any]:
    record = _require_mapping(capture, label)
    _require_fields(
        record,
        (
            "capture_number",
            "archive_id",
            "manifest_id",
            "evidence_sha256",
            "source_identity_sha256",
            "profile",
            "page_outcome",
            "p2",
            "spatial_map",
            "archive_reload_and_p2_replay_sha256",
            "archive_reload_verified",
        ),
        label,
    )
    p2 = _require_mapping(record["p2"], f"{label}.p2")
    spatial_map = _require_mapping(record["spatial_map"], f"{label}.spatial_map")
    return {
        "capture_number": record["capture_number"],
        "archive_id": record["archive_id"],
        "manifest_id": record["manifest_id"],
        "evidence_sha256": record["evidence_sha256"],
        "source_identity_sha256": record["source_identity_sha256"],
        "profile": record["profile"],
        "page_outcome": record["page_outcome"],
        "p2": {
            "index_sha256": p2.get("index_sha256"),
            "entry_count": p2.get("entry_count"),
            "resolved_entry_count": p2.get("resolved_entry_count"),
            "source_address_entry_count": p2.get("source_address_entry_count"),
            "asset_entry_count": p2.get("asset_entry_count"),
            "facet_collection_entry_count": p2.get(
                "facet_collection_entry_count"
            ),
            "source_element_type_counts": p2.get("source_element_type_counts", {}),
            "findings": p2.get("findings", []),
            "undeclared_facet_names": p2.get("undeclared_facet_names", []),
        },
        "spatial_map": {
            "page_status": spatial_map.get("page_status"),
            "observation_count": spatial_map.get("observation_count"),
            "nested_locator_counts": spatial_map.get("nested_locator_counts", {}),
            "frame": spatial_map.get("frame"),
        },
        "archive_reload_and_p2_replay_sha256": record[
            "archive_reload_and_p2_replay_sha256"
        ],
        "archive_reload_verified": record["archive_reload_verified"],
        "page_failures": record.get("page_failures", []),
    }


def _validate_atoms(atoms: Any, label: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    records = _require_list(atoms, label)
    identities: set[str] = set()
    kinds: Counter[str] = Counter()
    dispositions: Counter[str] = Counter()
    validated: list[dict[str, Any]] = []

    for index, atom_value in enumerate(records):
        atom = _require_mapping(atom_value, f"{label}[{index}]")
        _require_fields(
            atom,
            (
                "observation_id",
                "kind",
                "p2_identity_key",
                "evidence_location",
                "nested_path",
                "disposition",
                "disposition_reason",
            ),
            f"{label}[{index}]",
        )
        observation_id = atom["observation_id"]
        if not isinstance(observation_id, str) or not observation_id:
            raise LedgerFormatError(
                f"{label}[{index}].observation_id must be a non-empty string"
            )
        if observation_id in identities:
            raise LedgerFormatError(
                f"{label} contains duplicate observation_id {observation_id!r}"
            )
        identities.add(observation_id)
        if not atom["p2_identity_key"] or not atom["evidence_location"]:
            raise LedgerFormatError(
                f"{label}[{index}] is missing its exact P2 identity or evidence location"
            )
        if not isinstance(atom["nested_path"], list):
            raise LedgerFormatError(f"{label}[{index}].nested_path must be an array")
        kinds[str(atom["kind"])] += 1
        dispositions[str(atom["disposition"])] += 1
        # Preserve the complete atom record: it is the evidence needed for review.
        validated.append(atom)

    disposition_counts = dict(sorted(dispositions.items()))
    return validated, {
        "atom_count": len(validated),
        "kind_counts": dict(sorted(kinds.items())),
        "disposition_counts": disposition_counts,
        "unresolved_count": dispositions.get("unresolved", 0),
        "ambiguous_count": dispositions.get("ambiguous", 0),
    }


def _compact_observations(value: Any, label: str) -> list[dict[str, Any]]:
    records = _require_list(value, label)
    compacted: list[dict[str, Any]] = []
    for index, item_value in enumerate(records):
        item = _require_mapping(item_value, f"{label}[{index}]")
        # Keep identity and provenance, not repeated capture-level payloads.
        keys = (
            "observation_id",
            "kind",
            "p2_identity_key",
            "evidence_location",
            "nested_path",
            "source_address_id",
            "text",
            "bounds",
            "coordinate_space",
            "attributes",
            "disposition",
        )
        compacted.append({key: item[key] for key in keys if key in item})
    return compacted


def _outcome_contract_summary(value: Any, label: str) -> dict[str, Any]:
    contract = _require_mapping(value, label)
    _require_fields(
        contract,
        (
            "fixture",
            "source_sha256",
            "downstream_outcomes",
            "visual_review",
            "source_atom_mapping_status",
            "known_gaps",
        ),
        label,
    )
    return {
        "fixture": contract["fixture"],
        "source_sha256": contract["source_sha256"],
        "downstream_outcomes": contract["downstream_outcomes"],
        "visual_review": contract["visual_review"],
        "source_atom_mapping_status": contract["source_atom_mapping_status"],
        "known_gaps": contract["known_gaps"],
        "transcription_reference": contract.get("transcription_reference"),
    }


def build_diagnostic_extract(ledger: Any, input_path: Path) -> dict[str, Any]:
    source = _require_mapping(ledger, "ledger")
    _require_fields(
        source,
        (
            "ledger_version",
            "qualification",
            "fixture_scope",
            "outcome_contract_path",
            "outcome_contract_schema_version",
            "outcome_mapping_status",
            "capture_profile",
            "fixtures",
            "capture_p2_status",
            "source_atom_accounting_status",
            "status",
            "failures",
        ),
        "ledger",
    )
    if source["ledger_version"] != _REQUIRED_LEDGER_VERSION:
        raise LedgerFormatError(
            f"unsupported ledger_version {source['ledger_version']!r}; "
            f"expected {_REQUIRED_LEDGER_VERSION!r}"
        )

    fixtures = _require_list(source["fixtures"], "ledger.fixtures")
    output_fixtures: list[dict[str, Any]] = []
    total_atoms = 0
    total_unresolved = 0

    for index, fixture_value in enumerate(fixtures):
        label = f"ledger.fixtures[{index}]"
        fixture = _require_mapping(fixture_value, label)
        _require_fields(fixture, _REQUIRED_FIXTURE_FIELDS, label)

        accounting = _require_mapping(
            fixture["source_atom_accounting"],
            f"{label}.source_atom_accounting",
        )
        _require_fields(
            accounting,
            (
                "status",
                "atom_count",
                "unresolved_atom_count",
                "atom_counts",
                "structural_observation_counts",
                "atoms",
                "contextual_observations",
                "corroborating_observations",
            ),
            f"{label}.source_atom_accounting",
        )
        atoms, atom_summary = _validate_atoms(
            accounting["atoms"],
            f"{label}.source_atom_accounting.atoms",
        )
        if accounting["atom_count"] != len(atoms):
            raise LedgerFormatError(
                f"{label}: atom_count does not match the atom records"
            )

        captures = _require_list(fixture["captures"], f"{label}.captures")
        if len(captures) != 2:
            raise LedgerFormatError(
                f"{label}.captures must contain the two deterministic captures"
            )
        capture_summaries = [
            _capture_summary(capture, f"{label}.captures[{capture_index}]")
            for capture_index, capture in enumerate(captures)
        ]
        replay_hashes = [
            item["archive_reload_and_p2_replay_sha256"]
            for item in capture_summaries
        ]
        first_capture_inventory = _require_mapping(
            captures[0].get("source_atom_inventory"),
            f"{label}.captures[0].source_atom_inventory",
        )
        first_atoms, _ = _validate_atoms(
            first_capture_inventory.get("atoms"),
            f"{label}.captures[0].source_atom_inventory.atoms",
        )
        second_capture_inventory = _require_mapping(
            captures[1].get("source_atom_inventory"),
            f"{label}.captures[1].source_atom_inventory",
        )
        second_atoms, _ = _validate_atoms(
            second_capture_inventory.get("atoms"),
            f"{label}.captures[1].source_atom_inventory.atoms",
        )
        accounting_matches_first_capture = atoms == first_atoms
        atom_inventories_equal = first_atoms == second_atoms

        contract = _outcome_contract_summary(
            fixture["outcome_contract"],
            f"{label}.outcome_contract",
        )
        if contract["fixture"] != fixture["fixture"]:
            raise LedgerFormatError(
                f"{label}: fixture name does not match its outcome contract"
            )
        source_record = _require_mapping(fixture["source"], f"{label}.source")
        replay = _require_mapping(
            fixture["deterministic_replay"],
            f"{label}.deterministic_replay",
        )
        context_records = _compact_observations(
            accounting["contextual_observations"],
            f"{label}.source_atom_accounting.contextual_observations",
        )
        corroborating_records = _compact_observations(
            accounting["corroborating_observations"],
            f"{label}.source_atom_accounting.corroborating_observations",
        )

        total_atoms += len(atoms)
        total_unresolved += atom_summary["unresolved_count"]
        output_fixtures.append(
            {
                "fixture": fixture["fixture"],
                "candidate_purpose": fixture.get("candidate_purpose"),
                "source": source_record,
                "status": fixture["status"],
                "visual_region_status": fixture.get("visual_region_status"),
                "outcome_contract": contract,
                "outcome_mapping_status": fixture["outcome_mapping_status"],
                "source_atom_accounting": {
                    "status": accounting["status"],
                    **atom_summary,
                    "total_observation_count": accounting.get(
                        "total_observation_count"
                    ),
                    "classified_observation_count": accounting.get(
                        "classified_observation_count"
                    ),
                    "unclassified_observation_count": accounting.get(
                        "unclassified_observation_count"
                    ),
                    "structural_observation_counts": accounting[
                        "structural_observation_counts"
                    ],
                    "contextual_observation_count": len(context_records),
                    "contextual_observations": context_records,
                    "corroborating_observation_count": len(corroborating_records),
                    "corroborating_observations": corroborating_records,
                    "atoms": atoms,
                },
                "deterministic_replay": {
                    "passed": replay.get("passed"),
                    "first_replay_sha256": replay.get("first_replay_sha256"),
                    "second_replay_sha256": replay.get("second_replay_sha256"),
                    "accounting_matches_first_capture": accounting_matches_first_capture,
                    "capture_atom_inventories_equal": atom_inventories_equal,
                    "capture_replay_hashes_equal": (
                        len(replay_hashes) == 2 and replay_hashes[0] == replay_hashes[1]
                    ),
                },
                "captures": capture_summaries,
                "error": fixture.get("error"),
            }
        )

    return {
        "diagnostic_extract_schema_version": _EXTRACT_SCHEMA_VERSION,
        "source_ledger": {
            "file_name": input_path.name,
            "ledger_version": source["ledger_version"],
            "qualification": source["qualification"],
            "fixture_scope": source["fixture_scope"],
            "outcome_contract_path": source["outcome_contract_path"],
            "outcome_contract_schema_version": source[
                "outcome_contract_schema_version"
            ],
            "outcome_mapping_status": source["outcome_mapping_status"],
            "capture_profile": source["capture_profile"],
            "capture_p2_status": source["capture_p2_status"],
            "source_atom_accounting_status": source[
                "source_atom_accounting_status"
            ],
            "status": source["status"],
            "qualified_fixture_count": source.get("qualified_fixture_count"),
            "failed_fixture_count": source.get("failed_fixture_count"),
            "outcome_mapped_fixture_count": source.get(
                "outcome_mapped_fixture_count"
            ),
            "corpus_nested_locator_counts": source.get(
                "corpus_nested_locator_counts", {}
            ),
            "source_atom_count": source.get("source_atom_count"),
            "unresolved_source_atom_count": source.get(
                "unresolved_source_atom_count"
            ),
            "recomputed_atom_count": total_atoms,
            "recomputed_unresolved_atom_count": total_unresolved,
            "failures": source["failures"],
        },
        "fixtures": output_fixtures,
        "omitted_from_extract": [
            "full duplicate capture payloads (runtime, raw page/document facets, coverage, and repeated locators)",
            "local archive paths",
            "duplicate capture-level source_atom_inventory copies (second capture is checked for atom equality)",
            "the original source ledger and capture archives are not modified",
        ],
    }


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Extract M1-A fixture outcomes, source atoms, exact P2 locators, "
            "and replay summaries from the large qualification ledger."
        )
    )
    parser.add_argument(
        "ledger",
        type=Path,
        help="path to the original source-atom-ledger.json",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help=(
            "diagnostic JSON output path "
            "(default: <ledger-name>.diagnostic.json beside the input)"
        ),
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    input_path: Path = args.ledger
    output_path: Path = args.output or input_path.with_name(
        f"{input_path.stem}.diagnostic.json"
    )
    if not input_path.is_file():
        print(f"error: ledger file does not exist: {input_path}", file=sys.stderr)
        return 2
    if input_path.resolve() == output_path.resolve():
        print("error: output path must not overwrite the original ledger", file=sys.stderr)
        return 2

    try:
        with input_path.open("r", encoding="utf-8") as handle:
            ledger = json.load(handle)
        diagnostic = build_diagnostic_extract(ledger, input_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(diagnostic, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    except (OSError, json.JSONDecodeError, LedgerFormatError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    output_size = output_path.stat().st_size
    print(f"Diagnostic extract written: {output_path}")
    print(f"Size: {output_size:,} bytes")
    print(f"Fixtures: {len(diagnostic['fixtures'])}")
    print(f"Source atoms: {diagnostic['source_ledger']['recomputed_atom_count']:,}")
    print(
        "Unresolved atoms: "
        f"{diagnostic['source_ledger']['recomputed_unresolved_atom_count']:,}"
    )
    print("Original ledger was not modified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
