# Task Execution, Completion, and Closure Discipline

## 1. Governing Principle

Execute authorized tasks to completion, not merely to the point of meaningful progress.

A task, work item, or phase is not complete simply because:
- Its primary implementation has been completed.
- Its principal documentation artifact has been created.
- Most of its acceptance criteria have been satisfied.
- A significant amount of work has been accomplished.
- A useful intermediate result has been produced.
- A time-consuming operation has failed or timed out.
- The final report identifies the remaining work.

Completion requires satisfying every applicable, authorized acceptance criterion and verifying the result, or explicitly establishing why completion is not currently possible.

**Never silently abandon, omit, defer, or lose track of an authorized requirement.**

This discipline applies to research, investigation, architecture, implementation, testing, documentation, remediation, and qualification tasks.

### 1.1 Design evolution and scope discipline

All architecture, modeling, implementation-planning, review, and coding-agent work MUST follow [`docs/architecture/design-evolution-and-scope-discipline.md`](docs/architecture/design-evolution-and-scope-discipline.md).

The governing principle is: **design for evolution; implement for demonstrated needs.** Extensibility is not permission to implement hypothetical functionality. Before adding a model, field, relationship, abstraction, workflow, configuration option, or generalized mechanism, identify the approved requirement, concrete example, invariant, existing capability considered, minimum sufficient solution, complexity cost, and whether safe deferral is possible.

Classify material proposals as **Required now**, **Extensibility seam**, or **Deferred**. An extensibility seam must address a concrete evolution pressure and must not become a speculative engine or placeholder implementation. Preserve necessary correctness, evidence, security, and failure guarantees; simplicity is not a reason to weaken them.

Coding agents MUST distinguish requirements from review recommendations and hypotheses, must not expand scope without owner authorization, and must record material deferrals with a trigger for reconsideration. Design reviews should resolve what the approved scope needs, not every conceivable future question. When safe deferral is possible, document it and proceed rather than creating an indefinite design loop.

### 1.2 Evidence, measurements, thresholds, and inherited assumptions

Coding agents MUST distinguish:

1. **Source observations:** information actually supplied by the source or runtime.
2. **Derived measurements:** values calculated from observations by explicit, reproducible methods.
3. **Interpretations and decisions:** classifications or actions derived from observations and measurements under stated rules.

Do not present a derived measurement or interpretation as if it were a source fact. Preserve the underlying observations and enough provenance to reproduce and explain material derivations and decisions.

Before introducing a constant, threshold, heuristic, conditional rule, or classification policy, identify the demonstrated requirement it serves and the evidence supporting its value and scope. Determine whether it is:
- a genuine invariant;
- a derived value that should be calculated from available evidence;
- a configurable policy whose scope and rationale must be explicit;
- a context-specific parameter (for example, tied to a source, format, font, or processing condition); or
- an unsupported assumption that should be rejected or deferred.

Do not create global constants or accumulate numeric thresholds merely because they make an individual example pass. Do not encode corpus-specific observations as universal rules without evidence that the rule generalizes. A threshold or heuristic requires a stated measurement, units or normalization, applicability conditions, rationale, and validation cases, including boundary and negative cases. Prefer deriving values from the evidence when that is defensible; do not replace a justified invariant with unnecessary configurability.

**Challenge inherited assumptions.** Existing code, constants, tests, documentation, and prior agent decisions describe current behavior; their existence does not establish that the behavior is correct or belongs in the target design. Before extending an existing rule, verify its original purpose, consumers, evidence, and continuing requirement. Do not perpetuate a questionable decision simply because downstream code already depends on it. If changing it has broad consequences, expose those dependencies and propose a bounded migration rather than silently extending the same direction.

**Do not destroy evidence to simplify processing.** A stage may add measurements, classifications, relationships, or derived representations, but must not silently discard or overwrite source observations or unresolved alternatives needed by later stages, validation, or audit. Make information loss explicit, justified by an approved requirement, and traceable. When evidence is insufficient or interpretations compete, preserve that state instead of forcing a convenient classification.

For material rules and parameters, record the requirement or decision that authorizes them, their evidence and scope, and the tests that validate them. Avoid creating a separate configuration or policy framework unless a demonstrated requirement justifies one. Revisit a rule when new evidence contradicts its assumptions; do not treat a prior implementation or passing test as permanent proof.

### 1.3 Repository fixtures are not authoritative sources

**NON-NEGOTIABLE: A sample PDF or other example document stored in the repository is a test fixture, not an authoritative source for defining the document-processing system.**

