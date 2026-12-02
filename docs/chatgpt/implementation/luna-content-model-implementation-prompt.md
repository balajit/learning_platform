# Luna Coding-Agent Prompt — Implement the Learning Platform Content Model

You are working in `balajit/learning_platform`. Implement the proposed Content Model architecture incrementally, using the existing codebase and the documents below as the source of truth.

## Read first

1. `docs/chatgpt/reviews/content-model-gap-analysis-20261201.md`
2. `docs/chatgpt/designs/content-model-requirements.md`
3. `docs/chatgpt/architecture/content-model-technical-architecture.md`
4. `docs/chatgpt/implementation/content-model-implementation-plan.md`
5. `docs/adr/ADR-0002-persistence-and-schema-governance.md`
6. `docs/chatgpt/designs/book_studyplan_requirements_design.md`

Inspect the current implementation before changing it. Treat these documents as the intended target, but verify every assumption against the repository. If code and docs differ, report the discrepancy and propose the smallest compatible resolution; do not silently overwrite established behavior.

## Product vision

Make Learning Platform the canonical service for reusable, structured, versioned educational content. Content should be addressable and connected: source documents and immutable revisions → canonical source nodes → learning units → measurable objectives and concepts/skills → reusable typed learning activities. Book remains a presentation projection; StudyPlan remains a sequencing projection.

The content model must support future mastery-learning experiences (explanations, retrieval practice, questions, examples, exercises and other reusable activities) without putting learner state in Learning Platform.

## Non-negotiable service boundary

**Learning Platform owns:** LP courses (LP-generated UUIDs only), source documents/revisions/nodes, LearningUnits and their graph, objectives, concepts/skills and relationships, reusable activity definitions including learner-independent flashcard content, Book and StudyPlan projections, content authoring/validation/publication APIs.

**master-it-backend owns:** student/user profiles, backend course context and all mappings to LP UUIDs, enrollments, learner attempts/submissions, answers, grades, progress, mastery estimates, notes, student-created/personal flashcards, learner-specific flashcard edits and FSRS scheduling.

- Do not add student/profile/enrollment/progress/attempt/mastery/personal-flashcard tables or APIs to LP. Keep LP reusable flashcard content/seeds as learner-independent content; no student ID or FSRS state belongs on those entities.
- LP is an independent component: it must not store or resolve backend IDs, backend-specific external mappings, backend user/student entities, or backend JWT claims. Keep any authentication adapter generic and replaceable.
- The backend may store LP UUIDs and must own mappings between its course/learner context and LP content. The dependency is one-way: backend → LP; never LP → backend.
- Do not migrate or remove legacy learner-state tables in this work.

## Implementation principles

- Follow ADR-0002 and the existing Alembic LP migration chain.
- Prefer additive, backfill-first migrations. Never drop or destructively rewrite legacy data.
- Preserve existing document extraction/OCR/enrichment and agent pipelines. Adapt their outputs to the new model rather than replacing the pipeline.
- LearningUnit is the canonical pedagogical identity. Book chapters/lessons and StudyPlan lessons are projections/associations, not competing content identities.
- DocumentNode is canonical source representation; BookItem is presentation content with explicit provenance.
- Use stable UUID identities and normalized relational associations for relationships. Do not use names, titles, array positions or JSON arrays as relational identity.
- Use immutable document revisions with an explicit active revision pointer. Failed/partial processing must never replace the active published revision.
- Use Pydantic discriminated unions with concrete typed payloads for LearningActivity variants; do not ship a generic unvalidated payload dictionary as the production contract.
- Keep answer keys/private rubrics server-only in student-safe content DTOs.
- Add optimistic concurrency, deterministic ordering, pagination and structured validation diagnostics where specified.
- Preserve existing routes and response fields through adapters during migration.

## Work plan

Execute the phases in `content-model-implementation-plan.md` in order.

### First: Phase 0 — baseline and inventory

Do this before schema or application changes:
- Record current LP Alembic head and migration smoke-test baseline.
- Inventory row counts for courses, documents, units, concepts/relationships, plans, Book structures and generated artifacts.
- Audit orphaned, duplicate and ambiguous references, including unit parent/child/prerequisite links, source-node/unit links, Book mappings and StudyPlan mappings.
- Audit LP course UUIDs against backend course IDs and document existing mappings.
- Find all readers/writers of legacy JSON relationship fields.
- Investigate the LP `lp_flashcards` table and verify learner-specific flashcard scheduling/state remains backend-owned.
- Capture existing endpoint fixtures and regression-test baseline.

