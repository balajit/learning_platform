# 08 — PyMuPDF Mapper Integration: Legacy Pipeline Impact (Superseded)

> **Implementation status update — 2026-12-08:** This document is a historical assessment. The PyMuPDF source mapper was subsequently adopted as part of Pipeline V1, moved to `src/learning_platform/pipeline/v1/mapper/pdfmapperpmp_to_cd_mapper.py`, and adapted to emit the V1 `CanonicalDocument` element graph. Its certification tests now live at `tests/unit/pipeline/v1/mapper/test_pdfmapperpmp_to_cd_mapper.py`. References below to its former `pipeline/document/mapper/` location and legacy content model describe the historical state at the time of this assessment; they are not current package guidance.

> **Superseded for target architecture:** This document records the earlier proposal to integrate the mapper into the legacy pagewise pipeline. That approach is no longer the target. The approved design direction is the independent, source-first Pipeline V1 described in [09 — PDF Pipeline V1](09-pipeline-v1-independent-architecture.md). Do not implement the legacy emitter/attachment integration sequence below as the V1 architecture. This document remains useful only as a record of the legacy construction paths and test inventory.

**Status:** Design proposal / implementation planning  
**Inspected branch:** `feat/dev_canonical_model_impl`  
**Scope:** PDF processing pipeline → canonical document construction  
**Inputs:** SD-01 through SD-04; current source on the inspected branch  
**Non-goal:** Changing the PyMuPDF reference mapping semantics or weakening the specialist pagewise pipeline

## 1. Executive decision

The PyMuPDF mapper is the reference implementation for how directly observable PyMuPDF structures are represented in the canonical document vocabulary. Its output is the comparison mould for source-fidelity and quality-gate work. The production pipeline must not independently reimplement the same PyMuPDF-to-canonical field mappings.

The first implementation step is therefore an integration/refactoring step, not a new PDF extraction algorithm:

1. Keep `PdfMapperPmpToCdMapper.map_document()` and its current mapping behavior stable.
2. Make the mapper's existing construction logic the single reusable implementation for PyMuPDF-derived canonical primitives (source addresses, bounds, text runs, paragraphs, figures, page geometry/order, native observations, metadata).
3. Wire the PDF pipeline to use those mapper methods at its canonical construction boundary.
4. Keep the current capture → segment → detect → resolve → verify specialist flow authoritative for interpretation. Do not replace it with a direct rawdict projection.
5. Keep SD-01 character identity, SD-02 source/reading-order separation, SD-03 source grouping, and SD-04 geometry/coordinate evidence intact.
6. Add end-to-end reconciliation tests proving that pipeline output retains the source facts represented by the mapper baseline.

**Important contract gate:** the mapper returns `learning_platform.models.v1.document.CanonicalDocument` (alias of `CanonicalDocumentV1`), while the queued pagewise attachment currently constructs `learning_platform.models.document.CanonicalDocument`. These are distinct model classes and have different root, node, source, geometry, and order fields. The implementation must explicitly decide the one canonical ownership boundary and provide one conversion/projection path if compatibility requires both shapes. Do not hide this mismatch behind similarly named imports or create a second independent field mapper.

## 2. Current-state assessment (verified on this branch)

### 2.1 Reference mapper

File: `src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`

- `PdfMapperPmpToCdMapper.map_document()` constructs the v1 envelope, pages, nodes, roots, reading-order sequences, native-object inventory, metadata and diagnostics.
- Reusable low-level construction currently lives in module-private helpers: `_rect`, `_bounds`, `_stable_id`, `_source`, `_node_id`, `_text_run`, `_text_block_content`, and `_safe_payload`.
- The mapper also owns specialized observation methods: `_map_tables`, `_map_words`, `_map_raw_characters`, `_map_text_trace_order`, `_map_paint_order`, `_map_images`, `_map_links`, `_map_annotations`, `_map_widgets`, `_map_drawings`, and `_map_toc`.
- Its documented semantics are source-preserving: raw text blocks remain canonical text, native table candidates/links remain observations where ownership is unresolved, and source enumeration is not claimed to be verified reading order.

