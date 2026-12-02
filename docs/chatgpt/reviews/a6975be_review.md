# Adversarial Review — `a6975be`

**Commit:** `a6975bec67dd7d1d797445de80ffb84d7a129c2b`  
**Branch:** `feat/book-redesign`  
**Parent:** `0747516dac7fd5dea89b247dfa3273403af7b049`  
**Commit message:** `feat(book): complete Phase 4 semantics and navigation`  
**Review disposition:** **REVISE — do not treat the Phase 4 implementation as fully closed until the findings below are adjudicated and resolved.**  
**Review type:** Static, adversarial source review of the exact commit and relevant surrounding contracts. No test suite was independently executed as part of this review.

---

## 1. Executive assessment

The commit delivers substantial Phase 4 functionality:

- LP014 adds revision-owned semantic relationship persistence and two relationship digests.
- The domain model defines a finite relationship vocabulary and endpoint matrix.
- The assembler derives objective, concept-coverage, LearningUnit-prerequisite, and Concept-prerequisite edges.
- The repository persists and hydrates those edges, checks Concept row/run/version bindings, and recomputes digests on hydration.
- Navigation is implemented as a deterministic, read-only projection of a hydrated BookRevision.
- The projection retains source numbering evidence, source/page anchors, parent links, source-authored links, and unresolved diagnostics.

The implementation is directionally consistent with the approved Phase 4 architecture. The review nevertheless found contract gaps around exact run provenance, unresolved-edge run requirements, evidence-to-claim binding, and numbering-evidence attribution. There is also stale completion evidence in the documentation.

These are not requests for a broader LMS, general graph framework, new TOC persistence, or public API redesign. The remediation below is deliberately bounded to the Phase 4 contracts already in scope.

### Findings summary

| ID | Severity | Area | Finding |
|---|---|---|---|
| A6975BE-01 | High | Revision/run provenance | A semantic edge is pinned to a same-document ProcessingRun, but the BookRevision does not persist or enforce that this is the run that produced its canonical source snapshot. |
| A6975BE-02 | Medium | Domain/persistence contract | The domain permits unresolved semantic edges without a ProcessingRun, while persistence requires every relationship row to have one. |
| A6975BE-03 | Medium | Semantic evidence | Evidence records are not validated against the exact relationship claim/endpoints; generic evidence payloads can be unrelated to the assertion they accompany. |
| A6975BE-04 | Medium | Navigation/numbering | Accepted numbering evidence is selected by resolved structure key and grade, without proving that the evidence belongs to that structure candidate's exact source heading. |
| A6975BE-05 | Low | Validation/documentation | Phase 4 completion documents still state that the changes were not committed or pushed, which is false at this commit. |

---

## 2. Detailed findings and required solutions

### A6975BE-01 — BookRevision does not prove that semantic edges use the ProcessingRun that produced its source snapshot

**Severity:** High  
**Components:**
- `src/learning_platform/models/book.py`
- `src/learning_platform/stages/book_assembler/assembler.py`
- `src/learning_platform/pipeline/book_pipeline.py`
- `src/learning_platform/infrastructure/persistence/repositories/book.py`
- `src/learning_platform/infrastructure/persistence/models/book_revision.py`
- LP014 migration

**Evidence**

1. `BookRevisionManifest` records source document ID, source digest, and source archive ID, but has no exact `processing_run_id` or canonical `source_snapshot_id`.
2. `BookAssembler.assemble(...)` accepts `processing_run_id` separately from the supplied `CanonicalDocument` and `source_snapshot_id`. The assembler verifies Concept bindings against the supplied run, but it does not prove that the supplied canonical document/snapshot was produced by that same run.
3. `BookPipeline.run()` currently follows the correct path: it loads the canonical snapshot by the requested ProcessingRun, hydrates that snapshot's images, and loads LearningUnits and Concepts from that run. This protects the ordinary pipeline path, but the invariant is not carried into the immutable revision contract.
4. `BookRepository._semantic_relationship_rows()` checks that all edges share one ProcessingRun and that the run belongs to the same document. It does not compare that run with a ProcessingRun identity recorded on the BookRevision or with the run owning the canonical source snapshot.
5. The LP014 relationship row has a same-document ProcessingRun FK and exact Concept-storage-row/run FKs. Those constraints prove the Concept belongs to the edge's run; they do not prove the edge's run produced the source content represented by the revision.

