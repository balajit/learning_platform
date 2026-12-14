# 19 — Pipeline V1 P3: Claims, Evidence, Alternatives and Ambiguity

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct PyMuPDF mapping produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P3 is a V1-owned contract and implementation effort. Existing claim/provenance logic may be inspected for ideas but must not be copied wholesale or changed in place. Claims, evidence, alternatives and transformations must support the central acceptance objective: no unaccounted source loss and no malformed canonical representation or data. 

**Status:** P3 contract readiness is qualified on owner-selected HEAD `08938cf7634a5485b535806c8957b5f213114dbe` by both the P3 claim-contract suite and the broader V1 package suite. Full CI-equivalent qualification remains unrun at the owner's direction; P4 specialist qualification remains separate.
**Depends on:** Parts 14–18; specifically the V1 contracts established by P0, immutable source evidence and identity from P1, and the archive-derived observation index, reverse resolver and profile-relative coverage from P2  
**Design authority:** SD-20; shared by every specialist owner

## 1. Objective

Establish the minimum typed contract for material interpretation claims before specialist outputs are treated as qualified canonical content. P3 does not build a universal inference engine. It defines how a table, figure, notation, layout or relationship specialist records what it believes, why, what alternatives remain and what happens when evidence is insufficient.

## 2. What is a material claim?

Persist claims that can change canonical meaning, ownership, hierarchy, order, navigation or student interpretation. Examples:
- this region is a table, and these are its row/column boundaries;
- these source atoms belong to this cell;
- these panels form one figure;
- this caption labels that figure;
- this glyph is a superscript attached to this base;
- this heading starts a new chapter/unit;
- this repeated text is running furniture rather than instructional content;
- this printed TOC entry points to this section;
- this paragraph continues on the next page;
- this region precedes another in reading order.

Do not persist every low-level heuristic score as a claim. Low-level features may remain transient diagnostics unless they influence a material decision or are required to reproduce it.

## 3. Proposed target files

```text
pipeline/v1/contracts/claim_contracts.py
pipeline/v1/integrity/claim_evidence_index.py
```

These are the approved initial V1 ownership boundaries from the pipeline design. They are implemented as `contracts/claim_contracts.py` and `integrity/claim_evidence_index.py`, with package exports from the corresponding `__init__.py` files. Keep the implementation cohesive within them initially; split supporting types or validators into additional modules only when concrete implementation needs justify it. Reuse the existing P1 archive/source-reference contracts and P2 observation index/resolver rather than creating parallel source identity or evidence-inventory abstractions. Do not persist generic dictionaries as the claim schema.

## 4. Minimum claim contract

Each material claim includes:
- stable claim ID and schema version;
- claim type and domain owner;
- scope (source, page, region, node, relation or document);
- candidate subject/predicate/object or typed domain payload;
- supporting evidence refs and evidence class;
- method, algorithm/version and configuration identity;
- dependencies on other claims;
- alternatives and counter-evidence, with explicit candidate-set exclusivity and exhaustiveness semantics and a rationale for each alternative;
- qualitative assessment and claim-assessment disposition;
- unresolved/abstention/review reason;
- canonical target refs when projected; if the claim changes canonical content or structure, the affected output IDs and their complete parent lineage.

Evidence classes distinguish direct source observation, structural/native source fact, visual/render evidence, derived observation, inferred relationship, external evidence and human review. Claim payloads use recursively immutable, typed scalar/sequence/object values; the method record includes algorithm/version and a verified SHA-256 identity for its immutable configuration. Archive observations are referenced by a deterministic ID derived from the archive identity and the P2 composite observation identity. The P3 evidence index stores the exact P2 identity and archive locations, not a second copy of raw text, geometry or binary payloads.

A single PyMuPDF API projection is not independent corroboration of another projection derived from the same underlying provider call. Claim schema 1.1 separates evidence inclusion from evidence correlation: `supporting_evidence` identifies references jointly used to support a claim, while `evidence_correlation_groups` is optional and only declares relationships established by supported provenance. A reference outside all correlation groups remains valid claim evidence; the absence of a group does not establish independence. `independence_group_id` is absent when no supported group membership is known and, when present, must match exactly one declared group. Declared groups must contain only references on that claim, cannot overlap, and must pass the existing basis-specific checks. The same archive observation cannot be assigned to different explicit groups within or across claims; references to one declared external source also retain one group. Page-level TextPage groups are checked against the physical page and the P2 rawdict-derived text families (`text`, `text_block`, `text_span`) when the archive-backed index is built; the separately captured `texttrace` and `bboxlog` diagnostic facets are not treated as views of that TextPage. The current P1/P2 inventory does not publish a layout-analysis or rendered-page observation family, so `same_layout_analysis` and `same_render` declarations fail closed until P1 capture and P2 inventory contracts add and qualify those families. P4 specialists must not substitute arbitrary page observations or review crops for missing capture evidence. If a specialist requires additional TextPage projections (for example, dict or word views), it must first request a P1 capture-profile change that creates and reuses the explicitly configured TextPage described in SD-11. Group membership for shared provider calls or derived observations remains a producer declaration: P4 specialists must assign it from actual P1 capture/API provenance, not visual similarity or the number of returned structures. Independent support counts include only references with explicit group membership; ungrouped references remain available as evidence but do not count as proven independent corroboration.

