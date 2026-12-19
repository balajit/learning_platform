<!-- GENERATED NAVIGATION METADATA: this entry point is not source design content. -->
# G02 entry point

[Master index](../README.md)

Existing §8.3 design status: **Specified**. The unchanged status-matrix block is linked below.

## Reading manifest (generated navigation metadata)

<!-- GENERATED NAVIGATION METADATA: this manifest is an index, not source design content. -->
## Reading manifest (generated navigation metadata)

- **Gap:** G02; existing §8.3 status: **Specified**.
- **Primary source section:** [§G02 — G02 — Evidence correlation and lexical fidelity (P0, X)](G02-evidence-correlation-and-lexical-fidelity.md#src-b0008) (source lines 83–89).
- **Required shared reading from the explicit §4 cross-gap contract:**
  - [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006)
  - [§5.1 — 5.1 Family policy and adaptive calibration design](../shared/01-family-policy-and-thresholds.md#src-b0026) (the source states §§5.1–5.3 govern empirical decisions).
- **Explicit source mentions (not automatically dependencies):**
- [§3 — 3. Existing architecture and capability mapping](../00-shared-context.md#src-b0005) (source lines 36–64).
- [§G14 — G14 — Multimodal fusion (excluded)](G14-multimodal-fusion-excluded.md#src-b0021) (source lines 249–251).
- [§6 — 6. Updated architecture — existing components, native PDF only](../shared/06-integration-contracts.md#src-b0070) (source lines 1186–1221).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Title-based associations (not dependency claims):**
- None identified in the current source snapshot.
- **Explicit cross-gap relationships:**
- **non-directional cross-gap contract** with G01, G03, G04, G05, G06, G07, G08, G09, G10, G11, G12, G13, G14, G15, G16 — [§4 — 4. Gap register and implementation contracts](../00-shared-context.md#src-b0006). Source §4 states the shared role allocation; this is not converted into directional edges.
- **roadmap grouping; not a directional dependency** with G16, G01, G03, G04, G05, G06, G07, G11, G08, G09, G10, G12, G15 — [§7.1 — 7.1 Engineering implementation order within Steps 1–4](../status/01-implementation-sequence-and-readiness.md#src-b0122). §7.1 groups work packages by approved step; the source does not define every grouping as a dependency edge.
- **Existing acceptance/test sections:**
- [§G02 — G02 — Evidence correlation and lexical fidelity (P0, X)](G02-evidence-correlation-and-lexical-fidelity.md#src-b0008) (source lines 83–89).
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- **Existing adversarial/review sections:**
- [§5.3 — 5.3 Adversarial code findings and mandatory migration](../shared/01-family-policy-and-thresholds.md#src-b0032) (source lines 446–466).
- [§5.10 — 5.10 External notation artifact boundary — adversarial contract correction](G15-part-01-external-artifact-boundary.md#src-b0064) (source lines 971–1133).
- **Existing status and qualification gates:**
- [§8.3 — 8.3 Per-gap design completeness matrix](../status/01-implementation-sequence-and-readiness.md#src-b0127) (source lines 3010–3034).
- [§8.4 — 8.4 Implementation-readiness decision](../status/01-implementation-sequence-and-readiness.md#src-b0128) (source lines 3035–3038).
- **Source code references extracted from the listed source blocks:**
  - None found.
  - Tests: `tests/qualification`

## Dedicated parts and shared references

- No additional gap-specific part file.

Shared/status documents referenced by this manifest:

- [00-shared-context.md](../00-shared-context.md)
- [shared/01-family-policy-and-thresholds.md](../shared/01-family-policy-and-thresholds.md)
- [shared/06-integration-contracts.md](../shared/06-integration-contracts.md)
- [status/01-implementation-sequence-and-readiness.md](../status/01-implementation-sequence-and-readiness.md)

## Original source blocks

<a id="src-b0008"></a>
<!-- SOURCE_BLOCK_START id="B0008" sha256="47aa04ecb410a20bd729c9fdc2e2c15269541b7e2a29c370d1ca7e2f6d624e77" -->
### G02 — Evidence correlation and lexical fidelity (P0, X)
**Cause:** independent RAWDICT/trace observations are correct; index-based joins, NFKC, null stripping and Unicode replacement would erase evidence. Glyph ID is font-local, not Unicode.

**Change:** extend `build_page_spatial_map`, `SpatialObservation`, `NotationLexicalAlternative`, `_lexical_alternatives`; proposed `ObservationCorrespondence`, `correlate_glyph_observations`, `derive_lexical_alternatives`. Candidate many-to-many matches based on font resource, origin, bounds, paint order and mapping evidence. Preserve raw codepoint, raw source range, normalized candidate and transformation rule/version. Keep ligatures as one-to-many mappings; null/PUA/control characters become unresolved or explicitly nonsemantic candidates, not deleted source. Confusable substitutions remain alternatives. Never merge two overprinted glyphs solely because positions match.

**Acceptance:** shuffled trace order, ligatures, missing mappings, duplicated paints, Greek/Cyrillic lookalikes, mathematical alphanumeric variants; no invented Unicode, stable IDs and reversible provenance.

<!-- SOURCE_BLOCK_END id="B0008" -->

<a id="src-b0009"></a>
<!-- SOURCE_BLOCK_START id="B0009" sha256="bb4a235e6d80f97f00bace1bf0e30e8da285c5cdec62493fe157d8764945c991" -->
#### G02.1 Exact RAWDICT/texttrace correspondence contract

The two P2 streams remain independent source evidence. The RAWDICT `text_character` is the only lexical source for the existing notation tokenizer; `text_trace_character` is supporting glyph/geometry evidence. Correspondence never merges their P2 identities, changes RAWDICT text, or turns a font-local glyph ID into Unicode.

**Record and location:** define frozen `ObservationCorrespondence` in `specialists/notation_evidence.py`, attach the sorted tuple to the existing `NotationRelationshipGraph`, and include it in the graph identity. Define a frozen `ObservationCorrespondenceAlternative` in `notation_evidence.py` with `alternative_id`, nonempty sorted `rawdict_observation_ids`, nonempty sorted `trace_observation_ids`, ordered unique `match_basis` (subset of `exact_font_name`, `exact_origin`, `exact_text_sequence`, `exact_bounds_union`, `same_coordinate_space`) and `rule_version`. Define `ObservationCorrespondence` as one connected component of competing alternatives with fields `correspondence_id`, `archive_id`, `source_index_sha256`, `page_number`, sorted union `rawdict_observation_ids`, sorted union `trace_observation_ids`, sorted `alternatives`, `cardinality` (`one_to_one`, `one_to_many`, `many_to_one`, `many_to_many`), `disposition` (`unique_exact_candidate`, `ambiguous`), `reason_codes` and `rule_version`. Every alternative has at least one RAWDICT ID and one trace ID. A component has disposition `unique_exact_candidate` only when it contains exactly one alternative; more than one alternative is `ambiguous`. Unmatched observations are not correspondence records. Every member ID must resolve to the exact corresponding observation in the same page/map; each correspondence is derived evidence, not a P2 identity.

**Deterministic candidate construction in the existing relationship-graph builder:**

1. Build a lookup from each RAWDICT `text_character` to its parent `text_span` observation by exact `source_address_id`. Read the raw font name only from that exact parent span's `attributes["style"]["font"]` value; read the trace font name from `text_trace_character.attributes["font"]`. A missing/non-string/empty value means `font_match=unavailable`; do not fuzzy-match subset names.
2. Index trace characters by exact `(page_number, coordinate_space, trace_font_name, origin, text)`. Use only finite exact tuple equality for origin and exact string equality for font/text. Trace `source_order=(trace_index,char_index)` is used only to enumerate contiguous runs within one trace span; it is never compared with RAWDICT `source_order`.
3. Emit a one-to-one candidate only when page and coordinate space are identical, font names are exactly equal, origins are exactly equal and RAWDICT `text` exactly equals the trace character's `text`. Bounds are retained and compared as evidence; they do not replace the exact origin/text/font predicates.
4. For a RAWDICT character whose `text` contains multiple Unicode codepoints, enumerate contiguous trace-character runs within one `trace_index`; emit a one-to-many alternative only when the concatenated trace text exactly equals RAWDICT text, the first trace origin exactly equals the RAWDICT origin, font and coordinate space match exactly, and the union of trace bounds exactly equals the RAWDICT bounds. Stop extending a run as soon as concatenated codepoint length exceeds the target text length; empty trace-character text is ineligible. The inverse many-to-one case is allowed only for contiguous RAWDICT characters in the same exact source span whose concatenated text and bounds union exactly equal one trace character's text and bounds; stop at the same length bound. No run may cross a page, trace span, RAWDICT span, owner boundary or coordinate space.
5. Do not use glyph ID as a cross-stream join key: it is font-local and the current capture does not bind it to an embedded font binary/CMap. Do not use paint sequence as a cross-stream join key: RAWDICT characters have no corresponding captured paint-sequence field. Do not use nearest position, index order, approximate origin, bbox tolerance, NFKC or confusable substitution to manufacture a match.
6. Construct the bipartite candidate graph without selecting a maximum matching. If a RAWDICT or trace observation participates in more than one alternative, retain every alternative in the same connected correspondence component and mark that component `ambiguous`. The component stores the exact alternatives, not just endpoint sets; do not imply a complete bipartite relation and never select a maximum matching. A unique one-to-one or one-to-many alternative is still a `unique_exact_candidate`, not a source merge or a semantic decision. If no exact group exists, add the observation IDs to graph-level `unmatched_rawdict_observation_ids` or `unmatched_trace_observation_ids`; keep both original streams. These sorted tuples are exact complements of the correspondence groups on their respective sides.
7. Treat each exact one-to-one/run match as one ObservationCorrespondenceAlternative. Connect two alternatives when they share at least one RAWDICT ID or at least one trace ID; compute deterministic connected components over that incidence graph. Each component becomes one ObservationCorrespondence; its disposition is unique_exact_candidate for exactly one alternative and ambiguous for two or more. Derive alternative_id as SHA-256 over archive/index/page, ordered RAWDICT IDs, ordered trace IDs, exact match_basis fields and rule version. Derive correspondence_id as SHA-256 over archive/index/page, sorted alternative IDs, sorted union observation IDs and rule version. Sort all IDs before digesting; never depend on dictionary iteration order.

**Boundedness and atomic graph publication:** correspondence comparisons and groups consume the existing shared graph budgets: `max_geometry_comparisons=1_000_000` and `max_candidate_edges=100_000` (the same counters used by neutral relationship-pair generation). Do not create separate correspondence budgets or double the page allowance. Count each attempted correspondence/run comparison before evaluation and each emitted ObservationCorrespondenceAlternative before allocation against the shared comparison/edge budgets; also count each connected component before allocation. If either shared limit is exhausted, raise the typed `NotationEnumerationLimitError` carrying the complete `NotationEnumerationReport`; publish no partial `NotationRelationshipGraph`, correspondence tuple or unmatched-ID accounting. The vertical-slice adapter converts only this expected resource-limit error to a partial result with no graph/candidate/resolution/artifact and leaves B unchanged. Programming errors and integrity failures still propagate as failed results; they are not reclassified as resource exhaustion.

**Consumption:** `build_notation_candidate_set` continues to tokenize the exact RAWDICT `text` and preserve its current source ranges. It may attach sorted correspondence IDs as supporting provenance to a token, but must not replace text or add a lexical alternative solely because trace Unicode differs. Resolver measurements may read font/size/glyph attributes only through the exact trace observation IDs in the correspondence record. An ambiguous/unmatched correspondence contributes no trace-derived lexical or font prior. If no correspondence is available, the existing RAWDICT-only path remains valid.

**Examples and adversarial cases:**
- RAWDICT `"x"` and one trace `"x"`, exact font/origin/space: one candidate pair.
- RAWDICT `"fi"` and contiguous trace `"f","i"`, exact concatenated text, first origin and bounds union: one-to-many candidate; RAWDICT remains the lexical token.
- Two trace paints of the same `"x"` at the same origin/font: both pairs survive and the correspondence is ambiguous; do not choose the later/nearest one.
- RAWDICT `"0"` and trace `"O"`: no correspondence and no automatic confusable substitution.
- RAWDICT private-use codepoint with trace glyph ID but no exact Unicode match: unmatched; glyph ID remains trace-only.
- Shuffled trace collection order: identical correspondence IDs and disposition after sorting by exact trace locator, not a false index join.

<!-- SOURCE_BLOCK_END id="B0009" -->
