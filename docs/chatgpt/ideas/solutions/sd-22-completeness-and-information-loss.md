# SD-22 — Completeness and Information Loss

> **Solution Design — 2026-12-07**
>
> Preserve all information captured from a student's learning material, account for every relevant source observation, and make anything missing, unsupported, ambiguous or intentionally omitted visible. Completeness is established by reconciling source evidence with the canonical result—not by judging whether the reconstructed document merely looks plausible.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-22 — Completeness and Information Loss |
| Target contract | `docs/chatgpt/designs/canonical-document-contract-v1.md`, especially §§8–11 and 21 |
| Related solution | SD-21 — Source Fidelity and Provenance |
| Status | Solution design aligned to the CanonicalDocument contract; implementation and real-PDF behavioral qualification remain outstanding |
| Primary purpose | Prevent learning content and meaningful source details from disappearing during PDF reconstruction |
| Implementation | Design only; no production implementation is authorized by this document |

## 1. Purpose and practical meaning of completeness

Learning Platform turns students' PDFs into material that can support a useful learning experience. If a paragraph, equation, table value, diagram label, caption, link, or meaningful layout relationship disappears during processing, the resulting learning material can be incomplete or misleading.

The goal is therefore:

**Preserve every relevant piece of information that the source capture makes available; represent it correctly where the canonical model supports it; and explicitly account for anything that cannot be represented or established. Nothing is silently dropped.**

“100% completeness with zero information loss” is the required preservation objective, not an unconditional claim that every PDF can be perfectly interpreted. A PDF may contain content that PyMuPDF cannot expose, a font mapping may be unavailable, or a structure may be ambiguous. No downstream algorithm can recover information that was never observed or is not recoverable from the available source. In those cases, completeness means retaining all available evidence, identifying the limitation, and refusing to certify a stronger claim.

This is a learning-material preservation requirement. It is not a forensic archive, commercial-document audit, or universal PDF conformance project.

## 2. Governing design decisions

1. **The immutable extraction archive is the source of truth.** Use the initial PyMuPDF capture/source mould defined by the CanonicalDocument contract and SD-21. Do not run a second extraction pass to create a competing inventory.
2. **Completeness is evidence reconciliation.** Compare authoritative source inventories with their final dispositions and canonical targets. A plausible-looking page or a successful pipeline run is not proof of completeness.
3. **Preserve before interpreting.** Keep original observations unchanged. Reconstruction may group, specialize, normalize or relocate derived content, but must not replace the source observation.
4. **Every relevant source item must be accounted for.** It must have one valid final outcome under the applicable inventory contract. “Ignored”, “not useful” and “could not parse” are not implicit outcomes.
5. **Use the existing CanonicalDocument contracts.** Reuse `CompletenessReport`, source dispositions, source inventories, extraction coverage, failures, archive references, transformations and canonical bindings. Do not create a parallel completeness engine or a second raw-evidence store.
6. **Keep source preservation distinct from canonical representation.** Evidence can be preserved even when the current canonical vocabulary cannot represent it. Such a result is evidence-preserving but not necessarily projection-complete or certifiable.
7. **Do not turn unknown into absent.** Missing observations, unsupported facets, unresolved interpretation, extraction failures and genuinely absent content are different outcomes.

## 3. What “all information” means for learning material

Completeness must consider both the content itself and the details that make it understandable. The following are the relevant information families; they are inventories of evidence, not a requirement to create one canonical node for every low-level PDF object.

