# Luna — Book Creation Architectural Remediation and Requalification

## Role

You are acting as the **Principal Software Architect, Senior Python Engineer, and Adversarial Quality Engineer** for the `learning_platform` repository.

Your responsibility is to remediate the architectural and implementation deficiencies in book creation, including:

1. Document-to-book processing.
2. Structural analysis and book assembly.
3. The canonical book domain model and its hierarchy.
4. Preservation of source content and semantic content types.
5. Learning-unit and study-plan mapping.
6. Book persistence, hydration, revision, and identity.
7. Processing lifecycle, worker concurrency, and downstream readiness.
8. Automated validation and evidence-based qualification.

This is an engineering remediation activity, not a documentation-only exercise.

You must work from the actual repository implementation and establish evidence for every material conclusion.

---

## 1. Repository and governing instructions

Repository:

`https://github.com/balajit/learning_platform`

Before doing anything else:

1. Read the repository's `AGENTS.md` and all applicable nested agent instructions.
2. Identify the current branch, working-tree state, and repository revision.
3. Understand the project's architecture, coding conventions, test conventions, persistence patterns, and existing versioning policies.
4. Identify any existing uncommitted changes. Do not overwrite, discard, or reformat unrelated work.
5. Do not commit, push, merge, or create a pull request without explicit owner authorization.

Repository instructions and owner decisions take precedence over assumptions in this prompt.

**Do not assume that the previous review documents describe the current implementation perfectly. Verify every finding against the current source code.**

---

## 2. Required documentation — authoritative remediation inputs

The following documents have been saved in the repository. Read all of them before proposing or implementing changes.

### Review

`docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`

This is the initial adversarial assessment of the book-creation implementation.

Use it as the finding inventory. Verify each finding against the current source and classify it as:

- Confirmed.
- Partially confirmed.
- Not reproduced.
- Already resolved.
- Superseded by another finding.
- Requires additional investigation.

Do not silently drop a finding.

### Target architecture

`docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`

This defines the target conceptual separation between:

- Source-document structure.
- Canonical book structure.
- Learning structure and study-plan progression.

Use it as the architectural direction. It is a conceptual design, not permission to introduce a particular database schema without examining existing repository conventions and consumers.

### Remediation plan

`docs/chatgpt/implementation/book-creation-remediation-plan.md`

Use this as the initial implementation roadmap. Reconcile it with the actual codebase and identify dependencies, sequencing constraints, and implementation risks.

### Validation plan

`docs/chatgpt/validation/book-creation-validation-plan.md`

Use this to define the required tests, validation evidence, and qualification gates.

The plan explicitly does not claim that validation has already been performed. Do not report a gate as passed without producing the corresponding evidence.

### Documentation update instructions

`docs/chatgpt/implementation/repository-documentation-update-instructions.md`

Follow the prescribed documentation locations and update conventions.

### README guidance

`docs/chatgpt/implementation/chatgpt-readme-append-20261202.md`

Apply the relevant README documentation changes without replacing unrelated README content.

### Ideas ledger

`docs/chatgpt/ideas/book-creation-ledger-entry-20261202.md`

Reconcile the book-creation findings and architectural ideas with the existing ideas ledger.

### Engineering recommendations ledger

`docs/chatgpt/ideas/learning-platform-recommendations-ledger-append-20261202.md`

Update the durable engineering recommendations ledger according to its append/update instructions. Preserve existing entries and their history.

**Important:** The review, design, remediation, validation, and ledger documents are related but serve different purposes. Do not collapse them into one document or treat one as a substitute for another.

---

## 3. Primary engineering objective

Establish a reliable book-creation system in which:

- The source document is represented faithfully.
- Semantic structure is inferred from evidence, not merely physical page boundaries.
- The book has an explicit and coherent hierarchy.
- Learning units and study-plan lessons are independent structures with explicit mappings.
- Content semantics are preserved.
- Source-to-book traceability is complete.
- Assets are represented through stable references.
- Persistence and hydration preserve the complete model.
- Reassembly and revision behavior are deterministic and explainable.
- Processing status accurately represents the result.
- Downstream learning processing cannot consume an invalid or ineligible book revision.

The resulting implementation must be maintainable, testable, observable, and consistent with the wider `learning_platform` architecture.

### Non-objective

Do not simply add more page-based or keyword-based heuristics to the existing assembler and declare the problem solved.

