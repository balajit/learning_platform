# Adversarial review — Phase 5 commit a57eca2

**Reviewed commit:** `a57eca25a1d78c32145c0280e5e35848453396ce`  
**Branch:** `feat/book-redesign`  
**Parent:** `0e7f01587829d0ce36507cb50fe89c805c72374f`  
**Commit message:** `feat(book): complete Phase 5 persistence qualification`  
**Review disposition:** **REVISE**  
**Review type:** Static code and evidence review. No tests, linters, migrations, or database operations were independently executed by the reviewer.

## 1. Executive assessment

Phase 5 makes useful, appropriately bounded progress:

- `BookRepository.save_revision()` now streams child-row construction through explicit batches of at most 250 ORM rows while preserving caller-owned transaction boundaries.
- The new Curator handling prevents unknown preserved content from being passed to learning agents as if it were supported text. Mixed nodes receive an omission notice; unknown-only nodes fail rather than being marked complete.
- The new replay test exercises reconstruction from persisted canonical snapshot and run-selected artifacts after deleting the original PDF.
- The change records the owner's student-data boundary and upstream Book-segmentation boundary. It does not add learner-owned persistence, external-consumer lifecycle behavior, source segmentation, or a migration.

The Phase 5 closeout is directionally sound, but the replay evidence does not yet establish the full P5-01 reproducibility claim for non-empty configurations or complete Book content. Static-check evidence also omits several changed Python files.

These findings do not imply that the reported Phase 5 test run failed. They identify gaps between the acceptance claim and what the persisted contract/tests currently prove.

## 2. Findings

### A57ECA2-01 — Medium: non-empty effective configuration is not reproducible from a persisted revision

**Evidence**

- `src/learning_platform/stages/book_assembler/assembler.py`: `BookAssembler.assemble()` accepts a `configuration: dict[str, Any] | None` input, normalizes it to `effective_configuration = configuration or {}`, and stores only its SHA-256 `configuration_digest` in the manifest/fingerprint.
- `src/learning_platform/models/book.py`: `BookRevisionManifest` contains `configuration_digest`, but no canonical configuration payload or immutable configuration reference.
- `src/learning_platform/infrastructure/persistence/models/book_revision.py` and `.../repositories/book.py`: persistence likewise stores/hydrates the digest, not the effective configuration.
- The Phase 5 replay test, `tests/unit/test_pagewise_run_attach.py::test_book_revision_replays_from_persisted_run_inputs`, calls the assembler without `configuration`. The production pagewise caller in `src/learning_platform/pipeline/document/structure.py` also omits it, so the tested/current path hashes the empty configuration `{}`.
- The P5-01 inventory claims reproducibility from persisted source, run, mapping, algorithm, and effective-configuration inputs.

**Gap**

A digest proves equality with a configuration that is already known; it does not recover the configuration. The current default path is reproducible with an empty configuration, but a revision assembled with a non-empty configuration cannot be independently reconstructed from its persisted manifest and artifacts alone. The replay test does not exercise that case.

**Required solution**

1. Establish one explicit contract:
   - Either configuration is intentionally unsupported for persisted Book assembly for now. In that case, reject non-empty configuration at the persistence/replay boundary and document that all effective behavior must be represented by the persisted algorithm/version fields; or
   - Persist the canonical effective configuration (or a durable immutable configuration identifier with a guaranteed resolver) alongside its digest. Verify the digest on hydration/replay and include the configuration identity in the revision fingerprint.
2. Do not treat a digest alone as the replay input.
3. Add a non-empty-configuration replay test that removes the original source PDF, reconstructs from persisted inputs, and proves the exact configuration is recovered and digest-verified.
4. **Approval boundary:** Phase 5 did not authorize schema changes/migrations. Do not add a migration or alter existing migration history to address this. If the chosen durable representation requires a schema change, stop and present the minimal schema proposal for separate owner approval. A fail-closed restriction on unsupported non-empty configuration may be implemented without expanding schema scope if consistent with existing callers.

