# Pipeline V1 P4 — Staged Specialist Implementation Plan

> **Status:** Approved execution plan. The owner approved per-specialist implementation → behavioral qualification → integration on 2026-12-12. This document decomposes Part 20 into independently deliverable specializations and records capture-contract gates discovered during source inspection. The original approval did not authorize P1 capture changes; the owner subsequently authorized the narrow P1/P2 layout-list metadata extension recorded in §4.6 on 2026-12-12. This does not authorize unrelated P1 changes, legacy-pipeline changes, or unrelated production code.
>
> **Repository:** `balajit/learning_platform`  
> **Branch:** `feat/dev_canonical_model_impl_p4`  
> **Planning baseline:** `4d56be5354794c76cf7801206e6c2a361519063a` (P3-qualified HEAD)  
> **Primary design authority:** Part 20, with Parts 15–19 and SD-01–SD-23 as supporting contracts.

## 1. Executive recommendation

Deliver P4 incrementally. Each implementation stage should produce exactly one independently testable specialization, with its own typed result, source-ownership rules, terminal accounting, claims/alternatives, transformation lineage, CanonicalDocument B projection, and behavioral qualification.

Recommended order:

1. A small shared execution substrate and explainable specialist probe.
2. Text flow and paragraph composition — the first integrated vertical slice.
3. List reconstruction.
4. Footnote candidate detection and local association.
5. Tables — the first complex specialization.
6. Raster image resource/occurrence mapping.
7. Vector graphic reconstruction.
8. Figure composition, captions, labels and references.
9. Mathematical/scientific notation.
10. Page regions and page-local order.

Each specialization is implemented and behaviorally tested in isolation before it is enabled in the integrated pipeline. It is then wired into the single B document and reconciled directly against immutable A. No stage creates a second CanonicalDocument or changes A.

**Sequencing decision — approved 2026-12-12:** Part 20's 2026-12-08 decision says to build and independently test all required specialists before beginning integration. Its other decisions require the text/paragraph slice to be the first integrated slice and warn against implementing every shared framework feature before proving a useful family. The owner approved the per-specialist sequence: implement and behaviorally qualify one specialist, integrate that specialist into the single B document, then proceed to the next. This preserves independent qualification while validating the shared P2/P3-to-B path early.

The plan deliberately does not create a generic terminal-accounting engine. Each specialization defines its own terminal unit and cardinality policy. Share a primitive only after two real family contracts prove that the semantics are identical.

## 2. Repository state verified at the planning baseline

**Subsequent owner-authorized capture extension:** P1 now captures PyMuPDF layout-list metadata under profile version 2, and P2 indexes/reverse-resolves the document-scoped `layout_lists` collection. See §4.6 and the P1/P2 phase records. This is a narrow prerequisite for Stage 2, not a transfer of semantic list reconstruction into P1/P2.

### 2.1 Existing V1 foundation

The branch contains the P1–P3 foundation:

- P1 capture contracts, PyMuPDF page capture, archive, immutable observations, source identity and page outcomes.
- P2 archive-derived `SourceObservationIndex`, typed evidence locations, reverse resolution, profile-relative coverage and `InventoryReconciliationResult`.
- P3 typed claim/evidence/alternative/dependency/abstention/review contracts and archive-bound `ClaimEvidenceIndex`.
- A mechanical `PdfMapperPmpToCdMapper` that maps captured observations into baseline A and a `BaselineMappingReport`.
- `CanonicalDocumentMould` with a sealed baseline snapshot and independent working-copy boundary.

There is no `pipeline/v1/specialists/` package, P4 page-result contract, specialist probe, B assembler, or P4 behavioral test package at this baseline. Part 20's proposed package and file names are targets, not existing APIs.

### 2.2 Existing source and canonical contracts

The V1 capture worker records:

- page geometry and coordinate-space metadata;
- unsorted `Page.get_text("rawdict")` output with the configured flags;
- typed text block/span observations and source addresses;
- image resources from `Page.get_images(full=True)` and payloads from `Document.extract_image(xref)`;
- image occurrences from type-1 RAWDICT blocks, including their block index, bounds, transform, dimensions and asset digest;
- default `Page.get_drawings()` records;
- links, annotations and widgets;
- `Page.get_texttrace()` and `Page.get_bboxlog()` when available;
- facet status and explicit failure outcomes.

The complete RAWDICT payload is retained in the archive. The typed mapper projection exposes text spans, bounds and style, while the raw archive retains the nested character records and original block/line/span structure. P2 indexes typed text block/span addresses and native observation addresses; consumers must resolve through the supplied archive/index rather than reopen the PDF.

The format-neutral CanonicalDocument already supports sections, headings, paragraphs, inline text segments, equations, tables/rows/cells, lists/items, figures, images, graphics, captions and references. A table cell can own nested block and inline elements. The model also has source addresses, page geometry, native observations and separately scoped reading-order sequences. The V1 mapper remains a mechanical baseline mapper; it must not acquire P4 interpretation responsibilities.

### 2.3 Important boundaries

- A is immutable. Specialists collectively construct one B through a dumb builder.
- Specialists emit typed intermediate artifacts, not separate CanonicalDocuments.
- P2 source inventory, mapper-to-A fidelity and B construction progress remain distinct.
- P3 claims are used for material decisions about meaning, ownership, grouping, hierarchy, order or student interpretation.
- P4 owns family terminal units, exact dispositions, split/merge lineage and B-to-A reconciliation.
- P5 owns document-wide context, cross-page continuation, global hierarchy/relationships and certification.
- OCR is out of scope.
- Do not modify `pipeline/document/` or use its mutable models as V1 runtime dependencies. Inspect and selectively reimplement proven behavior under `pipeline/v1/specialists/`.

## 3. Review of Part 20 against the solution documents

The solution set is internally consistent on the most important boundaries:

