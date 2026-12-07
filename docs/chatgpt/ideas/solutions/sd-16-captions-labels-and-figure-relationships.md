# SD-16 — Captions, Labels, and Figure Relationships

> **Solution Design — 2026-12-06**
>
> Establish source-backed relationships among figure regions, internal labels, panel markers, captions, titles, legends, and references in surrounding prose. Preserve each text observation and distinguish an explicit reference from a caption association; proximity alone does not establish either.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-16 — Captions, Labels, and Figure Relationships |
| Group | Image and Figure Reconstruction (PD-13–PD-17) |
| Status | Solution design complete for textual-role candidates, figure/panel associations, prose references, multi-part captions, and ambiguity handling; source-specific visual adjudication and implementation qualification remain |
| Evidence baseline | PyMuPDF 2.2; MuPDF 1.28.6; seven source pages and independent human-readable source descriptions |
| Implementation | No production changes authorized by this solution design |

## 1. Problem context and evidence boundary

A figure's meaning and placement on a page are often established jointly by its image/vector components, nearby labels, a caption, and references in the surrounding prose. Those relationships may be explicit, as with a numbered “Figure 1-13” caption and a matching reference in the text, or implicit, as with an uncaptioned diagram embedded in a worked problem.

The problem is to identify and preserve these relationships without assuming that every nearby text block is a caption, that every short text span is a label, or that the closest figure is the intended target. A caption may precede or follow a figure, wrap across multiple lines, share a caption with several panels, or be separated from the figure by other page content. Panel labels and internal annotations may be spatially inside the figure but relate to only one component or subfigure.

**A caption, an internal label, a panel marker, and a prose reference are different relationship types.** Preserve the original text and its source geometry; derive the role and target association separately.

### 1.1 Evidence roles

Keep these claims separate:

1. **Text observations:** original characters, spans, lines, blocks, text direction, geometry, typography, source order, and provenance.
2. **Figure/panel observations:** accepted or unresolved region and composition records from SD-13 and SD-15, including component and panel identities.
3. **Textual-role candidates:** possible figure number, title, caption, panel label, annotation, legend, axis label, source credit, or prose reference.
4. **Association evidence:** explicit matching identifiers, textual references, geometric placement, alignment, typography, reading sequence, component anchoring, and visual confirmation.
5. **Relationship assessment:** supported, competing, unresolved, or rejected text-to-figure/panel/component relationships.
6. **Semantic interpretation:** the meaning of the figure or the scientific/domain claim expressed by its caption. This is not inferred by the association algorithm.

A text block may be a valid caption candidate even when its association is unresolved. A text block can refer to a figure without being its caption. An internal label may belong to one panel while a shared caption belongs to the parent figure.

### 1.2 Ownership boundaries

- **PD-00:** page identity and coordinate context.
- **PD-02–PD-04:** text order, grouping, continuity, and geometry. SD-16 consumes these observations and assessments; it does not rebuild reading order.
- **PD-05–PD-09:** mathematical/scientific notation inside captions or labels.
- **PD-10–PD-12:** table titles, table captions, and cell labels when they belong to a table.
- **PD-13 / SD-13:** image and figure region identity and geometry.
- **PD-14 / SD-14:** image source representation and payload availability.
- **PD-15 / SD-15:** internal figure composition and component/panel structure.
- **PD-16 / SD-16:** associations among figures, panels, text labels, captions, prose references, and other source elements.
- **PD-17 / SD-17:** vector primitives that may support label anchors, leader lines, or panel boundaries.
- **PD-18:** page-level spatial organization and broader relationships between content regions.
- **PD-19:** cross-page continuity and relationships that extend beyond one page.
- **PD-20–PD-22:** ambiguity, provenance, and completeness.

SD-16 does not rewrite text, infer reading order from proximity, reconstruct figure internals, or decide table-caption relationships owned by PD-10–PD-12.

## 2. Available PyMuPDF evidence

