# SD-01 — Character Extraction and Text Preservation

> **Solution Design — adversarially reviewed 2026-12-06**
>
> This SD defines the character-handling requirements for the PyMuPDF-based reader. It is intentionally limited to behavior the reader must add or protect beyond PyMuPDF's native extraction. It is not a PDF parser design, a font engine, or implementation authorization.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-01 |
| Parent Problem Definition | PD-01 — Character Extraction and Identity |
| Status | Revised after adversarial review; bounded design decisions complete; version-specific qualification remains mandatory |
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

The normal input is a captured PyMuPDF observation bundle with a known source hash, exact PyMuPDF/MuPDF versions, capture options/flags, page context and observation hierarchy. The project dependency currently permits `pymupdf>=2.2,<2.3`; this design therefore targets the 2.2 API family and requires the resolved runtime version to be recorded. The original PDF remains the authoritative visual source for targeted investigation.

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

Use PyMuPDF's existing extraction capabilities. Do not implement a second PDF text or font parser.

| PyMuPDF capability | Use |
|---|---|
| `Page.get_text("rawdict", sort=False, flags=...)` | Primary character-level observation. Retains block/line/span hierarchy; each character provides `c`, `origin`, `bbox`, and (in the supported modern API) `synthetic`. The containing span supplies font/size/color/flags and the line supplies `dir` and `wmode`. Preserve the exact flags and output without sorting or normalization as the baseline. |
| `Page.get_text("dict", sort=False, flags=...)` | Parallel span-level text and formatting view. Use to compare the span string with the ordered character values and retain formatting metadata; it is not a replacement for rawdict. |
| `Page.get_texttrace()` | Optional, independently preserved diagnostic. It exposes per-character tuples containing Unicode, font-relative glyph ID, origin and bbox, plus span `seqno`, `dir`, `wmode`, `bidi`, `type`, `opacity`, `layer`, font and size. It is not a one-to-one replacement for rawdict: it has no block/line hierarchy and does not synthesize missing spaces. |
| Original PDF and rendering | Targeted investigation only when PyMuPDF observations do not answer a material question. |

PyMuPDF's raw character record reports the character value selected by MuPDF's text extraction, not a complete identity chain from PDF character code through CID and font glyph. The extraction flags matter: the default flag set includes `TEXT_USE_CID_FOR_UNKNOWN_UNICODE`, and `TEXT_PRESERVE_LIGATURES` / `TEXT_PRESERVE_WHITESPACE` affect the returned values. Preserve the actual flag set; do not assume every `c` is an unambiguous Unicode mapping from the PDF. The reader does not reconstruct the PDF character-code/CID/font-glyph chain as a normal processing step.

