# SD-01 — Character Extraction and Text Preservation

> **Working Solution Design — 2026-12-05**
>
> This SD defines the character-handling requirements for the PyMuPDF-based reader. It is intentionally limited to behavior the reader must add or protect beyond PyMuPDF's native extraction. It is not a PDF parser design, a font engine, or implementation authorization.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-01 |
| Parent Problem Definition | PD-01 — Character Extraction and Identity |
| Status | Proposed; validation requirements defined; open questions remain |
| Implementation | No production changes authorized |
| Investigation record | [PD-01 investigation](pd-01-character-extraction-and-identity.md) |
| Corpus and source descriptions | [PDF test data](../../testdata/README.md) |

## 1. Problem context and evidence boundary

PD-01 asks what characters are represented in the PDF, what character and glyph information is available, and where extracted character observations differ from their visual representation.

This design approaches the problem independently of the existing document pipeline. The objective is to establish what can be reconstructed from the original PDF and deterministic PyMuPDF observation structures—not to make existing pipeline output look more plausible.

The design has four cooperating responsibilities:

1. Preserve each character observation exactly as reported by PyMuPDF, including its original extraction hierarchy and provenance.
2. Preserve text-trace glyph events independently and assess whether they correspond to character observations.
3. Enrich unresolved or conflicting cases with font/PDF mapping evidence owned by PD-23.
4. Use source rendering to adjudicate selected visual-correspondence questions without claiming semantic meaning that the evidence does not establish.

The output is an evidence inventory and a set of separately recorded assessments. It is not a corrected text string, reading-order reconstruction, mathematical parser, or semantic character classifier.

### 1.1 Identity distinctions that must remain separate

The design must not collapse these distinct concepts:

1. **PDF character code** — the code value represented in a PDF text-showing operation.
2. **CID** — a character identifier used by applicable composite-font mechanisms.
3. **Glyph ID** — an index in a particular font program's glyph set.
4. **Unicode value** — the Unicode value reported by PyMuPDF or established through a PDF/font mapping.
5. **Glyph outline / rendered mark** — the shape produced by the font and rendering process.
6. **Grapheme / user-perceived character** — a character as perceived by a reader, potentially represented by multiple Unicode values.
7. **Semantic role** — a contextual interpretation such as Greek letter, vector marker, operator, exponent, footnote marker, or prose character.

These may correspond one-to-one in simple cases. The design must also support one-to-many, many-to-one, conflicting, and unresolved relationships.

### 1.2 Evidence boundary

The normal input is a captured PyMuPDF observation bundle with a known source hash, capture version/configuration, page context and observation hierarchy. It is not an arbitrary customer-data interface and does not require every downstream operation to reopen an arbitrary PDF.

The original PDF remains available as an authoritative source for targeted investigation, including PDF-object/font mapping inspection and reproducible rendering. Those activities are triggered when the captured observations do not answer a question. They do not replace or mutate the original capture.

PD-01 must provide character evidence and explicit absence/uncertainty to adjacent problems. It does not own:
- Reading-order reconstruction — PD-02.
- Word, sentence, paragraph and grapheme grouping — PD-03, with character evidence retained by PD-01.
- Baseline and spatial relationship interpretation — PD-04.
- Mathematical recognition and structure — PD-05 through PD-09.
- Table and figure structure — PD-10 through PD-16.
- Vector drawing reconstruction — PD-17.
- Ambiguity, provenance and completeness concerns — PD-20 through PD-22.

### 1.3 Identity and interpretation boundary

A character record may state what PyMuPDF reported. A glyph correspondence or semantic interpretation must state what additional evidence supports it. If the source evidence does not establish the relationship, preserve the uncertainty.

## 2. PyMuPDF input used by this design

Use the framework's existing extraction capabilities. Do not implement a second PDF text or font parser.

| PyMuPDF capability | Use |
|---|---|
| `Page.get_text("rawdict")` | Primary character input. Retains block/line/span hierarchy; each character provides `c`, `origin`, `bbox`, and `synthetic`. The containing span provides text/font context. |
| `Page.get_text("dict")` | Span-level text and formatting view; use only where needed to retain or check the parent text representation. |
| `Page.get_texttrace()` | Optional diagnostic input. If captured, preserve it independently; use it to investigate selected unresolved cases. It exposes Unicode and font-relative glyph IDs with geometry and rendering information. It is not required for every page or every character. |
| Original PDF and rendering | Targeted investigation only when framework observations do not answer a material question. |

PyMuPDF's raw character record reports Unicode, not a complete semantic identity chain from PDF character code through CID and font glyph. The reader accepts that framework boundary. It does not reconstruct that chain as a normal processing step.

