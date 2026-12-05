# SD-04 — Text Geometry and Baseline Reconstruction

> **Working Solution Design — 2026-12-05**
>
> This SD defines the reader behavior needed to retain and use text geometry beyond the selected document framework's native output. It does not define a general-purpose typography or geometric reconstruction engine.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-04 |
| Parent Problem Definition | PD-04 — Text Geometry and Baseline Reconstruction |
| Group | Text Reconstruction (PD-02–PD-04) |
| Status | Proposed; validation requirements defined; open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-04 asks what spatial relationships between text elements can be established from their geometry, including bounding boxes, origins, baselines, alignment and relative displacement.

The selected document framework is the primary source for text layout and geometry it already exposes. PyMuPDF geometry is supporting evidence where additional source-level precision or diagnostics are required. The reader must preserve the coordinate system and source context associated with each measurement.

A coordinate difference is evidence; a semantic conclusion is an interpretation. Vertical displacement or font-size difference alone does not prove superscript, subscript, footnote, heading, or other semantic role.

## 2. Framework input used by this design

Use the framework's text-element geometry and coordinate context. Retain PyMuPDF character/span geometry only where required for source fidelity or a material ambiguity. Do not calculate new geometric features when the framework already supplies the needed relationship.

## 3. Required handling

### UC-01 — Framework geometry is sufficient

**Why special handling is not needed:** The framework already exposes usable text-element bounds and layout relationships.

**Required behavior:** Preserve the measurements and coordinate context. Do not recalculate or replace them without a demonstrated defect.

**Priority:** A — pass-through.

### UC-02 — Geometry is needed to distinguish text alignment or relative placement

**Why special handling is needed:** Alignment, displacement and overlap may help explain the relationship between adjacent text elements or lines.

**Required behavior:** Retain the relevant bounds/origins and compare elements only within a known coordinate system. Record measured relationships separately from semantic interpretation.

**Priority:** A — preserve geometry needed by downstream reconstruction.

### UC-03 — Baseline or vertical displacement appears significant

**Why special handling is needed:** Smaller or vertically displaced text can represent several different constructs; geometry alone may not distinguish them.

**Required behavior:** Preserve the measured displacement and supporting font/size context. Establish a semantic role only when additional evidence supports it; otherwise leave the relationship unresolved for the relevant downstream problem.

**Priority:** B — targeted interpretation only where canonical content requires it.

### UC-04 — Coordinate spaces or transformations differ

**Why special handling is needed:** Geometry from different coordinate spaces, rotations, or page frames cannot safely be compared as if it shared one coordinate system.

**Required behavior:** Preserve coordinate-system identity and applicable page transform context. Do not compare or combine measurements until their coordinate relationship is established. Use PD-00 for page-level coordinate and transformation concerns.

**Priority:** A — prevent invalid geometric comparisons.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve framework geometry, coordinate context and source references; avoid mixing coordinate spaces or discarding useful measurements. |
| **B — Targeted follow-up** | Derive baselines, alignments or relative-position assessments only where the framework does not provide a required relationship and evidence supports the calculation. |
| **C — Post-production if demonstrated** | Build font-metric reconstruction, generalized typographic classification, or broad visual geometry adjudication. |

## 4. Canonical geometry requirements

- Preserve source geometry and its coordinate-system identity.
- Keep measured bounds, origins and derived relationships distinguishable.
- Retain page/source references for every geometry observation.
- Record any coordinate transformation used to compare measurements.
- Do not encode semantic roles solely from geometric thresholds.
- Preserve unavailable or incomparable geometry as such; do not substitute guessed values.

Reuse existing geometry and provenance contracts where sufficient. This SD does not authorize a new geometry model.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Framework geometry passes through | Native bounds and coordinate context are retained. |
| Coordinate systems are not mixed | Comparisons across page frames/rotations require a verified transform. |
| Relative geometry is reproducible | Derived alignment/displacement follows from preserved source measurements. |
| Semantic roles are not guessed | Superscript/subscript or other roles remain unresolved when geometry is insufficient. |
| Missing geometry remains explicit | Unavailable measurements are not replaced by zero or fabricated bounds. |
| Provenance survives | Every measurement and derived relationship traces to its source page elements. |

Validation must include ordinary aligned text, varied font sizes, vertical displacement, rotated pages and unavailable geometry. Numeric proximity alone is not proof of semantic correctness.

## 6. Open questions

1. Which geometry fields and coordinate conventions does the selected framework expose for text elements?
2. Does the canonical document need character-level geometry, or are span/line bounds sufficient for the initial reader?
3. Which baseline or alignment relationships are needed by downstream canonical consumers rather than only by specialized math/layout processing?
4. Which transformations are already normalized by the framework, and which must be preserved from PyMuPDF under PD-00?