**Acceptance evidence**

- A non-empty configuration either fails closed with a clear documented contract, or is fully recoverable from persisted revision-owned data.
- Tampered configuration payload/reference is rejected by digest verification.
- Replay succeeds without access to process-local configuration or the original PDF.

### A57ECA2-02 — Medium: replay test proves identity reuse, not full semantic-output equivalence

**Evidence**

- `tests/unit/test_pagewise_run_attach.py::test_book_revision_replays_from_persisted_run_inputs` compares the replayed and persisted revision IDs, revision fingerprints, configuration digests, and ordered content stable keys, then verifies repository reuse.
- It does not compare the replayed and persisted structure tree, typed content payloads, source dispositions, structural candidates/evidence, LearningUnit mappings, semantic relationships/evidence, source locations/lineage, validation diagnostics, or asset-reference state as a complete canonical output.
- `docs/chatgpt/validation/book-creation-validation-plan.md` §9.18 describes this as deterministic assembly replay.

**Gap**

Matching revision identity/fingerprint and stable content keys is useful, but it is not a direct assertion that all semantically significant persisted outputs were reproduced. A replay defect affecting payload content, mappings, dispositions, relationships, or diagnostics could escape the current assertions if the fingerprint inputs did not independently capture that output difference.

**Required solution**

1. Add a deterministic replay-equivalence projection/digest over all semantically significant BookRevision output:
   - structure hierarchy, node types/titles/order/anchors and content references;
   - typed content payloads, source-node IDs/locations, transformation lineage, and content relationships;
   - source dispositions and ownership;
   - structural candidates and their evidence/decisions;
   - LearningUnit mappings and evidence;
   - semantic relationships, typed evidence, endpoint bindings, status, and provenance;
   - validation status and diagnostics;
   - asset identity/status/digests.
2. Exclude only genuinely non-semantic volatile fields (for example, creation timestamps) and document those exclusions. Do not exclude provenance, version, evidence, or endpoint-binding fields.
3. Compare the replayed projection with the hydrated persisted revision in the replay test. Prefer a canonical serializer/digest shared by the test and the domain contract rather than a partial hand-maintained list of assertions.
4. Add a negative regression that mutates one semantically significant output field and demonstrates that the equivalence check fails.

**Acceptance evidence**

The replay test proves equality of the complete canonical semantic output, in addition to revision identity/fingerprint and repository reuse. Its documentation states precisely which volatile fields are excluded.

### A57ECA2-03 — Low: reported Ruff checks do not cover all changed Python files

**Evidence**

The commit changes these Python files:

- `src/learning_platform/agents/curator/orchestrator.py`
- `src/learning_platform/infrastructure/persistence/repositories/book.py`
- `tests/unit/test_agent_pipeline.py`
- `tests/unit/test_book_navigation_projection.py`
- `tests/unit/test_book_revision_repository.py`
- `tests/unit/test_pagewise_run_attach.py`

Validation §9.18 records Ruff check and format-check commands for only:

- `src/learning_platform/infrastructure/persistence/repositories/book.py`
- `tests/unit/test_book_revision_repository.py`

**Gap**

The recorded static-check evidence does not cover the Curator implementation or the other changed tests. The focused pytest population does include the new Curator/navigation tests, but that is not a substitute for lint/format validation.

**Required solution**

