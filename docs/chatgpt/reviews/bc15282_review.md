# Adversarial Review — Commit `bc15282`

**Repository:** `balajit/learning_platform`  
**Branch:** `feat/book-redesign`  
**Reviewed commit:** `bc15282acd9b4b3e0a3b05d9b6ecb5ace30d67a6`  
**Commit message:** `feat(book): preserve semantic content and asset references`  
**Review date:** 2026-12-02  
**Disposition:** **REVISE — Phase 3 implementation is directionally sound, but the gaps below should be resolved before the Phase 3 closure claim is accepted without qualification.**

## 1. Executive assessment

The commit makes meaningful progress in preserving semantic content and avoiding image-byte duplication in Book JSON:

- `WorkedExample` is represented as a distinct canonical discriminator and mapped explicitly to `WorkedExampleContent`.
- Exercise, Question, Callout, and WorkedExample remain separate types.
- Book content carries source lineage, locations, transformation metadata, and typed relationship records.
- Unknown canonical discriminators have an explicit preservation path.
- Figure references use a SHA-256 identity plus source occurrence and exact snapshot identity; binary image data remains in the existing document-image store.
- The primary pipeline and pagewise attachment paths pass snapshot-derived image inventories into assembly.
- Relationship metadata is persisted and reconstructed through the existing Book content metadata JSON, without a new table or migration.

The core design is appropriate for the authorized scope. The main concern is that some guarantees are enforced only along the currently exercised happy path. The assembler and domain model do not fully enforce the broader canonical input and relationship contracts, and the unknown-content path does not apply the same asset-locator sanitization as the typed Figure path.

This review is a static review of the exact commit and its changed source/tests/docs. I did not independently execute the test suite. Test counts in §5 are the evidence recorded in the commit's validation document, not independently reproduced results.

## 2. Findings

### BC15282-01 — Medium: nested relationships depend on populated `children`, not the canonical parent-child contract

**Locations**

- `src/learning_platform/stages/book_assembler/assembler.py`: `_source_occurrences()` / `_collect()` (approximately lines 830–899).
- `src/learning_platform/stages/book_assembler/assembler.py`: relationship construction iterating `node.children` (approximately lines 557–574).
- `src/learning_platform/models/document.py`: `CanonicalDocument.rebuild_index()` (flat-list reconstruction using `parent_id`).

**Defect**

The canonical document model explicitly supports two representations: a nested tree and a flat node list linked by `parent_id`. `CanonicalDocument.rebuild_index()` reconstructs `children` for the flat representation. The assembler, however, derives nested Book relationships exclusively by iterating `node.children`.

Consequently, a caller that supplies a valid flat canonical document without first calling `rebuild_index()` can have every source node materialized while losing the nested list/form relationship edges. This is a silent semantic loss: source inventory and content blocks may still look complete, but the intended nesting is absent from the Book relationship graph.

The current repository hydration path calls `rebuild_index()`, which reduces exposure in that path; it does not make the assembler contract safe for all valid `CanonicalDocument` inputs or future callers.

**Required resolution**

- Establish one explicit hierarchy-normalization boundary before relationship construction, or derive the relationship inventory from both `children` and `parent_id`.
- Reconcile both representations when both are present. Conflicting parent declarations, duplicate child edges, self-parenting, and cycles must fail closed or produce explicit invalid diagnostics; do not silently choose one representation.
- Preserve deterministic sibling order. Use the canonical child order where present and a documented stable order for parent-id-only input; do not infer semantic order from UUID.
- Keep the source-node inventory occurrence-first and avoid mutating the caller's canonical document as an incidental side effect.

**Required regression tests**

1. Nested-tree input produces the expected ordered nested edges.
2. Flat `parent_id`-only input produces the same edges after normalization.
3. Hybrid flat+nested input produces one edge per relationship, not duplicates.
4. Conflicting `parent_id` and `children` declarations are rejected/diagnosed.
5. Cyclic and self-parent relationships are rejected/diagnosed.
6. A round-trip through Book persistence preserves the normalized edge set.

### BC15282-02 — Medium: dangling explicit Reference/Link targets are silently omitted from the relationship inventory

**Locations**

- `src/learning_platform/stages/book_assembler/assembler.py`: Reference/Link target handling (approximately lines 612–645).
- `tests/unit/test_book_assembler_boundaries.py`: unresolved caption/continuation coverage (approximately line 593).

**Defect**

The assembler creates a `FIGURE_REFERENCE` relationship only when `target_id` is non-null, the target node is found in the source inventory, and that target is a Figure. If a Reference or Link has an explicit non-null `target_id` that is absent from the source inventory, the relationship builder emits no relationship and no corresponding finding.

The original `target_id` remains inside the typed payload, but the relationship inventory does not distinguish a valid non-Figure target from a dangling explicit target. This differs from the treatment of missing Figure caption and list-continuation targets, which are represented as unresolved relationships and produce an ERROR diagnostic. It also leaves the documented rule that missing explicit relationship targets remain unresolved with a validation error incompletely enforced.

