# SD-19 — Cross-Region and Cross-Page Relationships

**Problem:** PD-19 — Cross-Region and Cross-Page Relationships  
**Status:** Solution design complete; source-case qualification and student-navigation behavioral validation remain open  
**Branch:** `chore/canonical-document-docs-baseline`  
**Design baseline:** [Canonical Document Contract v1](../../designs/canonical-document-contract-v1.md)  
**Related solutions:** SD-20 — Structural Ambiguity and Confidence; SD-21 — Source Fidelity and Provenance; SD-22 — Completeness and Information Loss; SD-23 — Font Resource and Glyph Characterization

## 1. Purpose

Define how to identify, preserve, validate and present relationships that connect content across page regions and pages in a PDF learning document.

The scope includes:
- content that physically continues across page or region boundaries;
- source-provided internal and external links and destinations;
- document outlines/bookmarks and table-of-contents navigation;
- printed tables of contents, indexes, citations, footnotes and cross-references;
- relationships among headings, paragraphs, tables, figures, equations and their captions or references;
- page labels and the distinction between a PDF page index and a printed page number;
- student-facing navigation that helps a learner move between related material without inventing relationships.

The central design problem is not simply to connect nearby objects. It is to establish **what kind of relationship exists, what evidence supports it, which source element owns it, how its target is identified, and how the relationship should behave in the learning experience.**

This solution preserves the CanonicalDocument contract's separation of hierarchy, reading order, spatial relationships and semantic relationships. It does not introduce a general-purpose semantic graph or infer hyperlinks from arbitrary text.

## 2. Governing decisions

1. **Preserve source facts before interpreting relationships.** The immutable extraction archive remains authoritative. Native PDF navigation structures, source locations, text and graphics are retained as captured evidence.
2. **A relationship has a type and evidence.** Continuation, containment, reading order, source link, printed reference and spatial proximity are not interchangeable.
3. **Physical adjacency is not proof of continuity.** Consecutive pages or aligned regions do not by themselves establish that paragraphs, tables, equations or figures belong together.
4. **A source link is different from a textual mention.** A PDF link annotation or outline destination is a native navigation relationship. The phrase “see Figure 3” is text unless the source provides a target relationship that the CanonicalDocument contract permits us to represent.
5. **A printed TOC and a PDF outline are different source objects.** The printed TOC is page content; the PDF outline is document-level navigation metadata. They may disagree and must be preserved separately.
6. **An index is content, not automatically a navigation graph.** Preserve printed index entries and page references. Do not silently turn every index term/page number into a semantic link.
7. **Page identity is not printed page numbering.** Preserve physical PDF page index, source page identity, and printed page label as separate values. Resolve them only with evidence.
8. **Use existing typed content and relationship contracts.** Do not introduce a second document tree, generic relationship graph, or independent navigation source of truth.
9. **One source element owns its outgoing source-provided references.** A document-wide lookup/index may be derived for efficient navigation, but must remain a projection of the owning source evidence.
10. **Uncertain relationships remain uncertain.** A candidate continuation or target match must not become a confirmed relationship merely because it produces a more convenient student interface.
11. **Student presentation must preserve learning context.** A student should be able to move to a confirmed target and return to the referring content without losing reading position or source context.
12. **Navigation must not change canonical meaning.** User-facing search, TOC panels, backlinks or convenience controls are presentation projections, not new source content or semantic truth.

## 3. Relationship taxonomy

The first step is to classify each relationship. The following taxonomy describes the distinct behaviors needed by the learning experience. It does not prescribe a universal edge table.

| Relationship kind | Meaning | Typical evidence | Canonical treatment |
|---|---|---|---|
| Structural containment | A section contains its paragraphs, figures or tables | Reconstructed document hierarchy and source structure | Canonical parent/child hierarchy |
| Reading sequence | Content is read before/after other content | Native order, layout and qualified ordering | Scoped ordered reading sequence |
| Continuation | One logical content item continues in another region/page | Content-specific continuity evidence | Prefer one logical canonical item with multiple source locations when justified; otherwise preserve separate items and an explicit supported relationship only if the existing contract allows it |
| Source-provided navigation link | A clickable source region targets a page/location, URI or external document | PDF link annotation/action and resolved destination | Existing Link/source-reference representation with source target and provenance |
| Outline/bookmark entry | A document navigation item targets a page/location | PDF document outline and destination | Existing TableOfContents/navigation representation where its contract applies |
| Printed reference | Visible text points to another section, figure, table, equation, footnote or page | Source text and, only where present, a source-provided target | Preserve text; represent a target relationship only when source target evidence exists under the current contract |
| Figure/caption association | A figure and its caption belong together | Explicit caption relation, layout and source context | Existing Figure caption fields/relationship |
| Table continuation | Fragments are parts of one logical table | Repeated table identity/title, continuation cues, compatible schema and boundary evidence | One logical table with source locations/fragments only when continuity is established |
| Footnote/endnote association | Marker refers to a note body | Marker/label and explicit source structure or unambiguous local association | Preserve note content and association only when established |
| Index entry | A term is associated with one or more source page references | Printed index entry and its page-label strings | Preserve as source content; any derived lookup remains a non-authoritative presentation index |
| Spatial relation | Regions overlap, align, are adjacent or continue spatially | Coordinates and page transforms | Spatial annotation/relationship only where meaningful and not safely derivable |