| Information family | Details that must remain available and be accounted for |
|---|---|
| Text and characters | Original text values, character/span boundaries, Unicode values exposed by capture, style/font attributes, whitespace, punctuation, superscripts/subscripts, and source locations |
| Mathematical content | Symbols, operators, scripts, grouping, fractions, roots, matrices, equation labels, inline/display context, and the original observations supporting reconstructed notation |
| Paragraphs and lists | Text membership, line continuity, item boundaries, nesting, indentation and sequence |
| Tables | Table bounds, rows, columns, cell boundaries, spans/merged cells, headers, cell text and rich content, and cell-to-source ownership |
| Figures and images | Image resources, each page occurrence/placement, dimensions and transforms, captions, labels, and available image/drawing evidence |
| Drawings and diagrams | Lines, paths, shapes, connectors, labels, relative placement and relationships that are actually supported by evidence |
| Page and reading context | Page identity, geometry, orientation, coordinate system, columns/regions, source order, reconstructed reading order and meaningful cross-page continuity |
| Source-provided metadata and interactions | Links/targets, annotations, widgets, bookmarks or other captured facets included by the declared extraction profile |
| Structural relationships | Ownership and associations among headings, paragraphs, equations, table cells, figures, captions and other elements, without inventing unsupported relationships |

Not every family applies to every PDF. The declared extraction profile and per-page capture coverage establish which facets were expected, observed, optional, unavailable or not applicable. The inventory must not be limited to text nodes: non-text evidence can carry essential learning information.

The original source evidence remains retrievable from the archive as defined in SD-21. The canonical representation carries typed content and references; it does not duplicate the archive.

## 4. Completeness model

Completeness is evaluated across four connected layers. They must remain separately visible in reporting.

### 4.1 Capture completeness

Did the initial capture establish the source identity, inspect the expected pages and capture the applicable evidence families?

- Use the extraction archive manifest, page outcomes, coverage declarations, warnings and failures.
- Distinguish a facet that was checked and absent from a facet that was not observed, unavailable, unsupported by capture, or affected by failure.
- A successful document-level capture status must not hide a failed page or an unobserved evidence family.
- Expected page count and page-level outcomes must reconcile with the source document and the declared capture scope.

Capture completeness answers: **What did we actually observe, and what could we not observe?**

### 4.2 Preservation completeness

Did all captured evidence remain intact and retrievable throughout processing?

- The original source observation remains unchanged in the immutable archive.
- Source references resolve to the correct extraction and page.
- Referenced binary assets remain available and their digests validate.
- Original geometry, coordinate basis, source order and native locator remain available where captured.
- Derived working structures cannot mutate or substitute for the original evidence.

Preservation completeness answers: **Did we keep everything that capture gave us?**

### 4.3 Projection completeness

Was each relevant source item represented in canonical content or given a valid, explicit non-representation outcome?

- Representable source content is carried into the appropriate typed canonical target.
- Meaningful transformations preserve input/output traceability and do not erase the original.
- Unsupported, unresolved, excluded or failed content remains explicitly accounted for and linked to its source evidence.
- The emitted hierarchy, ordering, ownership and relationships preserve the information needed to understand the content.
- Serialization, persistence, reload and downstream projection do not lose content or distinctions.

Projection completeness answers: **What happened to each captured item when we built the canonical document?**

### 4.4 Certification completeness

Does the result satisfy every mandatory requirement of its declared qualification profile?

Certification is profile-relative, as defined by the CanonicalDocument contract. A profile specifies required and optional facets and the conditions under which a result may be certified. Optional/unavailable outcomes remain visible; a required facet cannot be silently downgraded to optional.

A document can have complete source preservation while its canonical projection is partial or uncertified. This distinction is essential: retaining an unsupported diagram in the archive is better than dropping it, but it does not mean the diagram has been reconstructed into learning content.

## 5. Source inventory and accounting rules

### 5.1 Reuse authoritative inventories

Use the existing extraction evidence types and the CanonicalDocument inventory/reconciliation contracts. The inventory must be built from the immutable initial capture, not inferred from the final PageLayout or canonical tree.

For each supported evidence family, define the authoritative terminal accounting unit and its stable source identity. Examples include:

- Text: the contract's terminal `TextRunAtom`. Do not count its containing block/line and derived character/word projections as additional terminal text owners.
- Images: distinguish the image resource from each page occurrence. One resource may appear more than once; each occurrence and its placement must remain accounted for.
- Tables: account for table topology and cell ownership using the table-specific contract; do not mistake repeated text projections for additional source content.
- Drawings, links, annotations and widgets: use their own source identities and applicable reconciliation rules.
- Page/facet coverage: account for expected pages and evidence families even when no terminal content item was captured.

