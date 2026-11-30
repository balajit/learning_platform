# Table Source Ownership and Disposition Contract

## Authoritative inventory

Before segmentation mutates layout blocks, each captured native text line receives a stable source identity:

```text
<document>/page/<page>/line/<native-block>.<native-line>@<extraction-id>
```

Provider-only compatibility capture uses the deterministic native-position form `page:<page>/line/<native-block>.<native-line>`. The identity is retained on `Line.source_reference`, recorded in `PageLayout.source_line_inventory`, and preserved when inferred-grid splitting creates derived line fragments.

## Ownership states

Each source identity must reach exactly one terminal representation:

| Representation | Meaning |
|---|---|
| `canonical_table` | Source evidence is represented by an accepted canonical table cell. |
| `ordinary_flow` | The source line was not safely admitted to a table and remains document flow. |
| `unresolved` | Reconstruction or ownership was ambiguous and is explicitly non-success. |
| `unsupported` | The source structure is outside the qualified table scope. |
| `extraction_failure` | Capture or extraction failed with a typed failure. |

The same source identity may not receive two terminal assignments. A source identity absent from the authoritative inventory is a foreign assignment and is invalid.

## Matrixed recovery contract

Inferred-grid recovery does not use geometry as ownership proof. A candidate line must have stable source identity, no competing table owner, no prior admission, compatible table and row-band geometry, and distinct same-band source-line evidence. A single external line is ambiguous and remains ordinary flow.

Cached cell strings are not source evidence. In captured production paths, cached text without source-line evidence produces an explicit unresolved diagnostic and does not become successful canonical table content.

## Validation boundary

`inventory_from_document_extraction()` establishes the complete captured evidence universe. `_production_document_flow()` derives final assignments from emitted node provenance without collapsing duplicate owners. `validate_document_flow()` is the terminal exactly-once gate and is consumed by `verify_completeness()` before certification.

Archive reload must preserve the inventory IDs and assignment identity. Any missing, duplicated, foreign, or changed identity is non-certified.

## Owner-provided development decision

No legacy inferred-grid recovery behavior is required during development. The old geometry-only fallback is intentionally not a supported ownership contract. This decision is recorded here so future reviewers do not mistake the removed fallback for an accidental regression.
