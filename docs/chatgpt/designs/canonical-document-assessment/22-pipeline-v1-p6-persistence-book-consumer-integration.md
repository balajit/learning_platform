# 22 — Pipeline V1 P6: Canonical Output and Diagnostic Artifact Persistence

> **Decision update — 2026-12-08:** P6 is limited to persistence/reload needed to validate the PDF-to-CanonicalDocument pipeline. Book projection and application integration are a later phase. Keep persistence in the existing `infrastructure/persistence/` Row/Repository boundary; do not create `pipeline/v1/persistence/`. Prefer no schema changes, but make the smallest justified additive change if the existing schema cannot store/retrieve required canonical output or page-targeted diagnostic artifacts. Normal diagnostic capture is off by default. The pipeline must support enabling detailed artifacts for a selected page, with particularly rich traces for math and tables. Pipeline stages remain persistence-agnostic.

**Status:** Detailed implementation design — gated on P0–P5  
**Depends on:** Parts 15–21 and the qualified Canonical Document Contract v1  
**Scope:** Canonical output serialization, persistence/reload validation, and optional diagnostic artifact persistence only.

## 1. Objective

Prove that a qualified V1 run can persist and reload its source-grounded baseline and final canonical output without changing meaning, losing source bindings, or corrupting structure. Baseline A, final B and the intermediate specialist artifacts must have explicit artifact identities and retention/replay semantics. Provide a controlled diagnostic mode that can capture the complete relevant intermediate artifact chain for an individual page when triage is required.

This phase does not integrate Book, application APIs, downstream learning workflows, production publication or legacy pipeline replacement.

## 2. Persistence boundary

Use the existing `infrastructure/persistence/models/` Row and `infrastructure/persistence/repositories/` Repository conventions. The pipeline itself returns serializable output/artifact references and must not import SQLAlchemy rows, repositories, `AsyncSession` or session factories.

Existing persistence entities identified during repository inspection include `CanonicalDocumentRow`, `CanonicalSourceSnapshotRow`, `DocumentProcessingRunRow` and `DocumentProcessingRunArtifactRow`, with `DocumentRepository` and `ProcessingRunRepository`. Re-verify their exact current contracts during P0 before deciding whether changes are necessary.

No new persistence subsystem is proposed. No schema change is the default. If a demonstrated requirement cannot be met by the existing rows/repositories/artifact storage, make the smallest additive change to the existing persistence model and repository pair.

## 3. Normal execution artifact policy

Normal execution should persist the minimum durable evidence required to identify, validate and reload the result:

- immutable source capture archive and manifest;
- original source-grounded baseline CanonicalDocument;
- final specialized CanonicalDocument B;
- per-stage artifact lineage and baseline-comparison results (at minimum their durable manifests/findings);
- source archive identity and processing identity;
- final reconciliation/completeness result and quality-gate outcomes;
- references/digests tying every retained snapshot to its source archive, input snapshot(s) and validation result.

Do not persist every intermediate object by default. Avoid duplicating source archive evidence inside derived page artifacts or canonical nodes.

## 4. Targeted diagnostic artifact policy

Diagnostic capture is opt-in and configurable for a run. It must support selecting a specific page (or bounded set of pages) and retaining all relevant serializable intermediate artifacts for that page across the stages that processed it, alongside the baseline A and final B. Normal retention policy must still preserve the original baseline and final qualified snapshot.

The diagnostic chain may include:
- page capture/evidence references and page-level inventory;
- normalized coordinate/text views and transformation records;
- specialist probe inputs, selected specialists and selection reasons;
- specialist candidates, intermediate structures, alternatives and rejected hypotheses;
- detailed math tokenization, script attachment, expression construction, inline/display composition and validation traces;
- detailed table region detection, boundary/topology candidates, cell assignment and table validation traces;
- page-level claims, evidence bindings, source dispositions and quality findings;
- final page result and its canonical projection/bindings;
- specialist artifact and its contribution to final B's direct comparison against A.

Math and tables are the highest-priority diagnostic families because their reconstruction has the greatest structural complexity. The implementation must define exactly which artifacts are retained for these families and ensure the trace is sufficient to explain a final result or failure.

Diagnostic mode must not alter specialist decisions, canonical output, IDs, ordering or certification. It changes observability/retention only.

## 5. Resource, privacy and retention controls

- Diagnostic mode is disabled by default.
- Allow page-targeted activation without enabling full-document diagnostic capture.
- Bound artifact size, page count, asset duplication and retention duration.
- Reuse content-addressed archive assets rather than duplicating binary payloads.
- Record artifact type, schema version, source archive ID, page identity, producer/stage version, configuration identity, parent artifact references and digest.
- Keep source content and private paths out of routine logs; use stable IDs and bounded finding codes.
- Define cleanup/retention behavior for diagnostic artifacts independently from the authoritative source archive and canonical snapshot.
- If a diagnostic artifact is unavailable or truncated due to limits, record that explicitly; never imply a complete trace.

## 6. Canonical snapshot contract

- Serialize the qualified CanonicalDocument deterministically.
- Include explicit schema and processing versions.
- Preserve container/root semantics, typed content, relationships, ordering, source bindings and unresolved outcomes as defined by the approved V1 model.
- Preserve every origin and derived element ID exactly, together with the complete transformation-lineage DAG and typed parent/child transformation records; reload must not regenerate or truncate lineage.
- Bind every retained snapshot to the exact immutable source archive, logical document identity, producer stage, input snapshot references and its own baseline-reconciliation result.
- Keep the logical `document_id` stable across snapshots; use a distinct artifact/snapshot identity for each stage output.
- Compute and verify a digest over deterministic serialization.
- Validate all referenced source/artifact identities on reload.
- Reject malformed, mixed-version or dangling references.
- Confirm reload equivalence at both structural and source-accounting levels.

## 7. Minimal implementation approach

1. Inspect current Row/Repository contracts and existing artifact storage.
2. Prove whether current persistence can store the canonical snapshot and source archive references.
3. Define a typed diagnostic artifact manifest and page-scoped selection policy.
4. Add the smallest necessary persistence capability only if the existing contract cannot satisfy the required lookup/reload/retention behavior.
5. Keep serialization and artifact production in V1; keep database interaction in the existing persistence/application boundary.
6. Test normal mode and targeted diagnostic mode against the same source fixture and assert identical baseline, stage outputs, baseline comparisons and final canonical output.

## 8. Tests and exit criteria

- deterministic canonical serialization and digest, including Base64URL identity round-trip and complete lineage-DAG equivalence;
- baseline, stage-specific and final canonical snapshot write/reload equivalence;
- stage artifact lineage and baseline-comparison reference integrity;
- source archive and reconciliation reference integrity;
- typed artifact manifest validation;
- page-targeted diagnostic capture includes the complete configured stage trace;
- math/table traces expose intermediate candidates and final decisions;
- diagnostic mode does not alter canonical output or certification;
- artifact size/retention limits and cleanup behavior;
- no persistence imports from pipeline stage modules;
- existing Row/Repository conventions are followed;
- any schema change is justified by a demonstrated gap and covered by tests.

P6 exits when canonical output reloads without structural or data loss, source/reconciliation references validate, and targeted diagnostic capture is proven for at least one complex math page and one table page.
