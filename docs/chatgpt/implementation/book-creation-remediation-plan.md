# Book Creation Remediation Plan

**Status:** Proposed implementation plan — not implementation authorization
**Date:** 2026-12-02
**Review:** `docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`
**Design:** `docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`

## 1. Objective

Remediate book creation so that source fidelity, semantic book structure, learning-unit mappings, study-plan progression, content semantics, and publication readiness are distinct and independently verifiable.

This plan is a proposed coding-agent handoff. Do not begin implementation, migrations, schema changes, or consumer contract changes until the owner authorizes a specific phase and scope.

## 2. Scope and boundaries

### Included in proposed scope
- Main book processing and assembly path.
- Book domain model and persistence.
- Structural analysis and source-node disposition.
- Learning-unit mapping.
- Content type preservation.
- Asset references.
- Book lifecycle, revision, provenance, and readiness.
- Job claiming and downstream enqueue gating.
- Tests, fixtures, validation reports, and documentation.

### Not authorized by this document
- Any source-code changes.
- Any database migration.
- Any API or renderer contract change.
- Any compatibility branch or legacy behavior.
- Any new dependency.
- Any content enrichment/LLM generation feature.
- Any commit or push.

## 3. Phase plan

### Phase 0 — Read-only inventory and baseline

**Purpose:** Establish exact current contracts before design/implementation.

Tasks:
1. Read `AGENTS.md` and repository-specific instructions.
2. Inventory book models, schema, repository, pipeline, poller, assembler, integrity validator, document persister, APIs, renderers, and all consumers.
3. Inventory all tests/fixtures touching book creation and hydration.
4. Record current schema, indexes, cascade behavior, and serialization.
5. Trace all consumers of book/chapter/lesson/page/item IDs.
6. Capture current test baseline and known failures.
7. Identify branch/revision and preserve working-tree/commit discipline.

Acceptance:
- [ ] Every production path and consumer is listed.
- [ ] Every book entity and content-item type is inventoried.
- [ ] Existing API/renderer contracts and identifier dependencies are documented.
- [ ] Tests and fixtures are mapped to behaviors.
- [ ] Baseline commands/results are reproducible.
- [ ] No source changes are made.

### Phase 1 — Domain contracts and structural invariants

**Purpose:** Approve target domain shape before changing implementation.

Tasks:
1. Define source-document, canonical-book, and learning/study-plan boundaries.
2. Choose explicit hierarchy representation: structural-node model or typed hierarchy entities.
3. Define source page, source node, content block, source location, asset reference, and content lineage contracts.
4. Define source-node disposition and complete partition rules.
5. Define structural candidate/evidence/confidence/status contract.
6. Define learning-unit mapping contract and mapping statuses.
7. Define readiness/lifecycle dimensions and revision manifest.
8. Define stable structural identity and reassembly behavior.
9. Define unknown content-item behavior.

Acceptance:
- [ ] Domain model can represent parts, chapters, sections, subsections, topics, appendices, and review sections.
- [ ] Physical pages are independent of semantic hierarchy.
- [ ] Study-plan lessons do not define book identity.
- [ ] Every source node has one primary disposition.
- [ ] Ambiguity is represented, not hidden.
- [ ] Content types and asset references are explicit.
- [ ] Lifecycle/provenance/revision contracts are approved.
- [ ] Consumer impact and migration strategy are documented.
- [ ] Owner approval is obtained before implementation.

### Phase 2 — Structural analysis and semantic assembly

**Purpose:** Replace page-first heuristics as the authoritative structure source.

Tasks:
1. Produce structural candidates from TOC, headings, numbering, typography/layout, and context.
2. Support multiple candidate headings per page.
3. Preserve candidate evidence and conflicts.
4. Resolve hierarchy deterministically.
5. Keep page-based fallback explicitly inferred/degraded.
6. Build complete source-node disposition before final assembly.
7. Support valid one-node unit boundaries.
8. Reconcile residual content with neighboring structure.
9. Prevent ambiguous mappings from being promoted by order-only fallback.

Acceptance:
- [ ] Heading classification is contextual and evidence-based.
- [ ] Multiple headings on one page are preserved.
- [ ] Page grouping is not silently represented as authorial structure.
- [ ] Source coverage validator detects missing, duplicate, orphaned, and overlapping assignments.
- [ ] One-node valid units are accepted when ownership is unambiguous.
- [ ] Ambiguous unit mappings remain unresolved.
- [ ] Assembly is deterministic on fixed inputs/configuration.
- [ ] Adversarial fixtures cover missing TOC, false headings, multiple headings/page, cross-page sections, short lessons, and partial unit coverage.

### Phase 3 — Typed content preservation and asset references

**Purpose:** Preserve the educational meaning of canonical content.

Tasks:
1. Inventory every canonical node/content type and its current book conversion.
2. Define lossless typed mapping or explicit unsupported/degraded outcome.
3. Keep Exercise distinct from Question and ordinary Text.
4. Preserve Definition, Note, Callout, Reference, Worked Example, and other semantic types.
5. Preserve table row/cell relationships, supported spans, and styles.
6. Preserve equation representation and provenance.
7. Preserve list nesting and continuation structurally.
8. Replace embedded base64 image payloads with stable asset references where approved.
9. Define missing-asset behavior and hydration behavior.
10. Make unknown item types fail explicitly or round-trip as an unknown typed item.