The same two elements can participate in more than one relationship. For example, a paragraph may belong structurally to a section, occur in a reading sequence, and contain a source-provided link. These relationships must not be collapsed into one generic “related to” edge.

## 4. Source evidence available from PDF and PyMuPDF

The PDF format can carry document-level outlines, explicit or named destinations, link annotations, URI actions, remote-document actions and page labels. A link destination can identify a page and a view position/zoom, rather than only a page number. These native structures are the strongest evidence for navigable links.

PyMuPDF exposes useful observations through APIs including:
- `Document.get_toc()` and the document outline APIs for bookmark/outline entries and their hierarchy/destinations;
- `Page.get_links()` / `Page.links()` for page link annotations and link kinds, source hot-spot rectangles, target pages/locations, URIs and remote targets;
- `Document.get_page_labels()`, `Page.get_label()` and `Document.get_page_numbers()` for page-label definitions and mapping;
- annotation enumeration and xref information for distinguishing links from other annotations and widgets;
- page text, geometry and drawing observations for the visible printed TOC/index/reference content and possible continuity evidence.

These APIs expose different facets. A document outline is not a printed TOC; a link annotation is not the text under its hot spot; a page label is not the page's zero-based index; and a page's link rectangle is not itself the destination.

### 4.1 Native navigation inventory

Capture, where available:
- outline/bookmark item identity, title, hierarchy/order, open/collapsed state and destination;
- link annotation source page, annotation/source identity, hot-spot rectangle, link kind and action/destination data;
- internal destination page and view location/zoom where exposed;
- external URI or remote document target, preserving the original target value;
- named/indirect destination observations and whether the provider resolves them;
- page label definitions and each page's resolved label;
- unresolved, malformed, unsupported or inaccessible navigation objects.

Keep the source PDF object/xref identity scoped to the exact source document and extraction. It is a locator, not a globally stable identity. Keep the raw provider observation and the normalized interpretation distinct.

A URI target is not an internal page target. A remote GoTo target is not an internal GoTo target. A launch action is not necessarily a safe or supported navigation action. Preserve the action kind and target; do not normalize all actions into a generic URL.

### 4.2 Printed navigation content

Printed TOCs, indexes, reference lists, footnotes and in-text citations are ordinary page content with their own text, geometry, style and reading order. Preserve them through the existing text and typed-content reconstruction paths.

The source may contain:
- a printed TOC that differs from the PDF outline;
- a printed TOC without clickable links;
- a PDF outline with no printed TOC;
- page numbers that use Roman numerals, prefatory numbering, restarted numbering or section-specific numbering;
- an index whose page references point to multiple locations;
- references whose printed labels are ambiguous or outdated.

Capture the printed content as it appears. Do not overwrite it with a reconstructed outline or silently replace printed page numbers with physical page indices.

### 4.3 Textual cross-references

A textual mention such as “see Section 4.2”, “as shown in Figure 7”, “refer to Table 3”, a citation key, or a footnote marker is source text. It may be useful for a student, but it does not by itself establish a canonical target relationship under CanonicalDocument v1 §7.4.

If the PDF supplies a link annotation or explicit reference target, retain that target and associate it with the source element carrying the link. If it does not, preserve the visible text without generating a new link. Target matching by heading text, numbering, proximity or page label is an inference and is not silently promoted to a source-provided link.

This restriction does not prevent ordinary student search from finding matching text. Search results are a retrieval facility, not a claim that the source contained a hyperlink or semantic edge.

## 5. Page identity and destination resolution

### 5.1 Keep page address forms separate

At minimum, distinguish:
- **physical page index:** zero-based position in the captured PDF;
- **source page identity:** stable page identity within the extraction archive;
- **printed page label:** visible or PDF-defined label such as `iv`, `12`, `A-3`, or an unnumbered page;
- **destination view:** page plus optional location, fit mode or zoom;
- **display page number:** one-based number shown by the student interface, if the UI chooses to show one.

These values must not be substituted for each other. In particular, a printed page reference of “12” must not be treated as physical page index 11 unless a verified mapping establishes that equivalence.

### 5.2 Resolve internal destinations

For an internal source link or outline item:
1. Preserve the original destination/action observation.
2. Resolve the destination to a page in the same source document using the PDF/PyMuPDF result.
3. Validate that the resolved page belongs to the captured page inventory.
4. Preserve the destination location/zoom semantics when available and supported by the student viewer.
5. Map the source page to the exact canonical page/source location using the page identity and coordinate transform contracts.
6. Resolve the target to canonical content only when the source destination and canonical spatial/content mapping support it.
7. If only the target page is known, navigate to the page; do not invent a target paragraph or heading.
8. If the destination is malformed, unresolved, outside the captured document or unsupported, preserve it and expose an explicit non-resolved outcome.

A link whose target page is known but whose precise content target is not must still be useful as a page navigation link. The student UI should not imply more precision than the source provides.

### 5.3 External and remote destinations

