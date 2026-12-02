# Book Creation Validation Plan

**Status:** Proposed qualification plan — no validation run claimed
**Date:** 2026-12-02
**Related review:** `docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`
**Related design:** `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`

## 1. Purpose

Define evidence required to establish that book creation preserves source content, produces correct semantic hierarchy, maps learning content accurately, persists reproducibly, and exposes readiness honestly.

This document defines planned evidence only. No tests are claimed to have run as part of this documentation capture.

## 2. Validation dimensions

### 2.1 Source coverage and traceability
- Every canonical source node has a disposition.
- Included nodes have valid content references and source locations.
- Excluded nodes have explicit reasons.
- Unsupported nodes remain preserved and visible.
- Duplicate/alias relationships are explicit.
- Missing, duplicate, orphaned, and overlapping assignments are detected.
- Source page and node identities survive assembly and persistence.

### 2.2 Structural hierarchy
- Correct parts/chapters/sections/subsections/topics.
- Multiple headings per page.
- Cross-page sections.
- Heading levels absent or incorrect.
- TOC disagreement with visual/semantic evidence.
- Numbered and unnumbered headings.
- Introductory, glossary, appendix, review, and exercise sections.
- Page-based fallback explicitly marked inferred/degraded.

### 2.3 Learning-unit mapping
- Exact source-node mapping.
- Supported overlap mapping.
- One-node unit.
- Missing source-node reference.
- Multiple units claiming one node.
- Equal-overlap ambiguity.
- Unmatched segment and order-only fallback.
- Mapping status cannot become authoritative without sufficient evidence.
- Book structure remains valid when study-plan structure differs.

### 2.4 Content semantics
- Exercise remains distinct from question and prose.
- Definition, note, callout, reference, worked example remain typed.
- Table row/cell/span/style preservation.
- Equation LaTeX/MathML preservation.
- Code language/filename/line metadata preservation.
- Nested list and continuation preservation.
- Form and interactive region semantics.
- Unknown content item cannot silently disappear.

### 2.5 Asset integrity
- Valid image asset reference.
- Missing asset.
- Corrupt asset.
- Shared resource used on multiple pages.
- Multiple occurrences of one resource.
- Caption/alt text association.
- No unexpected binary duplication in book JSON.
- Asset hydration and authorization boundaries.

### 2.6 Persistence and revision
- Full save/load round-trip.
- Partial projection loads.
- Large book persistence/query count.
- Atomicity on failure.
- Reassembly idempotency.
- Revision provenance completeness.
- Stable logical anchors across revisions.
- Student reference remapping.
- Unknown future item type handling.

### 2.7 Job and lifecycle
- Two or more workers contend for one pending job.
- Worker crash and lease expiry.
- Duplicate delivery.
- Retry limit and terminal failure.
- Book assembled but structurally invalid.
- Book structurally valid but learning mapping blocked.
- Learning readiness unavailable.
- Downstream agent enqueue gating.
- Immutable revision reference in downstream jobs.

## 3. Test layers

| Layer | Purpose | Evidence |
|---|---|---|
| Unit | Individual candidate detection, mapping, item conversion, validators | Deterministic focused tests |
| Contract | Stage input/output and model invariants | Schema/contract tests |
| Integration | Assembler to persistence to hydration | End-to-end repository tests |
| Concurrency | Job claiming and lease recovery | Multi-worker database tests |
| Fixture | Realistic PDF/source structures | Golden hierarchy and content manifests |
| Property/adversarial | Ordering, partition, idempotency, ambiguity | Generated and mutation tests |
| Performance | Large books and image-heavy books | Query counts, wall time, memory, payload size |
| Consumer | Renderer/API/navigation compatibility | Consumer contract tests |
| Human review | Educational coherence and source fidelity | Expert review against expected outline |

## 4. Suggested golden fixture corpus

Create controlled fixtures with expected source-node inventory and expected hierarchy:
1. Simple book with explicit TOC and clean headings.
2. No TOC, consistent typography.
3. No TOC, inconsistent heading typography.
4. Multiple sections on one page.
5. Cross-page section and paragraph continuation.
6. Page with end of one section and start of another.
7. One-node lesson/topic.
8. Exercise-heavy textbook.
9. Tables, equations, code, nested lists.
10. Image-heavy document with shared/repeated image assets.
11. Appendices, glossary, index, references.
12. Publisher header/footer and page furniture.
13. Corrupt/missing image asset.
14. Ambiguous unit overlap.
15. Partially unresolved source-node ownership.

Each fixture should include:
- Input/source identity and digest.
- Canonical document node inventory.
- Expected source dispositions.
- Expected hierarchy and ordering.
- Expected content-item types.
- Expected asset references.
- Expected learning-unit mappings.
- Expected readiness result.
- Human-review notes where interpretation is subjective.

## 5. Required metrics

- Source-node disposition coverage percentage.
- Included/excluded/unresolved counts.
- Duplicate/overlap/orphan counts.
- Structural boundary precision/recall on labeled fixtures.
- Mapping exact/supported/inferred/ambiguous/unmatched counts.
- Lossy content conversion count.
- Unknown item count.
- Missing asset count.
- Book revision determinism result.
- Persistence round-trip mismatch count.
- Query count and payload size by book size.
- Assembly wall time and peak memory.
- Concurrent claim collision count.
- Incorrect downstream enqueue count.

Metrics must not hide unresolved/unsupported cases in aggregate success rates.

## 6. Qualification gates

### Gate B1 — Source fidelity
Pass only when all supported source nodes have a valid disposition, supported content survives conversion, and no unknown item is silently dropped.

### Gate B2 — Structural correctness
Pass only when expected hierarchy matches the fixture oracle or discrepancies are explicitly adjudicated as unresolved/degraded.

### Gate B3 — Learning mapping correctness
Pass only when mappings have sufficient evidence and ambiguity is preserved. Order-only correspondence cannot satisfy this gate.

### Gate B4 — Persistence and revision integrity
Pass only when round-trip, revision provenance, idempotency, and stable reference requirements are met.

### Gate B5 — Operational readiness
Pass only when worker concurrency, recovery, readiness gating, and downstream revision identity are demonstrated.

### Gate B6 — Educational usability
Pass only after human review confirms that representative chapters/sections are coherent, navigable, and appropriate for the intended learning experience.

## 7. Evidence report template

For each gate, record:
- Exact source revision and branch.
- Test commands and environment.
- Fixture corpus revision/digests.
- Collected, executed, passed, failed, skipped, xfailed, and deselected counts.
- Raw output paths and hashes.
- Gate status: `PASS`, `FAIL`, `BLOCKED`, or `NOT_RUN`.
- Findings and residual risks.
- Explicit unsupported source/document classes.
- Owner decision where acceptance is risk-based.

A documentation-only capture is not qualification. All gates in this plan are currently `NOT_RUN`.
