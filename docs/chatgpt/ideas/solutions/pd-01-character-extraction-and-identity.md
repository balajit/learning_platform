# PD-01 — Character Extraction and Identity

> **Working solution record — initial capture, 2026-12-05**
>
> This document is deliberately an evolving investigation record, not a claim that the algorithm or all findings are validated. Preserve earlier reasoning when refining this document. Mark corrections and superseding decisions explicitly.

## Investigation status and evidence discipline

- Problem: PD-01 — Character Extraction and Identity.
- Current state: initial solution capture; investigation incomplete.
- Primary starting sample: `e_equations.pdf`.
- Independent source material: original PDFs and the PyMuPDF observation captures under `docs/chatgpt/testdata/`.
- The existing learning-platform pipeline is excluded from establishing expected behavior.
- The English source descriptions in `docs/chatgpt/testdata/source_descriptions.en.md` are a useful independent transcription baseline, but the test-data README explicitly says they are not yet a fully adjudicated golden oracle. The original PDF remains authoritative where a visual detail is uncertain.
- No production code, extraction behavior, or problem-register entry is changed by this document.

### Evidence labels used in this record

| Label | Meaning |
|---|---|
| **Direct observation** | A value or structure explicitly exposed in a captured PyMuPDF observation or original PDF object. |
| **Source-visible** | A feature visible in the rendered original PDF. It may not be represented as extracted text. |
| **Evidence-supported interpretation** | A relationship inferred from observations and corroborated by source presentation, with its basis recorded. |
| **Hypothesis** | A plausible explanation or algorithmic approach that still needs investigation. |
| **Ambiguous / undetermined** | Available evidence does not distinguish competing interpretations. |
| **Unavailable** | The required evidence was not captured or is not exposed through the selected observation path. |

A source-visible feature is not automatically a PyMuPDF text character. A PyMuPDF character value is not automatically proof of the visual or semantic identity of the rendered mark.

---

## 1. Inputs

PD-00 owns the shared source, document, page identity, page geometry, coordinate-system and page-observation context. PD-01 consumes that context by reference; it does not redefine or recapture it.

### 1.1 Character-specific observations

PD-01 covers every character observation, whether the character occurs independently or as part of a larger text construct such as a word, text span, line, block, paragraph, or mixed text sequence. Each character retains its original extraction hierarchy and parent context. PD-01 establishes character-level evidence and source correspondence; it does not own semantic reconstruction of those larger text constructs.

Font resource characterization is a cross-feature evidence concern owned by PD-23. PD-01 retains the applicable font-context reference for each character and consumes PD-23 findings; it does not independently investigate or redefine font resources, font programs, mappings, glyph metrics, or font-specific character maps.

| Input / observation | PyMuPDF source | Relevant fields / properties | Characteristics, constraints, and availability |
|---|---|---|---|
| Character observations | `Page.get_text("rawdict")` | Character `c`, `origin`, `bbox`, `synthetic`; containing block/line/span indexes and span properties | Captured character-level evidence. The containing span provides font and text properties. Do not assume `c` alone identifies the rendered glyph unambiguously. |
| Text structure context | `dict` / `rawdict` | Blocks, lines, spans, span text and properties | Retain the native parent hierarchy and source order as reported. This is extraction structure, not necessarily semantic document structure. |
| Word observations | `words` extraction | Word text and bounding boxes, with block/line/word indexes where available | A derived extraction view. It is not a replacement for preserving character-level evidence. Use as a comparison view, not as authority over raw character observations. |
| Text trace | `Page.get_texttrace()` | Character code point/value, glyph ID, origin, bbox, font and rendering information | Lower-level evidence that may help correlate extracted characters with glyph use. It has a different structure and may not correspond one-to-one or index-for-index with rawdict characters. |
| Font context reference | PD-23 Font Resource and Glyph Characterization; page font/resource inspection and text trace | Font resource identity/reference and the applicable PD-23 evidence-record reference; character-associated glyph ID where reported | PD-01 preserves which font context applies to a character observation, but PD-23 owns characterization of font resources, font programs, mappings, glyph identity and metrics. Do not duplicate or independently redefine that investigation here. |
| PDF-level character mapping evidence | Original PDF font dictionaries, encodings, CMaps, `ToUnicode`, font programs, marked content such as `ActualText` | Character-code-to-CID/glyph/Unicode mapping evidence, where present | Requires investigation of the actual PDF objects. Availability and correctness vary by document; this may require targeted PDF-object inspection beyond the current page capture. |

### 1.2 Current character observations for the first sample

The earlier inspection of `docs/chatgpt/testdata/e_equations.pdf.pymupdf` reported the following for its first page:

- 46 text blocks.
- 233 spans.
- 1,882 rawdict character entries.
- Each rawdict character entry included `c`, `origin`, `bbox` and `synthetic`.
- `texttrace` separately recorded character Unicode values and glyph IDs.
- 29 non-ASCII character entries were noted, including private-use values U+F044 and U+F072.
- Eight entries were marked `synthetic: true`.
- One inspected U+F044 entry was associated with font `SymbolMT` and text-trace glyph ID 39.
- One inspected U+F072 entry was associated with font `Calibri` and text-trace glyph ID 0.

**Qualification:** These are reported findings from the prior inspection and should be rechecked directly against the captured observation file before being used as machine-checked facts or validation expectations. The visual page inspection previously used PyMuPDF 1.26.7, whereas the capture metadata reports PyMuPDF/MuPDF 1.28.2. The page/source identity, capture version and rendering context are owned by PD-00; the version mismatch must be resolved there before a controlled visual/extraction comparison.

The meanings of U+F044, U+F072, glyph ID 39, glyph ID 0, and the exact generation semantics of `synthetic` have not yet been adjudicated. Do not infer their meanings from the code points or font names alone.