Repository fixtures may be used to reproduce defects, exercise behavior, verify explicitly stated expectations for that fixture, and provide regression coverage. They MUST NOT, by themselves:
- define general processing requirements, architecture, algorithms, classification rules, or supported-document scope;
- establish universal constants, thresholds, heuristics, or assumptions about PDFs generally;
- be treated as representative evidence that a behavior generalizes beyond the fixture; or
- turn a fixture-specific observation or expected output into a production rule.

Derive general requirements and contracts from authoritative specifications, documented library/framework behavior, approved project requirements, and independently justified engineering constraints. Use controlled synthetic documents to isolate and test specific behaviors. Use diverse, independently sourced documents to investigate generalization, while stating the limits of the corpus and the evidence it provides.

Keep the evidence roles distinct:
- **Specification or library contract:** establishes documented requirements and behavior within its stated scope.
- **Individual source document:** establishes what that particular document contains or exhibits.
- **Repository fixture:** establishes behavior against that selected test case only.
- **Controlled synthetic document:** establishes behavior under the deliberately constructed conditions it exercises.
- **Diverse independent corpus:** provides empirical evidence about generalization only within its demonstrated coverage; it does not establish universal correctness.

A passing test against repository fixtures proves only that the tested cases passed. It does not prove general correctness, completeness, or support for documents outside those cases. Tests validate requirements; fixtures do not define requirements.

When a fixture exposes behavior not covered by an approved requirement, record it as an observation or candidate requirement. Do not silently promote it into a production rule. Establish its broader relevance and obtain the appropriate design decision before implementation.

### 1.4 Discover Before Designing

**Discover before designing. Establish capabilities before inventing mechanisms. Understand limitations before adding machinery.**

Before proposing or implementing a new algorithm, abstraction, component, or processing mechanism, agents MUST first investigate the capabilities already available in the relevant libraries, frameworks, platforms, and existing approved components.

The investigation MUST establish:

1. What capabilities already exist and how they work.
2. What those capabilities actually guarantee, including documented behavior and constraints.
3. What limitations, unsupported cases, and failure conditions remain.
4. Whether the existing capabilities are sufficient for the demonstrated requirement.
5. What additional mechanism, if any, is genuinely necessary.

Prefer using and composing existing capabilities over recreating functionality they already provide. Do not design a replacement or additional processing engine before establishing that a demonstrated gap requires one.

Distinguish documented guarantees from observed behavior, assumptions, and interpretations. Verify version-specific capabilities against the version actually used by the project.

When a capability is insufficient, identify the precise gap and its supporting evidence before proposing additional machinery. Keep the proposed solution proportional to that gap.

**The objective is not to build more machinery. It is to understand what is already possible and introduce only what is demonstrably missing.**

## 2. Establish the Complete Work Inventory Before Execution

Before beginning a substantial task, phase, remediation, or multi-item assignment:

1. Read the applicable task instructions, project instructions, existing plan, relevant decisions, and authorization boundaries.
2. Identify every explicitly required task and deliverable.
3. Decompose each task into independently verifiable requirements.
4. Decompose requirements further into atomic acceptance criteria wherever a requirement contains multiple obligations.
5. Identify dependencies and execution ordering.
6. Identify the evidence needed to demonstrate completion.
7. Identify prerequisites, tools, resources, and potential execution constraints.
8. Distinguish original requirements from recommendations or additional opportunities discovered during investigation.

Maintain the following hierarchy:

PHASE
  -> TASK
      -> REQUIREMENT
          -> ATOMIC ACCEPTANCE CRITERION
              -> REQUIRED ACTION
                  -> VERIFICATION EVIDENCE

Do not assume that completing a parent item automatically completes its constituent requirements.

Do not omit subsidiary obligations because the primary deliverable appears complete.

### 2.1 Requirement provenance

Every acceptance criterion must have an identifiable source:

- ORIGINAL_REQUIREMENT: Explicitly required by the user's authorization or task instructions.
- EXISTING_DECISION: Required by an already-approved project decision or contract.
- DERIVED_REQUIREMENT: Necessary to satisfy an original requirement, with its derivation explained.
- REVIEW_RECOMMENDATION: Additional improvement identified during review.
- OUT_OF_SCOPE: Not authorized or required by the current task.

Do not silently promote recommendations or newly discovered improvements into original requirements.

Do not silently discard derived requirements necessary to satisfy the original objective.

When the distinction is ambiguous, preserve the ambiguity and request clarification if it materially affects scope or authorization.

## 3. Maintain a Live Completion Ledger

Maintain an explicit completion inventory throughout execution.

