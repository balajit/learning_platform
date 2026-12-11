# 19 — Pipeline V1 P3: Claims, Evidence, Alternatives and Ambiguity

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct PyMuPDF mapping produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P3 is a V1-owned contract and implementation effort. Existing claim/provenance logic may be inspected for ideas but must not be copied wholesale or changed in place. Claims, evidence, alternatives and transformations must support the central acceptance objective: no unaccounted source loss and no malformed canonical representation or data. 

**Status:** Detailed implementation design — gated on P0–P2  
**Depends on:** Parts 14–18  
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
pipeline/v1/contracts/claim_contracts.py and pipeline/v1/integrity/claim_evidence_index.py
  claim_contracts.py
  evidence_reference.py
  claim_assessment.py
  alternative_set.py
  dependency_graph.py
  review_packet.py
  claim_validator.py
pipeline/v1/integrity/
  evidence_independence.py
  claim_scope_propagation.py
```

P0 must decide whether these contracts extend existing evidence/provenance types or live in a dedicated module. Do not persist generic dictionaries as the claim schema.

## 4. Minimum claim contract

Each material claim includes:
- stable claim ID and schema version;
- claim type and domain owner;
- scope (source, page, region, node, relation or document);
- candidate subject/predicate/object or typed domain payload;
- supporting evidence refs and evidence class;
- method, algorithm/version and configuration identity;
- dependencies on other claims;
- alternatives and counter-evidence;
- qualitative assessment and claim disposition;
- unresolved/abstention/review reason;
- canonical target refs when projected; if the claim changes canonical content or structure, the affected output IDs and their complete parent lineage.

Evidence classes distinguish direct source observation, structural/native source fact, visual/render evidence, derived observation, inferred relationship, external evidence and human review. A single PyMuPDF API projection is not independent corroboration of another projection derived from the same underlying provider call.

## 5. Assessment semantics

Reuse the qualitative levels from SD-20 (ESTABLISHED, STRONGLY_SUPPORTED, TENTATIVE, UNRESOLVED, CONFLICTING, UNASSESSED) and approved dispositions. Numeric confidence is not required and must not be introduced without a task-specific independently adjudicated calibration set.

Claim assessment is separate from source disposition. A claim may be unresolved while all source atoms are faithfully preserved and accounted for. Conversely, a high-confidence claim cannot override a failed source accounting gate.

## 6. Dependency and blast-radius policy

Claims form an acyclic dependency graph. A dependent claim cannot be stronger than the evidence basis that materially supports it unless it adds independent evidence and records that basis. If a page-role claim becomes uncertain, only claims that depend on that role should be downgraded; unrelated table cell geometry remains valid.

Evidence independence must be explicit enough to avoid confidence laundering: text blocks, words and spans extracted by one API family may be correlated observations, not three independent votes.

## 7. Review and abstention

- Abstain when candidate space is unknown, evidence conflicts or a required facet is unsupported.
- Retain alternatives and the source material.
- Generate bounded review packets only for material, actionable claims.
- Review packets include crop/render references, source locators, alternatives, evidence summary, affected dependents and required decision.
- Human review creates a new adjudication record; it does not rewrite the original machine claim.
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

P3 must decide where claim records live. Preferred default: immutable run-scoped derived artifact(s) referencing the archive, with schema/profile versions, rather than embedding large claim graphs into each canonical node or creating a second database. The canonical snapshot should carry only required references/assessments or typed projections. This is a design decision, not an assumed implementation.

## 10. Tests and exit criteria

Test claim serialization/reload, invalid evidence refs, cycles, dependency weakening, alternative preservation, correlated evidence, scoped uncertainty propagation, abstention and human review versioning.

P3 exits when at least one specialist can produce claims against the shared contract, validators can reject invalid claims, and unresolved claims remain auditable without blocking unrelated capabilities.
