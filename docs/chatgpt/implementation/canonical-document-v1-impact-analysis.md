# Canonical Document v1 — System Impact Analysis

**Status:** System analysis and proposed implementation boundary  
**Branch:** `chore/canonical-document-docs-baseline`  
**Governing design:** [Canonical Document Contract v1](../designs/canonical-document-contract-v1.md)  
**Analysis basis:** Source tree at branch HEAD `5755d88890fae2ae875a8d5c7da996a5512596f8`  
**Implementation authorization:** None. This document identifies impact and proposes pseudo-implementation; it does not authorize production changes.

## 1. Executive assessment

The repository already contains a substantial PDF extraction and interpretation pipeline. PyMuPDF capture, immutable extraction evidence, page-layout interpretation, structural detection/resolution, verification, canonical-node emission, source-flow reconciliation, extraction archives, completeness reporting, and append-only canonical snapshots are present.

The implementation should **evolve the existing pipeline**, not introduce a second PDF extractor or a parallel canonical document tree.

The highest-impact gaps are at the canonical domain and its boundaries:

1. `CanonicalDocument` is documented and used inconsistently as a single-root tree, while the contract defines it as the logical document container over an ordered forest of content roots.
2. `rebuild_index()` is permissive: duplicate IDs overwrite in the index, missing parents/orphans are retained, and cycles/duplicate child relationships are not rejected.
3. Document identity is not reliably restored during snapshot hydration. `save_document()` can derive the aggregate ID from the first node.
4. Canonical snapshot JSON has no independent canonical schema version. Extraction evidence and archive formats already have their own versions.
5. The current PDF structure path validates individual emitted nodes but does not establish all document-level hierarchy invariants before persistence and consumption.
6. The legacy tree API returns only `document.nodes[0]`, although the canonical inventory can contain multiple roots.
7. The existing completeness and source-flow machinery is valuable, but its current production flow is primarily terminal text-run accounting. It must not be represented as complete certification of every source facet without a declared PDF profile.

The first increment should establish a trustworthy, round-trippable canonical snapshot and validate the existing emitted forest. It should preserve the current PyMuPDF specialists, extraction archive, Book vocabulary, run lifecycle, and legacy API behavior.

## 2. Existing execution path and ownership boundaries

The inspected PDF path is:

```text
source PDF
  -> pipeline/document/extraction/capture.py
       PyMuPDF native capture -> immutable PageExtraction / DocumentExtraction
  -> pipeline/document/runner.py
       capture_page -> segment -> detect -> resolve -> verify
       bounded repair/re-verification
  -> pipeline/document/models.py
       mutable PDF-specific PageLayout interpretation
  -> pipeline/document/emit.py
       verified PageLayout -> existing DocumentNode-shaped dictionaries
  -> pipeline/document/structure.py
       node validation -> source-flow/completeness reconciliation
       -> CanonicalDocument construction -> snapshot staging
       -> existing Book / downstream attachment seams
  -> DocumentRepository
       immutable run-specific canonical snapshot -> hydration
  -> BookAssembler and API projections
```

Important boundaries:

- `extraction/models.py` and `extraction/archive.py` own immutable source evidence and its archive lifecycle. Do not duplicate these models in the canonical domain.
- `pipeline/document/models.py` owns mutable PDF interpretation. Do not make this the format-neutral canonical model.
- `models/document.py` owns the existing canonical content vocabulary and `CanonicalDocument` aggregate. Strengthen it rather than introducing a competing model.
- `completeness.py` and `table_contracts.py` own current reconciliation/accounting mechanisms. Extend only where a demonstrated contract gap exists.
- `DocumentRepository.stage_source_snapshot()` is the existing immutable canonical snapshot boundary. Preserve its append-only/idempotent behavior.
- Book assembly is the first in-scope downstream canonical-content consumer. LearningUnit, Concept, KnowledgeGraph and StudyPlan generation remain outside the canonical contract, even though the current orchestration still has compatibility coupling to them.

