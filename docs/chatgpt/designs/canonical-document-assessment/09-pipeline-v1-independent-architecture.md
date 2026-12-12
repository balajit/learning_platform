# 09 — PDF Pipeline V1: Independent, Source-First Architecture

**Status:** Target architecture and implementation plan; design only  
**Branch:** `feat/dev_canonical_model_impl`  
**Decision:** Pipeline V1 is a new implementation, not a refactor of the legacy pipeline  
**Canonical contract:** `CanonicalDocumentV1` / `CanonicalDocument` in `learning_platform.models.v1.document`  
**Foundation:** Canonical Document Contract v1 and solution designs SD-01 through SD-04, with SD-11 and PD-00 as capture/context inputs  
**Implementation authorization:** Not granted by this document. The implementation phase remains not started.

---

## 1. Executive decision

Build a new PDF Pipeline V1 around the source-first principles in the solution designs. Do not port the legacy pipeline's assumptions, stage boundaries, mutable layout hierarchy, heuristics, emitters, or attachment logic as the starting point.

The new pipeline has two foundational artifacts:

1. **Canonical model V1** — the only canonical output contract. The existing `learning_platform.models.v1.document` is the initial implementation candidate and must be audited/qualified against the Canonical Document Contract v1 before it is treated as complete.
2. **PyMuPDF mapper V1** — the format-specific source adapter, located within the new pipeline. The existing `pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py` is the initial implementation candidate. Its source-fact mapping is the reference mould; it must be moved or reorganized only as part of the new pipeline package boundary, not copied into a second implementation.

These are the first implementation increments, followed by the new capture/evidence and interpretation workflow. The mapper is not the whole pipeline and must not be asked to infer semantic structure from raw source observations.

**End-state:** Pipeline V1 produces one authoritative `CanonicalDocumentV1`. The legacy `models.document.CanonicalDocument` and legacy pipeline are migration inputs only and are retired by the end of the implementation phase, after downstream consumers and persisted snapshots have been migrated or explicitly projected. There is no dual-authority period.

## 1.1 Development-phase clean-design rule

Pipeline V1 is being built as a clean implementation. There are no production Pipeline V1 archives or persisted V1 outputs to migrate. Do not keep earlier V1 implementations functional through adapters, compatibility shims, dual paths, deprecated APIs, fallback serializers, or schema bridges. When a V1 stage contract changes, update every in-repository producer and consumer together, update tests and fixtures, and remove superseded code. Recreate development fixtures and capture artifacts as needed.

The legacy `pipeline/document/` code is reference material, not a compatibility target. Do not preserve legacy behavior inside Pipeline V1. Source identity and provenance are different: original source identities and captured evidence remain immutable, while derived structures receive new deterministic identities derived from their source identities.

Any future compatibility requirement must be justified by an actual external production consumer or persisted production dataset and approved as a separate integration decision. It must not influence the development-time V1 architecture.

## 2. Scope and non-goals

### In scope

- A new PDF pipeline package and its orchestration boundary.
- PyMuPDF source capture and immutable source template/mould.
- Source-addressed observations for characters, text hierarchy, order, geometry, images, drawings, tables, links, annotations, widgets, and page context.
- Independent interpretation and bounded specialist processing.
- Source-to-canonical ownership, transformation provenance, reconciliation, completeness and certification.
- Construction and validation of the V1 canonical document.
- A staged migration from the legacy pipeline and model to V1.

### Explicitly out of scope for this phase

- Reusing legacy PageLayout, segment/detect/resolve/verify, emit, or attachment as the V1 processing architecture.
- Rebuilding a general-purpose PDF parser or font engine.
- Claiming visual reading order, character identity, table semantics, baseline roles, or grouping from geometry/text equality alone.
- Reworking LearningUnit, Concept, Annotation, KnowledgeGraph, StudyPlan or Book domain models except for the minimum consumer adaptation required to read V1.
- Broad OCR expansion or unqualified PyMuPDF feature/version upgrades.
- A second canonical tree or a second source-of-truth document model.

