# 19 — Pipeline V1 P4: Table Reconstruction Design Review

> **Review baseline:** \`feat/dev_canonical_model_impl_p4\` at \`538879cd81d441f22da9d37e46cd4eb82ede2ebf\`  
> **Review date:** 2026-12-13  
> **Scope:** SD-10/SD-11/SD-12, the table exploration harness and test corpus, and the V1 P0/P1/P2/mapper/specialist contracts.

## 1. Executive decision

Proceed with table reconstruction as a P4 family specialist, but do not begin by adding a table detector to the mapper or by converting \`Table.extract()\` into canonical cell strings.

The existing solution designs establish a sound three-part ownership model:

1. **SD-10:** logical table regions, component boundaries, edge support and local orientation.
2. **SD-11:** native row/column/cell topology, positional slots, spans and header topology.
3. **SD-12:** source-observation-to-cell ownership, mixed cell content, cell-local sequence and completeness/discrepancy accounting.

Keep these as separate, typed intermediate results. The final specialist contributes qualified table nodes to the shared CanonicalDocument B. It never mutates the sealed archive or baseline A.

**Implementation is blocked on one important prerequisite:** current V1 P1 does not capture \`Page.find_tables()\` results. The table exploration artifacts and the older \`.pdf.pymupdf\` sidecars are not part of the V1 \`CaptureArchive\`. A P4 specialist must not reopen the PDF or call PyMuPDF itself. Add table-attempt capture to P1 before implementing the specialist.

## 2. Current-state assessment (verified)

### 2.1 Design and evidence assets

The following designs were reviewed:

- \`sd-10-table-detection-and-boundary-reconstruction.md\`
- \`sd-11-table-topology-reconstruction.md\`
- \`sd-12-table-cell-content-reconstruction.md\`

They correctly distinguish source observations, native algorithm output, derived assessments and canonical representation. They also explicitly reject false-positive promotion, grid regularization, inferred content, silent cell assignment and convenience-export canonicalization.

The test corpus contains eight PDFs: one outline/contents document and seven page-content samples. The independent English descriptions are a first transcription baseline, not a fully adjudicated golden oracle. The existing adjudication file \`p4_stage2_chem_p12_adjudication.json\` adjudicates a numbered assessment sequence on a non-table page; it is a useful negative/control example, not table ground truth.

The legacy source-observation sidecars under \`docs/chatgpt/testdata/*.pdf.pymupdf\` were captured with PyMuPDF 1.28.2. They contain geometry, text, drawings, images, fonts, links, annotations and bbox-log evidence, but no table-attempt or table-topology records. They are complementary source evidence, not a substitute for the new P1 archive.

The table exploration v4 artifacts are PyMuPDF 2.2 focused runs for \`a2_p09\`, \`a2_p19\` and \`chem_p12\`. They provide useful attempt comparisons, but are not yet a complete adjudicated corpus.

### 2.2 Exploration script

\`scripts/explore_pymupdf_tables.py\` is correctly described as an investigation tool, not a production detector. It:

- materializes TableFinder/Table values while the page is alive;
- keeps attempts separate with their requested and effective arguments;
- preserves \`None\` cell slots, rows, cells, headers, extraction strings and optional refined placements;
- records PyMuPDF/runtime information and per-operation failure states;
- captures lightweight source context and layout-analysis projections.

The script's default \`focused\` profile runs six useful comparisons. Its \`full\` profile deliberately probes a much wider strategy/tolerance matrix. Keep that broad mode for controlled investigation only. Do not transplant the full matrix into P1 production capture.

The source context recorded by this script is mostly counts for raw text, drawings and image information. It does not replace the full page source observations. Continue pairing it with the independent source-observation capture or, preferably, the V1 archive once P1 table capture is implemented.

### 2.3 Empirical examples from checked-in artifacts

The current 2.2 focused artifacts demonstrate why attempts must remain separate:

| Fixture | Attempt | Result | Design consequence |
|---|---|---|---|
| \`a2_p09\` | layout-enabled default | 2 candidates | Default does not recover all four source tables. |
| \`a2_p09\` | pure \`lines\` | 4 candidates | Alternate can recover additional candidates; it is not a replacement for default. |
| \`a2_p09\` | refined pure \`lines\` | one candidate changes from 4×3 to 14×6 | Refinement can materially alter topology and must remain a separate derived attempt. |
| \`a2_p19\` | layout-enabled default | one 51×13 page-spanning candidate | A successful, large candidate can be over-merged. |
| \`a2_p19\` | pure \`lines\` | one 10×2 candidate | A different strategy finds a different region; neither attempt establishes the complete source inventory. |
| \`chem_p12\` | all six focused attempts | zero candidates | Consistent with its adjudicated numbered assessment content; useful as a negative/control page, not proof that all zero-result pages are table-free. |

These results are observations about the checked-in artifacts and their recorded runtime/configuration. They do not establish detector precision/recall across the corpus or source correctness without visual adjudication.

### 2.4 V1 P0, P1, P2 and mapper

**P0 / canonical baseline**

- The authoritative architecture is immutable baseline A plus one specialist-built B.
- The mapper is a mechanical projection of the sealed capture observations; it must not classify table semantics or perform a second PDF extraction.
- The mapper currently maps page and document metadata, while text/native observations outside its narrow contract remain explicitly unsupported/pending.
- No table-specific mapper change is justified. Table interpretation belongs in P4.

**P1 / capture**

- \`pyproject.toml\` targets PyMuPDF \`>=2.2,<2.3\`.
- The V1 profile is version 2. It declares geometry/text and optional layout-list, metadata, navigation, image, drawing, link, annotation, widget, texttrace and bboxlog facets.
- \`PyMuPDFPageCaptureWorker\` captures rawdict text, image resources/occurrences, drawings, links, annotations, widgets, texttrace and bboxlog.
- It does not call \`Page.find_tables()\`, and there is no \`tables\` facet in the V1 profile.
- The P1 design document mentions table capture when describing legacy code to inspect, but that is not evidence that the current V1 worker implements it.

This is the first implementation change required.

**P2 / observation inventory**

- P2 builds an archive-derived \`SourceObservationIndex\` and reverse resolver.
- Its current entry kinds are source addresses, assets and non-empty facet collections.
- It intentionally does not define family terminal units.
- Table attempt collections should initially be indexed as page-scoped facet-collection evidence. Native candidates, cells and cell slots are derived algorithm results, not original source observations and must not be fabricated as \`SourceAddress\` values.

No table-specific terminal accounting belongs in the P2 index.

**P4 / specialists**

- The current shared specialist contracts support page-scoped results, source dispositions, transformations and findings.
- The registry supports page-level probes and execution.
- Text flow currently emits canonical text from source spans, with explicit reservation behavior for some other families (notably list content).
- No table specialist or table ownership reservation currently exists.

Table/text ownership coordination is therefore a required P4 integration concern, not just a new standalone class.

### 2.5 Canonical table model gap

The current V1 model has \`TablePayload(layout, header_row_count)\`, \`TableRowPayload(is_header)\` and \`TableCellPayload(row_span, column_span, is_header, alignments)\`.

The graph supports table → row → cell, and cells can contain block/inline content such as equations, links, lists and figures. However, the typed payloads do not currently express:

- explicit row and column slot indexes for irregular topology;
- discontiguous region components and their source-supported relationship;
- a component-local coordinate frame/transform;
- missing versus empty versus unresolved cell-slot state;
- external and multi-level header structures beyond a simple header-row count;
- per-cell completeness and native/source discrepancy state;
- direct form-field children or a typed cell relationship to annotations/widgets.

Do not fill these gaps by placing an undocumented schema inside \`DocumentElement.metadata\`. Add narrowly scoped typed model fields/relations only after the Stage 4 contract and test cases settle their exact semantics.

## 3. Strengths and weaknesses

### Strengths to preserve

1. The SD-10/11/12 ownership boundaries are explicit and avoid a monolithic detector/reconstructor.
2. Native attempts are treated as versioned hypotheses, not source facts.
3. The design distinguishes positional row slots from the flattened \`Table.cells\` sequence.
4. \`None\`, empty geometry, empty text, unavailable content and extraction failure are not conflated.
5. The source corpus includes conventional tables, a complex periodic chart, shared cells, formulas, graphical symbols and negative controls.
6. V1 archive, source index, baseline mapper and specialist contracts provide the right immutable-evidence and lineage foundation.

### Weaknesses / root causes

| Gap | Root cause | Consequence if left unresolved |
|---|---|---|
| No V1 table capture | P1 profile/worker omit \`find_tables()\` | P4 would have to re-open the PDF or would have no native attempt evidence. |
| Source corpus is not table-adjudicated | Descriptions are provisional; only one existing P4 adjudication concerns a non-table page | Candidate precision/recall and topology tests could encode detector output as ground truth. |
| No table ownership reservation | Text flow runs independently of table regions | The same text spans can become paragraphs and table-cell content, creating duplicate or contradictory ownership. |
| Canonical payload is too small | Current table payload models only broad layout/header count and cell spans | Irregular slot position, components, external headers and completeness cannot be represented explicitly. |
| Generic source disposition is insufficient for topology slots | P2 indexes capture observations, while row/cell slots are derived from native attempts | Treating a cell slot as an original source observation corrupts provenance and accounting semantics. |
| Mixed content has incomplete typed coverage | Table cells can contain common blocks/inlines, but not all interactive/native objects as direct typed children | Widgets/annotations risk being dropped, flattened or misrepresented. |

## 4. Target design

### 4.1 Evidence flow and ownership

1. **P1 capture:** capture one mandatory native baseline table attempt per page and any explicitly requested, source-motivated alternate/derived attempts. Materialize every result while the owning page is alive.
2. **P2 index:** expose the table-attempt collection and its page/facet coverage through the existing archive-derived index. Do not create one index entry per candidate/cell.
3. **P4 region analysis (SD-10):** establish source-table inventory/adjudication, logical table identity, page-local region components, edge support and local orientation. Retain false-positive, partial and unresolved candidates.
4. **P4 topology (SD-11):** preserve each attempt's row-major \`rows[].cells\` slot arrays, flattened \`Table.cells\`, header data and optional refined placements independently. Select no topology unless the source evidence supports it.
5. **P4 content (SD-12):** associate original text/drawing/image/link/annotation/widget observations with supported cells; compose mixed content and order; compare against native \`Table.extract()\`; account for every in-scope cell/content unit.
6. **Canonical B:** add table/row/cell elements only for supported structures. Preserve unresolved alternatives and complete native attempt records in the P4 stage artifact. Reconcile B directly against A and the archive.

The table specialist must not mutate A or archive observations.

### 4.2 P1 capture contract changes

Add an optional page-scoped \`tables\` facet to the V1 capture profile and worker. Bump the profile version (currently 2) when the new attempt data changes the capture identity; do not rewrite old archives.

The P1 capture result should contain typed, JSON-serializable records for:

- attempt ID, attempt family (\`BASELINE\`, \`ALTERNATE\`, \`DERIVED\`, or \`PARAMETER_PROBE\`), exact PyMuPDF/MuPDF version and effective arguments;
- attempt status, error/diagnostic information and table count (where available);
- each candidate's bbox, row/column counts, ordered row records, row bboxes and row slot arrays including \`None\`;
- flattened \`Table.cells\` in its exact returned order;
- header bbox, header cell bounds, names and \`external\` state;
- native \`extract()\` projection including null/empty strings;
- optional \`placements\`, \`header_rows\`, \`section_rows\`, HTML/Markdown projections with explicit AVAILABLE / NOT_POPULATED / UNAVAILABLE / FAILED status.

Materialize all PyMuPDF table objects before page close. Never serialize live TableFinder/Table objects.

**Attempt policy:** default \`find_tables()\` is the mandatory baseline. Alternate strategies are bounded and require an explicit source-evidence hypothesis or caller request. Use \`lines_strict\` for a demonstrated misleading-rectangle case, \`text\` for a demonstrated borderless alignment case, and independent horizontal/vertical strategies only where the source construction motivates them. Preserve \`union\` and \`refine\` as separate derived attempts when requested. Record virtual \`add_lines\`/\`add_boxes\` inputs as derived detector inputs, never source drawings. Do not run the exploration script's full matrix in production.

P1 remains the only owner of PyMuPDF calls. P4 consumes the archived attempts and may not call \`find_tables()\` or reopen the PDF.

### 4.3 P2 inventory changes

Reuse the current \`facet_collection\` mechanism for the page-level table-attempt collection. The facet coverage must distinguish observed, checked-absent, partial, capture-failed, unsupported, unavailable and not-checked using the existing \`FacetStatus\` vocabulary.

P2 must not:
- treat a zero-candidate attempt as proof that no source table exists;
- turn native candidate/cell/slot indexes into source addresses;
- count baseline, alternate, union and refine outputs as independent source observations;
- implement cell terminal accounting.

P4 owns the derived table-region, topology-slot and cell-content terminal units and their lineage.

### 4.4 P4 specialist contracts and dependency ordering

Use one cohesive table family package initially; avoid separate services or a generic table framework. The implementation should introduce typed intermediate records for:

- **Attempt/candidate provenance:** references to exact archived attempt and candidate identity.
- **Logical region and components:** logical table identity, one or more page-local components, four independently supported edges per component, coordinate frame, local transform and source evidence references.
- **Topology alternatives:** native attempt identity, row/column counts, row-slot arrays, flattened cell sequence, headers, placements and topology disposition.
- **Cell slot:** deterministic derived identity, row/column position, geometry state, span hypothesis and topology owner. Preserve \`None\` as a missing geometry slot; do not invent a cell rectangle.
- **Content assignment:** source observation ID, candidate cell owner(s), evidence, ownership disposition and any exact character partition/split lineage.
- **Cell content:** ordered typed references to text, equations, lists, figures/images, graphics, links, annotations and widgets, retaining each underlying source address/resource/placement.
- **Completeness/discrepancy:** per-cell relevant modality coverage, unassigned/crossing observations, native extraction comparison and unresolved material conflicts.

The existing generic \`SourceDisposition\` remains appropriate for addressable source observations. It is not sufficient by itself to represent derived topology slots. Add a table-specific slot disposition rather than pretending a derived slot is a source observation.

**Text-flow integration is a hard dependency.** A table region/topology preflight must identify text spans reserved for table ownership before TextFlow emits ordinary paragraphs. The final cell-content composition can then consume qualified outputs from text/math/list/figure specialists. Do not run a late table specialist that duplicates paragraphs already emitted from the same spans. The coordinator should express this as a dependency/plan artifact, not as hidden mutation or ad hoc deletion of text nodes.

The exact split between preflight and final composition can be one specialist with two explicit operations/results or two tightly scoped table components. Prefer the smallest design that fits the existing page-specialist orchestration; do not create another CanonicalDocument.

### 4.5 Canonical B model changes

Extend the typed V1 table contract only where a test requires it. At minimum, resolve:

- stable row/column slot coordinates for emitted cells;
- row/column spans without changing native slot arrays;
- explicit table region components and their local orientation mapping;
- a representation for external/multi-level headers that does not force them into the first body row;
- typed completeness/discrepancy state or an explicit relationship to the specialist result;
- typed cell relationships to form widgets and annotations when they are source-supported.

Do not materialize fake cell nodes for \`None\` slots. Keep native positional arrays and unresolved slot dispositions in the specialist artifact. An observed empty cell may be a real cell element with geometry and no content; a missing \`None\` slot is not that. Preserve merged-cell content once and use span/index metadata to relate it to covered positions.

The table element's enclosing bbox must not replace discontiguous component geometry. A component's local transform must not rewrite original page-space bounds. For mixed content, reuse existing typed canonical elements (text segments, equations, lists, figures/images, graphics and links) where their contracts fit; keep annotations/widgets as separate native objects with typed cell relations until a canonical element type is justified.

## 5. Minimal implementation sequence

| Order | Change | Owning phase | Exit condition |
|---:|---|---|---|
| 1 | Adjudicate source tables and negative controls against rendered PDFs; add table-specific review records | Design/testdata | Source inventory and boundary uncertainties are explicit. |
| 2 | Add typed table attempt capture and a \`tables\` facet to P1; bump capture profile version | P1 | Baseline and requested attempts survive archive seal/reload; failure/absence semantics are tested. |
| 3 | Verify P2 indexes the table collection and resolves it to the archive | P2 | Stable archive/facet identity; no fabricated per-cell source IDs. |
| 4 | Add table region/topology preflight and text-flow reservation contract | P4 | Table text is not also emitted as unrelated paragraphs. |
| 5 | Implement topology alternatives and cell-slot accounting | P4 / SD-11 | Merged, missing, empty, irregular and header cases remain distinct. |
| 6 | Implement source-backed mixed cell content and discrepancy accounting | P4 / SD-12 | Text and non-text ownership is complete or explicitly unresolved. |
| 7 | Extend canonical typed table payloads and B-to-A reconciliation | Canonical model / P4 | Round-trip and provenance invariants pass. |

Do not modify legacy \`pipeline/document/\` code. Do not add table semantics to the P0 mapper. Do not create a separate persistence subsystem.

## 6. Corpus and test strategy

### 6.1 Existing real-PDF fixtures

Use the existing corpus as source material, not as an already-qualified golden oracle:

- **Positive table candidates:** \`a2_p09.pdf\` (Tables M–P, including formulas and graphical symbols), \`a2_p19.pdf\` (Tables JJ–LL), \`t_quantities.pdf\` (shared units/cells), and \`t_periodic.pdf\` (main and detached chart regions).
- **Negative/control pages:** \`e_equations.pdf\`, \`bigler_p314.pdf\` and \`chem_p12.pdf\`. Their framed or aligned content must not be promoted to semantic tables merely because a native attempt returns a candidate.
- **Separate document structure:** \`00_Contents.pdf\` is an outline/contents control, not a data-table fixture.

Before strict assertions, render and adjudicate every positive/negative source region. In particular, the source descriptions explicitly identify provisional gaps in exact periodic-table masses/group coordinates and graphical symbol shapes; preserve those gaps as open qualification items.

### 6.2 Generated structural fixtures

Add controlled PDFs for:
- fully ruled and partially ruled tables;
- borderless text-aligned tables;
- misleading rectangle borders where \`lines_strict\` is relevant;
- independent horizontal/vertical construction strategies;
- multiple adjacent tables and framed non-table panels;
- merged cells, \`None\` slots, true empty cells and ragged rows;
- internal, external and multi-level headers;
- discontiguous components and locally rotated tables;
- mixed text, equations, lists, drawings, images, links, annotations and form widgets;
- text/drawing/image observations crossing cell or table boundaries;
- malformed/zero-cell/failed native candidates.

Keep tests split by responsibility: attempt capture, topology preservation, cell ownership, mixed content, completeness, and final B-to-A reconciliation. Generated fixtures isolate algorithm behavior; real PDFs validate generalization.

### 6.3 Required invariants

1. A is byte/digest-stable before and after every table specialist run.
2. The archive is the only source of table attempts and source observations.
3. Attempt identity includes runtime and effective configuration.
4. Baseline, alternate, union and refinement outputs remain independently inspectable.
5. A zero-result attempt is not source-table absence.
6. Each selected region has independent evidence for each boundary edge.
7. Logical table identity may own multiple discontiguous components.
8. Original page coordinates and component-local transforms remain separate.
9. Native rows/slot arrays, flattened cells and refined placements are not conflated.
10. \`None\`, empty geometry, empty content, unavailable and failed remain distinct.
11. No cell is created to regularize an irregular source.
12. A merged cell owns content once.
13. Each source content atom has exactly one terminal ownership disposition for this specialist contract, with explicit unresolved/competing ownership where necessary.
14. Every material source observation relevant to a cell is represented, excluded with reason, unresolved, unsupported or failed.
15. \`Table.extract()\` is a comparison projection only.
16. Cell order, table order and document reading order remain separate.
17. An incomplete modality or unresolved material discrepancy prevents a complete cell disposition.

## 7. Alternatives and trade-offs

- **Run all native strategies on every page:** rejected for production. It increases cost and false positives, and creates many correlated outputs. Keep broad probing in the exploration harness.
- **Use only the default detector:** rejected as the complete solution. The checked-in artifacts show missed and over-merged candidates. Keep default as mandatory baseline and use bounded, source-motivated alternatives.
- **Treat refined placements as canonical topology:** rejected. Refinement can materially alter the grid; preserve it as a separate native-derived alternative.
- **Build tables directly in the mapper:** rejected. It violates the mapper's mechanical role and confuses source projection with semantic reconstruction.
- **Make cells strings from \`Table.extract()\`:** rejected. It loses source identity, equations, images, graphics, links, widgets and completeness evidence.
- **Implement a second general-purpose table detector:** rejected. Use PyMuPDF's native API; add only evidence-backed adjudication and ownership logic.
- **Create a dedicated table microservice:** rejected. The existing page-specialist boundary is sufficient.

## 8. Migration, compatibility and operational impact

There is no production V1 archive migration. A new P1 capture facet changes capture identity: bump the profile version and create new archives for new runs. Existing profile-v2 archives remain immutable and readable, but table attempts cannot be retroactively added. They must produce an explicit unavailable/not-captured outcome for table processing.

The archive schema should change only if the existing raw page-observation envelope cannot carry the typed table attempt records safely. Prefer an additive field/facet within the current archive structure and verify archive digest/reload behavior. P2 should reuse its existing facet-collection representation.

The P1 capture worker remains the only PyMuPDF owner. Table attempts increase page-worker CPU, memory and serialized evidence size. Add bounded attempt counts, serialized-result/archive byte accounting and failure isolation. Do not introduce concurrency until measured; current P1 deliberately supervises one isolated page worker at a time.

## 9. Risks and open questions

1. Which exact P1 API should accept source-motivated alternate requests: a capture-profile policy, a per-run table-attempt plan, or a bounded worker decision after baseline/source observations? The policy must be deterministic and part of capture identity.
2. Which PyMuPDF 2.2 fields beyond the documented public API (notably \`placements\`, \`header_rows\`, \`section_rows\`, \`to_html\`) are stable enough to capture as optional observations? Preserve availability state and avoid making them prerequisites.
3. What exact canonical typed model represents external/multi-level headers and discontiguous component geometry without generic metadata?
4. What is the minimum typed relationship for annotations/widgets associated with a cell but not emitted as ordinary child content?
5. How will table preflight reserve source spans from TextFlow while allowing later equation/list/figure specialists to compose cell content?
6. Which real-PDF regions can be visually adjudicated and promoted to strict expected topology/content, given the current source-description gaps?
7. Which content modalities are relevant to a cell under a given capture profile, and how is completeness computed when a modality is unavailable or unsupported?

These questions must be resolved in typed contracts and fixtures before the table specialist is considered production-qualified.

## 10. Prioritized recommendations

**P0 — required before coding the specialist**
1. Adjudicate the four positive table sources and three negative/control sources.
2. Add P1 table-attempt capture; do not make P4 call PyMuPDF.
3. Define the preflight reservation boundary with TextFlow.
4. Define typed table topology/region/header and slot models.

**P1 — implementation**
5. Reuse P2 facet coverage and archive resolver.
6. Implement topology alternatives before content association.
7. Implement source-backed cell ownership and per-cell completeness.
8. Reconcile all emitted table nodes and source dispositions against A/archive.

**P2 — qualification**
9. Add generated adversarial PDFs and exact source-to-canonical tests.
10. Benchmark capture overhead and archive growth on table-heavy and mixed documents.
11. Keep unresolved cases explicit; do not use candidate count or visual regularity as a quality score.

**Principal recommendation:** implement the evidence path first (P1 → P2), then the SD-10/11 preflight and SD-12 composition contracts. The biggest risk is not that PyMuPDF misses a table; it is that the pipeline confidently assigns the wrong source content to a plausible-looking grid or emits the same content twice. The architecture should make those errors detectable and preserve an honest unresolved result.
