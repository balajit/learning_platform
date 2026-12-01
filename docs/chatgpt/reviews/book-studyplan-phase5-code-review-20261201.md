# Book / Study Plan Phase 5 — Code Review

**Repository:** `balajit/learning_platform`  
**Branch:** `feat/book_study_plan_imprvmnt`  
**Reviewed head:** `a9fe5abae2fe9223e34f44c0cd8cde4bddb3dde5`  
**Base:** `main` (`ebbb9a33b66ea51dc39e5fb7814df9621bbdabdf`)  
**Scope:** Static source review against the requirements design and owner decisions.

## Findings

### P1 — Degraded module-only eligibility differs between plan generation and validation

- `src/learning_platform/stages/sequence_builder/sequencer.py:77-101` includes every MODULE node when no LESSON/TOPIC nodes exist, and also includes content-bearing COURSE nodes.
- `src/learning_platform/services/book_studyplan_integrity.py:184-196` accepts only content-bearing leaf MODULE units in degraded mode and excludes COURSE units.
- This contradicts `docs/chatgpt/decisions/book_studyplan_owner_decisions.md`: COURSE is never eligible by default, and only content-bearing MODULEs with no eligible teachable descendants may enter the explicit degraded mode.
- Consequence: a generated plan can contain COURSE or non-eligible/parent MODULE lessons that the validator rejects as `PLAN_UNIT_NOT_IN_BOOK`, marking readiness blocked even though generation completed.

**Recommendation:** Put degraded-mode eligibility in one shared function and use it in both generation and validation. Select only content-bearing MODULEs with no eligible LESSON/TOPIC descendants, exclude COURSE, and preserve an explicit degraded-mode marker. Add tests for content-bearing COURSE, contentless MODULE, parent/child MODULEs, and a valid leaf MODULE.

### P2 — A heading can override the title of a reliably mapped LearningUnit

- `src/learning_platform/stages/book_assembler/assembler.py:440-446` chooses the first page heading before `boundary.unit.title`, even when the lesson slice came from a reliable LearningUnit boundary.
- `tests/unit/test_book_assembler_boundaries.py:44-75` demonstrates the conflict: the reliable first unit is titled “First unit”, but its source nodes include the heading “Lesson Unit Two”; the test expects the Book lesson title to become “Lesson Unit Two”.
- The owner decision says reliable LearningUnit boundaries take precedence and headings are supporting title/label evidence. The current behavior preserves the unit ID mapping but can label that reliably mapped Book lesson with a contradictory heading.

**Recommendation:** When a reliable unit boundary exists, prefer its title unless the heading is corroborated as that unit's title; otherwise retain the unit title and emit a title-conflict diagnostic. Update the test to assert the intended conflict behavior.

## Positive observations

- Study Plan replacement is repository-owned, flushes without committing, deletes dependent rows in dependency-safe order, and has rollback/replacement coverage in `tests/unit/test_repositories.py`.
- The ORM and `lp008` migration declare the unique document constraint; a read-only duplicate preflight script is provided.
- Study Plan lesson objectives and prerequisites are exposed by the read route and default to empty arrays in the response schema.
- Integrity results are persisted per document and also attached to Book metadata/logged as a pipeline event.

## Verification limits

This was a static review of the branch source and tests. I did not execute the test suite. The commit workflow-run lookup returned no runs, so CI status was not independently verified. The implementation plan records local test and PostgreSQL qualification results, but those results were not rerun as part of this review.

## Overall assessment

The persistence and API portions align well with the agreed design. I would address the P1 degraded-eligibility mismatch before treating Book/Study Plan readiness as reliable. The P2 title precedence issue should also be corrected to honor the recorded boundary-resolution decision.

## Resolution

- **P1 resolved:** `select_plan_eligible_units()` is now shared by sequence generation and integrity validation. Normal eligibility is LESSON/TOPIC only; degraded mode accepts only content-bearing leaf MODULEs and always excludes COURSE units. Regression coverage verifies valid leaf modules, contentless modules, parent modules, and content-bearing courses.
- **P2 resolved:** Reliable LearningUnit titles now take precedence over conflicting heading text, and `UNIT_TITLE_CONFLICT` diagnostics preserve the discrepancy. Regression coverage verifies the unit title and diagnostic.
- **Verification:** Focused sequence, integrity, and assembler coverage passed `61 passed, 1 warning`; the broader relevant population passed `137 passed, 2 skipped, 1 warning`; Ruff check/format and diff checks passed.