## 3. Governing principles from the solution designs

| Design | Pipeline V1 invariant |
|---|---|
| SD-01 — Character extraction and identity | Preserve exact character observations and identity dimensions separately: PDF code, CID, glyph ID, Unicode, glyph outline/rendering, grapheme and semantic role. Do not normalize raw values or invent text for marks. Preserve unresolved/conflicting correspondence. |
| SD-02 — Text ordering and reading sequence | Preserve provider extraction order, text-trace/paint order, layout-derived order and any adjudicated reading order as distinct sequences. Do not sort raw text to manufacture reading order or force unrelated regions into one total order. |
| SD-03 — Text grouping and continuity | Preserve original block/line/span/character boundaries. A join, split, grouping or continuation is a derived assertion with input source references and a reason. Geometry gaps alone do not create spaces or boundaries. |
| SD-04 — Text geometry and baseline | Preserve native bounds, origins, direction, writing mode, quads where needed, page boxes, rotation and coordinate-space identity. Keep measurements distinct from derived relationships and semantic roles. Never substitute zero/default geometry for unavailable values. |
| SD-11 — Capture API and flags | One source capture lifecycle, explicit version/configuration/flags, independent API views, resource/failure accounting, and a qualification record. A second pass must not be introduced solely to create a source template. |
| PD-00 — Page context | Every page observation is interpreted in its source document/run context, page identity, page boxes, rotation, coordinate frame, render/capture context and capture outcome. |

The canonical contract v1 governs identity, hierarchy, typed content, relationships, source evidence, transformation provenance, disposition, completeness, deterministic serialization and consumer boundaries. Where this design and the contract appear to differ, the canonical contract is authoritative unless this document records an explicit V1-specific decision.

## 4. Current repository baseline (verified)

### 4.1 Existing V1 model

`src/learning_platform/models/v1/document.py` already defines:

- `SourceAddress`, `PageGeometry`, `SpatialBounds`;
- `DocumentNodeV1`, `PageRecord`, `NativeObjectRecord`;
- `OrderSequence`, `ReadingOrder`;
- `CanonicalDocumentV1`, with aliases `CanonicalDocument` and `DocumentNode`.

The envelope has a flat node inventory plus explicit roots and parent/child IDs, separate reading-order sequences, pages and native observations. It validates graph uniqueness, reachability, parent/child consistency and sequence references.

This is a useful foundation, not proof that every canonical contract requirement is implemented. The model imports the existing `ContentBlock` vocabulary from `models.document`, and the current V1 envelope does not itself express every evidence archive, transformation, source-disposition, certification and relationship requirement described by the formal contract. These gaps must be addressed by typed contract extensions or explicit linked evidence contracts—not opaque metadata or a second tree.

### 4.2 Existing PyMuPDF mapper

`src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py` already maps PyMuPDF directly into V1. It includes source-address and stable-ID construction, text/style mapping, bounds, pages, raw characters, words, text-trace and paint order, images, links, annotations, widgets, drawings, tables and TOC observations.

It is already under `pipeline/document/mapper`. For Pipeline V1, it becomes a first-class package component (proposed package: `pipeline/v1/pdf/mapper.py`, or the equivalent agreed V1 package layout). Do not retain two mappers with parallel mapping rules. Preserve its certified behavior as a baseline while redesigning the package and API.

### 4.3 Legacy path is not the V1 blueprint

The existing pagewise path includes `capture_page`, `PageLayout`, segment/detect/resolve/verify, `emit_nodes`, `layouts_to_nodes`, `build_pages_and_units`, and legacy canonical attachment. It makes choices about text normalization, grouping, geometry defaults, layout order, semantic ownership and node construction that have already contributed to source-fidelity gaps.

Pipeline V1 must not call these stages or adapt their intermediate models as its core. Existing code and tests may be mined for domain examples, regression fixtures and negative cases only. Each adopted behavior must be justified by source evidence and the solution designs.

