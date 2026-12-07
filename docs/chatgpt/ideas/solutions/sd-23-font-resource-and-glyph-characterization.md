# SD-23 — Font Resource and Glyph Characterization

**Problem:** PD-23 — Font Resource and Glyph Characterization  
**Status:** Solution design complete; PyMuPDF/source-case qualification and student-presentation validation remain open  
**Branch:** `chore/canonical-document-docs-baseline`  
**Design baseline:** [Canonical Document Contract v1](../../designs/canonical-document-contract-v1.md)  
**Related solutions:** SD-21 — Source Fidelity and Provenance; SD-22 — Completeness and Information Loss

## 1. Purpose

Define how PDF font resources, character-to-glyph evidence, glyph metrics, text styling and the visual appearance of text are captured and preserved, and how that evidence informs faithful presentation of learning material to students.

The problem is broader than recognizing a font name. A PDF can encode a character, select a glyph, and paint that glyph through several separate mechanisms. The text returned by extraction, the glyph selected by the PDF, and the pixels painted on the page are related but are not interchangeable facts.

The design therefore establishes two connected outcomes:

1. **Source characterization:** preserve the available evidence about font resources, font programs, encodings, character mappings, glyphs, metrics, text paint properties and their actual page uses.
2. **Student presentation:** retain meaningful typographic and visual distinctions in the canonical content and present them accessibly, without claiming that a browser font or inferred style is identical to the source font.

This is a source-fidelity and learning-content concern. It is not a proposal to build a general font-management platform, a PDF authoring system, or a new graphics reconstruction engine.

## 2. Governing decisions

1. The immutable initial extraction archive remains the authoritative source mould. Font and glyph characterization adds evidence to that capture; it does not replace it or create a second extraction baseline.
2. A **font resource**, a **font use**, a **glyph occurrence**, and a **Unicode/text value** are different things. Their identities and relationships must not be collapsed.
3. Preserve both the extracted textual value and the available evidence of the glyph actually painted. A Unicode value does not fully describe glyph appearance; a glyph ID does not establish Unicode meaning.
4. PDF resource dictionaries establish which fonts are available to page content, not necessarily which fonts were actually used. Usage must be supported by text observations or source content evidence.
5. Font names, subset prefixes, font flags, style names and inferred typographic roles are evidence, not semantic truth.
6. The captured character position, baseline, orientation and paint properties are stronger evidence of actual placement than font-level metrics alone.
7. When the font program or mapping is unavailable, retain the observed text and visual evidence and record the limitation. Do not manufacture a font identity, character mapping or style.
8. The canonical content remains semantic and reflowable. Source typography is retained as evidence and meaningful inline presentation information; it does not turn the canonical document into a page screenshot.
9. The original PDF page rendering remains the visual reference for source appearance. A student-facing reconstructed view may adapt to screen size and accessibility settings while preserving meaning.
10. Reuse the CanonicalDocument, extraction archive, source references, transformations, asset storage, spatial annotations, completeness and certification contracts. Do not introduce a parallel document tree or generic font framework.

## 3. What the PDF actually represents

### 3.1 Character identity is not a single mapping

For many PDF fonts, especially composite Type 0 fonts, the conceptual path from a text-showing string to a painted glyph can include:

- bytes or character codes in the PDF content stream;
- a font Encoding or CMap mapping those codes to a character selector/CID;
- a descendant font and, where applicable, a CID-to-glyph mapping;
- a glyph ID in the font program;
- a glyph outline or other glyph description used for painting;
- a separate ToUnicode CMap mapping source character codes to Unicode text for extraction/search/copying.

Simple fonts have a different encoding model, but the same core warning applies: the mapping used to paint a glyph and the mapping used to recover Unicode text are distinct concerns.

A PDF may omit or contain incomplete/wrong Unicode mappings. A ligature may be one glyph representing multiple logical characters. A symbol font may paint a mathematical symbol while exposing an unexpected Unicode value. A ToUnicode mapping may intentionally provide replacement text (including ActualText semantics) that differs from the visible glyph sequence.

**Design rule:** never infer the logical character solely from a glyph ID, font name, glyph name, visual resemblance or neighboring text. Never infer the painted glyph solely from the extracted Unicode value. Retain both sides of the evidence when available and make disagreements visible.

### 3.2 Font resource and font program are not synonymous

A page may reference a font through an inherited resource dictionary or an XObject. Resource aliases are local names, not globally stable font identities. A subset font name (for example, a six-letter prefix followed by a PostScript name) identifies a subset program, not necessarily the full installed typeface.

A PDF may use:
- embedded full or subset font programs;
- standard/base fonts that are not embedded;
- Type 1, TrueType, Type 0/CID and other supported font forms;
- Type 3 fonts whose glyphs are described using PDF graphics operations rather than a conventional extractable font program;
- resources that are declared but never used by visible text;
- substituted or fallback fonts during interpretation/rendering.

A font resource can be shared across pages or referenced indirectly. The same resource can paint many separate text runs and glyph occurrences. Conversely, separate subset resources can originate from the same typeface family but have different program contents and resource identities.