**Required resolution**

- Preserve the distinction between (a) an explicit target that resolves to a non-Figure node, (b) an explicit target that resolves to a Figure, and (c) an explicit target that does not exist in the source inventory.
- For (c), emit a deterministic unresolved-reference diagnostic tied to the source content block and target ID. If the existing relationship enum is intentionally Figure-specific, do not mislabel every dangling internal link as a Figure reference; add a suitably typed unresolved internal-reference representation or a dedicated validation diagnostic.
- Ensure the revision validation report becomes INVALID for an unresolved explicit target where the contract requires it, and ensure readiness cannot treat it as resolved.
- Preserve the original target ID and source payload for diagnosis and future repair.

**Required regression tests**

- Reference and Link to an existing Figure produce resolved Figure-reference relationships.
- Reference and Link to an existing non-Figure target do not produce a false Figure-reference edge.
- Reference and Link with a missing explicit target produce a deterministic ERROR finding and an explicit unresolved outcome.
- Null target IDs remain ordinary unlinked content and do not create false findings.
- Persistence/hydration retains the unresolved target and its diagnostic.

### BC15282-03 — Medium: relationship validation checks lineage and cycles but not relationship endpoint semantics

**Locations**

- `src/learning_platform/models/book.py`: `BookContentRelationship` (approximately lines 156–176).
- `src/learning_platform/models/book.py`: `BookRevision.validate_revision_contract()`, relationship validation and nested-cycle checking (approximately lines 784–810).

**Defect**

The domain validator verifies that a resolved target key exists, that the target source ID is in the manifest, and that the target source ID belongs to the target block. It also rejects cycles in the NESTED graph.

It does not validate that the endpoint payload types are compatible with the relationship discriminator. For example, a `CONTINUATION` edge can be constructed between non-list blocks; a `FIGURE_REFERENCE` can target a non-Figure block; and a `FIGURE_REFERENCE` source can be a content type other than Reference or Link. Such malformed relationship records can pass `BookRevision` validation even though the assembler itself normally emits more constrained edges.

This is important because the domain model is also the persistence/hydration boundary. Validating only what the assembler happens to emit does not protect revisions loaded from storage or constructed by other callers.

**Required resolution**

Add relationship-type-specific domain invariants:

- `CONTINUATION`: source and target payloads must both be canonical ListBlock-derived payloads.
- `FIGURE_REFERENCE`: source payload must be Reference or Link, and target payload must be `BookFigureContent`.
- `CAPTION`: source payload must be `BookFigureContent`; the target must be an allowed caption-bearing content type under an explicit policy.
- `NESTED`: retain the existing lineage and cycle checks; additionally ensure the relationship does not contradict any available canonical parent/child evidence.
- For every relationship, validate the source endpoint and target endpoint against their respective source-node lineage, not merely the target key.

Do not overconstrain caption types without documenting the supported caption contract; captions may legitimately be represented by different text-bearing canonical types.

**Required regression tests**

Construct invalid revisions directly (without using the assembler) for every incompatible source/target type and assert validation rejects them. Retain positive cases for all currently supported relationship types, unresolved relationships, and legal nested graphs.

### BC15282-04 — Medium: unknown-content preservation can copy source-controlled asset locators into Book JSON

**Locations**

- `src/learning_platform/stages/book_assembler/assembler.py`: UnknownDocumentContent conversion (approximately lines 2164–2175).
- `src/learning_platform/stages/book_assembler/assembler.py`: `_without_image_bytes()` and `_without_asset_locators()` (approximately lines 2261–2295).
- `src/learning_platform/models/book.py`: `UnknownBookContent.original_payload`.

**Defect**

The typed Figure path applies `_without_asset_locators()`, which removes the known URI/URL/storage-key fields as well as image bytes. The UnknownDocumentContent path applies only `_without_image_bytes()`.

A future or unsupported canonical discriminator may contain fields such as `image_uri`, `image_url`, `asset_uri`, `asset_url`, or `storage_key`. Those values are currently retained in `UnknownBookContent.original_payload` and then persisted as part of Book JSON. That conflicts with the stated asset boundary that Book payloads must not copy source-controlled URI/storage locators.

This is not a reason to discard unknown payloads. It is a gap in the sanitization boundary.

**Required resolution**

- Apply a recursive, case-insensitive asset-locator sanitizer to unknown payloads while retaining all non-locator fields and the original discriminator.
- Keep image bytes excluded recursively.
- Define the locator field policy in one shared helper and use it consistently for typed Figure metadata, canonical node metadata, and unknown payloads.
- If preservation of a locator is required for a future content type, represent it as an explicit, reviewed typed reference rather than retaining an arbitrary source path.

**Required regression tests**