Preserve external URI and remote-document targets separately from internal targets. The learning experience may choose whether to permit opening an external target, but that is a consumer security/product policy. The extraction and canonical evidence layers must not silently rewrite, fetch or execute a target.

Unsupported launch actions and remote targets remain visible as unsupported or unavailable under the declared profile. Do not turn arbitrary file paths into web links or attempt to resolve them against the server filesystem.

## 6. Identifying cross-region and cross-page continuity

Continuity is a content reconstruction decision, not a side effect of page order. The evidence must be evaluated for each content family.

### 6.1 Paragraphs and prose

Evidence that may support a continuation:
- a sentence or paragraph is visibly cut at a page/column boundary and continues grammatically on the next region;
- explicit continuation cues or hyphenation at the boundary;
- consistent typography, indentation and paragraph structure;
- compatible line/baseline and column context;
- no intervening heading, figure, table or unrelated content that explains a new start;
- matching source reading sequence and page-region boundary.

No single cue is sufficient in all cases. A page ending without punctuation is not proof; the next page beginning with a lowercase word is not proof; matching font and indentation are not proof.

When continuity is strongly established, reconstruct one logical paragraph while retaining every original text atom, its page and geometry, source order, and the fact that the logical paragraph crosses a physical boundary. When the existing canonical representation cannot preserve multiple source locations for one node, record that as a contract gap rather than discarding source addresses or creating a second paragraph that changes meaning.

When uncertain, keep the regions separate and record the candidate relationship as unresolved. Do not join text merely to produce smoother prose.

### 6.2 Tables

A table may continue across pages or be split by page layout. Evidence includes:
- repeated table title/number or an explicit “continued” label;
- repeated header rows with compatible column meaning;
- consistent column boundaries and alignment after page coordinate normalization;
- row sequence/content that continues without a new table start;
- matching table-level style, caption and source context;
- explicit source structure or navigation where available.

Repeated headers are evidence of table continuation but can also occur in a new table. Similar column geometry alone is weak evidence. A repeated table number/title or explicit continuation label is stronger.

When continuity is established, represent the logical table as one table with ordered rows and preserve the source page/region for each row/cell/fragment. Preserve repeated header rows as source observations; if they are suppressed in the student view to improve reading, that is a presentation decision and must not delete the evidence. Do not duplicate a repeated header as additional data rows.

If continuity is unresolved, preserve separate table fragments and their evidence. Do not merge cell contents or infer missing rows.

### 6.3 Figures, captions and subfigures

A figure can be continued by a caption or legend on another page, or a large figure may be split across page regions. Preserve the figure resource/occurrence distinction and existing caption relationships.

Join a caption or subfigure to a figure only when source structure, explicit numbering, clear spatial/layout evidence or another qualified source cue supports the association. A figure label “continued” or a matching figure number can support continuation; page adjacency alone cannot.

A textual reference to “Figure 4” remains ordinary text unless an actual source-provided link/reference target exists. The student may search for the figure label, but the UI must not manufacture a source hyperlink.

### 6.4 Equations and mathematical derivations

An equation can wrap or continue across a page/region, and a multi-line derivation can have alignment/continuation semantics. Preserve:
- equation/line sequence;
- equation labels and numbering;
- alignment points and operator placement;
- inline versus display distinction;
- continuation and grouping evidence;
- source page/region for each line.

Do not join separate equations because their numbers are consecutive or their alignment is similar. Do not detach an equation label from the equation it labels. If a split equation cannot be represented faithfully, preserve the original lines and record the unresolved/unsupported outcome rather than flattening it into an incorrect formula.

### 6.5 Headings, sections and page furniture

A heading at the bottom of a page may be followed by its section content on the next page. Repeated running headers/footers can identify a section or page context, but they are not necessarily content headings and must not be duplicated as section nodes.

Section hierarchy and reading order remain distinct. A heading's appearance or proximity does not alone establish section containment. Use the existing hierarchy rules and heading reconstruction contract. Cross-page continuation of a section does not imply that every subsequent page element belongs to it if intervening structural evidence says otherwise.

### 6.6 Footnotes, endnotes and citations

Footnote markers and note bodies may be separated spatially or placed on a later page. Association requires a matching marker/label and source context, not just nearest-position matching. Preserve note text and marker text exactly, including superscript/style evidence and ordering. A note body can remain source content even when its association is unresolved.

Bibliography entries and in-text citations are separate source content. Do not create citation-to-bibliography semantic links solely from matching author/year strings unless an explicit source target exists under the current relationship contract. Preserve citation strings and bibliography ordering.

## 7. Printed table of contents and index

### 7.1 PDF outline versus printed table of contents

The PDF outline is document-level navigation metadata. Its entries may be nested, collapsed, untargeted, point to an external document, or disagree with printed content.

The printed TOC is visible content. It may have leader dots, page labels, indentation and typography that express hierarchy. Preserve it as source content and preserve its own reading order. Do not replace the printed TOC with the outline or assume they are identical.

Student presentation may expose the verified PDF outline as a navigation panel. The printed TOC remains available as part of the learning material. If the two differ, do not silently reconcile one to the other; retain both and make the navigation source clear.