The same low-level observation may support multiple intermediate candidates. That does not create multiple final owners. Apply each evidence family's authoritative cardinality rule; do not blindly apply text-run cardinality to images, drawings, or other non-text evidence.

### 5.2 Exactly one final disposition per inventory item

Every authoritative inventory item must receive exactly one valid terminal disposition within its applicable reconciliation scope.

The canonical disposition vocabulary is reused:

- `represented` — the source item has a valid canonical target.
- `transformed` — the source item is represented through an explicit, traceable transformation.
- `excluded` — a named policy intentionally excludes it and records the reason.
- `unsupported` — the current processing capability cannot represent it.
- `unresolved` — it was captured but interpretation or ownership remains uncertain.
- `failed` / `extraction_failure` — capture or required processing failed.
- `absent` — the facet was checked and the source item/facet is genuinely absent.
- `unavailable` — the relevant source information could not be observed or retrieved.
- `not_applicable` — the facet does not apply to this source/profile.

These outcomes must not be collapsed into a generic “skipped” or “empty” status. A represented/transformed item must resolve to the correct target in the exact canonical snapshot. Excluded items must identify the policy and reason. Unsupported and unresolved items must retain source evidence references and diagnostics.

A disposition is an accounting result, not proof that the source content has been correctly understood. Certification separately evaluates whether each outcome is allowed for the declared profile.

### 5.3 Reconcile identities, not just totals

Counts are useful diagnostics but cannot prove completeness. A total of 100 source atoms and 100 dispositions can still hide one missing item and one duplicate.

Reconciliation must establish, for each authoritative inventory:

- every source identity is present in the disposition set;
- no source identity is missing;
- no source identity has more than one final disposition;
- no disposition refers to a foreign or unknown source identity;
- every represented/transformed target exists in the current canonical snapshot;
- target bindings resolve to the correct source extraction and page;
- family-specific ownership/cardinality rules hold.

Counts may summarize the result after identity-level reconciliation. They must not replace it.

### 5.4 Coverage is part of completeness

An empty inventory does not prove that a page or facet contains no content. For every expected page and required evidence family, the report must distinguish:

- checked and observed;
- checked and absent;
- partially captured;
- capture failed;
- unsupported by the capture capability;
- unavailable;
- not applicable;
- not checked / coverage unknown.

If a required page/facet has no trustworthy coverage declaration, completeness cannot be established for it. Do not infer “absent” from an empty result list.

## 6. Rules that prevent information loss during reconstruction

Apply these rules through segmentation, detection, resolution, verification, emission, canonical construction and persistence.

1. **Preserve the source mould.** Never mutate or replace original PyMuPDF observations. All processing works on derived structures.
2. **Start from evidence, not only recognized content.** The final accounting is reconciled against source inventories, not the subset of observations that a recognizer chose to classify.
3. **Do not silently filter.** Headers, footers, marginalia, repeated labels, small text, symbols, unusual fonts, annotations, or apparently decorative objects may contain learning-relevant details. Exclude only through an explicit policy and disposition.
4. **Do not flatten rich content to make it fit.** Preserve ordered prose/math composition, nested list content, table-cell rich content, figure labels/captions and other meaningful structure. For notation, preserve the joint grammar/geometry candidate graph, packed alternatives and non-contiguous source components. If the current canonical vocabulary cannot represent a case, preserve evidence and report unsupported/unresolved rather than substituting a lossy string.
5. **Preserve both source and logical context.** A source item may be moved into a paragraph, cell, figure or semantic group, but its original page, geometry, coordinate system and source order remain available.
6. **Preserve multiplicity and occurrence.** Do not collapse repeated image placements, repeated text, repeated labels or distinct occurrences merely because they share the same resource or value.
7. **Preserve sequence and continuity.** Joining lines, splitting paragraphs, resolving columns or continuing content across pages must not lose text, ordering evidence or the fact that a boundary was reconstructed.
8. **Do not invent missing information.** An ambiguous label, equation symbol, table cell, figure relationship or reading-order edge remains uncertain unless source evidence resolves it.
9. **Record meaningful changes.** Reuse existing transformation records for normalization, joining, splitting, correction, specialization, relocation and other changes that affect content or ownership.
10. **Verify the final artifact.** Reconcile after canonical emission and again after persistence/reload. A correct intermediate PageLayout does not prove the canonical snapshot or Book projection retained its information.
11. **Keep evidence and hypotheses distinct.** Reconcile source observations against the authoritative inventory once; separately disposition derived lexical candidates, geometric edges, grammar roots, joint constraints and structure alternatives. Candidate-edge counts are not source-atom counts. Rejected hypotheses must not erase their source observations.

