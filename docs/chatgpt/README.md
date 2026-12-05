Project-wide engineering principles and architecture guidance live in the parent `docs/` tree, including [`docs/architecture/design-evolution-and-scope-discipline.md`](../architecture/design-evolution-and-scope-discipline.md). This directory is reserved for ChatGPT-specific working notes, reviews, designs, and coding-agent artifacts.

This directory is the repo for all chatGPT thoughts, ideas, designs, solutions
and copies of modified code.
reviews/  for the review documents
designs/  for the design documents
architecture/ for the architecture specifications
samplecode/   for the code samples.
ideas/   for a ledger of ideas thoughts discussed.
implementation/ requirements and coding-agent handoffs

## Recent documents

- `ideas/mastery-learning-techniques.md` — additional learning techniques, candidate master-it interactions, mastery evidence, and implementation priorities.
- `ideas/mastery-learning-tools-frameworks.md` — tools/framework mapping, architecture recommendations, and phased adoption priorities for mastery learning.
- `designs/canonical-document-contract-v1.md` — proposed canonical document contract covering document roots, hierarchy, typed content, relationships, evidence/provenance, source disposition, certification, snapshots, and consumer/API boundaries; design review is required before implementation.
- `designs/canonical-document-assessment/README.md` — source-traced assessment index for the current PDF extraction, canonical document, Book consumer, persistence, publication, and downstream contracts.
- `reviews/content-model-gap-analysis-20261201.md` — implementation review of LP content models, APIs, ownership boundaries, and gaps.
- `designs/content-model-requirements.md` — content model functional/non-functional requirements and acceptance criteria.
- `architecture/content-model-technical-architecture.md` — target components, logical database schema, API contracts, interfaces, validation, migration approach, and authoritative one-way LP/backend dependency boundary.
- `implementation/content-model-implementation-plan.md` — phased coding-agent plan with tasks and acceptance criteria.
- `reviews/equation-handling-residual-review-20261130.md` — residual EQ-R13–EQ-R19 adversarial review and remediation phases
- `reviews/equation-handling-commit-review-8259bdc-20261130.md` — adversarial review of commit 8259bdc; EQ-R20–EQ-R23 and closure disposition
- `reviews/equation-handling-final-residual-qualification-20261130.md` — final EQ-R13–EQ-R23 remediation, exact-commit qualification, sibling evidence, and remaining M6 reproducibility blocker
- `reviews/book-creation-adversarial-review-20261202.md` — adversarial review of book processing, assembly, domain shape, persistence, lifecycle, and readiness.
- `designs/canonical-book-domain-and-assembly-architecture.md` — selected Phase 1 revisioned semantic Book contract, source disposition, typed content/assets, mappings, readiness, identity, migration, and consumer design; implementation is in progress.
- `implementation/book-creation-remediation-plan.md` — phased coding-agent remediation proposal with scope boundaries and acceptance criteria; not implementation authorization.
- `validation/book-creation-validation-plan.md` — proposed source fidelity, structure, mapping, content, asset, persistence, concurrency, and readiness qualification plan.
- `validation/book-creation-phase0-current-head-inventory-20261201.md` — current-HEAD read-only path trace, finding dispositions, test baseline, consumer/persistence impact, and owner decisions required before consequential implementation.
