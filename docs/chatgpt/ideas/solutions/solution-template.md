# PyMuPDF Reconstruction Solution Design (SD) Template

Use this document to capture one or more candidate solutions for a problem definition (PD-XX). A Solution Design (SD) may contain a solution set of one or more solutions. Solutions may be alternatives, complementary operations, or cooperating parts of a larger transformation. Do not assume the first proposed solution is definitive.

Problem identification, scope, dependencies, and status belong in the problem register; do not duplicate that register here.

The investigation is independent of the existing learning-platform pipeline's output. Establish expected behavior from the original source material and the captured PyMuPDF observations. For downstream processing, identify the actual available input: do not assume the original PDF remains accessible after Ingest.

## 1. Problem Context and Evidence Boundary

Summarize the technical problem being addressed and identify the boundary of this SD.

- **Problem definition:** PD-XX — title.
- **Problem addressed:** What needs to be established or reconstructed?
- **Evidence boundary:** Which PyMuPDF observations and captured structures are available?
- **Source access:** Is the original PDF available at this point, or are only previously captured observations available?
- **Related problem definitions:** Identify dependencies and consumers without duplicating their definitions.
- **Design status:** Proposed, under investigation, challenged, validated, or superseded.

Distinguish direct PyMuPDF observations from derived evidence and interpretations. Preserve source observations and provenance.

## 2. Available Input and Context

Describe the deterministic technical inputs available to the solution. These are PyMuPDF structures and captured observations, not arbitrary application/customer inputs.

| Input / observation | PyMuPDF source or capture stage | Relevant fields / properties | Availability and constraints | Consumed by solution(s) |
|---|---|---|---|---|
| | | | | |

Include only relevant inputs, including where applicable:

- PyMuPDF API and extraction method.
- Document, page, block, line, span, word, and character structures.
- Coordinates, bounding boxes, origins, matrices, and page geometry.
- Font and text properties.
- Drawings, images, and other non-text observations.
- Relationships and hierarchy among observations.
- Capture metadata, source addresses, and provenance.
- Missing, optional, incomplete, conflicting, or unavailable information.

State what is directly reported by PyMuPDF, what is preserved from capture, and what must be derived. Do not imply that a downstream stage can access the original PDF unless that access is part of its defined context.

## 3. Solution Set

An SD contains one or more candidate solutions. Give each solution a stable identifier (for example, SD-01-S1, SD-01-S2). Do not combine materially different approaches into one solution merely to simplify the document.

For each solution, document:

- **Solution identifier and name:**
- **Purpose:** The specific problem or sub-problem addressed.
- **Approach:** What the solution proposes to do.
- **Inputs and required context:** Exact PyMuPDF structures and previously emitted evidence consumed.
- **Outputs:** What is preserved, derived, associated, classified, or emitted.
- **Relationships:** Whether it is an alternative to, complementary to, or dependent on another solution.
- **Assumptions and hypotheses:** Explicitly identify what remains unverified.
- **Trade-offs:** Accuracy, coverage, complexity, cost, and information-loss considerations.
- **Status:** Candidate, under investigation, challenged, validated, rejected, or superseded.

### 3.1 Lifecycle Participation — Required for Every Solution

Qualify this solution's participation in **every lifecycle stage below**. Do not omit a stage because it appears irrelevant. Record **Not Applicable** when the solution has no responsibility at that stage; explain briefly why. Use **Undetermined** when investigation is still needed. Not Applicable is a valid result, not a gap to be filled with invented work.

The lifecycle is not necessarily a one-pass linear transformation. A solution may pass evidence through unchanged, transform or enrich it, participate in multiple stages, or cause a scoped region/construct to be processed again. Describe the actual behavior rather than assuming every observation follows the same path.

| Lifecycle stage | Participation (Applicable / Not Applicable / Undetermined) | Available context at this stage | Responsibility / processing performed | Output or evidence made available | Flow behavior (pass-through, transform, enrich, branch, recurse, reprocess) |
|---|---|---|---|---|---|
| **Scan** | | | | | |
| **Ingest / Prescan** | | | | | |
| **Segment** | | | | | |
| **Detect** | | | | | |
| **Resolve** | | | | | |
| **Verify** | | | | | |
| **Emit** | | | | | |
| **Structure** | | | | | |
| **Attach** | | | | | |

For every Applicable stage, explain the following as relevant:

1. **Entry context:** What information is available when this stage begins? Identify exact structures, fields, source addresses, parent context, and evidence produced by earlier stages.
2. **Stage action:** What does this solution do at this stage? Identify the operation and the question it is intended to answer.
3. **Preservation:** What input evidence passes through unchanged? What must never be overwritten, discarded, normalized, or silently reinterpreted?
4. **Transformation:** What new representation, relationship, classification, or assessment is produced? Distinguish observed facts from derived conclusions.
5. **Exit context / emission:** What is made available to later stages or other solutions? Identify its type, provenance, identity, and uncertainty.
6. **Control flow:** Does processing continue, branch, defer, reject, or request another pass? State the conditions.
7. **Failure and insufficiency:** What happens when required evidence is absent, incomplete, contradictory, unsupported, or ambiguous?

For every Not Applicable stage, state why this solution has no responsibility there. Do not use Not Applicable to mean that the stage itself is absent from the overall pipeline.