## 3. Proposed implementation increments

### Increment 1 — Canonical snapshot integrity (recommended first slice)

Deliver:
- Stable aggregate document identity supplied by the processing context.
- Explicit canonical schema version, independent of extraction schema version.
- Ordered top-level roots derived from the canonical node graph.
- Strict document-wide validation for node identity, parent/child consistency, reachability, acyclicity and deterministic ordering.
- Validation before snapshot persistence and after snapshot hydration.
- Compatibility classification for legacy unversioned snapshots without rewriting them.
- Regression evidence that existing PDF emission and Book assembly preserve all roots and node identities.

Do not include:
- A new PDF extraction implementation.
- General-purpose transformation/diagnostic orchestration.
- Arbitrary recursive container encoding.
- Full spatial/relationship redesign.
- API v2 exposure.
- Database migrations unless implementation proves the existing JSON snapshot envelope cannot safely carry the schema version.

### Increment 2 — First demonstrated structural-container capability

Implement one concrete nested-content combination backed by a real PDF fixture (for example, a table cell containing a paragraph or nested table). Define its permitted containment edge, identity, order, serialization, source ownership and validation before changing the model. Do not enable unrestricted arbitrary nesting.

### Increment 3 — Certification profile and richer evidence

Define the initial PDF certification profile and required/optional source facets. Extend source inventories and diagnostics only where the current capture/evidence/completeness models cannot represent a required fact. Preserve the distinction between observed evidence, a decision, and a produced transformation result.

### Increment 4 — Versioned multi-root API

Add an explicit `roots[]` response while preserving the existing singular response during a compatibility period. Do not silently change the meaning of the current endpoint.

## 4. File-by-file impact inventory

The classifications below distinguish required first-increment changes from conditional follow-on changes. Pseudo-implementation is illustrative, not production code.

### 4.1 First-increment production files

#### 1. `src/learning_platform/models/document.py` — UPDATE — Critical

**Change description**

Strengthen `CanonicalDocument` as the logical document root over an ordered forest. Preserve the existing `DocumentNode` and discriminated `ContentBlock` vocabulary. Add canonical schema-version semantics and an explicit way to obtain ordered roots. Correct misleading single-root/tree documentation.

Do not introduce a synthetic content-bearing root node. Do not move PDF-native types into this module.

**Pseudo implementation**

```python
class CanonicalDocument(BaseModel):
    id: UUID                         # stable aggregate ID, supplied by caller
    schema_version: str = "1"        # independent of extraction schema version
    source: str
    title: str
    metadata: DocumentMetadata
    nodes: list[DocumentNode]        # flat canonical inventory
    node_map: dict[UUID, DocumentNode]

    @property
    def roots(self) -> list[DocumentNode]:
        # Return parentless nodes in the explicitly preserved canonical order.
        return [node for node in self.nodes if node.parent_id is None]

    def rebuild_index(self) -> None:
        # Rebuild derived index only after duplicate-ID checks.
        # Do not repair invalid graph relationships silently.
        ...

    def validate_structure(self) -> CanonicalValidationResult:
        return validate_canonical_document(self)
```

Implementation detail: the exact persisted root-order representation must be selected before coding. The first increment may preserve root order in the serialized node inventory if that order is deterministic and explicitly validated; do not add a second independent ordering field without a demonstrated need.

#### 2. `src/learning_platform/models/document_validation.py` — CREATE — Critical

**Change description**

Add a small domain validator independent of PDF extraction. Keep validation logic out of `rebuild_index()` so index rebuilding remains a derived operation and invalid structures cannot be normalized into apparently valid structures.

**Pseudo implementation**