## 5. Assessment semantics

Reuse the qualitative levels from SD-20 (ESTABLISHED, STRONGLY_SUPPORTED, TENTATIVE, UNRESOLVED, CONFLICTING, UNASSESSED). The typed claim-assessment dispositions are exactly:

- `accepted` — the claim satisfies its owning acceptance policy;
- `accepted_with_qualification` — the supported portion is emitted with a bounded qualification;
- `alternatives_preserved` — competing interpretations remain viable and none is selected as canonical;
- `abstained` — the requested assertion is not made because evidence is insufficient or contradictory;
- `review_required` — targeted review can materially resolve the question;
- `unavailable` — required evidence cannot be obtained in the current authorized context, with the missing evidence and next action recorded.

These are claim-assessment outcomes, not a second source-evidence disposition vocabulary. Canonical source dispositions remain governed by Canonical Document Contract v1 §9; the explicit mappings in SD-20 §4.4 remain authoritative. A claim may be unresolved while all source atoms are faithfully preserved and accounted for. Conversely, a high-confidence claim cannot override a failed source-accounting gate. Numeric confidence is not required and must not be introduced without a task-specific independently adjudicated calibration set.

Assessment and disposition must not contradict each other: `ESTABLISHED` cannot be paired with `abstained`, because abstention means the requested assertion is unsupported or contradictory. Existing validation also prevents unresolved, conflicting or unassessed claims from being accepted and requires tentative claims to remain qualified.

An `alternatives_preserved` claim records whether its alternatives are mutually exclusive or non-exclusive and whether the candidate set is exhaustive. Every alternative carries its own rationale and evidence. A human adjudication that accepts an alternative records that exact `selected_alternative_id`; an accepted status without that field accepts the claim's primary payload.

## 6. Dependency and blast-radius policy

Claims form an acyclic dependency graph. A dependent claim cannot be stronger than the evidence basis that materially supports it unless it adds independent evidence and records that basis. Only explicit correlation-group memberships contribute independent support groups; ungrouped evidence cannot independently strengthen a dependent claim. If a page-role claim becomes uncertain, only claims that depend on that role should be downgraded; unrelated table cell geometry remains valid.

Evidence independence must be explicit enough to avoid confidence laundering: text blocks, words and spans extracted by one API family may be correlated observations, not three independent votes.

## 7. Review and abstention

- Abstain when candidate space is unknown, evidence conflicts or a required facet is unsupported.
- Retain alternatives and the source material.
- Generate bounded review packets only for material, actionable claims.
- Review packets include crop/render references, source locators, alternatives, evidence summary, affected dependents and required decision.
- Human review creates a new append-only, versioned adjudication record containing the exact claim-assessment disposition, rationale and evidence inspected; it does not rewrite the original machine claim. When an alternative is selected, the adjudication records its exact alternative ID. A later adjudication explicitly supersedes the prior record.
- The typed review packet is bounded and binds the claim-set revision, archive identity and claim-evidence-index digest. It carries evidence-reference IDs, source-observation locators, external-source/adjudication IDs, alternatives, crop/render artifact references, affected dependent claims, an evidence summary and the required decision.
- At review-packet construction, crop pages are checked against the claim's physical page; for source-scoped claims this page is derived from the exact bound P2 observation, and crops fail closed when that observation has no unique known page. The P3 index's canonical digest and construction invariants are rechecked at public binding and resolution boundaries, not only when the model is first created.
- A review outcome can trigger a new derived result version and reconciliation run. The new result receives derived element IDs linked to the prior result and the adjudication/repair operation; the prior IDs and artifacts remain immutable.

## 8. Quality gates

- Every material claim has owner, scope, source evidence refs, method/version and disposition.
- Every referenced evidence item resolves within the immutable archive or declared external source.
- Alternatives and counter-evidence are retained when the candidate space is non-singleton.
- Dependency graph is acyclic; dependent claims have bounded blast radius.
- Correlated evidence is not counted as independent support.
- Numeric scores, if any, have a documented calibrated interpretation; otherwise they are diagnostics only.
- Unresolved claims do not silently become accepted canonical semantics.
- Review decisions are versioned and traceable.

## 9. Persistence boundary

