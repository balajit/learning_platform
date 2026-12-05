# Hierarchical Canonical Document Architecture (HCDM) v1

**Status:** Reference architecture and isolated scaffold; not the approved production type model  
**Repository baseline inspected:** `feat/pdf-extraction-integrity-post-implementation`  
**Inspected HEAD:** `25afaaf08c7d7101c750af591b6b045ae55ba023`  
**Scope:** Architectural reference for a format-neutral canonical contract and format-specific adapters  
**Production changes authorized:** No

## 1. Executive architecture decision

> The canonical document and the pipeline are generic but the adapters are going to be specific.

This is the governing architectural rule.

A generic canonical model describes document meaning and structural containment without importing assumptions from PDF, DOCX, or HTML. A generic pipeline coordinates capture, interpretation, validation, reconciliation, and result packaging. Each adapter owns source-format APIs, native object identity, layout/DOM semantics, format-specific reconstruction, and fidelity diagnostics.

The adapter boundary is not a thin file loader. It is a substantial anti-corruption layer between a source format and the canonical model.

## 1A. Relationship to the current Learning Platform production model

This document describes the isolated HCDM scaffold and its generic architectural concepts. It is not authorization to introduce a second production canonical tree, and its illustrative types (for example, CanonicalNode, SourceEvidence, EvidenceBundle, and Transformation) are not automatically the target production types.

The current owner-approved direction, recorded in the source-traced assessment at docs/chatgpt/designs/hcdm-learning-platform-assessment/, is to evolve the existing production types first:

- CanonicalDocument, DocumentNode, DocumentMetadata, and the existing discriminated ContentBlock variants remain the authoritative canonical model.
- DocumentExtraction, PageExtraction, SourceReference, typed Raw* evidence, ExtractionArchive, ExtractionBinding, completeness reports, and source-flow validation are existing evidence foundations to preserve and strengthen.
- Immutable DocumentExtraction/PageExtraction evidence remains distinct from mutable derived PageLayout.
- The existing PDF specialist pipeline remains authoritative: capture, segment, detect, resolve, table evidence/topology/ownership, verify, emit, structure, and completeness.
- The HCDM scaffold is a reference for adapter boundaries, generic orchestration concepts, typed relationships, and reconciliation principles. Each proposed concept must be mapped to an existing production contract before a new type is considered.

The approved next deliverable is a formal Canonical Document Contract, followed by adversarial design review. That contract will resolve root/hierarchy semantics, content vocabulary, relationship classes, typed provenance, serialization, and certification. A synthetic document root is the leading recommendation because current PDF emission commonly produces multiple parentless nodes and the tree API exposes only the first; it remains provisional pending producer, snapshot, and API compatibility analysis.

The conceptual production shape is based on CanonicalDocument/DocumentNode and existing ContentBlock types: metadata; document-root semantics; sections, headings, text runs, paragraphs, equations, inline references, lists/list items, tables/rows/cells, figures/images/captions, and additional sections/pages; plus distinct semantic, spatial, reading-order, and source-provenance contracts. This is not a claim that every named concept already has a dedicated production class.

Learning intelligence and knowledge management are explicitly deferred. The old DocumentLoop learning-stage chain and its resume/checkpoint model are not target architecture.

## 2. Why this architecture is required

The current PDF implementation already has a mature and specialized pipeline:
`capture -> segment -> detect -> resolve -> verify -> emit`, supported by immutable extraction evidence, stable source references, table topology/ownership, OCR outcomes, resource controls, archives, and completeness certification.

The current source model distinguishes immutable `DocumentExtraction` / `PageExtraction` evidence from mutable `PageLayout` and canonical output. This is a sound separation and must be retained.

A generic rewrite of the PDF detector or table resolver would discard accumulated source-specific knowledge. Instead, HCDM introduces a common destination model and pipeline while allowing each adapter to use the best native strategy.

## 3. Layered architecture

