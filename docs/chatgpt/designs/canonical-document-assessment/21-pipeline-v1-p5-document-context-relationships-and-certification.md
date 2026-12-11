# 21 — Pipeline V1 P5: Document Context, Global Relationships, Reconciliation and Certification

> **Architecture decision update — 2026-12-08 (authoritative):** This design follows the two-CanonicalDocument model: direct PyMuPDF mapping produces immutable baseline A; all pipeline specialists collectively construct one specialized CanonicalDocument B. Specialists produce intermediate stage artifacts, not separate CanonicalDocuments. The mapper/builder is a dumb construction utility (setters/getters); interpretation and reconstruction belong to specialists. Structural hierarchy, reading order and spatial position are independent. A's original evidence and positions are never overwritten. B may enrich and reorganize but must remain traceable to A. Failed/uncertain transformations remain explicit. Final reconciliation is B directly against A. This decision supersedes conflicting stage-snapshot language below. Keep the model minimal; defer broader semantic/spatial frameworks until concrete specialist needs arise.


> **Decision update — 2026-12-08:** P5 is limited to document-context reconstruction needed to produce and validate CanonicalDocument. No Book projection, student navigation, application integration or downstream learning workflow is included. Recreate required logic under V1 contracts; leave existing pipeline modules untouched until V1 has passed full validation. Certification means demonstrating that captured source content is accounted for and represented in the canonical output without loss, malformed structure or corrupted data, with explicit unresolved/unavailable outcomes where proof is not possible. 

**Status:** Detailed implementation design — gated on P1–P4  
**Depends on:** Parts 15–20 and SD-18/SD-19/SD-22  
**Scope:** Document-wide preprocessing/post-processing, section hierarchy, page furniture, TOC/link resolution, cross-page continuity and final quality certification.

## 1. Objective

Use independently processed page results and qualified specialist artifacts to construct and enrich the single pipeline-produced CanonicalDocument B. P5 owns decisions that require the complete page set: recurring furniture, page roles, chapter/unit boundaries, document-wide reading order, TOC and index matching, cross-page continuation, native navigation target resolution and final source reconciliation.

## 2. Proposed target files

```text
pipeline/v1/context/
  document_feature_extractor.py
  page_role_classifier.py
  recurring_furniture_detector.py
  section_boundary_detector.py
  document_context_builder.py
pipeline/v1/relationships/
  native_outline_index.py
  native_link_index.py
  destination_resolver.py
  page_label_resolver.py
  printed_toc_candidate_matcher.py
  printed_index_candidate_matcher.py
  cross_reference_candidate_matcher.py
  cross_page_continuation_resolver.py
  relationship_validator.py
pipeline/v1/structure/
  document_section_assembler.py
  reading_order_assembler.py
  canonical_document_assembler.py
pipeline/v1/integrity/
  completeness_reconciler.py
  certification_evaluator.py
```

## 3. Document-wide context model

P5 consumes:
- immutable archive and document-level metadata;
- page summaries and page geometry;
- page-local regions and specialist results;
- page roles and candidate section starts;
- source page labels and native outline/link inventory;
- claim assessments, transformation records and source bindings.

It produces a versioned `DocumentContext` containing page-role assessments, furniture candidates, section/unit boundary candidates, global style/template clusters, page-label mapping, navigation indexes and unresolved context findings. It does not directly mutate the canonical tree.

## 4. Page furniture classification

Classify recurring page furniture using evidence across the whole document:
- normalized text signature plus geometry relative to page frame;
- font/style/size/color and alignment;
- repetition frequency and contiguous page runs;
- page role and section/chapter boundary;
- neighboring content and page-edge location;
- native page number labels and known running-title patterns.

Categories include running header, running footer, page number, watermark, publisher imprint, chapter/unit header, section heading, body content, sidebar and unknown. The category is a claim with evidence and alternatives.

**Critical exception:** repeated text is not automatically furniture. Chapter titles and unit headings may repeat in headers while also appearing as real section-start content. Preserve a source occurrence and role per page. A page furniture decision is occurrence-scoped, not a destructive global text deduplication.

Disposition outcomes distinguish:
- retained as canonical learning content;
- retained as page/document context but not ordinary learning content;
- transformed/grouped into a canonical node;
- excluded under a named profile with explicit reason;
- unresolved/unsupported.

Never delete source evidence or erase a chapter title because its wording resembles the prior running title.

## 5. Page roles and section/unit boundaries

Candidate page roles: cover/title, copyright, dedication, preface, contents, body, chapter opener, unit opener, exercise/workbook, lab/practical, appendix, glossary, references, index, blank, advertisement/insert and unknown.

A section boundary may be supported by multiple independent signals:
- explicit chapter/section numbering and heading hierarchy;
- native outline entry and destination;
- printed TOC entry;
- style discontinuity and typography;
- page role transition and whitespace/layout;
- explicit phrases ("Chapter", "Unit", "Lesson", "Module");
- continuation/heading evidence from adjacent pages.