| Design area | Solution documents | P4 implementation consequence |
|---|---|---|
| Character identity and text preservation | SD-01, PD-01, SD-21, SD-23 | Preserve RAWDICT character/span observations, font/style facts and provenance. Do not equate a character record, Unicode code point, glyph, grapheme or semantic token. |
| Text order, grouping and geometry | SD-02–SD-04, SD-18 | Keep raw extraction order, paint order and derived reading order distinct. Geometry supports local grouping but does not independently establish reading order. |
| Mathematical/scientific notation | SD-05–SD-09 | Keep candidate recognition, script position, neutral geometry, expression structure, inline interleaving and display layout as separate decisions with an acyclic dependency order. |
| Tables | SD-10–SD-12 and the SD-10 adversarial review | Native table candidates are hypotheses. Boundary support, semantic table identity, topology and cell-content ownership are separate. Preserve irregular/empty/merged positions and competing candidates. |
| Images and figures | SD-13–SD-16 | Separate resources from occurrences. Compose figures only from supported component relationships. Captions, internal labels, panel markers and prose references are different relationships. |
| Vector graphics | SD-17 | Preserve path items, paint properties, sequence, clipping/group context and non-path paint events. A drawing path or bbox is not automatically a semantic graphic. |
| Page regions and cross-page relationships | SD-18–SD-19 | Spatial regions may overlap or be discontiguous. Spatial order is not reading order. Cross-page continuation and navigation belong to P5. |
| Ambiguity, provenance and completeness | SD-20–SD-22 | Preserve alternatives and uncertainty. Reconcile identities, not counts. Unknown, absent, unsupported, unavailable and failed are different outcomes. Reuse P1–P3 and CanonicalDocument contracts rather than adding parallel stores. |

### 3.1 Decisions to preserve

1. **No exclusive page-type classifier.** The probe returns a set of applicable specialists; multiple specialists may run on one page or region.
2. **Probe output is scheduling evidence, not semantic proof.** Each decision includes the evidence and reason. Ambiguous or unavailable evidence remains explicit.
3. **Native provider output is not source truth.** RAWDICT, text trace, paint log, table finder, layout JSON and drawing paths answer different questions.
4. **No proximity-only ownership.** Paragraph, cell, figure, caption, equation and page-region ownership requires source sequence, geometry, provider structure or adjudicated visual evidence.
5. **No destructive normalization.** Raw text, original sequence, geometry and source addresses remain available. Dehyphenation, joining, splitting, relocation and reordering are transformations.
6. **No inferred absence.** A successful empty result is different from an unrequested, unsupported, unavailable, partial or failed facet.
7. **No page-to-document leap.** P4 specialists establish page-local results. Cross-page continuation and document-wide relationships are P5 work.

### 3.2 Recommended refinement to Part 20

Part 20's target package layout is a useful decomposition, but should be treated as a responsibility map rather than a fixed file list. Implement only the files required by the next specialization. Avoid empty abstractions for future families.

The proposed stage order below also makes one explicit refinement: qualify and integrate each specialization before starting the next. This is preferable to implementing every specialist before the first integrated path because it validates the shared P2/P3 handoff, B builder and A-to-B reconciliation early. It requires owner confirmation because it narrows the sequencing language in Part 20.

## 4. PyMuPDF 2.2 API assessment

The repository pins `pymupdf>=2.2,<2.3`; the exploration artifacts report PyMuPDF 2.2 and MuPDF 1.28.6. The following rules are based on SD-11 and the SD-01–SD-19 API reviews, checked against the current V1 capture call graph.

### 4.1 Text and reading order

| API | What it provides | P4 use and restriction |
|---|---|---|
| `Page.get_text("rawdict", sort=False, flags=...)` | Block → line → span → character hierarchy, text, character origin/bbox, line direction and writing mode, span style/flags. | Primary immutable text evidence. Preserve native sequence and exact flags. P4 consumes the archived result. |
| `Page.get_text("dict", sort=False, flags=...)` | Span-level text/style and image block metadata. | Complementary view only; do not count it as independent terminal content. |
| `Page.get_text("words", sort=False)` | Word text, bbox and block/line/word indices. | Derived convenience view, not the terminal text inventory or a replacement for span/character identity. |
| `Page.get_texttrace()` | Character/glyph paint observations, glyph IDs, origin/bbox, direction, bidi, opacity, layer and sequence number. | Diagnostic/corroborating evidence. It is not one-to-one with RAWDICT and does not define human reading order. |
| `Page.get_bboxlog()` | Page paint-event sequence and event bounds. | Paint/overlap evidence. Its sequence may correlate with drawing/text trace `seqno`; it is not semantic order. |
| `Document.to_json()`, `to_markdown()`, `to_text()` | PyMuPDF 2.2 integrated layout/grouping interpretations and presentation projections. | Optional derived hypotheses. Never replace raw observations or treat layout labels as source-authored semantics. Not currently part of the V1 archive. |

The current profile uses `TEXT_PRESERVE_WHITESPACE`, `TEXT_PRESERVE_LIGATURES` and `TEXT_PRESERVE_IMAGES`, with `sort_text=False`. The typed span address is the current text terminal identity. Characters remain nested RAWDICT evidence; words, lines and blocks are not additional text owners.

The SD-06 superscript indication is the TextPage span flag `TEXT_FONT_SUPERSCRIPT`. It is not a per-character RAWDICT flag and is not present in text-trace flags. Preserve the original span flags and do not infer exponent/charge/isotope semantics from typographic position alone.

### 4.2 Tables

| API | What it provides | P4 use and restriction |
|---|---|---|
| `Page.find_tables(...)` | Native table candidate discovery and a page-bound TableFinder/Table result. | Candidate generator only. Materialize all required fields while the page is alive. |
| `Table.bbox`, `cells`, `rows`, `row_count`, `col_count`, `header` | Candidate bounds and reported topology/header information. | Preserve physical observations and logical topology separately. Keep `None` slots and irregular structures. |
| `Table.extract()` | Extracted cell text matrix. | Cross-check only. Reconcile text back to archived source spans; do not replace RAWDICT text with extracted strings. |
| `TableFinder` `paths` input | Reuses captured drawing paths. | Use when the initial capture call owns both drawing and table observation, avoiding a second drawing extraction. |

PyMuPDF 2.2's default `find_tables()` path is layout-gated (`use_layout=True`). `use_layout=False` is a materially different pure-line path. `union=True` fuses layout and line candidates; `refine=True` derives a revised cell grid using text/shading. They are distinct algorithmic attempts, not independent source observations. The `text` strategy is especially prone to broad false positives. The SD-10 rule is therefore retained: default `find_tables()` is the mandatory baseline; an alternate is run only to test a recorded source-evidence hypothesis. No production strategy sweep or fixture-specific tolerance tuning.

**Capture dependency — fulfilled on the current branch:** P1 profile v4 and the page worker capture/materialize the mandatory `baseline_default` table attempt and any explicitly selected alternate attempts while the PyMuPDF page is alive. The sealed archive retains attempt identity, configuration/runtime, candidate bounds/cells/rows/header and explicit outcomes; P2 indexes and reverse-resolves the table facet. Alternates are opt-in and must correspond to a recorded source-evidence hypothesis. Do not reopen the PDF in P4, infer candidate identity from an unqualified list index, or invent semantic table IDs. Any additional capture change requires a demonstrated evidence gap and separate approval.

### 4.3 Images and figures