### 7.2 Printed TOC entries

A printed TOC entry commonly contains a title, indentation/level cues and a printed page label. These observations can be preserved as a TOC content structure where the existing `TableOfContents` content type supports them.

However, resolving a printed page label to a canonical target may require mapping printed numbering to physical PDF pages and matching the title to a heading. That is an inference unless the source contains an explicit link or other target metadata. Under the current CanonicalDocument v1 relationship rule, do not create a source link from that inference. Retain the printed entry faithfully and defer clickable printed-TOC target generation until an approved contract extension defines evidence, confidence, resolution and provenance.

### 7.3 Printed indexes

An index is a source-authored collection of terms, subentries and page references. Preserve:
- term and subentry text;
- ordering and grouping;
- all printed page labels/ranges;
- punctuation, see/see-also wording and other printed cross-reference text;
- page/region provenance.

Do not mistake an index page for a generated search index. A generated search index is a derived retrieval structure over canonical content; it is not a source-authored index and must not overwrite it.

A printed index can be displayed as content. Its page references must remain literal source values unless a separately authorized, validated page-label resolver is introduced. No new `Index` content model is required for v1 solely to create a clickable index. Reuse existing list/paragraph/TOC content where semantically appropriate; record a typed model gap only if real learning material demonstrates that the existing vocabulary cannot preserve index hierarchy and content without loss.

### 7.4 Derived navigation and search

The student experience may provide a derived navigation/search index built from verified canonical headings, page locations, figures, tables and source-provided links. It is a rebuildable projection, not a second source of truth.

Every derived entry must resolve to an existing canonical node or source page location. The projection must not:
- invent semantic links from keyword co-occurrence;
- merge distinct headings or repeated labels;
- claim a printed index reference is a verified destination;
- expose unsupported/unresolved links as working navigation;
- change source content, source order or canonical ownership.

## 8. Canonical representation and ownership

### 8.1 Reuse the current contract

The CanonicalDocument contract already distinguishes:
- parent/child hierarchy;
- scoped reading-order sequences;
- spatial annotations and relationships;
- source-provided links and references;
- typed content such as Figure, Reference, Link and TableOfContents;
- figure caption association;
- source evidence bindings, transformation provenance and exact-once source disposition.

Use those structures. A source link belongs to the source content element that carries it. The document-wide navigation panel or lookup index is derived from those owned elements and native outline observations.

### 8.2 Do not add a generic relationship graph

A generic edge graph for every continuation, citation, proximity, index entry, heading match and link would duplicate the existing hierarchy, reading sequence, spatial annotations and typed references. It would also make ownership, cardinality, validation and student navigation ambiguous.

For v1:
- use the hierarchy for containment;
- use reading-order sequences for order;
- use spatial annotations for physical location/relations;
- use existing typed source link/reference representations for native source targets;
- use existing typed content relationships such as figure-caption association;
- keep candidate inferred continuity in reconstruction diagnostics/provenance until it is qualified;
- represent a logical content item across pages as one canonical node with multiple source evidence locations only where the current binding contract can preserve that correctly.

If a demonstrated requirement needs an explicit continuation relation between separate canonical nodes and no existing typed contract can express it, document the gap and propose the smallest typed extension. Do not create a generic graph or use arbitrary metadata as a substitute.

### 8.3 Cross-page source binding

Every canonical node assembled from source observations across pages must retain all supporting source references and their original page/region addresses. The logical location of the canonical item must not overwrite the original physical locations.

For a multi-page paragraph/table/equation:
- retain ordered source observations;
- retain page and coordinate-system identity per observation;
- preserve original page boundaries and any meaningful fragment boundary;
- record the grouping/continuation transformation and its evidence;
- ensure every terminal source atom still receives exactly one final disposition;
- ensure every represented atom resolves to the exact canonical snapshot.

Do not bind only the first page or only the final merged text. Do not count aggregate blocks, derived lines or duplicate projections as extra terminal text ownership atoms.

### 8.4 Target identity and resolution

A target should resolve to the narrowest level supported by evidence:
1. exact source page/location or destination;
2. canonical node on that page/location, if the source geometry/ownership mapping is reliable;
3. page-only target when content-level mapping is not justified;
4. unresolved target when the destination cannot be mapped.

Do not guess a paragraph or heading target from page-level navigation. A source link to a page should remain a page link even if a heading on that page looks like a plausible destination.

## 9. Student learning experience

The purpose of navigation is to help students understand and move through learning material, not to reproduce every PDF control literally.

### 9.1 Primary reading experience

- Present reconstructed content in correct reading order and logical hierarchy.
- Preserve paragraph, table, figure, equation and note continuity where supported.
- Keep source page context available for content that spans pages.
- Do not expose extraction fragments as separate student paragraphs/tables when a single logical item is reliably established.
- Do not merge uncertain fragments into a false continuity.
- Keep meaningful references and links adjacent to the text that owns them.

### 9.2 Navigation panel

