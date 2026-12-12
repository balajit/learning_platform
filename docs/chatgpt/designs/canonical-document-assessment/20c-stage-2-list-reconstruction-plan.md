# P4 Stage 2 — List Reconstruction Specialist Plan

## Status

Approved P4 Stage 2 scope. Implementation has started; the record below distinguishes implemented code and authored tests from work still awaiting Luna execution and integration review.

| Field | Value |
|---|---|
| Repository | `balajit/learning_platform` |
| Branch baseline | `feat/dev_canonical_model_impl_p4` |
| Baseline commit | `f87f036a4fa2577ab0a5ca5f66175d008608c327` (P1/P2 layout-list capture and Stage 1 v1.1 deferral; Luna reported stage-local tests passing) |
| Dependency | Stage 1 `text_flow` v1.1 (list-metadata deferral amendment; stage-local tests reported passing by Luna at `f87f036`) |
| Specialist | `list_reconstruction` v1.0 (implementation started) |
| CI policy | No per-stage CI gate; final CI qualification is performed once at the end of P4. Stage-local behavioral tests remain required. |

## 1. Repository facts

The current canonical model already declares:

- `ElementType.LIST` and `ElementType.LIST_ITEM`.
- `ListPayload(style, start)` and `ListItemPayload(marker)`.
- A list may contain list-item children.
- A list item may contain block/inline children, including an existing paragraph.

P1 profile version 2 now captures PyMuPDF `Document.to_chunks()` list metadata in the document-scoped `layout_lists` facet. P2 indexes and reverse-resolves that collection. The metadata includes layout-derived list groups/items with text, page and bbox; it is evidence, not proof of native/tagged list semantics. Provider chunk IDs are positional trace only and are never used as identity.

Stage 1 v1.1 consumes P2-resolved provider list metadata and reserves spans mapped by item page/bbox (with exact same-page text matching as a fallback). When PyMuPDF reports a list type but item metadata is malformed/unmappable, it defers the affected chunk page rather than creating paragraph candidates. Those spans receive an unresolved handoff disposition, are not consumed as ordinary flow, and are not emitted as paragraph candidates. Luna reported the Stage 1 v1.1 list-deferral, capture and P2 source-index tests passing against `f87f036a4fa2577ab0a5ca5f66175d008608c327`; exact v1.1 command lines and environment details were not retained. The Stage 1 handoff is therefore available for Stage 2 implementation.  The existing `CanonicalDocumentBuilder` supports adding roots/children and marking source inventory entries consumed. The primary direct projection can use those existing operations; it does not require root-to-child reparenting. A narrow reparent operation is a separate, conditional requirement only if the metadata-absent fallback is later implemented.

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

**Primary path — P1 metadata is present and reconciles to original RAWDICT spans.** Create the list structure directly; do not create an intermediate paragraph and do not wrap a Stage 1 paragraph:

```text
LIST (new derived ID)
  LIST_ITEM (new derived ID)
    TEXT_SEGMENT (new derived ID from original text-span source ID)
```

For wrapped/multi-line item content, the `LIST_ITEM` owns the necessary content children directly. A paragraph child may be used only when it is an independently justified content structure inside the item; the item itself must begin as `LIST_ITEM`, not as a paragraph later reclassified. New list/list-item/content projection IDs are deterministic and derived from the original marker/item source identities and, where splitting is necessary, exact source character ranges. Original source IDs and archived text remain unchanged.

**Conditional fallback — P1 list metadata is absent or unusable.** A paragraph-to-list reclassification may be considered only when later independent evidence supports a list interpretation and the exact source marker/item boundaries can be established. It is not a default transformation or a required step for every list. If the source cannot be mapped reliably, preserve the source as unresolved/ordinary flow and do not force a list.

For multiple items, the list container ID derives from the ordered set of original item/marker source identities; each item ID derives from its own source identities plus a stable role/version discriminator. Never derive identity from provider chunk position, mutable root index or display page label.

The specialist must not construct a second CanonicalDocument. It operates on the single B working document and reconciles directly against sealed A and the P2 source index.

## 4. Source ownership and marker treatment

- The terminal source unit is the captured text span, consistent with the Stage 1/P4 accounting model. PyMuPDF list item metadata is a document-scoped P1/P2 evidence collection, not a replacement source identity.
- Every source span admitted to the Stage 2 list-candidate scope receives exactly one Stage 2 disposition. Ordinary flow spans remain Stage 1-owned and must not receive a duplicate Stage 2 terminal disposition.
- For the conditional metadata-absent fallback, any reclassification of an existing Stage 1 paragraph must be recorded as a cross-specialist transformation of the existing canonical node; it must not mint a replacement source identity or duplicate source accounting.
- Map each provider list item using its page, bbox and item text to the original P1 RAWDICT spans. Require a deterministic, auditable mapping; use P2 to resolve the `layout_lists` collection and the original span observations. Do not use provider chunk IDs or chunk array positions as identity.
- Marker text and item text must remain recoverable from original archived spans.
- A marker in its own source span retains that source span identity.
- A marker embedded in a text span is identified by an exact source character range. Do not edit the archived text or mint a replacement source identity.
- Any split canonical projections receive derived element IDs from the original source span ID plus exact ranges; transformation lineage must point back to the original span and account for the complete source range.
- Do not duplicate a marker as ordinary paragraph text and list marker content without an explicit projection/ownership rule. A semantic marker field may project a source substring, but it must not silently create a second independently owned source unit.