The mapper already has substantial unit certification in `tests/unit/test_pdfmapperpmp_to_cd_mapper.py` and real-PDF source fidelity coverage in `tests/integration/document/test_pdf_source_fidelity.py`.

### 2.2 Production pagewise path

The queued pagewise path is a different construction route:

- `pipeline/document/extraction/capture.py:capture_page()` captures rawdict, dict, words, geometry, native objects and immutable evidence.
- `pipeline/document/segment.py:segment_page()`, detection/resolution and `pipeline/document/verify.py:verify_layout()` interpret page evidence into a verified `PageLayout`.
- `pipeline/document/emit.py:emit_nodes()` and its content-specific helpers project verified layouts into canonical node dictionaries. It creates its own IDs, text/style/bounds/source metadata and specialized equation/table/list/figure payloads.
- `pipeline/document/structure.py:layouts_to_nodes()` aggregates those dictionaries; `build_pages_and_units()` validates them as the legacy `models.document.DocumentNode` and builds PageContexts/units.
- `structure.py:_attach_pagewise_document()` separately creates the legacy `models.document.CanonicalDocument`, attaches extraction metadata, and persists/stages it.

The production attachment does not currently invoke `map_pymupdf_document()` or `PdfMapperPmpToCdMapper`.

### 2.3 Additional parser path

`stages/parser2/docling_pymupdf_adapter.py:Parser2Adapter.parse()` builds a Docling/PyMuPDF bridge through `DoclingPyMuPDFMerger.build_bridge_tree()`, then calls `docling_node_mapper.build_document_tree()`. That mapper independently creates legacy `models.document.DocumentNode` objects and the adapter constructs a legacy `CanonicalDocument`.

This is a separate parser path and should not be silently conflated with the queued pagewise path. The initial change should target the queued PDF pagewise pipeline; parser2 must either adopt the same shared construction API where it creates PyMuPDF-derived fields or remain explicitly a Docling semantic adapter with PyMuPDF used only for enrichment. It must not become a third implementation of identical low-level PyMuPDF mappings.

## 3. SD-01…SD-04 impact

| Solution | Required invariant | Pipeline impact / gap to close |
|---|---|---|
| SD-01 Character extraction and identity | Preserve exact raw character values, including multi-code-point and unresolved values; do not invent text for non-text marks. | Mapper records character observations, but the pagewise pipeline's emitted content is span/block oriented. Preserve character evidence and its source addresses through emission/attachment; never normalize or rebuild the source string in the emitter. |
| SD-02 Text ordering and reading sequence | Preserve provider extraction order, paint order and any derived reading order as distinct sequences; no unsupported global ordering. | Mapper records page-scoped source order and text-trace/paint observations. The pagewise emitter traverses layout columns/blocks and assigns its own output order. Carry source-order provenance separately from layout/reading order and do not overwrite either with one sequence field. |
| SD-03 Text grouping and continuity | Preserve raw block/line/span grouping; joins/splits are separate derived operations with provenance. | Capture and layout stages can merge/split lines and spans. Emitted nodes must retain contributing source references and transformation records so the mapper baseline can reconcile to final nodes, including unresolved/omitted boundaries. |
| SD-04 Geometry and baseline | Preserve native bounds/origins, coordinate-system identity and page transforms; do not infer semantic roles from geometry alone. | Mapper and capture each construct geometry. The emitter also serializes bounds from layout geometry. Standardize construction and coordinate declarations; only transform coordinates through an explicit, tested conversion. Keep baseline/semantic interpretation out of raw geometry mapping. |

### 3.1 What must not change

- Do not change the mapper's field mapping, extraction inventory, source-address semantics, stable-ID derivation, page-order meaning, native-object disposition, or metadata projection as part of this integration.
- Do not replace capture/segment/detect/resolve/verify with `map_document()`. The mapper is the source-fidelity/reference projection, not the specialist reconstruction engine.
- Do not sort raw source text to improve apparent reading order.
- Do not let the quality gate compare unlike representations without a documented reconciliation (e.g. mapper source block vs. emitted semantic paragraph/table).
- Do not use a zero-valued bbox as evidence that geometry was observed. Preserve unavailable/failed separately.