Where the PDF outline is available and valid, present it as a hierarchical contents/navigation panel:
- preserve source outline order and nesting;
- navigate to the resolved page and supported destination location;
- identify entries with no target as non-navigable labels rather than inventing one;
- distinguish internal, external and remote targets;
- keep navigation labels faithful to the source title;
- do not infer section hierarchy from visual heading styles to fill gaps in the PDF outline.

A reconstructed semantic heading outline may be useful in future, but it is distinct from the source PDF outline. It must be clearly identified as derived and requires its own approved contract and qualification.

### 9.3 Links and cross-reference affordances

- Render verified source-provided internal links as navigable links.
- Render external links according to the learning application's explicit safety policy.
- Preserve link text and link target separately.
- Where a source link resolves only to a page, navigate to that page without claiming a more precise content target.
- Where a textual cross-reference has no source link target, keep it as text; normal search can still help a student find related content.
- Provide a reliable return path to the referring content after navigation.

### 9.4 TOC and index presentation

- Keep the source printed TOC and index readable as part of the document.
- Provide the verified PDF outline as navigation when present.
- Do not silently turn printed page numbers into clickable links under the current contract.
- A derived search interface may find terms, headings and content locations, but must be distinguishable from a source-authored index.
- Preserve index term hierarchy and printed cross-reference wording even when the student uses search instead.

### 9.5 Page context and location

When useful, show the original PDF page label and/or page position for a canonical content item. Do not display a misleading page number when the source numbering is irregular or unavailable. A multi-page logical item may have multiple source locations; the UI should preserve the ability to inspect the relevant source page/crop.

Reflow, text-size changes and responsive layout must not change source page identities, canonical order or target resolution.

## 10. Ambiguity, confidence and failure behavior

PD-20 governs ambiguity. Apply it rather than inventing a second confidence system.

For each candidate continuity or target association, distinguish:
- directly observed source relationship;
- deterministically resolved native destination;
- strongly supported reconstruction;
- tentative candidate;
- unresolved;
- unsupported or unavailable.

The confidence of a derived relationship must be tied to the evidence and decision that produced it. Do not attach arbitrary numeric confidence values where no calibrated meaning exists.

Examples that must remain unresolved unless additional evidence exists:
- two adjacent paragraphs whose grammar could connect but whose topic changes;
- tables with similar columns on consecutive pages but different titles/subjects;
- a figure caption close to two figures;
- repeated heading text appearing on multiple pages;
- printed page number “12” mapping to more than one physical page due to front matter/restarted numbering;
- a link whose target page is outside the captured document;
- an outline item with no destination;
- a footnote marker with multiple possible note bodies.

Failure behavior:
- malformed links/outlines are preserved as source evidence and marked unresolved/unsupported;
- missing page labels do not cause a synthetic label to be treated as source evidence;
- missing targets do not become links to page 1 or a neighboring page;
- unresolved continuity does not cause fragments to be merged;
- unsupported source actions are not executed by the student interface;
- failed navigation resolution remains visible to completeness/accounting and does not disappear from the inventory.

## 11. Completeness, provenance and reconciliation

Apply SD-21 and SD-22:
- inventory native outline entries, link annotations and page-label facets separately from text atoms;
- distinguish one source link annotation from the text span that appears under its hot spot;
- preserve every source link/outline item, including those that are malformed, untargeted or unsupported;
- preserve printed TOC/index/reference content through the relevant text/content inventories;
- account for page coverage and target resolution independently;
- preserve source page identity, native locator, coordinate system and original destination;
- record grouping/continuation transformations with their source inputs and canonical outputs;
- do not deduplicate links solely because their target is the same;
- validate target page bounds and exact canonical target identity;
- validate that each represented source item has exactly one disposition;
- keep unresolved, unsupported, unavailable, absent and failed distinct;
- verify serialization, persistence/reload and Book consumption of navigation/relationship projections.

A document with a visually plausible TOC but unaccounted source links is not complete. A document with all link objects captured but incorrectly resolved destinations is not behaviorally correct. Completeness and target correctness must be assessed separately.

## 12. Verification and qualification

Validation must prove observable relationships and student navigation using representative PDFs. API calls returning data, valid-looking links or correct counts are not sufficient.

### 12.1 Native navigation fixtures

Include PDFs with:
- nested outlines/bookmarks and collapsed levels;
- outline items with page destinations, coordinate destinations, named destinations and no destination;
- internal links with page and location destinations;
- URI links, remote GoTo links and launch actions;
- malformed, missing or out-of-range destinations;
- multiple links with identical targets but different source locations;
- link annotations overlapping text, figures or page furniture;
- page labels using decimal, Roman, prefix/suffix and restarted numbering;
- no outline, no links and empty/partial navigation structures.

Assertions must compare captured source identities, source rectangles, link kinds, original targets, resolved page identities and supported view positions against independently inspected PDF evidence.

### 12.2 Printed navigation and reference fixtures

Include:
- printed TOC that matches the PDF outline;
- printed TOC that differs from the outline;
- printed TOC without PDF links or outline;
- indexes with nested entries, page ranges, see/see-also text and repeated page labels;
- in-text section/figure/table/equation references with and without actual PDF link annotations;
- citations and bibliography entries;
- footnotes/endnotes on the same page and on another page;
- front matter with Roman numbering and body pages with Arabic numbering.

