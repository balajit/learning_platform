# Engineering Delivery Playbook

**Status:** Normative delivery process  
**Owner:** User (scope and decision authority)  
**Technical lead:** ChatGPT (investigation, design, implementation, review, and evidence adjudication)  
**Validation agent:** Luna (test, lint, migration, and runtime command execution only)  
**Initial pilot:** Learning Platform Phase B  
**Effective date:** 2026-12-04

---

## 1. Purpose

This playbook defines a small-batch engineering process intended to improve delivery velocity without weakening architectural quality, scope control, or evidence standards.

The process is designed to:
- keep each engineering cycle small enough to investigate, implement, and review reliably;
- reduce long tool and context cycles, repeated repository reads, and large unreviewable diffs;
- make implementation ownership unambiguous;
- separate implementation from independent validation;
- capture task-level time so estimates, actual effort, waiting, and rework can be compared;
- preserve durable design decisions, findings, and validation evidence.

This playbook governs engineering work in `learning_platform`. It does not itself authorize application changes, migrations, merges, deployments, or production operations.

## 2. Roles and decision rights

| Activity | Owner | Responsibility |
|---|---|---|
| Problem framing and source investigation | ChatGPT | Inspect actual source, callers, runtime evidence, tests, migrations, and prior decisions |
| Architecture and detailed design | ChatGPT | Define contracts, invariants, data model, workflows, transaction boundaries, failure handling, and alternatives |
| Adversarial design review | ChatGPT | Challenge the design before implementation; identify security, concurrency, compatibility, and operational defects |
| Scope, product, architecture, and implementation authorization | User | Approve or reject material decisions and bounded implementation slices |
| Source-code implementation | **ChatGPT** | Implement the approved scope directly; maintain traceability to requirements and tests |
| Test strategy and test design | ChatGPT | Define focused, negative-path, integration, concurrency, migration, and regression tests |
| Test/validation execution | **Luna** | Execute explicitly assigned tests, lint, migration, and runtime commands against the exact SHA; report raw results, environment, and duration |
| Failure investigation and remediation | ChatGPT | Diagnose failures, inspect actual code, implement corrections, and request targeted reruns |
| Independent implementation review | ChatGPT | Review the resulting diff and exact commit against the approved design |
| Evidence adjudication and closure recommendation | ChatGPT | Distinguish verified facts from reports, static inspection, and unresolved assumptions |
| Phase acceptance | User | Accept or reject the completion/certification recommendation |

**Luna is validation-only.** Luna executes explicitly assigned validation commands; it does not own source investigation/certification, design, implementation, architecture decisions, or remediation. ChatGPT investigates and reviews source, designs and implements approved scope, adjudicates results, and prepares certification recommendations.

## 3. Mandatory delivery lifecycle

Every substantial change follows these stages in order.

### Stage 1 — Understand

ChatGPT establishes the actual baseline before proposing a change.

Required work, as applicable:
- confirm repository, branch, and exact starting commit;
- inspect relevant source, callers, package boundaries, migrations, tests, and configuration;
- read the canonical design, implementation plan, findings, and decision ledger;
- establish current behavior and distinguish it from intended behavior;
- identify dependencies, external-system boundaries, and unavailable runtime evidence;
- identify what is already implemented and what remains open.

**Exit condition:** a concise baseline record states the observed behavior, affected files/components, constraints, known defects, and unresolved facts.

### Stage 2 — Design

ChatGPT produces a bounded design for the next slice, not an entire phase unless the user requests that level of design.

The design covers relevant items:
- component responsibilities and API/service contracts;
- domain invariants and lifecycle transitions;
- persistence schema, constraints, and migration behavior;
- transaction and consistency boundaries;
- concurrency, idempotency, retries, and partial failures;
- authentication, authorization, tenant isolation, and provenance;
- compatibility and operational observability;
- positive, negative, and failure-injection tests.

**Exit condition:** the slice has one clear outcome, explicit invariants, a defined change boundary, and testable acceptance criteria.

### Stage 3 — Challenge

ChatGPT performs an adversarial review before implementation.

Challenge at least:
- whether the proposed boundary is the smallest useful change;
- whether an existing service/repository contract is being bypassed;
- whether authorization is checked before reads and writes;
- whether identifiers and provenance can be confused or forged;
- whether retries, duplicate requests, races, and partial failures are safe;
- whether schema changes preserve required legacy data and migration reversibility;
- whether tests could pass while the important invariant remains broken;
- whether simpler alternatives meet the same requirement.

Unresolved architectural or security defects block implementation.

### Stage 4 — Approve

