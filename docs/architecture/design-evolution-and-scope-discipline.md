# Design Evolution and Scope Discipline

**Status:** Project-wide engineering principle  
**Applies to:** Architecture, domain modeling, implementation planning, code review, and coding-agent work  
**Audience:** Human contributors and all coding agents working in this repository

## 1. Governing principle

**Design for evolution; implement for demonstrated needs.**

This project is intended to be a long-lived system. Its architecture must be capable of evolving as real requirements emerge. That does not mean implementing every conceivable future capability, adding speculative attributes, or building generalized frameworks before concrete use cases justify them.

Extensibility is a design property, not a mandate to implement hypothetical functionality.

The objective is to build the smallest defensible architecture that satisfies demonstrated requirements, preserves essential correctness and evidence, and leaves a proportionate path for future evolution. Production progress matters: theoretical completeness must not become a reason for indefinite design expansion.

## 2. Three levels of design commitment

Classify proposed capabilities explicitly:

| Classification | Meaning | Expected treatment |
|---|---|---|
| **Required now** | A demonstrated current workflow, invariant, consumer, or operational requirement depends on it. | Specify, implement, and test it within approved scope. |
| **Extensibility seam** | A concrete evolution pressure is already understood, and a small stable contract can accommodate it without implementing the future capability. | Define only the minimum contract needed; do not build speculative engines or workflows. |
| **Deferred** | The need is hypothetical, lacks a concrete use case, or can safely be addressed later. | Do not add fields, abstractions, logic, or tests for it now. Record the trigger for reconsideration when useful. |

An extensibility seam must solve a real design constraint. “We might need this someday” is not sufficient justification.

## 3. Decision test before adding complexity

Before introducing a model, field, relationship, abstraction, workflow, configuration option, or generalized mechanism, the designer or coding agent must answer:

1. **Current need:** What current, approved requirement does this satisfy?
2. **Concrete example:** What real source, workflow, consumer, failure, or test demonstrates the need?
3. **Invariant:** What correctness, safety, traceability, or operational invariant would fail without it?
4. **Reuse:** Can an existing contract or capability satisfy the need without duplication?
5. **Minimum model:** What is the smallest representation or behavior that preserves the required information and semantics?
6. **Cost:** What implementation, migration, testing, operational, and maintenance complexity does it introduce?
7. **Deferral:** Can it safely be deferred? If so, what observable condition would justify revisiting it?
8. **Evolution:** If future change is credible, what is the smallest stable seam that avoids premature implementation?

If the proposal has no demonstrated current need and can be safely deferred, defer it. Do not promote a recommendation or hypothetical scenario into an implementation requirement.

## 4. Required engineering behaviors

### 4.1 Start from evidence and actual behavior

Ground design in inspected production code, real data/source examples, current consumers, operational constraints, and reproducible failures. Clearly distinguish facts from assumptions and hypotheses.

Do not design around discarded prototypes, absent components, or historical alternatives that will not exist in the target system. Historical material may explain decisions, but it is not automatically a compatibility target.

### 4.2 Prefer the minimum sufficient model

Represent each fact once, with one authoritative source of truth. Avoid duplicate state, parallel hierarchies, redundant relationships, speculative metadata, and generalized mechanisms when a direct typed contract is sufficient.

Do not weaken required evidence, validation, security, failure handling, or correctness in the name of simplicity. Simplicity means removing unjustified complexity, not removing necessary guarantees.

### 4.3 Make extension proportional to demonstrated pressure

Prefer stable, typed contracts and controlled extension points where they address an identified evolution risk. Do not add arbitrary extension fields, plugin systems, registries, orchestration engines, or universal abstractions merely to claim extensibility.

A future capability should be added when a concrete requirement arrives, with its own design, authorization, acceptance criteria, and tests.


### 4.4 Evidence-led interpretation and soft rules

The project-wide interpretation principle is:

> **Evidence establishes what the system can know. Rules guide what it should infer. Rendering communicates the best-supported interpretation without overstating certainty.**

The platform should help the learner as accurately as the available evidence allows. Treat it as an evidence-driven system that produces progressively better representations, not as a rigid proof engine that withholds useful content whenever one layer of interpretation remains uncertain.

- Separate observations, geometric or structural relationships, semantic roles, and domain meaning. Confidence at one layer must not be erased merely because a later layer is unresolved.
- Preserve supported placement and attachment even when the semantic role remains unknown. For example, a raised marker can be represented as superscript and attached to a nearby expression while its role (such as exponent, charge, or footnote marker) remains unresolved.
- Let grammar, heuristics, domain context, and notation conventions contribute evidence, confidence, and ranking. They should guide inference and improve display, not become hard rejection rules merely because they cannot prove every interpretation.
- Prefer the best-supported representation available, with uncertainty attached to the specific unresolved claim. Do not collapse an entire interpretation into failure when a useful subset is supported.
- Keep source observations, canonical interpretation, and rendering separate. Rendering may improve readability but must not silently rewrite or discard the source.

Hard constraints are appropriate for genuine data integrity, provenance, security, and system-safety invariants. Interpretive uncertainty is different: missing evidence is not proof of absence, uncertainty is not invalidity, and unresolved semantics do not negate established structure. Before adding a hard validation, exception, or rejection path for ambiguous content, identify the concrete invariant it protects and explain why a softer evidence-weighted representation cannot protect it.

### 4.5 Record deferrals without implementing them

For material deferred concerns, record:
- what is deferred;
- why it is not required now;
- what evidence or requirement would trigger reconsideration;
- any constraint that must be preserved so future implementation remains possible.

A deferral is an explicit scope decision, not an invitation to build a placeholder implementation.

### 4.6 Keep delivery finite

Design reviews should resolve decisions necessary for the approved scope. They should not attempt to close every hypothetical future question.

When a question can be safely deferred without compromising current correctness or making future evolution prohibitively expensive, document the deferral and proceed. Do not reopen settled decisions without new evidence.

## 5. Application to coding-agent work

Before proposing or implementing a new abstraction or attribute, coding agents must:
- identify its requirement provenance (original requirement, approved decision, necessary derived requirement, or review recommendation);
- cite the concrete code path, source example, consumer, or invariant that justifies it;
- inspect and reuse existing production contracts where appropriate;
- state the smallest implementation that satisfies the requirement;
- identify speculative additions and leave them out;
- state what is explicitly deferred and the trigger for revisiting it;
- avoid expanding scope without owner authorization.

During review, challenge both under-design and over-design. A solution is not better merely because it handles more hypothetical cases.

## 6. Review outcome

For each material design proposal, the review should make clear:

- **Required now:** what must be built for the approved scope;
- **Extension seams:** what small contracts are justified now, and why;
- **Deferred:** what will not be built now, and the trigger for reconsideration;
- **Rejected complexity:** what was considered and deliberately excluded.

The target is not the most comprehensive architecture possible. It is a reliable production system that meets demonstrated needs, preserves essential invariants, can evolve deliberately, and can be delivered without endless design expansion.

## 7. Non-negotiable principle

**Do not confuse the ability to support a future feature with the need to implement it today.**

Build enough to make the current system correct and production-worthy. Leave a deliberate path for evolution. Add complexity when evidence earns it.