```text
                 FORMAT-SPECIFIC SOURCES
             PDF        DOCX        HTML       ...
              |           |           |
        +-----v-----------v-----------v-----+
        |       FORMAT ADAPTERS             |
        | capture | native evidence |       |
        | interpretation | source mapping  |
        | PDF: PyMuPDF + existing specialists|
        | DOCX: OOXML / python-docx         |
        | HTML: DOM / parser                |
        +----------------+------------------+
                         |
                  EvidenceBundle
            immutable, source-native, typed
                         |
        +----------------v------------------+
        |       GENERIC PIPELINE            |
        | admission/config identity         |
        | stage orchestration               |
        | validation and diagnostics        |
        | source disposition reconciliation |
        | archive/result lifecycle          |
        +----------------+------------------+
                         |
        +----------------v------------------+
        |   HIERARCHICAL CANONICAL MODEL    |
        | recursive containment tree        |
        | independent relationships         |
        | reading order / spatial metadata  |
        | provenance on every node/span     |
        +----------------+------------------+
                         |
             canonical consumers/exporters
```

### 3.1 Generic core owns

- Canonical node kinds and recursive containment.
- Canonical metadata and document identity.
- Format-neutral evidence envelope and evidence status vocabulary.
- Transformations and provenance references.
- Relationships independent of containment.
- Adapter/pipeline protocols.
- Generic orchestration and stage lifecycle.
- Structural validation and referential integrity.
- Exactly-once source-to-canonical disposition validation.
- Effective configuration identity and terminal result semantics.

### 3.2 Adapter owns

- Opening and safely closing source documents.
- Format/library version capture.
- Native object traversal and stable native locators.
- Native evidence serialization/retention.
- Format-specific hierarchy extraction and interpretation.
- Format-specific layout, reading-order, and structural inference.
- Mapping source evidence to canonical nodes.
- Native feature support/unsupported/unavailable/failure declarations.
- Provider-specific limits and known materialization boundaries.
- Adapter diagnostics and fidelity qualification.

### 3.3 Explicitly forbidden leakage

The generic core must not import or refer to:
`fitz`, `Page`, `TextPage`, `rawdict`, PDF object numbers, OOXML run IDs, DOM node classes,
HTML tag parser internals, or provider-specific geometry classes.

Adapters may expose normalized values and opaque native payloads. Canonical nodes must not store live provider objects.

## 4. Canonical hierarchy (scaffold reference; production root contract pending)

The scaffold's recursive DocumentRoot example is illustrative, not a finalized production root decision or a mandate to introduce a new root type. The production CanonicalDocument/DocumentNode root and hierarchy contract is to be defined in the approved formal Canonical Document Contract. It must reconcile the current multi-root PDF emitter, permissive snapshot reconstruction, and single-root tree API projection.

```text
CanonicalDocument
└── DocumentRoot
    ├── Section*
    │   ├── Heading*
    │   │   └── TextRun*
    │   ├── Paragraph*
    │   │   ├── TextRun*
    │   │   ├── InlineReference*
    │   │   └── Equation*
    │   ├── List*
    │   │   └── ListItem*
    │   │       └── BlockContent*
    │   ├── Table*
    │   │   └── TableRow*
    │   │       └── TableCell*
    │   │           └── BlockContent*
    │   ├── Figure*
    │   │   ├── Image*
    │   │   └── Caption*
    │   └── Footnote*
    └── PageBreak*
```

`BlockContent` is a design shorthand for a recursively nestable allowed content node, not a concrete class. A table cell may contain paragraph, list, figure, or nested table content where the source supports it. A list item may contain multiple blocks and nested lists.

The model must not encode every concept as a parent-child relationship. A caption may be a sibling in source order but related to a figure by `CAPTION_OF`. Footnotes, references, continuation, annotation, and reading-order edges are also explicit relationships.

## 5. Core canonical entities (scaffold vocabulary; map to production types before adoption)