### 1.3 Character identity is not a single identity

The investigation must keep the following distinct:

1. **PDF character code:** The code value encoded in a PDF text-showing operation. It is not necessarily Unicode.
2. **CID:** A character identifier used by some composite-font mechanisms. It is font/CMap-contextual, not a globally meaningful character identity.
3. **Glyph ID:** An index into a particular font program's glyph set. It is meaningful only with the relevant font program and context.
4. **Unicode value:** The Unicode value PyMuPDF reports for an extracted character. It may be obtained through PDF/font mappings or extraction behavior.
5. **Glyph outline / rendered mark:** The visual shape produced by the font and rendering process.
6. **Grapheme or user-perceived character:** A potentially multi-code-point sequence that a reader perceives as one character.
7. **Semantic role:** The meaning assigned in context, such as Greek letter, vector marker, operator, exponent, footnote marker, or ordinary prose character.

These identities may correspond one-to-one in simple cases, but the investigation must not assume that they always do.

### 1.4 Important source distinctions

- A single glyph may correspond to multiple Unicode code points, as with some ligatures.
- A Unicode sequence may render as a combined visual unit, as with combining marks.
- A PDF character code may map through a font encoding/CMap and may have a separate Unicode mapping.
- A glyph may be rendered without a useful Unicode mapping.
- A visible symbol may be vector drawing geometry or part of an image and therefore have no text character entry.
- A text extraction result may contain synthetic or inferred characters that are not a literal character code in the page content stream.
- Marked-content replacement text such as `/ActualText` may affect extracted text while the visible glyphs remain different.
- Duplicate, invisible, clipped, or overprinted text may exist in the PDF content even when the rendered page appears to show only one instance or none.

---

## 2. Processing Logic / Algorithm

### 2.1 Processing function

- **Function / operation:** Build a source-preserving Character Evidence Inventory for a PDF page.
- **Responsibility:** Record what the PDF and selected PyMuPDF observations establish about each extracted text character and its possible glyph correspondence, without silently correcting or semantically reinterpreting the source.
- **Inputs:** Original PDF; captured rawdict/dict/texttrace/page/font observations; capture metadata; optionally diagnostic extraction variants and rendered page evidence.
- **Output:** Immutable source observations plus separately recorded character/glyph correspondence assessments, visual adjudication references, and explicit uncertainty.
- **Preconditions:** Source file identity and capture version/configuration are known; page index and coordinate conventions are recorded; each observation retains its original source address.

This is a proposed design. It has not yet been validated as a final algorithm.

### 2.2 Proposed Character Evidence Record

A record should preserve original evidence and place interpretations in separate fields. The following is a conceptual schema, not an approved production data model.

| Field group | Candidate fields | Rule |
|---|---|---|
| Source identity | PDF SHA-256, source filename, page index, printed page label if known, capture ID | Identify the exact source and observation run. |
| Observation address | Extraction view, block index, line index, span index, character index, texttrace sequence/index if applicable | Preserve a stable path back to the captured observation. |
| Reported character | Exact `c` value, code-point sequence, code points in hexadecimal, string length | Preserve exactly as reported; do not normalize or replace. |
| Glyph evidence | Texttrace character value, glyph ID, and reference to the applicable PD-23 font resource/glyph evidence | Preserve the exact character-associated observations. Interpret glyph IDs only within the font program/resource context established by PD-23. |
| Font context | Font name, size, flags, character flags, color, opacity, writing mode, resource reference and other captured properties | Keep original reported properties; do not infer semantic meaning from style alone. |
| Geometry | Original origin, bbox, coordinate space, page transform, optional diagnostic bbox | Never overwrite original geometry with a derived or alternate bbox. |
| Extraction behavior | Extraction method, flags/options, synthetic status, text rendering mode where available | Make extraction policy explicit and reproducible. |
| Correlation assessment | Unique match, multiple candidates, no match, conflicting match, not attempted | A correlation is a derived result, not a source observation. |
| Mapping assessment | Supported, ambiguous, inconsistent, unavailable, not investigated | Explain the evidence and alternatives. |
| Visual adjudication | Not inspected, corroborated, inconsistent, visually unresolved | Link to page image/region and renderer/version when inspected. |
| Notes and provenance | Evidence references, decision rationale, investigator, date, supersedes | Preserve the history of interpretation. |

### 2.3 Proposed algorithm

1. **Establish source identity.** Verify PDF hash, page count, page index, capture timestamp, PyMuPDF/MuPDF versions and extraction options. Refuse to combine observations from different source hashes or incompatible capture runs without an explicit reconciliation step.
2. **Preserve the native character observations.** Retain every rawdict character entry in its original hierarchy and order, including entries marked synthetic. Do not normalize Unicode, replace private-use values, remove duplicates, infer spaces, or discard entries at this stage.
3. **Record exact reported values.** For each `c`, retain the exact string, its code-point sequence and hexadecimal representation. Multi-code-point strings must remain intact. Flag unusual categories (private-use, replacement, control, combining, noncharacter, or empty values) for investigation, not automatic correction.
4. **Preserve parent context.** Link each character to its rawdict block, line and span and retain the span's original font and text properties. Do not flatten away parent provenance.
5. **Preserve texttrace independently.** Record each texttrace entry as its own observation, including glyph ID, character value, font context, origin, bbox and rendering properties. Do not zip rawdict and texttrace arrays or assume their order/length is identical.
6. **Correlate observations conservatively.** Develop a matching procedure using multiple attributes such as page, font resource, character value, geometry/origin, sequence context and rendering properties. Record candidate sets and match quality. Repeated characters at identical or near-identical positions, ligatures, synthetic spaces, overlapping text and differing extraction behavior must not be forced into a unique match.
7. **Investigate font mapping where needed.** For unresolved or unusual characters, inspect the relevant PDF font resource, encoding/CMap, `ToUnicode` mapping and embedded font program when available. Keep PDF character code, CID, glyph ID and Unicode value distinct.
8. **Run diagnostic extraction variants only as separate observations.** Where supported by the pinned PyMuPDF version, compare extraction with and without relevant flags (including unknown-Unicode/CID behavior and `ActualText` handling). Record exact flags and outputs. Never overwrite the primary capture with a diagnostic variant.
9. **Inspect visual correspondence.** Render the original page with a recorded renderer/version and inspect representative unusual, ambiguous or conflicting regions. A visual match can corroborate appearance but does not by itself prove Unicode semantics.
10. **Classify the result.** Assign a mapping/correspondence status and explain its evidence. Keep unresolved cases unresolved.
11. **Report missing text representation separately.** If a visible mark has no corresponding text character, record that as a text-evidence gap and point to drawing/image evidence if available. Do not fabricate a character record for a drawn or image-based mark.
12. **Retain all source evidence.** The resulting inventory must allow a reviewer to navigate from each assessment back to the original PDF and exact PyMuPDF observations.

