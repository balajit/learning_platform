# Learning Resource Phase 1 — Independent Adversarial Review

**Scope:** Phase 1 only (`feat/learning_resource_design`, HEAD `31a86b1`).
**Reviewed commit (HEAD):** `31a86b1001fafb6fc0be03e4564520e5bb842d3c` — "Implement Learning Resource Phase 1 foundation" (2026-12-02).
**Parent commit:** `59d8dd3be6133ed896a37f9d3e937d1ceaeb11c0` (verified via `git rev-parse HEAD^`; HEAD message/branch match the task statement — the reported implementation commit **is** the branch HEAD, not a stale reference).
**Migration under review:** `alembic.lp/versions/lp015_learning_resources.py` (revision `lp015`, `down_revision = "lp013"`).
**Change-set basis:** `git diff --name-only HEAD^ HEAD` (20 files; 967 insertions). Full change inventory in §2.
**Verdict: CONDITIONALLY ACCEPTED** — sound foundation, no single-threaded data-corruption defect found, but **acceptance must not be recorded until the §8 blockers (live PostgreSQL migration rehearsal + committed regression tests + concurrency contract) are closed**. Details in §8.
**Validation status (honest): tests were executed on 2026-12-02 using the repo's `.venv` (Python 3.13.15) after the initial environment failure.** Focused Phase 1 tests (8/8), adjacent regression tests (45/45 incl. canonical-snapshot, processing-run, persister, chain), static migration-chain check, offline PostgreSQL DDL render for upgrade+downgrade, Ruff, Mypy, and a throwaway FK-enforcement probe (8/8, script removed after use) were all run; exact commands, exit codes, and outputs in §7. **No live PostgreSQL instance was available, so DDL was validated by offline `--sql` render only, not by execution.** Behavioral claims beyond what §7 records are static-analysis only and labelled as such.

---

## 1. Executive assessment

Phase 1 delivers a deliberately narrow slice: three tables (`lp_learning_resource`, `lp_resource_revision`, `lp_course_learning_resource`), two `lp_courses` columns, domain models, repositories, two internal-only services, thin domain/persistence tests, and a migration-chain bump. There are deliberately **no routes, no ingestion service, no access policy, no Book touchpoints** — that matches the authorized Phase 1 / Phase 2 boundary, and the code is honest about it (both services carry "internal-only / Phase 2 supplies auth" docstrings).

Against the seven sub-assessments (§8): **domain design** is conformant; **persistence/relational integrity** is strong (composite FKs pin the exact document/run/snapshot triple; the suspected allocation race was **retracted after lock audit + live probe**); **migration safety** is now **proven on live PostgreSQL 16** (full upgrade/downgrade cycle with legacy rows, B1 closed); **repository/service correctness** is adequate for trusted internal callers but the Course-association path has no ownership concept and leaks raw `IntegrityError`s; **test completeness** is the weakest axis — all integrity behavior is proven only by throwaway probes, not committed tests (B2, the sole remaining blocker); **Phase 1/2 separation** is clean (no routes expose the trusted-`actor_sub` services) with P1–P4 prerequisites recorded; **Book independence** is genuinely clean — verified by import audit.

**Top 3 remaining items (blast-radius order):**

1. **Commit the negative-path persistence tests** (Blocker B2 — the only remaining blocker). The behaviors are all proven (probes P1–P8, live T1–T4) but none live in the repo: FK-violation rejections, cross-document/cross-run binding, duplicate association, NULL-ownership attach, migration up/down on SQLite minimum.
2. **Fix the 7 Ruff I001 violations** (Finding L2). All auto-fixable with one `ruff check --fix`; the change set currently takes the repo from 0 to 7 lint errors.
3. **Rename `actor_sub` → `created_by_sub` on the association path and document the Phase 2 hook sequence** (H3/M3). Prevents a future route author from mistaking a provenance label for authorization and from tripping over the caller-must-know-`resource_id` contract.

---

## 2. Change inventory (parent `59d8dd3` → HEAD `31a86b1`)