If the archive does not provide enough evidence to establish a marker boundary/range, preserve the original span as unresolved/ordinary flow and do not split it. If P1 layout metadata positively identifies a list item but its text/bbox cannot be reconciled to original spans, do not send those spans through paragraph composition; retain an explicit unresolved disposition for specialist adjudication.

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

**Primary direct path:** use the existing `add_root` and `add_child` operations to create a new `LIST`, its `LIST_ITEM` children, and the item content children directly. No reparent/wrap API is required for this path. Do not add a builder abstraction merely to support the old paragraph-wrapping design.

**Conditional fallback only:** if a later implementation supports metadata-absent paragraph-to-list reclassification, introduce a narrow atomic reparent operation at that time. It must:

- verify every target exists exactly once and is currently at the expected parent/root;
- reject cycles, duplicate membership, cross-page/foreign nodes and already-owned targets;
- update parent/child links and root membership atomically in B;
- preserve existing target element IDs, payloads, source addresses, source text and sequence metadata;
- preserve intended root order and update reading-order root references consistently;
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
3. Stage 1 v1.1 list-span deferral tests were reported passing by Luna at `f87f036a4fa2577ab0a5ca5f66175d008608c327`; Stage 2 consumes that handoff and verifies the unresolved/pending source-span state again at runtime.
4. Use existing builder `add_root` / `add_child` operations for direct `LIST` / `LIST_ITEM` insertion. Add a narrow reparent operation only if the conditional metadata-absent fallback is approved and implemented.
5. Project qualified list/list-item nodes into the single B document, deriving new IDs from original source identities and preserving any retained pre-existing canonical identities.
6. Add archive-backed end-to-end tests, reconciliation and round-trip coverage.
7. Have Luna execute the stage-local suite; review the exact commit and results.
8. Integrate the specialist into the P4 orchestration path. Do not start Stage 3 until Stage 2's stage-local behavioral gate and integration review are complete.

## 11. Explicit exclusions

No footnote detection/association, table reconstruction, global section hierarchy, cross-page list continuation, OCR, or semantic interpretation of list content. Those belong to later specializations or P5.


## 12. P4 – Stage 2 implementation record (initial slice)

**Implementation files authored:**

- `src/learning_platform/pipeline/v1/specialists/list_reconstruction.py`
- `tests/unit/pipeline/v1/specialists/test_list_reconstruction.py`

**Implemented behavior:**

1. `ListReconstructionSpecialist` probes P2 for the document-scoped `layout_lists` facet and page text-span evidence.
2. Execution requires the Stage 1 `text_flow` v1.1 result. It verifies the sealed archive, P2 index, mapping report, sealed A and Stage 1 deferred-source handoff.
3. Every Stage 1 deferred text span is resolved again through P2 and must still be pending in B's page inventory and absent from Stage 1 canonical output.
4. Each provider item is reconciled page-locally using its physical page, bbox and whitespace-normalized exact source text. Ambiguous, overlapping, malformed, unsupported or unmappable candidates are not projected.
5. The supported marker families in this initial slice are clear bullet glyphs and consecutive decimal numbering. Unsupported alpha/Roman/checkbox and other leading punctuation/symbol/private-use markers, mixed marker families, decimal sequence gaps, and groups without a supported leading marker remain unresolved. Groups with explicit nesting metadata or materially different item left edges (greater than 2 points) are not flattened.
6. The specialist creates `LIST` → `LIST_ITEM` → `TEXT_SEGMENT` directly in the same B document. It does not create paragraphs and wrap/reparent them. Marker payload is a semantic projection of source text; original text segments retain exact captured span text and the original source-span identities.
7. New list and list-item IDs derive deterministically from the original ordered source-span identities and a role/version discriminator. Text-segment IDs derive from the original span identity. No provider chunk ID, mutable root index or display page label is used as identity.
8. Each deferred span receives exactly one Stage 2 disposition: represented, excluded-empty, or unresolved. Only represented/empty spans are consumed in B; unresolved spans remain pending.
9. P3 claims cover list grouping, item membership and supported marker interpretation. Evidence is bound to the P2 layout-list facet collection and original RAWDICT span observations, with correlation groups distinguishing provider layout analysis from same-page source observations.
10. The specialist reconciles page-root source order after inserting list roots, preserves sealed A, validates B and returns an archive-bound claim evidence index.