### 2.4 Correlation strategy: unresolved design issue

Rawdict and texttrace have different structures and may differ in treatment of synthetic characters, spaces, ligatures, and other cases. A simple positional zip is not defensible.

A candidate matching strategy should be investigated in stages:

- Restrict candidates to the same page and compatible font/resource context where that context is available.
- Compare exact reported character values, but allow for documented cases where a glyph maps to multiple Unicode code points or where extraction views differ.
- Compare geometry in a common coordinate space, with tolerances justified by observed precision and transformations.
- Use neighboring sequence context to disambiguate repeated characters.
- Preserve all candidate matches when more than one remains plausible.
- Record unmatched observations on both sides.
- Test duplicate/overprinted text and same-position repeated glyphs explicitly.

**Not yet decided:** Whether this should be a deterministic matching algorithm, a graph/bipartite assignment with explicit ambiguity, or a staged candidate-ranking procedure. This must be decided from actual corpus evidence and controlled fixtures.

### 2.5 Diagnostic extraction behavior to verify

The earlier investigation identified these possible PyMuPDF diagnostic dimensions:

- Unknown-Unicode handling, including the `TEXT_USE_CID_FOR_UNKNOWN_UNICODE` flag and behavior when it is omitted.
- `TEXT_IGNORE_ACTUALTEXT` to compare marked-content replacement text with extraction that ignores `/ActualText`.
- Accurate bounding-box extraction options.
- Differences between rawdict and texttrace for synthetic spaces or other inserted characters.

These names and behaviors are **investigation leads, not yet verified contracts for the captured PyMuPDF 1.28.2 environment**. Verify availability, defaults, exact semantics and version-specific behavior against the installed version and a controlled PDF before relying on them.

### 2.6 Result and uncertainty

The output must not be a “corrected character string.” It is an evidence inventory with separate assessments.

Minimum statuses:

- **Observed:** PyMuPDF reported the exact value and properties.
- **Correlated:** A defensible correspondence to a texttrace/glyph observation has been established.
- **Visually corroborated:** The rendered mark is consistent with the observation, without claiming more semantic certainty than the evidence supports.
- **Ambiguous:** Multiple plausible correspondences or meanings remain.
- **Inconsistent:** Evidence sources conflict.
- **Unavailable:** The required mapping, glyph, or visual evidence is absent.
- **Not investigated:** The question has not yet been examined.

A downstream consumer may choose a representation, but it must retain the source observation and the assessment that supports or limits that choice.

---

## 3. Limitations

| Limitation / risk | Source / algorithmic reason | Impact on result | Handling |
|---|---|---|---|
| Unicode mapping absent or incorrect | PDF font encoding or `ToUnicode` may be missing, incomplete or wrong | Extracted Unicode may not describe the visible glyph | Preserve reported value; inspect font/CMap and rendered page; classify unresolved where needed |
| Private-use Unicode | Private-use code points have no universal semantic assignment | Code point alone cannot identify intended symbol | Preserve code point and font context; inspect font mapping and visual source |
| Glyph ID is font-relative | Glyph IDs are indexes in a particular font program | Same numeric glyph ID can mean different shapes in different fonts | Always bind glyph ID to font resource/program identity |
| Ligatures and multi-code-point mappings | Multiple Unicode characters may be represented by one glyph or vice versa | One-to-one character/glyph correlation fails | Preserve both sides and model many-to-many/ambiguous mappings |
| Combining marks and grapheme clusters | User-perceived characters can comprise multiple code points and separately positioned marks | Character-level records alone do not establish grapheme semantics | Preserve code points and geometry; treat grapheme formation as a separate derived layer |
| Synthetic extraction characters | Extraction may insert inferred characters such as spaces | The character may not correspond to a literal PDF text-showing code | Preserve the synthetic flag and investigate its exact semantics; never silently treat it as source-authored |
| `/ActualText` replacement | Marked content may supply replacement text distinct from visible glyphs | Extracted string and visible marks may differ intentionally | Capture diagnostic variants and preserve both visible and replacement evidence |
| Invisible or hidden text | Text rendering mode, opacity, clipping, optional content or other PDF mechanisms may suppress visible rendering | Extracted text may not be visible to a reader | Capture rendering properties and compare against the rendered page |
| Duplicate / overprinted text | Multiple text operations may occupy the same or near-identical position | Duplicate extraction entries may not represent duplicate visible content | Preserve all entries; inspect content order, rendering and geometry |
| Clipping and crop boundaries | Text may exist in content but be clipped or outside the visible page region | Extraction may include content not visible in the displayed page | Keep page/crop geometry and clipping evidence; distinguish page content from visible content |
| Text as vector outlines | A glyph-like shape may be drawn as paths rather than emitted as text | No character entry or Unicode mapping exists | Record absence of text evidence; route shape analysis to PD-17 |
| Text embedded in raster image | The image may contain text or symbols | No text character entry is expected without OCR or external image analysis | Record image region and unavailable text evidence; OCR is outside PD-01 |
| Font subset/resource ambiguity | Font names can be reused and subset fonts can differ | Font name alone cannot establish glyph identity | Preserve resource references and inspect actual font objects/programs |
| Coordinate transformations | Page rotation, crop boxes, matrices and text transforms affect geometry | Direct bbox comparisons may be invalid across coordinate spaces | Preserve original coordinates and transform context; normalize only in a separate derived field |
| Right-to-left / vertical / rotated text | Logical order and visual order may differ | Character sequence and geometry can be misread | Preserve writing mode, direction and transforms where exposed; reading-order reconstruction is PD-02 |
| Renderer-dependent appearance | Rendering can depend on font availability, substitutions and engine behavior | A visual comparison may not exactly reproduce the intended source appearance | Record renderer/version and distinguish source evidence from rendering artifacts |
| Malformed or repaired PDF | Parser repair may change the effective object interpretation | Results may depend on repair behavior and version | Record repair/version state; preserve warnings and avoid treating repaired parse as pristine source |
| Character-level evidence is not semantics | A character's meaning depends on context | Cannot infer vector, exponent, operator or prose role from identity alone | Defer semantic grouping to relevant problem definitions; preserve source character facts |