**Design rule:** resource identity is scoped to the source extraction and its PDF object/resource context. A content digest may identify extracted font-program bytes, but must not replace the source resource identity or imply that two different resources have identical rendering behavior.

## 4. PyMuPDF evidence characterization

The repository currently declares `pymupdf>=2.2,<2.3` and `uv.lock` resolves PyMuPDF `2.2`. The API inventory below is therefore written against the pinned 2.2 line. Confirm the installed runtime's exact PyMuPDF and MuPDF versions from the extraction manifest before relying on a field. Do not use documentation for a different release as proof of availability; retain runtime capability checks and explicit unsupported/failed coverage.

### 4.1 Page font resource inventory

Use `Document.get_page_fonts(page_number_zero_based, full=True)` or the `Page.get_fonts(full=True)` wrapper for the PDF-specific page-font inventory. The full form includes the referencer xref. Each returned tuple contains `(xref, ext, type, basefont, name, encoding, referencer)` in the documented API. The inventory exposes resource-level information such as:
- font object xref;
- file extension/type;
- PDF base font name;
- page resource alias;
- encoding name;
- referencer xref when full reference information is requested.

This is useful for identifying font resources and following indirect references. It is not a reliable list of fonts actually painted on the page: resource dictionaries can contain unused entries or inherited/global resources. The returned list may therefore be a superset of actual use. An xref of zero can occur for built-in fonts.

Resource names and font names returned through different extraction APIs may differ, including because of subset-prefix handling and name-length/lookup behavior. Do not join resource records to text observations by a loose name comparison and then claim a proven relationship.

### 4.2 Font program extraction

Use `Document.extract_font(xref)` for a resource xref obtained from the PDF font inventory. The documented result contains a basename, extension, font type and font bytes. The font extraction API can return font metadata and bytes for extractable embedded programs. It can also return an empty content buffer for fonts that are not embedded or are not extractable through that API. Type 3 and base fonts are important examples where a conventional font binary is not returned.

An empty buffer is not evidence that the source uses no font, nor that the text is missing. It is an explicit resource/program availability condition.

When bytes are available:
- preserve them through the existing content-addressed asset/archive mechanism;
- record their digest and source resource relationship;
- retain the returned type/extension as provider observations, not a claim of universal font-file classification;
- do not rewrite, subset, convert or normalize the source program during capture.

The extracted basename is descriptive metadata, not a safe or authoritative file path. The archive owns the bytes and their digest; a filename derived from a PDF font name must not be trusted.

### 4.3 Text span and character observations

Use `Page.get_text("dict")` / `Page.get_text("rawdict")` for the block-line-span hierarchy and `Page.get_texttrace()` for lower-level paint/text trace evidence. Structured/raw extraction can expose useful presentation evidence at span/character level, including where supported:
- font name and font size;
- font flags such as bold, italic, serif and monospaced hints;
- character flags such as underline, strikeout, filled, stroked and clipped;
- text fill/stroke color and opacity;
- ascender and descender;
- line direction, writing mode and bidirectional level;
- span and character bounding boxes;
- character origin/baseline;
- per-character Unicode value.

The low-level text trace can additionally expose a font-dependent glyph ID for each character observation, text rendering type, line width, paint sequence number and optional-content layer. The trace character tuple includes the provider's Unicode value, glyph ID, origin and bbox; trace span fields include font/style and paint context. This is valuable for relating text appearance to other page paint operations and detecting possible occlusion. It is not a raw PDF content-stream decoder: it does not by itself expose every original character code, CID, Encoding CMap, ToUnicode CMap entry, text-showing operator or exact PDF font resource xref.

Important limitations:
- a glyph ID is meaningful only in the context of its font program/resource;
- the trace's Unicode value may be a replacement character where MuPDF cannot map the source glyph to Unicode;
- trace characters do not necessarily contain spaces inserted by extraction heuristics, and their order/line grouping must be interpreted with direction and writing mode;
- text trace and structured text extraction have different purposes and are not interchangeable;
- font flags may be incorrect or incomplete because PDF font metadata itself may be wrong;
- span bounding boxes can represent line-height conventions rather than the visible ink bounds of every glyph;
- a character's actual placement is affected by text matrices, writing direction, character/word spacing, horizontal scaling, rise, rotation and other PDF text state, not just nominal font metrics.

Capture must preserve the values actually returned, their source location, provider/version and coordinate basis. Derived interpretations such as a normalized style name or a calculated glyph box must remain distinguishable from the raw observations.

### 4.4 Font metrics and glyph utilities

PyMuPDF's `Font` abstraction exposes font-level information such as glyph count, glyph names, glyph advances, glyph bounding boxes, supported Unicode code points, ascender/descender and general font flags. These are MuPDF font-object utilities, not a direct API for interrogating the exact PDF page resource or recovering its original encoding/CMap.

These utilities are useful for characterization and consistency checks. They do not prove that a particular PDF text occurrence used the same in-memory font object or that its placement can be reconstructed from font metrics alone. The PyMuPDF Font abstraction is a MuPDF font object and is not itself a complete record of the PDF page's font resource use.

Use observed per-character origin, bbox, direction and actual page rendering as the primary evidence for a placed glyph. Use font-level metrics as supporting evidence, never as a replacement for the captured occurrence geometry.