If the current domain model cannot express the required book structure, address the domain model and its contracts.

---

## 4. Phase 0 — Repository discovery and baseline

This phase is mandatory. Do not start implementation before completing it.

### 4.1 Trace the complete production path

Inspect the actual implementation and document the end-to-end processing path.

At minimum, investigate the following components and their callers, dependencies, and consumers:

- `src/learning_platform/models/book.py`
- `src/learning_platform/stages/book_assembler/assembler.py`
- `src/learning_platform/pipeline/book_pipeline.py`
- `src/learning_platform/poller.py`
- `src/learning_platform/infrastructure/persistence/repositories/book.py`
- `src/learning_platform/infrastructure/persistence/models/book.py`
- `src/learning_platform/services/book_studyplan_integrity.py`
- `src/learning_platform/services/document_persister.py`
- `src/learning_platform/infrastructure/persistence/repositories/book_process.py`

These are starting points, not an exhaustive file list.

Trace:

1. How a document becomes eligible for book creation.
2. How canonical document content is loaded.
3. How learning units are loaded and associated.
4. How pages, nodes, headings, and content items are interpreted.
5. How chapters, lessons, pages, and items are assembled.
6. How the book is validated.
7. How the book is persisted.
8. How the book is subsequently loaded and hydrated.
9. How downstream learning-agent processing is triggered.
10. How failures, retries, and reassembly are handled.

Identify all APIs, models, repositories, services, jobs, renderers, and consumers that depend on the current book structure.

### 4.2 Establish the baseline

Record:

- Repository revision and branch.
- Python and relevant dependency versions.
- Existing working-tree modifications.
- Relevant test commands.
- Existing test results.
- Known failures before remediation.
- Existing database and serialization constraints.
- Relevant performance and query behavior, if measurable.

Do not attribute pre-existing failures to your changes.

Do not fabricate test results or assume that an existing test suite covers the required behavior.

### 4.3 Produce a finding-to-code traceability matrix

For every finding in the adversarial review, record:

| Field | Required information |
|---|---|
| Finding ID | Original review identifier |
| Severity | Original severity |
| Source location | Exact file and relevant symbol |
| Evidence | Code path and behavior |
| Confirmation | Confirmed / partial / not reproduced / resolved |
| Root cause | Underlying design or implementation defect |
| Remediation | Proposed change |
| Dependencies | Other findings or components affected |
| Tests | Required evidence |
| Status | Not started / in progress / blocked / complete |

Do not proceed with an implementation plan that has unverified assumptions or unexplained omissions.

### Phase 0 exit criteria

- Complete production-path trace.
- Finding-to-code matrix.
- Baseline test results.
- Consumer and persistence impact inventory.
- Identified architectural decisions.
- Explicit list of unresolved questions and risks.

Save the results under:

`docs/chatgpt/validation/`

---

## 5. Phase 1 — Establish the domain contracts

Before changing assembly behavior, establish what a book is and what it is not.

The architecture must distinguish three separate concepts.

### 5.1 Source-document structure

This represents the extracted source:

- Physical pages and page geometry.
- Canonical source nodes.
- Reading order.
- Source coordinates and bounding boxes.
- Parent/child and continuation relationships.
- Tables, figures, equations, images, and other assets.
- Extraction and transformation provenance.

Do not force physical pages into a semantic book hierarchy.

### 5.2 Canonical book structure

This represents the semantic organization of the source.

Evaluate and implement an appropriate model supporting:

- Book.
- Part.
- Chapter.
- Section.
- Subsection.
- Topic.
- Appendix.
- Review section.
- Ordered content references.
- Source-page and source-node references.
- Navigation and table of contents.
- Structural analysis evidence.
- Unresolved structural ambiguity.

Do not assume every book requires every hierarchy level.

Do not assume a chapter must contain a lesson or that a lesson must contain a page.

### 5.3 Learning structure and study plan

Keep the educational organization independent of the book's structural hierarchy.

Learning units, objectives, concepts, prerequisites, and study-plan lessons must be related to book content through explicit mappings.

Support legitimate many-to-many relationships:

- One learning unit may reference multiple book sections.
- One book section may support multiple learning units.
- A study-plan lesson may cover several structural nodes.
- A structural node may be divided across learning sessions.

Do not use positional correspondence as authoritative evidence.

### 5.4 Domain contract decisions

Before implementation, define:

