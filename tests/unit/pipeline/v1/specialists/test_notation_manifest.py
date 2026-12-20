"""Tests for the independent target grammar manifest."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType, SimpleNamespace

import pytest

from learning_platform.pipeline.v1.specialists.notation_earley import (
    SD05_GRAMMAR_PRODUCTIONS,
)
from learning_platform.pipeline.v1.specialists.notation_manifest import (
    BASELINE_GRAMMAR_MANIFEST,
    MANIFEST_BY_ID,
    MANIFEST_VERSION,
    PRIME_EXTENSION_MANIFEST,
    TARGET_GRAMMAR_MANIFEST,
    GrammarManifestEntry,
    validate_manifest,
)


def _runtime_declaration(
    entry: GrammarManifestEntry,
    **overrides: object,
) -> SimpleNamespace:
    fields: dict[str, object] = {
        "production_id": entry.production_id,
        "lhs": entry.lhs,
        "rhs": entry.rhs,
        "node_kind": entry.node_kind,
        "family": entry.family,
        "profile_id": entry.profile_id,
        "attributes": entry.runtime_attributes,
        "structure_kind": entry.structure_kind,
        "component_list_kind": entry.component_list_kind,
        "completeness": entry.completeness,
        "admission_disposition": entry.admission_disposition,
        "admission_condition": entry.admission_condition,
    }
    fields.update(overrides)
    return SimpleNamespace(**fields)


def test_target_manifest_has_exact_cardinality_version_and_semantic_rows() -> None:
    assert MANIFEST_VERSION == "sd05-production-manifest-1.20"
    assert len(BASELINE_GRAMMAR_MANIFEST) == 171
    assert len(PRIME_EXTENSION_MANIFEST) == 3
    assert len(TARGET_GRAMMAR_MANIFEST) == 174
    assert len(MANIFEST_BY_ID) == 174
    assert TARGET_GRAMMAR_MANIFEST[0].production_id == "sd05.content.relation.v1"
    assert BASELINE_GRAMMAR_MANIFEST[-1].production_id == (
        "sd05.expression.script_attachment.prescript_anchor_both.v1"
    )
    assert PRIME_EXTENSION_MANIFEST[-1].production_id == "notation.function.application.prime.v1"
    assert isinstance(MANIFEST_BY_ID, MappingProxyType)
    with pytest.raises(TypeError):
        MANIFEST_BY_ID["new.id"] = TARGET_GRAMMAR_MANIFEST[0]  # type: ignore[index]

    recursive_array = MANIFEST_BY_ID["sd05.array.separated_entries.recursive.v1"]
    assert recursive_array.rhs == (
        "@open_paren",
        "Expression",
        "@comma",
        "ArrayEntryTail",
        "@close_paren",
    )
    assert recursive_array.structure_kind == "array"
    assert recursive_array.admission_disposition == "CONDITIONAL_ROOT"

    script_postfix = MANIFEST_BY_ID["sd05.expression.script_attachment.postfix_list.v1"]
    assert script_postfix.source_attributes == (
        "structural_prerequisite=sd06.script_attachment; script_side=post"
    )
    assert script_postfix.structure_kind == "script_cluster"


def _read_manifest_rows(path: Path, identifier_prefix: str) -> tuple[GrammarManifestEntry, ...]:
    expected: list[GrammarManifestEntry] = []

    def plain(value: str) -> str:
        return value.replace("`", "").strip()

    def optional(value: str) -> str | None:
        value = plain(value)
        return None if value in {"", "—"} else value

    for line in path.read_text().splitlines():
        if not line.startswith(f"| {identifier_prefix}"):
            continue
        columns = [column.strip() for column in line.strip("|").split("|")]
        assert len(columns) == 10
        (
            production_id,
            lhs,
            rhs,
            kind_family,
            profile,
            attributes,
            structure,
            components,
            completeness,
            disposition,
        ) = columns
        node_kind, family = (plain(part) for part in kind_family.split(" / ", 1))
        admission_disposition, separator, condition = plain(disposition).partition(";")
        expected.append(GrammarManifestEntry(
            production_id=plain(production_id),
            lhs=plain(lhs),
            rhs=tuple(plain(symbol) for symbol in rhs.split()),
            node_kind=node_kind,
            family=family,
            profile_id=plain(profile),
            source_attributes=optional(attributes),
            structure_kind=optional(structure),
            component_list_kind=optional(components),
            completeness=plain(completeness),
            admission_disposition=admission_disposition.strip(),
            admission_condition=condition.strip() if separator else None,
        ))
    return tuple(expected)


def test_manifest_matches_immutable_baseline_and_active_prime_extension() -> None:
    repository_root = Path(__file__).resolve().parents[5]
    baseline_document = repository_root / (
        "docs/chatgpt/designs/canonical-document-assessment/"
        "31-pipeline-v1-p4-stage-4m-m2/gaps/G11-part-02-target-grammar-manifest.md"
    )
    active_document = repository_root / (
        "docs/chatgpt/designs/canonical-document-assessment/"
        "31-pipeline-v1-p4-stage-4m-m2-working/G11/01-grammar-manifest-and-admission-contract.md"
    )
    baseline = _read_manifest_rows(baseline_document, "`sd05.")
    prime_extension = _read_manifest_rows(active_document, "notation.")

    assert baseline == BASELINE_GRAMMAR_MANIFEST
    assert prime_extension == PRIME_EXTENSION_MANIFEST
    assert (*baseline, *prime_extension) == TARGET_GRAMMAR_MANIFEST


def test_manifest_matches_a_complete_projection_of_all_target_fields() -> None:
    declarations = tuple(_runtime_declaration(entry) for entry in TARGET_GRAMMAR_MANIFEST)

    result = validate_manifest(declarations)

    assert result.is_valid
    assert result.duplicate_manifest_ids == ()
    assert result.duplicate_runtime_ids == ()
    assert result.missing_ids == ()
    assert result.extra_ids == ()
    assert result.field_mismatches == ()


def test_validator_reports_duplicate_missing_and_extra_ids() -> None:
    first, second = TARGET_GRAMMAR_MANIFEST[:2]
    duplicate = _runtime_declaration(first)
    extra = _runtime_declaration(first, production_id="sd05.unexpected.v1")

    result = validate_manifest(
        (duplicate, duplicate, extra),
        (first, second),
    )

    assert result.duplicate_runtime_ids == (first.production_id,)
    assert result.missing_ids == (second.production_id,)
    assert result.extra_ids == ("sd05.unexpected.v1",)
    assert not result.is_valid


def test_validator_reports_duplicate_manifest_ids() -> None:
    entry = TARGET_GRAMMAR_MANIFEST[0]

    result = validate_manifest((_runtime_declaration(entry),), (entry, entry))

    assert result.duplicate_manifest_ids == (entry.production_id,)
    assert not result.is_valid


def test_validator_detects_reordered_rhs_symbols() -> None:
    entry = MANIFEST_BY_ID["sd05.relation.chain.left.v1"]
    reordered = tuple(reversed(entry.rhs))

    result = validate_manifest((_runtime_declaration(entry, rhs=reordered),), (entry,))

    assert [(item.field, item.expected, item.actual) for item in result.field_mismatches] == [
        ("rhs", entry.rhs, reordered)
    ]


def test_validator_detects_changed_source_attributes() -> None:
    entry = MANIFEST_BY_ID["sd05.expression.script_attachment.postfix_list.v1"]
    changed_attributes = (("structural_prerequisite", "sd06.script_attachment"),)

    result = validate_manifest(
        (_runtime_declaration(entry, attributes=changed_attributes),),
        (entry,),
    )

    assert [(item.field, item.expected, item.actual) for item in result.field_mismatches] == [
        ("attributes", entry.runtime_attributes, changed_attributes)
    ]


def test_validator_detects_changed_semantic_declarations() -> None:
    entry = MANIFEST_BY_ID["sd05.array.separated_entries.recursive.v1"]
    declaration = _runtime_declaration(
        entry,
        structure_kind="tuple",
        admission_disposition="STRUCTURAL_ROOT",
    )

    result = validate_manifest((declaration,), (entry,))

    assert [(item.field, item.expected, item.actual) for item in result.field_mismatches] == [
        ("structure_kind", "array", "tuple"),
        ("admission_disposition", "CONDITIONAL_ROOT", "STRUCTURAL_ROOT"),
    ]


def test_runtime_grammar_matches_all_manifest_source_declarations() -> None:
    result = validate_manifest(SD05_GRAMMAR_PRODUCTIONS)

    assert len(SD05_GRAMMAR_PRODUCTIONS) == len(TARGET_GRAMMAR_MANIFEST) == 174
    assert result.is_valid, result
