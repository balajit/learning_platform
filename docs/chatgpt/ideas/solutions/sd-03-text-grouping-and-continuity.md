# SD-03 — Text Grouping and Continuity

> **Solution Design — adversarially reviewed 2026-12-06**
>
> This SD defines the reader behavior needed to preserve text grouping and continuity beyond PyMuPDF's native extraction and layout output. It does not define a tokenizer, language parser, or general-purpose text-layout engine.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-03 |
| Parent Problem Definition | PD-03 — Text Grouping and Continuity |
| Group | Text Reconstruction (PD-02–PD-04) |
| Status | Revised after adversarial review; bounded design decisions complete; version-specific qualification remains mandatory |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-03 asks how extracted text elements form words, sentences, paragraphs and other continuous text regions without introducing unsupported spaces or boundaries.

PyMuPDF 2.2 provides direct text observations through `Page.get_text("dict"/"rawdict"/"words")` and derived layout/semantic grouping through `Document.to_json()`, `to_markdown()` and `to_text()`. Direct extraction hierarchy and text values are the source evidence; layout classifications such as paragraph, list-item, title or footnote are interpretations. Preserve both distinctly. Character evidence from PD-01 and ordering from PD-02 remain available; grouping must not rewrite either.

A visual gap is evidence, not proof of a word or paragraph boundary. Likewise, adjacent extraction elements are not necessarily continuous text.

## 2. PyMuPDF input used by this design

Use `Page.get_text("rawdict", sort=False)` and `Page.get_text("dict", sort=False)` for the direct block/line/span hierarchy and character/span values. `Page.get_text("words", sort=False)` is a supplementary word-and-bbox view, not a full-fidelity text source. Use PyMuPDF 2.2 layout JSON/Markdown output as a separate grouping hypothesis where useful. Do not rebuild ordinary grouping when the layout result is supported by source observations; do not mistake a layout label for proof of semantic grouping.

## 3. Required handling

### UC-01 — PyMuPDF provides usable ordinary text grouping

**Why special handling is not needed:** The direct TextPage hierarchy and/or PyMuPDF layout output already supplies a grouping that is supported by the source page.

**Required behavior:** Preserve the grouping and sequence with source references. Do not re-tokenize or reconstruct spaces from coordinates when PyMuPDF output is sufficient.

**Priority:** A — pass-through.

### UC-02 — Text is split across extraction elements but is visually continuous

**Why special handling is needed:** A word or sentence may be represented by multiple spans or lines because of formatting, line wrapping, or provider segmentation.

**Required behavior:** Preserve the source elements and use PyMuPDF's observed grouping and layout-derived continuation relationships where available. Join elements only when PyMuPDF layout output or corroborating source evidence establishes continuity. Keep the original segmentation traceable.

**Priority:** A — prevent accidental loss of continuity.

### UC-03 — Apparent spaces or gaps do not establish a boundary

**Why special handling is needed:** Typography, justification, columns, inline objects and formatting can create gaps that do not correspond to semantic boundaries.

**Required behavior:** Do not insert spaces, split words, or start paragraphs solely from a fixed geometric gap. Prefer source-backed PyMuPDF layout grouping; otherwise preserve separate elements and mark the boundary unresolved.

**Priority:** A — avoid invented boundaries.

### UC-04 — Line breaks, paragraph boundaries, and multi-code-point text

**Why special handling is needed:** A line break may be a wrap rather than a paragraph boundary; multiple Unicode values may represent one perceived character; and a paragraph may continue across page or region boundaries.

**Required behavior:** Use the observed block/line structure and layout-derived paragraph/continuation relationships where available. Keep line and paragraph boundaries distinct. Preserve raw Unicode sequences as required by SD-01; grapheme grouping must not alter source text. Cross-page continuity is only established when supported by PyMuPDF layout output or explicit evidence.

**Priority:** B — targeted handling where PyMuPDF grouping is insufficient.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve raw text, observed block/line/span boundaries and supported layout grouping; avoid unnecessary re-tokenization, inserted spaces or inferred paragraph breaks. |
| **B — Targeted follow-up** | Resolve material split/join cases using source observations, layout output and visual evidence; keep cross-page continuation with PD-19. |
| **C — Post-production if demonstrated** | Build language-specific segmentation, broad semantic paragraph inference, or a custom grapheme engine. |

## 4. Canonical text-grouping requirements

- Preserve the direct PyMuPDF TextPage hierarchy and any layout-derived grouping as separate, linked evidence.
- Preserve source text and source references for every grouped element.
- Keep line, word, sentence and paragraph boundaries distinct where PyMuPDF provides them.
- Represent a derived join or split separately and record its source elements and reason.
- Do not force unresolved boundaries into a single text string.

Reuse existing canonical text and provenance contracts where sufficient. This SD does not authorize a new text model.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Ordinary grouping passes through | PyMuPDF word/paragraph grouping is preserved unchanged where it is supported by the source. |
| Split text remains recoverable | Elements joined by PyMuPDF layout evidence or other supported source evidence retain their original source references. |
| No unsupported spaces are added | Gaps and formatting differences do not create invented separators. |
| No unsupported boundaries are introduced | Wrapped lines and continuous text are not split into false paragraphs. |
| Raw character sequence survives | Grouping does not alter the raw text established by SD-01. |
| Uncertain continuity remains explicit | Ambiguous joins/splits are preserved as separate or unresolved elements. |

Validation must include ordinary prose, formatted spans, wrapped lines, multi-code-point sequences, and ambiguous boundaries. Output fluency is not proof of source fidelity.

## 6. Open questions

## 6. Decisions and bounded deferrals