### 3.1 Explicit boundary: a visible mark need not be a character

This is a central limitation, not an edge case.

A PDF page is a composition of text, font glyphs, paths, images and other graphical operations. A visible symbol may be:

- A text character emitted through a font.
- A glyph whose Unicode mapping is missing or misleading.
- A vector path or combination of paths.
- Part of a raster image.
- A composition of text and graphics.
- A marked-content or replacement-text construct whose extracted text differs from its visible presentation.

Therefore, PD-01 must not define “all visible symbols” as its character inventory. It establishes what character evidence exists and reports when visible source content has no corresponding text-character evidence. The broader reconstruction is covered by the relevant drawing, image and mathematical-structure problems.

---

## 4. Examples

The examples below preserve the distinction between corpus-backed source descriptions, previously reported PyMuPDF observations, and conceptual illustrations supplied during the investigation. They are not all fully adjudicated examples.

### 4.1 Corpus examples and boundary cases

| Source PDF / page / region | Input observations / source description | Processing question | What this establishes (or does not establish) |
|---|---|---|---|
| `e_equations.pdf`, printed page 198, equations of motion | The independent English source description states that velocity, displacement and acceleration are represented with vector notation in displayed equations and derivations. | Determine whether each vector arrow is a text glyph, separate drawing, image component, or another construction; correlate any character and drawing evidence without assuming the answer. | Establishes a concrete need to distinguish character identity from graphical notation. The source description alone does not establish how each arrow is encoded in the PDF. |
| `t_quantities.pdf`, printed page 607, Table C and note below table | The source description says: “Variables representing vector quantities are typeset in bold italics with arrows.” Rows include vector quantities such as velocity, acceleration, force, momentum and electric/magnetic fields. | Determine whether arrows and bold italic letters are text glyphs, separate paths, or mixed constructions; preserve the association between each notation and its quantity row. | Shows that notation can combine font styling, text identity and a separate visual mark. The note is a source-description statement and must be checked against the original page before strict assertions. |
| `a2_p09.pdf`, printed page 613, Table O | The source description identifies component names paired with graphical circuit symbols and explicitly states that exact symbol shapes require the original PDF image. | Determine whether each symbol is vector drawing, raster image, font glyph or a combination, and preserve its association with the component name. | Demonstrates that the visible information is not exhausted by extracted text. The current text description is insufficient to reconstruct exact symbol geometry. |
| `e_equations.pdf.pymupdf`, first captured page | Prior inspection reported private-use values U+F044 and U+F072, glyph IDs 39 and 0 in the respective inspected contexts, and eight synthetic character entries. | Recheck exact observation addresses; inspect corresponding font resources, mappings, texttrace records and rendered regions. | Establishes candidate cases for character/glyph mapping investigation. Their intended visual meanings remain unadjudicated. |
| `e_equations.pdf.pymupdf`, first captured page | Prior inspection reported 1,882 rawdict character entries across 46 blocks and 233 spans. | Verify counts and inspect whether each record has stable provenance and how rawdict entries correlate to texttrace. | Establishes scale and the need for reliable character-level indexing; counts do not establish semantic completeness. |

### 4.2 Conceptual mathematical examples supplied during the investigation

These are illustrative examples, not claims that the exact notation occurs in a particular corpus page.

#### A. Radical: square root of a compound expression

A human may see:

[
\sqrt{b^2 - 4ac}
]

The visible radical construct may comprise:

- A radical hook/check-like shape.
- A horizontal overbar (vinculum) extending over the radicand.
- The radicand characters (b), (2), minus, (4), (a), (c).
- A superscript relationship between (2) and (b).
- A spatial containment relationship between the overbar and the radicand.

Possible PDF realizations include a single radical font glyph plus text, multiple font glyphs, vector drawing paths plus text, or an image. The radical's horizontal bar may be a separately drawn path. Extracting the characters alone does not establish which marks form the radical or which expression is under its bar.

**PD-01 responsibility:** Report any actual text characters and their glyph evidence; do not invent a radical character if the mark is drawn or image-based.

**Related problems:** PD-04 (geometry), PD-07 (mathematical expression structure), PD-13/PD-14 (image evidence), PD-17 (vector drawings), PD-20 (ambiguity), PD-21 (provenance).

#### B. Vector arrow above a variable