### 4.5 Decorations and graphics that resemble text styling

Underline and strikeout are not necessarily font-program properties. They may be drawn as separate vector lines or annotations. Bold appearance can also be simulated by painting the same text more than once with slight offsets. Text may be stroked, filled, clipped, transparent, hidden by later paint operations, or placed in an optional-content layer.

A Type 3 glyph can itself be constructed from paths, fills, strokes, images or other graphics operations. In other PDFs, text may have been converted to vector outlines or raster images, in which case normal text/font extraction cannot recover a true font resource for that visible lettering.

**Design rule:** characterize the visible result and the source paint operations separately from the font metadata. A missing font resource does not mean that no visible text-like mark exists. Conversely, a font resource does not prove that visible text was painted with it.

## 5. Evidence model and identity boundaries

The following are conceptual evidence roles, not authorization to create a second evidence hierarchy. They must be mapped to the existing extraction models and source archive first.

| Evidence role | What it identifies | Required relationship |
|---|---|---|
| Font resource observation | One PDF font resource in the extraction, including xref/resource alias/referencer context | Source document, page/resource scope and extraction identity |
| Font program observation | Available embedded font-program bytes and their digest, or explicit non-availability | Exact font resource; never only a font-family string |
| Font mapping observation | Available Encoding/CMap, ToUnicode, CID/GID mapping and related dictionary/stream evidence | Exact font resource and mapping source |
| Text/font use observation | One captured text run or text-showing use with the resource evidence that supports its font assignment | Source text observation and page paint context |
| Glyph occurrence observation | One glyph occurrence with Unicode value if available, glyph ID if available, origin, bbox, direction and paint properties | Exact text/font use and source character location |
| Derived style interpretation | A normalized style/presentation interpretation derived from source facts | Source observation(s), derivation rule and confidence/uncertainty |
| Visual reference | Rendered page or relevant source crop used to inspect actual appearance | Exact source page, rendering settings/version and asset digest |

### 5.1 Identity and cardinality

- A font resource is not a text atom and does not own the semantic text.
- One resource can be used by many text runs and glyph occurrences.
- One page may reference resources that are not used by visible text.
- One visible text run may require multiple glyphs, or a glyph may represent multiple logical characters.
- A Type 3 glyph's appearance may depend on graphics operations rather than a separate font binary.
- Repeated uses of the same font resource are distinct occurrences and must not be deduplicated as if they were one visual placement.
- A matching name alone is insufficient to merge two resource identities.
- Source xrefs are locators within a specific PDF, not durable cross-document or cross-extraction identities.

For a captured text occurrence, the resource association must be direct or supported by an unambiguous source relationship. If PyMuPDF's text observation cannot be reliably joined to a resource record, preserve the text observation and resource inventory independently and mark the association unresolved. Do not guess from a shortened font name.

### 5.2 Mapping evidence and unknown values

Where the capture API exposes only Unicode and glyph ID, do not claim to have captured the original PDF character code or CID. Those are separate values and may require source PDF object/content-stream inspection. Such deeper inspection is justified only when a demonstrated reconstruction failure cannot be explained or preserved using the existing capture.

Represent mapping outcomes distinctly:
- observed and consistent;
- observed but conflicting;
- missing/unavailable;
- unsupported by the current capture;
- unresolved association;
- not applicable to the font type.

Do not replace U+FFFD, unknown glyph IDs, missing ToUnicode data or unsupported mapping cases with a guessed character. Keep the original captured value and any visual reference so a later qualified interpretation can be made without losing evidence.

### 5.3 Type 3 and outline-based text

Type 3 fonts require special treatment because their glyph programs are PDF graphics content. They are not simply missing TrueType/OpenType binaries. Their visible shape may be reproducible only by retaining or rendering the source graphic behavior.

Text converted to outlines or images may have no recoverable font identity at all. If the source capture classifies these as drawing/image evidence, preserve that classification and the relationship to the page. Do not invent a font resource from visual similarity. Semantic text recovery, where separately possible, remains subject to the text/OCR reconstruction problems and their own evidence rules.

## 6. Style characterization

### 6.1 Preserve observations before normalization

For each captured text run or glyph occurrence, preserve the source properties actually available:
- font resource association and source font name;
- nominal size;
- font flags and character flags;
- fill/stroke color and colorspace;
- opacity and text rendering type;
- baseline/origin, bbox and direction;
- writing mode and bidi information;
- paint sequence and optional-content layer where available;
- line width and other exposed paint properties.

Not every field is available in every PyMuPDF version or for every PDF text mode. Missing values remain missing; do not fill them from a neighboring span or a guessed font.

### 6.2 Keep font properties separate from text decoration

Font family, weight, italic/oblique, serif/sans, monospace and stretch describe aspects of a typeface or font program. Underline, strikeout, highlight, border, clipping and text visibility are separate presentation/paint properties. Superscript detection is an interpretation of placement/size and is not simply a font property.

The representation must not force these distinct concerns into one boolean style flag. Reuse the existing styled text/run vocabulary where it can express the required meaning. Where it cannot, record the precise gap and prefer the smallest typed extension that preserves a demonstrated property over an opaque style dictionary or a parallel style system.