The entities below describe the isolated scaffold. They must not be copied into production as parallel equivalents without an explicit gap analysis against existing CanonicalDocument, DocumentNode, DocumentMetadata, ContentBlock, and extraction evidence types.

### CanonicalDocument
- schema version
- document key and extraction ID
- source format (adapter identifier)
- normalized metadata
- root node
- relationship collection
- evidence manifest reference
- effective configuration digest
- validation and certification summary

### CanonicalNode
- stable node ID
- semantic node kind
- ordered children
- optional text payload
- typed attributes
- source evidence IDs
- transformation IDs
- optional spatial/page annotations
- interpretation confidence and diagnostics where applicable

### CanonicalRelationship
- source and target node IDs
- relationship kind
- supporting evidence IDs
- optional confidence and attributes

### SourceEvidence
- stable evidence ID
- source locator and adapter-defined native identity
- evidence kind
- observed/absent/unsupported/unavailable/failed status
- raw text or typed payload
- optional parent evidence ID
- immutable extraction/config identity

### Transformation
- transformation ID and algorithm/version
- input evidence IDs
- output canonical node IDs
- parameter digest
- confidence/diagnostics

## 6. Source identity and evidence ownership

Every source atom in the authoritative inventory must have exactly one terminal disposition. The canonical tree may represent several source atoms in one node or one source atom in several nodes only through explicit, validated mapping edges. Duplicate ownership is not solved by a dictionary overwrite or `setdefault`.

Disposition states:
- `represented`: concrete canonical target(s) exist;
- `excluded`: a named versioned policy and supporting evidence exist;
- `unsupported`: source capability is outside declared adapter support;
- `unresolved`: ambiguity or incomplete interpretation remains;
- `extraction_failure`: capture failed.

A missing disposition, duplicate disposition, foreign source ID, foreign canonical target, or identity drift blocks certification. No synthetic ordinary-flow fallback is allowed.

The existing table source ownership contract is authoritative input to the PDF adapter:
- stable line identity before segmentation;
- no occupancy-only row deletion;
- geometry alone is not ownership;
- repeated text is not identity;
- ambiguous rows remain unresolved/ordinary flow;
- no legacy geometry-only inferred-grid fallback;
- `pre_row` remains only a formation-qualified coordinate bridge, not a general two-tier-header capability.

## 7. Generic pipeline contract

Recommended stage lifecycle:

1. `admit`: validate source handle, declared size/limits, create extraction ID.
2. `capture`: adapter captures immutable native evidence exactly once.
3. `inventory`: adapter declares expected facets and authoritative source atoms.
4. `interpret`: adapter builds canonical tree and relationships.
5. `validate`: generic tree, relationship, identity, and schema checks.
6. `reconcile`: exactly-once evidence disposition validation.
7. `archive`: persist evidence/config/transformation/canonical references.
8. `finalize`: terminal extraction, projection, and certification statuses.

Extraction completion, projection validity, and certification are distinct statuses. A document can be fully captured but not certifiable. Zero canonical nodes is a valid terminal result only when evidence is durably retained and a typed reason is recorded.

## 8. Adapter-specific architecture

### PDF / PyMuPDF

The PDF adapter owns provider capture and native geometry. It must bridge the current `DocumentExtraction` / `PageExtraction` and stable `SourceReference` evidence without duplicating capture.

Preserve the current specialized pipeline:
- capture immutable native evidence;
- segment page layout;
- detect content and candidate regions;
- resolve ambiguous layout;
- verify topology and ownership;
- emit canonical projection.

The initial HCDM PDF adapter should be a facade/bridge around these specialists, not a replacement implementation. Keep native PDF processing OCR-free. OCR remains deferred and independently gated. Preserve the owner-approved PyMuPDF materialization exception and non-destructive spatial partitioning.

### DOCX

DOCX has logical structure unavailable or unreliable in PDF: paragraphs, styles, numbering, sections, tables, merged cells, nested tables, headers/footers, footnotes/endnotes, relationships, hyperlinks, drawing anchors, and runs. Preserve OOXML part and element identity. Do not flatten paragraphs/runs or tables to plain text.

