# 22 — P4 Table Vertical Slice: Implementation and Certification Readiness

> **Branch:** \`feat/dev_canonical_model_impl_p4\`  
> **Implementation baseline:** \`24fc0494b84cdcf2a5d8615d5c741bbea79b9029\`  
> **Date:** 2026-12-13  
> **Related design:** \`19-pipeline-v1-p4-table-reconstruction-design-review.md\`  
> **Stage contract:** \`20-pipeline-v1-p4-specialist-vertical-slices.md\`

## 1. Executive status

The P1/P2 prerequisites and the first end-to-end P4 table vertical slice have been implemented on this branch. The implementation is source-first, requires explicit candidate acceptance, writes into the shared CanonicalDocument B, preserves baseline A, and emits P3 claims plus P2/P4 reconciliation artifacts.

**Certification status: NOT READY.** The implementation is ready for engineering review and targeted test execution, but the checked-in real-PDF table corpus has not been visually adjudicated, and several requested content modalities remain explicitly unresolved or unavailable. Do not label the table family VERIFIED or submit it as fully certified until the exit conditions in section 8 pass.

## 2. Implemented changes

### P1 — native table-attempt capture

- Added an optional \`tables\` capture facet and bumped the PyMuPDF capture profile version from 2 to 3.
- Captures and materializes native table attempts while the page is alive; no live TableFinder/Table object is retained.
- Preserves baseline, alternate, union and refinement attempts separately.
- Includes \`lines_strict\`, \`text\`, independent vertical/horizontal strategy combinations, union and refinement variants.
- Records PyMuPDF/MuPDF versions, attempt family, attempt ID, requested/effective kwargs, default-policy description, status, errors, candidate bbox, row/column counts, row slot arrays, flattened cells, headers, placements, \`Table.extract()\`, HTML and Markdown projections.
- Retains \`None\` slots and per-operation availability/failure states.
- P1 remains the only owner of PyMuPDF calls.

### P2 — source-observation inventory

- Added the page-scoped \`tables\` facet collection to the archive-derived \`SourceObservationIndex\`.
- Preserves \`checked_absent\`, partial and failed table-capture outcomes rather than treating zero candidates as proof that no source table exists.
- Uses the existing facet-collection resolver; no synthetic source addresses are created for candidate cells or derived topology slots.

### P4 — table region, topology and content

New package: \`src/learning_platform/pipeline/v1/specialists/tables/\`

- Native attempts remain separate topology alternatives; no detector result is automatically promoted.
- Candidate acceptance is explicit through \`accepted_candidate_ids\`.
- Four boundary edges are accounted independently, including partial line coverage and drawing-rectangle evidence.
- Borderless candidates retain repeated text-alignment evidence; \`lines_strict\` and \`text\` attempts remain independently inspectable.
- Logical table groups preserve discontiguous components under a shared logical table ID, with component IDs, bounds and local rotations.
- Row-major slot arrays preserve missing \`None\` slots, empty geometry, irregular rows, row/column indexes, spans and merged-cell origin identity.
- External headers, native multi-level header rows and section rows are preserved without forcing them into body rows.
- Source-to-cell assignment requires full-bounds containment by exactly one cell. Cross-cell or ambiguous observations are left unresolved; the implementation does not split source text or invent split-child identities.
- Supported cell content projections include text segments, graphics, images, links and form widgets. Annotations retain a source-backed unresolved cell relationship.
- Per-cell modality completeness and native-extract discrepancy codes are emitted. \`Table.extract()\` is stored only as a comparison projection.
- TextFlow accepts explicit source-span reservations. The table vertical slice must run before TextFlow; assigned spans are not emitted again as ordinary paragraphs.
- P3 claims cover candidate topology and source-to-cell ownership, bound through the existing ClaimEvidenceIndex.
- P4 reconciliation verifies source identities against the sealed baseline mapping report, output targets in B, slot terminal dispositions, merged-cell ancestry, page-inventory terminal state and boundary-evidence lineage.

### Canonical model and package integration

- Extended typed table, row and cell payloads with logical table identity, component identity/geometry/rotation, slot coordinates, spans, header state and native header/section evidence.
- Exposed the table specialist through the V1 \`specialists\` package.
- The P0 mapper remains mechanical; no table classification or PyMuPDF logic was added to it.
- Legacy \`pipeline/document/\` code was not changed.

## 3. P4 acceptance-gate assessment

| Gate | Current result | Qualification |
|---|---|---|
| P4-ACC-01 — zero/one/many source-to-output cardinality | Implemented for supported cell content | Reconciliation enforces one cell plus one typed child for represented text/native content. Cross-cell splitting is not implemented; such sources remain unresolved. |
| P4-ACC-02 — explicit terminal-unit identity | Implemented | Stable candidate/slot IDs and source observation IDs are retained. |
| P4-ACC-03 — exactly one terminal disposition | Implemented for declared table content assignments and native slots | The page result validates exact source and slot disposition coverage. Boundary evidence is retained separately as region provenance. |
| P4-ACC-04 — split/merge ancestry | Partial | Merged-cell origin identity and covered-slot relationships are preserved. Source splitting is deliberately not performed; no split-child lineage is yet implemented. |
| P4-ACC-05 — direct A/B reconciliation | Implemented for the current slice | Source identities, target cardinality, B targets, slot outputs, page inventory and boundary provenance are checked. |
| P4-ACC-06 — P2 integration | Implemented | Table attempts are resolved from the archive-derived facet collection. |
| P4-ACC-07 — executable qualification | Partial | Synthetic ruled-table end-to-end and focused contract tests are present. Real-PDF positive and negative table adjudication is still pending. |

## 4. Known certification blockers

1. **Real-PDF adjudication is incomplete.** The positive candidates \`a2_p09\`, \`a2_p19\`, \`t_quantities\` and \`t_periodic\`, and the negative controls \`e_equations\`, \`bigler_p314\` and \`chem_p12\`, still require independent visual review and source-to-cell expected results. The new ledger is \`docs/chatgpt/testdata/p4_stage4_table_adjudication.json\`.
2. **Equations and lists are not yet reconstructed as typed cell content.** Their text observations remain source-backed, but the cell completeness report marks these semantic modalities unavailable. Integrate the relevant specialist outputs before claiming mixed-content completeness.
3. **Annotations are not yet a canonical cell child.** Their source identity and cell relationship are preserved, but semantic representation remains unresolved.
4. **Rotated-table support is qualified, not complete.** Local text direction is recorded and page-space geometry is preserved. Boundary-line support is not yet transformed into the component-local coordinate frame or qualified against a rotated real-PDF fixture.
5. **Cross-cell source splitting is not implemented.** The current safe behavior is explicit ambiguity and no promotion. If certification requires a single source span to be partitioned across cells, deterministic child IDs, exact character partitions and complete ancestry must be added first.
6. **Discontiguous logical tables are represented as separate component table roots sharing a logical ID.** Consumers must honor that relationship; a single merged rectangular root is intentionally not fabricated.
7. **Operational cost is not yet benchmarked.** The focused capture policy currently runs a bounded attempt set per page. Measure worker time, memory and archive growth on table-heavy documents before production qualification.

## 5. Tests added

- \`tests/unit/pipeline/v1/test_table_capture.py\`
- \`tests/unit/pipeline/v1/test_table_facet_inventory.py\`
- \`tests/unit/pipeline/v1/specialists/test_table_topology.py\`
- \`tests/unit/pipeline/v1/specialists/test_table_composer.py\`
- \`tests/unit/pipeline/v1/specialists/test_table_vertical_slice.py\`

The vertical-slice test creates a ruled 2×2 PDF, captures and reloads the archive, builds/reconciles the P2 index, explicitly accepts a native candidate, composes table nodes into B, validates P3 claim evidence, reconciles to A/B, passes reservations to TextFlow, and round-trips the specialist result, claims, evidence index and CanonicalDocument.

The real-PDF fixture ledger is deliberately marked pending rather than treating detector output as golden truth.

## 6. CI and validation

- GitHub Actions workflow: \`.github/workflows/ci.yml\`
- Current unit-suite run at implementation baseline: run ID \`49081973677\`.
- At the time this document was authored, the Pytest step was still running. Its final result must be recorded before certification review.
- The local container could not clone the public repository, so validation is delegated to the repository CI rather than claimed as a local test run.

Focused local command for a maintainer with the repository checked out:

\`\`\`bash
uv run --locked pytest \\
  tests/unit/pipeline/v1/test_table_capture.py \\
  tests/unit/pipeline/v1/test_table_facet_inventory.py \\
  tests/unit/pipeline/v1/test_pymupdf_capture.py \\
  tests/unit/pipeline/v1/specialists/test_table_topology.py \\
  tests/unit/pipeline/v1/specialists/test_table_composer.py \\
  tests/unit/pipeline/v1/specialists/test_table_vertical_slice.py
\`\`\`

## 7. Migration and compatibility

- Profile-v3 archives capture table attempts. Existing profile-v2 archives remain immutable and do not acquire retroactive table evidence.
- P4 must report old archives as unavailable/not captured rather than reopening the PDF or silently recapturing it.
- No database migration or new persistence service is introduced.
- The mapper and legacy pipeline remain unchanged.

## 8. Exit conditions before Luna certification

1. Record a passing CI result for the final implementation commit.
2. Visually adjudicate every listed real-PDF positive and negative fixture; store expected table regions, topology, cell ownership and unresolved exceptions.
3. Add tests for borderless tables, misleading rectangle borders, partial rules, rotated regions, discontiguous components, merged/empty/missing slots, external/multi-level headers, and mixed cell content using the adjudicated source corpus.
4. Integrate equation/list semantic outputs and define the annotation representation or formally exclude it with an approved completeness policy.
5. Decide whether cross-cell source splitting is required. If yes, implement deterministic split lineage and exact source partition tests.
6. Benchmark the capture attempt policy and archive growth.
7. Run the P4 acceptance suite and have the independent reviewer verify the source-to-canonical evidence and claim outputs.

**Recommendation:** accept the current work as an implemented, fail-closed P4 table vertical-slice foundation. Do not certify the table family as complete until the above evidence and modality gates are closed.