| API | What it provides | P4 use and restriction |
|---|---|---|
| `Page.get_images(full=True)` | Resource references and mask-related resource data. | Resource census, not placement count. |
| `Document.extract_image(xref)` | Resource payload bytes/metadata. | Archive asset extraction; retain digest and source resource identity. |
| `Page.get_image_info(hashes=True, xrefs=True)` | Occurrence bbox/transform/dimensions/digest and xref when recoverable. | Preferred occurrence inventory and resource correlation. |
| `Page.get_image_rects(xref, transform=True)` | Placement rectangles/transforms for a resource. | Fallback/cross-check, not a replacement for occurrence identity. |
| RAWDICT type-1 image blocks | Image placement bounds, transform and payload in the text-page view. | Current V1 occurrence evidence. Preserve occurrence separately from shared resource. |

Current V1 capture already stores image resources and RAWDICT image occurrences, including an occurrence address and transform/bounds. It does not call `get_image_info()`. Start with the existing archived occurrence/resource records. If the chosen fixture requires an occurrence-to-xref or mask relationship not recoverable from those records, make that a narrowly scoped P1 capture extension before claiming the capability.

### 4.4 Vector graphics and paint

- Current V1 capture calls `Page.get_drawings()` with default options and captures `Page.get_bboxlog()`.
- SD-17 requires preserving path item order, curve/control-point geometry, fill/stroke/opacity/width, sequence/layer and the distinction between painted paths and clip/group records.
- `Page.get_drawings(extended=True)` exposes clip/group context. The exploration records use extended drawings; the current V1 capture does not.
- The SD-17 review records paint-log events such as `fill-shade` that are not ordinary drawing paths. A complete vector account cannot be inferred from a drawing-path count.
- Before vector qualification, compare the exact P1 capture output with the stage's independently adjudicated fixtures. If clip/group or layer evidence is required, add an approved capture-contract extension (including the relevant extended drawing and paint-log options); do not reopen the PDF in P4.

### 4.5 Mathematical/scientific notation and fonts

- RAWDICT provides character text, origin/bbox, span style and line direction/writing mode.
- Text trace provides a separate glyph/paint view, including glyph IDs and sequence. Do not join it to RAWDICT by array index.
- `Page.get_drawings()` provides path primitives; `get_bboxlog()` provides paint sequence evidence. A path is not automatically a fraction bar, radical, arrow or vector accent.
- `Page.get_fonts(full=True)` / `Document.get_page_fonts(..., full=True)` and `Document.extract_font(xref)` are targeted font-resource APIs. SD-23 says to use them when font/glyph ambiguity materially affects canonical content, not as an unconditional broad font framework.
- Math token IDs may be deterministic derived children of a resolved text-span source, using explicit character-offset ranges and a rule/profile version. The parent span remains the P2-resolvable source observation. Do not pretend a token offset is an independently captured SourceAddress.

The notation specialist must keep SD-06 neutral script-position/attachment evidence separate from SD-05 notation recognition, SD-07 neutral geometry separate from structural interpretation, SD-08 inline interleaving separate from expression parsing, and SD-09 display placement separate from recognition outcome. The dependency graph must be acyclic.


### 4.6 Layout-derived list metadata

P1 profile version 2 captures `Document.to_chunks()` once in the isolated document worker and archives `Chunk.metadata.types`, `Chunk.metadata.lists`, page ranges, bboxes and layout element IDs. P2 indexes the non-empty `layout_lists` collection as a document-scoped facet and resolves it from the sealed archive. Chunk IDs remain provider-local positional trace only; they are not identities.

PyMuPDF's `"list"` type and list groups are layout-derived classification evidence, not proof of native/tagged list semantics. The provider item text/page/bbox must be reconciled to original P1 RAWDICT spans. P1/P2 do not create list canonical nodes or new per-item source identities.

**P4 consequence:** Stage 1 must not emit a paragraph candidate for source spans that are positively mapped to a PyMuPDF list item. Those spans remain available for direct Stage 2 projection as `LIST_ITEM` content. Stage 2's primary path creates `LIST` / `LIST_ITEM` directly; it does not wrap a Stage 1 paragraph. Paragraph-to-list reclassification is a conditional fallback only when P1 list metadata is absent/unusable and independent evidence later justifies that interpretation. If metadata cannot be reconciled safely, preserve the source as unresolved/ordinary flow rather than forcing a list.

## 5. Exploration artifact evidence

The committed artifacts are empirical API observations, not adjudicated specialist outputs. They are useful for selecting behavioral cases and identifying API failure modes; they must not be promoted to golden expected results without source/PDF adjudication.

### 5.1 Document exploration

`artifacts/pymupdf-document-exploration-v1` contains nine document captures, including the 18-page AP Physics review and one-page samples for tables, chemistry, equations and quantities. The captures report PyMuPDF 2.2.

The AP Physics sample has materially different page text profiles: some pages have several RAWDICT blocks but zero extracted words, while other pages have hundreds of words. This reinforces the rule that word counts are not the source inventory and that empty/partial text views must be interpreted alongside image/facet coverage.

### 5.2 Image and drawing exploration

The focused image artifacts report the following examples:

| Fixture | Image occurrences | Image resources | Extended drawing records |
|---|---:|---:|---:|
| `a2_p09` | 31 | 28 | 1,021 |
| `a2_p19` | 0 | 0 | 2,061 |
| `bigler_p314` | 17 | 7 | 176 |
| `chem_p12` | 11 | 13 | 1,315 |
| `e_equations` | 17 | 15 | 209 |
| `t_periodic` | 0 | 0 | 549 |
| `t_quantities` | 16 | 16 | 1,225 |

These results prove why resource and occurrence counts must remain distinct. They also show that a page can contain extensive vector content with no raster images, and that extended drawing record counts include clip/group context rather than a count of semantic graphics. The figure probe must not classify a page by image count or raw drawing count.

### 5.3 Table exploration

The seven PyMuPDF 2.2 V4 focused table artifacts record the default/layout-gated attempt and alternate line/union/refinement attempts. Reported candidate counts are non-monotonic:

| Fixture | Default | `lines, use_layout=False` | Interpretation constraint |
|---|---:|---:|---|
| `a2_p09` | 2 | 4 | Alternate paths produce different segmentation; the SD-10 adjudication identifies four source tables and documents over-merged alternatives. |
| `a2_p19` | 1 | 1 | Equal count does not establish correct boundaries; SD-10 records partial and over-merged candidates. |
| `bigler_p314` | 0 | 1 | A candidate may be a framed problem panel rather than a semantic table. |
| `chem_p12` | 0 | 0 | Zero candidates is not proof that all page content is non-tabular. |
| `e_equations` | 0 | 1 | A pure-line candidate can be a false positive over equation/prose content. |
| `t_periodic` | 1 | 2 | One logical chart can have disjoint grid regions; counts do not define ownership. |
| `t_quantities` | 1 | 0 | An alternate can remove a baseline candidate; no attempt is a monotonic superset. |

