# Part 02 — Verified Layout to Canonical Document and Evidence Reconciliation

## 1. Stage responsibility

This stage converts verified PageLayout output into the existing canonical content vocabulary, constructs a CanonicalDocument, binds it to immutable extraction evidence, and evaluates source completeness. The canonical document is the stable, format-independent source-content contract. BookAssembler is an in-scope consumer; current LearningUnit construction is recorded only as a compatibility fact and is not part of the target HCDM design.

The architectural responsibility split is:

| Existing module / contract | Responsibility to preserve |
|---|---|
| extraction/models.py | Immutable source evidence and stable source references |
| PDF layout models | Existing PDF layout hierarchy and mutable interpretation model |
| segment.py | PDF spatial segmentation |
| detect.py / resolve.py | Classification and structural reconstruction |
| table_contracts.py / table_topology.py | Table evidence, topology and ownership |
| verify.py | Structural verification against source evidence |
| emit.py | Canonical output projection from verified layout |
| structure.py | Canonical document construction and downstream document integration |
| completeness.py | Source accounting, evidence reconciliation and certification |

This is a responsibility map, not a proposal to duplicate or rename these modules. The format-neutral adapter boundary must wrap and reuse the PDF specialists.

Primary sources: pipeline/document/emit.py; pipeline/document/structure.py; pipeline/document/completeness.py; pipeline/document/table_contracts.py; models/document.py; infrastructure/persistence/repositories/document.py.

## 2. Actual transformation path

### 2.1 EMIT

emit_nodes(layout) translates verified layout blocks into dictionaries conforming to the existing DocumentNode/ContentBlock contract. It emits specialized content including figures, tables, paragraphs, headings, lists, equations, and lined-field groups. It carries block grouping metadata used by downstream presentation consumers.

The emitter deliberately does not invent table grids when a provider grid is absent. A non-grid legacy art table is preserved as figure/paragraph material rather than silently promoted to a structured table.

layouts_to_nodes() processes layouts in page order and concatenates emitted node dictionaries.

### 2.2 Validation and LearningUnit construction

build_pages_and_units() validates each dictionary as DocumentNode. Invalid entries are recorded in validation_failures and are not passed downstream. Valid nodes are grouped by page into PageContext instances. LearningUnitBuilder.build_pages() then constructs LearningUnits from the same page-grouped nodes.

This is a significant seam: canonical node validation, page grouping, and LearningUnit building happen before the CanonicalDocument object is assembled.

### 2.3 Evidence archive and completeness

_archive_binding() reads persisted page envelopes, validates PageExtraction payloads, and constructs ExtractionPageBinding summaries. It calls capture_document() for document-level facets while using the already persisted page evidence; it does not need to recapture every page's text.

It builds an ExtractionArchive with:
- source SHA-256 and byte size;
- source filename;
- effective extraction configuration;
- normalization and pipeline versions;
- provider/engine information;
- document-level and page-level evidence;
- archive manifest and asset references.

The archive is persisted beside the source under an archive-ID-derived path. The ExtractionBinding points to its manifest/archive IDs and summarizes source digest, schema version, page count, page geometry, extraction status, and completeness.

_production_document_flow() maps terminal text-run source atoms to emitted canonical node references. verify_completeness() evaluates extraction evidence, archive inventory, canonical projection, native census, asset integrity, OCR coverage, provenance coverage, node validation failures, and source-atom flow. The result is attached to ExtractionBinding as a completeness report and certification summary.

## 3. Existing canonical model

### 3.1 DocumentNode and ContentBlock

DocumentNode is an existing recursive node with:
- UUID identity;
- parent_id and ordered children;
- a discriminated ContentBlock payload;
- page, sequence and column number;
- SourceLocation;
- BoundingBox;
- optional BlockStyle;
- heading level and metadata.

The ContentBlock union already supports Paragraph, TextItem, Heading, ListBlock, FormAreaBlock, TableBlock, LinedFieldGroupBlock, Figure, Equation, CodeBlock, Exercise, Question, Definition, Note, Callout, Reference, MetadataBlock, PageBreak, PageHeader, PageFooter, TableOfContents, and Link.

Supporting models include TextRun, StyledText, PositionedLine, FontInfo, InlineStyle, BlockStyle, CellStyle, TableRow, CanTableCell, AnswerOption, QuestionOption, FillInBlank, QuestionStatement, TableOfContentsEntry, and the other typed content payloads.

This is materially richer than the HCDM scaffold's generic NodeKind plus attributes dictionary. Do not replace this vocabulary with the scaffold vocabulary.