The user approves the bounded implementation slice.

Approval must identify or clearly imply:
- the slice/outcome authorized;
- the relevant design version or decision;
- the allowed package/file and migration boundary;
- material exclusions;
- whether source changes, migration authoring, and test changes are authorized.

A request to investigate, review, design, document, or prepare a plan is not automatically implementation authorization. Authorization for one slice does not authorize adjacent slices, host-repository changes, deployment, merge, or production migration.

### Stage 5 — Implement

ChatGPT implements the approved slice.

Implementation rules:
- one logical outcome per slice and preferably one focused commit;
- keep diffs small and cohesive;
- follow existing repository conventions unless the approved design changes them;
- do not silently broaden scope or introduce unrelated refactoring;
- add or update tests with the implementation;
- preserve traceability from each requirement to code and tests;
- inspect the exact diff after every commit;
- record the exact resulting commit SHA;
- do not force-update a branch or overwrite concurrent work;
- when using remote Git operations, verify the branch head before writing and use an expected-head/lease check where supported.

If the design proves wrong during implementation, stop, document the evidence, and return to Design/Challenge. Do not improvise an unapproved architectural change.

### Stage 6 — Validate

Luna executes the agreed validation commands against the exact commit SHA.

A validation request must specify:
- exact commit SHA and branch;
- exact commands, in execution order;
- environment and required services/fixtures;
- expected outcomes and any known warnings;
- whether the working tree must be clean;
- required raw output or concise command-by-command results.

Luna reports:
- commit SHA actually tested;
- environment and dependency/service versions;
- exact commands;
- pass/fail and counts;
- warnings, skips, xfails, and collection errors;
- any deviations from the requested commands;
- working-tree status.

A listed test is not executed evidence. A reported pass is attributed to Luna unless ChatGPT actually executed it.

### Stage 7 — Adjudicate and close

ChatGPT independently:
- inspects the exact implementation diff and resulting source;
- checks each acceptance criterion against code and test evidence;
- verifies that validation ran against the intended commit;
- investigates failures and implements approved fixes;
- requests targeted Luna reruns after remediation;
- records residual risks and unverified assumptions;
- updates the durable findings, design, validation, and status artifacts.

The slice closes only when its acceptance criteria are satisfied or the user explicitly accepts documented residual risk.

## 4. Small-batch sizing and operating limits

A slice should deliver one principal invariant or one coherent user-visible capability. Examples:
- one repository contract and its persistence tests;
- one lifecycle transition and its negative-path tests;
- one authorization policy and its isolation tests;
- one migration plus its upgrade/downgrade rehearsal;
- one publication hook and its idempotency tests.

Avoid combining unrelated concerns merely to reduce the number of commits.

Default operating limits:
- one bounded outcome per implementation cycle;
- target 1–3 production source files plus directly related tests where practical;
- target 2–4 related repository operations per tool batch;
- inspect only the relevant source ranges unless broader context is necessary;
- avoid fetching entire large files repeatedly;
- do not run large parallel repository writes;
- prefer focused tests first, then component and phase regression;
- stop and checkpoint when the task is blocked or the available context/tool budget is becoming unreliable.

These are heuristics, not reasons to split a transactionally inseparable change. The design determines the correct atomic boundary.

### Validation levels

| Level | Purpose | Typical evidence |
|---|---|---|
| L1 — Slice | Fast feedback on the changed behavior | Focused unit/service/API tests, lint, type checks |
| L2 — Component | Detect adjacent regressions | Package or component suite, persistence tests |
| L3 — Phase | Confirm integrated behavior | Relevant phase regression suite, authorization/isolation tests |
| L4 — Environment | Validate infrastructure-dependent behavior | PostgreSQL migrations, concurrency, external integration, end-to-end workflows |

Run the lowest-cost meaningful level first. L4 work is required when the invariant depends on a real database, concurrency, or external system. Passing L1 does not imply L2–L4 passed.

## 5. Time and effort measurement

Time is captured for **every task**, not only for the overall phase. The goal is to improve future estimates and identify investigation, implementation, validation, tool, waiting, and rework bottlenecks.

### 5.1 What to record

For each task, record:

| Field | Meaning |
|---|---|
| Task ID | Stable identifier within the slice |
| Task description | Specific outcome, not a vague activity |
| Owner | ChatGPT, Luna, or User |
| Estimate | Expected active effort before starting; record the estimate once |
| Start (UTC) | Actual start timestamp |
| End (UTC) | Actual completion or pause timestamp |
| Active effort | Time actively spent performing the task |
| Elapsed time | Wall-clock time from start to end |
| Waiting/blocked time | Time waiting for approval, tools, environment, external dependency, or another agent |
| Rework time | Time spent correcting an earlier attempt or finding |
| Result | Completed, blocked, failed, deferred, or cancelled |
| Evidence | Commit, file, test output, review, or decision reference |