## 4. Main gaps and proposed changes

### Change A — Establish one canonical construction API for PyMuPDF-derived primitives

**Files**
- `src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`
- `src/learning_platform/pipeline/document/mapper/__init__.py`

**Gap:** Mapper helpers already encode the reference mappings but are private and are not the shared API. Other pipeline modules can independently reconstruct the same source-derived values.

**Fix:** Expose a small, stable mapper-facing construction surface without changing the existing mapping result. Keep the existing implementation as the implementation behind that surface. Avoid exporting every incidental utility; expose semantic operations (for example, map a source address, source bounds, span/text block content, page geometry, and native observation records) and keep their output types explicit.

**Pseudo code**
```python
# mapper/pdfmapperpmp_to_cd_mapper.py

class PdfMapperPmpToCdMapper:
    # Existing map_document() behavior remains byte-for-byte/schema equivalent.

    def map_source_address(self, page, element_type, *native_position):
        return _source(self.document_id, page, element_type, *native_position)

    def map_spatial_bounds(self, native_bbox):
        return _bounds(native_bbox)

    def map_text_block(self, native_dict_block):
        # Delegate to the existing text mapping implementation.
        paragraph, native_bbox = _text_block_content(native_dict_block)
        return MappedTextBlock(
            content=paragraph,
            bounds=self.map_spatial_bounds(native_bbox),
        )

    def map_page_geometry(self, page):
        # Reuse the same field mapping currently used in map_document().
        return existing_page_geometry_mapping(page)

    def map_document(self, document):
        # Existing orchestration and output contract; delegate to the methods
        # above rather than duplicating their field-level mapping.
        ...
```

The names above describe the intended public seam; they are not claims that these methods already exist. Select concrete return types during implementation. Keep `map_document()` as the canonical certification entry point.

### Change B — Make pipeline emission consume mapper-owned source mappings

**Files**
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/structure.py`
- potentially `src/learning_platform/pipeline/document/models.py` only if a typed mapping context is required

**Gap:** `emit.py` creates node dictionaries and reconstructs common text/style/bounds/source metadata from the verified layout. It also performs essential specialist projection (equations, tables, figures, lists, problem structures), which must remain here. Raw PyMuPDF field mapping must not be duplicated in these semantic emitters.

**Fix:** Pass an explicit mapper-backed source mapping context into emission. Semantic emitters continue choosing the content type and structure, but delegate all source-derived identity, source address, native geometry and raw text/style construction to the mapper API. Where the layout has transformed or combined content, attach the mapper-derived source references and explicit transformation provenance; do not pretend the transformed object was directly observed.

**Pseudo code**
```python
# structure.py
mapping_context = PdfMapperPmpToCdMapper(
    document_id=str(document_id),
    source=abs_path,
)

# One source mapping pass per document; pagewise layouts remain the
# authoritative interpreted result.
reference_document = mapping_context.map_document(open_pdf_once(abs_path))

for layout in layouts:
    emit_nodes(
        layout,
        source_mapper=mapping_context,
        source_reference_index=reference_document,
    )
```

```python
# emit.py
def _emit_text_node(layout, block, source_mapper, source_reference_index):
    source_spans = resolve_layout_spans_to_mapper_sources(
        block, source_reference_index
    )
    canonical_text = preserve_verified_layout_text(block)
    node = build_semantic_node(canonical_text, block.kind)

    # Source facts are mapper-owned. Layout-derived facts remain separately
    # identified; transformations retain their input source references.
    node.source = source_mapper.map_source_metadata(source_spans)
    node.bbox = source_mapper.map_or_reconcile_bounds(
        native_bounds=source_spans.bounds,
        interpreted_bounds=block.bbox,
        coordinate_context=layout.coordinate_context,
    )
    node.metadata["source_mapping_status"] = source_spans.status
    node.metadata["transformations"] = block.provenance.transformations
    return node
