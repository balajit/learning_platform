# Learning Resource Phase 1 — Validation Evidence

**Scope:** Validation evidence for the Phase 1 implementation (branch `feat/learning_resource_design`, implementation commit `31a86b1`), supporting the adversarial review in `docs/chatgpt/reviews/learning_resource_phase1_adversarial_review.md`.
**Date executed:** 2026-12-02. **Author:** review session (no code changes made at any point).
**Constraint on this document:** it records evidence only. It does not modify code, conclusions, or ledgers.

## 1. Environment

| Item | Detail |
|---|---|
| Host | macOS (darwin, aarch64); worktree `/Users/rthumm200/workspace/apps/master-it-base/learning_resource/learning_platform` |
| Interpreter used | Repo `.venv`, Python **3.13.15** (`.venv/bin/python`) — used for every command below |
| Interpreters rejected | Sandbox `python3` is 3.9.6 with no project deps (`sqlalchemy`/`pydantic`/`pytest` absent); `uv run` unusable (no DNS/network egress — `pypi.org` unresolvable) |
| Docker | 29.10.1; images cached locally (`postgres:16`, `pgvector/pgvector:pg16`); no pulls needed |
| PostgreSQL | Disposable `postgres:16` container `lr-phase1-review-pg`, port **5434** (host), DB `learning_platform_testing`, user `postgres_user`. Port 5433 (repo convention) was already bound in this environment and was deliberately left alone. Container **removed after the rehearsal** |
| PG client libs | `asyncpg` (from `.venv`), `asyncpg`-dialect Alembic URL `postgresql+asyncpg://…` |

## 2. Committed test suites executed (in-repo, rerunnable)

### V1 — Focused Phase 1 tests: 8 passed
```
.venv/bin/python -m pytest tests/unit/test_learning_resource_domain.py \
  tests/unit/test_learning_resource_persistence.py \
  tests/unit/test_lp_migration_chain.py -q
```
Result: **8 passed in 0.54 s** (1 pre-existing FastMCP `request_ctx` fallback warning, unrelated to Phase 1). Covers: tag normalization/trimming, blank-title rejection, 31-tag rejection, metadata-patch contract, revision field requirements, course-role bound, SQLite create/read/update/associate happy path, single-head chain assertion.

### V2 — Focused + adjacent regression: 45 passed
V1 plus `test_canonical_source_snapshot_repository.py`, `test_processing_run_repository.py`, `test_document_persister_append_only.py`. Result: **45 passed in 6.77 s**. Rationale: these three suites cover the exact upstream objects Phase 1 pins (snapshot identity, run identity, append-only publication) — the closest in-repo regression net for the new FK graph.

### V3 — Migration chain static check: exit 0
```
.venv/bin/python scripts/check_lp_migrations.py --expected-head lp015
→ lp_migration_chain=valid head=lp015
```

## 3. Migration evidence (Alembic `lp015`)

### V4/V5 — Offline PostgreSQL DDL render: exit 0
```
DATABASE_URL=postgresql://… .venv/bin/python -m alembic -c alembic.lp.ini upgrade lp013:head --sql
DATABASE_URL=postgresql://… .venv/bin/python -m alembic -c alembic.lp.ini downgrade head:lp013 --sql
```
Upgrade renders one transaction: 2 nullable `ADD COLUMN`s, `CREATE UNIQUE INDEX`, 3 tables with all 6 FKs (`RESTRICT`/`CASCADE` as designed), `tags JSON DEFAULT '[]'`, check constraints, `alembic_version_lp` stamp. Downgrade drops exactly the introduced objects in reverse order. `heads` → single `lp015`; `history` linear (V6).

### Pre-existing chain property discovered (not Phase 1)
`lp001` FKs reference host-schema tables `users(id)` and `sections(id)`, which do not exist in a fresh DB (`relation "users"/"sections" does not exist` on `upgrade` from base). Rehearsal used minimal stubs (`users(id SERIAL PK)`, `sections(id SERIAL PK)`); the team's `learning_platform_testing` DB carries the real tables. This predates Phase 1 and is unaffected by it.

### V10 — Live upgrade `lp013 → lp015` with legacy rows: exit 0 (~1.8 s)
Seeded at `lp013`: 2 `lp_courses` (integer `owner_id=42`; NULL `owner_id`), 3 `lp_documents` (`owner_sub='owner1'`; explicit NULL; column-default), 1 published run + snapshot + current-run pointer + artifact. (First two seed attempts failed on pre-existing NOT NULL columns — `lp_courses.number_of_credits/difficulty/status`, `lp_documents.source` — and were corrected; no schema issue.) Post-upgrade verified: legacy rows intact with `subject`/`level` NULL; 3 new tables, 6 FKs, uq index present; **0 invented resource rows** (no backfill, as designed).

### V11 — Live downgrade + re-upgrade: exit 0
`downgrade lp013`: new tables/index gone, legacy rows intact (probe-created resource data dropped by design — downgrade removes only `lp015` objects). Re-`upgrade head` → `lp015`. Full `lp013→lp015→lp013→lp015` cycle green.

## 4. Negative-path probes (throwaway scripts, NOT committed)

Both probe scripts lived in the session temp dir and were deleted after use. They are evidence, not regression coverage — committing equivalents is blocker **B2** in the adversarial review.