A human may see a vector quantity represented by an arrow above a letter, for example (\vec{v}) or a letter with a small arrow above it.

Possible PDF realizations include:

- A single precomposed or combining Unicode/font glyph.
- A letter plus a separately positioned arrow glyph.
- A letter plus a vector path.
- A letter and arrow embedded in an image.
- A font-specific glyph whose Unicode extraction does not reveal the intended notation.

**PD-01 responsibility:** Preserve the letter's reported identity and any separately extracted arrow character/glyph. If the arrow is a path or image, record that no corresponding text character was observed.

**Related problems:** PD-04 (relative geometry), PD-05 (mathematical recognition), PD-07 (notation structure), PD-15 (figure composition where applicable), PD-17 (drawing reconstruction).

#### C. Superscript, subscript and baseline-associated notation

A human may see (r^2), (v_0), or a symbol with a prime, dot, bar or accent.

A smaller or vertically displaced character is only geometric evidence. It may be an exponent, index, footnote marker, derivative mark, accent, annotation or unrelated nearby content. PD-01 records character identity and geometry; PD-06 adjudicates superscript/subscript relationships.

#### D. Fraction with a separate bar

A human may see a numerator above a denominator separated by a horizontal fraction bar. The numerator and denominator may be ordinary text while the bar is a drawing, or the entire fraction may use a font glyph or image.

Character extraction alone cannot establish the numerator/denominator relationship or the bar's structural role.

**Related problems:** PD-04, PD-07, PD-09 and PD-17.

#### E. Multi-character symbol or combined notation

A visible mark may be produced from multiple Unicode code points (for example, a base letter plus combining mark), while a ligature may display multiple letters through one glyph. A character-by-character string model that assumes one code point equals one visible glyph loses this distinction.

**Related problems:** PD-01 directly for identity/mapping; PD-03 for grouping; PD-20 for uncertainty.

### 4.3 What these examples change about the investigation

The examples establish a boundary rule:

> **Do not model the page as if every visible mark must be a character. Model the page as source observations of multiple kinds, and record which visible elements do and do not have text-character evidence.**

This does not expand PD-01 into a complete graphics or mathematics parser. It makes PD-01's output honest and useful to those downstream investigations.

---

## 5. Validation

No validation tests have been executed as part of this initial solution capture. The following is a proposed validation inventory.

| Test / case | Source PDF and region | Expected result to establish independently | Validation method | Result |
|---|---|---|---|---|
| Ordinary ASCII character | Select a simple prose region from the corpus | Exact extracted value, parent span and glyph evidence are traceable | Compare rawdict, texttrace, font context and rendered page | Not executed |
| Non-ASCII character | Select a known non-ASCII symbol from the corpus | Preserve exact reported code point(s); establish visual correspondence or record uncertainty | Inspect source mapping and rendered region | Not executed |
| Private-use value | `e_equations.pdf`, candidate U+F044/U+F072 entries | Preserve PUA value; do not assign semantics without font/source evidence | Inspect exact observation address, font resource, CMap/ToUnicode, glyph and rendered region | Not executed |
| Unknown Unicode mapping | Controlled PDF fixture with missing or deliberately incomplete mapping | Diagnostic extraction behavior is version-specific and captured separately; no silent substitution | Compare extraction variants under pinned PyMuPDF version | Not executed |
| `/ActualText` replacement | Controlled PDF fixture with visible glyphs and replacement text | Preserve the difference between visible glyph evidence and replacement text | Compare normal and diagnostic extraction behavior; inspect marked content | Not executed |
| Ligature | Corpus example if present; otherwise controlled fixture | Establish whether one glyph maps to multiple Unicode values or vice versa | Compare source content, font mapping, texttrace and rendering | Not executed |
| Combining mark | Corpus example if present; otherwise controlled fixture | Preserve code-point sequence and positioning; do not collapse without an explicit derived layer | Inspect rawdict, texttrace and rendered output | Not executed |
| Synthetic character | `e_equations.pdf.pymupdf`, entries marked synthetic | Preserve entry and determine exactly what `synthetic` means in pinned version | Inspect source content stream and compare extraction behavior | Not executed |
| Same glyph ID across fonts | Controlled fixture with distinct font programs | Do not treat equal numeric glyph IDs as equal glyph identity | Compare resource identity and font programs | Not executed |
| Repeated/overprinted text | Corpus candidate or controlled fixture | Preserve multiple source operations and avoid false one-to-one correlation | Compare content order, coordinates, trace and rendering | Not executed |
| Invisible or clipped text | Controlled fixture | Distinguish extracted text from visible rendered text | Inspect text rendering mode, clipping, page geometry and render | Not executed |
| Text represented as vector paths | `a2_p09.pdf` Table O candidate symbol, after visual/source inspection | No fabricated text character; drawing evidence remains separately addressable | Inspect drawing observations and original PDF region | Not executed |
| Vector arrow in notation | `e_equations.pdf` or `t_quantities.pdf` candidate | Establish whether arrow is text, path, image or mixed; preserve association as unresolved until evidence supports it | Inspect rawdict, texttrace, drawings, image observations and rendered page | Not executed |
| Radical with drawn bar | Controlled fixture or corpus candidate if found | Distinguish radical glyph from separate path/image components; no semantic grouping in PD-01 | Inspect text and drawing observations together | Not executed |
| Rawdict/texttrace correlation | `e_equations.pdf.pymupdf` | All matches are unique only where evidence justifies uniqueness; unmatched/ambiguous cases remain explicit | Evaluate candidate matching against manually adjudicated regions | Not executed |
| Version reproducibility | Same source under pinned PyMuPDF/MuPDF versions | Differences are attributable to recorded versions/configurations | Repeat capture and compare observations | Not executed |

### 5.1 Validation evidence required before calling the design established

