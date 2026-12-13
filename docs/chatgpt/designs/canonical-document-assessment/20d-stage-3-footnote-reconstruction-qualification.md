# P4 Stage 3 — Footnote Candidate Detection and Local Association

**Status:** IMPLEMENTED — PENDING STAGE-LOCAL EXECUTION  
**Branch:** feat/dev_canonical_model_impl_p4  
**Implementation baseline:** 231d7729c80b41a127e239c6574f33ba07ea6e2e  
**Canonical model schema:** 1.1  
**Specialist rule version:** 1.0

## 1. Source basis and scope

This stage implements the Stage 3 scope in 20a — P4 implementation plan, informed by:

- SD-19 §6.6 — footnotes, endnotes and citations;
- SD-20 — structural ambiguity and qualitative claim assessment;
- SD-21 — source fidelity, immutable source identity and provenance;
- SD-22 — exact source accounting and visible unresolved outcomes;
- Canonical Document Contract §§7.4–7.5 and source-evidence rules;
- the independent source descriptions and PyMuPDF exploration artifacts in docs/chatgpt/testdata.

Stage 3 is deliberately page-local. It detects marker and note-body candidates independently, creates only uniquely supported same-page associations, and leaves cross-page/document-wide resolution to P5. It does not implement citation-to-bibliography linking, generated hyperlinks, endnote document indexing, or table reconstruction.

## 2. Canonical representation

CanonicalDocument schema 1.1 adds one concrete typed relation, FootnoteAssociation. It points from:

- an existing TEXT_SEGMENT containing the marker, with the exact marker character range and original SourceAddress.stable_id; to
- an existing PARAGRAPH containing the note body, with all of that paragraph's source-span identities.

The relation also records physical page, evidence source IDs and rule version. The marker and note body remain in their original text nodes. Stage 3 does not split, copy, reparent, normalize or replace source text, and it does not mint new SourceAddress identities.

The relation is not a LINK, a source-provided reference, or a generic semantic graph edge. It is the narrowly typed footnote relation required by Stage 3. Canonical validation rejects missing targets, wrong target types, cross-page or foreign-document sources, marker-range/text mismatches, incomplete note-body source ownership, evidence/source-set mismatches and duplicate relations.

## 3. Candidate detection and association rules

### 3.1 Marker candidates

A marker candidate is source-bound to a captured text span and exact character offsets. Candidate shapes include:

- Unicode superscript digits at the end of a source text span (for example, ¹ or ²);
- plain numeric/symbol marker spans with the captured PyMuPDF TextPage superscript flag.

The captured script flag is retained as candidate evidence, not treated as proof by itself. A native flag can participate in an association only when the exact same-page label match, unique pairing, source order, note-body geometry and sentence-boundary context also support the footnote role. No geometric script-position threshold is introduced before SD-06 calibration on labelled positive and negative examples.

Supported comparison labels are decimal labels and the symbols asterisk, dagger and double dagger. Comparison-only NFKC normalization allows a superscript digit to match its ordinary printed note label; the exact source marker text remains unchanged in B and in the association.

### 3.2 Note-body candidates

A note-body candidate requires a leading decimal/symbol label and source-backed paragraph content. It is admitted through one of two conservative contexts:

1. **Page-bottom footnote context:** paragraph text is materially smaller than the page-local median and the paragraph begins in the lower page region (70–96% of the unrotated page height).
2. **Explicit note-section context:** a preceding page-local heading identifies Notes, Footnotes or Endnotes; the labelled paragraph follows it in source order and aligns with the heading's horizontal region.

The explicit section path allows an endnote body to be preserved on a later page without pretending that it can be linked to a marker on another page. Page geometry is used only when the source coordinate space is the captured unrotated PyMuPDF coordinate system and page rotation is zero. Marker, note-body and section-heading lines must also have captured horizontal left-to-right direction and writing mode 0; vertical, rotated, right-to-left or missing-direction lines remain source content and are explicitly skipped rather than geometrically guessed.

### 3.3 Conditions for a canonical same-page association

All of the following must hold:

- the normalized marker and note-body labels match exactly;
- exactly one marker and exactly one note body with that label exist on the page;
- the note body follows the marker in original source order;
- the note body is geometrically below the marker;
- marker and note-body source ownership is disjoint;
- marker typography is supported by an explicit Unicode superscript character or captured native TextPage superscript flag; the native flag is never sufficient without all other local association evidence;
- the marker follows sentence-boundary punctuation.