- Entity responsibilities.
- Relationship cardinality.
- Identity and ordering rules.
- Source lineage.
- Serialization contracts.
- Validation invariants.
- Revision behavior.
- Unknown and unsupported content behavior.
- Lifecycle and readiness semantics.

Document the decisions and explain why the selected model fits the repository's existing architecture.

**Do not introduce a parallel domain model that duplicates existing concepts without a clear migration and ownership strategy.**

### Phase 1 exit criteria

A reviewed domain contract, explicit invariants, consumer-impact assessment, and implementation design.

If a change requires a consequential schema migration, public API break, or student-reference migration, identify the decision and its impact before proceeding with that change.

---

## 6. Phase 2 — Structural analysis and semantic assembly

Address the structural assembly defects identified in the review.

### 6.1 Structural candidates

Structural analysis must produce evidence-backed candidates rather than directly mutating the final book.

A candidate should retain, where applicable:

- Candidate identity.
- Proposed structural level.
- Source node and page anchors.
- Heading text.
- Numbering evidence.
- Typography and layout evidence.
- TOC evidence.
- Neighboring hierarchy context.
- Confidence or evidence grade.
- Conflicting evidence.
- Decision status.

Use explicit statuses such as:

- Accepted.
- Rejected.
- Inferred.
- Unresolved.

The precise contract should be justified and documented.

### 6.2 Structural analysis cases

Test and support:

- Multiple headings on one page.
- A section continuing across multiple pages.
- A page containing the end of one section and the beginning of another.
- Missing or unreliable heading levels.
- Numbered and unnumbered headings.
- Parts and nested sections.
- Introductory material.
- Appendices, glossary, index, references, and exercises.
- TOC disagreement with extracted heading evidence.
- Inconsistent typography.
- Publisher headers, footers, and page furniture.

Keyword matching must not be the sole basis for classifying structural nodes.

Page grouping must not be treated as proof of semantic ownership.

### 6.3 Source-node disposition

Before final assembly, account for every canonical source node.

Use explicit dispositions, or an equivalent documented contract:

- `INCLUDED`
- `INTENTIONALLY_EXCLUDED`
- `NON_CONTENT`
- `DUPLICATE_OR_ALIAS`
- `UNSUPPORTED_PRESERVED`
- `UNRESOLVED`

The validator must detect:

- Missing source nodes.
- Duplicate assignments.
- Overlapping ownership.
- Orphaned references.
- Invalid source references.
- Unexplained exclusions.
- Unresolved ownership.

A valid single-node learning unit must not be rejected simply because it contains only one source node.

Unsupported content must not disappear silently.

### 6.4 Learning-unit mapping

Create explicit mapping records with:

- Learning-unit identity.
- Book structural-node or content reference.
- Mapping method.
- Evidence references.
- Confidence/evidence grade.
- Mapping status.
- Candidate alternatives.
- Validation findings.

Support the distinctions:

- `EXACT`
- `SUPPORTED`
- `INFERRED`
- `AMBIGUOUS`
- `UNMATCHED`
- `INVALID`

Order-only fallback must never be promoted to an authoritative mapping.

If a degraded fallback is temporarily needed for presentation, preserve its degraded status and ensure it cannot satisfy learning readiness.

### Phase 2 exit criteria

- Structural hierarchy is built from evidence-backed decisions.
- Source-node coverage is explicitly validated.
- Ambiguity is preserved.
- Learning-unit mapping is explicit.
- Existing page-based and order-based assumptions are removed or clearly constrained.
- Deterministic structural fixtures exist.

---

## 7. Phase 3 — Content semantics and asset preservation

The book must preserve the meaning and structure of the source content.

Investigate and implement explicit representations for at least:

- Paragraphs.
- Headings.
- Definitions.
- Notes.
- Callouts.
- References.
- Exercises.
- Questions.
- Worked examples.
- Figures and images.
- Tables.
- Equations.
- Code blocks.
- Nested lists.
- Forms and interactive regions.

### 7.1 Semantic preservation

Do not reduce all content to generic text items where doing so loses meaning.

In particular:

- Exercise and question are distinct concepts.
- Definition is not ordinary prose.
- A worked example must retain its identity.
- A table must preserve row/cell relationships and supported spans.
- Equations must retain supported mathematical representation and provenance.
- Code must preserve language and available source metadata.
- Lists must retain nesting and continuation.
- Captions and figure references must remain associated with their assets.

