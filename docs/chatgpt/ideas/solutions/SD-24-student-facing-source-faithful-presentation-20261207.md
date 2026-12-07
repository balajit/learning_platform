# SD-24 — Student-Facing, Source-Faithful Document Presentation

**Status:** Proposed solution design; documentation only  
**Date:** 2026-12-07  
**Problem definition:** PD-24 — Student-Facing Presentation Fidelity and Safe Degradation  
**Related design:** `docs/chatgpt/designs/canonical-document-contract-v1.md`  
**Scope:** The boundary between reconstructed source material and the experience in which a student reads and studies that material.  
**Production changes authorized:** No

## 1. Problem and intent

The platform exists to help a student learn from the material supplied by that student. PDF reconstruction is therefore not successful merely because a parser emits a plausible tree or extracts most of the text. The reconstructed material must remain recognizably and verifiably the student's source, and the student must be able to study it without silent omissions, invented relationships, or misleading presentation.

The canonical document contract and PD-00–PD-23 cover source observations and reconstruction concerns. The remaining design boundary is how a reconstructed document is presented to a student, how presentation transformations are constrained, and what the student sees when a region cannot be faithfully reconstructed. The canonical data model is not itself a student-facing renderer specification.

This design adds a small presentation contract. It does not propose a new extraction pipeline, a second canonical tree, a learning-content generation engine, or a general-purpose layout framework.

## 2. Governing principles

1. **The supplied source remains authoritative.** Reconstructed content is a representation of the source, not a replacement source.
2. **Faithful first, enhanced second.** The default reading experience must preserve source content, order, relationships, and materially meaningful layout. Optional study aids must not rewrite or obscure that content.
3. **No silent loss or invention.** Missing, unreadable, unsupported, or uncertain content must be visible as such. Plausible-looking substitutions are unacceptable.
4. **Presentation is not extraction.** Responsive reflow, typography, navigation, and interaction may change the display, but must not mutate canonical source facts or claim new source relationships.
5. **Trace back to the source.** A student or reviewer must be able to locate the source page and relevant region for reconstructed content and important structures.
6. **Keep it simple.** This is learning material, not a legal evidence-management product. Preserve enough provenance to explain and inspect reconstruction; do not add burdensome audit workflows or speculative metadata.

## 3. Required student-facing behavior

### 3.1 Two complementary reading modes

The presentation layer should support:

- **Faithful page view:** Show the original page appearance, or a source-derived page rendering, as the visual reference. This is the fallback for complex layouts, diagrams, handwriting, unusual typography, and any region whose structured reconstruction is incomplete.
- **Structured reading view:** Present reconstructed text and supported structures in a readable, responsive form. Preserve the source's meaningful sequence and relationships while allowing ordinary display adaptation such as font scaling and narrower-screen reflow.

These are two views of the same source material, not two independently authored versions. The platform must not imply that structured reading is more authoritative than the original page image.

A full parallel-page rendering engine is not required by this design. The first increment may use existing page rendering and canonical content capabilities, provided the source page can be shown when structured presentation is insufficient.

### 3.2 Source location and navigation

Every displayed reconstructed block or structure must retain a resolvable association to its source page and available source region. Where exact region-level mapping is not available, page-level navigation is the minimum acceptable fallback.

The student must be able to:
- move between document pages in source order;
- identify the source page for the currently presented content;
- open or return to the corresponding source page view;
- follow only links and references actually carried by the PDF or explicitly represented as source-backed relationships;
- distinguish a source link from platform navigation or a study aid.

Do not fabricate clickable references from phrases such as “see Figure 2” when the source PDF does not provide a corresponding link or an independently established relationship.

### 3.3 Preserve content and meaningful layout

Structured presentation must preserve, where supported by source evidence:
- all extracted text, symbols, and mathematical notation;
- paragraph and list continuity;
- heading hierarchy and source reading order;
- table topology, cell ownership, headers, and cell content;
- figure/image placement and the association of captions and labels;
- equation grouping, inline-versus-display distinction, and multi-line relationships;
- page breaks or other boundaries when they materially affect interpretation;
- source emphasis or typographic distinctions when they carry meaning.

Responsive reflow may change line wrapping and whitespace. It must not change wording, omit content, reorder content without an established reading-order decision, flatten tables or equations into misleading prose, or detach a figure from its source context.

### 3.4 Explicit degraded and unsupported states

When a region cannot be reconstructed with adequate support:
- retain the original source page rendering as the primary study surface for that region;
- show a concise, non-alarming indication that structured extraction is incomplete or unavailable;
- preserve any trustworthy extracted content without presenting it as a complete replacement;
- avoid empty whitespace or a generic placeholder that hides the existence of source material;
- do not fabricate alt text, labels, equations, table cells, or semantic descriptions.

The user-facing wording should be plain language (for example, “This part is shown in the original page view because it could not be reconstructed reliably”). Internal confidence scores and parser diagnostics should not be exposed as technical jargon.

## 4. Separation of source material and learning enhancements

The platform may later offer summaries, explanations, flashcards, practice questions, annotations, or other learning aids. Those are derived learning artifacts, not reconstructed source content.

For any such capability:
- keep it visually and structurally distinct from the source-derived material;
- identify it as platform-generated or user-authored, as applicable;
- do not insert generated wording into the source text stream;
- do not replace, paraphrase, correct, or silently normalize the supplied material;
- retain a clear route back to the source passage/page on which the aid is based;
- treat generation and pedagogical quality as separate concerns from PDF reconstruction fidelity.