P3 defines serializable, immutable run-scoped contracts: a `ClaimSet`, its archive-bound `ClaimEvidenceIndex`, and bounded `ClaimReviewPacket` records. The evidence index references the P1 archive and P2 index digest; it does not duplicate raw observations. P3 does not add a database, repository, ORM dependency or persistence side effect. P3 contract qualification includes serialization/reload. Durable artifact storage and canonical snapshot reference wiring remain P6 responsibilities. Canonical nodes should carry only the required claim references/assessments or typed projections, not an embedded claim graph.

## 10. Tests and P3 exit criteria

Test serialization/reload of all six SD-20 claim-assessment dispositions, assessment/disposition consistency, alternative-set exclusivity/exhaustiveness and per-alternative evidence, selected-alternative adjudication and adjudication evidence, unavailable next actions, invalid evidence refs, exact P1 source identity, archive/index mismatch, single and batched archive resolution, out-of-scope and page-bound region references, cycles, transitive dependency-strengthening prevention, supported correlated evidence, empty and partial correlation groups, valid ungrouped evidence that is not counted as independent corroboration, inconsistent group membership rejection, fail-closed unsupported layout/render correlation, support/constraint-local uncertainty propagation, context-only non-propagation, abstention and transitive bounded review-packet construction. The behavioral suite is `tests/unit/pipeline/v1/test_claim_contracts.py`; it builds a sealed P1 archive fixture, invokes the production P2 index/resolver and exercises P3 behavior without mocks. The tests qualify contract mechanics; they are not a substitute for independently adjudicated specialist fixtures. P4 must still qualify specialist claims against independently adjudicated source-to-output expectations. Tests must verify accepted and rejected cases and prove that unresolved claims remain auditable without blocking unrelated capabilities.

Prior-tree evidence (HEAD `80a6d619` plus then-uncommitted changes; not qualification of the owner-selected target): `uv run pytest -q tests/unit/pipeline/v1/test_claim_contracts.py` — 36 passed, 1 warning. This includes negative checks for an altered P3 index digest at binding, single-resolution and batch-resolution entry points; a foreign-page crop for a source-scoped claim whose explicit page number is absent; and the contradictory `ESTABLISHED`/`abstained` pair. This focused result does not qualify the selected HEAD or any P4 specialist behavior.

Current owner-selected HEAD evidence: `uv run pytest -q tests/unit/pipeline/v1/test_claim_contracts.py` — 47 passed, 1 warning in 0.34 seconds on `08938cf7634a5485b535806c8957b5f213114dbe`.

Current owner-selected HEAD broader V1 evidence: `uv run pytest -q tests/unit/pipeline/v1` — 171 passed, 6 warnings in 198.57 seconds on `08938cf7634a5485b535806c8957b5f213114dbe`. This exercises P1/P2 archive, observation-index and capture contracts together with P3. It does not qualify P4 specialist behavior or the full CI test population.

Prior-tree broader V1 regression evidence (not qualification of the owner-selected target): `uv run pytest -q tests/unit/pipeline/v1` — 160 passed, 6 warnings in 278.72 seconds. This exercises the P1/P2 archive, observation-index and capture contracts together with P3; it does not qualify the selected HEAD or specialist behavior in P4.

Prior-tree legacy failure isolation evidence (not qualification of the owner-selected target): the exact four previously failing equation, render-pin and table nodes passed together via `uv run pytest -q tests/unit/test_fixture_equations.py::test_equation_page_vec_and_frac_latex tests/unit/test_render_pins.py::test_render_pins_match tests/unit/test_table_typing.py::test_a2_p3_matrixed_owns_ruled_grid tests/unit/test_table_x_equations.py::test_table_x_energy_row_pools_fractions` — 4 passed, 7 warnings in 1686.24 seconds. Their prior full-suite failures are therefore not reproduced by this isolated run; investigate suite-order/shared-state interaction before changing legacy behavior or expectations.

CI population authority: `.github/workflows/ci.yml` runs `uv run --locked pytest --ignore=tests/integration -m "not integration and not slow and not server"`. The unfiltered `uv run pytest -q` attempt is broader than CI and fails collection in the excluded integration module because it imports `CanonicalDocumentV1`; this is not CI-equivalent evidence. The CI command started before the owner-selected HEAD was recorded and was terminated with SIGTERM (exit 143) at the owner's request to narrow the run; it is not qualification evidence for `08938cf`. The owner subsequently required and received the broader `tests/unit/pipeline/v1` result above.