Assert exact source text, hierarchy, page-label preservation and the rule that no unsupported link is synthesized.

### 12.3 Continuity fixtures

Include:
- paragraph continuation across page and column boundaries;
- hyphenated word at a page boundary;
- page ending at a sentence boundary followed by a new paragraph;
- tables continuing with repeated headers and explicit continuation captions;
- similar adjacent tables that must remain separate;
- figure/caption continuation and ambiguous caption placement;
- multi-line equations and derivations across regions/pages;
- section heading at page bottom with body on next page;
- running headers/footers that must not be treated as content continuation;
- footnote marker/note body matching and ambiguous matches.

Assertions must compare the logical content, ordering, source ownership, page/region locations, continuation decision and unresolved cases. A test that checks only the number of canonical nodes is insufficient.

### 12.4 Student experience and end-to-end behavior

Run representative PDFs through the relevant capture-to-CanonicalDocument-to-Book workflow. Verify:
- TOC navigation opens the correct page/location and preserves hierarchy;
- source internal links navigate to the correct destination;
- external/remote actions follow explicit consumer policy;
- return navigation restores the referring location;
- printed TOC/index remains readable and unchanged as content;
- unresolved printed references are not presented as verified hyperlinks;
- multi-page paragraphs and tables read as one logical item only when qualified;
- page labels and physical page indices are not confused;
- reflow, accessibility settings and display-size changes preserve target identity and content order;
- persistence/reload retains relationships and source bindings.

Use independently established expected outputs and source visual inspection. Include positive, negative, boundary, ambiguous and unsupported cases. Follow CanonicalDocument EC-08/EC-09 and AGENTS.md §4.3. Report exact commands, environment, fixture identities, expected-result provenance, actual results, skips and remaining limitations.

This solution defines the validation plan; tests and real-PDF qualification have not been executed as part of this design work.

## 13. Scope decisions

| Classification | Decision |
|---|---|
| **Required now** | Preserve native PDF outlines, links, destinations and page labels where exposed; distinguish source navigation from printed TOC/index/reference text; preserve source link target and hot-spot ownership; distinguish physical page index from printed page labels; reconstruct demonstrated paragraph/table/figure/equation continuity only with content-specific evidence; preserve cross-page source locations and transformations; resolve native destinations to page/location without overclaiming content-level precision; keep unresolved relationships explicit; present verified source navigation in the student experience; qualify behavior with real PDFs |
| **Existing capability to reuse** | Canonical hierarchy; scoped reading-order sequences; spatial annotations and coordinate systems; typed Figure/Reference/Link/TableOfContents content; figure-caption association; SourceReference and ExtractionBinding; TextTransformation and provenance; source link/annotation evidence; CompletenessReport, inventories/dispositions and certification; Book projection |
| **Extensibility seam** | If the current canonical source-link contract cannot retain a concrete native destination kind or view position needed by a demonstrated source link, add the smallest typed field/variant to the existing Link representation. If a real cross-page content case requires multiple source locations on one canonical node and current provenance cannot represent them, close that exact provenance gap. If a separately approved future requirement needs clickable printed TOC/index entries, first define a typed, evidence-backed printed-reference resolution contract with explicit inferred-vs-source-provided semantics. |
| **Deferred** | Automatic linking of printed TOC/index page numbers; semantic resolution of textual citations to bibliography entries; generated backlinks; generated section outline when PDF outline is absent; universal printed-page-number resolver; semantic index extraction and clickable index; cross-document knowledge graph; generalized relationship discovery engine; inferred cross-reference links from wording or proximity |
| **Rejected** | Generic untyped relationship graph; merging content based only on page adjacency; assuming outline equals printed TOC; assuming printed page number equals physical PDF page index; treating every textual mention as a hyperlink; silently resolving ambiguous targets; flattening multi-page content to strings; dropping original fragment/page evidence after merging; making a derived navigation index a second source of truth; executing arbitrary PDF actions in the learning UI |

The deferred clickable printed TOC/index capability is not a rejection of its educational value. It is deferred because CanonicalDocument v1 explicitly limits represented links/references to source-provided targets. Reconsider only when the owner authorizes a contract extension and representative PDFs establish the required resolution semantics.

## 14. Relationship to other problem definitions and solutions

- **PD-00:** source/document/page identity and capture context.
- **PD-01:** character identity for text and reference labels.
- **PD-02:** reading order within and across regions.
- **PD-04:** geometry, baselines and coordinate relationships.
- **PD-13 / PD-14 / PD-15 / PD-17:** figure/image/drawing evidence used in figure continuation and caption association.
- **PD-18:** page-level layout and spatial organization; PD-19 owns cross-region/page continuity.
- **PD-20:** ambiguity and confidence for candidate continuations and target resolution.
- **PD-21 / SD-21:** source fidelity and provenance for grouped cross-page content.
- **PD-22 / SD-22:** completeness, inventory accounting and information-loss controls.
- **PD-23 / SD-23:** typography and glyph evidence when matching style or preserving meaningful labels across regions.
- **CanonicalDocument contract v1:** hierarchy, reading sequences, spatial annotations, source-provided links/references, typed content, provenance and certification.