Framework references:
- [PyMuPDF TextPage / RAWDICT](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [PyMuPDF get_texttrace](https://pymupdf.readthedocs.io/en/latest/functions.html)

## 3. Required handling

The following are reader use cases, not separate PDF-processing engines.

### UC-01 — Ordinary extracted text

**Why special handling is not needed:** PyMuPDF already extracts ordinary text and provides its character and span structure.

**Required behavior:** Preserve the extracted sequence and source references. Do not add character-level reconstruction or re-tokenization where the framework output is sufficient.

**Priority:** Pass-through.

### UC-02 — Multiple Unicode values representing one perceived character

**Why special handling is needed:** A user-perceived character may contain multiple Unicode code points, such as a base character and combining mark. A compatibility ligature may also normalize to multiple code points. A character record, code point, glyph, and grapheme are not interchangeable units.

**Required behavior:**
- Preserve the exact raw Unicode string/sequence reported by PyMuPDF.
- Do not assume one character record equals one Unicode code point or one grapheme.
- Keep normalization as a separate, traceable representation; never replace the raw value.
- Perform grapheme grouping only if the canonical document contract requires it. PD-03 owns that grouping.

**Priority:** A — required for source-text integrity.

### UC-03 — Unusual or unresolved extracted values

Examples include replacement characters, control values, private-use values, and values for which the intended symbol is not established.

**Why special handling is needed:** The reported Unicode value may not identify the visible or intended symbol. Guessing, deleting, or substituting it can silently change source content.

**Required behavior:**
- Preserve the exact raw value and source reference.
- Mark the mapping/display result unresolved when no supported mapping exists.
- Do not infer meaning from a font name, code point, or glyph ID alone.
- Use text-trace, font/PDF evidence, or source rendering only when the unresolved value materially affects canonical content.

**Priority:** A — preserve and expose uncertainty. Full resolution is not required for the initial reader.

### UC-04 — Visible marks that are not extracted text

**Why special handling is needed:** A visible symbol may be drawn as vector geometry or contained in an image rather than emitted as a text character.

**Required behavior:** Do not fabricate a character record. Preserve or reference the framework's drawing/image evidence and leave reconstruction to the owning graphics, figure, OCR, or mathematical problem.

**Priority:** A — do not invent text; detailed graphical reconstruction is outside SD-01.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve raw extracted text; preserve multi-code-point sequences; keep derived normalization/display separate; retain unresolved values and do not invent text for non-text marks. |
| **B — Targeted follow-up** | Use text-trace/font/rendering diagnostics for selected cases where uncertainty materially affects canonical content. |
| **C — Post-production if demonstrated** | Build lower-level PDF character-code/CID/font-program/glyph reconstruction or broad automatic visual adjudication. |

The initial implementation should concentrate on the small A-tier set (the highest-value special handling, approximately the top 10%). B is invoked by demonstrated need. C is not part of the initial reader.

## 4. Canonical text requirements

The reader must retain the distinction between source text and derived presentation:

- **Raw text:** exact Unicode value/sequence reported by PyMuPDF; immutable.
- **Normalized text:** optional derived value, with the transformation recorded.
- **Display text:** optional presentation value, with mapping status and any limitation recorded.
- **Source reference:** identifies the exact captured character/span and page.

The existing extraction model already has `RawCharacter` and `TextRepresentation` fields for raw, normalized and display text, transformation records, mapping status and source references. Reuse that contract; do not introduce a new character model in this SD.

A canonical consumer must not treat an empty or transformed display value as proof that the source contained no text. It must retain access to the raw value and unresolved status.

## 5. Validation requirements

Validation uses source PDFs and controlled fixtures. Corpus examples and their descriptions remain in the project-level test-data documentation; adding corpus samples must not require an SD update.

| Requirement | Test evidence |
|---|---|
| Ordinary text passes through | Extracted raw text and sequence are preserved exactly. |
| Multi-code-point content is preserved | Combining sequences and compatibility ligatures retain their raw code-point sequence; derived normalization is separate. |
| Unresolved values are not silently changed | Replacement, control and private-use values remain available with unresolved status where no supported mapping exists. |
| Transformations are auditable | Every changed normalized/display value identifies its source and transformation. |
| Character provenance survives | Each character remains traceable to its source page and rawdict location. |
| Diagnostics do not invent identity | Optional text-trace evidence may support or leave a case unresolved; it must not force a unique match without evidence. |
| Non-text marks are not fabricated as characters | Drawing/image-only marks remain non-text evidence and are routed to the relevant owner. |
| Missing and failed extraction are distinguishable | Empty, unavailable, unsupported and failed observations are not silently treated as successful empty text. |

Validation must include positive, negative, ambiguous and unavailable outcomes. A plausible display string alone is not evidence of correctness.

## 6. Open questions

1. Does the canonical document require explicit grapheme boundaries, or is preserving the Unicode sequence sufficient for the initial reader? PD-03 owns the grouping decision.
2. What is the canonical display policy when raw text is present but its mapping is unresolved?
3. Should `get_texttrace()` run only in targeted diagnostics, or is there a demonstrated canonical-content requirement for routine capture?
4. Which normalization forms, if any, are required by canonical consumers? Raw text must remain unchanged regardless.
5. Does the canonical document need individual character records, or are span-level text plus source references sufficient for ordinary content?

## 7. Decision log

| Decision | Rationale |
|---|---|
| Use PyMuPDF's native character extraction; do not build a PDF/font decoding engine. | The reader's responsibility is to consume the selected framework, not reimplement its internals. |
| Preserve raw Unicode independently of normalized/display text. | Normalization or font-specific display handling must never destroy the source evidence. |
| Do not routinely correlate every rawdict character with text-trace glyph events. | The extra work is justified only for selected unresolved cases; rawdict is sufficient for ordinary text extraction. |
| Do not assign semantic roles in SD-01. | Meaning such as exponent, vector marker or footnote role belongs to downstream structural problems. |

## Change history

| Date | Change |
|---|---|
| 2026-12-05 | Recreated SD-01 as a reader-focused design. Removed corpus examples, exploratory statistics, generic lifecycle/process descriptions, and PDF-engineering work not required by the initial reader. Retained the original Problem Context and Evidence Boundary section. |