The V4 artifact records six named attempts, including layout-enabled, pure-line, union and refined variants. These are exploration evidence, not a production recommendation to execute all six. SD-10's narrower production rule controls: default baseline plus a hypothesis-driven alternate only when independent source evidence predicts a miss or degradation. The separate SD-10 adversarial review also warns that some source descriptions conflict with captured geometry; the original PDF and targeted visual adjudication remain the authority.

## 6. Target architecture and execution flow

### 6.1 Shared execution flow

1. Load the sealed P1 archive and verify its manifest/source identity.
2. Rebuild/verify the P2 `SourceObservationIndex`; reverse-resolve every observation used by the specialist.
3. Load immutable baseline A and its `BaselineMappingReport`.
4. Run the explainable probe against archive facets, source observations, page geometry and already-qualified specialist outputs. It returns zero or more applicable specialist proposals per page/region.
5. Resolve only the evidence required by the selected specialist through the P2 resolver. No live PyMuPDF objects or PDF reopening are allowed.
6. Execute the specialist and emit an immutable, typed intermediate result with source bindings, claims/alternatives, transformations, family accounting, findings and explicit profile status.
7. Apply the result to one independent working B through a dumb builder. Specialists own interpretation; the builder owns only deterministic graph mutation/validation.
8. Reconcile B directly against A for the declared family/profile, using exact source identities and transformation lineage.
9. Serialize/reload the intermediate artifact and B; re-run structural and source-binding validation.
10. Record fixture, profile, source/archive identity, implementation/rule versions, commands, executor results, warnings and unresolved cases.

### 6.2 Minimal shared contracts

Introduce only the shared records required by the first real specialization:

- A specialist descriptor/registry entry: stable specialization ID, supported facets, input contract version, applicable scope and implementation availability.
- A probe result: specialist ID, page/region scope, outcome (applicable, not-applicable, uncertain, unavailable, unsupported, blocked, or not-implemented), evidence refs and explanation.
- A page-scoped immutable result envelope: page identity/geometry, specialist outputs, local order where owned, source bindings, transformations, claims, family accounting references, findings and profile status.
- A deterministic canonical ID allocator for origin and derived elements.
- A dumb B builder with explicit operations for adding/reparenting/resequencing elements and validating graph invariants.
- A family-specific reconciliation result that consumes P2 inventory and specialist-owned terminal units. Do not make the common envelope imply one universal terminal-unit model.

Use Pydantic frozen models and typed unions where values are known. Avoid opaque `dict[str, Any]` for semantic result contracts; raw provider payloads remain in the immutable archive and are referenced by P2 evidence locations.

### 6.3 Probe behavior

The probe is a scheduler, not a classifier:

- It may select text, table, image, vector and notation specialists simultaneously.
- It records which source facet/observation triggered the selection and why.
- It can return uncertain or unavailable when capture evidence is insufficient.
- A missing implementation is `not_implemented`, not `not_applicable`.
- It must not turn “no image resource” into “no figure”; vector-only figures remain possible.
- It must not turn “no table candidate” into “no table”; candidate detection is not a completeness census.
- It does not decide paragraph, table, figure, equation or caption semantics. Those are specialist claims.

## 7. Staged delivery plan

Each stage below delivers one specialization. A stage is not complete when its detector emits plausible output; it is complete only after its source accounting, B projection, A reconciliation and behavioral qualification pass for its named profile.

### Stage 0 — Shared substrate and explainable specialist probe

**Purpose:** Establish the smallest execution boundary needed to add specialists independently.

**Deliverables**
- `pipeline/v1/specialists/` package and registry/probe contracts.
- Immutable page-result envelope and specialist input contract using archive/index/A references.
- Deterministic derived-ID allocator.
- Minimal B builder and validation boundary; no semantic inference in the builder.
- Probe tests for overlapping, ambiguous, absent, unavailable and unsupported evidence.
- Integration harness that can run one registered specialization without creating multiple B documents.

**Not in scope:** universal terminal accounting, generic document-layout engine, universal confidence score, all future family output models.

**Acceptance**
- Probe allows multiple specialists on the same page/region and returns evidence-backed explanations.
- Probe distinguishes not-applicable from unavailable/unsupported/not-implemented.
- All source access is through a verified P2 index/resolver.
- B is independent from sealed A; builder mutations cannot affect A.
- Stable serialization/reload and deterministic IDs.

### Stage 1 — Text flow and paragraph composition

**Purpose:** First integrated vertical slice and first production consumer of P2 and P3.

**Inputs:** P1 RAWDICT/text-span observations and page geometry, P2 index/resolver including `layout_lists`, A and mapping report, P3 claims.

**Terminal unit:** the captured text span (`text_span` SourceAddress), not its containing block/line and not derived word/character views. Character offsets may refine a span-derived split, but the span remains the resolvable source parent.

**Specialist responsibilities**
- Establish page-local text flow from original RAWDICT hierarchy and source order.
- Use P2-resolved P1 layout-list metadata to reserve list-item spans for Stage 2; do not create paragraph candidates or mark those spans consumed in Stage 1.
- Group spans/lines into paragraph candidates only when source grouping, direction, geometry and context support it.
- Resolve P1/P2 `layout_lists` evidence and reserve confidently mapped list-item spans for Stage 2; do not emit those spans as paragraph candidates or mark them consumed as ordinary paragraph flow.
- Preserve line/span sequence separately from reconstructed paragraph order.
- Compose paragraphs from inline text segments; preserve whitespace and exact raw text.
- Record dehyphenation, normalization, joining, splitting or reordering as explicit transformations.
- Preserve unresolved boundaries as alternatives rather than forcing a paragraph.

**Explicit exclusions:** global section hierarchy, cross-page paragraph continuation, definitive heading semantics, table cell ownership, list/footnote specialization and math parsing. Lists and footnotes receive their own stages.

**Acceptance**
- Every text span receives exactly one Stage 1 disposition; confidently mapped list-item spans are explicitly deferred to P4 Stage 2 without an intermediate paragraph or premature source-consumption mark.
- Paragraph/segment targets for Stage 1-owned ordinary flow obey explicit zero/one/many policies; split children have deterministic discriminators and exact source ranges; merges retain every parent.
- No text is dropped, duplicated or silently normalized.
- Every output segment resolves to its source span and every source span reconciles to B.
- A remains unchanged; B validates and survives serialization/reload.
- Adjudicated fixtures include ordinary single-column text, split spans, line wraps, mixed style, multi-column/rotated text, marginal/repeated content, ambiguous paragraph boundaries and capture failures.
- Metamorphic tests prove deterministic output across page-worker completion order and stable physical identity when page labels change.