| Observation | Relationship use | Constraint |
|---|---|---|
| `Page.get_text("rawdict")` | Character and span identity, bbox/origin, line direction, writing mode, font, size, flags, and hierarchy. | Source hierarchy and sequence must be preserved; character geometry does not itself identify a caption. |
| `Page.get_text("dict")` | Block/span geometry and text content for candidate caption/label regions. | Block order is not automatically human reading order. |
| `Page.get_text("words")` | Word-level geometry and text for matching figure numbers and explicit textual references. | Word extraction is a projection; preserve its relation to source spans/characters. |
| `Page.get_texttrace()` | Character-level paint sequence and geometry for comparing textual candidates with page rendering. | Paint sequence is not semantic reading order. |
| `Page.get_bboxlog(layers=True)` | Independent paint-order and bbox evidence for text, images, and vector paths. | Paint order can support overlap/placement analysis but does not prove a caption association. |
| `Page.get_links()` and annotations | Explicit PDF links or annotations that may point to a figure or reference. | A hyperlink is explicit relationship evidence only when its target and text/source context are preserved; absence of a link proves nothing. |
| SD-02–SD-04 text interpretation | Reading sequence, grouping, and orientation-aware text geometry. | SD-16 consumes the owning text result and preserves conflicts rather than creating a second text-order algorithm. |
| SD-13 / SD-15 region and composition | Figure/panel/component bounds and identities. | Region identity and composition may themselves be unresolved. |

The seven supplied fixture pages have page rotation zero. The captured text and figure APIs still expose local text directions and image transforms; all relationship comparisons must use a common page frame and preserve the original local orientation.

## 3. Relationship solution

### 3.1 Establish the figure and panel targets

Begin with the SD-13 region and SD-15 composition assessment. Preserve the target's accepted, partially supported, or unresolved state.

A text association cannot be stronger than its target. If the figure region or panel boundary is unresolved, preserve the text candidate and its possible targets without asserting definitive ownership.

Targets may include:

- the parent figure region;
- an identified panel or subfigure;
- a component within a figure;
- a related page region when the text is contextual rather than figure-owned.

### 3.2 Inventory text candidates without rewriting text

Collect source text observations from the owning text reconstruction evidence. Retain the exact text, character/span references, bbox, direction, typography, block/line hierarchy, source order, and page frame.

Candidate discovery may use text cues such as “Figure”, “Fig.”, a figure identifier, a panel marker, caption-like sentence structure, or explicit prose references. These cues generate candidates; they do not by themselves establish role or target.

Preserve original capitalization, punctuation, numbering, abbreviations, mathematical notation, and line breaks where they are part of the source. Do not normalize or paraphrase a caption in the source evidence record.

### 3.3 Distinguish textual roles

Assess the role of each candidate independently. The relevant roles include:

| Role | Meaning |
|---|---|
| **FIGURE_TITLE** | A title or heading that names the figure or chart. |
| **FIGURE_NUMBER** | An explicit figure identifier, such as “Figure 1-13” or “Figure CC”. |
| **FIGURE_CAPTION** | Descriptive text that explains or contextualizes the parent figure. |
| **PANEL_MARKER** | A short marker identifying a subfigure/panel, such as “a” or “b”. |
| **PANEL_CAPTION** | Descriptive text associated with one panel/subfigure. |
| **INTERNAL_LABEL** | Text that labels a visible component, substance, object, axis, symbol, or other part inside the figure. |
| **LEGEND_OR_KEY** | Text that explains a symbol, line, color, or repeated visual encoding. |
| **SOURCE_CREDIT** | Attribution or source text associated with the figure. |
| **PROSE_REFERENCE** | Text in surrounding prose that explicitly refers to a figure or panel. |
| **CONTEXTUAL_TEXT** | Nearby text with a spatial or topical relationship that is not established as a caption or label. |
| **UNRESOLVED_TEXT_ROLE** | Text whose role cannot be established from available evidence. |

A candidate may have more than one role when the source genuinely combines them, such as a caption beginning with a figure number and title. Preserve the source text once and record the role decomposition as an assessment over its source spans; do not duplicate the source text as separate independent observations.

### 3.4 Establish association evidence

Evaluate each candidate association using independent evidence dimensions:

1. **Explicit identifier match:** a figure number or panel marker in the candidate matches a figure/panel identifier supported by the source.
2. **Explicit textual reference:** surrounding prose names the same figure or panel.
3. **Spatial relationship:** the candidate's page-space position, orientation, alignment, and distance relative to the figure/panel are consistent with the proposed role.
4. **Typographic relationship:** font, size, weight, style, indentation, and line grouping are consistent with the role and local document conventions.
5. **Reading-sequence relationship:** the text sequence and surrounding content order support the proposed association, using PD-02/PD-03 evidence rather than a new local order.
6. **Component anchor:** a label is visibly attached to a component through an anchor, leader line, connector, enclosure, axis, or other source-backed relationship.
7. **Visual confirmation:** the original PDF or a targeted page rendering confirms the proposed association where structured evidence is insufficient.

No single proximity measure establishes a caption. A caption may be above, below, beside, or otherwise separated from its figure. A text block near two figures may be ambiguous even if one is slightly closer.

### 3.5 Associate captions and titles with parent figures

A caption candidate is associated with a parent figure only when the evidence supports both its textual role and target. Strong evidence includes an explicit figure identifier that matches the figure, a clear visual grouping, consistent typography/reading sequence, or a combination of these.

Preserve separately:

- figure identifier;
- title;
- caption body;
- source credit;
- the exact text observations contributing to each part;
- the parent figure target;
- the evidence and disposition for the association.

A title is not automatically a caption. A nearby section heading, running header, table title, or prose paragraph must not be promoted to a figure caption solely because it is adjacent to a graphic.

### 3.6 Associate panel markers, subcaptions, and internal labels

Use the SD-15 panel/component inventory to associate markers and labels with their supported target:

- panel markers such as “a” and “b” may identify subfigures;
- a panel caption may describe one subfigure;
- internal labels may identify a component, axis, substance, or symbol;
- a legend entry may explain a visual encoding;
- a label connected by a leader line may identify a specific component.

A marker's position and source text are preserved independently from the panel boundary. If panel membership is unresolved, retain the marker-to-panel alternatives. Do not assign an internal label to the nearest component without connector, alignment, or visual support.

### 3.7 Associate references in surrounding prose

A prose reference is a relationship from a text observation to a figure or panel, not a caption. Prefer explicit identifiers and source wording. Preserve the exact referenced text and the target identity.

If a prose sentence refers to “the figure below” or uses an unnumbered contextual reference, use the owning reading sequence and page-layout evidence. If more than one target is plausible, preserve the competing targets or leave the reference unresolved.

A hyperlink or PDF annotation may provide additional explicit evidence. Retain its original target and source identity; do not assume that every link near a figure points to that figure.

### 3.8 Support shared and multiple associations

The relationship model must support:

- one caption shared by a parent figure with multiple panels;
- separate panel captions under a shared figure number;
- several internal labels associated with one component;
- one label or legend applying to multiple components;
- one prose reference naming multiple figures;
- multiple prose references pointing to the same figure;
- source credits or notes associated with the parent figure.

Do not force all associations into one-to-one cardinality. Do not duplicate the source text observation to make a one-to-one model fit.

### 3.9 Adjudicate and preserve alternatives

Each candidate relationship receives one of these dispositions:

| Disposition | Meaning |
|---|---|
| **SUPPORTED_ASSOCIATION** | The text role and target relationship are supported by source evidence. |
| **COMPETING_ASSOCIATIONS** | Two or more targets remain plausible; preserve the alternatives and evidence. |
| **UNRESOLVED_ASSOCIATION** | The candidate role or target cannot be established from available evidence. |
| **REJECTED_ASSOCIATION** | Evidence shows that the proposed text-to-figure relationship is incorrect; preserve the reason. |

A supported textual role does not imply a supported target. For example, a paragraph may clearly be a caption while its target remains ambiguous between two adjacent figures.

## 4. Difficult cases and required handling

