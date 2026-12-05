# Problem Statement: Independent Investigation of PyMuPDF Observations and Evidence-Based Document Reconstruction

## 1. Objective

We are not trying to improve the existing pipeline by looking at its output and finding ways to fix it.

We are trying to establish, independently, **what information PyMuPDF actually gives us, how that information represents what a human sees on the page, and what a parser can legitimately reconstruct from that evidence.**

Running text containing mathematics is an important starting point for this investigation.

## 2. The Problem We Are Trying to Solve

Consider a sentence such as:

> The area is calculated using \\(A = \\pi r^2\\), where \\(r\\) is the radius.

A human reader sees:

- Ordinary prose.
- A mathematical expression embedded in the prose.
- A superscript 2 associated with r.
- A particular reading order and relationship between the prose and the expression.

But a PDF is not necessarily storing that sentence as a meaningful sentence with a mathematical expression embedded in it.

It may store individual characters with coordinates, font information, and other rendering properties. The visual relationship that makes 2 a superscript may be apparent to our eyes but not explicitly represented as a semantic relationship.

**The question is: what evidence does PyMuPDF expose that allows us to reconstruct those relationships without inventing them?**

## 3. The Independent Investigation

We will treat this exercise as a source-to-understanding investigation with no dependency on the existing pipeline.

### 3.1 Original PDF

The actual source page, including its visual presentation.

### 3.2 PyMuPDF Observations

Raw characters, spans, lines, blocks, coordinates, font properties, text traces, drawings and other captured evidence.

### 3.3 Evidence-Based Reconstruction

Determine what is visually and structurally supported:

- Character order.
- Baseline relationships.
- Relative positioning.
- Mathematical groupings.
- Relationships between mathematical content and prose.

### 3.4 Independently Established Document Representation

A representation of what the source actually contains, preserving evidence and distinguishing established relationships from unresolved ones.

**The existing pipeline must not participate in steps 2–4.** We should not use its output to establish expected results or let its current implementation influence our interpretation.

## 4. How We Should Investigate Mathematical Text

For each representative expression, we should establish the following.

| What a human sees | PyMuPDF evidence to investigate |
|---|---|
| Character identity | Character Unicode and glyph information where available |
| Character order | Native character, span and line ordering |
| Superscript | Character bounding boxes, origins and baseline positions relative to surrounding characters |
| Subscript | Same positional evidence, including relative vertical displacement |
| Font-size differences | Character/span font sizes and font metadata |
| Italic or bold notation | Font name, flags and rendering information |
| Fraction | Relative positioning, bounding boxes, and any associated drawing observations |
| Radical | Character and drawing geometry, including the radical's relationship to its contents |
| Inline equation | Spatial and ordering relationships between mathematical and prose characters |
| Equation separated from prose | Block, line, and page geometry |

### 4.1 Evidence Versus Interpretation

There is an important distinction here:

**A coordinate difference is evidence; a semantic conclusion is an interpretation.**

For example, a smaller character positioned above the baseline of the preceding character may support a superscript interpretation. But we should not simply declare every smaller, higher character to be a superscript.

We need to investigate:

- Whether the evidence is sufficient.
- Whether alternative interpretations are possible.
- Whether the same rule works across different fonts and mathematical layouts.
- Whether PyMuPDF exposes enough information to distinguish the cases.

Where the evidence is insufficient, the correct result is *undetermined*, not an invented mathematical relationship.

## 5. What the Converter Exercise Should Accomplish

The converter should expose the observations in a form that allows us to reason about the source without having to inspect raw JSON manually.

Its output should be an evidence-oriented descriptor.

### 5.1 Required Capabilities

1. Preserve the original character sequence and native extraction order.
2. Show character-level coordinates and origins.
3. Show the span and line to which each character belongs.
4. Expose font, size, flags, color and other available presentation properties.
5. Make geometric relationships inspectable without silently converting them into semantic claims.
6. Include the other PyMuPDF observations that may help explain the page.
7. Identify missing, inconsistent or unavailable observations.

### 5.2 Explicit Restrictions

The converter must not:

- Repair reading order.
- Insert spaces based on assumptions.
- Declare mathematical structures based on heuristics.
- Normalize or rewrite the source text.
- Use the existing pipeline's interpretation as a reference.
- Present inferred semantics as facts reported by PyMuPDF.

## 6. The Outcome We Want to Establish

We should be able to take a PDF page and answer three separate questions.

### A. What does PyMuPDF actually tell us?

An inventory of source observations, without interpretation.

### B. What can we reliably reconstruct from those observations?

For example:

- Character order.
- Visual positioning.
- Baseline relationships.
- Potentially, subscript and superscript relationships.

### C. What cannot be established from those observations alone?

For example, whether a particular arrangement is definitively an exponent, a footnote marker, or another typographic construct if the available evidence cannot distinguish them.

That third category is just as important as the first two. It prevents us from confusing a plausible interpretation with something the source actually establishes.

## 7. Proposed Next Step

Start with e_equations.pdf, then apply the same investigation to the other six PDFs.

For each sample, produce an independently reasoned record containing:

- The visible source content.
- The raw PyMuPDF evidence supporting it.
- The relationships we can establish.
- The relationships we cannot establish.
- The information that would be needed to represent the content faithfully.

Only after this investigation should we design the transition from PyMuPDF observations to a document representation.

## 8. Architectural Principle

**The existing pipeline is a subject of later comparison, not the authority for this exercise.**

We first establish what a correct source-derived representation should look like. Then we can compare the pipeline against that independent understanding.

That is how we avoid designing around existing implementation limitations rather than solving the actual document-understanding problem.

---

**Guiding principle:** Establish what the source tells us, determine what can legitimately be reconstructed from that evidence, explicitly preserve uncertainty, and only then design the document representation.