```

**Important:** `resolve_layout_spans_to_mapper_sources` and the example methods are design pseudocode, not existing functions. The implementation must use a deterministic mapping key derived from document/page/native positions, not fuzzy text equality alone. If exact correspondence cannot be established, preserve an unresolved mapping status and the original references.

### Change C — Resolve the v1/legacy CanonicalDocument boundary explicitly

**Files**
- `src/learning_platform/models/v1/document.py`
- `src/learning_platform/models/document.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`

**Gap:** The mapper's v1 envelope contains `document_id`, ordered `roots`, v1 `DocumentNode` fields (`page_number`, `bounds`, `source_addresses`) and explicit `reading_order` / `native_objects`. The current queued pipeline constructs the legacy envelope with `id`, legacy nodes (`page`, `bbox`, `source`) and extraction binding/completeness metadata. They are not interchangeable.

**Fix:** Before implementation, confirm the intended canonical contract version for the queued pipeline. Preferred direction is one authoritative canonical representation and one explicit compatibility projection at the consumer boundary. If the existing legacy contract must remain persisted during this phase, implement one-way, typed conversion/augmentation from mapper-owned source facts into that contract; do not reimplement the mapping in `emit.py` or `structure.py`. The v1 reference model must not be persisted as a second competing canonical document for the same processing run.

**Pseudo code**
```python
def build_pipeline_canonical(reference_v1, verified_layouts, extraction_binding):
    assert reference_v1.document_id == expected_document_id

    # Convert once through the approved canonical compatibility adapter.
    canonical = canonical_contract_adapter.from_reference(
        reference=reference_v1,
        verified_layouts=verified_layouts,
        extraction_binding=extraction_binding,
    )

    validate_source_reconciliation(reference_v1, canonical)
    validate_canonical_invariants(canonical)
    return canonical
```

The adapter must define precedence explicitly: mapper facts own what PyMuPDF exposed; verified layout owns accepted interpretation; extraction evidence owns immutable capture/coverage and failures; derived changes own transformation provenance. Conflicts are recorded, not silently overwritten.

### Change D — Reconcile page capture and mapper reads

**Files**
- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/structure.py`
- mapper module

**Gap:** `capture_page()` and `map_document()` both call PyMuPDF extraction APIs and independently build representations of text, geometry and native observations. This risks inconsistent flags/runtime behavior, duplicate I/O, divergent coordinate conversion and mismatched positional identities.

**Fix:** Establish one source-open/capture lifecycle and explicit extraction configuration. Reuse the same source bytes/document identity and deterministic page/native positions. Prefer sharing a captured native observation bundle where practical; if the mapper must read the live PyMuPDF page, ensure it uses the same page object, version, flags and source identity as capture. Do not remove richer extraction evidence (coverage, failure, archive, OCR outcomes) merely to avoid duplicate reads.

**Pseudo code**
```python
with open_verified_pdf(source_path, expected_sha256) as pdf:
    capture_context = capture_document(pdf, document_id, extraction_profile)
    mapper_reference = mapper.map_document(pdf)

    assert capture_context.source_sha256 == mapper_reference_source_hash
    assert capture_context.page_count == mapper_reference.metadata.page_count

    # Reconcile by stable native source positions, never by list order alone.
    source_index = build_source_reference_index(
        capture_context, mapper_reference
    )
    layouts = run_specialist_pipeline(capture_context)
    canonical = emit_and_attach(layouts, mapper, source_index)
```

Do not change the mapper's current output as part of this work. Any extraction-flag qualification or mapper behavior change belongs in a separately reviewed change with updated mapper certification.

### Change E — Preserve independent ordering, grouping and geometry evidence through emission