**Failure scenario**

A caller assembles a BookRevision from canonical source snapshot A but supplies ProcessingRun B from the same document for the semantic relationship inputs. Concepts and LearningUnits from B can be internally consistent with the relationship rows, and the repository's same-document checks can pass. The resulting revision then contains source content from A and semantic assertions derived from B without a persisted invariant proving that the two belong together.

The normal `BookPipeline` path presently supplies matching values, but correctness depends on caller discipline rather than a durable revision-level contract. This is especially important because semantic relationships are revision-owned and their digests are intended to make the relationship interpretation reproducible.

**Required solution**

1. Add exact source-processing provenance to the revision contract:
   - `processing_run_id` (the run that produced the canonical source snapshot used for assembly);
   - `source_snapshot_id` (the exact canonical snapshot identity).
2. Persist those values on the BookRevision row through a **new forward-only additive migration**. Do not edit LP014 or any earlier migration.
3. Add database constraints tying the revision's document/run and snapshot/run/document identities together, using the existing composite-key conventions. If the canonical snapshot table cannot support the required composite FK, document the exact limitation and use a repository transaction check plus a persisted immutable identity; do not silently weaken the invariant.
4. Require every relationship's `processing_run_id` to equal the revision's `processing_run_id`, including unresolved relationships.
5. In `BookAssembler`, validate that the supplied source snapshot/document provenance matches the supplied ProcessingRun. In `BookRepository`, repeat the check at persistence and hydration boundaries.
6. Include the exact source-run/snapshot identity in the revision fingerprint inputs. Preserve deterministic reuse only when the source identity and semantic endpoint bindings satisfy the approved revision-reuse rule.
7. Add adversarial tests:
   - source snapshot from run A + Concepts from run B, same document: reject;
   - source snapshot from another document: reject;
   - relationship run differs from revision run: reject in domain and repository;
   - matching run/snapshot/Concept bindings: round-trip succeeds;
   - revision reuse across runs follows the explicit fingerprint rule and cannot silently retain stale endpoint bindings.

**Acceptance criteria**

- A hydrated BookRevision identifies exactly which ProcessingRun and canonical source snapshot produced its source content.
- Every semantic edge is pinned to that same run.
- No same-document-only check is treated as proof of exact source-run identity.
- The ordinary BookPipeline path remains functional and existing historical revisions are handled explicitly without fabricated provenance.

---

### A6975BE-02 — Unresolved semantic edges may be valid in the domain but cannot be persisted

**Severity:** Medium  
**Components:**
- `src/learning_platform/models/book.py`
- `src/learning_platform/infrastructure/persistence/repositories/book.py`
- `src/learning_platform/infrastructure/persistence/models/book_revision.py`
- LP014 migration

**Evidence**

- `BookSemanticRelationship.endpoint_matrix_is_valid()` requires `processing_run_id` only when status is not `UNRESOLVED`.
- `BookRevision.validate_revision_contract()` collects non-null relationship run IDs and rejects multiple runs, but permits unresolved relationships whose run ID is null.
- `BookSemanticRelationshipRow.processing_run_id` is non-nullable.
- `BookRepository._semantic_relationship_rows()` rejects a relationship collection if its run-ID set contains `None`, or if the set is not exactly one run.

**Failure scenario**

A caller can construct a domain-valid BookRevision containing an unresolved semantic relationship with no ProcessingRun. The aggregate validates, but saving it fails later in the repository. The domain contract therefore describes a state that the persistence contract cannot represent.

This is particularly confusing for unresolved edges: unresolved means the semantic endpoint or assertion is not accepted, not that the provenance of the processing execution is unknown.

**Required solution**