- Exact observation addresses for each selected example.
- Source PDF hash and capture metadata.
- Pinned PyMuPDF/MuPDF version and extraction flags.
- Rendered source region with renderer/version recorded.
- Relevant font resource and mapping evidence for unusual glyphs.
- Independent adjudication of what is visible.
- Explicit expected outcomes for positive, negative, ambiguous and unavailable cases.
- A record of any mismatch between the visual source, PDF-level mapping and PyMuPDF observations.

A test is not a pass merely because extraction returns a plausible string. The test must establish whether the record preserves the source evidence and correctly represents what is known and unknown.

---

## 6. Additional gaps identified for PD-01

This section is an investigation backlog, not a proposal to change the 22-problem register. Some items are PD-01 concerns; others are cross-problem dependencies that PD-01 must expose rather than solve.

| Candidate gap | Why it matters | PD-01 treatment / related problem | Status |
|---|---|---|---|
| PDF character code distinct from Unicode | Extracted Unicode may be the result of a mapping, not the original code in the text-showing operator | Preserve or obtain PDF-level code evidence where feasible; investigate source-object access | Open |
| CID and CMap resolution | Composite fonts introduce mapping layers between encoded bytes, CIDs, glyphs and Unicode | Keep identifiers distinct and font-contextual | Open |
| Font resource identity and subset identity | Font names can be reused; glyph IDs are font-program-specific | Record resource identity and inspect embedded font programs | Open |
| Glyph names and font character maps | Glyph names or cmap tables may provide additional clues but are not universal semantic truth | Treat as supporting evidence only | Open |
| Ligatures and many-to-many mapping | A glyph may represent multiple Unicode characters or a sequence may render as one unit | Explicitly support non-one-to-one correspondence | Open |
| Combining marks and grapheme clusters | One perceived character may have multiple code points and separate geometry | Preserve code points; define a separate grouping boundary | Open |
| Unicode normalization | NFC/NFD transformations can change code-point sequences | Preserve raw sequence; any normalized form must be a separate derived representation | Open |
| Replacement/control/private-use/noncharacter code points | Special values may be intentional, extraction artifacts or mapping failures | Flag for investigation, never auto-correct | Open |
| `/ActualText` and marked content | Accessible/replacement text can differ from visible glyphs | Capture and compare both forms when present | Open |
| Invisible text and rendering modes | Extracted characters may not be visible | Record rendering evidence and visible-vs-extracted distinction | Open |
| Duplicate/overprinted text | Multiple operations may render at the same location | Preserve each observation and distinguish operation identity | Open |
| Clipping and crop visibility | Text may exist but not appear in the visible page | Preserve page and clipping context | Open |
| Bidirectional and vertical writing | Extraction order, logical order and visual order may differ | Preserve writing mode/direction evidence; reading order belongs to PD-02 | Open |
| Rotated/transformed glyphs | Character geometry must account for text and page transforms | Preserve transform context; do not compare raw coordinates blindly | Open |
| Text rendered as outlines | A visible glyph may be drawing paths, not text | Explicitly report missing character evidence; PD-17 owns drawing reconstruction | Open |
| Text inside images | Image-only text is absent from text extraction absent OCR | Report image/text-evidence boundary; OCR is not PD-01 | Open |
| Optional content/layers | Visibility can depend on layer state | Investigate whether capture records visibility/configuration; likely cross-cutting source completeness concern | Open |
| Annotation and form/widget text | Visible text may originate from annotations or interactive form appearances rather than page text streams | Inventory source paths and distinguish annotation/form evidence | Open |
| Type 3 fonts | Glyphs may be defined using PDF graphics operators rather than conventional embedded font outlines | Investigate as a text/graphics boundary case | Open |
| Renderer/font substitution | Visual appearance can differ across rendering environments | Pin renderer and record substitution conditions | Open |
| Malformed/repaired documents | Parser repair may affect mappings and extraction | Preserve repair warnings and parser version | Open |
| Character extraction completeness | A successful text extraction does not prove every visible character was captured | Compare text evidence against rendered page and other source objects; PD-22 cross-cutting | Open |

### 6.1 Important distinction: not every gap belongs in PD-01

The following are dependencies or adjacent problem areas, not reasons to turn PD-01 into an all-purpose page reconstruction problem:

- Reading order and bidirectional sequence — PD-02.
- Word/paragraph/grapheme grouping — PD-03, with grapheme identity evidence retained by PD-01.
- Baselines and geometric relationships — PD-04.
- Mathematical recognition and vector notation — PD-05/PD-07.
- Superscript/subscript association — PD-06.
- Fractions, radicals, operators and equation structure — PD-07/PD-09.
- Table topology and cell ownership — PD-10/PD-11/PD-12.
- Image and figure regions/content — PD-13/PD-14/PD-15.
- Captions and figure relationships — PD-16.
- Vector paths and graphical marks — PD-17.
- Page layout and cross-page continuity — PD-18/PD-19.
- Ambiguity, provenance and completeness — PD-20/PD-21/PD-22.

PD-01 must provide evidence and explicit absence/uncertainty to these problems; it must not pre-empt their semantic conclusions.

---

## 7. Open investigation questions and next work

### 7.1 Questions requiring direct source/API investigation

1. What exact PDF font resources are associated with the U+F044 and U+F072 observations in `e_equations.pdf`?
2. What are the relevant PDF character codes, CIDs, `ToUnicode` mappings and glyph outlines, if available?
3. What does `synthetic` mean exactly in PyMuPDF 1.28.2, and under which conditions is it set?
4. How do rawdict and texttrace differ for spaces, synthetic characters, ligatures and repeated/overprinted text?
5. What is the robust way to correlate rawdict character records to texttrace records when one-to-one correspondence does not hold?
6. Which diagnostic flags exist in PyMuPDF 1.28.2, what are their defaults, and what exact changes do they cause?
7. How are `/ActualText`, missing Unicode mappings and Type 3 fonts represented by the captured APIs?
8. How can we distinguish text that is extracted but invisible, clipped or outside the visible crop from text that is actually rendered?
9. Which corpus examples contain glyphs that are drawn or embedded in images rather than emitted as text?
10. What additional evidence is needed to establish visual glyph correspondence reproducibly across renderers?

