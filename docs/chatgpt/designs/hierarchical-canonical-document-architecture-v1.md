# Hierarchical Canonical Document Architecture (HCDM) v1

**Status:** Proposed architecture; isolated sample scaffold only  
**Repository baseline:** branch `feat/pdf-extraction-integrity-post-implementation`, inspected HEAD `25afaaf08c7d7101c750af591b6b045ae55ba023`  
**Production migration authorized:** No

## 1. Governing decision

> The canonical document and the pipeline are generic but the adapters are going to be specific.

The generic core defines document semantics, recursive containment, provenance, evidence reconciliation, validation, orchestration, and terminal outcomes. Each format adapter owns source APIs, native identity, native evidence capture, layout/structure interpretation, reconstruction, unsupported facets, and provider-specific diagnostics. The adapter is a substantial anti-corruption layer, not a file-loader wrapper.

## 2. Preserve the existing PDF implementation

The current PDF package already separates immutable `DocumentExtraction`/`PageExtraction` evidence from mutable `PageLayout`, and uses the staged flow `capture -> segment -> detect -> resolve -> verify -> emit`. It includes stable `SourceReference` identity, table topology/ownership, completeness, archive, resource controls, and OCR-related contracts.

Do not replace or duplicate this pipeline. The HCDM PDF adapter must initially bridge to existing capture and specialists, preserving evidence and outcomes. A second independent PyMuPDF pass is prohibited. Native PDF processing remains OCR-free; OCR is a separately gated capability. Preserve the accepted provider materialization limitation and non-destructive spatial partitioning.

## 3. Layered architecture

```text
PDF / DOCX / HTML / other source formats
                 |
       FORMAT-SPECIFIC ADAPTERS
  native capture | stable identity | interpretation
                 |
       immutable EvidenceBundle
                 |
          GENERIC PIPELINE
 admission/config | orchestration | validation
 reconciliation | diagnostics | result lifecycle
                 |
     HIERARCHICAL CANONICAL MODEL
 recursive tree | independent relationships
 provenance | normalized metadata
                 |
       consumers / exporters
```

### Generic core responsibilities

- Format-neutral recursive canonical nodes and document metadata.
- Evidence envelope, status vocabulary, transformation/provenance records.
- Semantic relationships independent of containment.
- Adapter contracts, orchestration, stage lifecycle, validation.
- Exactly-once source-evidence disposition and referential integrity.
- Effective configuration identity and terminal result semantics.

### Adapter responsibilities

- Open/close source safely; record provider/library version.
- Native traversal, stable native locators, evidence serialization.
- Format-specific hierarchy, layout, reading order, and reconstruction.
- Source-evidence-to-canonical mapping and diagnostics.
- Explicit supported, unsupported, unavailable, absent, and failed facets.
- Provider-specific limits and fidelity qualification.

### Forbidden core dependencies

No imports or semantic dependencies on `fitz`, PyMuPDF Page/TextPage/rawdict, PDF object IDs, OOXML run/cell classes, DOM parser nodes, HTML tags, or provider geometry classes. No live provider objects in canonical nodes. Adapter payloads must be serializable snapshots or opaque references governed by an explicit retention contract.

## 4. Hierarchical canonical model

The model is recursive, not fixed-depth:

```text
CanonicalDocument
└── DocumentRoot
    ├── Section*
    │   ├── Heading* -> TextRun*
    │   ├── Paragraph* -> TextRun* / InlineReference* / Equation*
    │   ├── List* -> ListItem* -> BlockContent*
    │   ├── Table* -> TableRow* -> TableCell* -> BlockContent*
    │   ├── Figure* -> Image* / Caption*
    │   └── Footnote*
    └── PageBreak*
```

`BlockContent` is a design shorthand for recursively nestable allowed content, not a fixed class. Cells may contain paragraphs, lists, figures, or nested tables when the source supports them. List items may contain multiple blocks and nested lists.

Containment is not semantic association. Captions, footnotes, references, continuation, annotations, and reading-order edges are represented as explicit relationships with evidence, not forced into parent-child structure.

## 5. Identity, provenance, and evidence

