# Engineering Delivery Playbook

**Status:** Active working agreement  
**Owner:** User  
**Technical implementation lead:** ChatGPT  
**Validation execution:** Luna  
**Initial trial:** Learning Resource Phase 2, beginning with B0  
**Scope:** Engineering work in `learning_platform` and explicitly authorized integration repositories

## 1. Purpose

Deliver engineering changes in small, independently reviewable increments while reducing long tool cycles, context loss, rework, and validation latency. The playbook makes ownership, authorization gates, evidence, and task duration explicit.

The playbook is itself subject to verification. Learning Resource Phase 2 B0 is the first trial: it tests whether the process produces a reliable baseline, bounded findings, explicit gates, and usable time records without making production changes.

## 2. Roles and decision rights

| Activity | Accountable owner |
|---|---|
| Problem understanding and source investigation | ChatGPT |
| Architecture and detailed design | ChatGPT |
| Adversarial design review | ChatGPT |
| Scope, product, architecture, and implementation authorization | User |
| Source-code implementation | ChatGPT |
| Test strategy and test-case design | ChatGPT |
| Test/lint/migration/runtime command execution | Luna |
| Failure triage and source remediation | ChatGPT |
| Independent review of the implementation and evidence | ChatGPT |
| Validation adjudication and certification recommendation | ChatGPT |
| Acceptance of major gates and scope changes | User |

**Luna is a validation agent, not the implementation agent.** Luna executes explicitly prescribed validation commands against an exact commit and reports raw results. Luna does not implement, refactor, decide architecture, change tests to make them pass, or silently modify the worktree. If a validation task discovers a defect, Luna reports it; ChatGPT investigates and implements the fix.

ChatGPT must not claim to have executed tests, migrations, or runtime checks unless it actually did so. Luna-reported results must be attributed to Luna and tied to the exact tested commit and environment.

## 3. Mandatory engineering lifecycle

Substantial work follows these stages in order:

1. **Understand** — inspect current source, runtime evidence, repository state, dependencies, prior decisions, and actual consumers.
2. **Design** — define behavior, boundaries, invariants, contracts, persistence, transactions, failure handling, and compatibility.
3. **Challenge** — adversarially test the design against security, concurrency, idempotency, data integrity, lifecycle, operational, and negative-path cases.
4. **Approve** — present bounded scope, trade-offs, acceptance criteria, and unresolved owner decisions. Obtain explicit user authorization before implementation.
5. **Implement** — ChatGPT makes the smallest coherent change, with tests and documentation appropriate to the slice.
6. **Verify** — Luna runs the agreed commands against the exact commit; ChatGPT reviews source and evidence, adjudicates results, and closes or reopens findings.

A request to investigate, design, document, or certify does not authorize production implementation. A prior phase's approval does not authorize a later phase.

## 4. Small-batch delivery model

### 4.1 Slice size

- One slice delivers one bounded engineering outcome or closes one principal invariant.
- Prefer a change that can be understood, implemented, reviewed, and focused-tested in one short cycle.
- Keep a slice to one logical commit where practical. Split unrelated concerns.
- Do not accumulate a large uncommitted working tree.
- Avoid broad refactors, speculative abstractions, and opportunistic cleanup.
- When a task reveals a new architectural decision, stop and return to Design/Challenge rather than delegating the decision to an agent.

### 4.2 Slice contract

Before implementation, record:

- Slice ID and title.
- Problem statement and observed current behavior.
- Source files/packages expected to change.
- Explicit in-scope and out-of-scope behavior.
- Invariants and API/persistence contracts.
- Failure and negative-path expectations.
- Tests and evidence required.
- Dependencies, blockers, and owner decisions.
- Acceptance criteria.
- Estimated effort, recorded before work starts.

### 4.3 Implementation checkpoints

- Refresh branch and HEAD before editing.
- Inspect only the source ranges and related tests needed for the slice.
- Implement the approved boundary.
- Run any checks genuinely available to ChatGPT; report them accurately.
- Commit a coherent slice and record its SHA.
- Hand Luna exact commands, environment assumptions, and target SHA.
- Do not start the next dependent slice until validation is adjudicated or an explicit risk acceptance is recorded.

If tool limits or context constraints interrupt work, stop at the last verified commit. Resume by reading the slice record and refreshing repository HEAD; do not reconstruct state from memory or repeat already verified work.

## 5. Validation levels

| Level | Purpose | Typical evidence | When |
|---|---|---|---|
| L0 — Static slice review | Inspect changed source, contracts, and negative paths | Source review, diff, static invariants | Every slice |
| L1 — Focused validation | Prove the changed behavior | Targeted unit/API tests, focused lint/type checks | Every implementable slice |
| L2 — Component regression | Detect adjacent regressions | Package/component test clusters | Component completion |
| L3 — Phase regression | Verify the integrated phase | Agreed phase test suite and migration checks | Phase milestone |
| L4 — Environment validation | Verify real infrastructure behavior | PostgreSQL, multi-process, auth provider, deployment-like integration | When architecture depends on it |

Validation reports must distinguish:
- executed by Luna, with exact command, commit, environment, duration, and raw result;
- executed by ChatGPT, with exact command and environment;
- static inspection only;
- inferred or unverified behavior;
- blocked checks and why they were blocked.

A passing focused suite is not proof of untested integration behavior. A migration test on SQLite is not PostgreSQL evidence. A reported result without an exact SHA is supporting evidence, not exact-head certification.

## 6. Time and throughput measurement

Time is captured per work item, not only per phase. The goal is to understand actual effort, elapsed latency, validation turnaround, and rework so future estimates become evidence-based.

### 6.1 Required time fields

Each work item records:

| Field | Meaning |
|---|---|
| `task_id` | Stable identifier, e.g. `B0-03` |
| `estimate_minutes` | Estimate recorded before starting |
| `started_at` | Start timestamp in ISO 8601 with timezone |
| `completed_at` | Completion timestamp in ISO 8601 with timezone |
| `active_minutes` | Focused engineering effort; do not count unattended waiting |
| `blocked_minutes` | Time blocked on missing access, decisions, tools, or dependencies |
| `validation_wait_minutes` | Time waiting for Luna or infrastructure validation |
| `elapsed_minutes` | Wall-clock interval from start to completion |
| `rework_minutes` | Effort spent correcting defects or revisiting prior work |
| `result` | Completed, blocked, partial, or cancelled |
| `notes` | Interruptions, tool failures, scope changes, and measurement confidence |

Use UTC timestamps where possible; preserve timezone offsets when a local timestamp is used. Never present active effort as precisely measured if it was estimated retrospectively. Mark such values as estimates and explain the method.

### 6.2 Measurement rules

1. Record the estimate before starting the task to avoid hindsight bias.
2. Start and stop the task clock at the work-item boundary.
3. Track active effort separately from wall-clock elapsed time.
4. Record blocked and validation wait separately; do not inflate active effort with idle time.
5. Record rework against the originating slice when possible, and identify the defect/finding that caused it.
6. Capture Luna's test execution duration separately from ChatGPT implementation/review effort.
7. If a task is interrupted, record a pause/resume interval rather than treating the entire interval as active effort.
8. If precise timers are unavailable, use timestamped work-log entries and label active effort as an estimate.
9. Do not optimize for a shorter number at the expense of correctness or evidence quality.

### 6.3 Metrics to review after each phase

- Estimate error: actual active effort versus original estimate.
- Elapsed/active ratio: wait and interruption burden.
- Validation turnaround: Luna handoff to result.
- Rework rate: corrective effort relative to total active effort.
- Slice throughput: accepted slices per week and median elapsed time.
- Defect escape rate: issues discovered after a slice was marked complete.
- Tool-cycle overhead: retries, failed calls, context reconstruction, and repeated inspection.

Use these metrics to improve planning, batching, and test selection. Do not use a single task's duration as a universal estimate.

## 7. Work-item record template

Copy this block into the phase status/evidence document for each slice.

```yaml
task_id: ""
title: ""
phase: ""
owner:
  implementation: ChatGPT
  validation: Luna
estimate_minutes: null
started_at: null
completed_at: null
active_minutes: null
active_minutes_method: measured | estimated | unavailable
blocked_minutes: 0
validation_wait_minutes: 0
elapsed_minutes: null
rework_minutes: 0
result: planned | in_progress | completed | blocked | partial | cancelled
commit_sha: null
validation:
  executor: Luna | ChatGPT | none
  commands: []
  environment: null
  result: not_run
  duration_seconds: null
notes: ""
```

## 8. Required slice closeout

Every completed implementation slice closes with:

1. **Inspected:** files, symbols, prior decisions, and repository baseline.
2. **Designed/decided:** behavior and rationale.
3. **Changed:** exact files and commit SHA.
4. **Validated:** exact commands, executor, environment, duration, and raw results.
5. **Established:** what the evidence proves.
6. **Unverified:** checks not run, assumptions, and limitations.
7. **Risks/blockers:** remaining issues and required decisions.
8. **Time:** estimate, active effort, elapsed time, blocked/waiting time, validation duration, and rework.

Documentation must be updated as part of the slice closeout, not deferred to an end-of-phase reconciliation. The recommendation ledger remains the durable index of findings and dispositions; designs, reviews, implementation instructions, and validation reports remain in their respective `docs/chatgpt/` areas.

## 9. Repository and scope controls

- Preserve approved architecture and prior owner decisions unless new evidence justifies reopening them.
- No merge, deployment, production migration, or production data operation without explicit authorization.
- Do not infer identity, ownership, tenant, or migration disposition from email, names, paths, filenames, or caller-supplied values.
- Do not log secrets, bearer tokens, session IDs, source bytes, or private document text.
- Cross-repository changes require explicit inclusion in the approved slice.
- A design document is not implementation authorization.
- A test report is not proof beyond the exact tested source, environment, and assertions.
- Keep Book behavior independent unless the user explicitly authorizes a change to it.

## 10. Phase B as the playbook trial

Learning Resource Phase 2 is the first real-world application of this playbook.

- **B0 — Baseline/prerequisite certification:** read-only investigation and evidence report. No application code, schema, migration, route, or data changes. ChatGPT performs investigation, analysis, adversarial review, and certification recommendation. Luna may run only explicitly requested validation commands.
- **B1 onward:** each implementation stage is separately designed, challenged, bounded, and authorized by the user. ChatGPT implements; Luna validates. A B0 result does not authorize B1 or any Phase B production implementation.
- Record time at the work-item level from B0 onward. Review the playbook after B0 and after the first two implementation slices. Change the process only when the trial produces evidence for a useful improvement.

B0 tests the process on a real cross-repository dependency problem: whether the work can be decomposed, timed, evidenced, and stopped cleanly when prerequisites are unresolved. The quality gate is correctness and traceability, not merely speed.

## 11. Initial improvement hypotheses

The first trial should test these hypotheses rather than treat them as facts:

- Bounded source inspection reduces repeated context loading.
- One invariant per slice reduces review and remediation complexity.
- Focused validation before phase regression shortens feedback cycles.
- Exact commit handoffs reduce ambiguity about what was tested.
- Per-task time records expose whether delay comes from implementation, tool latency, validation queues, blocked decisions, or rework.
- Incremental ledger/status updates reduce expensive end-of-phase reconciliation.

At the end of B0, record which hypotheses are supported, contradicted, or not yet measurable.