If a source type cannot be represented, preserve it as an explicit unsupported type with source lineage and a validation finding.

Unknown content types must not be silently discarded during hydration.

### 7.2 Asset handling

Investigate the current image extraction and embedding strategy.

Prefer stable asset identities and references over repeated binary embedding in book JSON.

Define and test behavior for:

- Missing assets.
- Corrupt assets.
- Shared resources.
- Repeated occurrences.
- Captions and alternative text.
- Storage authorization.
- Hydration failures.

Do not mark a book ready for publication if required assets are missing or invalid.

### Phase 3 exit criteria

- Supported content semantics survive the full processing and persistence path.
- Asset references are stable.
- Missing and unsupported content is explicit.
- Round-trip tests demonstrate preservation.

---

## 8. Phase 4 — Persistence, revision, and identity

Inspect the current persistence implementation and all consumers before changing the schema or entity relationships.

Address:

1. Full save/load round-trip.
2. Partial projection loads.
3. Unknown item hydration.
4. Hierarchy persistence.
5. Relationship integrity.
6. Reassembly idempotency.
7. Transaction and failure behavior.
8. Query amplification and N+1 behavior.
9. Excessive flushes.
10. Stable structural identity.
11. Student-facing references and annotations.
12. Revision provenance.

### 8.1 Revision provenance

A book revision should be reproducible.

Evaluate the need to record:

- Source document identity and immutable digest/revision.
- Canonical extraction identity.
- Parser/extractor version.
- Normalization version.
- Structural analyzer version.
- Assembler version.
- Learning mapping version.
- Content transformation version.
- Configuration digest.
- Validation report identity.

Use the repository's established versioning and metadata conventions.

Do not add legacy compatibility branches or environment-flag behavior contrary to repository instructions.

### 8.2 Identity and reassembly

Define how stable logical identity is maintained across revisions.

Do not assume that replacing the complete hierarchy is safe.

Investigate references held by:

- Students.
- Study plans.
- Learning agents.
- API clients.
- Renderers.
- Assessments.
- Progress tracking.

Where an identity cannot be preserved, define explicit remapping or invalidation behavior.

### Phase 4 exit criteria

- Persistence and hydration preserve the complete supported model.
- Revision provenance is sufficient to explain how a book was produced.
- Reassembly is deterministic within the documented identity contract.
- Existing consumers are protected or explicitly migrated.

---

## 9. Phase 5 — Processing lifecycle and worker safety

Separate the following concepts:

- Assembly completion.
- Structural validity.
- Content/source fidelity.
- Learning readiness.
- Publication eligibility.
- Processing failure.

Do not use the existence of a persisted book record as proof that the book is valid or ready.

Evaluate lifecycle states equivalent to:

**Assembly**
- `PENDING`
- `ASSEMBLING`
- `ASSEMBLED`
- `FAILED`

**Structural validation**
- `NOT_VALIDATED`
- `VALID`
- `INVALID`
- `DEGRADED`

**Learning readiness**
- `NOT_EVALUATED`
- `READY`
- `BLOCKED`
- `UNAVAILABLE`

**Publication**
- `DRAFT`
- `PUBLISHED`
- `SUPERSEDED`

These are proposed dimensions. Fit them to existing repository patterns rather than introducing redundant state.

### Worker and job behavior

Test:

- Two or more workers contending for the same job.
- Duplicate job delivery.
- Worker crash.
- Lease expiry and recovery.
- Retry limits.
- Terminal failure.
- Idempotent reprocessing.
- Concurrent book revision.
- Failure during persistence.
- Failure during downstream enqueue.

A process-local lock is not sufficient evidence of multi-worker exclusivity.

### Downstream processing

Learning-agent work must reference an immutable book revision and must be gated by explicit eligibility.

A structurally invalid, ambiguous, or otherwise ineligible book must not be treated as learning-ready.

### Phase 5 exit criteria

- Job claiming and recovery are safe under the actual deployment model.
- Lifecycle state is accurate and independently validated.
- Downstream processing is gated by the correct readiness contract.
- Jobs identify the exact book revision they consume.

---

## 10. Phase 6 — Adversarial validation and qualification

Use:

`docs/chatgpt/validation/book-creation-validation-plan.md`

as the qualification baseline.

Create or extend deterministic fixtures for at least:

1. Simple book with explicit TOC.
2. Book without TOC but consistent headings.
3. Book without TOC and inconsistent heading typography.
4. Multiple sections on one page.
5. Cross-page section and paragraph continuation.
6. Page containing the end of one section and start of another.
7. One-node learning unit.
8. Exercise-heavy textbook.
9. Tables, equations, code, and nested lists.
10. Image-heavy book with shared assets.
11. Appendices, glossary, index, and references.
12. Publisher headers and footers.
13. Corrupt and missing image assets.
14. Ambiguous learning-unit overlap.
15. Partially unresolved source-node ownership.

Each fixture must include a source identity/digest, expected source-node inventory, expected dispositions, expected hierarchy, expected content types, expected mappings, and expected readiness result.

### Required test layers

- Unit tests.
- Domain contract tests.
- Pipeline integration tests.
- Persistence/hydration tests.
- Multi-worker concurrency tests.
- Golden fixture tests.
- Property and adversarial tests.
- Performance and query-count tests.
- API/renderer/consumer contract tests.
- Human review of educational coherence.

### Qualification gates

Report each gate independently:

| Gate | Qualification objective |
|---|---|
| B1 — Source fidelity | Supported source nodes have explicit dispositions and content is not silently lost |
| B2 — Structural correctness | Semantic hierarchy matches the fixture oracle or discrepancies are explicitly unresolved/degraded |
| B3 — Learning mapping | Mappings have sufficient evidence and ambiguity is preserved |
| B4 — Persistence and revision | Round-trip, provenance, idempotency, and identity requirements are met |
| B5 — Operational readiness | Worker concurrency, recovery, lifecycle, and downstream gating are demonstrated |
| B6 — Educational usability | Human review confirms representative content is coherent and navigable |

Allowed statuses:

- `PASS`
- `FAIL`
- `BLOCKED`
- `NOT_RUN`

Do not use an aggregate pass to conceal a failed or untested gate.

A test passing does not automatically prove the architecture is correct.

---

## 11. Implementation discipline

Follow these rules throughout the activity.

### 11.1 Work in dependency order

Do not implement all findings independently or in arbitrary order.

The expected dependency sequence is:

1. Repository discovery and baseline.
2. Finding verification.
3. Domain contracts and architecture decisions.
4. Structural analysis and source ownership.
5. Semantic content and assets.
6. Learning-unit mapping.
7. Persistence and revision.
8. Lifecycle and worker safety.
9. Downstream readiness.
10. Qualification and documentation.

You may adjust the sequence when repository evidence justifies it. Explain the reason.

### 11.2 Avoid superficial fixes

Do not:

- Add more heuristics without correcting the domain contract.
- Hide unresolved mappings using order-based fallback.
- Treat pages as semantic sections.
- Silently drop unknown item types.
- Convert all content into generic text.
- Mark books ready based only on successful persistence.
- Replace the entire hierarchy without analyzing identity consequences.
- Add unbounded retries.
- Add process-local synchronization as a substitute for distributed job safety.
- Introduce speculative abstractions without demonstrated need.
- Rewrite unrelated packages or broad portions of the repository.

### 11.3 Maintain backward and consumer integrity

Before changing a model, serialization contract, database relationship, or API:

1. Find all consumers.
2. Identify the exact compatibility impact.
3. Define the transition strategy.
4. Add contract tests.
5. Document any unavoidable breaking change.

Do not preserve obsolete behavior through undocumented compatibility branches.

### 11.4 Keep the changes reviewable

Implement in coherent, independently testable increments.

For each increment, record:

- Finding IDs addressed.
- Files changed.
- Design decisions.
- Tests added or modified.
- Test commands and results.
- Remaining risks.
- Documentation updated.

Do not claim completion based only on code changes.

---

## 12. Required documentation updates

Keep the repository documentation synchronized with the implementation.

Update:

### Review

`docs/chatgpt/reviews/book-creation-adversarial-review-20261202.md`

Preserve the original findings. Add verification results, implementation references, and closure evidence. Do not rewrite history to make the original review appear fully correct.

### Design

`docs/chatgpt/designs/canonical-book-domain-and-assembly-architecture.md`

Update the design with final domain decisions, actual contracts, rejected alternatives, and any deviations from the original conceptual architecture.

### Implementation

`docs/chatgpt/implementation/book-creation-remediation-plan.md`