```python
def validate_canonical_document(document) -> CanonicalValidationResult:
    nodes = document.nodes
    require_unique(node.id for node in nodes)
    index = build_index_without_overwrite(nodes)

    for node in nodes:
        if node.parent_id is not None:
            require(node.parent_id in index)
            require(node.id occurs exactly once in parent.children)
        for child in node.children:
            require(child.id in index)
            require(child.parent_id == node.id)

    require_no_duplicate_child_edges()
    require_no_cycles()
    require_each_node_reachable_from_exactly_one_root()
    require_inventory_matches_reachable_nodes()
    require_deterministic_root_and_sibling_order()
    return findings_or_valid_result
```

The validator must report stable finding codes and offending node IDs. It must not invent parent links, discard orphans, reorder by UUID, or mutate the document to make validation pass.

#### 3. `src/learning_platform/pipeline/document/structure.py` — UPDATE — Critical

**Change description**

This is the key integration point between the PDF specialist pipeline and the canonical domain. It currently converts emitted dictionaries to `DocumentNode` objects, derives source-flow assignments, calls completeness reconciliation, constructs/persists the canonical document, and continues into existing attachment seams.

Update it to:
- Construct `CanonicalDocument` with the stable `document_id` supplied by the processing/run context.
- Preserve deterministic source order across pages and all top-level nodes.
- Validate the complete document after node construction and before snapshot staging.
- Pass validation findings into the completeness/certification result.
- Preserve all emitted nodes; invalid canonical structure must fail or remain explicitly uncertified, not silently drop nodes.
- Keep the existing Book/learning-stage compatibility seam unchanged in this increment.

**Pseudo implementation**

```python
node_dicts = layouts_to_nodes(layouts)
nodes = validate_emitted_nodes_without_silent_loss(node_dicts)

document = CanonicalDocument(
    id=document_id,
    schema_version="1",
    source=source,
    title=title,
    metadata=metadata,
    nodes=nodes,
)
document.rebuild_index()

validation = validate_canonical_document(document)
if not validation.valid:
    record_blocking_findings(validation)
    prevent_certified_snapshot_publication()

report = verify_completeness(
    evidence, layouts, nodes,
    node_validation_failures=...,
    canonical_validation=validation,
    ...
)
repository.stage_source_snapshot(document_id, processing_run_id, document, ...)
```

The precise failure policy (reject snapshot versus persist an explicitly uncertified candidate) must follow the existing processing-run lifecycle and be settled in the implementation plan. It must never mark an invalid graph certified.

#### 4. `src/learning_platform/infrastructure/persistence/repositories/document.py` — UPDATE — Critical

**Change description**

Preserve append-only, same-run idempotent snapshot staging and digest checks. Correct aggregate identity fallback and implement version-aware snapshot serialization/hydration.

Recommended compatibility strategy: store a versioned object envelope in the existing JSON `nodes` payload rather than adding a database column in the first increment. The current column is JSON-backed and the repository already owns serialization/hydration. Legacy snapshots currently store a bare node list; the reader can recognize both shapes.

**Pseudo implementation**

```python
def _serialize_document(document):
    return {
        "canonical_schema_version": document.schema_version,
        "nodes": serialize_nodes_without_inline_image_bytes(document.nodes),
    }

def _deserialize_document(row):
    payload = row.nodes_json or []
    if isinstance(payload, list):
        version = "legacy-unversioned"
        node_payloads = payload
    else:
        version = payload["canonical_schema_version"]
        node_payloads = payload["nodes"]

    document = CanonicalDocument(
        id=row.document_id_or_row_id,
        schema_version=version,
        source=row.source,
        title=row.title,
        metadata=validate_metadata(row.metadata_json),
        nodes=validate_nodes(node_payloads),
    )
    document.rebuild_index()
    classify_legacy_or_validate_v1(document)
    return document
```