### 4.4 Parser2

The Docling/PyMuPDF parser2 path is another existing route with its own node construction. It is not part of the V1 baseline. If it remains supported, it must eventually use the same source-fact mapper contract and explicitly declare which semantic interpretations come from Docling. It must not create a parallel PyMuPDF mapping implementation.

## 5. Target architecture

Pipeline V1 is organized around immutable source evidence, source-addressed interpretation, and a single canonical projection.

```text
Verified source bytes + processing identity
                  |
                  v
       PDF source session / profile
                  |
                  v
      PyMuPDF mapper + source capture
          |                 |
          |                 +--> capture outcomes / coverage / failures
          v
   Immutable source mould (source-addressed observations)
                  |
                  v
       Observation indexing and validation
                  |
                  v
      Independent interpretation workspace
       |          |            |
       |          |            +--> bounded specialist processors
       |          +--> grouping / continuity hypotheses
       +--> order / region / geometry assessments
                  |
                  v
       Evidence-backed structural decisions
                  |
                  v
        Canonical V1 builder / assembler
                  |
                  v
    Source-to-canonical reconciliation + completeness
                  |
                  v
       CanonicalDocumentV1 validation/certification
                  |
                  v
     immutable snapshot / downstream V1 consumers
```

### 5.1 Source session and capture profile

One source session owns the verified PDF bytes, document identity, source digest, resolved PyMuPDF/MuPDF versions, capture profile, flags, page count and deterministic resource lifecycle.

The capture profile is explicit and versioned. It records every extraction API, option, clip/sort setting and optional capability attempted. The system records success, empty result, unavailable capability and failure as distinct outcomes. Empty output is not equivalent to successful absence when the API failed.

Capture is performed once per source session. The mapper consumes the same opened document/session and produces the source mould from those observations. Do not independently reopen the PDF in downstream stages or run a second extraction pass solely to build the mould.

### 5.2 Mapper and immutable source mould

The mapper owns the mapping from native PyMuPDF values to typed, stable, source-addressed observations. It must preserve source-native values without semantic cleanup.

The source mould contains (as applicable and qualified):

- document and page identity/context, page boxes, rotation and coordinate frames;
- rawdict block/line/span/character hierarchy and exact character values;
- dict and words views as distinct correlated observations, not replacements;
- text trace and paint/bbox-log observations with their own order identities;
- text geometry: origins, bboxes, direction, writing mode, font metrics and recovered quads where justified;
- image resource versus image occurrence distinction;
- drawing/path observations and source sequence numbers;
- native table candidates and their raw cell/topology evidence;
- links, annotations, widgets, TOC and other supported page/document objects;
- per-API capture outcomes, omissions, failures and version/profile metadata.

The mould is immutable and is not a second canonical content tree. It is the reference from which interpretations are derived and against which canonical output is reconciled.

Every observation has a deterministic source address within a documented identity scope. Addresses must not depend only on text, bbox proximity or iteration order if a stronger native position/sequence is available. When a provider does not expose stable identity, the address must state its stability scope and be qualified across retries.

### 5.3 Observation index

Build a deterministic index over source addresses and cross-view correspondence. Correlate rawdict/dict/words/text-trace views only where the matching evidence supports it. Preserve one-to-many, many-to-one, conflicting and unresolved mappings.

Text equality and geometric proximity can support a candidate match but cannot alone prove identity. Every cross-view match records the matching basis and confidence/status. Unmatched observations remain in the source inventory.

### 5.4 Interpretation workspace

Interpretation is separate from source capture and from canonical content. It is a set of typed, source-addressed hypotheses and accepted decisions, not a mutable copy of the source tree.

It may contain:
- regions and region relationships;
- candidate and accepted grouping/continuity relationships;
- source, paint, provider-layout and candidate reading-order sequences;
- measured spatial relationships and coordinate transformations;
- semantic structures such as paragraphs, headings, equations, lists, tables, figures and captions;
- unresolved conflicts and competing hypotheses.