P3 exits when:
- the shared typed claim/evidence/alternative/assessment/dependency/abstention/review contract is implemented and versioned, using the six SD-20 claim-assessment dispositions without redefining Canonical Document Contract source dispositions;
- evidence references resolve through the P1 archive and P2 index/resolver, with invalid, dangling, mismatched or out-of-scope references rejected;
- dependency cycles and unjustified strengthening—including attempts to recount an ancestor's supporting evidence as new corroboration—are rejected, and uncertainty propagation remains scoped to actual dependents;
- correlated evidence cannot be counted as independent support, and unsupported P2 evidence families fail closed;
- alternatives, counter-evidence, candidate-set semantics, abstentions and immutable, versioned human adjudications (including selected alternative identity) survive serialization and reload;
- deterministic contract fixtures demonstrate these behaviors, the validators fail closed, and the behavioral suite has been executed successfully; and
- the contract has a documented, stable consumption boundary for P4 specialists.

A production specialist emitting claims is **not** a P3 exit prerequisite. The first production producer/consumer integration is P4 work and is qualified by the first integrated text-flow/paragraph slice under Part 20. P3 contract readiness and P4 specialist integration are separate acceptance gates.


## 11. Phase dependency and ownership boundary

P3 starts after P0–P2. Its upstream dependencies are:

1. **P0 — V1 contract and architecture boundaries:** use the established CanonicalDocument, source-address and pipeline contract ownership. P3 does not reopen completed P0 decisions or create a competing V1 model.
2. **P1 — immutable source evidence and identity:** claim evidence must refer to observations retained in the sealed `CaptureArchive`, using the existing archive-scoped source identity and evidence-location contracts. P3 does not re-extract source material or manufacture source identities.
3. **P2 — source observation index and resolution:** use the archive-derived `SourceObservationIndex`, its reverse resolver and profile-relative coverage to validate source evidence references. P3 does not create a second capture inventory, redefine capture coverage, or treat claim assessment as source accounting.

**P4 depends on P3.** Before a family slice can qualify, its specialist must express material interpretation decisions through this shared contract, including evidence references, alternatives and counter-evidence, assessment, dependencies and abstention. P4 must not introduce a competing claim/evidence model. P3 does not implement family reconstruction, family-specific terminal units, terminal dispositions, specialist transformation lineage or final A-to-B reconciliation; those remain P4 responsibilities under Part 20.

P3 does not depend on a completed P4 specialist. Its exit gate is contract implementation and behavioral qualification as defined in §10. The first integrated P4 text-flow/paragraph specialist is the first production producer and consumer of P3 claims. Its integration tests qualify the P3-to-P4 hand-off and are P4 acceptance evidence, not a prerequisite for declaring the P3 contract ready.

**P5 consumes qualified specialist outputs and their unresolved claims** for document-wide context, relationships and reconciliation. P5 does not redefine the P3 claim contract and is not a prerequisite for the first page-local P4 specialist slice.

The phase sequence is therefore:

`P0 → P1 → P2 → P3 contract readiness → P4 specialist integration → P5 document-wide context`

P6 persistence and P7 offline corpus qualification consume qualified pipeline outputs as defined by the roadmap; neither justifies expanding P3 into a general inference engine or a separate persistence backend.

This resolves the phase-gate dependency: **P3 defines and qualifies the shared contract; P4 proves its first production use.** A contract-level fixture producer is sufficient for P3 qualification, while the first real specialist producer remains explicitly P4-owned.

**Implementation boundary:** P3 does not call PyMuPDF or interpret provider ordering APIs. Capture remains the sole owner of those calls; P3 consumes archive-backed P2 identities and locations. The first specialist producer is still P4.



## 12. PyMuPDF layout-list metadata as P3 evidence — 2026-12-12

P1 profile version 2 captures PyMuPDF `Document.to_chunks()` list metadata, and P2 exposes the non-empty `layout_lists` collection through the existing archive-scoped facet-collection identity and resolver. P3 requires no list-specific schema or code change: `source_observation_id` is derived from the P2 identity key, and the existing `ClaimEvidenceIndex` resolves any P2 observation collection through the generic resolver.

The semantic boundary remains important:

- `Chunk.metadata.types` containing `"list"` and `Chunk.metadata.lists` are provider layout interpretations. They are evidence that PyMuPDF's layout parser detected list-like structure, not proof of native/tagged PDF list semantics.
- A P3 claim may state that the provider reported a list candidate, with that provenance explicit. A claim that the source is semantically a list requires reconciliation to original P1 RAWDICT spans and the other relevant evidence.
- The P2 collection identity identifies the archived provider metadata collection, not an individual list item and not a replacement `SourceAddress`.
- Multiple item records from the same provider chunk/page are correlated observations. P3 must not count them as independent evidence merely because there are multiple items.
- An absent, unsupported, partial or failed `layout_lists` facet must remain distinct in P2 coverage. P3 must not turn missing provider metadata into a negative claim that no list exists.

P4 Stage 1 may use the provider metadata to reserve spans from paragraph composition. P4 Stage 2 is responsible for exact source-span reconciliation and direct `LIST` / `LIST_ITEM` projection. P3 records material interpretations and their evidence; it does not perform that projection.