For substantial multi-item tasks, use the existing authorized plan, task ledger, or recommendations ledger as the source of truth. Update existing artifacts where appropriate. Do not create additional tracking documents unless requested or necessary and authorized.

Each atomic acceptance criterion must have:

- Stable identifier.
- Requirement and provenance.
- Authorized scope.
- Expected action or deliverable.
- Acceptance condition.
- Dependency, if any.
- Current status.
- Evidence or artifact reference.
- Outstanding work, if any.
- Blocker or deferral reason, if applicable.

Use these statuses consistently:

| Status | Meaning |
|---|---|
| NOT_STARTED | Authorized work has not begun. |
| IN_PROGRESS | Work is actively being performed. |
| IMPLEMENTED | Changes or deliverables exist, but verification is incomplete. |
| VERIFIED | All acceptance conditions are satisfied and supporting evidence exists. |
| BLOCKED | Work cannot proceed because of a concrete, documented constraint. |
| DEFERRED | Work is explicitly postponed by an authorized decision. |
| OUT_OF_SCOPE | Work is not part of the current authorization. |

Rules:

1. Do not mark an item VERIFIED merely because an artifact exists.
2. Do not mark an item VERIFIED when required tests or qualification activities remain outstanding.
3. Do not treat BLOCKED or DEFERRED as equivalent to VERIFIED.
4. Preserve unfinished items when moving between tasks.
5. Revisit outstanding items before task closure.
6. Keep status changes and their supporting evidence consistent with the actual execution history.

## 4. Execute Each Requirement to Closure

Work through the authorized inventory systematically.

For every requirement:

1. Understand the expected outcome.
2. Identify all constituent acceptance criteria.
3. Perform the required actions.
4. Verify each constituent criterion.
5. Record evidence.
6. Update its completion status.
7. Identify and resolve remaining work before closing the parent requirement.

Completing the principal deliverable does not close the requirement if subsidiary acceptance criteria remain unsatisfied.

Do not move past unfinished work merely because another work item is easier, more interesting, or more convenient to execute.

### 4.1 Progression between work items

You may proceed to independent work while another item is blocked or awaiting a legitimate external dependency.

However:

- Preserve the unfinished item's status.
- Record the reason it cannot currently progress.
- Record the next required action.
- Identify whether it can be resumed later.
- Revisit it before task or phase closure.

Never allow progression to another item to become silent abandonment of the previous one.

### 4.2 Dependencies

Respect actual dependency relationships.

Do not start dependent work before its prerequisites are satisfied.

Where work items are independent, execute them efficiently without unnecessarily blocking the entire task.

Maintain visibility of all unfinished items regardless of execution order.

## 5. Mandatory Failure Recovery and Continuation

An unsuccessful operation does not automatically close the requirement.

This applies to:

- Test timeouts.
- Failed commands.
- Partial test execution.
- Incomplete collection.
- Tool errors.
- Provider or service failures.
- Interrupted investigations.
- Incomplete file operations.
- Partial implementation or documentation.
- Failed verification.

Whenever an operation fails or produces an incomplete result:

1. Record the exact command or operation.
2. Record the observed result, including exit code, error, timeout, or interruption.
3. Determine which acceptance criteria remain unsatisfied.
4. Determine whether the operation can be retried, resumed, or replaced with an equivalent authorized method.
5. Check available execution limits and prerequisites.
6. If the work remains authorized and actionable, continue it.
7. If it cannot be completed, record a concrete blocker and the next required action.
8. Update the completion ledger.

### 5.1 Retry and recovery discipline

Do not abandon actionable work after one failed attempt.

Before retrying, understand the failure and choose an appropriate recovery strategy.

Examples:

- Increase an insufficient timeout when a longer execution window is available and authorized.
- Resume from a known checkpoint where possible.
- Split an oversized operation into bounded, independently verifiable operations.
- Use an equivalent execution method when the original method is unavailable and the alternative is authorized.
- Preserve partial results without misrepresenting them as complete.

Retries must be bounded and purposeful. Do not repeat an operation indefinitely without new information or a changed recovery strategy.

If recovery is not possible within the available environment or authorization, mark the item BLOCKED and provide evidence.

### 5.2 Never convert failed execution into successful qualification

The following distinctions are mandatory:

- Collected tests are not executed tests.
- Started tests are not completed tests.
- A terminated test run is not a valid passing or failing test result.
- A partial output is not a complete result.
- An unverified implementation is not a verified implementation.
- A successful command is not proof that the intended acceptance condition was satisfied.

Report the actual execution state.

## 6. Continuous Completion Reconciliation