**Not implemented in this initial slice:** metadata-absent paragraph reclassification, source-span splitting, nested-list reconstruction, cross-page continuation, footnotes, and a new generic builder operation. The current direct path uses existing `add_root` / `add_child` / `mark_source_consumed` operations.

**Behavioral tests authored, not yet executed:** the new test module includes archive-backed generated-PDF workflows for decimal and wrapped multi-line list items, a separate-marker-span reconciliation test, conservative marker/sequence and unsupported-glyph tests, a nested/indentation abstention test, an unmappable-metadata abstention test, deterministic repeat projection, source accounting, A immutability, P3 evidence binding, and B serialization/reload. ChatGPT has not executed these tests. Luna must run the stage-local suite against the exact implementation commit and report the commands/results.

**Qualification gap:** no independently adjudicated real-PDF list page has yet been identified in the current fixture inventory. The generated PDF is controlled synthetic evidence only; it does not establish broad PDF list behavior. Add a source-adjudicated real-PDF list fixture and expected canonical outcome before claiming full Stage 2 behavioral qualification. This is an explicit outstanding acceptance item, not a reason to add PDF-specific heuristics.

**Integration status:** the specialist exposes a registry registration function, but no P4 orchestration call site currently exists in the repository. Integration review must confirm the caller passes the Stage 1 result and the same B document, then run the complete page workflow. The specialist is not yet declared globally enabled or P4-complete.


## 13. P4 – Stage 2 source ownership, ordering and text reconstruction decisions

### Marker/text ownership

The LIST_ITEM owns the semantic marker. A marker-only source span remains in the list item's source provenance and `metadata.marker_source_ranges`, but is not emitted as a TEXT_SEGMENT. When a marker is embedded in a captured span, the marker occupies an exact half-open source character range and the content segment occupies the complementary suffix range. The content segment identity is derived from the original source stable ID and exact range. Original `SourceAddress.stable_id` and archived text are never changed. If the marker cannot be located exactly in one of the mapped source spans, the candidate is not projected.

Ranges are measured in Python Unicode code points against the exact archived `CapturedTextSpan.text`; they are not byte offsets, normalized-text offsets, or display-string offsets. A split must account for the complete source string without gaps or overlaps.

### Source-order and interleaving validation

Before a provider group is accepted, every item must map to unique spans in strictly increasing native source order. Provider item order must agree with source order. The union of mapped item spans must be contiguous across non-empty captured text spans: an unrelated non-empty span between the first and last candidate positions invalidates the group. Overlapping or reordered groups remain unresolved. This is a physical RAWDICT source-order check, not a claim about human reading order or multi-column reading sequence.

### Source-faithful span joining

Same-native-line spans are concatenated exactly, with no inserted separator. A native line boundary contributes a line break; a native block boundary contributes a paragraph break. Provider matching may normalize existing whitespace after this reconstruction, but it must not invent spaces between spans. Cross-block boundaries remain explicit in reconstructed text. Any later geometric inference of missing spaces is a separate specialist decision and is not part of list reconstruction.

### Independently adjudicated real-PDF fixture

Synthetic PDFs remain necessary for isolated boundary cases but are not acceptance evidence for general PDF behavior. Stage 2 qualification requires at least one real, repository-owned PDF page whose list boundaries, item order, marker text, and source ranges are adjudicated from the rendered page independently of PyMuPDF `layout_lists`. The adjudication record must include the PDF path and checksum, physical page number, rendered-page review, expected list/item structure, marker ownership/ranges, and source-span lineage assertions.

The existing fixture inventory includes real candidates such as `tests/unit/fixtures/pdfs/n_worksheet.pdf`, `tests/unit/fixtures/pdfs/ap_p0075.pdf`, and `tests/unit/fixtures/pdfs/t_kinematics.pdf`. The fixture README does not identify an adjudicated list page. This implementation review did not have access to rendered binary PDF pages, so it does not invent an expected structure or label a candidate adjudicated. Real-PDF acceptance remains an explicit qualification blocker until a reviewer inspects a rendered candidate and records the expected outcome. Inspect existing candidates before adding another fixture; do not create PDF-specific heuristics or duplicate source material.

### Behavioral evidence added

The Stage 2 unit tests cover same-line concatenation without fabricated spaces, native line-boundary preservation, embedded-marker projection, separate marker-only span ownership, ordered contiguous group acceptance, and interleaving rejection. The archive-backed Stage 2 test asserts content-only text segments and marker source-range metadata. The real-PDF adjudication requirement remains outstanding and is not waived by these synthetic tests.