| Case | Required handling |
|---|---|
| Caption above the figure | Use text role, identifier, alignment, and reading-sequence evidence; do not assume captions are below. |
| Caption below the figure | Associate only when the text role and target are supported; proximity alone is insufficient. |
| Caption beside the figure | Preserve orientation and page-frame geometry; evaluate reading sequence and visual grouping. |
| Multi-line caption | Preserve original line/span/character references and source sequence; do not split into unrelated captions. |
| Figure number and title in one block | Preserve the text once and record supported role segments/relationships. |
| Shared caption for multiple panels | Associate caption with parent figure; preserve panel markers and panel-specific captions separately. |
| Separate panel captions | Associate each caption with the appropriate panel only where evidence supports it. |
| Internal label near several components | Preserve competing component targets unless an anchor, connector, or visual evidence resolves the association. |
| Axis labels and tick labels | Keep as internal labels/axis observations; do not promote to external captions. |
| Legend/key | Preserve the legend group and each entry-to-symbol association where visible; do not treat it as a caption by default. |
| Source credit or note | Preserve attribution role separately from descriptive caption text. |
| Prose reference with explicit number | Match the exact identifier; preserve the original text and reference location. |
| Prose reference without a number | Use reading sequence and local context; retain alternatives when ambiguous. |
| Figure referenced before it appears | Preserve the prose reference and target; do not require preceding visual proximity. |
| Multiple figures close together | Use explicit identifiers, reading sequence, and visual evidence; no nearest-figure assignment by default. |
| Figure without a caption | Preserve the figure and its contextual relationships; do not invent a caption. |
| Caption without a detected figure region | Preserve the caption candidate as unresolved; absence of a region candidate does not invalidate the text. |
| Figure identifier reused or inconsistent | Preserve exact source identifiers and conflicts; do not renumber or silently repair. |
| Text split across columns | Consume PD-02/PD-18 reading-order and layout evidence; do not use simple geometric proximity across columns. |
| Caption on another page | Preserve the unresolved/cross-page candidate; cross-page continuity is owned by PD-19. |
| Table title/caption | Preserve table ownership under PD-10–PD-12; do not classify as a figure caption. |
| Panel marker visually resembles ordinary prose | Preserve source text and unresolved role until visual/structural evidence supports panel membership. |

## 5. Source-grounded relationship examples

### 5.1 Figure 1-13 — `chem_p12.pdf`

The independent description states that the prose refers to Molina and Rowland's model in Figure 1-13. The figure has two stages marked “a” and “b”, named substances, and a caption describing the two-stage sequence.

The evidence model must keep separate:

- the explicit prose reference to Figure 1-13;
- the figure number and caption;
- panel markers “a” and “b”;
- internal substance labels;
- the parent figure and its two-stage composition.

These are related but not interchangeable observations. The caption is associated with the parent figure; panel markers and internal labels are associated with their respective panels/components; the prose reference points to the figure. The visual source remains authoritative for exact label placement.

### 5.2 Free-body diagram — `bigler_p314.pdf`

The source description identifies a free-body diagram within a worked problem and states the two opposing pulls and their directions. This is a contextual association between the problem statement/calculation and the diagram even if a conventional external caption is absent.

Preserve the problem text, diagram region, internal force labels, and any explicit or visually supported relationship. Do not manufacture a caption simply because the diagram belongs to the problem.

### 5.3 Diagram associated with a mathematical derivation — `e_equations.pdf`

The source description identifies an explanatory diagram associated with a mathematical derivation. Preserve the diagram-to-derivation relationship separately from the figure's internal component relationships and from any caption association. Mathematical structure remains owned by PD-05–PD-09.

### 5.4 Figure CC — `t_periodic.pdf`

The source description identifies the chart title as “Periodic Table of the Elements” and Figure CC. The chart also contains group and period labels, element-cell text, and detached lanthanide/actinide rows.

The figure identifier/title, group and period labels, and cell text have different roles. Table-like cell structure remains owned by PD-11/PD-12; SD-16 preserves the title/identifier and other supported figure relationships without flattening the chart into a caption or assigning every cell label to the caption.

### 5.5 Circuit symbol table — `a2_p09.pdf`

The source description identifies paired component names and graphical circuit symbols in Table O. These are table-cell relationships, not figure-caption relationships. Preserve table ownership and the source pairing under SD-10–SD-12. The presence of graphical symbols does not make the component names figure captions.

## 6. Invariants

1. Every text candidate retains its original character/span/block identity, geometry, source sequence, and provenance.
2. Textual role and target association are separate assessments.
3. A prose reference is not a caption; a title is not automatically a caption; a panel marker is not a figure number.
4. Proximity alone never establishes caption, label, or reference ownership.
5. Explicit identifiers and references are preserved exactly, including inconsistencies.
6. Multi-line and multi-span captions preserve their source grouping and order.
7. Parent-figure captions and panel-specific captions remain distinct.
8. One caption or label may relate to multiple targets where the source supports it; source text is not duplicated to force one-to-one cardinality.
9. Internal labels retain component/panel relationships separately from external captions and prose references.
10. Mathematical/scientific content retains its owning structure and is not flattened by relationship assessment.
11. Table titles, captions, and cell labels remain table-owned where applicable.
12. Cross-page relationships remain unresolved or are handed to PD-19; they are not silently closed page-locally.
13. Competing and rejected associations retain their evidence and reasons.
14. No text is invented, paraphrased, renumbered, or silently repaired to make an association appear consistent.
15. A figure's source completeness is not inferred from the presence of a caption.

