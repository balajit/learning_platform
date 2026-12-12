# P4 Stage 2 — List Reconstruction Specialist Plan

## Status

Approved implementation scope for the next P4 specialist. This document is a design/implementation boundary, not a claim that the specialist exists or is integrated.

| Field | Value |
|---|---|
| Repository | `balajit/learning_platform` |
| Branch baseline | `feat/dev_canonical_model_impl_p4` |
| Baseline commit | `a9322c05838bdf3671865c2172eff887025f443a` (Stage 1 qualification record) |
| Dependency | Stage 1 `text_flow` v1.0 |
| Specialist | `list_reconstruction` v1.0 (proposed identifier) |
| CI policy | No per-stage CI gate; final CI qualification is performed once at the end of P4. Stage-local behavioral tests remain required. |

## 1. Repository facts

The current canonical model already declares:

- `ElementType.LIST` and `ElementType.LIST_ITEM`.
- `ListPayload(style, start)` and `ListItemPayload(marker)`.
- A list may contain list-item children.
- A list item may contain block/inline children, including an existing paragraph.

Stage 1 creates paragraph-candidate roots and text-segment children. The existing `CanonicalDocumentBuilder` supports adding roots/children and marking source inventory entries consumed, but it does not currently provide a safe root-to-child reparent/wrap operation. The Stage 2 implementation must add only the minimal graph operation required for this transformation.

## 2. Non-negotiable identity invariant

**Source identity is immutable. Creating a new structure creates a new identity derived from the original source identity; it never edits or replaces the original source identity.**

Distinguish these identity layers:

1. **Source observation identity:** `SourceAddress.stable_id` in the P1 archive, resolved by P2. This is immutable and is never regenerated, rewritten, or repurposed by Stage 2.
2. **Existing canonical identity:** Stage 1 paragraph and text-segment element IDs. If those elements are retained, their IDs remain unchanged.
3. **Derived structural identity:** New list and list-item element IDs are deterministic IDs derived from the ordered source identities that justify each structure (marker source IDs and item-content source IDs, plus a stable discriminator for role/version). They are not source IDs.
4. **Split projection identity:** If an existing source span must be represented by multiple canonical segments, each child element gets a deterministic derived ID based on the original source-span ID and its exact source character range. The original source-span ID and archived text remain unchanged. Ranges must be exact, ordered, non-overlapping and gap-free unless an explicit non-text disposition explains otherwise.

A graph reparent operation may change `parent_id`, `child_ids`, and root membership to express containment. That is a structural relationship change, not an identity change. It must not alter `SourceAddress.stable_id`, the archive, P2 index keys, existing retained element IDs, or source text.

Never use mutable list position, current root index, worker completion order, or display page label as the sole identity input. Determinism must survive worker scheduling and page-label changes.

## 3. Target transformation

For a list item whose paragraph is already established by Stage 1, preserve the existing paragraph and its text segments. Wrap it in newly derived list structures:

```text
LIST (new derived ID)
  LIST_ITEM (new derived ID)
    PARAGRAPH (existing Stage 1 ID)
      TEXT_SEGMENT (existing Stage 1 ID)
```

For multiple items, the list container ID derives from the ordered membership/source identity set; each item ID derives from its own marker/item source identities. Existing paragraph/segment identities remain intact unless a separately justified source-range split is required.

The specialist must not construct a second CanonicalDocument. It operates on the single B working document and reconciles directly against sealed A and the P2 source index.

## 4. Source ownership and marker treatment

- The terminal source unit is the captured text span, consistent with the Stage 1/P4 accounting model.
- Every text span receives exactly one Stage 2 disposition within the declared profile: represented as list marker/item content, retained as ordinary flow, or an explicit unresolved/unsupported/unavailable outcome.
- Marker text and item text must remain recoverable from original archived spans.
- A marker in its own source span retains that source span identity.
- A marker embedded in a text span is identified by an exact source character range. Do not edit the archived text or mint a replacement source identity.
- Any split canonical projections receive derived element IDs from the original source span ID plus exact ranges; transformation lineage must point back to the original span and account for the complete source range.
- Do not duplicate a marker as ordinary paragraph text and list marker content without an explicit projection/ownership rule. A semantic marker field may project a source substring, but it must not silently create a second independently owned source unit.

If the current archive does not provide enough evidence to establish a marker boundary/range, preserve the original span as unresolved/ordinary flow and do not split it.

## 5. Detection scope

Candidate grouping may use:

- marker shape and marker/text separation;
- indentation and alignment;
- sequence continuity and marker family;
- source order and native block/line grouping;
- repeated spacing/geometry patterns.