### Stage 2 — List reconstruction

**Purpose:** Deliver list structure from the original source observations, using P1 PyMuPDF layout-list metadata as the primary candidate signal.

**Inputs:** P1 RAWDICT/text-span observations and P2-resolved `layout_lists` metadata, plus Stage 1 flow results for non-list text and conditional fallback evidence.

**Responsibilities**
- Map provider list item text/page/bbox metadata to original RAWDICT spans; never use provider chunk IDs or order as identity.
- Create `LIST` / `LIST_ITEM` directly for reconciled provider list items; do not create and then wrap an intermediate paragraph.
- Use paragraph-to-list reclassification only as a conditional fallback when P1 metadata is absent/unusable and later independent evidence justifies it.
- Distinguish list marker from item text; preserve source marker and text ownership.
- Support nested/irregular lists only where the source supports the hierarchy.
- Preserve alternatives for ambiguous enumerations, inline numbered prose and aligned non-list content.

**Acceptance**
- Every Stage 2 list-candidate source span resolves to an exact original source span and has one Stage 2 disposition; ordinary flow spans remain Stage 1-owned.
- Marker and item content are neither duplicated nor lost.
- Nested structure, sequence and unresolved hierarchy survive B serialization/reload.
- Negative fixtures include numbered prose, equation numbering, table rows and visually aligned non-list text.

### Stage 3 — Footnote candidate detection and local association

**Purpose:** Preserve footnote/endnote candidates without prematurely performing document-wide resolution.

**Inputs:** Stage 1 text flow, Stage 2 list results where relevant, page-local source evidence.

**Responsibilities**
- Detect footnote marker candidates and note-body candidates independently.
- Associate within a page only when marker shape, text sequence, geometry and source evidence support the relationship.
- Preserve ambiguous/multiple candidate relationships.
- Leave cross-page and document-wide note resolution to P5.

**Acceptance**
- Marker text and note-body text each retain their own source identities and dispositions.
- No marker is assigned solely by nearest-position proximity.
- Unresolved or unpaired candidates remain visible and auditable.
- Page-boundary and false-positive fixtures are included.

**Implementation record — 2026-12-13**
- **Status:** IMPLEMENTED — PENDING STAGE-LOCAL EXECUTION. Stage-local behavioral qualification is not claimed until the recorded checks pass.
- The canonical model is now schema 1.1 with one explicit FootnoteAssociation relation. It references an existing TEXT_SEGMENT exact marker range and an existing note-body PARAGRAPH; it does not duplicate or rewrite either source text.
- The Stage 3 specialist is pipeline/v1/specialists/footnote_reconstruction.py. It consumes Stage 1 text flow, Stage 2 list accounting where relevant, the verified P1 archive, P2 reverse-resolved source observations, sealed A and the shared B.
- Marker and note-body candidates are detected independently. Marker evidence includes Unicode superscript characters and native TextPage script flags; a native flag alone is insufficient for an accepted association, and geometric script-position thresholds remain deferred to SD-06 calibration. Note-body evidence includes a leading label plus either smaller text in the page-bottom region or a source-ordered explicit Notes/Footnotes/Endnotes section.
- A canonical association requires an exact comparison-label match, a unique one-to-one same-page pair, source order, lower-page geometry, disjoint source ownership, corroborated marker shape and sentence-boundary punctuation. Nearest-position proximity alone is never sufficient.
- Ambiguous and unpaired candidates receive deterministic derived candidate IDs, one candidate disposition each, P3 claims/alternatives and source evidence references. Stage 1 remains the owner of text-span source dispositions; Stage 3 does not consume or re-identify those spans.
- Cross-page/document-wide resolution remains P5. Stage 3 does not create generated hyperlinks, bibliography citations or a generic relationship graph.
- The checked-in docs/chatgpt/testdata corpus has superscript/exponent and unit examples but no independently adjudicated positive footnote page. Positive, ambiguous-exponent, multiple-marker and cross-page/endnote behavior is therefore covered with controlled PDF fixtures; t_quantities.pdf is a real-PDF false-positive guard. A real-PDF positive footnote fixture remains a qualification gap.
- Implementation commits: 3b3ab8ad0d3a117e1d81615dcae934681831eb62, 3592a6f39620e75d3a22c8157adc6fa909a1664a, 443391c2d4d9a9c1ee60e92c16debd9a1810bb84, a960806d6e9b9d5fdeb3d65324970f32d43599e0, fc32c1c8709e2a9715c2f662b11f1740b2c987a9, 06de615c84341875d7334adb69fb152ede0ed2fc, 1ca1fe86c169ac7b89130aa2574c4a2c0082e6e8, and 93461ee0bafa3058e5888d95969f0cd7486ca514, and c2617b43fe0dea8c3ac554476541dd2b7b2faeac, and 231d7729c80b41a127e239c6574f33ba07ea6e2e.
- Stage-local test commands and outstanding evidence are recorded in 20d — Stage 3 Footnote Reconstruction Qualification.

### Stage 4_M — Mathematical and scientific notation specialization

**Purpose:** Establish a reusable, source-faithful mathematical/scientific notation capability before certifying textbook table content. The capability must work consistently in standalone expressions, paragraph mixed content, list items/worked steps and table cells.

**Prerequisites**
- Stage 1 TextFlow and Stage 2 list ownership contracts are qualified sufficiently to provide stable paragraph and list-item owners.
- Stage 3 footnote behavior is qualified sufficiently to prevent raised footnote markers from being misclassified as mathematical scripts.
- P1 capture and P2 inventory provide exact archived RAWDICT character/span observations, direction/writing mode, font/style/flags, drawings and the available text-trace/paint evidence; no PDF reopening is permitted.
- P3 claims, alternatives and evidence binding are available.
- Table cell owner boundaries are available as a stable, independently adjudicated input contract for cell-level math tests. This does not require full Stage 4_T certification.

**Internal dependency order**
1. Preserve character/glyph observations and derive token ranges from resolved parent spans.
2. Establish neutral script-position and base-attachment evidence (SD-06).
3. Establish candidate-agnostic expression geometry relations (SD-07 Phase 1).
4. Recognize candidate notation regions and bounded compositional parse alternatives (SD-05).
5. Reconstruct candidate-bound expression structures (SD-07 Phase 2).
6. Interleave notation with prose inside the existing paragraph/list-item/table-cell owner (SD-08).
7. Reconstruct display placement, line grouping, alignment and labels (SD-09).
8. Project into the existing CanonicalDocument B and reconcile exact source atoms, graphic components, relationships and transformation lineage.