### 7.2 Recommended investigation sequence

1. Re-open the original `e_equations.pdf` and its capture; verify the previously reported counts and exact character addresses.
2. Resolve the PyMuPDF version mismatch by rendering and extracting with a consistent pinned version.
3. Inspect font resources and PDF-level mapping evidence for U+F044 and U+F072.
4. Investigate `synthetic` semantics and rawdict/texttrace correspondence.
5. Inspect one vector-arrow example in `e_equations.pdf` and one in `t_quantities.pdf`, determining whether each arrow is text, path, image or mixed.
6. Inspect the circuit-symbol region in `a2_p09.pdf` to establish how the graphical marks are represented.
7. Add controlled fixtures for missing mappings, ligatures, combining marks, `ActualText`, invisible text, clipping and duplicate text if the corpus does not supply adequate cases.
8. Only then settle the correlation algorithm and validation oracle.

### 7.3 Decisions not yet made

- Whether to preserve raw PDF character codes and full font mapping evidence in the primary capture or collect them as targeted diagnostics.
- Whether a character evidence record should represent a rawdict character, a texttrace glyph event, or both as distinct linked observations.
- The exact matching algorithm and thresholds for rawdict/texttrace correlation.
- Whether visual adjudication is mandatory for every character or only for unusual/conflicting cases.
- The confidence/status vocabulary and whether confidence is categorical only or also quantitative.
- The exact treatment of synthetic spaces and other synthetic characters.
- The boundary between character identity and Unicode grapheme formation.

No decision above should be silently assumed by an implementation.

---

## 8. Preliminary completeness observations beyond PD-01

The request to inspect what else may be missing raises a broader issue: the current 22 problems are strong coverage of page-level content reconstruction, but they may not yet define every source-to-document concern needed for a complete PDF understanding system.

The following is an **initial gap inventory for discussion**, not an approved change to the problem register. Some concerns are partially covered by existing definitions; others appear to have no explicit owner. They should be checked against the complete PDF corpus, capture schema and PyMuPDF/PDF capabilities before deciding whether to add, split or defer problem definitions.

| Candidate concern | Current coverage in PD-01..PD-22 | Why it may be missing / why it matters | Suggested disposition for later review |
|---|---|---|---|
| Tagged PDF logical structure | No explicit problem; PD-18/19 concern visual layout and continuity, PD-21 provenance | Structure trees, role maps, marked-content IDs, parent trees, artifacts and logical reading order can provide semantic evidence that is distinct from visual geometry | Candidate distinct problem or explicit cross-cutting input to PD-02/03/18/21 |
| Accessibility semantics | No explicit problem | Document language, alternate text, heading roles, table headers, figure descriptions and accessible reading order may exist independently of visual appearance | Candidate distinct problem; distinguish authored accessibility metadata from visually inferred structure |
| Document-level hierarchy | Partially covered by PD-03, PD-18 and PD-19 | Sections, chapters, heading levels, lists, footnotes, endnotes, references, glossaries and appendices extend beyond page geometry and paragraph grouping | Candidate distinct problem for logical document organization |
| Lists and nested list semantics | Partially covered by PD-03/18 | Bullets, numbering, nesting, continuation and list labels may be represented through glyphs, layout, tags or combinations | Explicitly test coverage; possibly include in document hierarchy problem |
| Footnotes, endnotes and marginalia | Partially covered by PD-16/18/19 | Superscript markers, footnote regions, continuation and note-to-anchor relationships need more than character identity or proximity | Candidate explicit relationship scope under document hierarchy / cross-region relationships |
| Hyperlinks and destinations | Capture includes links, but no dedicated problem definition | Link annotations, URI actions, internal destinations and visible link text are navigation semantics, not merely text extraction | Candidate problem or explicit scope extension, including link target provenance and safety |
| Annotations and comments | Capture includes annotations, but no dedicated problem definition | Markups, comments, stamps, free text, highlights and callouts may be visible or hidden and may refer to page regions | Candidate problem; distinguish annotation appearance, annotation metadata and underlying page content |
| Forms and widgets | No explicit problem | AcroForm fields, widget appearances, field values, names, states and calculated/interactive behavior are not ordinary page text | Candidate distinct problem if form PDFs are in scope |
| Optional content / layers | No explicit problem | Visibility can depend on optional-content configuration; the same PDF may present different visible page compositions | Candidate cross-cutting source/rendering problem |
| Rendering and compositing semantics | Partially covered by PD-13/17/18/20 | Z-order, transparency, blend modes, clipping paths, masks, overprint and occlusion can change what a reader sees | Candidate explicit rendering-evidence scope; important to distinguish content objects from visible composite result |
| OCR and image-only text | PD-14 identifies image content but OCR is not explicitly owned | Scanned pages and image-contained text have no ordinary text extraction evidence; OCR introduces a separate uncertain observation source | Explicit scope decision required: out of scope, separate problem, or optional evidence layer |
| Reused graphical resources | Partially covered by PD-13/14/17 | Form XObjects, tiling patterns, shadings, reusable resources and transformed instances can make page objects differ from visible placements | Add to graphics/image investigations if corpus or product scope requires |
| Document metadata and attachments | No explicit problem | Metadata, embedded files, document-level properties and attachments are captured but not addressed by the 22 page reconstruction definitions | Decide whether document-level evidence is part of the intended canonical source representation |
| Signatures, permissions and encryption | No explicit problem | Digital signatures, certification, encryption and permission restrictions affect source integrity, access and interpretation | Candidate source-integrity / document-envelope problem if in scope |
| Malformed, repaired and incremental PDFs | Mentioned in PD-01 limitations, not owned globally | Parser repair, incremental updates and malformed object graphs can affect every observation and reproducibility | Cross-cutting source validity and capture qualification concern |
| Color and visual encoding semantics | Partially covered by PD-17/18 | Color, line style, dash patterns, opacity and visual conventions may encode distinctions (e.g. categories, state, direction) | Add to drawing/rendering evidence inventory; semantic meaning remains context-dependent |
| Repeated page furniture and templates | Partially covered by PD-18/19 | Headers, footers, page numbers, running titles and repeated layout regions require distinguishing repeated furniture from body content | Ensure PD-18 explicitly includes detection and classification, not just geometry |
| Cross-reference resolution | Partially covered by PD-16/19 | References to figures, tables, equations, sections, pages, citations and external resources require target resolution, not just proximity | Candidate relationship-resolution scope |
| Document-wide quality measurement | PD-20/21/22 and per-problem validation partially cover it | No explicit shared method for measuring reconstruction completeness, fidelity, ambiguity rates or provenance coverage across a corpus | Candidate cross-cutting validation/quality framework, after expected behavior is independently adjudicated |