## 7. Completeness checks and diagnostics

Use the existing `CompletenessReport`, findings, accounting and reconciliation model. PD-22 does not require a new report hierarchy or a universal percentage score.

The report/checks must answer the following practical questions:

| Check | Required question | Defect indicated |
|---|---|---|
| Source and page coverage | Is the intended source and every expected page/facet accounted for? | Wrong source, missing page, incomplete or unknown capture coverage |
| Evidence integrity | Can every referenced source observation and asset be retrieved and validated? | Archive, reference or asset loss/corruption |
| Inventory reconciliation | Does every authoritative source identity have exactly one valid terminal disposition? | Dropped, duplicated, foreign or unaccounted evidence |
| Canonical target validity | Does every represented/transformed item resolve to a valid target in this snapshot? | Emission, ownership or binding defect |
| Content preservation | Does the canonical value retain the captured content, including meaningful characters, symbols, formatting and rich content? | Truncation, substitution, flattening or normalization loss |
| Structure and context | Are hierarchy, cell/figure ownership, reading order, geometry and cross-page continuity preserved or explicitly unresolved? | Misassociation, reordering, misplaced or detached content |
| Unsupported/unresolved accounting | Are limitations visible, source-linked and allowed by the declared profile? | Hidden gaps or unjustified certification |
| Persistence/reload | Do the same content, relationships, dispositions and evidence bindings survive serialization and reload? | Snapshot or persistence loss |

Each finding should identify, as available, the affected source identity, page, evidence family, canonical target, processing stage, disposition and reason. It should help locate the earliest point at which the item ceased to satisfy its invariant:

- capture did not observe it;
- capture observed it but archive preservation failed;
- an intermediate stage omitted, changed or misassigned it;
- canonical emission did not carry it forward;
- persistence/reload or downstream projection lost it;
- the information is present but interpretation remains unresolved.

Do not add a standalone completeness percentage. A high percentage can hide the loss of one important equation or table value, and a single score cannot distinguish capture failure from unsupported interpretation. Report reconciled counts and specific findings by evidence family and disposition, alongside the separate status dimensions in the CanonicalDocument contract.

## 8. Fidelity versus completeness

Completeness and fidelity are related but not interchangeable:

- **Preservation completeness** asks whether every captured source item is still available and accounted for.
- **Content fidelity** asks whether represented values preserve what the source observation says.
- **Structural fidelity** asks whether content retains the correct grouping, order, ownership and context.
- **Projection completeness** asks whether each source item has a valid representation or explicit disposition.
- **Certification** asks whether those outcomes satisfy the declared profile.

A document with every source item marked `represented` can still be wrong if text was substituted, math was flattened, table cells were assigned incorrectly or reading order was invented. Conversely, an unsupported figure may remain fully preserved in the evidence archive while the canonical projection is correctly reported as partial.

No one status or count substitutes for these checks.

## 9. Validation and qualification

Validation must prove that relevant information survives actual PDFs through the complete applicable workflow. Follow CanonicalDocument EC-08 and EC-09 and SD-21; do not create a separate test framework.

| Test level | Required evidence |
|---|---|
| Unit / mechanics | Inventory/disposition set reconciliation; duplicate, missing, foreign and invalid-target detection; coverage/status distinctions; family-specific cardinality rules |
| Component / contract | Archive and asset retrieval/digest validation; typed source bindings; transformation trace; canonical target and hierarchy validation |
| Workflow / integration | Source inventory and dispositions remain consistent across segmentation, detection, resolution, verification, emission and canonical construction |
| End-to-end / real PDF | Representative actual PDFs traverse the relevant production path; independently established expected content and structures are compared with canonical output |
| Persistence / consumer | Canonical serialization, reload and in-scope Book projection preserve content, ordering, relationships, dispositions and source bindings |
| Regression | Every demonstrated omission, duplication, truncation, flattening, misassociation or persistence loss has a source-backed fixture and behavioral assertion |