**Responsibilities**
- Keep source glyph identity, lexical token identity, script position, base attachment, notation role, expression structure and semantic interpretation separate.
- Support a versioned compositional grammar for mathematics, physics-style notation, quantities/units and text-backed chemistry formula/reaction notation.
- Preserve lexical and parse alternatives, unknown symbols, unsupported constructs, resource-limit outcomes and unresolved ownership.
- Keep standalone, paragraph, list-item and table-cell ownership boundaries intact; no expression may consume source atoms from another owner.
- Retain source notation as the authority. LaTeX/MathML are derived projections, not canonical source truth.
- Do not perform equation solving, symbolic simplification, chemical balancing, dimensional analysis or scientific correctness checking.
- Image-only equations and unknown glyphs remain source-backed unresolved/unsupported content; OCR/vision is excluded.

**Acceptance**
- Every source token/graphic atom has one explicit disposition or a documented multi-parent relationship; no silent loss or duplicate ownership.
- Script position and attachment do not automatically become exponent, subscript, ionic charge, isotope, atom count or footnote semantics.
- Positive, negative, ambiguous and unsupported cases pass for grammar, script, geometry, inline and display behavior.
- The same mathematical content is faithfully represented in four owner contexts: standalone, paragraph, list item and table cell.
- Cell-level math tests use independently established cell boundaries and do not claim full table topology certification.
- Canonical B preserves exact source mapping, owner hierarchy, alternatives and transformations through serialization/reload.
- Student-facing rendering is compared with source; unresolved cases retain a faithful source-render fallback.
- Certification names the exact grammar/profile, notation families, owner contexts, fixture corpus and unsupported limits.

**Table certification dependency:** Stage 4_T may continue detector/topology engineering and non-mathematical tests before Stage 4_M completes. It may not claim textbook table mixed-content certification until Stage 4_M has passed all four owner-context gates, including math inside table cells.

### Stage 4_T — Table specialization and textbook certification

**Purpose:** First complex structural specialization, dependent on Stage 1 text ownership and Stage 4_M mathematical/scientific notation qualification for textbook mixed-content certification.

**Capture prerequisite — fulfilled on this branch:** P1 profile v4 captures the baseline table attempt and caller-selected alternates in the isolated page worker, materializes the page-bound results before page closure, and records the exact attempt/configuration/runtime/outcome. P2 indexes and reverse-resolves the archived table facet. No further P1 change is required to start Stage 4_T unless an independently demonstrated source-evidence gap justifies a separately approved extension.

**Responsibilities**
- Detect page-local table candidates and adjudicate table identity separately from boundary support.
- Preserve each attempt's provenance; use default `find_tables()` as baseline.
- Run an alternate only for a recorded source-evidence hypothesis; do not execute the full exploration matrix in production.
- Establish each boundary edge from independent drawing/text/image evidence; keep unresolved edges unresolved.
- Reconstruct physical slots and logical topology separately, preserving `None` slots, empty cells, spans/merged cells and irregular topology.
- Assign existing text spans to cells without copying/recreating text; support rich cell content through canonical child elements.
- Keep table title/caption ownership separate from grid bounds.

**Acceptance**
- Source table inventory is independently adjudicated; every candidate is classified genuine, false-positive, partial, over-merged or unresolved.
- Every text atom has exactly one final flow ownership/disposition between ordinary flow, table cell or another explicitly allowed outcome.
- Physical/logical topology mappings and empty/merged slots validate.
- No table is accepted from a bbox, regular grid or candidate count alone.
- Table output reconciles directly to A, preserves split/merge lineage, and survives B serialization/reload.
- Fixtures include ruled, borderless, discontiguous chart, merged/empty slots, mixed text/equation/image cell content, false-positive framed panels, missed candidates, adjacent tables, partial/over-merged candidates and unsupported raster-only tables.
- OCR remains excluded.

### Stage 5 — Raster image resource and occurrence specialization

**Purpose:** Establish image resource identity and each page placement without treating resources as figures.

**Inputs:** Current archived image resources, asset payloads, RAWDICT image occurrence observations and P2 evidence index.

**Responsibilities**
- Preserve one identity per resource and one per occurrence.
- Link occurrences to resources/assets only when evidence supports the relation.
- Preserve bbox, transform, dimensions, colorspace, mask/soft-mask and payload-availability outcomes.
- Keep repeated placements distinct; do not use resource count as occurrence or figure count.

**Capture gate:** Current capture has resource records and RAWDICT image occurrences but not `Page.get_image_info(hashes=True, xrefs=True)`. Use existing records if they support exact occurrence/resource linkage for the selected fixtures. If not, request a narrowly scoped P1 extension before claiming xref/hash/mask-level completeness.

**Acceptance**
- Every captured resource and occurrence has a separate, exact disposition.
- Repeated resource placements remain separate occurrences.
- Missing payload, mask, xref or occurrence metadata is explicit and does not become absence.
- Image assets resolve through the archive; output identity and geometry survive reload.
- Fixtures include repeated placements, shared resources, masks, inline/no-xref cases, missing payload, image-only pages and pages with no raster images.

### Stage 6 — Vector graphic specialization

**Purpose:** Preserve and reconstruct vector primitives and paint context without assigning unsupported semantic roles.

**Inputs:** Archived drawing records and paint-log observations.

**Responsibilities**
- Preserve path and path-item identity/order, line/curve/quadrilateral geometry, fill/stroke/opacity/width, seqno and layer where captured.
- Distinguish painted paths from clip/group records and from paint-log events not represented as paths (including shading).
- Build neutral spatial/containment/connectivity relationships before any semantic graphic interpretation.
- Keep table rules and mathematical marks available to their owning specialists; do not claim exclusive path ownership from proximity.

**Capture gate:** Current V1 capture calls default `Page.get_drawings()`, not `get_drawings(extended=True)`; the paint log is captured without the extended layer option. The stage may qualify only the evidence actually captured. If clip/group/layer fidelity is needed by the adjudicated fixtures, obtain owner approval for the P1 capture extension first.

**Acceptance**
- Every captured path/event receives an explicit disposition or remains unresolved/unsupported.
- Clip/group records are not counted as painted components.
- Geometry and paint properties survive serialization/reload.
- No path is converted to a semantic arrow, connector, table border or math mark without an evidence-backed claim.
- Fixtures include curves, compound paths, clipping, nested groups, opacity, fill-shade events, table grids, diagram connectors, math marks and overlapping paths.