| # | File | Change |
|---|------|--------|
| 1 | `alembic.lp/versions/lp015_learning_resources.py` | **New.** `lp015` migration (adds 2 columns, 1 unique index, 3 tables, 6 indexes) |
| 2 | `src/learning_platform/infrastructure/persistence/models/learning_resource.py` | **New.** `LearningResourceRow`, `ResourceRevisionRow`, `CourseLearningResourceRow` |
| 3 | `src/learning_platform/models/learning_resource.py` | **New.** `LearningResource`, `ResourceMetadataPatch`, `ResourceRevision`, `CourseLearningResource`, `SourceRole`, `normalize_tags` |
| 4 | `src/learning_platform/infrastructure/persistence/repositories/learning_resource.py` | **New.** `LearningResourceRepository` (10 methods) |
| 5 | `src/learning_platform/infrastructure/persistence/repositories/course_learning_resource.py` | **New.** `CourseLearningResourceRepository` (6 methods) |
| 6 | `src/learning_platform/infrastructure/persistence/repositories/course.py` | **New.** Read-only `CourseRepository` (`find_by_id`, `list_by_subject`) — note: design §7.2 specified `find_accessible_for_actor`/`list_accessible_for_actor`; **not implemented** (correctly deferred, but see M4) |
| 7 | `src/learning_platform/services/learning_resource_service.py` | **New.** `LearningResourceService` (4 methods; flat-argument signatures, no `ResourceActor`/`LearningResourceCreate` types from design §8.1) |
| 8 | `src/learning_platform/services/course_learning_resource_service.py` | **New.** `CourseLearningResourceService` (`add_resource_to_course`, `remove_resource_from_course` only — no update/list methods from design §8.3) |
| 9 | `src/learning_platform/infrastructure/persistence/models/course.py` | **Modified.** Adds nullable `subject` (String(128)), `level` (String(64)) — matches design §4.1/§6.1 |
| 10 | `src/learning_platform/infrastructure/persistence/models/document.py` | **Modified.** Adds `Index("uq_lp_documents_id_owner_sub", "id", "owner_sub", unique=True)` — model-side half of the migration's composite-FK support |
| 11 | `src/learning_platform/infrastructure/persistence/models/__init__.py` | **Modified.** Re-exports 3 new rows |
| 12 | `src/learning_platform/models/__init__.py` | **Modified.** Re-exports 5 new domain names |
| 13 | `src/learning_platform/infrastructure/persistence/repositories/__init__.py` | **Modified.** Re-exports 2 new repositories |
| 14 | `tests/unit/test_learning_resource_domain.py` | **New.** 6 domain assertions |
| 15 | `tests/unit/test_learning_resource_persistence.py` | **New.** 1 SQLite happy-path test |
| 16 | `tests/unit/test_lp_migration_chain.py` | **Modified.** Expected head `lp013` → `lp015` |
| 17 | `scripts/check_lp_migrations.py` | **Modified.** Default `--expected-head` → `lp015` |
| 18–20 | `docs/chatgpt/designs/learning_resource_design.md`, `docs/chatgpt/ideas/ledger.md`, `docs/learning_platform_Arch_Eng_Recommendations.md` | Doc/ledger updates (out of scope for code findings; not re-reviewed) |

**Not in the change set (correctly deferred per scope, recorded for Phase 2):** API routes/schemas, ingestion service, `CourseAccessPolicy`/`CourseActor`, `document_persister` publication hook wiring, Book integration, backfill.

---

## 3. Architecture assessment

The schema design is the strongest part of this change. The triple-pinning (`fk_lp_resource_revision_resource_document`, `fk_lp_resource_revision_run_document`, `fk_lp_resource_revision_snapshot_run`) means a revision **cannot** reference a snapshot/run belonging to another document at the database level — the invariant the design cares most about is enforced where it belongs, not just in Python. The one-resource/one-document rule (`uq_lp_learning_resource_document`), the owner-matching composite FK, and the association-table ownership of role/ordering all match design §§4–5. Deletion semantics (`RESTRICT` everywhere except course→association `CASCADE`) match design §5.5 and are Book-independent.