- Unknown payload containing nested and top-level locator fields retains all descriptive fields but omits locator values and image bytes.
- Mixed-case locator field names are removed.
- Arrays of nested unknown objects are sanitized recursively.
- Existing unknown discriminator and payload round-trip tests continue to pass for all non-locator fields.

### BC15282-05 — Low/Medium: the asset-reference domain model still permits a caller-supplied storage locator

**Locations**

- `src/learning_platform/models/book.py`: `BookAssetReference.storage_key` (approximately lines 366–382).
- `src/learning_platform/infrastructure/persistence/repositories/book.py`: content payload serialization (approximately lines 653–675).

**Defect**

The new asset contract says Book references contain a content digest, source occurrence, and exact source snapshot—not arbitrary storage paths. The assembler currently leaves `storage_key` at its empty default, and the resolver does not use it. However, `BookAssetReference` still exposes a writable `storage_key: str` field and does not reject a non-empty value. The Book repository serializes the payload as supplied.

Therefore, the no-storage-locator guarantee is currently a convention of the assembler rather than a domain invariant. A different caller, test fixture, or future transformation can create an AVAILABLE reference containing a storage path and persist it.

**Required resolution**

- Prefer removing the unused field if compatibility analysis confirms it is not required.
- Otherwise, reject non-empty `storage_key` values for the new snapshot-backed asset contract and add an explicit migration/legacy-hydration policy if old persisted payloads contain it.
- Ensure the resolver continues to use only document ID, exact snapshot ID, source-node occurrence ID, and content digest; never use a caller-supplied locator.

**Required regression tests**

- A new snapshot-backed BookAssetReference rejects a non-empty storage key.
- Valid digest/snapshot references continue to serialize and resolve.
- Legacy payload behavior is explicit and cannot authorize resolution through a legacy path.

## 3. Positive findings and scope observations

1. The explicit WorkedExample discriminator is preferable to inferring semantics from Callout text.
2. Exercise and Question remain distinct in the Book payload union.
3. Unknown future canonical discriminators are preserved rather than silently converted to `None` or dropped.
4. The Figure path hashes the actual bytes, checks decodability with Pillow, and only marks the reference AVAILABLE when the source node is in the persisted-image inventory and an exact snapshot ID is supplied.
5. The image repository's resolver checks document ownership of the snapshot, exact source-node occurrence, and content digest. Its docstring correctly leaves owner authorization to the caller.
6. The Book content repository stores relationships in a reserved metadata key and reconstructs them on hydration. It rejects a user metadata collision with that reserved key rather than overwriting user data.
7. No new migration, table, public Book asset endpoint, or dependency was introduced. This is consistent with the Phase 3 scope.
8. The Phase 3 changes do not by themselves close Phase 4–7 or overall B1–B6 qualification. The plan correctly keeps those gates separate.

## 4. Test and qualification assessment

The validation document at this commit records:

- Book-focused tests: **145 passed, 1 warning**.
- Canonical snapshot/image tests: **40 passed, 6 warnings**.
- Pagewise/document attach tests: **163 passed, 1 skipped, 6 warnings**.
- Changed-file Ruff and `git diff --check`: passed.
- Optional PDF integration: **1 skipped**, because `reportlab` was unavailable.
- Configured default suite: **2,063 passed, 10 skipped, 81 deselected, 1 failed**. The recorded failure is the existing `a2_p06` render-pin mismatch (`form_area` versus `paragraph`).

These are commit-recorded results; this review did not rerun them. The optional PDF test is skipped, not passed. The default suite is not green, and the overall B1–B6 qualification is explicitly not claimed.

The tests provide good representative coverage for typed payloads, relationship persistence round-trip, unresolved caption/continuation targets, digest mismatch, exact-snapshot resolution, and authorization-before-storage lookup on the existing document image route. The gaps in §2 identify missing adversarial coverage, not a claim that the recorded tests were not executed.

## 5. Recommended closure criteria

Do not broaden the implementation into Phase 4 navigation, new persistence schema, public asset APIs, generalized extraction heuristics, or downstream worker changes.

Before accepting Phase 3 without qualification:

1. Resolve BC15282-01 through BC15282-04 and add the listed focused regressions.
2. Resolve BC15282-05 or explicitly document why the field is a safe compatibility-only field and enforce that it is never populated or used by the new Book path.
3. Run the focused Book, canonical snapshot/image, and pagewise/document attach test populations.
4. Run changed-file Ruff and `git diff --check`.
5. Report exact commands, exit codes, counts, warnings, and skips. Do not represent the optional PDF skip as a pass.
6. Keep the known default-suite render-pin failure separate; do not modify its fixture or expectation as part of this remediation unless separately authorized.
7. Reassess the Phase 3 closure claim against the resulting source and test evidence. Do not infer Phase 4–7 authorization from this review.

**Final disposition: REVISE.** The implementation direction and core architecture are sound, but the five findings above identify enforceable contract gaps that should be addressed before treating all Phase 3 guarantees as fully closed.
