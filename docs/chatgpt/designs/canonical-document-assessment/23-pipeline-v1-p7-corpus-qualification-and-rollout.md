# 23 — Pipeline V1 P7: Offline Corpus Qualification and Acceptance

> **Decision update — 2026-12-08:** P7 is offline corpus qualification only. There is no production deployment, production migration, shadow rollout, feature-flag rollout or rollback plan in this phase. The existing `pipeline/document/` remains untouched until V1 has passed full validation. OCR is excluded; image-only/scanned pages are evaluated for preservation of captured source evidence, not OCR text recovery.

**Status:** Detailed implementation design — gated on P0–P6  
**Depends on:** Parts 15–22  
**Scope:** Independently adjudicated fixtures, source-to-canonical fidelity, structural/data integrity, capability qualification and acceptance.

## 1. Objective

Demonstrate that the direct PyMuPDF mapper produces a stable source-grounded baseline CanonicalDocument and that all specialist/document-context stages collectively produce one stable specialized CanonicalDocument B, reconciled against original baseline A without unexplained data loss, malformed structure or corruption.

Successful execution is not sufficient. Qualification must establish that the source evidence was preserved, every applicable source item has an explainable disposition, canonical structures satisfy their invariants, and unsupported or ambiguous cases are reported honestly.

There is no production rollout or legacy migration in P7. Replacing the existing pipeline is a separate activity after V1 passes the acceptance gates.

## 2. Qualification tooling

Evaluation tooling should live under `tests/` or a dedicated evaluation package, according to repository conventions. Candidate responsibilities include:
- corpus manifest and fixture metadata;
- adjudicated source inventories and acceptable alternatives;
- evaluation runner;
- family-specific metrics;
- source-baseline-to-stage CanonicalDocument structural and source-lineage assertions;
- stage scope/coverage, snapshot identity and baseline-comparison assertions;
- regression report.

Do not introduce production runtime abstractions solely to host evaluation fixtures.

## 3. Corpus design

Build a corpus stratified by:
- PDF type: born-digital, scanned/image-only, hybrid, tagged/untagged, encrypted and malformed;
- page geometry: standard, mixed size, rotated, cropped, landscape and multi-column;
- document structure: front matter, TOC, index, chapters, appendices, references and exercises;
- content family: text, tables, figures, images, vector diagrams, mathematical/scientific notation, links/outlines and footnotes;
- complexity: single-page, multi-page continuation, nested/mixed content, ambiguous and contradictory evidence;
- processing profile and pinned runtime/configuration version.

Each fixture records source digest, license/retention status, expected capability profile, adjudication version and known ambiguity. Keep development/tuning fixtures separate from held-out qualification fixtures.

OCR is not evaluated as a capability. Scanned/image-only fixtures test capture fidelity, image/resource identity, geometry and honest text-unavailable outcomes.

## 4. Ground truth and adjudication

- Use independent reviewers for high-impact structural and source-ownership cases; adjudicate disagreements.
- Store source-addressed expected inventories, relationships, region/component memberships, structure, ordering and acceptable alternatives.
- Distinguish observable source facts from semantic interpretation.
- Mark unknown/ambiguous cases as such; do not force a single expected answer.
- Blind reviewers to system predictions where practical.
- Re-adjudicate when the canonical schema or interpretation policy changes.
- Preserve fixture provenance and reviewer decisions so qualification results are reproducible.

## 5. Acceptance dimensions

Measure each capability independently. Required dimensions include:

1. **Capture fidelity:** all supported source observations and assets are captured or have explicit failed/unavailable outcomes.
2. **Source accounting:** every authoritative terminal accounting unit has exactly one valid terminal disposition under its family cardinality rules.
3. **Content fidelity:** no source characters, tokens, image resources/occurrences, drawing components, table cells or other supported source items are silently lost or duplicated between baseline A and final B.
4. **Representation validity:** canonical nodes, typed content, container semantics, geometry, hierarchy, relationships and ordering satisfy the V1 contract.
5. **Transformation integrity:** every normalization, grouping, split, join or projection has traceable inputs, outputs and lineage-complete composite IDs; split children are distinct, merge parents are all retained, and later stages preserve the entire path.
6. **Ambiguity honesty:** competing interpretations, unsupported cases and unresolved claims remain explicit; no unsupported confidence or certainty is manufactured.
7. **Serialization integrity:** baseline A, final B and required intermediate artifacts reload with digest, identity and structural equivalence.
8. **Determinism:** same source and processing identity produce stable origin/derived IDs, lineage DAG, order and output, independent of worker completion order.
9. **Diagnostic completeness:** targeted page triage captures the configured stage artifacts, especially for math and tables, without changing canonical results.

Report metrics per capability and document archetype. Do not collapse them into a universal score.

## 6. Capability-specific qualification

At minimum qualify:
- text atoms, text flow, paragraphs, lists and reading order;
- table region, topology, positional slots and mixed cell ownership;
- image resources, page occurrences, figures and vector graphics;
- notation tokens, attachments, expression structures and display layout;
- page frames, regions, furniture and document hierarchy;
- native navigation, cross-references and cross-page continuity;
- source identity, inventory, transformations and reconciliation, including split/merge lineage identity;
- baseline A and final B graph validation, evidence-aware B-to-A reconciliation and serialization/reload.

A capability may be certified only for the cases represented by its qualified fixtures and explicit profile. Do not claim general PDF support based on a small set of easy documents.

## 7. Failure and acceptance policy

- A source item may be unresolved or unsupported, but it cannot disappear from accounting.
- A canonical output with malformed graph structure or dangling source bindings fails acceptance.
- Material source loss or duplicated ownership fails the relevant capability.
- An ambiguous interpretation may pass only when alternatives/uncertainty are preserved and the profile permits abstention.
- A failed optional capability does not invalidate unrelated capabilities, but the document's overall qualification must accurately state the failed facet.
- Thresholds must be agreed before held-out evaluation, not adjusted after observing results.

## 8. Exit criteria

P7 exits when:
- the held-out corpus and adjudication process are documented;
- each claimed capability has explicit fixtures and acceptance thresholds;
- source accounting and canonical structural invariants pass;
- no unreported source loss or malformed canonical data remains within the qualified scope;
- unresolved/unsupported cases are explicit and measured;
- archive, source-baseline, stage-snapshot and final-canonical reload integrity passes;
- hybrid execution produces deterministic canonical output;
- page-targeted diagnostic capture is validated for math and tables;
- known limitations, excluded OCR capability and supported document profiles are documented.

The deliverable is a qualified PDF-to-CanonicalDocument pipeline and its evidence-based acceptance report—not a production rollout.