### 6.3 Source appearance is not semantic role

Large bold text may be a heading, a page title, a table label or merely emphasized prose. Small text may be a footnote, a subscript, a caption or a dense table value. Color may encode meaning, decoration or branding. A font change alone does not establish a new paragraph, heading, equation, list or semantic relationship.

PD-23 supplies evidence to PD-01 and other reconstruction problems. Structural and semantic classification remains with those problems and must use broader source context. Preserve the distinction between:
- directly observed font/paint properties;
- normalized visual style;
- inferred semantic role;
- unresolved interpretation.

Confidence or provenance belongs to the derivation, not to the raw observation.

## 7. Applying the evidence to student presentation

### 7.1 Two complementary presentation goals

The student experience needs both:

**Faithful learning-content view**
- Reflowable, selectable and searchable text.
- Correct semantic hierarchy and reading order.
- Meaningful inline emphasis and distinctions.
- Equations, scripts, symbols, lists, tables and captions preserved in their proper content structures.
- Responsive layout, readable line lengths and accessible contrast.
- User control over text size and reading preferences where appropriate.

**Source appearance reference**
- A rendered original page or crop that preserves the source's actual visual appearance.
- Used when exact typography, unusual glyph shapes, complex diagrams, page composition or an unresolved interpretation matters.
- Retained as a source-linked reference, not substituted for the canonical semantic content.

The canonical document is not a page-image collection. A source render is a reference against which the reconstructed learning content can be checked and, where useful, a visual aid alongside it.

### 7.2 Style projection

Map source observations into the existing canonical styled text/run representation using a bounded projection:

1. Preserve text and its source ownership independently of style.
2. Preserve meaningful inline distinctions such as bold/italic emphasis, code-like typography, superscript/subscript, underline/strikeout where semantically or visually relevant, and source color when it conveys information.
3. Preserve run order and boundaries when a boundary carries a real change in style or paint behavior.
4. Avoid fragmenting text into a separate run for every incidental PDF operator change when the student-visible result is unchanged and no source distinction is lost.
5. Do not infer heading levels, paragraph boundaries, list semantics or equation structure from font size/weight alone.
6. Do not silently normalize away a distinction that affects learning (for example, an exponent, variable, vector, chemical symbol, warning, code token or linked phrase).
7. Keep source geometry and source style evidence available even when the student-facing layout is reflowed.

The projection should prefer semantic presentation tokens over copying arbitrary PDF font names into CSS. A source font family may be used when safely available and permitted, but the canonical meaning must not depend on a particular font being installed.

### 7.3 Font availability and fallback

The student interface cannot assume that the original font is installed or can legally be redistributed. Embedded font bytes are source assets, not automatically distributable web fonts.

For each style projection:
- use the original font only where availability, technical support and applicable embedding/licensing permissions are established;
- otherwise select a compatible fallback that preserves character coverage and the relevant visual distinction;
- preserve source text and glyph evidence even when a fallback changes appearance;
- avoid synthetic bold/italic or substitute glyphs when they could change a mathematical, scientific or language-specific symbol's meaning;
- do not allow missing glyphs to become invisible or silently render as unrelated replacement characters;
- keep the original page render available as the visual reference for cases where fallback fidelity is insufficient.

Font fallback is a presentation decision, not a source transformation. It must never rewrite the canonical text or the extraction archive.

### 7.4 Accessibility and user control

Source fidelity does not require reproducing poor readability. The student-facing view should preserve meaning while allowing accessible text sizing, adequate contrast, keyboard navigation, selectable text and assistive-technology access. Color must not be the only carrier of meaning. Superscript/subscript, emphasis, code and links should have semantic presentation where the canonical content supports it.

If a user's display preference changes font size or family, that changes the presentation only. It must not change source geometry, canonical content, reading order, or source fidelity evidence.

### 7.5 Graphics boundary

PD-23 covers graphics when they are part of font/glyph appearance or text styling: Type 3 glyph programs, vector decorations, text outlines, paint order, clipping and similar cases.

It does not take ownership of general vector-figure reconstruction, diagram semantics, image composition, table borders or page layout. Those remain with the relevant figure/drawing/layout problems (including PD-15, PD-17 and PD-18). PD-23 contributes font/glyph evidence and links; it does not create a competing graphics model.

## 8. Preservation, completeness and provenance

Apply SD-21 and SD-22 directly:

- The initial extraction archive is immutable and remains the source of truth.
- Preserve font resource records, mapping evidence, available font-program bytes, text/glyph observations and relevant visual references in the existing evidence archive/asset mechanism.
- Retain source references, page context, coordinate basis, native locators and provider/version identity.
- Record meaningful derived mappings, normalization, fallback decisions and unresolved associations using existing transformation/provenance mechanisms.
- Do not copy raw font binaries or large low-level dictionaries into each canonical text node.
- Do not discard resource records because no text occurrence was matched.
- Do not claim that all visible lettering is represented as text when it may be Type 3, outlined or rasterized.
- Account for resource inventories and occurrence inventories separately under family-specific rules. A page resource superset is not a count of actual text uses.
- A missing font program is not an absent text occurrence. A missing Unicode mapping is not proof that the glyph is absent.
- Preserve repeated resource use and every relevant occurrence; do not deduplicate placements by resource identity.
- A style fallback or student-view normalization does not discharge source evidence or disposition obligations.