### 8.1 Corpus signals worth following up

The independent source descriptions already point to several of these concerns:

- `chem_p12.pdf` includes a two-column assessment, a continuation from the preceding page, a figure with labeled stages and caption relationships, and a self-check quiz address.
- `a2_p09.pdf` includes a table of graphical circuit symbols whose exact appearance requires the original PDF.
- `t_periodic.pdf` contains intentional empty positions and detached lanthanide/actinide rows; its spatial organization is meaningful.
- `t_quantities.pdf` includes shared unit cells and a note explaining vector notation.
- The corpus descriptions identify footers and blank note-taking areas in several pages.
- The capture inventory includes document metadata, TOC, embedded files, links, annotations, fonts, drawings and image observations, but the 22 problem definitions do not all explicitly assign responsibility for these observation families.

These are leads, not proof that every candidate requires a new problem. The original PDFs and their captured observations must be examined to determine whether the concern is present, whether PyMuPDF exposes useful evidence, and whether an existing PD already owns it.

### 8.2 Recommended completeness-review method

Before changing the 22-problem register:

1. Inventory every observation family already captured by `export_pymupdf_observations.py`.
2. Map each field and source object to one or more existing PD definitions.
3. Identify captured evidence with no clear problem owner.
4. Identify problem statements whose scope implies evidence not currently captured.
5. Inspect each original PDF for source features absent from the current inventory.
6. Check relevant PyMuPDF and PDF capabilities, distinguishing what is exposed directly from what requires lower-level PDF access or rendering.
7. Classify each candidate as: already covered, clarify existing scope, add a dependency, separate problem, explicitly out of scope, or not evidenced by this corpus.
8. Present the proposed register changes for review before editing the authoritative 22-problem register.

**Recommendation:** Do not add problem definitions merely because a PDF standard contains a feature. Add or extend a problem when it is necessary for the stated source-to-document objective, evidenced by the corpus or explicit product scope, and has distinct reconstruction/validation responsibilities.

---

## 9. Current conclusion

PD-01 cannot safely equate “character extracted by PyMuPDF” with “visible character in the PDF,” nor can it equate Unicode value, PDF character code, CID, glyph ID, glyph outline and semantic role.

The defensible initial direction is a **source-preserving character and glyph evidence inventory** that:

- Preserves every reported character and its exact provenance.
- Keeps PDF codes, CIDs, glyph IDs, Unicode values and rendered marks conceptually distinct.
- Correlates extraction views conservatively and records ambiguity.
- Uses font/PDF mapping evidence and visual inspection where necessary.
- Reports visible non-text marks as missing character evidence rather than fabricating characters.
- Leaves mathematical, graphical and document-structural relationships to their appropriate problem definitions.

**Core rule:** A character record may state what PyMuPDF reported. A glyph correspondence or semantic interpretation must state what additional evidence supports it. If the source evidence does not establish the relationship, preserve the uncertainty.

---

## 10. Change and refinement history

| 2026-12-05 | Added PD-23 as the cross-feature owner of font resource and glyph characterization. Clarified that PD-01 covers characters both independently and within larger text constructs, preserves their parent context, and consumes font evidence by reference rather than owning font characterization. | Separate reusable font evidence from character-specific evidence and prevent every reconstruction problem from independently redefining font investigation. |

| Date | Change | Reason / preserved context |
|---|---|---|
| 2026-12-05 | Initial PD-01 solution record created. Captured the initial character/glyph identity design, prior observations, correlation risks, diagnostic extraction leads, validation candidates, and unresolved questions. Added radical, vector-arrow, fraction, circuit-symbol and other non-character boundary examples. | Preserve the investigation context before refinement. Explicitly distinguish character extraction from the broader source-to-document reconstruction problem. |

| 2026-12-05 | Added an initial cross-register completeness inventory covering tagged structure, accessibility, document hierarchy, links, annotations, forms, layers/rendering, OCR, document metadata, source integrity, cross-references and corpus-level quality. | Respond to the request to identify what else may be missing without silently changing the authoritative 22-problem register. Candidates require evidence review and user adjudication. |

| 2026-12-05 | Introduced PD-00 as the owner of shared source/document/page identity, page geometry, coordinate systems, transformations and page observation context. Refactored PD-01 Inputs to retain only character-specific evidence and reference PD-00 for shared page context. | Separate page-level evidence from character-level evidence so each solution consumes a stable, shared page context instead of repeating it. |
