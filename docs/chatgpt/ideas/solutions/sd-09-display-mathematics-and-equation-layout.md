# SD-09 — Display Mathematics and Equation Layout

> **Working Solution Design — 2026-12-05**
>
> This SD defines how the reader preserves display-equation regions and layout relationships beyond the selected framework. It does not define a general equation-layout engine.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-09 |
| Parent Problem Definition | PD-09 — Display Mathematics and Equation Layout |
| Group | Mathematical Reconstruction (PD-05–PD-09) |
| Status | Proposed; framework capability review performed; validation and open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-09 asks how separately displayed equations, including multi-line expressions, alignment, continuation, grouping and component relationships, can be reconstructed.

PyMuPDF exposes page text blocks/lines/spans, character and span geometry, text direction, text trace sequence numbers, and vector drawing paths. These observations can preserve the physical layout and support targeted relationships. They do not identify an equation region, equation number, alignment point, continuation or semantic grouping as such.

The selected framework's equation/layout result is primary. Preserve its output when sufficient; use PyMuPDF only for missing source geometry or evidence.

## 2. PyMuPDF capabilities relevant to this problem

- Text block and line extraction provides text, grouping and bounding boxes.
- `rawdict` provides character-level bounds/origins; line direction supports non-horizontal text.
- `get_texttrace()` provides low-level text sequence numbers and per-character geometry.
- `get_drawings()` / `get_cdrawings()` expose vector marks that may participate in an equation.
- Page geometry and coordinate context are available from PyMuPDF; comparisons must use a consistent page coordinate system.

PyMuPDF does not provide display-equation detection, equation alignment groups, multi-line equation semantics or continuation relationships.

## 3. Required handling

### UC-01 — Framework supplies a display equation and layout

**Why special handling is not needed:** The framework already preserves the equation region and its layout relationships.

**Required behavior:** Preserve the equation, line/component grouping, position and source references. Do not reconstruct a second layout from PyMuPDF.

**Priority:** A — pass-through.

### UC-02 — Equation is split across text blocks or lines

**Why special handling is needed:** One displayed equation may be emitted as several blocks/lines, or multiple equations may share a region.

**Required behavior:** Preserve the original elements and their geometry. Join them into one equation only when the framework or corroborating layout evidence establishes that relationship. Keep separate equations separate when the source supports that distinction.

**Priority:** B — targeted grouping.

### UC-03 — Alignment, continuation or equation numbering is not represented

**Why special handling is needed:** Alignment around relation operators, continuation lines, and equation numbers may be important to the displayed structure.

**Required behavior:** Retain line positions, directions, relevant operator locations and equation-number observations. Derive alignment/continuation relationships only where supported; proximity or equal left edges alone do not establish a shared equation.

**Priority:** B — targeted layout preservation.

### UC-04 — Equation components include vector/image marks

**Why special handling is needed:** Bars, arrows, radical strokes, braces or other components may not be represented by text.

**Required behavior:** Preserve the relevant drawing/image observations and their geometry alongside the equation region. Do not treat every nearby path as an equation component without supporting evidence.

**Priority:** A — preserve non-text evidence.

### UC-05 — Relationship between adjacent display equations is uncertain

**Why special handling is needed:** Vertical proximity and similar alignment can represent continuation, independent equations, examples or separate derivation steps.

**Required behavior:** Preserve separate regions and their order unless the framework or source evidence establishes a continuation/group relationship. Keep equation numbering and references distinct from equation content.

**Priority:** A — avoid unsupported merging.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve framework equation regions, lines, order, geometry, numbering and non-text evidence where available. |
| **B — Targeted follow-up** | Recover specific missing grouping/alignment/continuation relationships from source observations when justified. |
| **C — Post-production if demonstrated** | General display-equation segmentation and layout inference engine. |

## 4. Canonical requirements

- Preserve each framework-provided display equation as a distinct region with its source references.
- Retain line/component order and geometry required to express layout.
- Keep equation labels/numbers and surrounding prose linked but distinct from expression content.
- Represent alignment and continuation as derived relationships, not source facts.
- Preserve uncertain grouping rather than merging adjacent equations.
- Reuse existing canonical region, ordering and provenance contracts; no new equation-layout model is authorized.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Framework equation passes through | Equation grouping and source mapping are retained. |
| Multi-line layout survives | Line order and geometry remain available. |
| Independent equations stay separate | Nearby equations are not merged without evidence. |
| Alignment is evidence-based | Derived alignment is reproducible from retained coordinates. |
| Equation labels remain distinct | Numbering is not absorbed into the expression without source support. |
| Graphical components survive | Non-text bars/arrows/braces retain their source observations. |
| Provenance survives | Every equation/line/component traces to framework or page observations. |

Validation must include single-line and multi-line equations, aligned derivations, equation numbers, adjacent independent equations, and graphical components.

## 6. Open questions

1. Which display-equation and layout relationships does the selected framework already expose?
2. Does canonical output require explicit alignment/continuation relations, or are ordered lines and geometry sufficient initially?
3. Which equation-region boundaries are established by the framework, and which require targeted reader handling?

## 7. PyMuPDF references

- [TextPage and extraction hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Page text, drawing and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)
- [Low-level text trace](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)

The repository declares `pymupdf>=1.28.0`, not an exact version. Confirm the resolved runtime version and its API behavior before implementation; these references describe the documented framework surface and are not a substitute for that check.