## 7. Validation requirements

Validation must establish correct textual roles, figure/panel targets, and preservation of original text evidence. It must include explicit and implicit associations, negative cases, and ambiguous multi-figure layouts.

| Case | Required evidence |
|---|---|
| Explicit numbered caption | Exact figure number and caption are associated with the correct region. |
| Prose reference | Explicit textual reference points to the correct figure/panel and retains source text identity. |
| Caption above/below/beside | Association remains correct across placement variations and page orientations. |
| Multi-line caption | All source spans/lines remain in the correct sequence and one caption group. |
| Shared caption | Parent figure association and panel relationships are represented without text duplication. |
| Panel marker and subcaption | Marker and caption target the correct panel, not merely the parent or nearest panel. |
| Internal component label | Label is associated with the correct component or remains unresolved. |
| Legend/axis labels | Internal role is distinguished from external caption and ordinary prose. |
| Source credit | Attribution remains separate from descriptive caption content. |
| Figure with no caption | No caption is fabricated; contextual relationships remain available. |
| Caption with no figure candidate | Caption text is preserved and its target remains unresolved. |
| Two nearby figures | No false nearest-neighbor caption or reference association is introduced. |
| Figure referenced before/after | Explicit reference resolves independently of local visual proximity. |
| Table title/caption | Table ownership is preserved and no false figure association is created. |
| Cross-page caption | Cross-page association is not falsely certified by page-local evidence. |
| Conflicting identifiers | Exact identifiers and competing associations survive serialization. |
| Rotated text or figure | Original coordinate frame, text direction, and transform remain intact. |
| Round-trip persistence | Text identity, role assessments, targets, evidence, and alternatives survive serialization/reload. |

Measure separately:

- caption-role precision and recall;
- title/number/panel-marker/legend/credit role accuracy;
- text-to-parent-figure association precision and recall;
- text-to-panel/component association precision and recall;
- prose-reference target accuracy;
- multi-line caption grouping and ordering fidelity;
- shared-caption and multi-target relationship fidelity;
- false association rate for nearby prose, headings, tables, and page furniture;
- unresolved/competing association rates;
- source-text identity and provenance preservation.

A matching caption string or an adjacency heuristic that appears correct on one page is not sufficient evidence of reliable relationship reconstruction.

## 8. Resolved decisions and explicit deferrals

| Question | Decision | Disposition |
|---|---|---|
| Is proximity enough to identify a caption? | No. Combine explicit identifiers, text role, geometry, typography, reading sequence, and visual evidence. | Required now |
| Is every figure-related paragraph a caption? | No. Preserve prose references and contextual relationships separately. | Required now |
| Are panel markers internal labels? | They are separate marker observations with panel-target associations. | Required now |
| Can a caption cover multiple panels? | Yes. Associate it with the parent figure and preserve panel-specific associations separately. | Required now |
| Can one label apply to multiple components? | Yes, where the source supports it; do not duplicate source text. | Required now |
| Does an unresolved figure region permit a definitive caption association? | No. Preserve candidate relationships and their unresolved status. | Required now |
| Who determines text reading order? | PD-02/PD-03; SD-16 consumes that evidence. | Required now |
| Who owns table captions and cell labels? | PD-10–PD-12. | Required now |
| Who owns cross-page figure/caption continuity? | PD-19. | Required now |

**Deferred**

- Semantic interpretation of caption claims, scientific validity, or domain-specific correctness. Trigger: a separately approved semantic validation requirement with an independent authority.
- Automatic caption generation or rewriting. Trigger: an explicit content-generation consumer requirement; generated text must remain distinct from source captions.
- Generalized cross-page caption/figure matching. Trigger: a concrete multi-page figure/caption case and PD-19 design.
- OCR or visual-language extraction of text not represented by source text observations. Trigger: a demonstrated source case where the required text is unavailable from the existing capture modalities.