**Files**
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/document/verify.py`

**Gap:** The mapper records provider block order, text-trace paint sequence, paint-operation order and page geometry. The pagewise layout has its own column/block order, line merges, transformations and interpreted bounds. Current node output alone cannot safely stand in for all of these independent facts.

**Fix:** Retain mapper source-order sequences and native observations as evidence alongside the semantic layout output. For each emitted node, retain zero-or-more exact source references and the transformations that join/split/reorder them. Verification should compare compatible dimensions only and report missing, extra, unresolved and transformed evidence distinctly.

**Pseudo code**
```python
for page in reference.pages:
    preserve(page.geometry, coordinate_space=page.geometry.coordinate_space)

for source_sequence in reference.reading_order.sequences:
    preserve_sequence(kind="provider_source_order", value=source_sequence)

for emitted_node in canonical.nodes:
    refs = exact_source_refs(emitted_node)
    if not refs:
        mark_mapping_unresolved(emitted_node)
    else:
        attach_provenance(
            emitted_node,
            source_refs=refs,
            transformations=verified_transformations_for(refs),
        )

# Never set reading_order from source sequence or layout enumeration
# unless a separate reading-order assessment establishes that claim.
```

## 5. Files and functions to test

The following are the minimum regression surface. Existing tests are identified separately from proposed additions.

| Priority | File / function | Existing test | Additional coverage required |
|---|---|---|---|
| P0 | `mapper/pdfmapperpmp_to_cd_mapper.py:PdfMapperPmpToCdMapper.map_document` and mapping helpers | `tests/unit/test_pdfmapperpmp_to_cd_mapper.py` | Freeze current output contract; verify new public methods produce exactly the same objects/fields as current `map_document()`. |
| P0 | `pipeline/document/extraction/capture.py:capture_page`, `capture_document` | `tests/unit/test_document_extraction.py` (confirm exact test module on branch) | Capture and mapper use same document identity, page count, coordinate declaration and native positions; failures remain distinguishable from absent content. |
| P0 | `pipeline/document/emit.py:emit_nodes` and text/figure/table/list/equation emit helpers | Existing emit coverage is distributed across pagewise/document tests | Assert emitted nodes use mapper-backed source mapping; preserve semantic payloads, source refs, transformation records and existing IDs where contract requires. |
| P0 | `pipeline/document/structure.py:layouts_to_nodes`, `build_pages_and_units`, `_attach_pagewise_document` | `tests/unit/test_pagewise_stages.py`, `tests/unit/test_page_pipeline.py`, `tests/unit/test_document_pipeline_real_pdf.py` | Assert exactly one canonical construction path, extraction binding survives, mapper reconciliation runs before persistence, and the persisted object passes the selected contract validator. |
| P0 | v1/legacy canonical conversion boundary | Add `tests/unit/test_canonical_document_mapper_integration.py` | Test roots, node identity, page numbers, geometry, metadata, reading-order sequences, native observations, extraction binding and JSON round-trip. Reject lossy/ambiguous conversion. |
| P1 | `pipeline/document/verify.py:verify_layout` and quality-gate reconciliation | Existing quality-gate and pagewise tests | Compare source inventory with canonical projection using source references and explicit dispositions; no false pass from text-only equality or bbox defaults. |
| P1 | `stages/parser2/docling_pymupdf_adapter.py:Parser2Adapter.parse`, `docling_node_mapper.py:build_document_tree`, `docling_pymupdf_merger.py:PageStyleCache` | `tests/unit/test_parser2.py` | Ensure parser2 does not independently reimplement mapper-owned raw PyMuPDF fields; preserve Docling-specific semantic decisions and compatibility. |
| P1 | Real PDF full path | `tests/integration/document/test_pdf_source_fidelity.py`, `tests/unit/test_document_pipeline_real_pdf.py` | For representative PDFs, reconcile mapper baseline → capture evidence → verified layout → persisted canonical document; include multi-column, rotated, ligature/combining, tables, images, links and outlines. |

### 5.1 Mapper certification tests to retain

Do not weaken or replace the existing mapper tests. In particular retain coverage for:

- Stable document identity and deterministic node/source IDs.
- Text run, style, line geometry and unchanged text.
- Page-scoped provider order and the explicit `not_established` reading-order status.
- Rawdict/dict alignment and mismatch fallback.
- Raw character, word, text-trace, paint-order and raw-block observations.
- Embedded image content vs. unplaced image resources.
- Links as native observations rather than duplicate content nodes.
- TOC mapping and unresolved table-candidate ownership.
- Real-PDF source text inventory and JSON round-trip.

### 5.2 Required new test scenarios

1. **Single construction path:** monkeypatch/spy on mapper construction methods and assert pipeline emission delegates rather than reconstructing source fields.
2. **No duplicate source nodes:** a source paragraph emitted as a semantic paragraph/table/equation representation has one canonical owner with all source references accounted for; no duplicate text is introduced.
3. **Split/join lineage:** one source span split across emitted nodes, and multiple source spans joined into one node, retain complete source references and transformation records.
4. **Ordering independence:** source extraction order, paint order and layout order remain separate; no global reading order is asserted by default.
5. **Coordinate correctness:** rotated/cropped pages and unavailable geometry do not mix coordinate frames or substitute zero as observed geometry.
6. **Failure semantics:** failed rawdict, dict, words, table, image or page reads remain failed/unavailable in evidence and cannot be treated as successful empty output.
7. **Quality-gate reconciliation:** every source text atom has exactly one justified disposition (represented, transformed, unresolved, unsupported, or explicitly excluded under a documented policy); duplicate ownership and unexplained drops fail the gate.
8. **Determinism:** identical source bytes, mapper version and extraction profile produce stable source addresses, canonical identity and reconciliation results.

## 6. Recommended implementation sequence

1. **Contract decision (blocking):** confirm whether the queued pipeline's persisted canonical model is v1 or legacy and define the single compatibility projection. No source implementation should start before this is explicit.
2. **Mapper API extraction:** expose the minimum reusable construction methods while proving `map_document()` output remains unchanged against existing fixtures.
3. **Source identity/context:** create one per-document mapper context and a deterministic source-reference index. Ensure document hash/identity and page/native positions align with extraction capture.
4. **Emitter integration:** update common text/style/bounds/source mapping in `emit.py` to delegate to mapper methods. Keep table/equation/list/figure semantic reconstruction in the specialist emitter.
5. **Attachment integration:** update `structure.py` to build the chosen canonical contract through one path, preserving extraction archive, completeness report, Book/Resource publication and current-run CAS behavior.
6. **Verification:** add mapper-to-pipeline reconciliation gates and the tests in §5.
7. **Parser2 convergence:** after the queued pagewise path is stable, decide whether parser2 consumes the same mapper primitives or remains a clearly bounded Docling adapter.

## 7. Alternatives and trade-offs

| Option | Benefit | Cost / risk | Assessment |
|---|---|---|---|
| Call `map_pymupdf_document()` and replace the pagewise pipeline output | Fast path to a mapper-produced canonical document | Loses specialist interpretation, verified table/equation/list reconstruction, extraction archive/completeness and current attachment semantics; model shape mismatch | Reject |
| Keep current emitters and merely compare their output to mapper output | Low implementation risk; useful diagnostic | Does not satisfy one-construction-path requirement; duplicate mapping logic remains | Temporary diagnostic only |
| Share mapper construction methods while retaining specialist interpretation | Preserves existing pipeline behavior and removes duplicated source mapping | Requires a clear typed boundary and source-reference reconciliation | Recommended first step |
| Rewrite parser2 and pagewise processing around one new parser | Could reduce long-term duplication | Large, risky rewrite; mixes parser semantics with the pagewise specialist pipeline | Reject for this phase |

## 8. Compatibility, migration and operational impact

- No database migration is expected if the selected canonical contract and persisted schema remain unchanged. If v1 becomes the persisted contract, schema/API/persistence compatibility and migration design must be a separate approved work item.
- Preserve document IDs, deterministic node/source identity where already relied on, extraction archive IDs, completeness status, snapshot selection and ProcessingRun publication CAS.
- Do not alter the Book/Resource branch behavior in `_attach_pagewise_document()`.
- Keep old parser2 imports and parser behavior stable until its convergence work is separately tested.
- Record mapper version, PyMuPDF/MuPDF version and extraction profile with the reconciliation evidence. A changed engine/configuration must not be misdiagnosed as source content drift.
- Avoid opening the PDF independently for each stage. Reuse the verified source copy and document lifecycle where possible; close resources deterministically.

## 9. Validation and acceptance criteria

The design is ready for implementation when:

- [ ] The canonical model ownership decision is recorded and the v1/legacy boundary is explicit.
- [ ] The mapper output contract is unchanged by API extraction.
- [ ] The pagewise pipeline uses mapper-owned construction for every shared PyMuPDF-derived canonical primitive.
- [ ] No second PyMuPDF field-mapping implementation remains in the emitter/attachment path.
- [ ] Specialist transformations remain intact and auditable.
- [ ] Source extraction, paint, layout and reading orders remain distinct.
- [ ] Geometry includes coordinate-space and page-transform context; unknown values remain unknown.
- [ ] Source references reconcile through split/join/semantic conversion.
- [ ] Existing mapper, extraction, pagewise, parser2 and real-PDF tests pass, plus the new integration tests.
- [ ] Quality gates distinguish represented, transformed, unresolved, unsupported, failed and absent source observations.
- [ ] Persistence, Book/Resource publication and current-run CAS regressions are absent.

## 10. Risks and open questions

1. **Canonical contract ownership:** Is `CanonicalDocumentV1` the intended canonical output for the queued pagewise pipeline, or is it a reference/assessment model while the legacy `models.document.CanonicalDocument` remains authoritative?
2. **Mapping correspondence:** What stable identity is available to connect mapper rawdict block/span positions to pagewise `SpanProvenance` and emitted nodes? Text equality and geometric proximity alone are insufficient.
3. **Extraction configuration:** Should the mapper accept an explicit capture profile/flags in a future, separate change? Current mapper behavior must remain frozen during this integration.
4. **Geometry contract:** Which coordinate representation is canonical at the persisted node boundary, and where are crop/rotation transforms applied?
5. **Native-object ownership:** Which mapper observations are persisted directly in the canonical envelope vs. retained in the extraction archive and referenced by it?
6. **Parser2 scope:** Is parser2 a supported alternate PDF ingestion path or a compatibility path to be retired? Its bridge mapper currently creates legacy nodes independently.
7. **Quality-gate policy:** Which source object classes require a canonical content representation, and which may remain native observations with an explicit disposition?

## 11. Prioritized recommendations

- **P0:** Resolve canonical model ownership and the v1/legacy conversion boundary.
- **P0:** Freeze mapper behavior with its current certification suite.
- **P0:** Introduce a mapper-owned shared construction API and integrate it into pagewise emission/attachment.
- **P0:** Add source-reference reconciliation tests before changing persistence.
- **P1:** Strengthen quality gates to compare source atoms and explicit dispositions, not only flattened text.
- **P1:** Converge parser2 on shared PyMuPDF primitives without removing Docling's separate semantic role.
- **P2:** Consider reducing duplicate PyMuPDF reads through a shared capture context after correctness and identity are proven.

## 12. Source files inspected

- `src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`
- `src/learning_platform/pipeline/document/mapper/__init__.py`
- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/verify.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/pagewise/worker.py`
- `src/learning_platform/models/document.py`
- `src/learning_platform/models/v1/document.py`
- `src/learning_platform/stages/parser2/docling_pymupdf_adapter.py`
- `src/learning_platform/stages/parser2/docling_node_mapper.py`
- `src/learning_platform/stages/parser2/docling_pymupdf_merger.py`
- `tests/unit/test_pdfmapperpmp_to_cd_mapper.py`
- `tests/unit/test_parser2.py`
- `tests/unit/test_document_extraction.py`
- `tests/unit/test_pagewise_stages.py`
- `tests/unit/test_page_pipeline.py`
- `tests/unit/test_document_pipeline_real_pdf.py`
- `tests/integration/document/test_pdf_source_fidelity.py`

This document records source inspection and design recommendations only. No production code or tests are changed by this deliverable.