### Stage 7 — Figure composition, captions, labels and references

**Purpose:** Compose supported raster/vector components into figure structures and attach text relationships without stealing ownership from tables or prose.

**Dependencies:** Stages 1, 5 and 6; Stage 2 where list-like labels occur.

**Responsibilities**
- Compose figures/panels from source-backed component membership.
- Preserve image, vector and text component identities; one component may participate in multiple supported relationships without duplicating its source identity.
- Distinguish caption, title, panel marker, internal label and prose reference.
- Resolve local references only when the target is established; cross-page relationships remain P5.
- Do not turn a graph's data grid into a duplicate top-level table when it is demonstrably graph-internal.

**Acceptance**
- Every component and text association retains exact source identity and relationship evidence.
- Proximity alone never establishes caption or target ownership.
- Table-contained symbols and cell labels remain table-owned.
- Multi-panel/shared-caption and unresolved-target cases preserve many-to-many alternatives.
- Composition, associations and B round-trip without source duplication or loss.

### Historical Stage 8 notation entry — superseded by Stage 4_M

The former Stage 8 notation slot is retired. Its responsibilities and acceptance criteria are moved forward into **Stage 4_M** above. The detailed architecture remains in Part 12 and is operationalized by [24 — Stage 4_M mathematical/scientific notation design](24-pipeline-v1-p4-stage-4m-mathematical-scientific-notation-design.md).

### Stage 8 — Page regions and page-local order specialization

**Purpose:** Provide page-frame, region and spatial relationship context without replacing family ownership or claiming reading order from geometry alone.

**Dependencies:** Existing page geometry and qualified text/table/figure/notation endpoints.

**Responsibilities**
- Preserve original coordinate frames and derive transformed geometry separately.
- Inventory supported page regions, including nested, overlapping and discontiguous regions.
- Record spatial relations and component membership with source references.
- Consume established family regions; do not recreate table topology or figure composition.
- Establish local order only when supported by family sequence, layout evidence and source rendering.
- Keep rawdict extraction order, text-trace paint order, layout-derived order and reconstructed reading order as separate sequences.

**Capture gate:** Current P1 capture does not archive `Document.to_json()` layout output. It is an optional derived hypothesis in SD-02/SD-18, not a prerequisite for every simple page region. Do not call it later from a reopened PDF. If the selected page-region profile depends on that interpretation, request an approved P1 capture extension.

**Acceptance**
- Every region/relationship has source evidence, coordinate frame, origin and uncertainty.
- Overlapping/nested/discontiguous regions remain representable.
- Spatial order is never promoted to semantic reading order without a separate supported claim.
- Rotated pages, crop-box offsets, multiple columns, full-width figures, sidebars, table/figure overlap and ambiguous region boundaries are qualified.
- Cross-page continuation and global navigation remain explicitly deferred to P5.

## 8. Per-specialization acceptance ledger

Instantiate Part 20's P4-ACC requirements for each stage, rather than marking the entire ledger complete after one family:

| Requirement | Required evidence in every applicable specialization |
|---|---|
| P4-ACC-01 — zero/one/many source-to-output relationship | Explicitly test the family’s actual source-unit/output cardinality, including overlapping projections. |
| P4-ACC-02 — terminal units | Declare unit kind, stable source identity, scope, lineage, target cardinality and unsupported/unresolved/absent outcomes. |
| P4-ACC-03 — exactly-one disposition | Reject missing, duplicate and contradictory dispositions for every declared terminal unit. |
| P4-ACC-04 — split/merge lineage | Deterministic child identity, exact source-range partition, no gaps/overlap unless duplication is explicit, and every merge parent retained. |
| P4-ACC-05 — identity/lineage reconciliation | Reconcile exact source units to B targets; fail closed on dangling, foreign, duplicate, contradictory or unaccounted evidence. |
| P4-ACC-06 — first real consumer | Stage 1 must wire the P2 index and typed `InventoryReconciliationResult` into the actual specialist/orchestration call graph. No parallel inventory runner/report owner. |
| P4-ACC-07 — behavioral qualification | Execute family mechanics, contract, workflow and end-to-end tests from archived evidence through B, reconciliation and serialization/reload. Record exact commit, commands, executor results, durations and warnings. |

A family can be NOT_APPLICABLE, UNSUPPORTED, UNAVAILABLE or BLOCKED under a profile. It cannot be marked reconciled merely because it emitted zero outputs.

## 9. Testing and qualification strategy

### 9.1 Evidence hierarchy

1. Independently adjudicated source-PDF fixtures with exact source ownership and expected canonical relationships.
2. Adversarial real-PDF fixtures with known ambiguous/unsupported outcomes.
3. Controlled synthetic PDFs for isolated geometric/topology cases.
4. Deterministic archive fixtures for failure injection, reload and resolver behavior.

Generated fixtures and component tests supplement real-source evidence; they do not replace it. Source descriptions are not golden geometry oracles when they conflict with the PDF. In particular, the SD-10 periodic-table description discrepancy must remain explicit until visually adjudicated.

### 9.2 Required behavioral dimensions

For every specialization:

- positive, negative, ambiguous, unsupported and capture-failure paths;
- source-address and archive/index binding;
- exact ownership and zero/one/many cardinality;
- exactly-one terminal disposition;
- split, merge and multi-stage lineage;
- geometry and coordinate-frame validity;
- deterministic output under changed worker completion order;
- no dependence on page labels for physical page identity;
- intermediate artifact serialization/reload;
- B graph validation, A immutability and B serialization/reload;
- profile-relative coverage and explicit unavailable outcomes.

Tests must drive the actual specialization with archive-backed evidence. Avoid tests that only instantiate a model or mock the resolver without exercising the behavior being qualified.

### 9.3 Qualification ownership

Luna executes tests. ChatGPT may author tests and review exact source/diffs but must not run tests unless explicitly requested. A reported test result qualifies only the exact commit tested; compare the test-run SHA with the branch before recording it. Do not infer hosted CI success from a local focused suite.

The four legacy equation/render/table full-suite failures tracked during P3 remain a separate qualification ledger. They do not automatically block P4 contract work, but any demonstrated regression or dependency must be investigated and recorded.

## 10. Migration, compatibility and operational strategy