Each interpretation points back to its contributing source addresses. It records producer/version, evidence basis, status, and any transformation or decision. The workspace must not overwrite the source mould.

### 5.5 Bounded specialist processors

Specialists are invoked from evidence-backed entry points, with explicit input ownership and output contract. Examples include paragraph/text composition, mathematical content, table topology/cells, figure/caption relationships and vector-art interpretation.

A specialist may refine or specialize content within an established owner (for example, equation recognition inside a paragraph or table cell) but may not silently steal, duplicate or discard source content. Delegation has explicit allowed nesting, maximum depth/resource bounds, termination conditions, and provenance handoff.

Do not build a universal recursive parser. Implement only the source-backed structural combinations required by the qualified corpus and record unsupported combinations as unresolved/unsupported rather than flattening them.

### 5.6 Canonical V1 builder

The builder is the only component allowed to create canonical node identities, hierarchy, relationships and typed content. It consumes accepted interpretation decisions and source references; it does not re-read the PDF or infer source facts.

The builder:
- emits the existing canonical `ContentBlock` variants where they fit;
- creates stable snapshot-local node IDs from run/extraction identity, source addresses and semantic emission role;
- constructs explicit roots and containment links;
- retains source-address cardinality and provenance;
- emits distinct order sequences and leaves document-wide reading order unset unless established;
- retains spatial annotations and transform context;
- assigns source dispositions for all in-scope observations;
- rejects ambiguous/lossy construction rather than silently manufacturing defaults.

A source observation may support multiple semantic views only when the contract explicitly permits that relationship and ownership/cardinality rules are recorded. Duplicate visible text is not a substitute for preserving multiple observations.

### 5.7 Reconciliation and certification

Reconciliation is an explicit pipeline stage, not a best-effort log message. It compares the immutable source mould to canonical nodes and native-object dispositions.

For every in-scope source observation, require exactly one documented disposition or an explicitly permitted multi-owner relationship: represented directly, represented through a traceable transformation, retained as native observation, unresolved, unsupported by the current capability profile, or excluded by a documented policy. Failed capture is recorded separately from absent source content.

Certification validates the source inventory, identity, hierarchy, typed content, relationships, ordering claims, geometry frames, provenance, dispositions, deterministic serialization and snapshot reload. Certification means the result satisfies declared evidence/accounting invariants; it does not claim perfect semantic interpretation.

## 6. Source-to-canonical rules (non-negotiable)

1. **No source mutation:** raw observations remain byte/value faithful and immutable.
2. **No silent normalization:** Unicode normalization, trimming, inserted spaces, line joining, ligature expansion or character replacement is a derived transformation and retains the original sequence.
3. **No order collapse:** provider extraction, paint, layout and reading order are different evidence dimensions.
4. **No geometry guessing:** missing, invalid or incomparable geometry stays missing/invalid/incomparable; never use zero rectangles as a fallback.
5. **No semantic inference from geometry alone:** displacement is measurement, not proof of superscript/subscript/footnote/heading.
6. **No unsupported grouping:** block/line/span boundaries survive unless an evidence-backed grouping decision records its inputs and rationale.
7. **No fuzzy-only identity:** text/bbox matching is candidate evidence, not a stable source identity.
8. **No unaccounted source content:** every in-scope observation has a disposition and source lineage.
9. **No legacy stage dependency:** V1 does not call legacy pipeline stages or use legacy PageLayout as its internal model.
10. **No dual canonical authority:** V1 is the sole target canonical model; legacy is read only during migration.

## 7. Proposed package boundaries

Exact filenames are implementation choices, but responsibilities must remain separated. A proposed layout:

```text
src/learning_platform/pipeline/v1/
    __init__.py
    contracts.py                 # Pipeline run/profile/result contracts
    runner.py                    # orchestration only
    source/
        session.py               # verified source lifecycle and identity
        capture.py               # one-pass capture coordination
        profile.py               # versioned PyMuPDF API/flags profile
        observations.py          # immutable source observation types
        archive.py               # immutable source mould/archive
        index.py                 # deterministic source/cross-view index
    pdf/
        mapper.py                # PyMuPDF -> source observations / V1 mapping
        geometry.py              # coordinate-space/transform operations
        qualification.py         # runtime and capability qualification
    interpretation/
        workspace.py             # hypotheses and accepted decisions
        ordering.py              # distinct sequences and order assessments
        grouping.py              # grouping/continuity assessments
        geometry.py              # measured spatial relationships
        dispatch.py              # bounded specialist delegation
        specialists/
            text.py
            equation.py
            table.py
            figure.py
            drawing.py
    canonical/
        builder.py               # sole V1 node/tree construction boundary
        reconcile.py             # source inventory -> canonical dispositions
        certify.py               # invariants and certification
    persistence/
        snapshot.py              # V1 immutable serialization/reload
```

This is a responsibility map, not authorization to create every module up front. Begin with the smallest cohesive vertical slice. Keep format-neutral canonical assembly separate from the PDF adapter. Avoid a large framework before a qualified use case requires it.

## 8. V1 model and mapper as first implementation steps

### Step 0 — Freeze and qualify the V1 contract/model

Audit `models/v1/document.py` against the canonical contract and SD-01..SD-04. Confirm or close, before relying on the model:

- stable document identity and deterministic snapshot-local node identity;
- typed source evidence/provenance links and transformation lineage;
- source disposition and capture/coverage/failure status;
- explicit relationship vocabulary beyond parent/child and reading order;
- character-level identity/evidence access without forcing every character into a canonical content node;
- text composition capable of preserving inline equations and ordered mixed content;
- recursive list-item/table-cell content requirements from the contract;
- coordinate-space and transform references, including rotated/unrotated/display/pixel frames;
- serialization round-trip and schema evolution policy.

Reuse the existing content types where they satisfy the contract. Add typed contracts only for real gaps. Avoid storing required invariants in arbitrary `metadata` dictionaries.

### Step 1 — Establish the mapper as the V1 source adapter

Move/rehome the existing mapper into the V1 package boundary without copying its mapping logic. Freeze its current output with golden fixtures and current mapper tests. Then evolve its interface so it accepts the source session/capture profile and emits the immutable source mould, plus the mapper's existing direct V1 projection only where that projection remains useful.

The mapper is responsible for facts and source addresses, not for semantic reading order or final canonical hierarchy. Keep source-observation mapping distinct from canonical semantic construction. Where the existing mapper currently creates canonical nodes directly from text blocks, separate that projection from the raw observation mapping so Pipeline V1 can interpret from the mould without losing the original observations.

**Important distinction:** the existing mapper and V1 model are present in the repository, but that does not mean the new pipeline is implemented. The first steps are qualification, contract completion, and making the mapper a clean V1 package boundary—not simply importing the legacy pipeline's mapper and declaring the new pipeline done.

## 9. Initial vertical slice

After Steps 0 and 1 are approved, the first end-to-end slice should be deliberately narrow:

- one unrotated, text-only PDF page with ordinary prose and mixed font spans;
- one source session and explicit extraction profile;
- rawdict source mould preserving block/line/span/character boundaries and source order;
- dict/words cross-view observations where supported;
- a minimal interpretation that preserves source grouping and does not infer extra spaces or paragraph boundaries;
- a V1 canonical paragraph representation with exact source references and deterministic ID;
- source-to-canonical reconciliation and certification;
- deterministic serialization/reload equality.

Then expand in risk order: character anomalies/ligatures and multi-code-point values; multiple columns and competing order; rotated/cropped/vertical/bidirectional text; geometry and baseline; paragraph splits/joins; equations and inline math; tables and cell content; figures/images/drawings; links/annotations/widgets/TOC; OCR and unsupported capability cases.

The first slice is not a reason to discard other source observations. Even when the semantic slice is text-only, the capture profile and source mould must account for all required observation families and explicitly record unimplemented/unsupported interpretation capabilities.