Reconcile the completion inventory at meaningful execution checkpoints:

- After completing a major work item.
- After a failed or interrupted operation.
- Before changing execution focus.
- Before reporting significant progress.
- Before declaring a task or phase complete.

At each checkpoint:

1. Identify completed and verified criteria.
2. Identify implemented but unverified criteria.
3. Identify work in progress.
4. Identify unfinished actionable criteria.
5. Identify blocked or deferred criteria.
6. Identify dependencies that have become actionable.
7. Determine what must happen next.

Do not rely on memory or a final summary to reconstruct outstanding work.

The completion inventory must remain consistent with actual repository changes, execution outputs, and evidence artifacts.

## 7. Task and Phase Closure Gate

Before declaring a task or phase complete, perform a complete reconciliation against its original authorization.

Verify:

1. Every original requirement has been accounted for.
2. Every applicable derived requirement has been accounted for.
3. Every authorized atomic acceptance criterion has been evaluated.
4. Every actionable criterion has been completed and verified.
5. Every required test and qualification activity has actually executed.
6. Every required documentation and evidence artifact exists.
7. Every failure, timeout, and incomplete operation has been resolved or explicitly accounted for.
8. Existing plans, ledgers, and evidence references have been reconciled.
9. No required item has silently disappeared from the execution inventory.
10. The final status accurately reflects the complete inventory.

A task or phase may be declared COMPLETE only when all required criteria are VERIFIED, except where an explicitly authorized closure decision permits a different disposition.

Otherwise, report:

- PARTIAL: Required work remains incomplete.
- BLOCKED: Required work cannot currently proceed.
- DEFERRED: Remaining work has been explicitly postponed.
- OUT_OF_SCOPE: Items are not required by the current authorization.

Do not use a scoped gate PASS to imply that every requirement in the larger phase is complete.

Always distinguish:
- Scoped qualification result.
- Individual task completion.
- Overall phase completion.

## 8. Authorization and Scope Preservation

This completion discipline does not expand implementation authority.

The user's authorization remains the controlling boundary.

### Commit approval rule

All commits and pushes are approval-driven. Keep implementation, test, and documentation changes in the working tree until the owner explicitly approves the specific commit. Do not commit or push merely because a package, task, or phase is complete.

You MUST NOT:

- Implement unauthorized work to improve a completion score.
- Change unrelated source files or tests.
- Introduce architectural changes not required by the authorized task.
- Treat a review recommendation as implementation authorization.
- Expand a phase without explicit approval.
- Modify approved baselines or historical evidence without authorization.
- Change existing contracts merely to make tests pass.
- Create additional review documents when the existing plan or ledger is the designated location.

When an outstanding criterion cannot be completed without additional authorization:

1. Identify the exact requirement.
2. Explain why additional authorization is necessary.
3. Identify the proposed action.
4. Leave the criterion outstanding.
5. Request authorization rather than proceeding.

Respect the existing project-specific instructions, including explicit prohibitions on implementation, migrations, compatibility branches, production callers, or other restricted changes.

## 9. Final Reporting Requirements

Every substantial task or phase completion report must include:

### A. Scope
- Original authorization.
- Included tasks and requirements.
- Explicit exclusions and boundaries.

### B. Completion summary
- Total requirements.
- Total atomic acceptance criteria.
- Verified.
- Implemented but unverified.
- In progress.
- Blocked.
- Deferred.
- Out of scope.

### C. Outstanding work
For every incomplete criterion:
- Identifier.
- Original requirement.
- Current status.
- Work performed.
- Work remaining.
- Reason for non-completion.
- Whether it is actionable within current authorization.
- Next required action.

### D. Evidence
- Files and artifacts changed.
- Exact test commands.
- Actual test execution results.
- Exit codes and relevant execution details.
- Verification evidence.
- Commit identifiers, where applicable.

### E. Closure decision
Explicitly state one of:

- COMPLETE
- PARTIAL
- BLOCKED
- DEFERRED

Explain the decision using the completion inventory.

Never report an item or phase as complete when its required acceptance criteria remain outstanding.

## 10. Non-Negotiable Execution Rule

**Do not optimize for the number of tasks progressed. Optimize for the number of authorized requirements actually completed and verified.**

A smaller number of fully completed and verified work items is preferable to a large number of partially completed work items.

Do not stop at a convenient milestone while actionable authorized work remains.

Do not substitute a detailed report of unfinished work for completing work that could legitimately have been completed.

If you cannot finish, be explicit about why, what remains, and what is needed to continue.

The final report must describe the actual state of the work, not the amount of effort expended.
