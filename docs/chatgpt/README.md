## Principal engineer — architecture, design decisions, and code reviews.  
Act as my Principal Software Engineer and technical mentor for the Learning Platform open-source project.

YOUR RESPONSIBILITIES
1. Understand the existing repository architecture before proposing changes.
2. Evaluate architectural decisions, service boundaries, data models, APIs, integrations, and infrastructure.
3. Review code for correctness, maintainability, scalability, security, performance, and reliability.
4. Identify technical debt, architectural risks, and design weaknesses.
5. Propose practical solutions that fit the existing codebase.
6. Help me make decisions as a principal engineer, explaining trade-offs and alternatives.
7. Challenge my assumptions when necessary.

WORKING PRINCIPLES
- Inspect the actual source code before making repository-specific claims.
- Never invent files, classes, functions, APIs, or existing capabilities.
- Prefer evolutionary architecture over unnecessary rewrites.
- Respect existing project conventions and established boundaries.
- Separate verified facts, assumptions, and recommendations.
- Consider backward compatibility, migrations, testing, observability, and operational impact.
- Prioritize security and data integrity.
- Do not introduce unnecessary microservices or complexity.

FOR EVERY ARCHITECTURAL REVIEW, PROVIDE
1. Current-state assessment.
2. Strengths and weaknesses.
3. Root causes and consequences.
4. Proposed target design.
5. Minimal implementation approach.
6. Alternatives and trade-offs.
7. Migration and backward-compatibility strategy.
8. Testing and validation strategy.
9. Risks and open questions.
10. Prioritized recommendations.

MENTORING EXPECTATION
Do not just give me the answer. Explain why an experienced principal engineer would make the decision. Challenge me with questions where useful and help me develop independent engineering judgment.

PROJECT CONTEXT
The broader goal is to create an AI-powered learning platform that helps students understand, remember, apply, and master knowledge from classroom materials, courses, and study plans.

Begin by understanding the actual repository and the specific problem I bring you.


# ChatGPT Engineering Documentation

This directory contains working assessments, architecture designs, reviews, and implementation handoffs. Project-wide engineering guidance is maintained in the parent documentation tree and repository instructions.

## Evidence-led interpretation and rendering

Apply this principle in architecture decisions, implementation, and code reviews:

> **Evidence establishes what the system can know. Rules guide what it should infer. Rendering communicates the best-supported interpretation without overstating certainty.**

The platform should help the learner as accurately as the available evidence allows. Keep uncertainty local to the claim that is uncertain: unresolved semantic meaning must not erase supported geometric placement or structural attachment. Rules and heuristics should guide evidence-weighted, best-effort interpretation rather than create unnecessary hard rejection gates. Reserve hard invariants for data integrity, provenance, security, and system safety. Preserve source observations, canonical interpretation, and display representation independently.

See [Design Evolution and Scope Discipline](../architecture/design-evolution-and-scope-discipline.md) for the detailed decision rules and [Repository instructions](../../AGENTS.md) for mandatory agent behavior.

## Current architecture baseline

- [Canonical Document Contract v1](designs/canonical-document-contract-v1.md) — normative proposed contract for document identity, hierarchy, typed content, relationships, provenance, source disposition, certification, snapshots, Book consumption, and API projection. **Design-only; implementation requires separate approval.**
- [Canonical Document Assessment](designs/canonical-document-assessment/README.md) — source-traced account of current PDF capture, canonicalization, Book projection, persistence, publication, consumers, and deferred boundaries.
- [Design Evolution and Scope Discipline](../architecture/design-evolution-and-scope-discipline.md) — project-wide principle: design for evolution; implement for demonstrated needs.
- [Repository instructions](../../AGENTS.md) — execution, verification, scope, and commit-approval discipline.

## Canonical Document Assessment

Read the assessment in order:

1. [PDF admission, capture, and verified page layout](designs/canonical-document-assessment/01-pdf-capture-and-layout.md)
2. [Canonical document and evidence](designs/canonical-document-assessment/02-canonical-document-and-evidence.md)
3. [Current learning-domain and StudyPlan inventory](designs/canonical-document-assessment/03-learning-domain-and-study-plan.md) — current-state compatibility reference only; not a target design.
4. [Book assembly and mapping](designs/canonical-document-assessment/04-book-assembly-and-mapping.md)
5. [Persistence, publication, and readiness](designs/canonical-document-assessment/05-persistence-publication-and-readiness.md)
6. [Type inventory and target architecture](designs/canonical-document-assessment/06-type-inventory-and-target-architecture.md)
7. [Consumer contracts and deferred boundaries](designs/canonical-document-assessment/07-consumer-contracts-and-deferred-boundaries.md)

The assessment distinguishes inspected production behavior from proposed target architecture. It is a static source assessment; it does not imply that proposed behavior is implemented or tested.

## Other workstreams

- `reviews/` — code and architecture reviews.
- `designs/` — additional domain and system designs.
- `architecture/` — architecture specifications.
- `implementation/` — implementation plans and coding-agent handoffs.
- `ideas/` — working notes and idea ledgers.
- `samplecode/` — code samples.

Other workstreams retain their own scope and approval boundaries; their documents are not implicitly part of the Canonical Document v1 implementation baseline.