1. The immutable text baseline is the exact span/character value and order returned by PyMuPDF under recorded extraction flags. Grouping is a separate interpretation and may not mutate that baseline.
2. Preserve the block → line → span → character hierarchy from `rawdict`; do not assume each block is a paragraph, each line is a sentence, or each span is a word. The `words` view is supplementary and can be configured with delimiters, so it is not the authoritative tokenization.
3. Do not add sentence segmentation or language-specific tokenization to the initial reader. The student needs faithful content and readable structural grouping; sentence boundaries are not required unless a concrete consumer demonstrates the need.
4. Cross-page paragraph continuity belongs to PD-19. This design may preserve page-local evidence that a line appears incomplete but must not join content across pages on a hyphen, punctuation or proximity heuristic.
5. An unresolved join/split remains as separate source-linked units with an explicit unresolved relationship in the existing canonical/provenance capability. Do not invent a parallel text model.

## 7. Adversarial review: PyMuPDF grouping behavior and content-loss traps

### 7.1 The extraction formats are not equivalent

- `Page.get_text("rawdict", sort=False)` preserves the TextPage hierarchy down to character records. Each span's `chars` sequence must be retained with its raw `c` values and source positions.
- `Page.get_text("dict", sort=False)` preserves span text and formatting but does not expose individual character records.
- `Page.get_text("words", sort=False)` returns word strings, bounding boxes and block/line/word indices. It does not preserve character-level provenance, span formatting, or all whitespace behavior. Its optional `delimiters` parameter changes token boundaries and must not be used to define canonical source content.
- PyMuPDF's `Document.to_json()` and `to_markdown()` use the integrated layout analysis to identify classes and group content. These are useful derived structures, not a replacement for the direct text observations. A layout classifier can split or join regions incorrectly; retain the raw source hierarchy and reconcile every output item to it.

### 7.2 Extraction flags can change the apparent text

Record the exact extraction flags and preserve their effect. In particular:

- `TEXT_PRESERVE_LIGATURES` changes whether supported ligatures remain as a ligature value or are expanded into component letters.
- `TEXT_PRESERVE_WHITESPACE` controls preservation of whitespace values.
- `TEXT_INHIBIT_SPACES` controls whether MuPDF generates spaces based on positioning gaps. A generated space is an extraction interpretation, not necessarily an explicit source character.
- `TEXT_DEHYPHENATE` removes line-ending hyphens and joins text across lines/spans. It can be useful as a derived search/display candidate, but it changes source text and geometry and must not be used for the immutable baseline.
- `TEXT_USE_CID_FOR_UNKNOWN_UNICODE` affects the representation of characters whose Unicode mapping is unknown.

Never silently change these options between pages or capture runs. A source-preserving representation records the extraction output and its configuration; it does not claim that every extracted space was explicitly encoded as a PDF text character.

### 7.3 Grouping cases that must not be flattened or normalized away

Qualification must include:

- Ligatures, combining marks, variation selectors, non-breaking spaces, tabs, repeated spaces and unusual whitespace.
- Hyphenated line endings where the hyphen may be a line-wrap artifact or a real compound-word hyphen; retain both source lines and do not automatically delete the hyphen.
- Words split across spans because of font, color, size, bold/italic or superscript changes.
- Paragraphs split across lines, and visually adjacent lines that belong to separate paragraphs, list items, captions or callouts.
- Headings, numbered/bulleted lists, footnotes, equations, table cells and text inside figures; preserve their markers and reading relationships.
- Right-to-left and mixed-direction scripts, vertical text, punctuation and scripts where whitespace is not the principal word separator.
- Duplicate/invisible OCR text, overlapping text and characters drawn as vector paths rather than extracted text.
- Empty, clipped, failed and unavailable extraction outcomes.

A line break is a layout fact, not automatically a paragraph break. A blank gap is not automatically a paragraph boundary. A sequence of adjacent spans is not automatically one word. A `words` token is not necessarily a linguistic word.

### 7.4 Use layout grouping without content suppression

PyMuPDF 2.2 layout output can identify `text`, `list-item`, `title`, `section-header`, `footnote`, `caption`, `formula`, `table`, `page-header` and `page-footer` boxes. Preserve every source-backed item even when its class is uncertain. In particular, repeated headers/footers may carry lesson, chapter, page or exercise context and must not be removed merely because they repeat. The default Markdown header/footer policy may exclude them; the student-material rendition must choose inclusion deliberately and reconcile its output with the source inventory.

Do not force the canonical representation to be a single plain string. Preserve typed paragraph/list/equation/table relationships where the source and canonical contract support them. Where the layout interpretation is uncertain, keep source units separate rather than flattening them into a fluent but potentially incorrect sentence.

## 8. Validation additions

For representative real PDFs, independently compare the rendered source page, rawdict observations, layout JSON/Markdown result and student-visible text. Assertions must prove:

1. Exact raw text/character sequence survives grouping, including whitespace and ligatures under the recorded flags.
2. Every derived join/split identifies all contributing source elements and preserves their original values and boundaries.
3. No line-wrap hyphen, combining mark, footnote marker, list marker, equation or cell content is silently lost.
4. Layout grouping does not suppress repeated page material or turn a heading/caption/list/footnote into ordinary prose without evidence.
5. Ambiguous boundaries remain explicitly unresolved; the output does not gain a plausible but invented space, hyphen removal or paragraph break.
6. Serialization/reload and student presentation preserve the same source text and supported relationships.

Include positive, negative, boundary, ambiguous and unsupported cases. A successful join or fluent output is not evidence of correctness; compare the source text and structure independently.

## 9. PyMuPDF references

- [TextPage and RAWDICT hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction formats and details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)
- [Document layout APIs and page output](https://pymupdf.readthedocs.io/en/latest/document.html)
- [PyMuPDF 2.2 change log](https://pymupdf.readthedocs.io/en/latest/changes.html)