PyMuPDF API references:
- [PyMuPDF TextPage / RAWDICT](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [PyMuPDF get_texttrace](https://pymupdf.readthedocs.io/en/latest/functions.html)

## 3. Required handling

The following are reader use cases, not separate PDF-processing engines.

### UC-01 — Ordinary extracted text

**Why special handling is not needed:** PyMuPDF already extracts ordinary text and provides its character and span structure.

**Required behavior:** Preserve the extracted sequence and source references. Do not add character-level reconstruction or re-tokenization where PyMuPDF output is sufficient.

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

**Required behavior:** Do not fabricate a character record. Preserve or reference PyMuPDF drawing/image evidence and leave reconstruction to the owning graphics, figure, OCR, or mathematical problem.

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

## 6. Decisions and bounded deferrals

1. The initial reader preserves the exact PyMuPDF character values and their order. Explicit grapheme segmentation is not required; PD-03 may use grapheme boundaries only if a demonstrated student-display need arises.
2. When mapping is unresolved, retain the raw value and show a neutral unresolved representation that does not masquerade as a corrected character. The original page remains available for visual inspection.
3. `get_texttrace()` is targeted diagnostic evidence, not a mandatory second full-page capture. Capture it routinely only if the selected capability profile demonstrates that glyph/visibility information is needed and its storage cost is justified.
4. No Unicode normalization is applied to the source-preserving value. Any normalized search/display value is separate and reversible to its raw source.
5. Preserve character-level observations in the source evidence layer. Canonical student content may use spans or larger units where that preserves exact text and adequate source mapping; do not force every ordinary character into a separate visible content node.

## 7. Adversarial API and fidelity review

### 7.1 Distinguish rawdict, dict, words and text-trace evidence

The PyMuPDF APIs are complementary and must not be treated as interchangeable:

- `Page.get_text("rawdict")` is the primary hierarchical character observation: page → blocks → lines → spans → `chars`. A raw character supplies `c`, `origin` and `bbox`; the line supplies writing direction (`dir`) and writing mode (`wmode`). The span supplies font and typographic context. In the supported API family, preserve the `synthetic` field when present; do not discard it or assume it proves a source-authored glyph.
- `Page.get_text("dict")` retains the same hierarchy but stores span text as a string. Use it as a cross-check and formatting view, not as an independent source of truth.
- `Page.get_text("words")` returns word strings and bounding boxes plus block/line/word indices. It is a useful diagnostic view, but it does not preserve character identity, span formatting or all whitespace/ligature detail.
- `Page.get_texttrace()` returns lower-level paint/text-run evidence. Its character tuple includes Unicode, font-relative glyph ID, origin and bbox. Its spans can contain characters from different visual lines; characters are not guaranteed to be in a simple spatial order; automatically generated spaces are absent. It must not be zipped positionally to rawdict characters or treated as a complete hierarchy.

### 7.2 Preserve extraction configuration and known transformations

The capture record must retain the exact PyMuPDF version, embedded MuPDF version, output option, `flags`, `clip`, `sort`, and any relevant OCR/layout options. In particular:

- `TEXT_PRESERVE_LIGATURES` controls whether supported ligatures remain as ligature values or are expanded.
- `TEXT_PRESERVE_WHITESPACE` controls preservation of whitespace values.
- `TEXT_INHIBIT_SPACES` changes MuPDF's insertion of spaces where PDF text positioning implies a gap.
- `TEXT_DEHYPHENATE` can remove a line-ending hyphen and join text across lines; it is a derived transformation and must not be used for the immutable source baseline.
- `TEXT_USE_CID_FOR_UNKNOWN_UNICODE` affects how unknown character mappings are represented.

Do not silently change flags between pages or versions. Do not interpret a changed extraction result as a changed source PDF until the capture configuration and engine versions have been compared.

### 7.3 Glyph correspondence is not character identity

A text-trace glyph ID is font-relative, not a globally stable glyph identity and not the PDF character code or CID. A Unicode value, glyph ID, font name, rendered outline and semantic role are distinct evidence types. A matching glyph ID in different fonts does not establish the same character. A glyph ID may help investigate an unresolved replacement value, but must not force a mapping without corroboration from font/PDF mapping evidence or visual rendering.

Text-trace span `seqno` describes paint sequence, not student reading order. `type`, `opacity`, `layer` and overlap evidence can help identify invisible, clipped or covered text; invisibility does not mean the underlying extracted value may be deleted. Retain it with an explicit presentation/disposition decision.

### 7.4 Source-preserving treatment of difficult cases

The reader must preserve, without speculative correction:

- Ligatures, combining sequences, variation selectors, non-breaking spaces, tabs and unusual whitespace exactly as returned under the recorded flags.
- Replacement, control, private-use and unknown values, including their original code points/strings and source addresses.
- Duplicate or overlapping text, hidden OCR layers, zero-opacity text and text covered by later-painted objects.
- Text that appears visually but is represented by paths, images or shading; do not fabricate a text character where no text observation exists.
- Extraction failures, empty results, unavailable observations and unsupported content as distinct outcomes.

A student-facing renderer may choose a readable display form, but it must not overwrite or discard the source value. A display substitution must be visibly marked as unresolved or derived and remain traceable to the source page region.

## 8. Validation additions and implementation entry checks

Before this design is considered implementation-qualified for a concrete PDF profile, verify against the exact resolved PyMuPDF 2.2.x build:

1. Rawdict output and `synthetic` behavior, including whether character `c` values can be multi-code-point strings in the chosen API/build.
2. The actual default and explicitly selected extraction flags, especially ligature, whitespace, generated-space and unknown-CID behavior.
3. Text-trace tuple shape and `seqno`/visibility behavior; prove no positional one-to-one assumption is made between text-trace and rawdict.
4. Source-to-display fidelity for combining marks, ligatures, private-use/replacement values, hidden text and non-text visible marks.
5. Stable source references from each retained character to its rawdict block/line/span/character position and page.

Use independently inspected PDFs and rendered page regions as expected evidence. Unit tests of mapping helpers alone do not establish character fidelity through the complete PDF-to-canonical-to-student-display path. These are qualification requirements, not authorization to build a lower-level font engine.

## 9. PyMuPDF references

- [TextPage and RAWDICT structure](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)
- [Page.get_texttrace() and low-level text information](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [PyMuPDF 2.2 change log](https://pymupdf.readthedocs.io/en/latest/changes.html)

## Change history

| Date | Change |
|---|---|
| 2026-12-05 | Recreated SD-01 as a reader-focused design. Removed corpus examples, exploratory statistics, generic lifecycle/process descriptions, and PDF-engineering work not required by the initial reader. Retained the original Problem Context and Evidence Boundary section. |
| 2026-12-06 | Adversarially reviewed PyMuPDF 2.2 character, text-trace, extraction-flag and glyph-evidence behavior; clarified source-preservation and targeted-diagnostic boundaries. |
