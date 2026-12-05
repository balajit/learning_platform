# SD-03 — Text Grouping and Continuity

> **Working Solution Design — 2026-12-05**
>
> This SD defines the reader behavior needed to preserve text grouping and continuity beyond the selected document framework's native output. It does not define a tokenizer, language parser, or general-purpose text-layout engine.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-03 |
| Parent Problem Definition | PD-03 — Text Grouping and Continuity |
| Group | Text Reconstruction (PD-02–PD-04) |
| Status | Proposed; validation requirements defined; open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-03 asks how extracted text elements form words, sentences, paragraphs and other continuous text regions without introducing unsupported spaces or boundaries.

The selected document framework is the primary source for ordinary text grouping. The reader should preserve its grouping where sufficient and add only the handling needed to prevent information loss or resolve demonstrated gaps. Character and source evidence from PD-01 and ordering from PD-02 remain available; grouping must not rewrite either.

A visual gap is evidence, not proof of a word or paragraph boundary. Likewise, adjacent extraction elements are not necessarily continuous text.

## 2. Framework input used by this design

Use the framework's text elements, grouping hierarchy and source references. Use PyMuPDF word/span/character observations and geometry only when needed to preserve source correspondence or investigate a material grouping ambiguity. Do not rebuild word or paragraph segmentation already supplied adequately by the framework.

## 3. Required handling

### UC-01 — Framework provides ordinary word and paragraph grouping

**Why special handling is not needed:** The framework already groups ordinary text into usable text units.

**Required behavior:** Preserve the grouping and sequence. Do not re-tokenize or reconstruct spaces from coordinates when the framework output is sufficient.

**Priority:** A — pass-through.

### UC-02 — Text is split across extraction elements but is visually continuous

**Why special handling is needed:** A word or sentence may be represented by multiple spans or lines because of formatting, line wrapping, or provider segmentation.

**Required behavior:** Preserve the source elements and use framework grouping/continuation relationships where available. Join elements only when the framework or corroborating source evidence establishes continuity. Keep the original segmentation traceable.

**Priority:** A — prevent accidental loss of continuity.

### UC-03 — Apparent spaces or gaps do not establish a boundary

**Why special handling is needed:** Typography, justification, columns, inline objects and formatting can create gaps that do not correspond to semantic boundaries.

**Required behavior:** Do not insert spaces, split words, or start paragraphs solely from a fixed geometric gap. Prefer framework grouping; otherwise preserve separate elements and mark the boundary unresolved.

**Priority:** A — avoid invented boundaries.

### UC-04 — Line breaks, paragraph boundaries, and multi-code-point text

**Why special handling is needed:** A line break may be a wrap rather than a paragraph boundary; multiple Unicode values may represent one perceived character; and a paragraph may continue across page or region boundaries.

**Required behavior:** Use framework paragraph/continuation structure where available. Keep line and paragraph boundaries distinct. Preserve raw Unicode sequences as required by SD-01; grapheme grouping must not alter source text. Cross-page continuity is only established when supported by the framework or explicit evidence.

**Priority:** B — targeted handling where framework grouping is insufficient.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve framework grouping, source text and boundaries; avoid unnecessary re-tokenization, inserted spaces or inferred paragraph breaks. |
| **B — Targeted follow-up** | Resolve material split/join and continuation cases using framework relationships and source observations. |
| **C — Post-production if demonstrated** | Build language-specific segmentation, broad semantic paragraph inference, or a custom grapheme engine. |

## 4. Canonical text-grouping requirements

- Preserve the framework's grouping hierarchy and ordered child relationships.
- Preserve source text and source references for every grouped element.
- Keep line, word, sentence and paragraph boundaries distinct where the framework provides them.
- Represent a derived join or split separately and record its source elements and reason.
- Do not force unresolved boundaries into a single text string.

Reuse existing canonical text and provenance contracts where sufficient. This SD does not authorize a new text model.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Ordinary grouping passes through | Framework word/paragraph structure is preserved unchanged. |
| Split text remains recoverable | Elements joined by the framework or supported evidence retain their original source references. |
| No unsupported spaces are added | Gaps and formatting differences do not create invented separators. |
| No unsupported boundaries are introduced | Wrapped lines and continuous text are not split into false paragraphs. |
| Raw character sequence survives | Grouping does not alter the raw text established by SD-01. |
| Uncertain continuity remains explicit | Ambiguous joins/splits are preserved as separate or unresolved elements. |

Validation must include ordinary prose, formatted spans, wrapped lines, multi-code-point sequences, and ambiguous boundaries. Output fluency is not proof of source fidelity.

## 6. Open questions

1. Which grouping levels does the selected framework expose and retain: words, lines, sentences, paragraphs, or only larger text items?
2. Does the canonical document need explicit sentence boundaries, or are framework paragraph/line groups sufficient for the initial reader?
3. How should unresolved joins and splits be represented without creating a parallel text model?
4. Which cross-page continuation relationships are already provided by the framework, and which belong to PD-19?