### V9 — SQLite FK-enforcement probe: 8/8 (`PRAGMA foreign_keys=ON`, file DB)
| ID | Action | Established |
|---|---|---|
| P1 | Create resource + attach same-owner document | Happy-path attach works |
| P2 | Attach same document to a second resource | Rejected — `IntegrityError` from `uq_lp_learning_resource_document` (one-doc-one-resource at DB level) |
| P3 | Attach cross-owner document | Rejected — `ValueError` (Python owner check) |
| P4 | Re-attach a different document to an attached resource | Rejected — `ValueError` (v1 immutability) |
| P5 | Raw `ResourceRevisionRow` insert with mismatched document/run/snapshot | Rejected — `IntegrityError` (composite FK triple-pinning enforced) |
| P6 | Course association add | Works |
| P7 | Duplicate association add | Rejected — `ValueError` (pre-check) |
| P8 | Association row with ghost course id | Rejected — `IntegrityError` (FK) |

### V12 — Live PostgreSQL service probe: 5/5 (disposable PG 16, deleted after)
| ID | Action | Established |
|---|---|---|
| T1 | `create_resource` → `attach_document` → `record_published_snapshot` via services | End-to-end happy path, `revision_number=1` |
| T1b | Re-record same run/snapshot | Idempotent — identical row id returned, still `rev_no=1` (also underpins the H1 retraction: no duplicate allocation) |
| T2 | Attach already-attached document to a second resource | `IntegrityError` — PG enforces `uq_lp_learning_resource_document` |
| T3 | `record_published_snapshot` with a mismatched snapshot id | `ValueError` ("Published run does not select the supplied source snapshot") — service guard precedes the DB |
| T4 | Two concurrent duplicate association adds (separate sessions, `asyncio.gather`) | `['dup-check', 'ok']` — pre-check won uncontended; the barrier-synchronized collision window (→ raw `IntegrityError` instead of `ValueError`) was not forced; kept as Low finding L5 |

## 5. Static analysis (executed, findings in review L2/L3)

- **V7 Ruff:** `ruff check src tests` → **7 errors, all I001 import-sort, all in Phase 1-touched files** (4 new modules, 1 new test, 2 modified `__init__` re-export blocks). Parent-commit versions of both `__init__` files check clean — the change set introduces all 7. All auto-fixable.
- **V8 Mypy (strict):** 7 new/modified files → 9 `no-any-return` errors (`return await self._session.get/…`). Baseline probe on pre-existing `repositories/document.py` + `repositories/sequence.py` → 9 errors of the same and other classes. Root cause is `BaseRepository._session: Any`; mypy-strict is not green repo-wide independent of Phase 1 — recorded as informational, not a defect.

## 6. Limitations, skipped tests, and failures

1. **Full test-suite run:** not executed (time-boxed; adjacent coverage in V2 deemed sufficient for a review task).
2. **Synchronized double-add collision (L5):** not forced — requires barrier-synchronized transactions; the uncontended outcome (T4) is recorded instead.
3. **`CREATE UNIQUE INDEX` lock duration at scale:** unmeasured; negligible at current table sizes (residual risk R1).
4. **Seed-script failures (2):** initial legacy-row inserts hit pre-existing NOT NULL columns (`lp_courses.number_of_credits/difficulty/status`, `lp_documents.source`); corrected by supplying values. Probe-harness failures (3): `MissingGreenlet` from accessing expired ORM attributes across rollback, and aiosqlite pragma-via-`execute` — all harness bugs, fixed in the throwaway scripts, none implicating product code. (One harness pattern is worth noting for future test authors: capture ORM ids into locals before rollback/commit; implicit lazy refresh does not work on async sessions.)
5. **Network:** no egress (DNS unresolvable) — `uv`/pip installs, `git push`, and any hosted-PG option were unavailable; all work used cached Docker images and the repo `.venv`.
6. **Port 5433:** already bound in this environment; rehearsal used :5434 and left :5433 untouched.

## 7. Committed vs throwaway — read this before citing evidence

- **Committed and rerunnable (regression value):** V1, V2, V3 — 8 + 45 + chain check. These are thin: happy-path only, SQLite-only, no negative cases.
- **Throwaway but executed (evidentiary value only):** V4–V6 (offline renders), V9 (P1–P8), V10–V12 (live PG cycle + T1–T4), V13 (lock re-audit). Scripts and containers were deleted/removed; none of this protection exists in the repo.
- **The gap between the two lists is exactly blocker B2** in the adversarial review: commit equivalents of P2/P5/P8, T2/T3, T4, NULL-ownership attach behavior, and migration up/down coverage (SQLite minimum).

## 8. Relationship to the adversarial review

This document is the evidence companion to `docs/chatgpt/reviews/learning_resource_phase1_adversarial_review.md` (verdict: **CONDITIONALLY ACCEPTED**). Its results closed or reshaped three review items: **B1 closed** (V10–V12: live PG 16 upgrade/downgrade with legacy rows), **B3 retracted** (V13 + T1b: `FOR UPDATE` serializes allocation; residual window kept as L5), **L2/L3 confirmed** (V7/V8). The outstanding item this document does *not* close is **B2 — committed regression tests**; §7 above defines precisely what must be committed to close it.