Every canonical node has a stable ID, semantic kind, ordered children, typed attributes, evidence references, and transformation references. Every source evidence atom has an adapter-defined stable locator tied to immutable source identity and extraction configuration. Identity must not be derived from text content, visual similarity, or array position unless the adapter proves those are stable native identities.

Evidence statuses distinguish observed, observed-absent, unsupported, unavailable, and failed. Unknown is not absent; empty is not success. Preserve raw native evidence separately from normalized/interpreted structures. Transformations identify operation/version, inputs, outputs, parameter digest, confidence, and diagnostics.

## 6. Exactly-once reconciliation

Every authoritative source atom must receive exactly one terminal disposition:

- `represented`: one or more valid canonical targets.
- `excluded`: explicit named policy and rationale.
- `unsupported`: source facet not supported by this adapter/version.
- `unresolved`: evidence exists but ownership/interpretation is ambiguous.
- `extraction_failure`: capture or decode failed with durable diagnostic.

Missing, duplicate, or foreign evidence assignments block certification. A represented disposition without a canonical target is invalid. An excluded disposition without policy identity is invalid. Unsupported, unresolved, and extraction_failure remain non-certifying unless a separately versioned policy explicitly says otherwise. Zero canonical nodes may be a valid terminal outcome, but only with durable evidence, facet outcomes, and explicit reason.

## 7. Structural ambiguity and tables

Canonical table containment is `Table -> TableRow -> TableCell -> recursive block content`; native table evidence remains adapter-owned.

Preserve these constraints from the existing PDF review:
- Never delete rows from occupancy-only heuristics.
- Never infer title/header/data roles from row index, page position, sparsity, or appearance alone.
- Every source line/cell requires stable identity.
- Geometry is not proof of ownership.
- Repeated text is not a deduplication key.
- Ambiguous ownership remains unresolved; do not fabricate ordinary-flow placement.
- `pre_row` is not a generic two-tier-header rule; retain only narrowly formation-qualified mapping backed by explicit matrixed-formation evidence.
- Nested, cross-page, shaded, no-stroke, and scanned-image-only table cases require independent fixtures and qualification.

## 8. Pipeline contract

Generic stages: admission and source identity; adapter capture; evidence inventory validation; adapter interpretation; canonical structural validation; relationship validation; evidence reconciliation; result packaging and terminal completeness. The core owns stage ordering and lifecycle, not source-format interpretation. Stage failures must be explicit and retained. Adapter exceptions must not be converted into empty-success documents.

## 9. Versioning and determinism

Record schema version, adapter ID/version, provider version, configuration digest, source digest, and extraction ID. Stable evidence IDs and canonical serialization must be deterministic for pinned source/config/provider inputs. Random UUIDs may be provisional in the sample only; production IDs need deterministic or persisted identity semantics. Canonical serialization must define ordering, float normalization, null handling, and metadata treatment before certification.

## 10. Security and resource boundaries

Adapters enforce source size, page/node count, recursion depth, decompression, time, memory, and external-resource limits at actual admission boundaries. Avoid unbounded archive/member expansion and unsafe external entity/network resolution. Never persist credentials, signed URLs, or customer/operator identifiers in fixtures or repository artifacts. Keep source content and diagnostic redaction policies explicit.

## 11. Gate plan

0. Generic contracts, identity, deterministic serialization, tree/relationship validation, evidence reconciliation.
1. HTML and DOCX structural adapters with native identity and non-flattening tables/lists.
2. PDF native adapter bridge to existing capture/specialists; no second extraction pass.
3. Table topology and structural ambiguity qualification.
4. End-to-end evidence inventory, archive, canonical output, and terminal completeness reconciliation.
5. Controlled coexistence/parity and owner-approved migration.

Each gate is independently reviewed, tested, and evidenced. A failed gate stops progression. No production caller migration is authorized by this design.

## 12. Scaffold limitations

The initial sample adapters are deliberately minimal demonstrations of the boundary. They do not yet preserve full HTML DOM, DOCX numbering/merged cells/headers/footnotes/drawings, or PDF tables/images/reading order. The sample PyMuPDF adapter is not integrated with the existing PDF specialists and must not be used as a replacement. Sample tests are smoke tests, not fidelity or production qualification.