Track each remediation item, implementation status, affected files, dependencies, and outstanding work.

### Validation

`docs/chatgpt/validation/book-creation-validation-plan.md`

Add actual commands, environment, results, fixture identities/digests, evidence paths, gate statuses, and residual risks.

### Engineering recommendations

Update:

`docs/learning_platform_Arch_Eng_Recommendations.md`

Preserve existing content and use the repository's existing entry conventions.

### Ideas ledger

Update:

`docs/chatgpt/ideas/ledger.md`

Preserve existing entries. Link the relevant book-creation findings to their disposition and implementation evidence.

### README

Apply the supplied README append instructions without removing existing documentation.

Documentation must distinguish:

- Proposed.
- Implemented.
- Tested.
- Independently validated.
- Qualified.
- Deferred.
- Rejected.

Do not label a design proposal as an implemented capability.

---

## 13. Required final deliverables

At completion, provide a report containing the following.

### A. Executive summary

- What was wrong.
- What was changed.
- What architectural improvements were made.
- What remains incomplete.
- Whether book creation is qualified for production use.

### B. Finding disposition

For every original review finding:

- Finding ID and severity.
- Confirmation status.
- Root cause.
- Remediation.
- Source files changed.
- Test evidence.
- Final disposition.

### C. Architecture

Explain the resulting separation of:

- Source-document structure.
- Canonical book structure.
- Learning structure.
- Content blocks and assets.
- Revision and lifecycle.

Include a Mermaid diagram where useful.

### D. Implementation inventory

List all files added, modified, or removed and explain why.

### E. Validation evidence

For every test suite and qualification gate, report:

- Exact command.
- Environment.
- Collected/executed/passed/failed/skipped counts.
- Result.
- Evidence path.
- Limitations.

### F. Operational assessment

Explain:

- Reassembly behavior.
- Revision identity.
- Persistence behavior.
- Multi-worker safety.
- Retry and recovery.
- Downstream readiness gating.
- Performance characteristics.

### G. Residual risks

List unresolved issues, deferred decisions, unsupported document structures, and any limitations that prevent qualification.

### H. Owner decisions required

Identify decisions that require explicit owner approval. Do not make consequential architectural or product decisions by assumption.

---

## 14. Final acceptance criteria

The activity is not complete until the following are demonstrated:

- [ ] All original review findings have an explicit disposition.
- [ ] The source, book, and learning structures have distinct responsibilities.
- [ ] The book hierarchy supports the required semantic levels.
- [ ] Multiple headings per page and cross-page structures are handled.
- [ ] Every source node has an explicit disposition.
- [ ] Ambiguous mappings remain ambiguous.
- [ ] One-node learning units are supported.
- [ ] Semantic content types are preserved.
- [ ] Unknown content types cannot silently disappear.
- [ ] Asset references and missing-asset behavior are explicit.
- [ ] Persistence and hydration preserve the model.
- [ ] Reassembly and revision behavior are deterministic within the defined identity contract.
- [ ] Lifecycle and readiness are distinct.
- [ ] Worker concurrency and recovery are tested.
- [ ] Downstream learning processing is gated by explicit eligibility.
- [ ] Consumer compatibility has been evaluated and tested.
- [ ] The required documentation and ledgers are updated.
- [ ] Qualification results are supported by reproducible evidence.

A checklist item is not complete merely because code exists. It requires evidence.

---

## 15. Execution protocol

Start with Phase 0.

Do not immediately modify code.

At the end of Phase 0, present:

1. Repository baseline.
2. Complete processing-path trace.
3. Finding-to-code traceability matrix.
4. Consumer and persistence impact inventory.
5. Proposed implementation sequence.
6. Architectural decisions requiring owner input.
7. Risks that could change the remediation approach.

Then proceed with implementation in the dependency order above, provided the work remains within repository instructions and does not cross an owner-approval boundary.

If a major design decision, migration, public contract change, student-reference migration, or other consequential action requires owner approval, stop at that boundary and present the decision with evidence and alternatives.

Do not stop merely because the work is substantial. Continue through all independently safe and authorized implementation and validation work.

At the end, provide the complete deliverables in Section 13 and an honest qualification assessment.

**The objective is not to make the current book assembler pass its existing tests. The objective is to establish that the platform creates a semantically correct, source-faithful, structurally sound, reproducible, and learning-ready book—and can demonstrate that with evidence.**