The real-PDF corpus must include applicable examples of:

- ordinary prose, multiple columns, headers/footers and marginal content;
- mixed inline prose and mathematics, including scripts, operators and grouped expressions;
- tables with merged cells, multi-line cells, nested/rich cell content and equations;
- figures, diagrams, image occurrences, captions and labels;
- repeated resources/occurrences, annotations, links and other captured non-text facets;
- page breaks, continued paragraphs/tables and cross-page structures;
- ambiguous, unsupported and failed capture cases.

For each fixture, expected results must be independently established from source evidence and visual inspection where placement/grouping matters. Do not derive expected output from the current implementation and call it ground truth. Assertions must compare actual content and relationships—not only node counts, type presence, successful method calls, or LaTeX existence.

A qualification report records fixture/source identity, expected-result provenance, evidence families covered, assertions, exact commands, environment, exit status, actual results, skips/deselections, failures and remaining unverified cases. Tests designed or authored but not executed must be reported as such. A partial fixture set does not justify a universal 100% claim.

## 10. Lifecycle responsibilities

| Stage | Completeness responsibility |
|---|---|
| Capture | Establish source identity, expected pages/facets, immutable observations, coverage and explicit capture outcomes |
| Archive | Preserve observations and assets with resolvable references and validated digests |
| Segment / detect | Retain source membership; do not narrow the inventory to recognized candidates |
| Resolve | Preserve all source ownership while grouping, specializing, joining, splitting or relocating; record meaningful changes |
| Verify | Check content, structure, coverage and family-specific source accounting against the source mould |
| Emit / structure | Produce typed canonical content and valid evidence bindings; explicitly account for unsupported/unresolved/excluded items |
| Completeness / certification | Reconcile every authoritative inventory and evaluate profile preconditions without collapsing status dimensions |
| Persistence / Book | Recheck the selected snapshot and ensure the downstream projection does not silently omit canonical content or its dispositions |

Completeness is not a final “cleanup” stage. Each stage must preserve the evidence and ownership required for the next stage to account for the same source items.

## 11. Scope decisions

| Classification | Decision |
|---|---|
| **Required now** | Use authoritative capture inventories and coverage; preserve original evidence; define terminal accounting units per evidence family; exactly-once final dispositions; identity-level reconciliation; explicit non-representation outcomes; content/structure checks; post-persistence verification; profile-relative certification |
| **Existing capability to reuse** | Extraction archive and manifest; source evidence models and references; coverage/warnings/failures; asset digests; transformations; canonical source dispositions; `CompletenessReport`; source inventories, accounting and reconciliation; `ExtractionBinding`; canonical structural/content validation |
| **Small extension seam** | Where a captured evidence family lacks an authoritative inventory or terminal accounting rule, define that family-specific rule when the concrete source capability is qualified. Preserve source evidence meanwhile; do not create a generic object graph or universal atom abstraction |
| **Deferred** | A global numeric completeness score; universal PDF-object inventory beyond the declared capture profile; automatic semantic correctness scoring; OCR or image understanding expansion; generalized repair/recovery workflows; per-function event logging; forensic authenticity or signature analysis |
| **Rejected** | Treating a successful parse, non-empty canonical tree, matching item counts, or visual plausibility as proof of completeness; silently dropping unsupported items; flattening content to fit; copying raw evidence into canonical nodes; running a second PyMuPDF pass to create another baseline |

A future evidence family needs a dedicated inventory rule when it is brought into the supported extraction profile. This is a bounded evolution point, not a reason to build a universal inventory engine now.

## 12. Relationship to SD-21 and CanonicalDocument