Specific required behavior:
- `save_document()` must use an explicit `doc_id` or the stable `doc.id`; it must not use `doc.nodes[0].id` or a zero UUID fallback.
- `_to_domain()` must restore the aggregate ID from the owning document/snapshot row and validate after hydration.
- The snapshot digest must cover the canonical schema version and complete envelope.
- Image externalization and digest verification remain unchanged.
- Historical snapshots remain byte-for-byte immutable; legacy payloads are classified, not rewritten.

#### 5. `src/learning_platform/pipeline/document/completeness.py` — UPDATE — High

**Change description**

Integrate canonical structural validation into the existing report without collapsing the current extraction, projection and certification dimensions. The current report already tracks native/archived/normalized/semantic inventories, failures, unresolved outcomes, provenance, asset integrity and text-flow reconciliation.

**Pseudo implementation**

```python
canonical_result = validate_canonical_document(document)
findings.extend(canonical_result.findings)

projection_status = combine_projection_and_structure_status(
    existing_projection_result,
    canonical_result,
)
certification_status = certify_only_if(
    source_identity_valid
    and archive_integrity_valid
    and required_profile_facets_accounted
    and source_flow_valid
    and canonical_result.valid
)
```

Do not claim all-facet PDF certification until the initial PDF profile and required/optional facet policy are explicitly defined. Keep absent, unsupported, unavailable, failed, excluded and unresolved distinct.

#### 6. `src/learning_platform/pipeline/document/emit.py` — UPDATE — High, bounded

**Change description**

Keep the existing verified `PageLayout -> DocumentNode` bridge and specialist emitters. Audit deterministic ID generation and source-reference propagation. The current `_new_id(seed)` supports deterministic IDs when seeded but has a random fallback; the implementation must establish whether every production emission path is seeded for same-run replay.

Do not rewrite the large emitter or move PDF interpretation logic into the canonical model.

**Pseudo implementation**

```python
for emitted_element in verified_layout:
    identity = (
        processing_run_id,
        extraction_id,
        source_references(emitted_element),
        semantic_emission_role(emitted_element),
    )
    node.id = deterministic_uuid(identity)
    node.metadata = preserve_typed_source_links_and_compat_metadata(...)
```

Where a node has no source reference, use a deterministic page/role/order seed and explicitly mark weaker identity provenance. Verify split/merge behavior against the v1 source-atom rule before claiming certification.

#### 7. `src/learning_platform/stages/book_assembler/assembler.py` — VERIFY FIRST; UPDATE ONLY IF NEEDED — High

**Change description**

The existing assembler is reported by the assessment as inventorying canonical nodes, including unsupported content. Confirm this behavior against the current branch before changing it. The contract requires Book projection to consume every root/node and preserve source disposition. Do not introduce LearningUnit or StudyPlan dependencies into the canonical contract.

**Pseudo implementation**

```python
validation = validate_canonical_document(document)
require(validation.valid)

for node in document.nodes:  # complete inventory, not document.nodes[0]
    project_supported_content(node)
    record_source_disposition(node, represented_or_unsupported_or_unresolved)
```

If the assembler already iterates the full inventory, production changes are unnecessary; add regression tests proving multi-root behavior instead.

### 4.2 Existing extraction and persistence files to preserve or conditionally update

#### 8. `src/learning_platform/pipeline/document/extraction/models.py` — PRESERVE; CONDITIONAL UPDATE

Immutable PyMuPDF evidence already has typed source references, coordinate systems, native object inventories, coverage/failures, transformations and an independent extraction schema version.

Do not add canonical node hierarchy or canonical schema version here. Only add a field if a concrete source-native facet required by the selected PDF profile is not currently captured.

Pseudo implementation if a gap is demonstrated:

```python
# Add a typed immutable Raw* evidence record and capture outcome.
# Preserve provider-native values as normalized JSON-safe source evidence.
# Add it to the relevant PageExtraction/DocumentExtraction inventory.
# Bump extraction schema version and add old-archive compatibility tests.
```