Acceptance:
- [ ] Every canonical type has an explicit mapping decision.
- [ ] No semantic type is silently downgraded to generic text.
- [ ] No unknown type is silently dropped during hydration.
- [ ] Tables, equations, code, lists, and forms retain required semantics.
- [ ] Image bytes are not duplicated in book JSON by default.
- [ ] Missing images are visible as degraded/incomplete.
- [ ] Round-trip serialization/hydration preserves all supported content.

### Phase 4 — Book structure, learning mappings, and navigation

**Purpose:** Establish book semantics independent of learning plan.

Tasks:
1. Implement approved structural hierarchy.
2. Add explicit many-to-many mapping from book structure/content to learning units.
3. Keep study-plan lesson mapping separate.
4. Generate TOC/navigation from final hierarchy.
5. Add stable anchors and source/page references.
6. Define objective/concept/prerequisite relationships.
7. Add chapter/section numbering and cross-reference strategy.

Acceptance:
- [ ] Book hierarchy is independent of study-plan ordering.
- [ ] A learning session can map to multiple book sections and vice versa.
- [ ] TOC matches the persisted hierarchy.
- [ ] Navigation anchors are stable according to revision identity policy.
- [ ] Source locations are navigable.
- [ ] Concept/objective mappings are traceable.

### Phase 5 — Persistence, revision, and lifecycle

**Purpose:** Make persistence safe for revision, scale, and consumers.

Tasks:
1. Design schema and migrations only after approval.
2. Add book revision/provenance manifest.
3. Establish stable logical identity across revisions.
4. Preserve student-facing references or define explicit remapping.
5. Batch persistence and reduce unnecessary flushes.
6. Standardize batched retrieval/projections.
7. Implement unknown-item handling.
8. Persist validation report and independent readiness dimensions.
9. Define atomic publication behavior.

Acceptance:
- [ ] Revision provenance is sufficient to reproduce assembly.
- [ ] Reassembly is idempotent.
- [ ] Existing references remain valid or are explicitly remapped.
- [ ] Large-book persistence is bounded and efficient.
- [ ] Read paths avoid N+1 behavior in representative cases.
- [ ] Validation and publication are transactionally consistent.
- [ ] Book existence cannot be mistaken for readiness.

### Phase 6 — Worker safety and downstream eligibility

**Purpose:** Ensure jobs cannot race and unready books are not treated as ready.

Tasks:
1. Implement database-atomic job claim.
2. Add lease owner/expiry and stale-lease recovery.
3. Define retry/idempotency behavior.
4. Prevent duplicate active processing for one book revision.
5. Separate validation/remediation enqueue from learning-agent enqueue.
6. Gate learning-agent processing on explicit readiness and revision identity.

Acceptance:
- [ ] Concurrent worker test proves one active claim per job.
- [ ] Worker crash/lease expiry is recoverable.
- [ ] Duplicate delivery is idempotent.
- [ ] Blocked/unavailable books do not enter learning-agent processing.
- [ ] Degraded books follow explicit policy.
- [ ] Downstream work references immutable book revision.

### Phase 7 — Adversarial qualification and rollout

**Purpose:** Demonstrate correctness and operational readiness.

Tasks:
1. Build deterministic fixture corpus with source truth and expected hierarchy.
2. Run structural, content, mapping, asset, revision, persistence, concurrency, and consumer tests.
3. Perform large-book performance and memory tests.
4. Run round-trip and reassembly determinism tests.
5. Compare generated books against human-authored expected outlines.
6. Document unsupported source classes and degraded behavior.
7. Produce final qualification report and residual-risk ledger.

Acceptance:
- [ ] All P0 findings are closed with executable evidence.
- [ ] P1 findings are closed or explicitly accepted/deferred by owner.
- [ ] P2 performance/navigation findings have measurable evidence or documented disposition.
- [ ] No content silently disappears.
- [ ] No incorrect mapping is marked authoritative.
- [ ] Representative books are structurally and pedagogically reviewed.
- [ ] Full required test suites pass or residual failures are explicitly accounted for.
- [ ] Exact tested revision, commands, results, and evidence hashes are recorded.

## 4. Cross-phase regression scenarios

1. A chapter spans many physical pages.
2. A section starts mid-page and continues across several pages.
3. A page contains multiple chapter/section/lesson headings.
4. A valid lesson contains exactly one source node.
5. A unit has partially missing source-node references.
6. Two units claim the same source node.
7. Two mapping candidates have equal overlap.
8. A residual segment falls between two reliable units.
9. An exercise has instructions, prompts, choices, and expected response.
10. A figure has caption separate from image node.
11. A table contains merged cells and multi-page continuation.
12. An equation includes MathML and LaTeX.
13. A list has nested items and page continuation.
14. An image asset is missing or inaccessible.
15. An unknown content item is loaded from persisted storage.
16. Two workers attempt to claim the same job.
17. A worker dies while holding a lease.
18. A blocked book is saved but must not be sent to learning agents.
19. Reassembly occurs after assembler version changes.
20. Student bookmarks/annotations refer to an older book revision.

## 5. Required implementation handoff rules

- Follow `AGENTS.md` exactly.
- Do not modify code before Phase 0 and Phase 1 contracts are accepted.
- Keep source, tests, and docs uncommitted until explicit owner approval of a specific commit.
- Do not silently create compatibility branches.
- Do not treat warnings as proof of correctness.
- Do not downgrade ambiguous content/mappings to success.
- Every phase must update the engineering recommendations ledger, this plan, validation evidence, and the ChatGPT idea ledger as applicable.