SD-21 establishes the preservation baseline: the original PyMuPDF capture remains immutable, source observations remain retrievable, transformations are traceable, and canonical content binds back to source evidence.

SD-22 adds the accounting discipline that answers: **Has every relevant captured item been carried forward or explicitly accounted for?**

The CanonicalDocument contract already provides the core mechanisms:
- §§8–9: authoritative evidence, source ownership, transformation provenance and terminal dispositions;
- §10: separate capture, projection, structural validation, reconciliation and certification statuses;
- §11: deterministic serialization, immutable snapshots, reload and integrity rules;
- §21: immutable source mould and mandatory real-PDF behavioral qualification.

SD-22 does not replace or duplicate those mechanisms. It makes their use mandatory for completeness and information-loss prevention.

## 13. Design conclusion

The simplest reliable way to prevent information loss is to preserve the initial source evidence and reconcile every authoritative source item against the final canonical result. Every item must either be represented correctly with a valid source binding or remain explicitly accounted for as excluded, unsupported, unresolved, failed, unavailable, absent or not applicable under the declared profile. Coverage must establish what was actually checked, and validation must prove that content and relationships survive the complete workflow and persistence.

**The system must never claim “100% complete” because the output looks complete. It may claim completeness only for a declared profile when source coverage, evidence preservation, identity-level accounting, canonical projection and required behavioral qualification all pass. Where evidence is missing or interpretation is unsupported, the honest and useful result is an explicit, source-linked limitation—not silent information loss.**

Validation status is **designed, not executed**. Implementation and real-PDF behavioral qualification remain outstanding.


## 14. Adversarial review addendum — PyMuPDF coverage and information-loss accounting

**Review date:** 2026-12-06  
**Review disposition:** Revised; implementation remains unauthorized.

The existing reconciliation model is sound, but an implementation could still report completeness after collecting only the easiest text/layout outputs. Completeness must be tied to a declared capture profile and the actual PyMuPDF observation families collected. An empty API result, a successful page parse, or a high-level Markdown/JSON output is not a complete inventory.

### 14.1 Capture-profile coverage matrix

For each expected page and each applicable family, record the exact outcome of the initial capture. Use the existing page/facet coverage and outcome contracts; this is a coverage checklist, not a new universal object schema.

| Evidence family | PyMuPDF APIs that may contribute | Completeness trap to prevent |
|---|---|---|
| Page/source context | `Document.page_count`, page boxes/rotation/transformation properties, metadata, page labels | A page count does not prove every page was successfully observed; PDF page index and printed page label differ |
| Text and characters | `Page.get_text("rawdict")`, `Page.get_texttrace()`, TextPage extraction modes | Plain text or Markdown can omit character-level geometry/style and may reorder text |
| Paint order / visibility | `Page.get_bboxlog()`, `Page.get_texttrace()`, `Page.get_drawings()` sequence information | Text can be hidden, overprinted or clipped; a text record does not prove visible presentation |
| Tables | `Page.find_tables()`, layout JSON/Markdown where enabled, text and drawing observations | No candidate is not proof of no borderless/irregular table; a candidate is not proof of valid topology |
| Images | `Page.get_image_info()`, `Page.get_images(full=True)`, `Document.get_page_images()`, image extraction APIs | Referenced resources and displayed occurrences are different inventories; repeated placements must not collapse |
| Vector graphics | `Page.get_drawings(extended=True)`, drawing-related raw-dict output when enabled | A missing vector block may mean the relevant collection flag/path was not enabled; paths are not semantic diagram objects |
| Fonts and glyphs | `Page.get_fonts()`, `Document.get_page_fonts(full=True)`, `Document.extract_font()`, `Page.get_texttrace()` | Referenced font resources can be unused; missing font bytes or Unicode mapping does not prove missing visible text |
| Links/navigation | `Page.get_links()`, `Document.get_toc()`, `Document.get_page_labels()` | Text extraction does not account for links, destinations, outline entries or printed/logical page labels |
| Annotations/forms | `Page.annots()`, `Page.widgets()`, `Document.get_form_fields()` | Annotation and widget content may be separate from page text and may or may not appear in a render |
| Embedded/optional content | `Document.embfile_names()` / related embedded-file APIs; `Document.get_layers()`, `get_ocgs()` and page object APIs where relevant | Embedded files and optional-content layers are separate facets; inactive layer content may be absent from the default visible rendering |
| Higher-level layout views | `Document.to_json()`, `to_markdown()`, `to_text()`, `to_chunks()` | These are derived projections and cannot replace family-specific source inventories or independent validation |