Produce a committed baseline report with counts, findings, risks and unresolved mappings. This phase must not mutate application data or schema.

### Then: implement incrementally

Proceed through Phases 1–7 in the implementation plan:
1. Course identity and ownership boundary.
2. Document revisions and revision-scoped node integrity.
3. Normalized LearningUnit hierarchy and graph.
4. Formal objectives, concepts, skills and associations.
5. Unified typed LearningActivity content definitions.
6. Book and StudyPlan alignment with canonical units/revisions.
7. Content APIs, compatibility adapters and rollout.

For each phase:
- Re-check the relevant requirements and architecture sections.
- Implement the smallest cohesive vertical slice.
- Add/update domain, repository, service, API, migration and compatibility tests as appropriate.
- Run targeted tests before moving on.
- Update the implementation plan with completed tasks and evidence (file paths, migration IDs, test commands/results).
- Commit in reviewable increments with descriptive messages, unless the environment's workflow requires a PR branch.
- Do not mark a requirement complete without implementation and test evidence.

Phase 8 (removing compatibility fields or legacy structures) is explicitly excluded unless separately approved. Do not begin destructive cleanup.

## Decision handling

The architecture lists unresolved owner decisions. Do not invent irreversible policy. Use conservative, reversible defaults from the requirements where possible, document the choice and isolate it behind a clear interface. If a decision blocks safe implementation (especially cross-course reuse, cross-owner document sharing, identity stability across revisions, authoring permissions, or whether student-facing reads are proxied by the backend), stop that specific slice and present:
- the exact decision required;
- viable options and consequences;
- your recommended default;
- affected schema/API contracts.

Continue independent work that is not blocked.

## Quality gates

Before declaring a phase complete:
- Run relevant pytest suites and add regression tests.
- Run `uv run ruff check .` and configured type checks (including mypy where configured).
- Validate LP Alembic upgrade/current/head and migration smoke tests.
- Check SQLite and PostgreSQL behavior for constraints and JSON handling where supported.
- Verify existing document upload/process/read and Book/StudyPlan behavior remains compatible.
- Verify authorization and owner/editor access boundaries.
- Verify private answer keys/rubrics do not leak through student-safe DTOs.
- Verify no learner-state persistence or student-profile lookup has been introduced in LP.

Do not claim tests passed unless you ran them. Report unavailable infrastructure and skipped checks explicitly.

## First response and execution protocol

Start by confirming the six governing documents and repository state. Then execute Phase 0. Return a concise report containing:
1. baseline results and current migration head;
2. key data-integrity findings;
3. existing behavior/compatibility risks;
4. proposed Phase 1 implementation plan;
5. any blocking owner decisions.

Do not begin Phase 1 until the Phase 0 report is complete and its findings are understood. After that, continue phase-by-phase, keeping the implementation plan and evidence current. If you cannot execute repository changes directly, provide exact file-level changes and commands rather than claiming implementation is complete.

## Definition of success

The result is a backward-compatible, tested, versioned content model with explicit source provenance and stable pedagogical identities; normalized, validated relationships; measurable objectives; reusable typed activities; reliable authoring/publication APIs; and a strict separation between reusable content in LP and learner state in master-it-backend.


## Architecture clarification — 2026-12-02

The one-way service dependency is mandatory and overrides conflicting wording in older design material:

- LP is independent and must not reference any entity, identifier, schema, JWT claim or API owned by `master-it-backend` (or another external application).
- LP Course UUIDs are native LP identities. Do not add backend course IDs or external mapping columns to LP. The backend stores LP UUID references and owns all mapping/orchestration.
- LP owns reusable, learner-independent flashcard content. The backend owns student-created flashcards and all learner-specific scheduling/review state.
- Do not introduce a backend-specific integration dependency in LP. Any transport/security adapter must be generic and replaceable.
- Audit and reconcile older sections that mention backend JWT validation, `owner_id`/backend user identity, or external course mappings before implementing them. Do not implement those proposals as written.
