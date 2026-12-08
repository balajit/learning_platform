# 22 — Pipeline V1 P6: Persistence, Snapshot Lifecycle and Book Consumer Integration

> **Decision update — 2026-12-08 (supersedes the former Book-integration scope):** P6 is limited to canonical-output artifact persistence/reload only where needed to prove the PDF-to-CanonicalDocument pipeline. Book projection and application integration are a later phase and are out of scope. Keep persistence in the existing `infrastructure/persistence/` Row/Repository boundary; do not create `pipeline/v1/persistence/`. Prefer no schema changes, but make the smallest justified additive change if existing schema cannot store/retrieve required canonical output or page-associated diagnostic artifacts. Normal execution persists the source archive, final canonical output and required reconciliation/quality result. Detailed intermediate artifact capture is disabled by default but must be configurable per run and targetable to a particular page for triage, enabling all relevant stage artifacts for that page. Math and tables need especially rich diagnostic artifacts. Define retention/size controls and ensure diagnostic mode does not change canonical semantics. Pipeline stages must remain persistence-agnostic. 

**Status:** Detailed implementation design — gated on P0–P5  
**Depends on:** Parts 15–21 and Canonical Document Contract v1  
**Scope:** Immutable derived artifacts, canonical snapshot write/reload, Book projection, compatibility and operational integration.

## 1. Objective

Persist the qualified output using the repository's existing run/artifact/snapshot lifecycle. Prove that a canonical document can be serialized, reloaded, reconciled and consumed by Book without losing required source structure. Do not introduce a new persistence subsystem or rewrite downstream learning-domain models in this phase.

## 2. Existing boundaries to inspect and reuse

- `ExtractionArchive` and its manifest/assets for immutable captured evidence.
- Existing CanonicalSourceSnapshot / DocumentProcessingRunArtifact / current-run selection lifecycle described in Parts 04–07 and Canonical Document Contract v1.
- Existing canonical repository and digest validation tests.
- Existing BookAssembler/BookRevision mapping boundary.
- Current V1 envelope in `models/v1/document.py`, noting its reuse of legacy `ContentBlock` and generic native-object payload.

P6 must re-verify exact current repository paths and contracts before changing persistence. Do not assume that design-level proposed names already exist.

**Verified current persistence boundary:** `infrastructure/persistence/models/` contains `CanonicalDocumentRow`, `DocumentProcessingRunRow`, `DocumentProcessingRunArtifactRow` and `CanonicalSourceSnapshotRow`; `infrastructure/persistence/repositories/` contains `DocumentRepository` and `ProcessingRunRepository`. `pipeline/book_pipeline.py` already consumes a run-scoped canonical snapshot and persists Book revisions through repositories. V1 stages must not import ORM rows, repositories or `AsyncSession`. First attempt P6 with no schema changes; only add a column or extend an existing row/repository pair if artifact-manifest lookup, retention or reload requirements cannot be met by the current run/snapshot/artifact lifecycle.

## 3. Proposed target files

```text
infrastructure/persistence/models/ and infrastructure/persistence/repositories/ (no pipeline-owned persistence package)
  canonical_snapshot_writer.py
  canonical_snapshot_loader.py
  derived_artifact_manifest.py
  artifact_retention_policy.py
  book_projection_adapter.py
  projection_mapping_manifest.py
  projection_loss_report.py
pipeline/v1/contracts/ (compatibility contracts and adapters are owned here; legacy import shims remain at their original paths)
  legacy_document_projection.py
  schema_compatibility.py
```

These may be thin adapters over existing repositories and Book services. No new database table is presumed. Any schema change requires a separate migration design and authorization.

## 4. Artifact lifecycle

Recommended immutable artifact set:
- source archive (authoritative capture facts and assets);
- page-result artifact(s) (derived specialist outputs, versioned by source archive + processing identity);
- document-context/relationship artifact (global hypotheses and resolution);
- claim/evidence artifact if P3 persistence decision selects separate storage;
- canonical snapshot (the authoritative canonical content projection);
- reconciliation/certification result;
- Book projection manifest and BookRevision as existing downstream artifact.

Each artifact records source archive ID, schema version, pipeline code version, provider/runtime/configuration identity, profile, parent artifact IDs and content digest. Derived artifacts are replace-by-new-version, never in-place mutation.

Persist only artifacts needed for deterministic replay, audit or downstream use. Avoid storing duplicate raw observations in page results/canonical nodes.

## 5. Canonical snapshot contract

- Write atomically and immutably.
- Include explicit schema version and processing profile.
- Include canonical roots, flat node inventory, reading-order sequences, relationships and source bindings required by the approved V1 contract.
- Bind the snapshot to the exact source archive and reconciliation/certification result.
- Compute digest over canonical deterministic serialization.
- Verify digest and all referenced artifacts on reload.
- Reject mixed artifact versions or dangling references.
- Preserve unresolved/unsupported findings rather than silently dropping them.

## 6. Book projection boundary

Book is a consumer projection, not a second canonicalizer. The adapter must:
- traverse canonical roots and hierarchy using explicit order;
- map supported canonical content families to BookRevision structures;
- preserve section/unit hierarchy, tables, figures, equations, captions, footnotes and relationships where Book supports them;
- maintain canonical-node → Book-target mappings;
- retain page/source provenance and native navigation refs as permitted by Book contract;
- report projected, transformed, omitted, unsupported and unresolved items;
- never create a new source interpretation from raw PDF coordinates or page numbers.

If Book cannot represent a canonical distinction, emit a loss report and either block a profile that requires that distinction or expose the limitation. Do not silently flatten a mixed-content table cell or discard an unresolved relationship.

## 7. Compatibility and migration

- Do not dual-write two canonical authorities.
- Treat legacy CanonicalDocument/PageLayout outputs as migration inputs or explicitly versioned compatibility projections.
- Introduce V1 consumer support behind a versioned read boundary.
- Read historical snapshots with their original schema/version semantics.
- Reprocess source documents only under explicit run identity and publication policy.
- Keep the existing current-run compare-and-swap publication boundary; do not publish partially assembled snapshots.
- If a consumer cannot read V1, retain its old read path until the adapter and migration are tested; do not silently change its expected payload.

Any model/schema/API/database migration must be designed separately, with forward/backward compatibility, rollback and data backfill strategy.

## 8. Operational observability

Capture:
- archive/page-result/context/canonical artifact IDs and digests;
- stage durations, queue depth and worker utilization;
- page and family outcomes;
- quality-gate pass/blocked/findings;
- unresolved material claims and relationship counts;
- inventory accounting coverage;
- canonical reload/digest failures;
- Book projection mapping/loss counts;
- publication conflicts and rollback events.

Avoid logging extracted student/source content or external link payloads unnecessarily. Log stable IDs and bounded finding codes; protect sensitive documents and source paths.

## 9. Quality gates and tests

- deterministic canonical serialization and snapshot digest;
- atomic write and immutable artifact behavior;
- archive/context/page-result/canonical cross-reference validation;
- load/reload equivalence;
- historical snapshot compatibility;
- Book mapping manifest completeness;
- no unreported loss in projection;
- no partial run publication;
- expected-current-run concurrency behavior;
- authorization/tenant isolation and private asset access;
- rollback/retry after failed persistence or Book projection.

## 10. Exit criteria

P6 exits when the full artifact chain reloads successfully, canonical digest and source archive references validate, Book projection is deterministic and loss-reporting, historical consumers remain compatible, and publication occurs only after the selected certification profile passes.