These rules define a boundary only. This design does not authorize implementation of learning aids or require a new generic provenance framework for them.

## 5. Minimal presentation contract

The presentation layer consumes the existing CanonicalDocument and its source evidence. It should not introduce a parallel canonical representation.

For each presented content item, the renderer needs only:
- the canonical content/structure it is rendering;
- source page identity;
- source region reference when available;
- whether the item is complete, partially reconstructed, or unsupported for structured display;
- the source-view fallback target;
- source-backed relationships already established by reconstruction.

These values should be derived from existing canonical and extraction evidence wherever possible. Add a field or adapter only when an actual consumer cannot resolve a required value from current contracts. Do not duplicate source text, geometry, confidence, or provenance solely for presentation convenience.

A presentation status is not a second extraction-confidence system. It answers the narrow question: “Can this item be shown in structured reading view without misleading the student?” The extraction pipeline remains responsible for evidence and uncertainty decisions.

## 6. Presentation invariants

| ID | Invariant |
|---|---|
| SP-01 | Source content is not rewritten, silently corrected, summarized, or supplemented in the reconstructed source stream. |
| SP-02 | Every structured item has a source-page target; region-level targets are used where available. |
| SP-03 | Structured reading preserves supported content, order, containment, and relationships. |
| SP-04 | Unsupported or incomplete regions remain discoverable and can be studied in the source page view. |
| SP-05 | Reflow and display styling do not mutate canonical content or source geometry. |
| SP-06 | Source-provided links/references remain distinguishable from platform navigation and generated study aids. |
| SP-07 | Optional learning enhancements are separate artifacts and never masquerade as source content. |
| SP-08 | The source page view remains available as the visual reference when structured reconstruction is ambiguous or incomplete. |

## 7. Required behavioral qualification

Qualification must use representative PDFs and independently reviewed expected outcomes. A component rendering successfully or a page containing the expected number of blocks is not sufficient.

At minimum, include:

1. **Ordinary prose:** Compare structured reading with the source for exact wording, paragraph continuity, headings, page order, and source navigation.
2. **Multi-column pages:** Verify the established reading sequence and ensure reflow does not interleave columns incorrectly.
3. **Mathematics:** Verify inline and display equations, scripts, fractions, multi-line alignment, and fallback when the structure is uncertain.
4. **Tables:** Verify cell content and topology, merged cells, headers, and mixed prose/math content; ensure narrow-screen presentation does not imply a false cell relationship.
5. **Figures and diagrams:** Verify that the visual source is available, captions and labels remain associated only where supported, and no unsupported semantic description is invented.
6. **Scanned or image-only pages:** Verify that the page remains readable in source view when text reconstruction is unavailable.
7. **Cross-page content:** Verify navigation for continued paragraphs, tables, figures, and equations without inventing continuity.
8. **Degraded extraction:** Deliberately remove or make an extraction result unavailable and assert that the source content remains discoverable and the interface does not claim completeness.
9. **Learning-artifact separation:** If a learning aid is later in scope, assert that generated content is visibly distinct and links back to its source; do not gate the PDF reconstruction increment on unapproved learning-aid functionality.

For each fixture, retain the PDF, page/region references, independently established expected content and relationships, comparison evidence, exact test command, actual result, and known limitations. This is an EC-08/EC-09 qualification concern under the canonical contract, not a replacement for those requirements.

## 8. Delivery classification

| Capability | Classification | Treatment |
|---|---|---|
| Source-page fallback for incomplete/unsupported structured content | **Required now** | A student must not lose access to supplied material because reconstruction is incomplete. |
| Page-level source navigation for structured content | **Required now** | Minimum trace-back needed to inspect the source. |
| Preserve canonical content/order/relationships during structured presentation | **Required now** | Required to make reconstructed material useful and trustworthy. |
| Region-level source navigation | **Required now where existing evidence supports it** | Reuse captured geometry; do not invent regions. |
| Responsive reflow that preserves meaning | **Required now for structured reading** | Presentation adaptation only; source facts remain unchanged. |
| Separate visual treatment for future study aids | **Extensibility seam** | Keep derived learning artifacts outside the source stream; implement when such artifacts are authorized. |
| Rich synchronized highlighting, annotation layers, collaborative notes, multi-format export | **Deferred** | Revisit only when a concrete student workflow requires it. |
| A universal renderer/layout engine or second canonical model | **Rejected complexity** | Existing canonical content plus a thin presentation adapter is sufficient. |

## 9. Boundaries and non-goals

This design does not:
- authorize changes to production code, APIs, persistence, or the canonical schema;
- define a new extraction algorithm or confidence calibration method;
- require pixel-identical structured reading layout on every device;
- require all PDF content to be semantically reconstructed;
- authorize generated explanations, summaries, or assessment content;
- turn the learning platform into a document-authoring or legal-document review system;
- require speculative annotation, collaboration, or accessibility metadata beyond what is needed for the demonstrated presentation cases.

Accessibility remains an important quality attribute of the student interface, but specific assistive-technology requirements should be defined with concrete product acceptance criteria rather than by inventing source semantics during PDF extraction.

## 10. Acceptance decision

SD-24 is satisfied when the approved implementation increment can present supported source content in structured reading view, preserve a route to the original page, and visibly fall back to the source when structured reconstruction would mislead or omit the student. Qualification must demonstrate these behaviors on representative PDFs under the canonical contract's EC-08/EC-09 requirements.

**This document is a solution design only. It does not authorize implementation.**