## 10. Legacy boundary and future production integration

The development-phase rule in §1.1 governs all Pipeline V1 implementation work:

- The legacy `pipeline/document/` implementation is reference material only. It is not a runtime dependency, compatibility target, or source of required behavior.
- Pipeline V1 must not contain compatibility adapters, shims, dual implementations, fallback branches, or old-contract support solely to keep earlier V1 development code working.
- No migration, backfill, archive converter, snapshot bridge, or legacy V1 reader is required for development-only artifacts or data.
- A change to a V1 contract is made directly. Update all affected V1 producers, consumers, tests, fixtures, and documentation together; remove the superseded implementation.
- Comparing a new V1 result with legacy output may be used as diagnostic research only where it provides independent evidence. It must not constrain V1 behavior or preserve legacy defects.
- Future Book/API/persistence integration is a separate phase. If actual production consumers or persisted production records then require compatibility, define the smallest justified boundary in that integration design. Do not pre-build it into Pipeline V1.

The end state of this development effort is one coherent V1 pipeline and one authoritative CanonicalDocument contract, not a V1 implementation carrying its own development history as compatibility baggage.

## 11. Testing and qualification strategy

### Model tests

- graph/root/parent/child invariants, cycles and disconnected nodes;
- stable IDs across same-run retries and deterministic serialization;
- schema version compatibility and reload;
- typed content nesting, mixed inline composition and relationship targets;
- source-address uniqueness and documented identity scope;
- coordinate-space consistency and explicit transformations;
- source disposition cardinality and provenance validation.

### Mapper/capture tests

- exact rawdict character values and hierarchy, including combining/multi-code-point values, ligatures, unknown mappings and non-text marks;
- dict/rawdict/words alignment and non-alignment without destructive fallback;
- extraction order, text trace, bboxlog/paint order and page-layout order kept separate;
- page boxes, rotation, crop offsets, unrotated MuPDF geometry, PDF user space and rendered pixel transforms;
- image resource versus occurrence, drawings, tables, links, annotations, widgets and TOC;
- explicit extraction flags, runtime version, API outcome and failure semantics;
- stable source addresses and reproducibility under retry.

### Interpretation/canonical/reconciliation tests

- source hierarchy preserved when no transformation is required;
- every split/join has complete source inputs, output references and reason;
- no inserted spaces or boundaries from geometry-only heuristics;
- no unsupported global reading order;
- ambiguous baseline/superscript/subscript remains unresolved;
- table ownership and cell content preserve nested text/equations without duplication;
- every source observation has an allowed disposition;
- failures are not reported as empty success;
- no source observation silently disappears or becomes duplicated canonical text.

### Corpus qualification

Use both synthetic controlled PDFs and real representative PDFs. For each fixture retain source bytes/hash, PyMuPDF/MuPDF versions, extraction profile, expected source observations, independent visual inspection where needed, known ambiguity and accepted disposition. Include negative cases, not just happy-path documents. A capability is not considered supported merely because the API returns a value; it must pass its specific behavioral qualification.

## 12. Operational and reliability requirements

- Process verified immutable source bytes and record their digest.
- Open and close PyMuPDF resources deterministically; avoid unbounded page/document concurrency.
- Make stages idempotent using source digest, profile/version and stable source addresses.
- Persist immutable capture/mould artifacts before expensive interpretation where the operational design requires restartability.
- Distinguish complete, partial, unsupported, unavailable and failed capture/interpretation outcomes.
- Bound specialist recursion, memory, CPU and per-page/document processing time.
- Keep diagnostics and reconciliation results queryable without making them part of student-facing content.
- Snapshot writes are immutable; selected snapshot/run publication remains transactional and compare-and-swap protected.
- A retry with identical source/profile/versions must reproduce stable identities and canonical digest.

## 13. Alternatives considered