1. Require a non-null exact `processing_run_id` for **every newly created semantic relationship**, regardless of accepted/inferred/unresolved status.
2. Require all relationships in one revision to use the revision's exact ProcessingRun (also covered by A6975BE-01).
3. Keep unresolved endpoint identities nullable where the approved unresolved-state matrix permits them; do not conflate unresolved semantic endpoints with missing execution provenance.
4. If a genuinely legacy/unbound relationship representation must be supported, model it as a separate explicitly non-persistable/legacy type or migration state. Do not weaken the new LP014 row's non-null run constraint.
5. Add a domain test proving an unresolved relationship without a run is rejected, plus a repository round-trip test proving an unresolved relationship with a run and unresolved endpoint is persisted and hydrated.

**Acceptance criteria**

Every domain-valid new semantic relationship is representable by the persistence schema. An unresolved endpoint remains visible and non-authorizing, while its producing ProcessingRun remains exact and mandatory.

---

### A6975BE-03 — Evidence records are not bound strongly enough to the relationship claim and its endpoints

**Severity:** Medium  
**Components:**
- `src/learning_platform/models/book.py`
- `src/learning_platform/stages/book_assembler/assembler.py`
- `src/learning_platform/infrastructure/persistence/repositories/book.py`

**Evidence**

- `BookSemanticRelationshipEvidence` validates that source locations refer to IDs listed in that evidence object's `source_node_ids`.
- `BookRevision.validate_revision_contract()` validates that evidence source-node IDs belong to the revision's canonical source inventory.
- `BookSemanticRelationship.endpoint_matrix_is_valid()` requires a non-empty evidence list for accepted/inferred edges.
- The relationship model does not validate that the evidence's reference/details actually identify the relationship's declared endpoints or substantiate its relationship type.
- The assembler's LearningUnit prerequisite derivation writes `reference=str(dependent.id)` and `details={"declared_prerequisite_id": ...}`, but the domain model does not verify that these values equal the relationship's dependent and prerequisite IDs.
- Concept-prerequisite evidence similarly records source/target information in generic metadata without a domain-level check that the metadata matches the exact Concept endpoints.

**Failure scenario**

An accepted prerequisite edge can carry an evidence object whose source IDs are valid members of the Book's source inventory, but whose declaration metadata refers to a different prerequisite/dependent pair. The evidence object is syntactically valid and its digest is stable, yet the evidence does not support the actual edge.

A digest proves that the evidence payload has not changed since it was hashed. It does not prove that the evidence payload belongs to the assertion.

**Required solution**

1. Introduce finite, typed evidence payloads (or equally strict type-specific validators) for the four supported relationship types. Do not introduce arbitrary graph predicates or a generalized evidence framework.
2. Enforce relationship-specific evidence correspondence:
   - `SUPPORTS_OBJECTIVE`: the evidence must identify the exact LearningUnit and objective claim, and its source anchors must be consistent with the mapping evidence used to select the Book target.
   - `COVERS_CONCEPT`: the evidence must identify the exact Concept semantic identity and source anchors that overlap the target's source lineage. At repository validation, verify those anchors against the exact persisted Concept version's source-node inventory.
   - `LEARNING_UNIT_PREREQUISITE_OF`: explicit declaration evidence must identify the exact dependent LearningUnit and prerequisite LearningUnit. Validate both IDs against the relationship endpoints; retain the fact that the declaration came from `LearningUnit.prerequisite_ids`.
   - `CONCEPT_PREREQUISITE_OF`: evidence must identify the exact prerequisite and dependent Concept semantic IDs and the exact mention/evidence source-node IDs from the run-scoped Concept relationship.
3. Reject evidence whose typed endpoint IDs disagree with the relationship fields. Do not merely retain a warning for an accepted edge.
4. Keep inferred/unresolved edges visible with their evidence and findings, but do not let them become downstream-authorizing.
5. Add negative tests that swap one endpoint ID in the evidence while leaving the relationship endpoints unchanged; the domain/repository must reject the record. Add positive tests for each relationship type and its exact evidence contract.

**Acceptance criteria**

For every accepted relationship, a reviewer can trace not only to valid source nodes, but also from the evidence record to the exact endpoint pair and claim represented by the edge. Inferred and unresolved edges remain non-authoritative.

---

### A6975BE-04 — Navigation numbering can select high-grade evidence not anchored to the resolved structure node

**Severity:** Medium  
**Components:**
- `src/learning_platform/services/book_navigation_projection.py`
- `src/learning_platform/models/book.py`
- `tests/unit/test_book_navigation_projection.py`

