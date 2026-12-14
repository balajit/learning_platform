# 22 — P4 Table Vertical Slice: Implementation and Certification Readiness

> **Branch:** \`feat/dev_canonical_model_impl_p4\`  
> **Implementation baseline:** \`adede6ae5e4277e4d7cdb556a9c2654e31518160\`  
> **Date:** 2026-12-13  
> **Related design:** \`19-pipeline-v1-p4-table-reconstruction-design-review.md\`  
> **Stage contract:** \`20-pipeline-v1-p4-specialist-vertical-slices.md\`

## 1. Executive status

The P1/P2 prerequisites and the first end-to-end P4 table vertical slice are implemented on this branch. The implementation is source-first, requires explicit candidate acceptance, writes into the shared CanonicalDocument B, preserves baseline A, and emits P3 claims plus P2/P4 reconciliation artifacts. A real-PDF P1→P2→P4 regression harness and a partial visual source-region adjudication ledger have now been added.

**Certification status: NOT READY.** The real-PDF corpus now has independently reviewed region-level findings, including false-positive and over-merged cases, but exact cell topology/source ownership is not complete for every positive region. Equation/list cell composition, rotated-boundary qualification, and cross-cell splitting remain unresolved. Do not label the table family VERIFIED until the remaining exit conditions in section 8 pass.

## 2. Implemented changes

### P1 — native table-attempt capture

- Added an optional \`tables\` capture facet in profile v3; profile v4 now seals the explicit table-attempt policy.
- Captures and materializes native table attempts while the page is alive; no live TableFinder/Table object is retained.
- Runs the mandatory baseline by default. Alternate, union and refinement attempts execute only when explicitly selected in the profile for a recorded source-evidence hypothesis; the full exploration matrix is not a production default.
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
- Supported cell content projections include text segments, graphics, images, links, form widgets and typed source-backed annotation children. Annotation payloads retain kind, content, author, subject and flags, while the exact native payload remains in metadata.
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

1. **Real-PDF cell adjudication is incomplete.** The ledger now records visually distinct regions and observed detector failures for all seven PDFs. \`a2_p09\` has four visible tables; \`a2_p19\` has three regions but native candidates are over-merged/partial; \`t_quantities\` has five logical columns versus an eight-column native candidate; \`t_periodic\` has a main grid and two detached series with an orientation conflict; \`bigler_p314\` is a confirmed false-positive control; \`chem_p12\` is a negative control; and \`e_equations\` remains ambiguous. Exact cell-level ownership expectations are still required. See \`docs/chatgpt/testdata/p4_stage4_table_adjudication.json\`.
2. **Equations and lists are not yet reconstructed as typed cell content.** Their text observations remain source-backed, but the cell completeness report marks these semantic modalities unavailable. Integrate the relevant specialist outputs before claiming mixed-content completeness.
3. **Annotation qualification remains incomplete.** The canonical schema now has a typed \`ANNOTATION\` element and the composer emits source-backed annotation children for uniquely assigned annotations. The contract/composer path has synthetic coverage, but a real-PDF annotation-inside-cell fixture and annotation appearance round-trip qualification remain outstanding.
4. **Rotated-table support is partially implemented.** Orthogonal local rotations (90° increments) now transform captured drawing segments and the candidate frame into component-local coordinates for independent edge support. Non-orthogonal rotations remain explicitly unresolved because an axis-aligned candidate bbox cannot establish their exact local frame. The real periodic-chart fixture still needs to qualify the transformation end to end.
5. **Cross-cell source splitting is not implemented.** The current safe behavior is explicit ambiguity and no promotion. If certification requires a single source span to be partitioned across cells, deterministic child IDs, exact character partitions and complete ancestry must be added first.
6. **Discontiguous logical tables are represented as separate component table roots sharing a logical ID.** Consumers must honor that relationship; a single merged rectangular root is intentionally not fabricated.
7. **Operational cost is not yet benchmarked.** Profile v4 runs one baseline attempt by default and only caller-selected alternates. Measure worker time, memory and archive growth for the explicit multi-attempt table profile before production qualification.

## 5. Tests added

- \`tests/unit/pipeline/v1/test_table_capture.py\`
- \`tests/unit/pipeline/v1/test_pymupdf_capture.py\` — profile-v4 policy, archive round-trip and profile-v3 identity compatibility.
- \`tests/unit/models/v1/test_document.py\` — schema-v1.2 annotation child contract.
- \`tests/unit/pipeline/v1/test_table_facet_inventory.py\`
- \`tests/unit/pipeline/v1/specialists/test_table_topology.py\`
- \`tests/unit/pipeline/v1/specialists/test_table_composer.py\`
- \`tests/unit/pipeline/v1/specialists/test_table_vertical_slice.py\`
- \`tests/integration/document/test_p4_stage4_real_pdf.py\` — seven real PDFs through P1 archive, P2 reverse-resolution, P4 analysis and the no-auto-promotion gate.

The vertical-slice test creates a ruled 2×2 PDF, captures and reloads the archive, builds/reconciles the P2 index, explicitly accepts a native candidate, composes table nodes into B, validates P3 claim evidence, reconciles to A/B, passes reservations to TextFlow, and round-trips the specialist result, claims, evidence index and CanonicalDocument.

The real-PDF fixture ledger distinguishes visually adjudicated regions, partial topology findings, false positives and unresolved semantic boundaries. It does not treat detector output as golden cell truth.

## 6. CI and validation

- GitHub Actions workflow: \`.github/workflows/ci.yml\`.
- Historical run ID \`49081973677\` predates the P1 profile-v4, annotation-model and real-PDF regression changes; it does not qualify the current branch head.
- The local container could not clone the public repository. No test execution is claimed for the commits in this implementation update.
- Luna must run the focused unit suite plus \`tests/integration/document/test_p4_stage4_real_pdf.py\` against the exact final commit and record the run SHA, command, duration and warnings.

Focused local command for a maintainer with the repository checked out:

\`\`\`bash
uv run --locked pytest \\
  tests/unit/models/v1/test_document.py \\
  tests/unit/pipeline/v1/test_table_capture.py \\
  tests/unit/pipeline/v1/test_table_facet_inventory.py \\
  tests/unit/pipeline/v1/test_pymupdf_capture.py \\
  tests/unit/pipeline/v1/specialists/test_table_topology.py \\
  tests/unit/pipeline/v1/specialists/test_table_composer.py \\
  tests/unit/pipeline/v1/specialists/test_table_vertical_slice.py \\
  tests/integration/document/test_p4_stage4_real_pdf.py
\`\`\`

## 7. Migration and compatibility

- New captures use profile v4, which seals the exact \`table_attempts\` tuple (baseline-only by default). Existing profile-v1/v2/v3 archives retain their original capture identity: when \`table_attempts\` is absent as \`None\`, the shared capture-identity configuration omits that field; any explicitly declared legacy value remains identity-bearing. Older archives remain immutable and do not acquire retroactive table evidence.
- P4 must report old archives as unavailable/not captured rather than reopening the PDF or silently recapturing it.
- No database migration or new persistence service is introduced.
- The mapper and legacy pipeline remain unchanged.

## 8. Exit conditions before Luna certification

**New sequencing gate (2026-12-13):** textbook table certification is downstream of Stage 4_M. Detector/topology and non-mathematical table tests may continue, but no textbook table mixed-content certification may be granted until mathematical notation is independently certified in standalone expressions, paragraphs, list items and table cells. The cell-level math gate uses independently adjudicated cell ownership fixtures; it does not require the entire table family to be certified first.

1. Record a passing CI result for the final implementation commit.
2. Complete cell-level adjudication for every listed real-PDF region; store exact topology, source-to-cell ownership, vector/image/annotation relationships, and unresolved exceptions. Region-level visual adjudication alone is not sufficient.
3. Add tests for borderless tables, misleading rectangle borders, partial rules, rotated regions, discontiguous components, merged/empty/missing slots, external/multi-level headers, and mixed cell content using the adjudicated source corpus.
4. Complete Stage 4_M qualification for standalone expressions, paragraphs, list items and table cells; then integrate its qualified notation structures into textbook cell composition. Complete real-source annotation ownership/appearance qualification for the new typed annotation representation.
5. Decide whether cross-cell source splitting is required. If yes, implement deterministic split lineage and exact source partition tests.
6. Benchmark the capture attempt policy and archive growth.
7. Run the P4 acceptance suite and have the independent reviewer verify the source-to-canonical evidence and claim outputs.

**Recommendation:** accept the current work as an implemented, fail-closed P4 table vertical-slice foundation with real-PDF region-level evidence. Keep table topology engineering active, but defer textbook mixed-content certification until Stage 4_M is certified across all four owner contexts. It is ready for Luna's targeted engineering review, but not yet ready for a VERIFIED certification decision until the remaining cell-ownership, modality and rotation gates are closed.