### 3.2 Reprocessing and Recursion

Complete this subsection whenever the solution can trigger or participate in repeated processing. If it cannot, state **Not Applicable** and why.

| Concern | Design |
|---|---|
| Trigger / condition for another pass | |
| Target of reprocessing (page, region, block, line, span, character, construct, or other scope) | |
| Input evidence and state carried into the next pass | |
| Processing operation(s) repeated or newly invoked | |
| Scope isolation: what must remain unchanged | |
| Identity and provenance across passes | |
| Progress condition / convergence criterion | |
| Termination condition and maximum bound, if applicable | |
| Duplicate, conflicting, or superseded outputs | |
| Behavior when no further progress is possible | |

Do not assume recursion is always necessary or desirable. Explain why repeated processing is justified by the evidence and how it avoids unbounded loops, loss of source identity, duplicated output, or accidental reprocessing of unrelated content.

### 3.3 Solution Interactions and Dependencies

Describe how this solution interacts with other solutions in this SD and with evidence owned by other PDs.

| Producer / dependency | Evidence or contract consumed | Consumer / dependent solution | Required relationship and constraints |
|---|---|---|---|
| | | | |

Do not redefine evidence owned by another PD. Identify the dependency and explain how this solution consumes it.

## 4. Limitations and Uncertainty

Record what the solution cannot reliably establish and why.

| Limitation / ambiguity | Evidence or algorithmic reason | Impact | Handling / uncertainty representation |
|---|---|---|---|
| | | | |

Distinguish limitations of:

- Information exposed by PyMuPDF.
- The selected extraction method or captured observations.
- The available context at the lifecycle stage.
- The proposed solution and its heuristics.
- Ambiguous source presentation or multiple plausible interpretations.
- Missing evidence or cases requiring another observation or technique.

Use the investigation's evidence classifications where applicable: **Directly observed**, **Evidence-supported**, **Ambiguous**, **Undetermined**, and **Unavailable**. Preserve uncertainty when evidence does not justify a conclusion.

## 5. Examples

Use concrete examples from the original PDF corpus. Identify the PDF, page, and relevant region, and show the PyMuPDF observations and lifecycle context used by the solution.

| Source PDF / page / region | Lifecycle stage(s) | Input observations and context | Processing / candidate solution | Result and evidence classification | What the example establishes (or does not establish) |
|---|---|---|---|---|---|
| | | | | | |

Include successful cases and cases where evidence is ambiguous, insufficient, unavailable, or should pass through unchanged. Do not use existing pipeline output as the expected result.

## 6. Validation

Define how each candidate solution and its lifecycle behavior will be shown to be correct. Validation must cover stage participation and interactions, not merely the final output.

| Test / case | Solution and lifecycle stage | Source PDF and region | Expected result established from source evidence | Validation method | Status / result |
|---|---|---|---|---|---|
| | | | | | |

Cover relevant:

- Positive and negative cases.
- Pass-through preservation.
- Transformation and enrichment behavior.
- Reprocessing and recursion, including termination and scope isolation.
- Boundary conditions and unusual layouts.
- Missing, incomplete, unsupported, and conflicting observations.
- Provenance and identity preservation across stages and passes.
- Interactions and dependencies among solutions.
- Regression cases for previously established behavior.

Expected results must be established independently from the original PDF and PyMuPDF evidence. Record whether validation was designed, executed, or independently reviewed. Do not report unexecuted tests as passing.

## 7. Design Decisions and Open Questions

Record decisions made while developing this SD, their rationale, alternatives considered, and questions that remain unresolved.

| ID | Decision / question | Alternatives and evidence considered | Current disposition | Rationale / next investigation |
|---|---|---|---|---|
| | | | | |

Keep proposed approaches distinct from validated conclusions. Do not silently discard rejected alternatives or earlier findings that remain relevant to the investigation.

---

## Lifecycle vocabulary and repository mapping

The lifecycle rows above are the required SD qualification points. They describe where a solution participates; they do not assert that every row is currently implemented as a separately named executable stage.

In the current `src/learning_platform/pipeline/document` package documentation and implementation:

- **Ingest** is the entry stage; the package documentation describes prescan, unit creation, and per-unit processing within this entry stage.
- **Segment**, **Detect**, **Resolve**, and **Verify** are documented processing stages.
- **Emit** is implemented in `emit.py` as the translation from verified layout blocks to canonical node dictionaries; it is a distinct transformation responsibility even though the package's numbered stage summary does not list it as a numbered stage.
- **Structure** builds units/book structures from the emitted representation.
- **Attach** persists the resulting book, images, and findings.
- **Scan** is retained as an explicit lifecycle qualification row. The current package summary describes prescan under Ingest rather than naming Scan as a separate numbered stage. An SD must describe the actual Scan responsibility and available context for its solution; it must not invent a separate implementation stage.

The repository's documented stage order and the Emit bridge's exact placement must be checked against the relevant implementation when a solution makes ordering or execution claims. This mapping is context, not permission to infer behavior from existing pipeline output.

**Core rule:** Every solution must state what it does at every lifecycle stage, including Not Applicable. Every transformation, relationship, and recursive pass must be explainable from the evidence available at that point. Preserve original observations and provenance; if the evidence does not justify a conclusion, preserve the uncertainty.