#### 9. `src/learning_platform/pipeline/document/extraction/capture.py` — PRESERVE; CONDITIONAL UPDATE

The current capture uses PyMuPDF `rawdict`, `dict`, `words`, image resources/occurrences, drawings, tables, links, annotations, widgets, document metadata and other document-level facets. It records capture coverage and failures.

Do not replace or duplicate this capture path. Update only for a specific missing source observation identified by the PDF profile or a real fixture. Capture evidence at the earliest point where it is observable; later diagnostics cannot reconstruct bytes or metadata that capture discarded.

#### 10. `src/learning_platform/pipeline/document/extraction/archive.py` — PRESERVE

The archive already versions its manifest, records the extraction schema version and producer versions, externalizes content-addressed assets, and validates evidence/asset digests on load. Canonical schema version is a separate concern and belongs in the canonical snapshot envelope.

No first-increment production change proposed.

#### 11. `src/learning_platform/pipeline/document/runner.py` — PRESERVE; CONDITIONAL UPDATE

The runner already invokes `capture_page -> segment -> detect -> resolve -> verify`, with bounded repair and re-verification. Keep the specialist chain intact. Only add an explicit decision hook if a required diagnostic cannot be captured at the actual decision point in existing stages.

#### 12. `src/learning_platform/pipeline/document/table_contracts.py` — PRESERVE; CONDITIONAL UPDATE

The module already defines terminal text-run source inventory, assignments and exactly-once flow validation, plus table ownership/topology contracts. Reuse this for the existing text-flow contract.

Do not generalize one-to-many source mapping or split-output conservation in the first increment. The v1 contract requires one terminal canonical target per represented source atom; a future split-output contract needs separate identity and conservation semantics.

#### 13. `src/learning_platform/pipeline/document/models.py` — PRESERVE

This is the mutable PDF-specific PageLayout interpretation model, not the format-neutral canonical model. Do not migrate its Page/Column/Block/Line/Span hierarchy into `models/document.py`.

#### 14. `src/learning_platform/infrastructure/persistence/models/processing_run.py` — NO CHANGE EXPECTED

The existing `CanonicalSourceSnapshotRow` already stores a JSON canonical payload and extraction archive identity per document/run. The proposed versioned JSON envelope avoids a database migration in the first increment.

Revisit only if the implementation requires database-level querying/indexing by canonical schema version. That would require a separately justified migration and migration tests.

#### 15. `src/learning_platform/infrastructure/persistence/models/document.py` — NO CHANGE EXPECTED

The document row already provides the stable aggregate primary key. The first increment should hydrate that ID correctly rather than add a competing identity column.

### 4.3 API files — follow-on, not first increment

#### 16. `src/learning_platform/api/schemas.py` — UPDATE IN API INCREMENT

Add a new versioned response schema with `roots: list[DocumentTreeNodeResponse]`. Do not change the existing `DocumentTreeResponse.root` contract in place.

Pseudo implementation:

```python
class DocumentTreeV2Response(BaseModel):
    doc_id: UUID
    schema_version: str
    source: str
    title: str
    total_nodes: int
    has_images: bool
    roots: list[DocumentTreeNodeResponse]
```

#### 17. `src/learning_platform/api/routes/documents_read.py` — UPDATE IN API INCREMENT

Add a versioned route that projects every root, computes total node count from the validated full inventory, and computes image presence across the full forest. Preserve the existing singular endpoint for its compatibility period.

Pseudo implementation:

```python
document = await repository.find_document(doc_id)
validate_canonical_document(document)
return DocumentTreeV2Response(
    roots=[project(root) for root in document.roots],
    total_nodes=len(document.nodes),
    has_images=any_node_has_figure(document.nodes),
    ...
)
```

#### 18. `src/learning_platform/api/routes/documents_common.py` — CONDITIONAL UPDATE

Inspect shared tree projection helpers when adding the new endpoint. Reuse node serialization and authorization. Avoid duplicating image URL, ownership or nested-child behavior. Change only if the current helper cannot project all roots without changing the legacy response.