| Alternative | Decision | Reason |
|---|---|---|
| Refactor legacy stages in place and call it V1 | Reject | Carries forward assumptions, data shapes and coupling that caused the source-fidelity problem. |
| Replace pipeline with direct mapper output | Reject | Mapper records source facts but does not perform evidence-backed semantic interpretation, bounded specialist processing or full source accounting. |
| Build a second independent parser and duplicate PyMuPDF mapping | Reject | Duplicates source semantics and creates competing mappings. |
| Build source mould first, then independent interpretation and V1 canonical assembly | Adopt | Makes source evidence immutable, preserves uncertainty and makes every semantic transformation auditable. |
| Keep legacy and V1 as co-equal canonical writers | Reject | Creates split-brain ownership, divergent IDs and ambiguous downstream truth. |

## 14. Risks and decisions to close before implementation

1. **V1 model completeness:** the current model aliases legacy `ContentBlock` types and does not yet visibly encode all evidence/certification requirements. Decide which additions are required in the V1 contract before implementation.
2. **Mapper boundary:** decide whether the mapper emits source observation contracts only, or both source mould and a reference canonical projection. The recommended boundary is source observations first; canonical builder owns semantic nodes.
3. **Character evidence persistence:** decide which character-level observations live in the immutable source archive versus inline canonical node provenance, while preserving efficient student review.
4. **Source identity:** define run/document/source digest identity inputs and stability scope for provider positions, paint sequence and resource occurrences.
5. **Capture profile:** resolve PyMuPDF version/API/flags qualification; do not treat the existing dependency range as proof of a single qualified runtime.
6. **Evidence retention:** define archive size, binary asset storage, retention and reload guarantees.
7. **Consumer cutover:** inventory every persistence/API/Book/Resource consumer of legacy model fields and snapshot serialization before choosing migration details.
8. **Parser2:** decide whether it is retired, kept as a separately named semantic adapter, or brought under the shared V1 source capture boundary.
9. **Capability gates:** table topology, equations, images/drawings, OCR and visual adjudication need separate qualification; a narrow initial slice does not imply broad support.

## 15. Implementation authorization and phase boundary

This document defines the target and a proposed sequence. It does not start the implementation phase and does not authorize production changes.

Before implementation begins, approve:
- the V1 model contract delta and model test plan;
- the mapper re-homing/API contract and mapper golden-test plan;
- the source capture profile and source mould schema;
- the first vertical slice and qualification fixtures;
- the persistence/consumer migration inventory and cutover gates.

The implementation phase is complete only when V1 is the sole canonical producer, legacy canonical writes and runtime pipeline paths are retired, all supported source observations have explicit dispositions, and the V1 contract is validated through persistence reload and downstream consumption.

## 16. Source files and designs reviewed

**Solution/design inputs**
- `docs/chatgpt/designs/canonical-document-contract-v1.md`
- `docs/chatgpt/ideas/solutions/sd-01-character-extraction-and-identity.md`
- `docs/chatgpt/ideas/solutions/sd-02-text-ordering-and-reading-sequence.md`
- `docs/chatgpt/ideas/solutions/sd-03-text-grouping-and-continuity.md`
- `docs/chatgpt/ideas/solutions/sd-04-text-geometry-and-baseline-reconstruction.md`
- `docs/chatgpt/ideas/solutions/SD-11-pymupdf-capture-api-and-flags.md`
- `docs/chatgpt/ideas/solutions/pd-00-page-level-source-information-and-observation-context.md`

**Repository baseline**
- `src/learning_platform/models/v1/document.py`
- `src/learning_platform/pipeline/document/mapper/pdfmapperpmp_to_cd_mapper.py`
- `src/learning_platform/pipeline/document/mapper/__init__.py`
- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/verify.py`
- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/pagewise/worker.py`
- `src/learning_platform/models/document.py`
- `src/learning_platform/stages/parser2/docling_pymupdf_adapter.py`

**Status note:** This deliverable changes design documentation only. It does not create or modify Pipeline V1 production modules, model code, mapper code, tests, migrations, or runtime configuration.