Only families included in the declared learning-material capture profile are mandatory for that profile. However, the profile must be explicit and stable for a run; it cannot be retroactively narrowed because a family was difficult to capture. When the capture profile excludes a family, the exclusion and its reason remain visible. When a family is applicable but unsupported/unavailable, that is not `absent`.

### 14.2 Distinguish resources, occurrences and semantic owners

The inventory rules must preserve these cardinality distinctions:

- **Images:** one image resource may have zero, one or many displayed occurrences. `get_images()` / `get_page_images()` list referenced resources; `get_image_info()` reports displayed image occurrences. Account for the resource and each occurrence under separate family rules.
- **Fonts:** a page font-resource list may be a superset of actual text uses. Use text spans/traces to account for actual use occurrences; do not count each resource as visible text or infer that a resource is used merely because it is referenced.
- **Text:** preserve the canonical contract's terminal text atom as the authoritative text accounting unit. Raw-dict character/span/line projections and text-trace records are supporting observations, not extra independent terminal content owners.
- **Drawings:** distinguish path/paint observations from the semantic components they may support. Multiple path records can compose one diagram component, and one path may have no learning-semantic role.
- **Navigation and annotations:** account for links, outline items, annotations, widgets and page labels separately from ordinary text content. Do not merge them into text counts.
- **Tables:** table candidates, topology and cell text are related evidence. Apply the table-specific ownership/cardinality contract; do not count candidate rows/cells and their text projections as duplicate source atoms.

### 14.3 Rules for negative and incomplete results

An empty list is evidence of absence only when the relevant API family was executed successfully with qualified settings and the source profile establishes that the API is capable of detecting the feature in that case.

- Empty `find_tables()`: not evidence that no table exists.
- Empty `get_images()`: not evidence that no visible image exists if inline images, unsupported display constructs or capture limitations are possible.
- Empty `get_image_info()`: not proof that no image-like visual content exists; vector drawings and rasterized page content are different families.
- Empty `get_text()`: not proof that a region contains no text; it may be image-only, clipped, hidden, unsupported or affected by font mapping.
- Empty `get_page_fonts()`: not proof that visible text has no font resource or that text is absent.
- Empty TOC/outline: not proof that the document has no logical sections or index-like content.
- No annotations/widgets: valid absence only after the applicable page inspection completed successfully.
- Missing API output, raised exception, unsupported format, incomplete page, unavailable font/image buffer or uncollected optional-content layer: record the specific failure/unavailable/unknown state, never `absent`.

The same principle applies to high-level `to_json()`, `to_markdown()` and `to_chunks()`: missing content in a derived projection is a projection gap until source-family evidence establishes whether the content was absent, not observed or lost.

### 14.4 Required completeness tests for PyMuPDF behavior

Extend §9's fixture matrix with these source-backed cases:

1. A referenced image resource that is not displayed, plus a displayed inline image whose xref cannot be resolved.
2. One image resource displayed multiple times with different transforms, including repeated/overlapping placements.
3. A referenced-but-unused font and a font used by text; missing/non-embedded font program; Type 3 or outlined lettering where applicable.
4. Hidden/ignored text, overprinted text, text covered by a later image/path, and text whose visual appearance differs from extracted Unicode.
5. A borderless table, adjacent tables, a false/zero-cell table candidate, merged cells, and multi-line/rich cell content.
6. A diagram composed from vector paths, raster images and separate labels, including a label whose association remains unresolved.
7. A PDF with links, outline entries, page labels, annotations and widgets, verifying that these facets are counted independently of text.
8. Optional-content layers with content hidden in the default view, plus renders with annotation visibility both enabled and disabled where relevant.
9. A rotated page and non-default CropBox with clipped text/image extraction, verifying coordinate and coverage declarations.
10. A page/family API failure and a page that was never captured, verifying that neither becomes an empty successful inventory.
11. A high-level layout output that omits or changes source content while the lower-level evidence remains present.
12. Serialization/reload and downstream Book projection, verifying that every final disposition and target remains identity-resolved.