#### 19. `src/learning_platform/api/routes/documents_write.py` — NO CHANGE EXPECTED

Upload and processing request contracts are not part of the canonical domain change. Keep source upload, authorization and run enqueue behavior stable.

### 4.4 New files

#### 20. `docs/chatgpt/implementation/canonical-document-v1-impact-analysis.md` — CREATE

This document: source-traced impact inventory, staged implementation boundary and pseudo-implementation by file.

#### 21. `src/learning_platform/models/document_validation.py` — CREATE

Small, format-neutral canonical graph validator as described in §4.1. Do not create a generic graph framework.

### 4.5 Test files — update/create as implementation evidence

The following test files exist in the inspected tree. Add tests to the closest existing suite rather than creating duplicate test frameworks.

| Test file | Required coverage |
|---|---|
| `tests/unit/test_pipeline_document.py` | End-to-end page-layout emission preserves deterministic IDs, source references, multiple roots and existing PDF behavior |
| `tests/unit/test_document_extraction.py` | No regressions to PyMuPDF evidence capture, source references, coverage/failure outcomes and archive binding |
| `tests/unit/test_document_persister_append_only.py` | Versioned snapshot envelope, idempotent same-run staging, changed-payload rejection, immutable historical snapshots |
| `tests/unit/test_book_domain_models.py` | Canonical forest and Book projection preserve all roots and node identities |
| `tests/unit/test_book_revision_pipeline.py` | Book assembly consumes all roots and preserves unsupported/unresolved dispositions |
| `tests/unit/test_book_revision_repository.py` | Snapshot-backed Book source identity and references remain exact |
| `tests/integration/test_pipeline_e2e_book_order.py` | Multi-page/multi-column ordering, root order, deterministic replay and Book projection |
| `tests/api/test_documents_api.py` (CREATE only if no existing document-tree API test module) | Legacy singular response unchanged; new versioned response returns all roots and consistent counts |

Add focused tests for the new validator, preferably in a new `tests/unit/test_document_validation.py`:

- empty document and zero-root document policy;
- one root and multiple roots;
- duplicate node IDs;
- missing parent;
- orphan node;
- non-reciprocal parent/child links;
- duplicate child reference;
- cycle;
- node reachable from more than one root;
- inventory node not reachable from a root;
- deterministic root and sibling order;
- invalid graph does not get repaired by `rebuild_index()`;
- validation is non-mutating.

Add repository hydration tests for legacy list payloads and v1 envelopes. Tests must prove legacy snapshots are classified and readable where safe, never silently rewritten.

## 5. Explicitly out of scope / no-change files

The following should not be changed as part of the first increment unless evidence proves a direct dependency:
- `src/learning_platform/pipeline/document/detect.py`
- `segment.py`
- `resolve.py`
- `verify.py`
- `grid.py`, `table_builder.py`, `table_topology.py`, `tables.py`
- OCR provider and math/chemistry specialist modules
- LearningUnit, Annotation, Concept, KnowledgeGraph and StudyPlan models/services/repositories
- ProcessingRun publication and concurrency lifecycle
- database migrations
- extraction archive schema
- legacy API response shape

These modules are existing specialist capabilities or separate downstream concerns. Their behavior should be protected with regression tests, not refactored as a side effect of canonical-domain work.

## 6. Design decisions to close before implementation

The first implementation plan must explicitly decide:

1. **Canonical snapshot envelope:** adopt the proposed versioned object in the existing JSON payload, with legacy bare-list detection, or justify a database column. Recommendation: use the JSON envelope to avoid a migration.
2. **Document identity:** `CanonicalDocument.id` is the stable aggregate ID and is always supplied/restored from the document/run repository context. Remove first-node-derived fallback.
3. **Ordering:** specify the exact root and sibling order source for the current PDF emitter. Do not equate per-page `seq` with globally verified reading order.
4. **Validation failure policy:** decide whether an invalid candidate snapshot is rejected or stored as explicitly uncertified. It must never be published/certified as valid.
5. **Legacy classification:** define behavior for duplicate IDs, orphans and other malformed historical snapshots without rewriting them.
6. **Initial PDF profile:** identify required/optional source facets. Do not overstate current text-run flow validation as full-document certification.
7. **Book compatibility:** prove all-root behavior without pulling LearningUnit/StudyPlan semantics into the canonical model.

Nested containers, advanced spatial relationships, expanded link/reference semantics, split-output mapping, diagnostics expansion and API v2 remain gated by their concrete capability increments.

## 7. Adversarial risks and mitigations

| Risk | Why it matters | Mitigation |
|---|---|---|
| Validation silently repairs invalid data | Hides producer defects and changes snapshot meaning | Separate non-mutating validator from index rebuilding |
| Root order is inferred from UUIDs or map iteration | Produces unstable output and incorrect reading order | Preserve deterministic producer order and test replay |
| First node remains aggregate identity fallback | Reordering/deleting a node changes document identity | Require stable document/run ID |
| Versioning is added to extraction schema | Conflates source evidence and canonical payload compatibility | Version canonical snapshot independently |
| New model duplicates extraction evidence | Creates competing provenance truth | Reuse immutable extraction records and references |
| Certification claims exceed source inventory | Text-only flow checks do not prove all facets are accounted for | Define PDF profile and report separate status dimensions |
| API is changed in place | Breaks existing clients and hides roots | Add versioned roots[] projection; retain legacy route |
| Scope expands into learning intelligence | Couples canonical content correctness to unrelated enrichment | Keep current compatibility seam; defer architecture redesign |
| Every open contract item is implemented at once | Delays first end-to-end delivery and creates speculative abstractions | Gate each capability by concrete fixture and acceptance need |

## 8. Acceptance evidence for Increment 1

The increment is complete only when all of the following are demonstrated:

1. A PDF processed through the existing PyMuPDF specialist path produces a canonical document with stable aggregate identity and one or more explicit roots.
2. Every emitted canonical node appears exactly once in the flat inventory and is reachable from exactly one root.
3. Duplicate IDs, missing parents, orphans, duplicate edges and cycles are rejected or remain explicitly uncertified; none are silently repaired.
4. Reprocessing the same source under the same run identity produces deterministic canonical node IDs and the same canonical snapshot digest.
5. A changed source/run produces a new snapshot without mutating prior snapshots.
6. Versioned canonical snapshots round-trip without loss of nodes, hierarchy, order, content, source references or image references.
7. Legacy bare-list snapshots remain identifiable as legacy and are not rewritten.
8. Book assembly sees all canonical roots/nodes and retains unsupported/unresolved disposition.
9. Existing extraction archive integrity and source-flow tests continue to pass.
10. No migration or legacy API behavior change is introduced by Increment 1.

## 9. Validation plan

Before implementation, record the baseline commands and existing failures. During implementation, execute and report separately:

- focused validator unit tests;
- canonical model serialization/hydration tests;
- snapshot repository tests against the supported database backend(s);
- PDF pipeline tests using representative real fixtures;
- Book assembly and end-to-end order tests;
- API compatibility tests when the API increment is authorized;
- full relevant test suite and static checks.

A test reported by a coding agent is not evidence that it was executed in this environment. Record exact commands, exit status, environment and relevant output. Do not claim runtime validation from static inspection.

## 10. Authorization boundary

This document is a system impact analysis and proposed implementation plan input. It does not authorize production changes, database migrations, API changes or runtime behavior changes.

The next engineering step is to review and close the seven Increment 1 decisions in §6, challenge this file inventory against the implementation branch, then present a bounded implementation plan and acceptance criteria for approval.