### HTML

HTML adapter owns DOM traversal, semantic elements, accessibility/ARIA interpretation where supported, table semantics, lists, headings, links, figures/captions, footnotes, and DOM order. Keep source DOM path/element identity and distinguish DOM order from visual order when CSS layout is not evaluated.

## 9. Table representation and semantics

Canonical table hierarchy is neutral:
`Table -> TableRow -> TableCell -> recursive block children`.

Do not force PDF lattice/matrixed classifications into generic model attributes as universal truth. Adapter may attach `table_origin`, detection method, topology, and evidence as typed provenance/attributes. Header roles are optional semantic annotations and must be evidence-backed. Sparse first rows are not automatically titles; first rows are not automatically headers. Merged cells and spans require explicit row/column span semantics and source mapping.

Nested tables, cross-page tables, shaded/no-stroke tables, and scanned-image-only tables remain outside the qualified PDF success scope unless new source-backed fixtures and gates authorize them.

## 10. Resource limits and lifecycle

Each adapter declares limit scope, unit, admission boundary, and enforcement behavior. Distinguish pre-allocation admission from post-materialization detection. For PyMuPDF, some objects are materialized within provider calls before application limits can intervene; this is an accepted owner-approved platform exception, not a claim of hard pre-allocation protection.

Over-budget drawings should trigger bounded spatial partitioning, not content loss. Derived-table content-size limits must not reject or truncate derived content. Resource refusals must be explicit evidence outcomes.

Archive creation and terminal extraction status must not depend on successful canonical node creation. Capture failure of document-level facets must remain visible; page-only fallback cannot imply successful document-level capture.

## 11. Gate plan for Luna

Implement in order; each gate produces code, tests, evidence, and a concise completion report.

- Gate 0: generic contracts, recursive model, relationship model, reconciliation.
- Gate 1: DOCX and HTML adapter vertical slices; preserve logical hierarchy and native identities.
- Gate 2: PDF adapter facade over current PyMuPDF capture and specialist pipeline; native-only.
- Gate 3: table semantics and structural ambiguity; no unqualified success expansion.
- Gate 4: archive/reconciliation/certification end-to-end mutations and failure injection.
- Gate 5: corpus parity, performance/resource qualification, migration proposal only.

A gate does not authorize the next gate automatically. Luna must stop on unmet acceptance criteria and report exact blockers.

## 12. Acceptance criteria

- Core imports no format-specific dependency.
- At least two adapters produce the same canonical contract without format-specific fields in core.
- Arbitrarily nested canonical nodes validate.
- Relationships validate independently of containment.
- All source atoms receive exactly one terminal disposition.
- Missing/duplicate/foreign IDs and invalid targets fail closed.
- Unknown, absent, unsupported, unavailable, and failed are distinct.
- Effective adapter/provider/config versions are reproducible.
- Archive reload preserves evidence and mapping identities.
- Existing PDF output and qualification remain unchanged until approved migration.
- No unsupported table/OCR/resource capability is silently promoted to success.

## 13. Open decisions for owner/Luna review

The following scaffold decisions are inputs to, not substitutes for, the formal production Canonical Document Contract. The production contract is governed by the existing-type-first direction in §1A.

1. Final canonical node vocabulary and typed attribute schemas.
2. Whether canonical text should be a node or a leaf payload (scaffold uses `TEXT_RUN`).
3. Stable cross-run document identity policy versus extraction-specific evidence identity.
4. Whether page is a canonical structural node or spatial annotation (scaffold treats page as adapter-neutral section metadata).
5. Evidence atom granularity per adapter and parent/child aggregation rules.
6. Archive serialization format and schema evolution policy.
7. Which DOCX/HTML capabilities form the initial qualified subset.
8. Integration boundary with existing `Block`, `Book`, and learning-unit consumers.

These decisions must be resolved with explicit examples and tests, not guessed in implementation.