### 3.2 CanonicalDocument and DocumentMetadata

CanonicalDocument holds source, title, DocumentMetadata, a flat pre-order nodes list, and node_map. Its rebuild_index() supports both nested trees and flat lists linked by parent_id.

DocumentMetadata holds source metadata and an optional ExtractionBinding. ExtractionBinding is the canonical pointer to the immutable extraction archive and completeness result.

CanonicalDocument is therefore already the natural type to evolve into the HCDM canonical document. It should remain the one authoritative canonical representation.

## 4. Confirmed design weaknesses

1. **Dual hierarchy representation.** DocumentNode carries both parent_id and children; CanonicalDocument also carries a flat nodes list and node_map. This creates multiple representations of containment and reading order. Define one authoritative mutation/serialization invariant and derive the others.
2. **Index reconstruction is permissive.** rebuild_index() builds node_map with dictionary comprehensions and retains orphan nodes at the end. It does not itself fail closed on duplicate IDs, missing parents, or cycles. BookAssembler has later duplicate-occurrence checks, but those checks are too late to be the canonical model's primary invariant.
3. **SourceLocation is not the extraction SourceReference.** SourceLocation records file/page/offset/length/element_ref/metadata; SourceReference records extraction-specific native identity. The mapping is currently bridged through emitted metadata and flow logic. Give the canonical node a typed, validated source-evidence association rather than relying on loosely named metadata keys.
4. **Canonical geometry is weaker than captured geometry.** Document BoundingBox documents point units and top-left origin, but does not carry the explicit coordinate-system object used by PageGeometry. A canonical projection should not lose coordinate-basis identity when geometry matters downstream.
5. **Transformation provenance is not first-class on DocumentNode.** Provenance is carried by emitted metadata and extraction flow, while the extraction types have transformation records. Define a typed reference from canonical nodes to source evidence and transformations.
6. **Document root semantics are implicit.** CanonicalDocument has a list of nodes and no explicit root field. DocumentNode can be recursive, but the contract permits multiple parentless nodes. Decide whether the document is an implicit root over top-level nodes or whether a single root invariant is required.
7. **Document-level metadata has overlapping title/source fields.** CanonicalDocument.title and DocumentMetadata.title can diverge. Define canonical ownership and projection rules.
8. **Node identity across reprocessing needs explicit semantics.** Emitted IDs are deterministic for seeded layout positions, while source evidence IDs are extraction-specific. LearningUnit lineage currently uses source-node anchors. The target must define when canonical node IDs are stable and when a new node version/identity is expected.

These are refactoring/invariant gaps in existing types. They do not justify creating a second CanonicalNode class.

## 5. Existing evidence/reconciliation capabilities

The current pipeline has several distinct but related contracts:
- PageExtraction and DocumentExtraction capture native evidence.
- ExtractionArchive and ExtractionManifest persist evidence/configuration/assets.
- SourceReference provides native source identity.
- TextTransformation and TransformationRecord capture text transformations.
- Text-run inventory and FlowAssignment/FlowRepresentation validate terminal text atom disposition.
- CompletenessReport evaluates archive, native census, canonical projection, assets, OCR and provenance.
- ExtractionBinding attaches the archive and completeness summary to CanonicalDocument.
- BookSourceDisposition later accounts for every canonical node in the Book projection.

The distinction between source-atom disposition and canonical-node disposition is important. They are different stages and should not be collapsed into one status field.

## 6. HCDM alignment

| HCDM concept | Existing production counterpart | Recommendation |
|---|---|---|
| CanonicalDocument / CanonicalNode | CanonicalDocument / DocumentNode / ContentBlock | Evolve existing types; no parallel tree |
| CanonicalMetadata | DocumentMetadata | Extend with format/provider/schema/config provenance where needed |
| SourceEvidence / SourceLocator | DocumentExtraction, PageExtraction, SourceReference, Raw* | Reuse; add adapter-neutral boundary only if needed for other formats |
| Transformation | TextTransformation, TransformationRecord | Consolidate semantics; avoid duplicate class |
| CanonicalRelationship | Link, Reference, caption IDs, specialized association annotations, ConceptRelationship, graph edges | Audit relationship semantics; generic type only if concrete cross-format relationships cannot be represented cleanly |
| EvidenceDisposition | FlowAssignment/FlowRepresentation, BookSourceDisposition | Reconcile stage-specific ownership; do not conflate inventories |

The HCDM scaffold's generic attributes dictionary is not a target for the existing canonical model. The current discriminated union is preferable for production type safety.