A source item is represented only when its required evidence and canonical target are valid. Unsupported, unavailable, unresolved and failed cases retain their distinct outcomes and source links. Certification remains profile-relative; no blanket claim of perfect typography is justified merely because the page looks similar.

## 9. Verification and qualification

Validation must establish that the system preserves the distinctions and renders the learning content correctly, not merely that font metadata was collected.

### 9.1 Evidence characterization tests

Verify, for the pinned PyMuPDF version:
- page font resource enumeration, including inherited and indirect/XObject references;
- distinction between referenced-but-unused resources and actual text uses;
- stable source-scoped resource identity and exact resource-to-use association;
- embedded font extraction, non-embedded fonts and empty/unavailable font buffers;
- subset names and resource aliases without unsafe name-based merging;
- Type 0/CID fonts, simple fonts, Type 3 fonts and representative font program forms;
- ToUnicode present, missing, malformed or conflicting cases;
- unknown Unicode/replacement values and glyph IDs;
- character origins, bounding boxes, baseline, direction, writing mode and bidi;
- size, color, opacity, rendering mode, character flags, clipping, paint sequence and optional-content layer where supported;
- separate underline/strikeout/fake-bold vector operations;
- serialization, archive reload and digest validation for font assets and observations.

### 9.2 Student presentation behavior tests

For independently reviewed PDFs, compare the canonical student view with the source page rendering and expected learning content. Assert:
- exact text and symbol values, including ligatures, Unicode variants and mathematical notation;
- meaningful style distinctions and their correct scope;
- correct superscript/subscript and baseline relationships;
- correct direction and writing mode;
- no missing-glyph boxes, accidental substitutions or invisible required text;
- color/underline/link distinctions where they carry meaning;
- fallback font behavior when the original font is absent or unavailable;
- reflow and accessibility changes do not alter content, reading order or semantic distinctions;
- source render remains available for cases where exact visual appearance cannot be reconstructed.

A pixel-difference score alone is not sufficient. It can report harmless anti-aliasing differences as failures and miss semantic substitutions that occupy similar pixels. Use source visual review, text/semantic assertions and targeted geometry/style assertions together.

### 9.3 Required fixture coverage

The qualification corpus should include:
- ordinary embedded and non-embedded fonts;
- subset fonts and repeated resource reuse;
- mixed font weights, italics, sizes and colors within one paragraph;
- superscripts, subscripts, mathematical symbols, Greek letters and ligatures;
- Type 0/CID fonts and multilingual/CJK content;
- missing or misleading ToUnicode mappings;
- unknown glyphs and replacement-character extraction;
- Type 3 fonts and glyphs drawn with vector operations;
- text converted to outlines or raster images;
- synthetic bold, underlines and strikeouts drawn separately;
- stroked, filled, clipped, transparent, hidden and overlapping text;
- rotated/vertical text and bidirectional content;
- optional-content layers where relevant;
- fallback-font rendering and user accessibility preferences.

Expected content and visual outcomes must be independently established from the PDF/source rendering, not copied from the current reconstruction. Each fixture must record which evidence families and presentation behaviors it actually qualifies.

### 9.4 Test levels and reporting

Follow CanonicalDocument EC-08 and EC-09 and AGENTS.md §4.3:
- unit/mechanics tests for mapping, normalization and style projection rules;
- component/contract tests for archive/resource/glyph evidence and asset resolution;
- workflow/integration tests through capture, reconstruction, canonical emission and Book consumption where in scope;
- end-to-end real-PDF behavioral tests asserting content, relationships and student-visible results;
- regression tests for each demonstrated loss, substitution, mapping or rendering defect.

Report exact PyMuPDF/MuPDF version, source fixture identity, expected-result provenance, rendering settings, browser/font environment, exact commands, exit status, results, skips and residual gaps. Tests designed but not executed must be identified as such. This solution defines validation; it does not claim that validation has been run.

## 10. Scope decisions

| Classification | Decision |
|---|---|
| **Required now** | Preserve source font-resource inventory and context; distinguish resources from actual uses; capture available per-run/per-character style and glyph evidence; retain available font-program bytes and mapping evidence through existing archive/assets; preserve source coordinates and paint context; explicitly represent unavailable/unknown associations; map meaningful style into existing canonical styled content; provide source-render reference for visual qualification; validate student-visible behavior with real PDFs |
| **Existing capability to reuse** | Immutable extraction archive and manifest; SourceReference and coordinate systems; text blocks/lines/TextRunAtom/character observations; TextTransformation and provenance; content-addressed assets and digests; existing StyledText/TextRun and canonical content vocabulary; spatial annotations; CompletenessReport, dispositions and certification; Book as the canonical-content consumer |
| **Small extension seam** | If the existing evidence model cannot distinguish a font resource from its actual use, or cannot retain a glyph ID/character-level paint property required by a demonstrated case, add only the missing typed evidence to the existing archive contract. If the canonical styled-run model cannot express a demonstrated student-visible distinction, define the smallest typed extension to that existing vocabulary. Keep source font bytes externalized as assets. |
| **Deferred** | Full PDF content-stream parser for all font operators; generalized font inspection/repair service; automatic semantic classification from typography; font-family similarity engine; automatic font substitution optimization; universal glyph-outline reconstruction; exact cross-browser pixel reproduction; arbitrary CSS/style token framework; font authoring or editing |
| **Rejected** | Treating font name or flags as truth; equating Unicode with glyph identity; equating glyph ID across different fonts; assuming page resource inventory equals actual font use; assuming all font programs can be extracted; silently guessing missing mappings; storing raw font binaries in canonical nodes; making the canonical document a page screenshot; allowing font fallback to change canonical text; duplicating the extraction archive or creating a parallel font evidence graph |

