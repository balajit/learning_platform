# Canonical Document Processing Gap Review

**Date:** 2026-12-05  
**Status:** Evidence-backed preliminary review; design/qualification requirements proposed  
**Branch:** `chore/canonical-document-docs-baseline`  
**Reviewed source revision:** `87f8dc068b250a3bc4d64789e535d5107a8a41d9` (parent of documentation-only HEAD `a44d755ac39e34b8fe67fcf09c25d7ee73840348))  
**Scope:** PyMuPDF capture and the scan-to-emit document pipeline, its relationship to the CanonicalDocument contract, and behavioral qualification requirements.  
**Implementation authorization:** None. No production source, tests, migrations, runtime behavior, or API changes are authorized by this review.

## 1. Executive assessment

CanonicalDocument readiness cannot be assessed solely at the canonical model or persistence boundary. The emitted document is the product of the complete PyMuPDF capture → segmentation → detection → resolution → verification → emission → canonical construction/reconciliation path. Changes to CanonicalDocument requirements therefore have direct implications for the scan-to-emit pipeline.

The existing pipeline is substantial and contains important specialist behavior. The recommendation is to evolve and reconcile those paths, not replace them with a second extractor, a parallel generic tree, or a wholesale pipeline rewrite.

The non-negotiable baseline is preservation of PDF layout extraction accuracy. Structural fidelity and semantic interpretation are complementary: semantic interpretation must not overwrite or distort the source's physical organization, reading order, ownership, or placement.

The most important cross-cutting concern is that structural observations from PyMuPDF establish processing entry points and source ownership; they are not necessarily final semantic classifications. The processing model should provide common recognition capabilities with context-aware specialization and explicit bounds on delegation/recursion.

This review is a design and impact artifact. Findings below distinguish source observations, owner-stated requirements, and hypotheses that need behavioral evidence.

## 2. Owner-stated requirements and design direction

The following points record the CanonicalDocument discussion and are treated as requirements/directions for subsequent design. They do not authorize implementation.

### 2.1 Source fidelity and source mould

- Preserve the PDF layout extraction accuracy already available from PyMuPDF; this is a non-negotiable baseline.
- Preserve the source facts PyMuPDF exposes and that are captured by the application. This means preserving the observations, not coupling the domain model to PyMuPDF classes or attempting to model every PyMuPDF API.
- The initial PyMuPDF capture is the source of the immutable source template/mould. Do not perform a second PyMuPDF pass merely to create that template.
- Preserve original source addresses, original full-length span observations, character boundaries and locations as captured, even if later stages split, combine, classify or relocate derived content.
- Keep the source template immutable. The pipeline's working interpretation may evolve.
- At emission, the source mould constrains the final assembly. Any variance from the original structure or location must be justified and traceable.
- Preserve physical source address separately from current/logical pipeline location. The exact schema for this distinction is not settled.
- Preserve original reading order and spatial placement. Geometry should remain simple and explicit (page dimensions plus element position/size in page units); do not leak provider-specific objects into the domain model.
- A structure may be specialized (for example, an equation or table) without losing its source context or ownership.

### 2.2 Structural entry points and specialization

PyMuPDF observations provide structural entry points that anchor specialized processing. They are evidence about where a processing unit begins, not an infallible final semantic label.

A common processing model should make the applicable recognition capabilities available within relevant contexts, while retaining specialized processors for structures that need them. For example, a table cell is first identified and bounded; its contents are then processed as a unit and can contain prose, lists, equations or mixed content. Paragraph processing must likewise recognize special objects within its content.

This is not a requirement for unbounded recursion. Delegation, permitted nesting, depth/resource limits, ownership, and termination conditions must be explicit. A specialized processor may delegate to another bounded processor and return a typed result to its owning context.

### 2.3 Paragraphs, equations and tables

- A paragraph containing equations remains a paragraph; its representation must preserve the paragraph's identity and ordered prose/math relationships.
- A paragraph without equations remains a paragraph but has a different internal content composition.
- Inline equations must retain mathematical identity while remaining in their prose context.
- Existing table-cell rich-content handling is to be preserved; do not redesign cells on the assumption that they currently support only plain text.
- Equation handling is already inadequate in general and materially worse inside table cells. The cell path must be investigated as a distinct context and reconciled with general math recognition without erasing table ownership/topology.
- Table requirements include merged/split cells, headers, titles, row/column spans, and mixed cell content. Existing behavior must be inventoried and preserved where correct.

### 2.4 Historical context

The owner reports that an earlier Docling-based direction was adopted following recommendations, after which layout limitations became apparent and PyMuPDF geometry was overlaid in an attempt to compensate. The earlier DocLoop/parser2 implementation, built by working backward from a canonical representation and transformations, did not meet the need. The current scan-to-emit pipeline is a substantial improvement but remains insufficiently accurate and generic across situations.

This is recorded as project history from the owner discussion, not as an independently reconstructed root-cause analysis of parser2. The exact failure causes require source/history inspection if they become relevant to an implementation decision.

## 3. Processing gap register

Severity reflects potential impact on CanonicalDocument correctness, not a claim that every affected behavior is absent.

### PG-01 — Structural entry points, ownership and processor boundaries

**Severity:** High  
**Affected areas:** `extraction/capture.py`, `runner.py`, `segment.py`, `detect.py`, `resolve.py`, `emit.py`, `structure.py`.

**Evidence observed:**
- The runner's processing path coordinates capture, segmentation, detection, resolution and verification.
- `segment.py` retains table-cell line collections on blocks (`table_cell_lines`).
- `resolve.py::_merge_math_groups()` explicitly excludes table-owned lines from general math-group merging because the table path owns them.
- Emission contains separate structural and content-specific handlers.

**Gap / risk:** The relationship between each source observation, the bounded processing unit it establishes, the specialist that owns it, and any delegated recognition is not yet expressed as one auditable processing contract. Without that contract, equivalent content may be processed differently or skipped depending on the enclosing structure.

**CanonicalDocument impact:** Incomplete or inconsistent content, loss of ownership, unjustified relocation, and weak source-to-output traceability.

**Required evidence:** For representative source structures, trace the PyMuPDF observation through segmentation, ownership, specialized decisions, delegated processing, emitted canonical content and final source disposition. Preserve source address even when the working interpretation changes.

### PG-02 — Mathematical interpretation varies by context

**Severity:** High  
**Affected areas:** `markers.py`, `math_helper.py`, `math_reconstruction.py`, `resolve.py`, `emit.py`.

**Evidence observed:**
- A substantial geometry-aware mathematical reconstruction path exists, including tokenization and structured reconstruction.
- General display-math grouping is performed in `resolve.py::_merge_math_groups()`.
- Table-owned lines are intentionally excluded from that general grouping path.
- Table emission has its own equation admission and reconstruction path, including `_cell_is_equation()`, `_cell_line_groups()`, and calls to equation reconstruction from `_table_node()`.
- The existing equation adversarial review records residual domain-specific gaps, including reaction-arrow coverage, chemical formula semantics, unsupported construct outcomes, and the distinction between syntactic/LaTeX output and mathematical correctness.

**Gap / risk:** The general and table-cell paths make related decisions through different control flows. Existing specialist logic is substantial and should be reused, but equivalent mathematical content may not receive equivalent recognition, reconstruction or unresolved-status handling across contexts.

**CanonicalDocument impact:** Different mathematical meaning or fidelity for equivalent expressions depending on whether they occur in ordinary flow or a table cell; mixed-content loss; unsupported constructs represented as plausible but incorrect math.

**Required evidence:** A shared mathematical recognition/reconstruction contract independent of the enclosing container, with context-specific ownership and emission adapters. Verify source meaning and relationships, not merely LaTeX presence. Keep domain-specific chemistry/physics interpretation distinct from generic structural reconstruction.

### PG-03 — Mixed-content paragraph representation and preservation

**Severity:** High  
**Affected areas:** `segment.py`, `resolve.py`, `emit.py::_block_runs()`, paragraph emitters, `models/document.py::Paragraph`.

**Evidence observed:**
- `_block_runs()` preserves style-uniform span runs, baseline-shift information and inline math-related metadata.
- `Paragraph` has styled text and positioned lines.
- The emission helper is explicitly designed to keep inline symbols within one paragraph rather than scattering them into separate shard nodes.

**Gap / risk:** The contract must explicitly distinguish paragraph identity from the typed composition of its inline content. A paragraph containing prose + inline equation + prose must not be flattened into undifferentiated text or fragmented into unrelated block nodes. The exact canonical encoding of inline mathematical objects remains to be reconciled with the existing content model and downstream renderer.

**CanonicalDocument impact:** Loss of inline math identity, ordering, styling, source position, or paragraph continuity.

**Required evidence:** Native-PDF workflow fixtures asserting exact ordered prose/math/prose composition, positions and mathematical identity, alongside equivalent no-equation paragraph cases.

### PG-04 — Table-cell content follows a specialized path that needs behavioral equivalence evidence

**Severity:** High  
**Affected areas:** `segment.py`, `table_builder.py`, `table_contracts.py`, `table_topology.py`, `resolve.py`, `emit.py::_table_node()`, canonical `TableBlock` / `CanTableCell`.

**Evidence observed:**
- The pipeline retains cell line collections and topology/projection metadata.
- Table emission handles row-only and lattice cases, header promotion, row/column spans, equation-vs-text classification, line grouping, and span-derived content.
- `CanTableCell.content` is currently typed as `list[TextRun]`.
- The existing contract describes richer nested block content as a target capability.

**Gap / risk:** The current model type alone does not prove that rich cell content is lost; actual emitted dictionaries and conversion into canonical models must be traced. However, the different table-cell path and the known weak equation handling inside cells make equivalent behavioral qualification essential. Do not replace working table handling or flatten existing rich content as a shortcut.

**CanonicalDocument impact:** Incorrect cell semantics, loss of equations/mixed content, topology/content misalignment, or a mismatch between pipeline output and what the canonical model can actually persist and reload.

**Required evidence:** Real PDFs covering merged/split cells, headers/titles, row/column spans, paragraphs, lists, equations and mixed content. Assert both table topology and each cell's semantic content through canonical conversion and reload.

### PG-05 — Source structure, semantic interpretation and final emission are not yet proven against one source mould

**Severity:** High  
**Affected areas:** capture/extraction models and archive, `segment.py`, `detect.py`, `resolve.py`, `verify.py`, `emit.py`, `structure.py`, `completeness.py`.

**Gap / risk:** Existing source evidence, provenance, structural verification and source-flow accounting are valuable, but the CanonicalDocument discussion requires a stronger end-to-end demonstration that transformations preserve original source facts and that every structural variance is accountable. Existing text-flow reconciliation must not be assumed to certify all source facets or all layout/semantic relationships.

**CanonicalDocument impact:** A structurally valid snapshot may still omit, reorder, flatten, misclassify or relocate content relative to the original PDF.

**Required evidence:** Source-mould comparison and explicit dispositions for represented, transformed, excluded, unsupported, unresolved and failed observations. Keep source evidence immutable and separate from current interpreted content.

### PG-06 — Existing test population may over-prove seams and under-prove whole behavior

**Severity:** Critical qualification risk  
**Affected areas:** document pipeline tests, equation/table tests, PDF fixtures, canonical model/repository tests, API/consumer tests.

**Gap / risk:** Tests of individual helpers, processors, model serialization or adjacent seams can all pass while the complete PDF-to-CanonicalDocument workflow remains incorrect. A high test count or coverage percentage does not establish that the emitted document faithfully represents the source.

**CanonicalDocument impact:** False readiness or closure based on tests that do not assert actual document behavior.

**Required evidence:** Apply mandatory EC-09 in the Canonical Document contract and repository `AGENTS.md`. Classify existing tests by the evidence they provide; do not discard them merely because they are seam tests, but do not count them as end-to-end qualification.

## 4. Required entry criteria for CanonicalDocument work

The following criteria are proposed as mandatory entry gates. They supplement the existing structural, identity, provenance, snapshot and consumer invariants in the Canonical Document Contract v1. They do not imply that every capability must be implemented in one increment.

- **EC-01 — Source fidelity:** Preserve captured PyMuPDF facts, geometry, original addresses, reading order, full-length source spans and source context. The source mould is immutable; layout fidelity is non-negotiable.
- **EC-02 — Structural entry points and ownership:** Identify the source observation establishing each processing unit, its owner, permitted delegates, evidence retained, and termination conditions.
- **EC-03 — Common processing with bounded specialization:** Make common recognition capabilities available in applicable contexts while preserving specialized table/math/figure/list handling. Explicitly bound recursion, delegation, nesting and resource use.
- **EC-04 — Mathematical fidelity:** Preserve mathematical structure and meaning, including inline/display distinction, script/base ownership, fractions, grouping, unsupported outcomes and source provenance. LaTeX generation alone is not proof of correctness.
- **EC-05 — Table fidelity:** Preserve topology, merged/split cells, headers, titles/captions, spans, cell ownership and existing rich-content behavior. Qualify equations and mixed content inside cells.
- **EC-06 — Canonical representation:** Ensure the model can represent the verified paragraph, inline math, table-cell and nested content without silent flattening, loss or opaque substitution. Verify serialization and reload.
- **EC-07 — Provenance and accountability:** Retain immutable source references and make split/merge/classification/relocation/exclusion/unresolved decisions traceable. Keep original source address distinct from current logical location.
- **EC-08 — Real-PDF regression qualification:** Establish representative source fixtures, trusted expected transcriptions/structures, source visual review, historical regression status and test-to-requirement traceability.
- **EC-09 — Complete behavioral test evidence:** Tests MUST prove complete relevant behavior, not merely component execution or seam contracts. For PDF-to-CanonicalDocument, representative actual PDFs must traverse the relevant production workflow and assertions must compare emitted canonical content and relationships against independently established source expectations. See §5.

## 5. EC-09 — Mandatory complete behavioral test evidence

EC-09 is a mandatory entry and completion criterion, consistent with repository `AGENTS.md` §4.3.

### 5.1 Required test levels

| Test level | Evidence it can establish | What it cannot establish alone |
|---|---|---|
| Unit/mechanics | An individual algorithm or rule behaves as asserted | Whole-pipeline correctness |
| Component/contract | A component boundary and exchanged contract behave correctly | Correct behavior across all collaborating stages |
| Workflow/integration | Multiple processing stages cooperate for a selected workflow | Fidelity across all source classes or all PDFs |
| End-to-end behavioral | Representative actual input becomes the independently expected output | Universal correctness beyond the exercised corpus |
| Regression corpus | Previously demonstrated behavior remains correct | Correctness of cases absent from the corpus |

Select levels based on the behavior and risk. Where multiple stages contribute to correctness, workflow or end-to-end evidence is mandatory. A seam test is still useful for isolation and diagnosis, but it must not be reported as proof of the complete behavior.

### 5.2 PDF-to-CanonicalDocument behavioral assertions

Tests must begin with representative PDF inputs and assert the resulting canonical output against independently established expectations. Depending on the fixture, assertions must cover:

- Source text and mathematical content, including exact or semantically normalized meaning as appropriate.
- Paragraph continuity and ordered prose/inline-equation/prose composition.
- Equation structure, scripts, fractions, grouping, labels and unsupported/unresolved outcomes.
- Table row/column topology, merged/split cells, headers, titles/captions, spans, cell ownership and mixed content.
- Source reading order, page placement, bounding boxes and justified deviations from the source mould.
- Source references and disposition accounting across segmentation, resolution and emission.
- Canonical typed representation after conversion, persistence, reload and downstream consumption where those are in scope.

Assertions that only check node counts, node types, presence of LaTeX, successful return values, processor invocation, or method call counts are insufficient.

### 5.3 Test corpus and expected results

- Use real PDFs wherever source layout, font metrics, vector art, table topology or extraction behavior matters.
- Expected outputs must be independently established from the source PDF (including visual inspection where needed), not copied from the implementation's current output and then treated as truth.
- Retain source fixture identity, page/region, expected behavior, test level and the relevant CanonicalDocument contract criteria.
- Include positive, negative, boundary, ambiguous and unsupported cases.
- Compare historical trusted outputs and preserve historical regression intent; correct stale expectations only with an explicit source-backed rationale.
- Classify existing tests as mechanics, contract, workflow, end-to-end or regression evidence. Do not delete or rewrite a large existing test population solely because it is seam-focused.

### 5.4 Verification reporting

Before declaring EC-09 satisfied, report:
- Exact fixture/source set and expected-result provenance.
- Assertions that establish the behavior.
- Test level for each assertion/test.
- Exact commands, environment, exit status and actual execution result.
- Failures, skips, deselections and residual unsupported cases.
- Which behavior remains unverified.

Tests authored but not run, tests reported by another agent, static inspection, and a green seam suite are not end-to-end execution evidence. Test count and code coverage are not substitutes for behavioral correctness.

## 6. Adversarial challenge and implementation boundary

1. **Do not turn the source mould into a second canonical tree.** It preserves source observations and addresses; it is not a competing content representation.
2. **Do not equate source entry points with semantic truth.** PyMuPDF observations anchor processing; specialized interpretation must remain evidence-backed and may be unresolved.
3. **Do not implement arbitrary recursion.** Define permitted ownership/delegation and bounded termination for the concrete structure being addressed.
4. **Do not flatten table cells or mixed paragraphs to simplify canonical emission.** Preserve existing working behavior and demonstrate any model limitation with actual output/reload evidence.
5. **Do not make the common processor a replacement for specialists.** Common capabilities and context-aware specialized handlers are complementary.
6. **Do not use LaTeX validity, object counts or structural node presence as proof of mathematical correctness or source fidelity.**
7. **Do not treat EC-09 as a mandate to rewrite thousands of tests.** Classify and reuse existing evidence; add workflow/end-to-end coverage where the current evidence does not establish behavior.
8. **Do not expand into learning-intelligence, OCR, publication lifecycle, API migration or persistence redesign unless a separately approved scope requires it.**

## 7. Source inspection and evidence limitations

Static source inspection on the reviewed source revision confirmed the following:

| File | Relevant observation |
|---|---|
| `pipeline/document/runner.py` | Coordinates the existing page processing pipeline; `run_pipeline` at line 707 |
| `pipeline/document/segment.py` | `segment_page` at line 1897; preserves `table_cell_lines` (including handling around line 3453) |
| `pipeline/document/detect.py` | `detect_page` at line 214 |
| `pipeline/document/resolve.py` | `resolve_page` at line 205; calls `_merge_math_groups`; implementation at line 2720; table-owned line handling around lines 417 and 3537 |
| `pipeline/document/emit.py` | `emit_nodes` at line 85; table equation classification/grouping at lines 918/947; `_table_node` at line 1242; `_block_runs` at line 2289 |
| `pipeline/document/math_reconstruction.py` | `reconstruct_equation` at line 660 |
| `models/document.py` | `Paragraph` at line 364; `CanTableCell.content: list[TextRun]` at line 448; `Equation` at line 527 |
| `pipeline/document/verify.py` | `verify_layout` at line 69 |
| `pipeline/document/structure.py` | Canonical construction/integration boundary |
| `pipeline/document/table_builder.py` | Table construction path |

The inspected source blob SHAs are recorded in the source inspection work for this review; the relevant confirmed SHAs include `segment.py` `b03e0f6f3c47ed870ca79de3db525b0720e6b552`, `resolve.py` `238fae03620e28bf9154af06cf609a6052f690b9`, `emit.py` `290f0d88fb03b6122b37a5087a8bd22b779e178a`, `math_reconstruction.py` `e7c948db904aa7dd7293a7b3d1d184f2af55f846`, and `models/document.py` `8c9d5a92eef0e80d431f909a503f752cc5d15e52`.

The reviewed source/test evidence in this documentation pass was inspected statically. No tests were executed by this review. The visible production integration test file `tests/unit/test_equation_production_integration.py` includes helper/public-emission checks, but this review does not claim that it proves the full PDF-to-canonical workflow. A broader test/fixture inventory and actual end-to-end execution remain required before qualification.

## 8. Disposition

**CanonicalDocument work is not ready for implementation approval solely on the basis of canonical snapshot integrity.** Track A (canonical contract readiness) and Track B (scan-to-emit behavioral readiness) must both be sufficiently defined and demonstrated for the selected capability profile.

The next step is to complete the source-to-canonical fixture/evidence matrix and adversarially resolve the capability-specific gates. A bounded implementation plan can then be presented for owner approval. This review authorizes documentation only; it does not authorize source, test, migration, API or runtime changes.

## 9. Existing PDF corpus and test evidence inventory

The repository already contains a substantial PDF corpus. The next qualification step is to inventory and map this existing material; it is not to begin by acquiring or generating more PDFs.

### 9.1 Repository inventory (static tree inspection)

At the reviewed branch tree, `tests/unit/fixtures/pdfs/` contains **316 PDF files**:
- 69 PDFs directly under the fixture directory.
- 247 source-page PDFs under `m6_source_pages_20261130/`.

The source-page collection has an associated manifest. `tests/unit/fixtures/equations/generated_equation_corpus_20261130.json` is referenced by `tests/unit/test_generated_equation_corpus.py`, which asserts 1,601 records across 211 source IDs and a 247-page source manifest. These counts describe repository artifacts and assertions, not independently verified extraction accuracy.

Named fixture families include equation-heavy, prose/math, worksheet, chemistry, physics, table and matrix/table examples. Examples include `e_equations.pdf`, `n_worksheet.pdf`, `m_derivation.pdf`, `n_cornell.pdf`, `chem_p12.pdf`, `chem_p17.pdf`, `a2_p16.pdf`, `source_table_01.pdf` through `source_table_06.pdf`, and `synth_dense_cell.pdf`.

### 9.2 Existing related unit tests

Static tree inspection found 172 `tests/unit/test_*.py` files, of which 48 have names related to document processing, PDF extraction, equations/math, tables/cells, fixtures, completeness or canonical snapshots. This is a filename-based inventory, not a classification of their actual assertions.

Representative tests inspected:

| Test file | Existing evidence observed | Qualification limitation to investigate |
|---|---|---|
| `test_document_extraction.py` | PyMuPDF capture, character geometry, source references, page geometry, immutable evidence serialization, extraction call counts | Mostly extraction/model contracts; does not alone prove final canonical fidelity |
| `test_fixture_equations.py` | Real fixture PDFs, equation count/text checks, source references, explicit unresolved reconstruction status | Verify mathematical meaning and full runner-to-canonical path |
| `test_fixture_prose_math.py` | Prose/math fixtures and paragraph/equation presence/content checks | Some assertions are count/presence oriented; verify ordered mixed paragraph relationships |
| `test_a2_p16_table_row_integrity.py` | Real PDF table topology, row/column counts, headers and cell text, source ownership | Trace through final canonical model and persistence/reload; inspect equation/mixed-cell coverage |
| `test_table_x_equations.py` | Real table-equation fixture, multiple equation locations and text conservation | Verify exact math meaning, cell ownership and complete pipeline path |
| `test_synth_table_e2e.py` | Synthesized table PDFs, source-derived pins, orphan/fusion/shatter checks, table/text classification | Synthetic fixture path and emitted intermediate nodes are not automatically full canonical workflow proof |
| `test_equation_production_integration.py` | Public emit behavior, chemistry metadata, worked-example grouping, native PDF path and canonical JSON reload | Includes synthetic source construction; assess coverage of actual representative corpus PDFs and table-cell math |
| `test_generated_equation_corpus.py` | Manifest/corpus integrity: 1,601 records, 211 source IDs, 247 source pages, deterministic regeneration/hash | Corpus inventory/integrity does not prove PDF-to-canonical behavior for all records |
| `test_document_pipeline_real_pdf.py` | Real PDF upload/status API workflow | The inspected test path uses mocked orchestrator/result for key processing assertions; it is not proof that the actual PDF traverses scan-to-emit |
| `test_pipeline_document.py` | Includes a generated native PDF through `run_pipeline`, persisted page/source snapshot assertions | Generated minimal PDF and lifecycle assertions do not qualify broad source-layout/semantic fidelity |

The table is an initial sample, not a complete audit. Test names/docstrings and static assertions were inspected; no test was executed in this review.

### 9.3 Correct next step

Build a corpus-to-behavior matrix from the existing files and tests:

1. Enumerate every PDF and its manifest/fixture metadata; preserve its existing identity and provenance.
2. Map each PDF to the tests that consume it and record the exact source pages/regions and intended behavior.
3. Classify each test's actual path: capture-only, segment/detect/resolve/emit, runner workflow, canonical construction, persistence/reload, or downstream consumer.
4. Classify assertions by evidence: mechanics, structure/layout, semantic content, source ownership/provenance, end-to-end behavior, regression.
5. Identify untested corpus PDFs and tests whose fixtures are synthesized or whose pipeline/orchestrator is mocked.
6. Select a representative qualification subset from the existing corpus based on demonstrated structural/content features and known failure history. Add no new fixture unless a concrete missing source case is established.
7. Where an existing fixture lacks independently established expected output, derive and review that expectation from the PDF itself; do not treat current pipeline output as ground truth.

This inventory may show that substantial EC-09 evidence already exists. The objective is to measure what it proves and identify the remaining gaps, not presume the corpus is inadequate or rewrite existing tests.

