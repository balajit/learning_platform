# Luna Prompt — Understand Book and Study Plan Requirements

You are working in `balajit/learning_platform`.

Before proposing or changing code, read these documents in full:

1. `docs/chatgpt/ideas/book_studyplan_discussion.md`
2. `docs/chatgpt/designs/book_studyplan_requirements_design.md`

The requirements/design document is the primary specification. The discussion document provides the rationale and original review context. Treat both as project-specific source material; do not replace their terminology or silently reinterpret requirements.

## Objective

Build an accurate understanding of the intended Book and Study Plan architecture, compare it with the current repository implementation, and prepare a safe, traceable implementation plan.

Do not start implementation in this task. First report your understanding and any gaps that must be resolved.

## Core architecture — preserve this distinction

There are two related but separate representations of a processed document:

**Book — content/navigation representation**

```text
CanonicalBook
└── Chapter
    └── Lesson
        └── Page
            └── Item
```

**Study Plan — learning sequence representation**

```text
StudyPlan
├── Lessons
├── Milestones
└── Checkpoints
```

The Book answers: **Where is the content?**

The Study Plan answers: **What should the learner study, and in what order?**

Do not merge these into one hierarchy. Their primary linking contract is the shared LearningUnit ID. Do not join them by title, array position, or assumptions about matching order.

## What the design requires

### 1. Book assembly

- Preserve Chapter → Lesson → Page → Item.
- Prefer reliable LearningUnit hierarchy/boundaries for chapter and lesson structure.
- Use usable heading anchors as structural evidence.
- Use deterministic page-count heuristics only when reliable structural anchors are absent or unusable.
- Preserve page and item ordering.
- Associate Book lessons with LearningUnits using source-node overlap first; order-based matching is only a fallback.
- Make fallback, null, and ambiguous associations observable.
- Do not silently guess when heading boundaries and LearningUnit boundaries conflict. Identify the current behavior and propose an explicit, tested conflict policy.
- Retain the current approximate fallback defaults described in the design unless code/configuration evidence justifies a change.

### 2. Study Plan generation

- Keep the Study Plan separate from the Book.
- Preserve LearningUnit references and existing lesson metadata.
- Respect prerequisites using topological ordering.
- Detect and report prerequisite cycles; do not silently drop lessons.
- Preserve current difficulty balancing and document-order tie-breaking.
- Keep current milestone grouping defaults as the baseline (batch size four, difficulty-aware splits, minimum group size two).
- Preserve difficulty-based checkpoint selection.
- Do not introduce chapter-aware milestone grouping as part of the initial core work; it is a later enhancement.

### 3. Book ↔ Study Plan integrity

Design and implement a validator that compares Book lesson and Study Plan lesson LearningUnit IDs.

It must report at least:

- Plan lessons whose unit is not represented by an eligible Book lesson.
- Eligible Book lessons missing from the Study Plan.
- Duplicate Book or Plan mappings.
- Ambiguous mappings.
- Book lessons with null/missing unit IDs.

The validator must use explicit LearningUnit type/eligibility rules. Structural or non-teachable units may legitimately be excluded, but do not infer eligibility from titles or ordering. Inspect the current LearningUnit model and identify the exact eligible types. If this cannot be established from code, report it as an open decision instead of guessing.

The validator must not mutate either representation to hide discrepancies. Diagnostics should identify issue category and relevant document, unit, Book lesson, and Plan lesson IDs where available.

### 4. Study Plan persistence

The proposed first-release policy is one current Study Plan per document:

- Enforce uniqueness for `lp_study_plans.document_id`.
- Reprocessing a document replaces the current plan rather than creating another indistinguishable plan.
- Parent and child writes (lessons, milestones, checkpoints) are atomic.
- Replacement must not leave orphaned child rows.
- Retrieval by document ID must be deterministic.
- Verify actual foreign-key, cascade, transaction, and supported database behavior before choosing the implementation.
- Inspect existing data/migrations before adding a unique constraint. Do not arbitrarily discard duplicate existing plans; propose a deterministic cleanup/retention policy.
- Historical plan versioning is not part of the initial design unless repository/product requirements establish otherwise.

### 5. Study Plan read API

Inspect the existing `GET /{doc_id}/study-plan` route and its response schemas.

Expose the already-stored:

- `learning_objectives`
- `prerequisites`

Keep the change additive and preserve existing response fields and ordering. Follow the API's existing conventions for empty/null values; do not guess.

## Required workflow

### Step 1 — Inspect the live repository

Read the current implementations, models, schemas, migrations, repositories, and tests. At minimum inspect:

- Book models and BookAssembler.
- LearningUnit model/types and hierarchy.
- SequenceBuilder and prerequisite handling.
- Study Plan domain and ORM models.
- StudyPlanRepository save and retrieval behavior.
- Existing database migrations and database engine configuration.
- Study Plan API route and response schemas.
- Existing tests for all these components.

The design references likely locations, but current code may have changed. Follow actual imports and call paths rather than assuming the referenced files are complete.

### Step 2 — Map requirements to implementation

Create a requirement traceability table with:

- Requirement ID (BOOK-*, PLAN-*, LINK-*, PERSIST-*, API-*).
- Current implementation location.
- Current status: satisfied / partial / missing / unclear.
- Evidence (file and symbol).
- Required change, if any.
- Tests needed.

Do not mark a requirement satisfied based only on a class or field existing; trace the actual runtime path where practical.

### Step 3 — Identify risks and unresolved decisions

Explicitly investigate and report:

1. Exact eligible/teachable LearningUnit types.
2. Conflict resolution between heading anchors and LearningUnit boundaries.
3. Existing duplicate Study Plans and safe migration strategy.
4. ORM cascade and foreign-key behavior for plan replacement.
5. Supported database engines and uniqueness/migration compatibility.
6. API schema and empty-value conventions.
7. Whether any existing consumers rely on current response or persistence behavior.

Separate facts found in code from assumptions and recommendations.

### Step 4 — Propose phased implementation

Use the design's sequence:

1. Inspect current models, schemas, relationships, migrations, and tests; resolve eligibility rules.
2. Fix Study Plan persistence invariant and deterministic retrieval.
3. Add Book ↔ Study Plan integrity validation and diagnostics.
4. Align BookAssembler with LearningUnit structure and fallback diagnostics.
5. Expose objectives and prerequisites in the Study Plan API.
6. Treat chapter/objective-aware milestone grouping as optional future work.

You may recommend reordering based on concrete dependencies, but explain why. Include migration, backward compatibility, test, and rollout considerations.

### Step 5 — Report before coding

Return:

1. A concise architecture summary in your own words.
2. The requirement traceability table.
3. A list of confirmed defects/gaps with file and symbol references.
4. Open decisions that need product-owner input.
5. A phased implementation plan and test plan.
6. Any differences between the design document and current code.

Do not modify application code, migrations, or tests yet. Do not claim tests passed unless you actually ran them. Do not invent code paths, model fields, or database guarantees.

## Guardrails

- The standalone `learning_platform` repository is the source of truth; do not reintroduce an embedded backend copy.
- Preserve existing architecture and conventions unless a requirement explicitly calls for a change.
- Prefer minimal, backward-compatible changes.
- Do not over-engineer historical plan versioning or milestone redesign.
- Do not silently resolve open product decisions.
- If the design and current code disagree, report the discrepancy and its consequences before proposing a change.
- Keep any documentation for coding agents concise and in Markdown under the appropriate `docs/chatgpt/` subdirectory.
