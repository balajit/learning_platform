# SD-06 — Subscript and Superscript Reconstruction

> **Working Solution Design — 2026-12-05**
>
> This SD defines how the reader should use PyMuPDF's existing typographic and geometric evidence for subscript/superscript cases. It does not define a general font-metric engine or infer mathematical meaning from position alone.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-06 |
| Parent Problem Definition | PD-06 — Subscript and Superscript Reconstruction |
| Group | Mathematical Reconstruction (PD-05–PD-09) |
| Status | Proposed; framework capability review performed; validation and open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-06 asks whether position, baseline displacement, font size/properties and surrounding characters establish subscript or superscript relationships.

PyMuPDF already provides useful signals: span font size and flags, span/line direction and origin, character-level bounds/origins through `rawdict`, and per-character origin/bbox/glyph information through `get_texttrace()`. Its text extraction flags include a superscript indicator on text spans, computed by MuPDF. This is a useful native signal, not proof of mathematical role.

An important API distinction: the documented `get_texttrace()` font `flags` do not contain the superscript bit; the superscript detection belongs to TextPage span processing. A text-trace result must not be treated as if it carries the same superscript classification.

## 2. PyMuPDF capabilities relevant to this problem

- `dict` spans expose font name, size, flags, ascender/descender, origin, bbox and direction through their line.
- `rawdict` character entries expose each extracted character and its bbox/origin.
- `get_texttrace()` exposes per-character Unicode, glyph ID, origin and bbox, plus font/size/direction and drawing sequence information.
- The span superscript flag is a MuPDF-derived typographic signal. It is not a semantic assertion that the character is a mathematical exponent.
- No equivalent documented native subscript classification is established by these observations.

## 3. Required handling

### UC-01 — PyMuPDF marks a span as superscript

**Why special handling may not be needed:** MuPDF already provides a superscript signal in the TextPage span flags.

**Required behavior:** Preserve and use the native signal as evidence. Do not independently rediscover the same condition from geometry unless validation identifies a concrete gap. Do not automatically convert it into an exponent or footnote relationship.

**Priority:** A — retain native evidence.

### UC-02 — Subscript is visually present but not identified by a native flag

**Why special handling is needed:** Position and size may indicate a subscript, but the documented PyMuPDF observations do not provide an equivalent native subscript classification.

**Required behavior:** Use character geometry, origins, relative size and neighboring text as supporting evidence only when required by canonical output. Establish a subscript relationship only when the combined evidence supports it; otherwise preserve the sequence and unresolved relationship.

**Priority:** B — targeted handling.

### UC-03 — Superscript-like placement has another meaning

**Why special handling is needed:** Footnote markers, ordinal suffixes, callouts and other typography can resemble mathematical superscripts.

**Required behavior:** Preserve the PyMuPDF flag/geometry and use framework context. Do not infer exponent semantics from the flag, vertical displacement or reduced size alone.

**Priority:** A — prevent semantic overreach.

### UC-04 — Characters within one expression have mixed baselines or styles

**Why special handling is needed:** Mathematical notation can mix baseline text, indices, exponents and symbols, potentially split across spans or fonts.

**Required behavior:** Preserve character-level geometry and span/font context where the framework output loses a required relationship. Keep measured displacement separate from the interpreted subscript/superscript relation.

**Priority:** B — targeted handling where the framework is insufficient.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve native span superscript flags, text, font context and available geometry; do not assign mathematical meaning automatically. |
| **B — Targeted follow-up** | Assess subscripts and unresolved cases using existing character geometry and surrounding context. |
| **C — Post-production if demonstrated** | General typographic role classification or font-metric reconstruction. |

## 4. Canonical requirements

- Preserve the native superscript signal separately from any semantic relationship.
- Preserve source text, span/character references and geometry needed for a justified relation.
- Distinguish superscript/subscript position from exponent/index meaning.
- Represent unresolved relationships without changing the raw character sequence.
- Reuse existing text, geometry and provenance contracts; no new typographic model is authorized here.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Native superscript evidence survives | Span flag is retained and traceable to its source span. |
| Trace flags are not conflated | Text-trace font flags are not treated as carrying the TextPage superscript bit. |
| Subscripts are handled without a native label | Candidate subscript relations use measured geometry and remain qualified. |
| Footnote/ordinal cases are not misclassified | Similar placement does not automatically become a mathematical exponent. |
| Mixed-style expressions survive | Character order and relevant geometry/font context remain available. |
| Ambiguity is preserved | Insufficient context does not force a semantic relation. |

Validation must include true exponents, subscripts, footnote markers, ordinal suffixes, and ordinary text with raised/lowered characters.

## 6. Open questions

1. Does the selected framework already expose superscript/subscript relationships, or only the underlying text and geometry?
2. Does canonical output need explicit subscript/superscript roles, or is preserved text plus framework/native evidence sufficient initially?
3. What evidence threshold is required before the reader asserts a mathematical exponent or index?

## 7. PyMuPDF references

- [TextPage and extraction hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Page text, drawing and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)
- [Low-level text trace](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)

The repository declares `pymupdf>=1.28.0`, not an exact version. Confirm the resolved runtime version and its API behavior before implementation; these references describe the documented framework surface and are not a substitute for that check.