## 7. Recommended treatment

- Retain CanonicalDocument, DocumentNode, DocumentMetadata, ExtractionBinding, SourceLocation, BoundingBox, and all useful ContentBlock variants.
- Refactor CanonicalDocument hierarchy/index invariants before widening format support.
- Add typed evidence and transformation references to existing DocumentNode/DocumentMetadata contracts where the current metadata bridge is inadequate.
- Preserve source geometry and coordinate systems.
- Define explicit canonical node identity rules against extraction-specific SourceReference identities.
- Keep extraction completeness and canonical projection validity as separate outcomes.
- Preserve the archive and native census as independent evidence sources.
- Do not adopt the HCDM scaffold's simplistic PDF rawdict interpretation. It does not reuse the existing table, figure, math, layout, repair, and verification specialists.

## 8. Acceptance criteria

- Duplicate node IDs, orphan parents, cycles, inconsistent parent/children references, and duplicate object occurrences are rejected before downstream use.
- Canonical serialization and reload preserve hierarchy, order, payloads, source evidence links, transformation links, and coordinate systems.
- Every source atom in the declared inventory has an explicit disposition; no missing/foreign/duplicate assignment can certify.
- Unsupported/unavailable/absent/failed remain distinct.
- Archive creation and terminal extraction outcome remain available even if canonical node creation fails.
- Completeness report remains reproducible from pinned evidence and configuration.


## 9. Consumer visibility correction

The CanonicalDocument object is not returned wholesale as an API payload, but it is not wholly private. GET /documents/{doc_id}/tree exposes a reduced tree projection through DocumentTreeResponse and DocumentTreeNodeResponse (node ID, content type, page, level, limited text/image fields and children). DocumentRepository.find_document() resolves the currently published snapshot before the route builds that projection.

The route currently chooses document.nodes[0] as its only root. The PDF emitter's common node factories explicitly set parent_id=None and children=[]. The emitted document is therefore commonly a list of top-level nodes. Unless those nodes are nested before the route, the response tree contains only the first node. Part 07 records this as a confirmed consumer-contract mismatch requiring an explicit root/multi-root design. It is not being fixed in this documentation-only work.

## 10. Canonical Document Contract — approved next design deliverable

The owner approved producing a formal Canonical Document Contract before implementation. The contract will build on the existing production evidence and specialist pipeline; it will not create a parallel canonical model.

The conceptual document shape to formalize is:

- CanonicalDocument and DocumentMetadata;
- a document-root/root-container contract over typed DocumentNode content;
- nested sections, headings, paragraphs, text runs, equations, inline references, lists/list items, tables/rows/cells, figures/images/captions, and additional page/section content;
- separately typed semantic relationships, spatial relationships, reading-order sequences, and source provenance.

This is a conceptual vocabulary, not a claim that every named element is already a production class. The contract must map each element to the existing DocumentNode/ContentBlock union and introduce new types only for independently owned concepts that cannot be represented safely by existing types.

The contract must explicitly resolve:

1. **Root and hierarchy:** document root semantics, parent/child authority, recursive versus indexed representation, stable node identity, ordering, and strict validation. The existing API first-root mismatch remains an input constraint.
2. **Typed content:** how current ContentBlock variants represent the conceptual content tree, including nested table/list/figure structures and unsupported or unknown content without loss.
3. **Relationship classes:** hierarchy, reading order, spatial relationships, and semantic relationships are distinct; each has its own directionality, cardinality, ordering, validation, and provenance rules.
4. **Source evidence and provenance:** canonical nodes link to immutable extraction evidence through typed, verifiable references; preserve source identity, page, geometry and coordinate basis, transformations, and many-to-many contribution where supported.
5. **Uncertainty and disposition:** unresolved, unsupported, unavailable, absent, and extraction-failure outcomes remain distinguishable. Canonical structural plausibility must not be treated as proof of complete extraction.
6. **Serialization and snapshots:** deterministic serialization/reload, compatibility with immutable CanonicalSourceSnapshot history, digest behavior, and schema evolution.
7. **Certification boundary:** separate evidence capture completeness, interpretation verification, canonical structural validity, and downstream Book source disposition. Define which failures block canonical certification and which are preserved as explicit non-success outcomes.

The synthetic document root is the leading design recommendation because the current PDF emitter commonly emits multiple parentless nodes and the tree API currently exposes only the first. It remains a formal contract decision to validate against all producers, persisted snapshots, and API compatibility—not an implementation decision already made.

This deliverable is design-only. It does not authorize source changes, migrations, API behavior changes, or runtime changes.