Record timestamps in ISO 8601 UTC, for example `2026-12-04T14:05:00Z`. Do not invent retrospective precision. If exact start/end times were not captured, mark them as estimated or unavailable and state the basis.

### 5.2 Timing rules

- **Active effort** and **elapsed time** are separate measures. Do not treat elapsed time as engineering effort.
- Waiting for Luna, user approval, CI, or an unavailable environment is recorded as waiting/blocked time, not active implementation time.
- Tool execution time is included in elapsed time; record it separately when measurable and material.
- If a task is paused, close the current timing interval and create a new interval on resume. Do not count the pause as active effort.
- Record rework against the task that caused it and link the originating finding/defect where possible.
- Estimates are not rewritten after completion. Record estimate changes as new estimates with a reason.
- Capture task timing when the task starts and ends; do not reconstruct it from memory at phase close.

### 5.3 Slice-level metrics

At slice close, summarize:
- total estimated active effort;
- total actual active effort;
- total elapsed calendar time;
- total blocked/waiting time;
- total rework effort;
- ChatGPT implementation/review effort;
- Luna validation effort;
- number of implementation commits;
- number of validation cycles and failed reruns;
- estimate-to-actual ratio;
- primary delay/rework causes.

Use the accumulated data to improve estimates and process decisions. Do not optimize for raw speed at the expense of correctness or by omitting necessary validation.

## 6. Required records and repository artifacts

Keep the repository as the durable source of truth. Use the existing documentation conventions:

| Artifact | Purpose |
|---|---|
| `docs/learning_platform_Arch_Eng_Recommendations.md` | Durable recommendation/finding ledger: severity, status, rationale, references, and closure evidence |
| `docs/chatgpt/designs/` | Canonical technical designs and approved invariants |
| `docs/chatgpt/reviews/` | Detailed adversarial findings, root causes, affected components, and evidence |
| `docs/chatgpt/implementation/` | Bounded implementation instructions, delivery plans, and this playbook |
| `docs/chatgpt/validation/` | Baselines, exact commands, results, evidence, timing, residual risks, and qualification |
| `docs/chatgpt/ideas/ledger.md` | Cross-cutting ideas and disposition |

Do not duplicate the same canonical decision across multiple documents. Link to the canonical source and update status/evidence in the appropriate ledger.

### 6.1 Slice record template

Create one concise record per slice, in the relevant implementation or validation folder. Use a stable slice identifier.

```markdown
# Slice <ID> — <outcome>

- Status:
- Phase:
- Design reference:
- Authorized scope:
- Starting branch / SHA:
- Resulting commit SHA:
- Owner: ChatGPT implementation lead
- Validator: Luna
- Start / end (UTC):

## Outcome and invariants
- ...

## Files changed
- ...

## Acceptance criteria
- [ ] ...

## Time log
| Task | Owner | Estimate | Start UTC | End UTC | Active | Elapsed | Waiting | Rework | Result |
|---|---|---:|---|---|---:|---:|---:|---:|---|

## Validation
| Command | Commit SHA | Environment | Result | Evidence |
|---|---|---|---|---|

## Review and disposition
- What was inspected:
- What changed:
- What the evidence proves:
- What was not tested:
- Residual risks / blockers:
- Closure decision:
```

## 7. Phase B pilot

Phase B is the first pilot for this playbook. The pilot is intended to test whether small, independently reviewable slices and task-level timing improve predictability and reduce rework.

### 7.1 Phase B scope baseline

**Hard repository boundary: `learning_platform` only.** All Phase B investigation, design, implementation, tests, validation, and acceptance criteria are confined to this repository. Do not inspect, analyze, modify, or create dependencies on a host application or another repository. Do not treat host integration, host authentication, host Course mapping/provisioning, host database state, or host consumers as Phase B prerequisites or blockers.

The LP code may expose provider-neutral interfaces and documented integration seams, but Phase B work must validate LP's own contracts and behavior without requiring a particular external caller. If an external integration concern is raised, exclude it from the Phase B workstream and seek separate explicit authorization before opening another scope.

The Phase A certification record defines Phase B as the deferred Learning Resource lifecycle work:
- Resource-parented source upload and persistence;
- CanonicalDocument child linkage;
- initial processing and reprocessing orchestration;
- processing-run provenance;
- ResourceRevision publication from the exact canonical snapshot;
- publication retry and recovery/reconciliation.