Start with clear bullet and decimal-numbered lists. Support alpha/Roman/checkbox markers only when the source evidence and canonical payload semantics are adequate. Support nested/irregular hierarchy only when indentation and grouping evidence establish it. No content-only shortcut may convert every leading numeral or bullet-like glyph into a list marker.

The existing legacy marker utilities are reference material only. Do not import legacy pipeline classifiers wholesale into V1; implement narrowly scoped V1 rules against archived observations and P2 resolution.

## 6. Ambiguity and alternatives

Preserve explicit competing interpretations where evidence supports more than one live hypothesis. At minimum, test and represent ambiguity for:

- numbered prose versus ordered list;
- equation/figure numbering versus list markers;
- table-like aligned rows versus list items;
- bullet-like glyphs that may be font artifacts or mathematical symbols;
- uncertain nested hierarchy;
- interrupted or inconsistent marker sequences.

Use P3 `ClaimAlternative` and alternative-set semantics when multiple interpretations are actually retained. If evidence is insufficient to identify a marker or item boundary, abstain/preserve ordinary flow rather than fabricating an alternative or forcing a list.

## 7. Minimal builder change

Add a small, explicit graph operation to `CanonicalDocumentBuilder` for wrapping/reparenting existing roots under newly created list/list-item nodes. It must:

- verify every target exists exactly once and is currently at the expected parent/root;
- reject cycles, duplicate membership, cross-page/foreign nodes and already-owned targets;
- create/add the new structural nodes with caller-supplied deterministic IDs;
- update parent/child links and root membership atomically in the B working graph;
- preserve existing target element IDs, payloads, source addresses, source text and sequence metadata;
- preserve the intended root order and update reading-order root references consistently;
- validate the resulting complete CanonicalDocument before returning.

Do not add a generic tree-rewrite framework or semantic logic to the builder. List detection and grouping remain in the specialist.

## 8. P3 claims, lineage and reconciliation

- Emit material claims for list identity, item membership, marker interpretation, sequence and nesting when those decisions materially affect B.
- Bind evidence references to P2-resolvable archive observations; use explicit correlation groups for observations that are not independent.
- Keep confidence qualitative. Ambiguous claims preserve alternatives; unsupported/unavailable evidence remains explicit.
- Every derived list/list-item/segment output has deterministic lineage to the original source observation identities.
- Reconcile every declared text-span terminal unit exactly once; reject missing, duplicate, contradictory, foreign or dangling dispositions.
- Verify sealed A remains unchanged and B validates/round-trips.

## 9. Required behavioral tests

1. Clear bullet and decimal lists.
2. Separate marker spans and markers embedded in item-text spans.
3. Exact source-range split identity, including deterministic repeatability and no gaps/overlaps.
4. Multi-line items and wrapped paragraphs.
5. Nested lists with clear indentation; ambiguous and irregular indentation.
6. Sequence resets, gaps, mixed marker families and interrupted lists.
7. Numbered prose, equation/figure labels, table rows and aligned non-list content.
8. Font-private and symbol-font glyphs; unsupported or ambiguous markers.
9. Missing geometry, incomplete P2 coverage and resolver/archive mismatch.
10. Exactly-one terminal disposition and no duplicated/lost marker or item text.
11. Existing paragraph and text-segment IDs preserved when not split; new list/list-item IDs deterministic and derived from source IDs.
12. A immutability, B graph validation, P3 evidence binding, reconciliation and serialization/reload.
13. Adjudicated real-PDF list pages plus controlled synthetic PDFs for isolated edge cases.

Luna executes the stage-local behavioral tests and records exact commit/results. The final P4 CI gate is deferred until all P4 specialists are complete, per owner direction.

## 10. Implementation sequence

1. Add list specialist contracts/probe and tests for candidate evidence without mutating B.
2. Implement conservative grouping and P3 claims/alternatives.
3. Add the minimal builder wrap/reparent operation with graph-integrity tests.
4. Project qualified list/list-item nodes into the single B document while retaining existing paragraph/segment identities.
5. Add archive-backed end-to-end tests, reconciliation and round-trip coverage.
6. Have Luna execute the stage-local suite; review the exact commit and results.
7. Integrate the specialist into the P4 orchestration path. Do not start Stage 3 until Stage 2's stage-local behavioral gate and integration review are complete.

## 11. Explicit exclusions

No footnote detection/association, table reconstruction, global section hierarchy, cross-page list continuation, OCR, or semantic interpretation of list content. Those belong to later specializations or P5.