A deeper low-level PDF inspection path should be considered only when a real fixture demonstrates that the current PyMuPDF capture cannot preserve a required distinction. The trigger is a specific, reproducible source case—not the theoretical existence of PDF font complexity.

## 11. Relationship to other problem definitions and solutions

- **PD-00:** supplies source/document/page identity and capture context.
- **PD-01 and text reconstruction:** consume Unicode, glyph, font-use and character-style evidence when reconstructing text.
- **PD-15 / PD-17 / PD-18:** own general figure composition, vector drawing and page layout; PD-23 contributes only glyph/text paint evidence.
- **PD-20:** owns ambiguity and confidence when evidence supports multiple interpretations.
- **SD-21:** establishes immutable source evidence and traceable transformations.
- **SD-22:** establishes authoritative inventories, explicit dispositions and information-loss accounting.
- **CanonicalDocument contract v1:** remains the canonical destination; existing styled text, source bindings, spatial annotations, external assets, completeness and Book projection are reused.

PD-23 does not authorize changes to production code, extraction contracts, canonical schemas, Book presentation or public APIs. Any such work requires its own approved implementation scope.

## 12. Design conclusion

Faithful student presentation starts by preserving what the PDF actually says and paints, not by guessing a font from a name or styling extracted text until it looks plausible.

The minimum defensible approach is to keep font resources, font programs, mappings, glyph occurrences, text values and paint properties distinct; preserve their source relationships in the immutable archive; project only supported, meaningful style into the existing canonical content; and retain the original page rendering as the visual reference when exact appearance cannot be reconstructed.

**Preserve the character meaning, preserve the glyph evidence, preserve the visual distinction, and never pretend that a fallback font is the original font.** The student should receive readable, accessible learning material without losing the information that made the source meaningful.

Validation is **designed, not executed**. Pinned-version API characterization, representative real-PDF qualification and student-presentation behavioral validation remain open.
 

## 13. Adversarial review findings and implementation clarifications

This section records the adversarial review against the repository state on 2026-12-06. It distinguishes the intended solution from capabilities that exist today. The review is not evidence that any new capture or presentation behavior has been implemented or qualified.

### 13.1 Current implementation gap: the font evidence path is not captured yet

The current extraction path in `src/learning_platform/pipeline/document/extraction/capture.py` captures `Page.get_text("rawdict")`, `Page.get_text("dict")`, words, images, drawings, links, annotations and widgets. It constructs `RawCharacter` and `TextRunAtom` observations. The current models retain text, raw/normalized/display text, font name, size, span/character geometry, direction, flags, color, character flags, alpha, ascender and descender.

The current capture path does **not** call or persist:
- `Page.get_fonts(full=True)` / `Document.get_page_fonts(..., full=True)` for the font resource inventory;
- `Page.get_texttrace()` for glyph IDs and the additional paint/trace evidence;
- `Document.extract_font(xref)` for extractable embedded font-program bytes;
- a source-backed mapping inventory for Encoding/CMap, ToUnicode, CID or original PDF character-code evidence.

The current `RawCharacter` has no glyph-ID field. The current `TextRunAtom` has no font-resource reference or glyph trace collection. A font name on a text span is not an adequate substitute for those missing relationships. The current capture's rendering metadata is also a selected subset of span properties, not a complete raw text-trace record.

**Required design consequence:** treat these as explicit capability gaps to close in the approved implementation increment. Do not describe the current archive as already containing the PD-23 font-resource, glyph-ID or font-program evidence. Until implemented, report the facet as unsupported/not captured (or failed when an attempted capture fails), not as observed and complete. The existing text and geometry observations remain useful and must not be discarded while this gap is closed.

### 13.2 Current archive asset boundary: font programs need an explicit archive path

The existing `ArchiveAsset` and `AssetReference` abstractions provide a suitable starting point for content-addressed binary assets. However, the current `build_extraction_archive()` externalization logic only processes `RawImageResource` payloads and the current media-type helper is image-specific. It does not currently externalize font-program bytes.