**Evidence**

- `_accepted_source_number()` selects numbering evidence from candidates associated with a structure key when the candidate is ACCEPTED and the evidence is `heading_numbering` with HIGH grade and a non-empty string `details["number"]`.
- It does not require the evidence's `source_node_ids` to be the candidate's source heading IDs.
- It does not validate `details["anchor_node_id"]` against the candidate's source node IDs or the resolved structure node's source anchors.
- `BookRevision.validate_revision_contract()` checks that candidate evidence source IDs are in the revision-wide source inventory, but does not require candidate evidence anchors to belong to that candidate's own source nodes.

**Failure scenario**

A malformed or incorrectly hydrated ACCEPTED candidate can resolve to structure node A while carrying HIGH-grade `heading_numbering` evidence from unrelated source node B. The navigation projection can display B's number on A. The number is source-derived and high-grade, but it is attributed to the wrong navigation target.

The existing projection tests cover accepted numbering and ambiguity, but the implementation contract also needs to reject misattributed evidence.

**Required solution**

1. Strengthen `BookRevision` validation:
   - candidate evidence source IDs must be a subset of that candidate's `source_node_ids` (unless a specific evidence kind explicitly documents a multi-node comparison contract);
   - for `heading_numbering`, the evidence anchor must identify the candidate's exact heading source node;
   - an accepted candidate's source anchors must be consistent with the resolved structure node's source anchors.
2. Strengthen `_accepted_source_number()` defensively:
   - ignore and diagnose evidence whose anchor does not match the candidate and structure target;
   - require the candidate's heading text/number evidence to be internally consistent;
   - never fall back to a number from another candidate or nearby node.
3. Add adversarial tests:
   - accepted candidate for Chapter A with numbering evidence anchored to Chapter B;
   - `anchor_node_id` disagrees with evidence source IDs;
   - candidate resolves to a structure node whose source anchors do not contain the candidate heading;
   - two valid, conflicting accepted numbers remain explicitly ambiguous;
   - a valid accepted number remains stable under title/ordering changes that do not change its source anchor.

**Acceptance criteria**

A navigation number is displayed only when the exact accepted heading candidate and its source numbering evidence are demonstrably bound to the same resolved structure node. Otherwise, omit the number and emit a deterministic diagnostic.

---

### A6975BE-05 — Phase 4 validation/design documents contain stale commit-state assertions

**Severity:** Low  
**Components:**
- `docs/chatgpt/validation/book-creation-validation-plan.md` §9.16
- `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md` §18.4
- `docs/learning_platform_Arch_Eng_Recommendations.md`
- Related Phase 4 remediation inventory, if it repeats the same statement

**Evidence**

The Phase 4 completion entries state that no commit or push was made and that the implementation remained uncommitted/unpushed. The reviewed implementation is now committed as `a6975bec67dd7d1d797445de80ffb84d7a129c2b` and pushed to `feat/book-redesign`.

**Failure scenario**

A future reviewer reading the validation plan or architecture document receives contradictory repository-state evidence: the same documents claim the implementation is both uncommitted and committed. This makes the audit trail unreliable and can cause reviewers to validate the wrong tree.

**Required solution**

1. Update the Phase 4 completion record to identify commit `a6975bec67dd7d1d797445de80ffb84d7a129c2b`, branch `feat/book-redesign`, and its parent `0747516dac7fd5dea89b247dfa3273403af7b049`.
2. Replace statements that the implementation is uncommitted/unpushed with the actual committed/pushed state.
3. Preserve all qualification limitations:
   - scoped Phase 4 regression: 553 passed, 1 skipped (as reported in §9.16);
   - dedicated PostgreSQL LP014 qualification: 1 passed (as reported);
   - default suite: 4 failed, 2,147 passed, 13 skipped, 15 errors (as reported);
   - known `a2_p06` render-pin mismatch remains;
   - OCR model download/DNS failures and server settings-validation errors remain separately classified;
   - overall B1–B6 qualification is not claimed.
4. Do not rewrite the test history as though the default suite passed. No new test result may be recorded unless it is actually executed and captured.