- Add P4 code under `pipeline/v1/specialists/`, `pipeline/v1/page/` and the minimum required `pipeline/v1/structure/` modules.
- Do not change legacy `pipeline/document/` behavior or imports.
- Keep the P1 archive and P2 index backward-readable. Any capture schema/profile change must be versioned and tested against old archives.
- If a stage requires new capture evidence, add it as an additive facet/observation with explicit API/config/version and failure outcomes; do not silently change the meaning of an existing facet.
- Rebuild the P2 index from the updated archive and verify every new observation resolves before the specialist consumes it.
- Keep existing A mapping semantics mechanical. If new capture observations are not part of baseline canonical content, preserve them as native observations without inventing baseline semantic nodes.
- B is an independent working copy. Stage activation must not mutate existing persisted canonical documents or alter publication/consumer behavior; those integrations are P6.
- Keep per-stage profile/version identifiers so a later specialist change can be compared without rewriting historical source observations.

## 11. Risks, blockers and owner decisions

| Risk / decision | Consequence | Required treatment |
|---|---|---|
| Part 20 sequencing ambiguity | Could delay the first integration or conflict with the requested one-specialization-per-stage delivery. | Confirm per-specialist isolate → integrate sequencing before implementation. |
| Table finder observations absent from P1 | Table specialist cannot use `find_tables()` without violating the archive-only boundary. | Owner-approved P1 capture extension plus P2 index qualification before Stage 4_T. |
| Candidate identity from finder output | Incidental candidate order is not a valid semantic identity. | Define deterministic observation identity in the capture contract; fail closed on collisions/unstable members. |
| Image occurrence/resource linkage | Current RAWDICT occurrences may not expose every preferred `get_image_info()` correlation field. | Qualify existing archived evidence first; extend P1 only for demonstrated missing fields. |
| Extended drawing context absent | Default drawings may not preserve clip/group/layer context needed for full vector fidelity. | Scope claims to captured evidence or obtain an approved P1 extension. |
| Font/glyph ambiguity | Unicode text may not identify the intended visible glyph. | Preserve uncertainty; targeted font-resource capture only when materially required. |
| Layout JSON absent from P1 archive | P4 cannot invoke document layout analysis on a reopened PDF. | Use direct evidence for initial stages; add optional P1 capture only if a named profile requires it. |
| Existing CanonicalDocument expressiveness | A rich cell/figure/equation may exceed current payload distinctions. | Prove the exact gap with a fixture; propose the smallest additive contract change, not a parallel content model. |
| Over-generalized accounting | Incorrect common semantics leak across text, table, image and vector families. | Keep terminal units and policies family-specific until repeated invariants are demonstrated. |
| Source descriptions conflict with PDF | Incorrect golden outputs can certify wrong geometry. | Adjudicate against original PDF/rendering and retain unresolved status until decided. |

### 11.1 Owner decisions and remaining gates

1. **Approved 2026-12-12:** per-specialist implementation → behavioral qualification → integration.
2. The staged scope remains as specified: paragraph composition first; lists and footnotes are separate subsequent specializations.
3. The P1 table-observation capture-contract extension remains gated and requires separate owner authorization when Stage 4_T is ready. Stage 4_M must consume only archived character/geometry evidence and must not reopen PDFs.
4. The first figure profile's need for `get_image_info()` and extended drawing/paint capture remains evidence-dependent and is not authorized by this plan.

## 12. Prioritized execution checklist

1. Implement Stage 0's minimal probe/registry, result envelope, ID allocator and B builder.
2. Implement and qualify Stage 1 paragraph composition end-to-end. This is the first P4 production consumer and the first P4-ACC-06 gate.
3. Deliver list and footnote specializations separately.
4. Deliver Stage 4_M mathematical/scientific notation in the order and owner contexts defined in Part 24; qualify standalone, paragraph, list-item and table-cell content.
5. Deliver Stage 4_T table specialization with source-adjudicated fixtures; the P1/P2 table-attempt capture substrate is already present on this branch. Keep textbook mixed-content certification blocked until all Stage 4_M gates pass.
6. Deliver image, vector and figure-composition specializations in sequence, extending capture only for proven evidence gaps.
7. Deliver page regions/local order without absorbing P5 cross-page work.
8. Close each family independently with exact Luna-run evidence and a named profile. Do not claim global PDF support from a single successful family.

## 13. Review boundary

This plan is based on repository source, Part 20, Parts 15–19, the solution documents in `docs/chatgpt/ideas/solutions`, and the committed PyMuPDF exploration artifacts at the planning baseline. The owner-approved sequence is being implemented one specialization at a time. Behavioral tests are authored with each slice; execution/qualification remains with the designated test executor. The capture-contract changes identified above remain dependencies requiring separate owner authorization.


## 14. Producer-order clarification for table ownership and SD-18 — 2026-12-14

The specialization list and Stage 4_M/Stage 4_T certification sequence above do not mean that every table producer operation can wait until after TextFlow. The current V1 table vertical slice has an earlier ownership/reservation responsibility.

Verified in `tests/unit/pipeline/v1/specialists/test_table_vertical_slice.py`:

- `run_table_vertical_slice()` consumes the sealed P1 archive, P2 source index, baseline A/mapping report and captured page observations.
- It runs table candidate reconstruction and composes caller-selected table/row/cell owners into B.
- The integration test then invokes `TextFlowSpecialist` with `table_result.reserved_text_source_ids`, preventing cell-owned text spans from also being emitted as paragraph content.

Therefore, **P4 table topology and selected table/cell composition are an upstream producer pass that runs before Stage 1 TextFlow**. This does not mean Stage 4_T textbook table certification moves ahead of Stage 4_M. Keep the distinction explicit:

- **Early table owner production:** candidate topology and selected canonical cell owners needed for source reservation and downstream owner boundaries.
- **Later Stage 4_T certification:** mixed-content/table-family qualification, which remains gated on Stage 4_M across standalone, paragraph, list-item and table-cell contexts.

The SD-18 page map should be built after the early table producer has exposed its `TablePageResult` and before the planned Stage 1/PD-02 integration consumes page-level region traversal. This consumer integration is not present yet: current `TextFlowInput` has no page-map/traversal field. The target dependency order is:

`P1 → P2 → baseline A/B → P4 table topology/composition → SD-18 page map → Stage 1 TextFlow → Stage 2 lists → Stage 3 footnotes → Stage 4_M → Stage 4_T certification`.

This order does not create a cycle: table topology/composition is currently independent of SD-18 and Stage 4_M; SD-18 consumes the table result through a neutral region-input boundary; Stage 4_M consumes the completed page map and established owner contexts; Stage 4_T remains downstream.

The current implementation has not yet wired SD-18 into this sequence. Its builder still accepts only the P1/P2 `PageSpatialMap`, `TextFlowInput` does not yet accept the resulting map/traversal, and the `pipeline/v1` package does not yet provide a central orchestrator for the complete sequence. The table-to-SD-18 adapter, the handling of unselected table alternatives in traversal, and the future figure-owner input remain explicit design decisions; see SD-18 Section 12 and Part 24 Section 17.