**Required design consequence:** extend the existing archive asset mechanism for font-program payloads; do not claim that font bytes are already archived and do not create a parallel font asset store. The extension must:
- retain a typed relationship from each font-program asset to the exact source-scoped font-resource observation;
- store bytes outside canonical content nodes and outside repeated per-character records;
- calculate and verify SHA-256 and byte size on write and reload;
- deduplicate identical payload bytes by digest without merging distinct PDF font-resource identities;
- retain original resource metadata and explicit unavailable/not-extractable outcomes when there are no bytes;
- enforce configured per-resource and aggregate byte/count limits before retaining payloads;
- preserve archive determinism, immutable-write behavior and backward compatibility for existing image assets.

A digest identifies bytes, not a font resource, font family, license or rendering equivalence. Do not use a digest match to collapse source resource identity or occurrence relationships.

### 13.3 Font-resource-to-text-use association is a real unresolved seam

The page font inventory is a resource inventory and may be a superset of actual use. Its referencer xref can help identify a page or Form XObject resource context, but it is not a per-glyph font-resource identifier. Text extraction and text trace expose font names and glyph IDs, but a name-only join is not proof of the PDF resource association. Subset-prefix differences and font-name lookup behavior make that join especially unsafe.

**Required design consequence:** record resource inventory and text/glyph-use inventory independently until a direct, source-backed association can be established. Association states must distinguish at least `resolved`, `unresolved`, `not captured`, and `not applicable`. If multiple resource candidates remain, retain the candidates and ambiguity rather than selecting one by name. A later low-level content-stream/CMap investigation is justified only by a concrete fixture whose required learning content cannot otherwise be preserved. Do not build a general PDF parser as part of this increment.

### 13.4 Preserve source Unicode before compatibility normalization or decoding

The existing extraction helper applies NFKC normalization and may apply font-specific or private-use decoding to produce a display selection. It retains `raw_text` and records transformations, which is valuable, but the display value can differ materially from the source Unicode sequence. Compatibility normalization can change superscript/subscript characters, mathematical alphanumeric symbols, ligatures, Roman numerals, enclosed forms and other characters that may carry meaning in learning material. Private-use cleanup can remove values that are not understood.

**Required design consequence:**
- The exact provider-returned Unicode sequence remains immutable source evidence.
- A normalized or decoded value is a derived alternative with its own transformation and mapping status; it never overwrites or substitutes for the raw value in the archive.
- Do not treat NFKC as a universally safe canonical text representation. Choose normalization per demonstrated need and preserve distinctions required by mathematics, chemistry, physics, language, units and symbol vocabulary.
- Never silently remove an unknown private-use value, U+FFFD, or other unmapped character from the only student-visible representation. Preserve its source position and unresolved status; use the source page/crop as a visual aid when the text cannot yet be rendered reliably.
- A known font-specific mapping must identify the exact mapping rule and source evidence. A font-name heuristic or visual guess is not sufficient proof.
- Tests must compare raw source sequence, derived text, and final student-visible content separately.

The student-facing view should prefer readable, accessible text when its meaning is established. When it is not established, retain the unresolved mark and source reference rather than presenting a plausible but incorrect substitute.

### 13.5 Trace capture and version-specific behavior must be qualified

The project resolves PyMuPDF 2.2 in `uv.lock`, while the current capture path does not call `get_texttrace()`. The trace and rawdict are complementary: rawdict supplies the text hierarchy and per-character Unicode/geometry; text trace supplies low-level glyph IDs and paint-order evidence, but does not reproduce the complete TextPage hierarchy. The trace's character sequence does not insert extraction-generated spaces and must not be treated as a ready-made paragraph or reading-order result.

**Required design consequence:** capture trace observations as a separate evidence facet and reconcile them to rawdict observations only with explicit, testable source-position/geometry/order rules. Do not replace rawdict with text trace or concatenate the two as duplicate characters. Preserve their provider version, page, coordinate system, trace/span/character indices and raw returned values. Exercise rotated/vertical text, bidirectional text, repeated glyphs, spaces, clipped/transparent text, overlapping later paint, optional-content layers and multi-line spans where trace characters can share a span despite differing origins.

Use the exact locked PyMuPDF 2.2 runtime for the first implementation qualification. If the supported dependency range is widened later, qualify each supported version or explicitly gate unavailable fields. Do not infer API availability from a latest-documentation page alone.

### 13.6 Rendering is a source reference, not a font reconstruction shortcut

The original PDF page rendering is the visual authority for what the student supplied. A browser fallback font, a reconstructed glyph outline or a style token is not the source rendering. The original PDF must remain retrievable by its source identity and digest for the lifetime required by the learning material and its provenance. A page render or crop is a derived QA/presentation asset and must record its source PDF digest, page number, rendering engine/version, matrix or DPI, colorspace, alpha/background and annotation/optional-content settings.

Do not render and store every page again merely to create a second copy of the source. Prefer rendering from the retained original PDF when needed; persist selected page/crop assets only when they serve a concrete student or review need. If the original PDF is not retained or cannot be retrieved, report that limitation explicitly; a digest alone cannot recreate it.

### 13.7 Font embedding, licensing and safe handling

Embedded font bytes are source evidence, not automatically redistributable web fonts. The capture/archive path may preserve source bytes for internal fidelity and audit subject to the platform's source-retention and security rules, but student delivery must separately establish embedding permissions and applicable license restrictions. Never serve an extracted font binary to a browser solely because it was embedded in the PDF.

