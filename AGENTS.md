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

### 1.2 Ambiguity clarification and question discipline

When a request has ambiguity that could materially change the expected outcome, scope, constraints, or authorization, agents MUST seek clarification before making a consequential assumption.

Clarification MUST be focused and proportionate:

1. Identify the specific ambiguity and explain briefly why it matters to the result.
2. Ask only the smallest number of targeted questions needed to choose a sound course of action. Prefer one high-value question over a broad questionnaire.
3. Where useful, give concrete alternatives or a short example of how different answers would change the implementation or deliverable. Do not ask the user to resolve technical details that the agent can responsibly decide.
4. Do not pursue 100% certainty. Ask only about information that is necessary to proceed safely and correctly; do not ask about minor preferences, speculative edge cases, or details that can be handled by a reasonable, low-risk default.
5. If the ambiguity is immaterial, or a safe and reversible assumption is available, state that assumption briefly and proceed. Keep the assumption visible so the user can correct it.
6. Do not ask again for information already provided in the request, repository, project instructions, or established decisions. Do not turn clarification into repeated confirmation of an already clear instruction.
7. If an unresolved ambiguity affects only a separable part of the work, proceed with the clear and authorized parts while isolating the uncertain part; do not block the whole task unnecessarily.

Examples:

- **Ask:** “Should this endpoint replace the existing response shape, or is the old shape still consumed externally? This determines whether we can change the contract directly or need an explicitly approved integration boundary.”
- **Proceed with an assumption:** “The request does not specify a log format. I’ll use the repository’s existing structured-logging convention; this is easy to change and does not affect the API contract.”
- **Do not ask:** “Should I also handle every hypothetical future provider and edge case?” when those cases are outside the demonstrated requirement and can safely be deferred.

The objective is to resolve consequential ambiguity efficiently—not to transfer routine engineering judgment to the user, delay work with exhaustive questioning, or require certainty about every detail.

### 1.3 Educational product goal and processing philosophy

The fundamental goal of this project is to build an AI-powered learning platform that helps students **understand, remember, apply, and master** knowledge from their learning materials.

Document extraction and processing exist to serve that educational goal. Architecture, pipelines, specialists, evidence, claims, validation, and synthetic reconstruction are means to an end—not ends in themselves.

Preserve 100% of available source content as an aspiration while producing the best useful representation that can be achieved reliably. A failure in one processing stage MUST NOT unnecessarily prevent source-content preservation, independent processing, or delivery of useful learning material.

The platform MUST use progressive, best-effort processing:

1. Preserve reliably observed source content and its original identities.
2. Produce a basic canonical representation without making it depend on every interpretation or reconstruction step succeeding.
3. Improve that representation incrementally through evidence-supported reconstruction.
4. Validate synthetic structures before incorporating them.
5. If enrichment fails, retain the best valid representation already produced and continue independent work wherever possible.
6. Where a failure creates meaningful uncertainty for the learner, attach a contextual, learner-understandable warning to the affected canonical content.
7. Deliver the most complete and useful document possible even when some parts remain imperfectly understood.

When sophisticated interpretation or reconstruction fails:

- Preserve original source observations and identities.
- Retain the best valid canonical representation already produced.
- Do not replace original content with fabricated, malformed, or unsupported synthetic structures.
- Continue independent content and page processing where possible.
- Preserve successful enrichment where it remains valid.
- Make meaningful uncertainty visible without overstating what is known.

Failure recovery MUST protect existing valid content. Broad exception handling that conceals invalid output, leaves partial synthetic structures, or falsely reports success is unacceptable. Recovery boundaries MUST be proportional to the operation: a page-local failure should not unnecessarily abort a document, while an inseparable multi-page structure must retain its integrity.

### 1.4 Core processing principles

1. **Preservation Before Interpretation:** Preserve original extracted content and source identities. Synthetic reconstruction is enrichment, not replacement. Never sacrifice valid source content for a cleaner-looking but potentially incorrect representation.
2. **Best Effort, Not All-or-Nothing:** Deliver as much useful, valid content as possible. Failure in one specialist or interpretation step must not unnecessarily compromise independent stages or pages.
3. **Honest Uncertainty:** Preserve content and communicate meaningful uncertainty helpfully. A warning should describe the potential impact on understanding, not expose implementation details or incorrectly assert that the source material is defective. For example: “This line could not be reliably interpreted. Please check it against the original material.” Use wording such as “This line may contain a misprint. Read carefully.” only when the available evidence justifies that possibility.

An internal processing failure does not automatically mean the source is incorrect or that the learner needs a warning. Warnings should be contextual, useful, and limited to uncertainty that could materially affect understanding.


### 1.5 Evidence-led interpretation, soft rules, and best-supported rendering

The platform MUST follow this principle:

> **Evidence establishes what the system can know. Rules guide what it should infer. Rendering communicates the best-supported interpretation without overstating certainty.**

The system should help the learner as accurately as the available evidence allows. It is an evidence-driven learning system, not a courtroom that demands proof of every interpretation before it can provide useful content.

Apply these rules across extraction, reconstruction, interpretation, validation, code review, and rendering:

1. Preserve observed source content and evidence, including when interpretation is incomplete.
2. Represent uncertainty at the narrowest applicable level. Uncertainty about semantic role MUST NOT erase a separately supported geometric placement or structural attachment.
3. Use rules, heuristics, grammar, and context to contribute evidence, confidence, and ranking. Do not turn uncertain interpretive guidance into a hard rejection rule without a demonstrated correctness or safety need.
4. Prefer progressive, best-supported representations over all-or-nothing interpretation. When placement or attachment is sufficiently supported but semantic meaning is not, preserve the supported structure and leave the semantic role unresolved.
5. Rendering SHOULD communicate the best-supported interpretation, degrade gracefully when evidence is weaker, and never claim more certainty than the evidence warrants.
6. Preserve original source evidence, canonical interpretation, and display representation as distinct concerns. Improving the display MUST NOT silently alter or discard the source.

Hard validation remains appropriate for genuine data-integrity invariants, provenance consistency, security boundaries, and system safety. Do not confuse those invariants with a demand for certainty about inherently ambiguous content. Missing evidence is not proof of absence; uncertainty is not invalidity; an unresolved semantic interpretation is not a reason to discard useful structural knowledge.

When proposing a hard validation, exception, or rejection path for interpretive content, agents MUST explain the concrete invariant it protects, the learner-visible consequence it prevents, and why a softer evidence-weighted representation is insufficient. Prefer the least restrictive behavior that preserves integrity and communicates uncertainty honestly.

### 1.5 Educational engineering decision rule

When making processing and architecture decisions, ask:

1. Does this preserve the source material?
2. Does this improve the learner's understanding?
3. If the operation fails, can useful content still be delivered?
4. Can meaningful uncertainty be communicated honestly and helpfully?
5. What is the smallest sound change that achieves the goal?

Correctness, evidence integrity, security, reliability, and maintainability remain essential, but they serve the educational goal. They MUST NOT become excuses for unnecessary complexity, all-or-nothing processing, or disproportionate failure handling. Do not import patterns from unrelated domains, such as banking or regulatory compliance, unless an actual educational product requirement warrants them.

**The platform should remain useful even when its understanding is imperfect.**


### 1.6 Domain-semantic naming; no workstream mnemonics in code or tests

Workstream, phase, stage, design-document, and task mnemonics MUST NOT be used as names or identifiers in executable source code or tests. This prohibition includes labels such as `SD-05`, `sd05`, `sd06`, and `sd07`, and applies to:

- Source-code symbols, variables, functions, classes, constants, enum members, and comments.
- Grammar production IDs, parser or resolver identifiers, evidence/prerequisite IDs, configuration keys, serialized values, and other runtime or persisted identifiers.
- Test names, test IDs, assertion labels, fixture names, and test-data identifiers.

Use descriptive, domain-semantic names that communicate the behavior, concept, or evidence represented. Identifiers MUST NOT encode the implementation's workstream history or the document/task that introduced them.

This is a naming constraint, not blanket authorization to rename existing identifiers or migrate persisted data. Any remediation of existing mnemonic identifiers MUST be separately scoped, assessed for compatibility and historical-data impact, and explicitly authorized before implementation.

Workstream and document mnemonics MAY appear in documentation when they are genuinely identifying a workstream, phase, or document (for example, in a design-document title or a traceability reference). That exception does not permit those mnemonics to be copied into source code, tests, fixtures, or runtime contracts.


### 1.7 Documentation synchronization before every commit

Before creating **any commit** that changes architecture, design decisions, implementation, APIs/contracts, data models, configuration, tests, operational behavior, or qualification status, agents MUST identify and update the relevant existing documentation so that the repository's documentation and implementation describe the same current system.

This is a mandatory pre-commit activity, not optional cleanup and not work to defer until a phase is complete.

Agents MUST:

1. Identify the existing authoritative design documents, plans, decision records, contracts, READMEs, operational guides, and status/acceptance ledgers affected by the change. Inspect their current content and authority before editing; do not create a competing document when an existing artifact is the designated source of truth.
2. Update the relevant artifacts in the same change set as the code/design/test change, before committing. Reflect the actual decision, implemented behavior, changed interfaces/invariants, test evidence, limitations, migration or compatibility implications, and remaining work as applicable.
3. Reconcile cross-document references, implementation status, issue/acceptance tracking, examples, and superseded decisions. Clearly distinguish historical rationale from current authoritative behavior; do not leave contradictory active instructions or stale status statements.
4. Keep documentation proportional to the change. Do not rewrite unrelated material, duplicate the implementation, or update documents that are not materially affected.
5. Verify that documentation claims are supported by the inspected source and actual test/CI evidence. Tests that were authored but not executed MUST be described as unexecuted; a running or failed CI job MUST NOT be described as passing.
6. If no existing document is materially affected, record that assessment in the commit description or task report. If a relevant document cannot be updated because of missing authorization, an unresolved design decision, or a concrete blocker, do not silently proceed: explain the inconsistency and obtain the required decision or explicitly document the blocker before committing.
7. Review the final diff across code, tests, and documentation together. The commit MUST NOT knowingly leave the relevant design artifacts, plans, implementation records, or acceptance status out of sync.

Documentation synchronization does not authorize scope expansion, retrospective rewriting of historical evidence, or changes to approved baselines. Preserve historical records and use explicit supersession/status updates where appropriate.

**Default rule: implementation and its relevant documentation move together in the same commit.**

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

### 4.3 Mandatory behavioral test design and evidence

Tests MUST establish that required behavior is correct, not merely that individual functions, classes, interfaces, or component boundaries execute successfully.

For every behavior-bearing requirement, coding agents MUST:

1. Identify the externally observable behavior and the invariants that must hold.
2. Assert those outcomes and invariants, rather than relying only on implementation details, call counts, mocks, node counts, object types, or successful return values.
3. Exercise the complete relevant workflow across the components and processing stages that collectively produce the behavior.
4. Use representative real inputs or faithful fixtures where behavior depends on external artifacts, formats, persistence, or integration boundaries.
5. Include applicable positive, negative, boundary, and failure-path cases. Verify that unsupported or uncertain outcomes are explicit and are not silently converted into plausible but incorrect results.
6. Verify that transformations preserve required meaning, relationships, ownership, ordering, and source information—not merely that output objects were created.
7. Verify serialization, persistence, reload, or downstream consumption where those operations are part of the requirement.
8. Add regression cases for demonstrated defects and preserve trusted expected outcomes where available.

For workflows that transform an input artifact into an output artifact, the test suite MUST include end-to-end behavioral tests that start with the relevant input and assert the resulting output against independently established expectations. For the PDF-to-CanonicalDocument workflow, this means tests using representative PDFs and assertions against the emitted CanonicalDocument's content, structure, layout fidelity, reading order, relationships, and other applicable contract invariants. Assertions MUST go beyond checking that expected node types or counts are present.

For CanonicalDocument work, this requirement is specifically tracked as **EC-09** in `docs/chatgpt/designs/canonical-document-contract-v1.md` §21.5 and is qualified alongside EC-01 through EC-08. Agents MUST use those criteria and the processing-gap/evidence review at `docs/chatgpt/reviews/canonical-document-processing-gap-review-20261205.md` when planning or reporting CanonicalDocument work. This cross-reference does not authorize implementation beyond the owner's separately approved scope.

Unit and component/seam tests remain valuable and SHOULD be used to isolate algorithms and diagnose failures. However, they MUST NOT be presented as sufficient evidence that the complete behavior works. A passing test that verifies a processor was called, a boundary was crossed, an object was emitted, or a method returned successfully does not establish that the resulting behavior is correct.

The test plan and completion report MUST distinguish at least:

- **Unit/mechanics tests:** individual rules or algorithms.
- **Component/contract tests:** behavior at a component boundary and the contract exchanged there.
- **Workflow/integration tests:** cooperation across the stages required to produce the behavior.
- **End-to-end behavioral tests:** representative actual inputs through to asserted outputs.
- **Regression tests:** previously demonstrated behavior remains correct.

Not every requirement needs every test level. Agents MUST select levels appropriate to the behavior and risk, and MUST include workflow or end-to-end evidence whenever correctness depends on multiple collaborating stages or an actual input/output artifact. The rationale for any omitted level must be stated.

Test quantity, code coverage, test names, successful mocks, and a green test suite MUST NOT be used as substitutes for behavioral evidence. A large suite of seam tests can coexist with a broken end-to-end workflow. Report what each test level establishes and what it does not establish.

Before declaring a behavior verified, agents MUST identify the relevant behavioral assertions, execute the required tests, and report the exact commands and actual results. Tests that were only authored, collected, inspected, partially executed, or reported by another agent MUST be identified as such; they MUST NOT be represented as executed or passing. If a representative fixture or independently established expected result is unavailable, record that qualification gap explicitly rather than claiming full behavioral verification.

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

### ChatGPT commit rule

OpenAI ChatGPT (GPT-6) is approved to commit to `docs/chatgpt` without prior approval.

On any branch matching `feat/dev_canonical_model_impl_p[0-9]+` (where `[0-9]+` means one or more digits), ChatGPT is approved to commit.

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