## 15. Design conclusion

The learning experience should connect the material that the source actually connects, preserve the content that continues across pages when the evidence supports it, and never manufacture a destination simply because a student would find it convenient.

The minimum defensible design is to capture native navigation structures and page labels, preserve printed TOCs/indexes/references as source content, keep page identity forms distinct, reconstruct content continuity with family-specific evidence, and project verified relationships into student navigation without creating a parallel semantic graph.

**Join content only when continuity is established. Navigate only to targets that are established. Preserve every original page location. Keep uncertainty visible.**

Validation is **designed, not executed**. Representative source-case qualification, native-navigation behavior verification and end-to-end student-navigation testing remain open.

## References

1. PyMuPDF — [Document](https://pymupdf.readthedocs.io/en/latest/document.html): document outlines/TOC, page-label APIs and navigation-related document methods.
2. PyMuPDF — [Page](https://pymupdf.readthedocs.io/en/latest/page.html): page link annotations, link kinds, hot-spot rectangles, destinations and page labels.
3. PyMuPDF — [Link](https://pymupdf.readthedocs.io/en/latest/link.html): link destination and external-target properties.
4. PyMuPDF — [Outline](https://pymupdf.readthedocs.io/en/latest/outline.html): outline hierarchy, titles, page destinations and external targets.
5. Adobe — [PDF Reference, Document-Level Navigation](https://opensource.adobe.com/dc-acrobat-sdk-docs/pdfstandards/pdfreference1.3.pdf#page=401): explicit/named destinations, outlines and link annotations.
6. Project — [Canonical Document Contract v1](../../designs/canonical-document-contract-v1.md), especially §§5, 7–10 and 21.

API behavior must be verified against the exact PyMuPDF/MuPDF version pinned by this repository. Documentation describes available API concepts, not proof that every field is exposed by the project's capture version.

## 16. Adversarial review amendments — 2026-12-06

The following amendments close pre-implementation gaps in API interpretation, source-item accounting, content-family coverage and student-facing fidelity. They refine the existing typed-contract approach; they do not introduce a generic relationship graph or authorize implementation.

### 16.1 PyMuPDF navigation API semantics and exact capture

The API inventory in §4 is directionally correct but needs the following exact distinctions. Verify every method and field against the pinned PyMuPDF 2.2 / MuPDF 1.28.6 runtime before treating it as an available capture contract.

**Document outline / bookmarks**
- Use `Document.get_toc(simple=False)` when destination details are required. The returned entries include hierarchy level, title, a page value, and a destination dictionary. The list entry's page value is 1-based; the destination dictionary's `page` for internal GoTo destinations is 0-based. A page value of `-1` indicates no in-document page target (including no destination or an outside-document target); inspect the destination kind and fields rather than guessing which case applies.
- Preserve the entry order and level exactly. Preserve destination kind, filename/remote target, target page, target point, zoom, named-destination name, xref, and supported appearance/collapse properties when exposed. Do not treat the simplified TOC page field as the complete destination.
- The outline is a linked hierarchy, not proof of printed TOC content or of the complete semantic section hierarchy. An outline entry without a target remains a useful non-navigable label.

**Page links and annotation inventories**
- Use `Page.get_links()` or `Page.links()` as the authoritative PyMuPDF page-link enumeration. `Page.links()` is an iterator over the same link dictionaries and can filter by link kind.
- Do not rely on `Page.annots()` to enumerate link annotations: PyMuPDF exposes links, ordinary annotations and form widgets through separate APIs/iterators. Use `Page.get_links()` for link details, `Page.annots()` for ordinary annotation objects, and `Page.widgets()` for form fields.
- Where complete source-level accounting of entries in a PDF page's `/Annots` array is required, reconcile the typed iterators with `Page.annot_xrefs()` (and `Page.annot_names()` where useful). The xref/type inventory includes annotation, widget and link entries; it is a cross-check, not a substitute for the typed link dictionaries. Keep link, annotation and widget dispositions separate.
- Preserve each link's source page, `from` hot-spot rectangle, kind, xref/identity where exposed, original URI or filename, target page, target point and zoom where applicable. A hot-spot rectangle is source geometry; it is not the target geometry.
- Do not assume every link dictionary has every target field. Fields vary by link kind. Keep absent, empty, malformed, unsupported and unresolved distinct. Never coerce a remote GoTo or launch action into an internal page link or ordinary web URL.

**Page labels and page identity**
- `Document.get_page_labels()` returns the page-label rule definitions, not the resolved label for every page. `Page.get_label()` returns the resolved label for a page. `Document.get_page_numbers(label)` returns all matching zero-based page indexes; labels are not guaranteed unique. Do not use `only_one=True` unless uniqueness is independently established.
- Preserve the label definitions and resolved per-page labels separately from physical zero-based page index, source-page identity and student display numbering. A missing label is not permission to synthesize a printed page number.

These APIs were introduced in PyMuPDF versions earlier than the inspected runtime (for example, page-label APIs in 1.18.x and extended drawing observations in 1.22.x); that history does not replace verification of the actual pinned package. The runtime's observed output shape and behavior are authoritative.

### 16.2 Native navigation completeness and malformed-source handling

The source navigation inventory must not depend only on successfully normalized API results. For every page, reconcile:
1. the `/Annots` entry inventory where available;
2. link dictionaries returned by `get_links()`;
3. ordinary annotation objects returned by `annots()`;
4. widget objects returned by `widgets()`;
5. document outline entries returned by `get_toc(simple=False)`;
6. page-label rule definitions and resolved labels.

A discrepancy between these views is itself a capture finding. Preserve the available native locator and failure reason; do not silently omit an object because one high-level accessor could not normalize it. Keep document-level outline inventory independent from page-level link/annotation inventory. A link annotation and its displayed text are two source facets and must not be double-counted as the same terminal text atom.

Add explicit cases for duplicate or repeated link annotations, overlapping link hot spots, links covering image/vector regions, invisible or zero-area hot spots, malformed dictionaries, named destinations that cannot be resolved, target pages outside the captured page set, remote targets, launch actions, empty URI targets, encrypted/restricted documents, and pages whose link inventory is unavailable. Verify that duplicate targets do not cause distinct source annotations to be deduplicated.

### 16.3 Content-family continuity coverage

The current family-specific sections cover paragraphs, tables, figures, equations, headings and notes. Add the following cases to the continuity decision inventory, using the owning reconstruction solution and evidence rather than a universal adjacency heuristic:

- ordered and unordered lists whose items or nested levels cross a page/column boundary;
- code, pseudocode, command examples and preformatted blocks where indentation and line breaks are meaningful;
- worked examples, problem statements, solution steps, proofs, definitions, theorems, exercises and answer keys that continue across regions;
- callouts, sidebars, boxed notes, warnings and marginal annotations that are visually detached from their anchor text;
- multi-column flow interrupted by a full-width figure/table, including text that resumes in a later column or below the spanning object;
- a row/cell or long cell content split across pages, and a table fragment that begins/ends mid-row;
- captions, legends, subfigure labels and equation labels placed on a different region/page from the associated object;
- repeated running headers/footers and page numbers that resemble content but are page furniture;
- scanned/OCR pages where reading order, word boundaries or line continuity are uncertain.

For each family, preserve the original page/region fragment boundaries even when a single logical item is established. Do not merge different content families merely because they share geometry or numbering. If the current canonical vocabulary cannot represent the verified logical item with its multiple original locations, record a precise contract gap and preserve the separate fragments until that gap is approved and closed.

### 16.4 Exact source text and transformations at boundaries

Continuity reconstruction must not silently normalize source content:
- Preserve visible hyphens, soft hyphens, line-end hyphenation, punctuation, whitespace evidence, capitalization, equation labels and list markers in the source observations.
- Do not remove a line-end hyphen or join a split word merely because the next page begins with a plausible suffix. Distinguish a printed hyphen from a line-break hyphenation candidate and from a Unicode soft hyphen using the captured character evidence and visual source where necessary.
- If a student-readable logical text view joins or dehyphenates fragments, retain the original fragments and record the exact reversible transformation, its inputs/outputs and supporting evidence under SD-21. The derived display text must not replace the source text.
- Preserve repeated table headers and page furniture as source observations even if a presentation projection chooses not to repeat them in a compact view. Presentation suppression is not source deletion.
- Keep page breaks, column breaks and region boundaries available as source-location facts; do not insert invented punctuation, spaces, list markers or continuation labels to make the content appear smoother.

### 16.5 Target resolution and student interaction boundaries

A resolved target must retain both the original PDF destination and the canonical page/location mapping. Mapping is a separate decision from capture:
- validate target page index bounds against the captured document page inventory;
- validate any destination point/zoom in the coordinate frame expected by the viewer, applying the documented page transform exactly once;
- preserve page-only destinations as page-only;
- distinguish a target outside the captured PDF from an invalid in-range target and from a destination kind unsupported by the viewer;
- do not execute PDF launch actions, open local file paths, fetch remote documents or auto-open external URIs during extraction;
- let the student-facing consumer apply its explicit external-navigation policy and present the destination safely;
- retain a stable referring location so the student can return to the exact source context after navigation.

The student experience is a learning-material reader, not a PDF action executor. Navigation convenience must never alter the canonical content, source order, page identity, source target or unresolved disposition.

### 16.6 Additional qualification gates

Before SD-19 is described as qualified, end-to-end fixtures must include (a) a PDF with nested and untargeted outline items, (b) each supported link kind including malformed/unsupported cases, (c) repeated/non-unique page labels, (d) printed TOC/index content that disagrees with the PDF outline, (e) cross-page cases from each required content family above, and (f) a viewer round-trip that navigates to a verified destination and restores the referring location.

Assertions must compare original source objects and exact text/geometry, not only link counts, page counts, or successful navigation calls. They must verify source-to-canonical binding, all original locations, content preservation, target resolution precision, explicit failure dispositions, serialization/reload and Book/student presentation. The existing seven-page SD-18 corpus and designed SD-19 fixtures do not yet constitute this qualification evidence.

No real-PDF behavioral qualification or student-navigation test is claimed by this amendment.

