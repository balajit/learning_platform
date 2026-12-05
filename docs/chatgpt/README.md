# ChatGPT Engineering Documentation

This directory contains working assessments, architecture designs, reviews, and implementation handoffs. Project-wide engineering guidance is maintained in the parent documentation tree and repository instructions.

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
