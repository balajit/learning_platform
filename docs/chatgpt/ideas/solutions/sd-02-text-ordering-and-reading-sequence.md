# SD-02 — Text Ordering and Reading Sequence

> **Working Solution Design — 2026-12-05**
>
> This SD defines the reader behavior needed to preserve and establish text reading order beyond the selected document framework's native ordering. It does not define a new general-purpose PDF layout engine or authorize implementation.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-02 |
| Parent Problem Definition | PD-02 — Text Ordering and Reading Sequence |
| Group | Text Reconstruction (PD-02–PD-04) |
| Status | Proposed; validation requirements defined; open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-02 asks whether the order supplied by extraction corresponds to the order in which a human reads the page, and what should happen when it does not.

The selected document framework is the primary source for document structure and reading order. The reader should retain that result where it is sufficient. PyMuPDF geometry and source hierarchy are supporting evidence for detecting material ordering problems, not a reason to replace the framework with a bespoke layout engine.

A coordinate difference is evidence; a semantic conclusion is an interpretation. Spatial position alone does not establish reading order in every layout.

## 2. Framework input used by this design

Use the framework's ordered text elements and their source/page references. Use PyMuPDF text hierarchy and geometry only where needed to preserve source correspondence or investigate an ordering ambiguity. Reuse existing extraction observations; do not independently re-extract or tokenize content without a demonstrated need.

## 3. Required handling

### UC-01 — Framework order is consistent with page reading order

**Why special handling is not needed:** The framework already supplies a coherent sequence for ordinary text.

**Required behavior:** Preserve its sequence and source references. Do not reorder merely to make coordinates monotonically increase.

**Priority:** A — pass-through.

### UC-02 — Multi-column or spatially separated text

**Why special handling is needed:** A simple top-to-bottom or left-to-right sort can interleave columns or regions that should be read separately.

**Required behavior:** Retain framework region/column grouping and ordering where provided. If the framework exposes ambiguity or lacks a reliable sequence, preserve separate ordered regions rather than flattening them into a guessed global sequence.

**Priority:** A — prevent destructive interleaving.

### UC-03 — Text interleaved with figures, sidebars, or other page regions

**Why special handling is needed:** A page may contain text that wraps around, annotates, or is spatially adjacent to graphical content. Global coordinate sorting can place these elements incorrectly.

**Required behavior:** Preserve framework relationships and region boundaries. Use geometry to identify a possible ordering conflict; do not infer semantic attachment from proximity alone. Unresolved relationships remain explicit.

**Priority:** B — targeted handling where the framework output is insufficient.

### UC-04 — Native extraction order conflicts with framework order or visible reading order

**Why special handling is needed:** PDF content-stream order, PyMuPDF extraction order, framework order, and human reading order are not necessarily identical.

**Required behavior:** Preserve the original provider/framework order as evidence. Record any reader-applied reorder as a separate, traceable transformation with its basis. Do not overwrite source order or claim visual order without sufficient evidence.

**Priority:** A — preserve source order and make any derived order auditable.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve framework order, source order where available, region boundaries, and provenance. Avoid destructive flattening or unsupported reordering. |
| **B — Targeted follow-up** | Resolve material ordering conflicts using framework structure and page geometry; retain ambiguity when evidence is insufficient. |
| **C — Post-production if demonstrated** | Build a general-purpose reading-order inference engine or broad visual adjudication system. |

## 4. Canonical ordering requirements

- Preserve the framework's ordered result and the source references that support it.
- Keep source/extraction order distinct from derived reading order.
- Represent ordered regions or sequences without forcing unrelated regions into one sequence.
- Record reader-applied ordering changes and their evidence.
- Preserve unresolved ordering rather than silently selecting a plausible sequence.

Reuse existing canonical ordering and provenance contracts where they are sufficient. This SD does not authorize a new document model.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Ordinary order passes through | Framework order is preserved when it agrees with the source reading sequence. |
| Columns are not interleaved | Independent columns remain in their established region order. |
| Region boundaries survive | Sidebars, figure-associated text and other regions are not flattened without evidence. |
| Reordering is auditable | Derived order retains original order, source references and reason. |
| Ambiguity is preserved | Conflicting or insufficient evidence does not produce an asserted global order. |
| Source fidelity remains | Every ordered element remains traceable to its original page observation. |

Validation must include correct framework output, deliberately conflicting order, multi-region pages, and ambiguous cases. A visually plausible sequence alone is not proof.

## 6. Open questions

1. Which ordering and region relationships does the selected framework expose in its output contract, and which are already retained by the reader?
2. Does the canonical document need both provider order and framework reading order, or is one sufficient when the other is traceable?
3. What is the minimum representation for multiple independent reading regions without imposing a global sequence?