Phase A is certified for development scope. Phase B was recorded as not started and not authorized at the time of that certification. The Phase 2 staged plan also contains earlier authentication/authorization work and boundaries; those must not be conflated with this Phase B lifecycle scope.

Before any Phase B source change, ChatGPT must reconcile the Phase B lifecycle scope against the current canonical design and the current branch. In particular, verify that Phase A certification and the current code provide the prerequisites, and identify any stale or superseded Phase 2 plan language.

### 7.2 Pilot sequence

The pilot is intentionally incremental:

| Pilot slice | Intended outcome | Exit evidence |
|---|---|---|
| B0 — Readiness and baseline | Reinspect current branch/source; reconcile Phase A status, canonical lifecycle design, document pipeline, persistence, and publication boundary; enumerate blockers | Baseline report, dependency map, unresolved decisions, and proposed slice order |
| B1 — Lifecycle contract | Define Resource ↔ CanonicalDocument ↔ processing run ↔ canonical snapshot ↔ ResourceRevision identity and lifecycle invariants | Approved detailed design and adversarial review |
| B2 — Persistence boundary | Implement only the approved minimal schema/repository contract for Resource-parented source and document linkage | Migration/repository tests, legacy preservation evidence, and exact diff review |
| B3 — Upload and attachment | Implement one authorized, idempotent Resource source-upload workflow | API/service tests for authorization, validation, duplicate requests, storage failure, and transaction recovery |
| B4 — Processing orchestration | Implement one bounded enqueue/status/retry contract with immutable provenance | Failure-injection, idempotency, duplicate/concurrent request, and run-correlation tests |
| B5 — Snapshot publication | Integrate ResourceRevision creation at the durable canonical snapshot publication boundary | Exact source/document/run/snapshot identity tests, duplicate-delivery tests, and atomicity/reconciliation evidence |
| B6 — Adversarial acceptance | Review the integrated Resource lifecycle and run relevant regression/environment validation | Evidence-based acceptance report and residual-risk disposition |

This table is a proposed pilot decomposition, not blanket implementation authorization. Each slice still requires its own design, challenge, and user approval. B0 is investigation/design readiness work; it does not authorize source changes. B1 produces the contract needed to authorize later implementation.

### 7.3 Pilot success measures

The playbook is effective if the pilot demonstrates:
- each slice has a small, reviewable diff and explicit invariant;
- design defects are found before implementation rather than during late integration;
- validation is tied to an exact commit SHA;
- Luna performs validation only and ChatGPT owns all source remediation;
- elapsed time, active effort, waiting, and rework can be attributed to tasks;
- estimates become more accurate as comparable tasks accumulate;
- failed validation leads to a targeted fix and rerun rather than broad unbounded rework;
- no phase-level documentation scramble is needed to reconstruct what happened;
- no security, persistence, or lifecycle invariant is weakened to improve throughput.

At the end of B2 and again at B5, ChatGPT should review the timing and rework data with the user and recommend process adjustments. Do not change the playbook silently; record approved changes as a versioned amendment.

## 8. Stop conditions

Stop the current slice and return to the appropriate stage when:
- the current branch/head differs from the reviewed baseline;
- a required design decision is unresolved;
- the implementation would cross an unapproved package, repository, schema, or service boundary;
- source behavior contradicts the approved design;
- an authorization, tenant-isolation, provenance, or data-loss risk is discovered;
- migration behavior cannot be established safely;
- tests fail for an unexplained reason;
- validation is being requested against a different or unknown commit;
- tool errors or context limits make further operations unreliable.

On stop, preserve the last verified commit, record the blocker and evidence, and propose the smallest next action. Do not continue by guessing.

## 9. Completion report

Every closed slice ends with a concise report:

1. **Inspected:** source, design, dependencies, and baseline SHA.
2. **Decided:** design choices and rationale.
3. **Changed:** exact files and commit SHA.
4. **Tested:** exact commands, executor, commit SHA, and results.
5. **Established:** which acceptance criteria the evidence proves.
6. **Unverified:** tests, runtime behavior, environments, and assumptions not covered.
7. **Time:** estimate, active effort, elapsed time, waiting, and rework.
8. **Risks/blockers:** residual issues and required decisions.
9. **Next gate:** the next proposed slice and whether user approval is required.

A slice is not complete merely because the code was committed or tests were reported as passing. It is complete when the implementation, independent validation, review, evidence record, and user-facing disposition agree.