These deferrals do not permit inventing captions, repairing source identifiers, or treating unresolved relationships as supported.

## 9. Dependencies

- PD-00 page geometry and coordinate context.
- PD-02–PD-04 text order, grouping, and geometry.
- PD-05–PD-09 mathematical/scientific notation in labels and captions.
- PD-10–PD-12 table title/caption and cell ownership.
- SD-13 image and figure region identification.
- SD-14 image source representation.
- SD-15 figure composition and panel/component inventory.
- PD-17 / SD-17 vector evidence for leader lines, panel borders, and component anchors.
- PD-18 page-level spatial organization.
- PD-19 cross-page continuity.
- PD-20–PD-22 ambiguity, provenance, and completeness.

## 10. Change history

- **2026-12-06:** Initial solution design based on PyMuPDF 2.2 / MuPDF 1.28.6 artifacts and independent source descriptions. Established distinct roles for titles, captions, panel markers, internal labels, legends, credits, and prose references; evidence-backed many-to-many associations; and explicit ambiguity/abstention.


## 11. Adversarial review — reference integrity and student navigation

This design preserves caption and label relationships, but the learning platform also needs a strict distinction between a source-provided PDF navigation target and a relationship inferred from text/layout. Students may use the latter for context, but it must never be presented as though the PDF itself contained a link.

### 11.1 Preserve source text and source links independently

Retain the original caption, label, panel marker, legend, and prose-reference text with its exact character/span identity, punctuation, line sequence, geometry, and source address. A role assessment or normalized lookup key is a derived aid; it must not replace or rewrite the source string. Do not correct figure numbering, spelling, capitalization, abbreviations, or apparent cross-reference mistakes in the source record.

For PDF links and annotations, preserve the original annotation identity, rectangle, subtype, action kind, URI or destination data, named destination where exposed, and page target. Distinguish URI links, internal GoTo destinations, named destinations, and non-navigation annotations. A link annotation near a caption is not automatically a link to that figure; resolve its actual target and retain unresolved or unsupported actions.

### 11.2 Do not manufacture source hyperlinks

Text such as “see Figure 3” is a source prose reference, not proof that the PDF contains a clickable link. If the learning interface later offers navigation based on a reconstructed relationship, represent that as a platform-derived navigation affordance with its own provenance and confidence. Never label it or archive it as a source PDF hyperlink. A missing source link does not invalidate a supported textual reference, and a source link does not by itself prove the semantic caption/figure association.

### 11.3 Preserve relationships across the student's reading sequence

A caption or reference may occur before or after the figure, in another column, in a worked-example statement, or on a different page. Preserve the owning text reading sequence and page context; do not reorder paragraphs or move captions beside figures to make the layout appear simpler. Where a cross-page target is involved, retain the source reference and target evidence and defer continuity adjudication to PD-19 rather than inventing a local association.

For student presentation, a supported caption remains associated with its figure without losing its original source position. The interface may expose a relationship/navigation aid, but the source-order projection and original text remain recoverable. An unresolved caption/reference remains visible in context and must not be silently omitted.

### 11.4 Do not overstate text extraction coverage

The listed text APIs expose different projections. Raw character/span observations, word extraction, text blocks, text trace, links, and annotations are not interchangeable. Preserve the original observation from its owning text capture and record the derivation used for role matching. If a caption is split, outlined as vector paths, image-rendered, or absent from extractable text, do not synthesize its Unicode text from a nearby visual guess. Retain the visual evidence and mark text content/role unavailable or unresolved; any OCR-derived text would be a separate derived observation with explicit provenance.

### 11.5 Additional qualification cases

Add tests for URI links, internal page destinations, named destinations, annotations whose rectangles overlap but whose targets differ, text references without links, links without clear captions, reused figure numbers, multi-column captions, cross-page references, and source numbering errors. Verify that original text and link targets survive persistence/reload and that platform-generated navigation is distinguishable from source-provided navigation.

## 12. Change history

- **2026-12-06:** Adversarial review separated source PDF links from text-derived/platform navigation, clarified link/annotation target preservation, strengthened cross-page and reading-sequence handling, and prevented unsupported OCR/text reconstruction from being represented as source text.