No single feature such as large font, top-of-page location or a repeated number establishes a new unit. Preserve candidate alternatives when signals conflict. The canonical hierarchy must reflect document structure, not merely page boundaries.

## 6. TOC, index and native link resolution

Maintain three different artifacts:
1. **Native PDF outline/link inventory:** source-native actions and destinations from capture.
2. **Printed TOC/index text:** visible page content reconstructed by page specialists.
3. **Resolved canonical relationship:** an evidence-backed link between a source entry and canonical section/node/page.

Resolution sequence:
- map physical page index to page identity;
- retain printed page labels independently (Roman numerals, Arabic numbering, prefatory offsets, unnumbered pages);
- resolve native destination page and coordinates using the correct coordinate frame and view mode;
- map destination region to stable page-region identity;
- after canonical assembly, map region to canonical node;
- match printed TOC page references against page labels and candidate headings; account for offsets and section numbering;
- accept only when the match is unique or meets the declared profile's evidence rule;
- otherwise keep unresolved alternatives and do not invent a hyperlink.

Textual cross-references such as "see Figure 2" are candidate relations, not native PDF links. A matching number alone is insufficient; validate type, section scope and endpoint identity.

External URI actions are preserved as inert data. Do not fetch URLs, execute launch actions, or resolve filesystem targets during canonicalization.

## 7. Cross-page continuity

Each content family owns its continuation logic:
- text paragraphs and lists;
- tables with repeated headers and page fragments;
- figures/panels/captions;
- equations and derivations;
- footnotes/endnotes;
- sidebars, examples, proofs and exercises.

The global resolver coordinates candidates and records joins/splits. It does not apply generic adjacency rules. Preserve each page fragment, its geometry and source atoms; the composed canonical node binds all contributing fragments. A join creates a derived ID whose parent set contains every contributing fragment ID; a split creates distinct child IDs with stable discriminators. Later global transformations retain the complete page-local and document-wide lineage. A rejected join leaves separate nodes and an explicit unresolved relation.

## 8. Global reading order and hierarchy

Keep separate:
- PDF source enumeration order;
- paint/render order;
- within-page visual/reading order;
- page order;
- document logical order;
- canonical containment hierarchy;
- semantic/cross-reference relationships.

Build scoped order sequences first. A document-wide total order is emitted only when the profile and evidence justify it. Multi-column reading order must be established within regions/columns before concatenating columns; sidebars, footnotes and callouts may have separate sequences. Root ordering must be explicit and deterministic.

## 9. Final assembly and reconciliation

Document-context construction of B:
1. retain immutable baseline A, qualified specialist artifacts, page results and DocumentContext versions;
2. preserve A origin IDs for unchanged elements; for each changed, split, merged or newly composed B element, allocate a deterministic composite ID from the complete parent lineage, stage/operation version and stable output discriminator (do not expose provider xrefs as global IDs);
3. construct or update B's ordered document roots and nested hierarchy through the shared builder;
4. attach multi-page source bindings and transformation lineage;
5. project native and inferred relationships to canonical endpoints;
6. add page/region order sequences and document order only where established;
7. validate hierarchy, references and unique identity;
8. reconcile final B directly against immutable baseline A and authoritative family inventories;
9. evaluate profile-specific certification.

Certification reports capture, preservation, projection, structural validation, reconciliation and certification separately. A failure in an optional graph/notation facet must not block otherwise certified text/table capability unless the selected profile declares it mandatory.

## 10. Quality gates

- every page has a role outcome (including unknown/unassessed);
- furniture claims are occurrence-scoped and source-preserving;
- chapter/unit boundary claims have evidence and alternatives;
- TOC/index entries are not promoted to links without a resolved endpoint;
- native outline/link targets preserve action kind, page label and coordinate view;
- cross-page joins preserve every fragment's full lineage; split/join outputs have deterministic composite IDs and pass family-specific conservation/cardinality rules;
- no relation points to a missing canonical node;
- global order is not asserted from provider enumeration alone;
- canonical roots, hierarchy and sequences validate;
- every terminal accounting unit has exactly one valid disposition;
- profile certification is capability-scoped and reproducible.

## 11. Tests

Use complete books with front matter, running headers, chapter starts, printed TOCs, native outlines, Roman/Arabic page numbering, indexes, cross-references and multi-page structures. Include deliberately misleading cases: repeated running title matching chapter title; page number offset; two headings on one page; TOC text similar to multiple headings; destination rectangle in rotated page coordinates; page with no body text but a full-page diagram.

## 12. Exit criteria

P5 exits when the same baseline A, specialist artifacts and page results always yield the same document context and final B; TOC/native links resolve only when evidence permits; furniture is excluded from learning content without loss of source context; cross-page structures preserve provenance; and reconciliation/certification gates pass for the selected profile.