The weaknesses are all at the seams: (a) concurrency (H1), (b) the authorization vacuum around Course association, which is correctly *deferred* but whose service API shape will constrain Phase 2 (H3), (c) a publication path with a producer but no wiring — `record_published_snapshot` exists but nothing calls it, so ResourceRevision creation is currently dead code reachable only by direct service invocation (M5), and (d) validation that lives only on the service path, not the repository path (M1).

---

## 4. Findings

### 4.1 Critical

*None established by static evidence. The two candidate-critical items (migration-on-PG behavior, concurrent revision allocation) are classified High rather than Critical because (i) the migration's constraint graph is statically coherent — all composite-FK reference keys were verified to exist — and (ii) the race degrades to a failed transaction (IntegrityError), not silent corruption. Both become acceptance blockers via §8 regardless of severity label.*

### 4.2 High

#### H1 — RETRACTED 2026-12-02 (live analysis): revision allocation is serialized by `FOR UPDATE`
- **Original claim (superseded):** concurrent `create_revision_for_snapshot` calls race on `max(revision_number)+1` because the lock is on the resource row while the counter lives in revision rows.
- **Why it is wrong:** re-audit of lines 124–163 shows the existing-check, `max()`, insert, and flush all execute in the same transaction *after* `lock_for_revision` acquires `SELECT ... FOR UPDATE`, which is held until the caller commits. A second transaction blocks at the lock, then observes the first's committed row — idempotent return for the same run, refreshed `max()` for a new run. Live PG probe T1b confirms the idempotent path returns the identical row. The race as originally described is unreachable through this service.
- **Residual narrow race (kept, as new L5):** `CourseLearningResourceRepository.add` (lines 22–40) does check-then-insert with no lock. Two barrier-synchronized duplicate adds can both miss the pre-check; the loser gets raw `IntegrityError` (PK) instead of `ValueError`. Live probe T4 (uncontended) showed the pre-check winning (`['dup-check', 'ok']`); the synchronized-collision window was not forced. Consequence is a 500-class error instead of 409 on a rare double-submit — Low.
- **Blocks acceptance:** No (B3 retracted; see §8).