If any condition fails, the pair remains ambiguous or unpaired. No nearest-position fallback exists. A superscript exponent such as x² remains a candidate; if a matching 2. note body happens to exist, the missing sentence-boundary evidence keeps the pair ambiguous rather than asserting a footnote.

## 4. Ownership, accounting and evidence

- Stage 1 continues to own every captured text-span disposition. Stage 2 owns Stage 1-deferred list spans. Stage 3 does not issue a second disposition for those same source spans.
- Stage 3 derives deterministic candidate IDs from candidate kind, original source identity, exact character range/paragraph identity and rule version. Each derived candidate receives exactly one Stage 3 disposition: associated, ambiguous or unpaired.
- Established relationships are added to B through the canonical builder and validated against the existing source-backed text nodes.
- Ambiguous pairings and unpaired marker/body candidates remain in the typed page result and P3 claims. Competing interpretations are represented as alternatives with page-correlated P2 evidence. No candidate is silently discarded.
- The sealed A snapshot is checked before and after execution. B is validated after relation insertion. The claim evidence index is bound to the same archive and P2 source index.

## 5. Behavioral fixtures

The Stage 3 test module covers:

| Fixture | Expected outcome |
|---|---|
| Unique superscript marker plus matching small, page-bottom note body | One typed same-page association; exact source text/ranges survive |
| Superscript exponent plus coincidentally matching note label | Ambiguous alternatives; no canonical association |
| Two same-label markers plus one note body | Competing pair hypotheses; no canonical association |
| Rotated marker line | Direction evidence is retained; no local association is attempted |
| Marker on one page and labelled Endnotes entry on the next | Both candidates remain page-local and unpaired; no cross-page association |
| Real t_quantities.pdf superscript powers/units | No footnote relation without complete local evidence |

The positive/ambiguous/page-boundary PDFs are generated deterministically inside the test module. The checked-in source corpus has no independently adjudicated positive footnote page; this is an explicit real-PDF qualification limitation, not a claim that the source corpus contains no footnotes.

## 6. Stage-local verification

**Execution status:** Pending delegated test execution. No test, Ruff or mypy result is claimed by this implementation commit.

Run from the repository root:

~~~bash
uv run --locked pytest -q \
  tests/unit/models/v1/test_document.py \
  tests/unit/pipeline/v1/specialists/test_footnote_reconstruction.py \
  tests/unit/pipeline/v1/specialists/test_text_flow.py \
  tests/unit/pipeline/v1/specialists/test_text_flow_e2e.py \
  tests/unit/pipeline/v1/specialists/test_list_reconstruction.py \
  tests/integration/document/test_p4_stage2_real_pdf.py

uv run --locked ruff check \
  src/learning_platform/models/v1 \
  src/learning_platform/pipeline/v1/specialists \
  tests/unit/models/v1/test_document.py \
  tests/unit/pipeline/v1/specialists/test_footnote_reconstruction.py

uv run --locked mypy \
  src/learning_platform/models/v1 \
  src/learning_platform/pipeline/v1/capture/pymupdf \
  src/learning_platform/pipeline/v1/inventory \
  src/learning_platform/pipeline/v1/specialists

git diff --check
~~~

Stage 3 is not behaviorally qualified until these checks pass and any failures are resolved. P4-wide CI remains the final P4 closure gate; it is not an intermediate Stage 3 gate.

## 7. Known limitations and next stage boundary

- No adjudicated real-PDF positive footnote fixture is currently present in docs/chatgpt/testdata; generated fixtures prove controlled cases only.
- The page-bottom and font-size ratios are conservative, versioned heuristics. They are candidate gates, not universal layout truths. Unusual placement, non-decimal labels and ambiguous typography remain unresolved.
- A native superscript flag alone never creates a canonical relation. Raised-small-span geometric classification is deferred until SD-06's normalized script thresholds are calibrated on labelled examples.
- Rotated, vertical and right-to-left text lines are not associated by this LTR-only rule; candidate/source content remains preserved and a finding records the abstention.
- Cross-page footnotes, document-wide endnotes, citation/bibliography matching and navigation are deferred to P5.
- Stage 4 table reconstruction has not started. Its separate P1 Page.find_tables() capture extension and P2 indexing/reverse-resolution remain prerequisites. No table logic or P1 capture behavior was changed in Stage 3.