Treat font files as untrusted input. Do not install them into the host OS, register them globally, execute font tooling without resource limits, or trust embedded filenames as paths. Any later inspection or browser-serving pipeline must be sandboxed, bounded and permission-aware. If safe/authorized use is not established, use an available fallback and retain the source-render reference; do not alter source text.

### 13.8 Learning-material-specific acceptance cases

The fixture list in §9.3 is broad but needs explicit assertions for cases where typographic differences change the taught content. Include independently reviewed examples of:
- vector notation versus scalar notation, including arrow/bold-italic conventions;
- superscript/subscript in powers, indices, isotopes, chemical formulae and units;
- Greek letters and visually similar Latin/Greek symbols;
- minus sign, hyphen, en/em dash, multiplication dot/cross and decimal punctuation;
- prime, double-prime, degree, delta, phi, theta, mu and other symbols used in equations;
- ligatures and multi-character glyphs without losing the original character sequence;
- font-specific symbol encodings and private-use values, including unknown mappings;
- bold/italic/underline/color distinctions that carry instructional meaning;
- labels and values embedded in tables, diagrams and figure annotations;
- text that is present in extraction but visually hidden/occluded, and visible lettering that is outlines or raster images rather than extractable text.

For every such fixture, expected source text and intended learning interpretation must be reviewed independently. Do not silently correct apparent source errors. Preserve the source value, and if an editorial correction is later offered, present it as a separate, clearly identified learning aid rather than a mutation of the source.

### 13.9 Revised implementation sequence and release gates

1. **Baseline and compatibility:** record the actual PyMuPDF/MuPDF runtime; add API characterization tests for the exact locked version without changing the source PDF.
2. **Capture:** add page font-resource inventory, font-use/glyph trace and explicit coverage outcomes while preserving existing rawdict/dict/word evidence.
3. **Association:** establish only demonstrable resource/use relationships; retain unresolved associations without name-based guessing.
4. **Font assets:** extend the existing archive asset mechanism with bounded font-program extraction, content digest verification and reload tests.
5. **Projection:** retain source text and map only verified, meaningful typographic distinctions into existing canonical styled content. Keep source paint/geometry evidence separate from semantic role.
6. **Student presentation:** validate fallback, symbol coverage, accessibility and source-reference behavior in the actual student rendering path.
7. **Qualification:** run real-PDF workflow and end-to-end tests with independently reviewed expectations, including persistence/reload and Book/student consumption where in scope.

Do not claim SD-23 complete for implementation readiness merely because metadata fields or unit tests exist. The relevant facet must pass EC-08/EC-09 behavioral qualification. Until then, the implementation must expose the gap and preserve source evidence rather than silently degrading the student's material.

### 13.10 Review disposition

| Finding | Disposition |
|---|---|
| Font resource inventory, text trace and font program extraction are not present in current capture | Added explicit capture gap and required bounded implementation sequence |
| Existing archive asset builder externalizes images only | Added explicit requirement to extend the existing content-addressed archive asset path |
| Font name does not prove resource-to-use association | Added unresolved association state and prohibition on name-only joins |
| Raw Unicode can be transformed by NFKC/private-use/font-specific decoding | Added source-first and no-silent-loss rules for student-facing content |
| Trace/rawdict APIs are complementary and version-sensitive | Added pinned 2.2 API characterization and evidence reconciliation requirements |
| Source render cannot be regenerated from a digest alone | Added original-PDF retention/retrieval requirement and derived-render provenance |
| Embedded fonts may have licensing/security restrictions | Added separation of source retention from browser delivery and safe handling requirements |
| Typography can encode scientific and mathematical meaning | Added domain-specific fixture and behavioral assertions |

**Review outcome:** SD-23 is revised to close the identified design omissions. The design remains unimplemented and unqualified until the stated capture, archive, association, student-presentation and EC-08/EC-09 gates are executed.

## References

1. PyMuPDF — [Document.get_page_fonts()](https://pymupdf.readthedocs.io/en/latest/document.html#get-page-fonts) and [Document.extract_font()](https://pymupdf.readthedocs.io/en/latest/document.html#extract-font): resource inventory, referencer information and font program availability.
2. PyMuPDF — [Page.get_texttrace()](https://pymupdf.readthedocs.io/en/latest/functions.html#Page.get_texttrace): character Unicode, glyph IDs, geometry, font/style and paint-order observations.
3. PyMuPDF — [TextPage](https://pymupdf.readthedocs.io/en/latest/textpage.html): span and character properties, font flags, character flags, bounding boxes and extraction limitations.
4. PyMuPDF — [Font](https://pymupdf.readthedocs.io/en/latest/font.html): font metrics, glyph utilities and font buffer limitations.
5. PyMuPDF — [Constants and Enumerations](https://pymupdf.readthedocs.io/en/latest/vars.html): text style collection, vector collection and extraction flags.
6. Adobe — [PDF Reference 1.7, Section 5: Text](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.5_v6.pdf): font dictionaries, simple/composite fonts, CMaps, CID fonts and ToUnicode mappings.

External documentation was consulted on 2026-12-06. API behavior must be rechecked against the exact PyMuPDF/MuPDF version pinned by this repository.