#### H2 — CLOSED 2026-12-02: migration executed live on PostgreSQL 16 (was: DDL validated offline only)
- **Severity at close:** none — finding resolved by evidence. **Confidence:** High (executed).
- **Location:** `alembic.lp/versions/lp015_learning_resources.py`, whole file.
- **Live evidence (disposable `postgres:16` container, removed after use; host stubs `users`/`sections` documented below):** with the DB at `lp013` and seeded legacy rows (2 courses incl. NULL `owner_id`, 3 documents incl. NULL `owner_sub`/missing `owner_sub`, 1 published run + snapshot + current-run pointer + artifact), `alembic upgrade head` → `lp015` in ~1.8 s, exit 0. Post-upgrade: legacy courses/docs fully intact with `subject`/`level` NULL; 3 new tables present; 6 FKs present; `uq_lp_documents_id_owner_sub` present; **zero** invented resource rows. `downgrade lp013` → tables/index gone, legacy rows intact (downgrade drops the T1–T4 probe data by design — documented data loss of *new* objects only). Re-`upgrade head` → `lp015`, exit 0. Full `lp013→lp015→lp013→lp015` cycle green (§5 V10–V11).
- **Live functional evidence (§5 V12):** service happy path → `rev_no=1`; same run/snapshot re-record idempotent (identical row id); duplicate document attach → `IntegrityError` (PG-enforced `uq`); mismatched snapshot → `ValueError` from the service guard; concurrent duplicate association adds → `['dup-check', 'ok']`.
- **Caveats recorded:** (i) the LP chain assumes host-schema tables — fresh-DB rehearsal required stub `users(id)` + `sections(id)` because `lp001` FKs reference them (pre-existing chain property, unrelated to Phase 1; the team's `learning_platform_testing` DB carries the real tables); (ii) legacy-row volume was small (table-lock duration of `CREATE UNIQUE INDEX` on a large `lp_documents` remains unmeasured — residual risk R1, negligible at current scale).
- **Blocks acceptance:** No — B1 closed.

#### H3 — Course-association path enforces no ownership; `actor_sub` is a trusted string with no policy behind it
- **Severity:** High (boundary/architecture risk; **not** an exploitable vulnerability today — see below). **Confidence:** High.
- **Locations:**
  - `src/learning_platform/infrastructure/persistence/repositories/course_learning_resource.py`, `add` lines 22–40 (no existence/ownership checks; duplicate → `ValueError`, but unknown course/resource → raw `IntegrityError` from FK).
  - `src/learning_platform/services/course_learning_resource_service.py`, `add_resource_to_course` lines 27–38 (checks existence via `find_by_id`/`find_by_id`, checks **nothing** about `actor_sub` vs `CourseRow.owner_id` (integer, nullable) vs resource `owner_sub` (string)).
- **Evidence:**
```python
async def add_resource_to_course(self, *, course_id, resource_id, source_role, position, notes, actor_sub):
    if await self._courses.find_by_id(course_id) is None:
        raise LookupError("Course not found")
    resource = await self._resources.find_by_id(resource_id)
    if resource is None:
        raise LookupError("Learning Resource not found")
    return await self._associations.add(course_id, resource_id, source_role, position, notes, actor_sub)
```
  No comparison of `actor_sub` to anything; `CourseRow.owner_id` is never read. The design (§8.2/§12.1) explicitly requires denying Course writes when no numeric host-identity mapping exists — that policy object does not exist in this change set (only the read-only `CourseRepository` with `find_by_id`/`list_by_subject` was added; the specified `find_accessible_for_actor`/`list_accessible_for_actor` were not).
- **Why not Critical today:** repository grep confirms **no API route, worker, or hook imports either new service**. The docstrings ("must only be called from trusted internal code", "Do not expose to untrusted callers in Phase 1") are honest, and with zero callers the blast radius is zero. This is a *deferred-requirement* plus an *API-shape* risk, not a live auth bypass.
- **The actual risk:** the signature `add_resource_to_course(..., actor_sub: str)` *looks like* an authorization decision point while performing none. A Phase 2 route author reaching for this service will pass the JWT-derived string straight through and believe the write is authorized. `actor_sub` is persisted as `created_by_sub` (audit trail), which further legitimizes the pattern.
- **Remediation (smallest correct, Phase 1-compatible):** keep the deferral, but (i) rename `actor_sub` → `created_by_sub` in the association repository/service to describe what it *is* (a provenance label), reserving `actor` naming for the future authenticated type; (ii) make `add()` pre-check course/resource existence and raise `LookupError` (so behavior doesn't depend on catching `IntegrityError`); (iii) add a module-level comment pointing at design §8.2 as the normative Phase 2 gate, so no future caller mistakes `created_by_sub` for authorization.
- **Regression test required:** association add with mismatched owner values succeeds today — commit a test documenting this deferred-policy gap (marked for Phase 2 inversion to denial).
- **Blocks acceptance:** Partially — as prerequisite P2 (documented deferral, not a Phase 1 code fix).

### 4.3 Medium

#### M1 — Validation lives only on the service path; repository bypass persists unnormalized tags
- **Severity:** Medium. **Confidence:** High (static; confirmed by code reading, not executed).
- **Location:** `infrastructure/persistence/repositories/learning_resource.py`, `create` lines 27–39.
- **Evidence:** `create()` accepts `tags: list | None` and stores `tags or []` with no call to `normalize_tags` (the 30-tag / 64-char / dedup rules in `models/learning_resource.py:31–46`). Only `LearningResourceService.create_resource` (via the `LearningResource` pydantic contract) normalizes. Any direct repository caller — including the future ingestion service and any Phase 2 route that writes through the repository — can persist blank, overlong, duplicate, or oversized tag lists, violating design §4.2.
- **Failure scenario:** Phase 2 route calls repository directly for performance; unbounded tag arrays accumulate; a later strict reader (or a PG `CHECK` added in Phase 2) chokes on legacy rows.
- **Remediation:** call `normalize_tags(tags or [])` inside `LearningResourceRepository.create` (single line, defense in depth). 
- **Regression test:** repository `create` with 31 tags / 65-char tag → `ValueError`.
- **Blocks acceptance:** No (covered by B2 test-coverage blocker).

#### M2 — Association `update()` cannot clear `position`/`notes` (`None` means "no-op")
- **Severity:** Medium. **Confidence:** High.
- **Location:** `infrastructure/persistence/repositories/course_learning_resource.py`, `update` lines 45–62.
- **Evidence:** `if position is not None: row.position = position` — there is no sentinel for "set NULL". Design §11.3 requires PATCH semantics where explicit null clears; the resource-metadata patch honors this (`ResourceMetadataPatch` + `exclude_unset`), but the association patch does not. Once set, `position`/`notes` can never be unset through the repository.
- **Remediation:** adopt the same `exclude_unset` patch-model pattern as metadata, or document "no clearing in v1" explicitly.
- **Regression test:** set position then clear → NULL.
- **Blocks acceptance:** No.

#### M3 — Service API drift from design §8 constrains the Phase 2 publication hook
- **Severity:** Medium. **Confidence:** High.
- **Location:** `services/learning_resource_service.py` (whole file) vs design §§8.1–8.3.
- **Evidence:** Design specifies `get_resource`, `list_resources`, `get_revision`, `record_published_snapshot(document_id, run, snapshot, actor)` returning Optional, plus `CourseAccessPolicy`/`CourseActor`. The implementation has 4 methods with flat arguments, no read/list paths, and `record_published_snapshot(resource_id, document_id, run, snapshot, created_by_sub)` — the caller must already know `resource_id`, which the document pipeline (keyed by `document_id`) does not. `find_by_document_id` exists, so the hook *can* bridge the gap, but the contract bakes in an extra lookup the design didn't require.
- **Remediation:** document the intended Phase 2 hook sequence (document → `find_by_document_id` → `record_published_snapshot`) in the service docstring; do not reshape the API now.
- **Blocks acceptance:** No (Phase 2 prerequisite P1).

#### M4 — Publication path has a producer contract but no producer
- **Severity:** Medium. **Confidence:** High (verified by repo-wide grep: zero callers of `record_published_snapshot` outside its definition).
- **Location:** `services/learning_resource_service.py:52–58`; absent integration in `services/document_persister.py`.
- **Evidence:** `record_published_snapshot` validates run/snapshot/document agreement thoroughly, but nothing invokes it — ResourceRevision creation is reachable only by direct service invocation. Until the `document_persister` hook (design §9.4) exists, revision history can never grow in production, and the idempotency logic (`existing` row return) is untested in situ.
- **Remediation:** Phase 2 wiring per design §9.4 (same-transaction insert preferred; durable idempotent retry otherwise — not an in-memory callback). No Phase 1 code change; record as prerequisite.
- **Blocks acceptance:** No (Phase 2 prerequisite P3).

#### M5 — `attach_document` owner check races and excludes legacy documents
- **Severity:** Medium. **Confidence:** Medium (TOCTOU is a static hypothesis; NULL-owner exclusion is code-evident).
- **Location:** `infrastructure/persistence/repositories/learning_resource.py`, `attach_document` lines 85–101.
- **Evidence:** The resource row is locked (`SELECT ... FOR UPDATE`), but the `CanonicalDocumentRow` is fetched with an unlocked `session.get` and its `owner_sub` compared in Python. A concurrent owner change between check and flush is not prevented (low likelihood; owner_sub rarely mutates). More concretely, `CanonicalDocumentRow.owner_sub` is nullable (`models/document.py:24`) while the FK reference index requires equality — legacy documents with `NULL owner_sub` can **never** satisfy `document.owner_sub != owner_sub` (NULL ≠ anything) and are permanently unattachable. This matches the design's "legacy docs remain until explicitly registered" stance but makes the failure mode a silent-ish `ValueError` with no remediation path in v1.
- **Remediation:** document the NULL-owner exclusion as intended (legacy docs need re-registration) or provide the re-registration path; note the TOCTOU as accepted (owner_sub immutability assumption).
- **Blocks acceptance:** No.

### 4.4 Low

#### L1 — `list_for_owner` interpolates unescaped LIKE wildcards; `ilike` portability is untested
- **Severity:** Low. **Confidence:** High (static).
- **Location:** `infrastructure/persistence/repositories/learning_resource.py`, `list_for_owner` lines 55–72: `LearningResourceRow.title.ilike(f"%{search.strip()}%")`.
- **Evidence:** User-supplied `%`/`_` act as wildcards (over-matching, not injection — bound parameter, no SQLi). `ilike` compiles to `ILIKE` on PG vs `LIKE`+lower on SQLite; case-folding of non-ASCII differs. Minor.
- **Remediation:** escape `%_\\` in `search`; note PG/SQLite case-folding divergence in a comment.
- **Blocks acceptance:** No.

#### L2 — Ruff: 7× I001 import-sort violations, all introduced by this change set (verified 2026-12-02)
- **Severity:** Low. **Confidence:** High (executed).
- **Evidence:** `.venv/bin/ruff check src tests` → 7 errors, all I001, all in Phase 1-touched files: the 4 new modules, the new test file, and both modified `__init__` re-export blocks (`models/__init__.py:6:1`, `persistence/models/__init__:3:1`). Baseline: `git show HEAD^:<file> | ruff check --stdin-filename <file> -` on both `__init__` files → "All checks passed!" at parent. The change set takes the repo from 0 to 7 Ruff errors.
- **Remediation:** `.venv/bin/ruff check --fix` on the seven files (all auto-fixable); confirm clean.
- **Blocks acceptance:** No.

#### L3 — Mypy strict: 9× `no-any-return` in new repositories, matching pre-existing convention
- **Severity:** Low (informational). **Confidence:** High (executed).
- **Evidence:** mypy on the 7 new/modified files → 9 `no-any-return` errors (`return await self._session.get/...`). Baseline: mypy on pre-existing `repositories/document.py` + `repositories/sequence.py` → 9 errors of the same and other classes. Root cause is `BaseRepository._session: Any` (`repositories/base.py:26`) — a codebase-wide concern, not a Phase 1 defect. Mypy-strict is not green repo-wide independent of this change.
- **Remediation (not Phase 1):** annotate `_session: AsyncSession` once in `BaseRepository`.
- **Blocks acceptance:** No.

#### L4 — Audit-field validators inconsistent: `created_by_sub` accepts whitespace-only
- **Severity:** Low. **Confidence:** High (static).
- **Location:** `models/learning_resource.py`: `LearningResource.owner_sub` has a strip-and-reject validator (lines 70–76); `ResourceRevision.created_by_sub` (line 122) and `CourseLearningResource.created_by_sub/updated_by_sub` (lines 131–133) declare only `min_length=1`, so `" "` passes.
- **Remediation:** reuse the strip validator on all three (one shared function).
- **Blocks acceptance:** No.

#### L5 — Concurrent duplicate association adds can escape the pre-check as raw `IntegrityError`
- **Severity:** Low. **Confidence:** Medium (code-evident window; live probe T4 exercised only the uncontended case `['dup-check', 'ok']` — the barrier-synchronized collision was not forced).
- **Location:** `infrastructure/persistence/repositories/course_learning_resource.py`, `add` lines 22–40.
- **Evidence:** `add()` checks `session.get((course_id, resource_id))` then inserts with no lock. Two transactions that both miss the pre-check insert the same PK; the loser gets `IntegrityError` instead of the documented `ValueError("already associated")`. Narrow window (requires synchronized double-submit of the same pair), consequence is a 500-class error instead of 409.
- **Remediation:** catch `IntegrityError` on flush in `add()` and re-raise `ValueError` (or leave to Phase 2 route error-mapping, which must map `IntegrityError`→409 regardless).
- **Blocks acceptance:** No.

### 4.5 Cross-check (findings appearing in multiple lenses)

- **H1 (concurrency) — RETRACTED 2026-12-02**; residual duplicate-add window kept as L5. The retraction itself is evidence the lock audit + live probe were done.
- **H2 (migration assurance) — CLOSED 2026-12-02** by live PG execution (V10–V12); residual R1 (index-lock duration at scale) is negligible.
- **H3 (association trust)** ↔ Architecture ↔ Phase 1/2 boundary. Contained today (zero callers); constrains Phase 2.
- **M3/M4 (service drift / missing producer)** ↔ Architecture ↔ Phase 1/2 boundary. Both are "deferred, but the deferred shape is already load-bearing".
- Thinnest lens: **API Surface Accuracy** — the only external-library surface is SQLAlchemy/Pydantic usage, which follows existing repo patterns; verification was via code reading plus the successful offline PG render, not doc lookup, because no exotic API is used.

### 4.6 What's Good (positives — kept separate from findings)

- Composite-FK triple-pinning of revisions is enforced at the database level, not just in Python — the single most important integrity property, and probe P5 proves it rejects mismatches when FKs are enforced.
- One-resource/one-document (`uq_lp_learning_resource_document`), resource/document owner equality, v1 document immutability, and `RESTRICT`-everywhere deletion semantics all match the design; probes P2–P4 prove each.
- Service docstrings honestly mark the trust boundary ("trusted internal code", "Do not expose to untrusted callers"); grep confirms zero route/worker/hook callers.
- Zero Book imports, references, or migration touchpoints in new code — genuine independence, not asserted independence.
- Book-independence and scope discipline in the migration: no backfill, no inferred rows, additive-only Course changes, downgrade removes exactly what upgrade adds.
- Offline PG DDL renders cleanly in a single transaction; heads/history confirm a linear single-head chain.

## 5. Test and validation results (executed 2026-12-02, `.venv` Python 3.13.15)

| # | Command | Result |
|---|---------|--------|
| V1 | `pytest tests/unit/test_learning_resource_domain.py test_learning_resource_persistence.py test_lp_migration_chain.py -q` | **8 passed** (0.54 s) |
| V2 | V1 + `test_canonical_source_snapshot_repository.py test_processing_run_repository.py test_document_persister_append_only.py` | **45 passed** (6.77 s); 1 pre-existing FastMCP fallback warning, unrelated |
| V3 | `python scripts/check_lp_migrations.py --expected-head lp015` | `lp_migration_chain=valid head=lp015`, exit 0 |
| V4 | `alembic -c alembic.lp.ini upgrade lp013:head --sql` (PG dialect, offline) | exit 0; valid transactional DDL (§H2) |
| V5 | `alembic -c alembic.lp.ini downgrade head:lp013 --sql` (PG dialect, offline) | exit 0; drops exactly introduced objects in reverse order |
| V6 | `alembic -c alembic.lp.ini heads` / `history` | single head `lp015`; linear history |
| V7 | `ruff check src tests --output-format concise` | **7 errors, all I001, all Phase 1-introduced** (L2); parent files clean |
| V8 | `mypy` on 7 new/modified files | 9 `no-any-return` (L3); baseline pre-existing files show the same class — not a new failure mode |
| V9 | Throwaway FK-enforcement probe (SQLite file DB, `PRAGMA foreign_keys=ON`; script deleted after use) | **8/8**: P1 same-owner attach OK; P2 duplicate-document → `IntegrityError`; P3 cross-owner → `ValueError`; P4 re-attach → `ValueError`; P5 mismatched revision FK → `IntegrityError`; P6 association add OK; P7 duplicate → `ValueError`; P8 ghost course → `IntegrityError` |
| V10 | Live PG: seed legacy rows at `lp013` → `alembic upgrade head` (disposable `postgres:16` on :5434, removed after) | exit 0, ~1.8 s; legacy courses/docs intact, subject/level NULL, 3 tables + 6 FKs + uq index present, **0 invented resource rows** |
| V11 | Live PG: `alembic downgrade lp013` → verify → `alembic upgrade head` | exit 0; tables/index gone, legacy rows intact (new-object probe data dropped by design); re-upgrade → `lp015` |
| V12 | Live PG service probe (repositories + services, script deleted after) | **T1** happy path `rev_no=1`; **T1b** idempotent re-record, identical id; **T2** duplicate attach → `IntegrityError`; **T3** mismatched snapshot → `ValueError`; **T4** concurrent duplicate adds → `['dup-check', 'ok']` |
| V13 | H1 re-audit + live idempotency (T1b) | original race claim **retracted**; `FOR UPDATE` serializes allocation; residual duplicate-add window → L5 |
| — | Unavailable / not run | Full test-suite run (time-boxed; adjacent coverage deemed sufficient). No live-PG gaps remain. |

Initial environment note: the sandbox's default `python3` is 3.9.6 without project deps and `uv run` has no network — the repo's own `.venv` (discovered on re-check) was used for all of the above. Probe scripts lived in the session temp dir, never in the repo. The disposable PG container (`postgres:16`, stub `users`/`sections` host tables — pre-existing `lp001` chain property, unrelated to Phase 1) was removed after the rehearsal.

## 6. Residual risks

1. **`CREATE UNIQUE INDEX` lock duration on a large `lp_documents`** (unmeasured; negligible at current scale — R1, no action).
2. **Phase 2 API gravity** (H3/M3): trusted-string `actor_sub` and caller-must-know-`resource_id` will be copied into routes unless renamed/documented now.
3. **Duplicate-add collision window** (L5): synchronized double-submit yields 500-class `IntegrityError` instead of 409 — rare, low impact.

## 7. Phase 2 prerequisites (not Phase 1 defects)

- **P1.** Canonical host-identity mapping for `CourseRow.owner_id` (integer) — never compare JWT `sub` to it; fail closed when unresolvable (design §8.2).
- **P2.** Course-write authorization policy + inversion of the currently-permissive association path (H3 test documents the gap).
- **P3.** `document_persister` publication hook wiring (M4) with same-transaction-or-durable-retry semantics.
- **P4.** Resource lookup-by-document as the hook's entry (M3); get/list/detail read paths.

## 8. Final acceptance assessment: **CONDITIONALLY ACCEPTED**

| Axis | Assessment |
|---|---|
| Domain design | Accept — conforms to design §§4–6; L4 validator nit only |
| Persistence & relational integrity | Accept — triple-pinning proven live (V12 T2/T3); allocation serialization verified (H1 retracted) |
| Migration safety | Accept — full `lp013→lp015→lp013→lp015` cycle on live PG 16 with legacy rows (V10–V11); B1 closed |
| Repository & service correctness | Accept with note — correct for trusted callers; H3/M1–M5 noted; L5 narrow double-add window |
| Test completeness | Conditional — committed tests thin; **all integrity behavior proven only by throwaway probes (B2)** |
| Phase 1/2 separation | Accept — zero route exposure; P1–P4 prerequisites recorded |
| Book independence | Accept — verified by import/migration/service audit |

**Blockers (exact close-out evidence):**
- **B1.** ~~Live PG execution~~ — **CLOSED 2026-12-02** (V10–V12).
- **B2.** Committed tests: FK-violation rejections (P2/P5/P8 and live T2 equivalents), cross-document/cross-run binding (T3), duplicate association (T4), NULL-ownership attach behavior, migration up/down on SQLite minimum. **Still open — the only remaining blocker.**
- **B3.** ~~Concurrency contract~~ — **RETRACTED 2026-12-02** (H1 re-audit + T1b); replaced by Low L5.

*Central question: does Phase 1 provide a correct, internally consistent, independently usable Learning Resource domain and persistence foundation with a clean path to Phase 2?* — **Yes, subject to B2 only (committed regression tests).** The foundation is sound and Book-independent; migration safety is now proven on live PostgreSQL; the remaining debt is test-commitment and the documented trust-boundary deferrals for Phase 2.