Run and record both Ruff check and Ruff format check against all six changed Python files (or the repository's established changed-file command that demonstrably covers exactly this set). Record the exact commands, exit codes, and results in validation §9.18. Do not claim repository-wide Ruff cleanliness unless the repository-wide command is run and passes.

**Acceptance evidence**

All changed Python files are covered by successful lint and format checks, with exact commands and results recorded.

## 3. Scope and qualification observations

These are not additional findings; they define what this review considers correctly bounded or still limited.

### 3.1 Correctly preserved owner boundaries

- Student profiles, progress, bookmarks, highlights, personal annotations/notes, and learner-to-content associations remain outside `learning_platform`, in the external consumer's environment.
- Phase 5 validates internal exact-revision references only. It does not introduce learner-owned models, persistence, APIs, integrations, or cross-revision student-reference remapping.
- Oversized source-document splitting and the part-size threshold remain upstream-owned. This layer processes each resulting Book independently.
- No migration, production/shared database operation, or deployment is reported for this phase.

Do not weaken or reinterpret these boundaries while addressing the findings.

### 3.2 Bounded persistence claim

The implementation uses generator-based row construction and flushes batches of at most 250. The synthetic test creates 519 structure rows and 519 content rows and observes no more than 250 pending ORM rows. This supports the narrow claim that pending child ORM row staging is bounded by the configured batch size.

It does **not** establish a constant-memory Book save. The full revision/domain graph, `_walk_structure()` result, stable-key-to-ID maps, disposition map, and database storage still scale with the individual Book. The validation document correctly records that the tracemalloc result excludes SQLite native allocations and is not a production capacity target. Preserve that limitation; do not describe the entire large-Book persistence path as memory-bounded.

No new collection-read API is justified solely for a hypothetical future consumer. The recorded 13-SELECT test and caller audit are scoped to current single-revision consumers; retain that qualification rather than claiming multi-revision batch-read performance.

### 3.3 Unknown-content handling

The Curator change is a positive correction: `UnknownBookContent` is excluded from agent input, mixed supported/unknown nodes receive an explicit omission notice, and unknown-only nodes are marked failed rather than completed. Keep the original unknown payload lossless in persistence/navigation/Reviewer paths; never convert unknown content into supported text merely to avoid a failed learning-agent node.

## 4. Recorded validation evidence and limitations

The commit's validation document §9.18 reports:

- persisted-input replay: 1 passed;
- synthetic per-Book batch persistence: 1 passed; 519 structure rows, 519 content rows, maximum 250 pending ORM rows, 0.2422s, 1,692,634 traced Python bytes;
- single-revision hydration: 1 passed; 13 SELECTs;
- focused Phase 5 regression: 79 passed, 6 warnings;
- Ruff check and format check passed for the two files listed under A57ECA2-03.

These results are **reported by the repository documentation and were not independently rerun** during this review. The commit-specific GitHub Actions push-run lookup returned no runs. The historical non-green default-suite and overall B1–B6 limitations remain in force; Phase 5 completion must not be represented as overall platform qualification.

## 5. Luna remediation instructions

1. Read and resolve A57ECA2-01 through A57ECA2-03. Use each finding's evidence, required solution, and acceptance evidence above as the implementation contract.
2. Make the smallest changes necessary. Preserve all Phase 5 owner boundaries and the positive behavior recorded in §3.
3. Do not add learner/student data, external-consumer integrations, external reference lifecycle behavior, source segmentation, generalized Book/LMS abstractions, or unrelated refactors.
4. Do not modify existing migration history. No migration, production/shared database access, or deployment is authorized. If A57ECA2-01 cannot be closed without schema change, stop and request the separate owner decision described in that finding.
5. Run focused tests for the affected replay/configuration, Curator, and repository behavior. Run Ruff check and format check over every changed Python file. Record exact commands, exit codes, counts, and environment in validation §9.18.
6. Keep the existing default-suite failures and qualification limitations visible. Do not claim overall B1–B6 qualification from this remediation.
7. Update the Phase 5 inventory and architecture/validation records only where the evidence or contract actually changes. Keep VERIFIED, PARTIAL, BLOCKED, and DEFERRED states distinct.
8. Do not commit or push implementation changes. Stop after implementation and validation, provide the diff and evidence, and wait for explicit owner review/authorization.

## 6. Final disposition

**REVISE — three findings (two Medium, one Low).**

The Phase 5 implementation is materially useful and respects the approved ownership boundaries. Close the configuration-replay contract and full replay-equivalence evidence before treating P5-01 as fully verified; complete static checks for all changed Python files before treating the commit's static validation record as complete. No overall B1–B6 qualification is implied.