For each test, assert source identity and occurrence-level reconciliation, not just aggregate counts. Independently inspect the original page when visibility, clipping, ordering or semantic ownership is part of the expected result.

### 14.5 Profile-relative certification guard

A completeness result must identify the exact capture profile/version, PyMuPDF/MuPDF build, API families/parameters used, pages successfully observed, and uncollected/failed/unavailable facets. Certification may claim only the facets that the profile actually requires and that have passed the corresponding evidence, projection and behavioral checks.

A profile with text-only capture cannot certify complete preservation of figures, drawings, links, annotations, widgets or other non-text learning information. A profile that collects every listed API still cannot claim semantic correctness without the independent real-PDF qualification required by EC-08/EC-09.

**References:** [PyMuPDF Page API](https://pymupdf.readthedocs.io/en/latest/page.html), [TextPage API](https://pymupdf.readthedocs.io/en/latest/textpage.html), [Document API](https://pymupdf.readthedocs.io/en/latest/document.html), [Functions and paint-order APIs](https://pymupdf.readthedocs.io/en/latest/functions.html), [PyMuPDF change log](https://pymupdf.readthedocs.io/en/latest/changes.html). Documentation checked 2026-12-06; exact pinned-version behavior and the declared capture profile govern qualification.

### 14.6 Review completion

The completeness contract now makes API-family coverage explicit, separates resources from occurrences and semantic ownership, and blocks false absence claims from empty or unavailable API results. It remains deliberately profile-relative and reuses the canonical inventory, disposition and certification mechanisms rather than introducing another completeness engine.

## 14. Joint notation evidence and information-loss accounting — EQB-07

For notation reconstruction, maintain two different ledgers:

1. **Source-observation accounting:** every authoritative text/path/image/trace observation receives exactly one terminal source disposition under the capture profile and canonical owner contract.
2. **Derived-hypothesis accounting:** every lexical alternative, grammar root, geometric candidate edge, joint constraint, structure alternative and solver work item is retained or dispositioned as accepted, rejected with reason, unresolved, or not evaluated because a named resource bound was reached.

Do not add candidate-edge counts to source-atom counts or treat a rejected candidate as a rejected source observation. A single source stroke may support several competing separator hypotheses; the source stroke remains one preserved observation. A single source atom may appear in nested nodes or alternative packed structures without being multiply owned in the enclosing canonical sequence.

A completeness finding for a notation structure must identify the affected source components, the missing/contradictory grammar or geometric evidence, the solver stage/limit, and whether the content remains represented as a partial/unresolved notation artifact. It must never infer completeness from a rendered string or from a successful text-only parse.

## 15. Oracle completeness is not source-atom completeness — EQB-09

The source-oracle builder's complete token/source inventory is necessary but does not establish a semantic parse. Keep four independent ledgers: (1) immutable source observations and source-atom/token coverage; (2) P1/P2 correspondence and unresolved/ambiguous source bindings; (3) derived lexical, grammar, geometry and structure hypotheses with accepted/rejected/unresolved dispositions; and (4) human-adjudicated expected semantic alternatives and their fixture/reviewer provenance.

A case is not semantically qualified because its source atoms are accounted for, its PDF was generated, or its source text resembles an equation. Likewise, an AI recommendation, owner-reported working result, draft expected_outcome, or construct-candidate record is not an approved parse.

For the 44-case suite, account for every case in each ledger. Keep cases with missing canonical_owner_path outside owner-context qualification while preserving them in source coverage. Keep imported-LaTeX cases without a rendered PDF/P1/P2 capture in source-only status; a different PDF fixture is not a substitute. A corrected fixture creates a new revision and new source hashes. Do not silently remove fixture-defect cases or count them as recognizer failures.