**Acceptance criteria**

The architecture, validation plan, implementation inventory, and recommendation ledger agree on the exact Phase 4 commit and preserve the non-green default-suite status and residual risks.

---

## 3. Positive observations and preserved boundaries

The following are sound directions and should be preserved during remediation:

1. **Finite semantic vocabulary.** The implementation uses a bounded set of relationship types rather than introducing arbitrary predicates.
2. **Identity separation.** Concept semantic IDs remain distinct from persisted Concept storage IDs. LP014 composite FKs bind exact storage rows to their producing ProcessingRun.
3. **Digest separation.** Semantic assertion content and exact Concept endpoint bindings have separate deterministic digests. Hydration recomputes both and fails closed on mismatch.
4. **Revision fingerprint integration.** The assembler incorporates relationship digests into the revision fingerprint inputs, so different relationship interpretations/bindings do not silently reuse the same fingerprint.
5. **No historical fabrication.** LP014 gives pre-existing revisions an empty relationship set and does not invent historical Concept provenance.
6. **Prerequisite direction.** LearningUnit prerequisites are normalized from the dependent-side declaration to prerequisite → dependent; Concept prerequisites remain inferred and non-authorizing.
7. **Cycle validation.** The domain checks accepted/inferred prerequisite graphs for cycles.
8. **Read-only navigation.** Navigation is derived from the hydrated revision; no second TOC table or navigation persistence model was introduced.
9. **Unresolved navigation is retained.** Missing, unsupported, and ambiguous source targets are represented as unresolved links with diagnostics rather than guessed by title or proximity.
10. **Numbering policy.** The projection does not synthesize ordinal numbers from order alone; PART remains a semantic grouping type.
11. **Qualification honesty.** The validation plan does not claim overall B1–B6 qualification and records the default-suite failures/errors separately from the scoped Phase 4 regression.

Do not weaken these properties to close the findings.

---

## 4. Validation evidence and limitations

The commit's validation document (§9.16) reports:

- Combined Phase 4 regression: **553 passed, 1 skipped, 6 warnings**.
- Ruff over touched implementation/test files: passed.
- `git diff --check`: passed.
- LP migration chain check: valid, head `lp014`.
- Dedicated PostgreSQL LP014 qualification: **1 passed**; catalog verification reported head `lp014`, 21 constraints, 4 indexes, and zero remaining test relationship rows.
- Default suite: **4 failed, 2,147 passed, 13 skipped, 15 errors**. The recorded causes include OCR model download/DNS failures, the known unrelated `a2_p06` render-pin mismatch, and server tests failing settings validation before database connection.

These are **reported repository evidence**, not results independently reproduced during this review. No GitHub Actions push workflow runs were returned for this commit. This review did not execute pytest, Ruff, migrations, or database commands.

The default suite is not green. The scoped Phase 4 regression does not qualify overall B1–B6, and the reported PostgreSQL qualification applies only to the dedicated isolated test database.

---

## 5. Remediation instructions for Luna

1. Address findings A6975BE-01 through A6975BE-04 with the smallest changes that enforce the existing Phase 4 contracts.
2. Address A6975BE-05 as a documentation-only correction.
3. Do not edit LP001–LP014. Any schema extension required by A6975BE-01 must be a new forward-only migration and must be separately qualified on dedicated isolated SQLite and PostgreSQL databases.
4. Do not access or migrate a production/shared database.
5. Add focused negative tests for every failure scenario described above, plus positive round-trip regressions.
6. Run the relevant scoped test population, Ruff, migration-chain checks, and isolated database qualification. Record exact commands, environment, counts, and raw evidence locations.
7. Re-run the default suite only if the required environment is available. Keep the known failures/errors visible; do not weaken unrelated tests or claim the suite is green.
8. Update the durable recommendation ledger, canonical design where necessary, remediation inventory, and validation evidence. Preserve the distinction between a finding being implemented, tested, and qualified.
9. Report any finding that cannot be closed without a new architectural decision. Do not silently substitute an application-only check for a required persisted identity constraint.
10. Stop for review after the remediation. **Do not commit or push production implementation changes without separate explicit authorization.**

This review document is the only artifact authorized for commit by the owner.
