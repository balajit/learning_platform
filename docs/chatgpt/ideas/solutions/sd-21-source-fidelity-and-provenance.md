# PD-21 — Source Fidelity and Provenance

> **Solution Design — 2026-12-06**
>
> Preserve an auditable chain from the exact PDF bytes and revision examined, through source observations and derived evidence, to every reconstructed element and relationship. Fidelity is evaluated against source evidence; provenance records how each result was obtained. Neither a plausible reconstruction nor a valid document signature substitutes for the other.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-21 — Source Fidelity and Provenance |
| Group | Cross-cutting reconstruction integrity (PD-20–PD-22) |
| Status | Solution design complete for source identity, source addressing, preservation, lineage, fidelity assessment, and validation requirements; source-corpus qualification and empirical validation remain open |
| Evidence baseline | Current PyMuPDF source-observation capture model described by PD-00; PDF Association forensic guidance; W3C PROV; PREMIS; C2PA; PDF text-extraction research |
| Implementation | Design only. This document does not authorize production implementation or changes to the observation exporter. |

## 1. Problem context and evidence boundary

PDF reconstruction transforms a source whose primary purpose is reliable visual presentation into a representation organized around characters, words, lines, paragraphs, equations, tables, figures, and relationships. Those reconstructed units do not necessarily exist as corresponding semantic objects in the PDF. A paragraph may be assembled from several spans; a table cell may combine text and drawing evidence; an OCR transcription may be derived from pixels rather than a text layer; and a reconstructed relationship may connect source observations that are discontiguous in the source.

PD-21 establishes how to preserve the evidence chain across these transformations. It does not decide the semantic structure owned by text, notation, table, figure, or layout problems. It requires those owners to retain enough source identity and lineage for their decisions to be independently inspected and challenged.

**A reconstructed element is not source-faithful merely because its text looks correct.** Fidelity includes the identity and content of the source evidence, its spatial and ordering context, the transformations applied, the relationships introduced, and the information that could not be retained or established.

### 1.1 Distinctions that must remain separate

1. **Source identity:** which exact byte sequence was examined. A filename, title, URL, or document metadata record is not a unique identity.
2. **Revision identity:** which logical PDF revision and object state were examined. A PDF may contain incremental updates; the current visible document and earlier signed or unsigned revisions can differ.
3. **Source observation:** what a particular parser, API, renderer, or reviewer directly observed, with its method and context.
4. **Source address:** where the evidence came from, at the strongest address granularity actually available. A page and bounding box are not equivalent to a PDF object or content-stream operator address.
5. **Reconstruction lineage:** which observations and prior derived results contributed to a reconstructed element or relationship, and which activity produced it.
6. **Fidelity assessment:** how well the reconstructed result preserves the source information relevant to its declared purpose.
7. **Authenticity / integrity:** what can be established about byte integrity, signed revisions, signer identity, or asserted editing history. These are not established by reconstruction provenance alone.

A SHA-256 digest identifies a byte sequence for comparison; it does not establish who authored it, whether it is authoritative, whether it is the latest intended version, or whether its content is true. A valid PDF signature establishes a cryptographic result within its signed byte range and validation context; it does not prove that every visible element in a later revision was signed, nor that a reconstruction is faithful.

### 1.2 Ownership boundaries

- **PD-00:** source/document identity, page identity, page geometry, coordinate spaces, transformation context, and capture context.
- **PD-01–PD-19:** source observations and domain-specific reconstruction claims, including text, notation, tables, figures, graphics, and layout.
- **PD-20 / SD-20:** ambiguity, competing interpretations, confidence semantics, abstention, and review disposition.
- **PD-21:** source addresses, immutable observation preservation, derivation lineage, source-fidelity assessment, and traceability across all reconstruction owners.
- **PD-22:** completeness, omissions, unsupported reconstruction, and information loss.
- **Document representation:** carries the accepted or qualified reconstructed content together with the provenance references needed by consumers.

PD-21 must not duplicate every domain-specific observation or re-implement each owner's reconstruction rules. It defines common evidence and lineage obligations that each owner can satisfy using its own observation types.

## 2. Evidence model and source-address hierarchy

### 2.1 Evidence classes

| Class | Meaning | Examples | What it can establish |
|---|---|---|---|
| **SOURCE_BYTES** | Exact original file bytes identified by a cryptographic digest | Original PDF byte sequence and byte length | Exact byte identity when the bytes are available for recomputation |
| **PDF_REVISION** | A specific logical revision or signed byte-range state | Incremental update boundary, cross-reference/trailer state, signed ByteRange | Which revision/object state is under examination, subject to parser and signature validation |
| **PDF_OBJECT** | A source-level PDF object or stream address | Indirect object number and generation, stream identity, resource reference | Object-level origin where the PDF structure exposes a stable address |
| **SOURCE_PAGE** | A page within a particular source revision | Zero-based page index, page label, page-tree/object reference | Page identity in the identified source; page labels alone are not unique |
| **SOURCE_REGION** | A spatially bounded region in a named page coordinate space | Bounding box, quad, polygon, coordinate-space identifier | Spatial localization, not necessarily a unique underlying PDF object |
| **API_OBSERVATION** | An observation returned by a named extraction API and method | rawdict character at a particular block/line/span/character path; text trace record; drawing item | What that API reported under the recorded capture context |
| **RENDER_OBSERVATION** | A reproducible rendering of the source page or region | Rendered page/region image, renderer/version, matrix/DPI, colorspace and options | Visible appearance under the recorded rendering configuration |
| **DERIVED_EVIDENCE** | A deterministic or heuristic transformation of one or more observations | Normalized geometry, grouped line, candidate table cell, merged text run | The derived result and its dependency set; not a new independent source fact |
| **REVIEW_EVIDENCE** | A documented human inspection or adjudication | Visual comparison, manually confirmed glyph, accepted relationship | A scoped review decision, not an unqualified assertion of source truth |
| **EXTERNAL_EVIDENCE** | Information from outside the PDF | Publisher copy, authoritative metadata, externally supplied transcription | Corroboration only within the external source's own identity and authority |

Evidence classes describe origin, not quality ranking. For example, a direct API observation can be wrong or incomplete; a visual observation can be ambiguous; and a tagged structure entry can be malformed or inconsistent with visible content.

### 2.2 Source-address hierarchy

Use the strongest available address without fabricating a more precise one:

1. **Byte address:** source digest plus byte offset/range, where meaningful and actually known.
2. **Revision/object address:** revision identifier plus indirect object number/generation, stream or resource reference, and relevant object path.
3. **Page address:** source identity plus page index, page label as supplementary context, and page object reference if available.
4. **Observation address:** page address plus API/method and stable path within the captured observation (for example, block/line/span/character indices or text-trace sequence number).
5. **Geometric address:** page address plus coordinate-space identifier and region geometry.
6. **Visual address:** page address plus render identity/configuration and pixel-region coordinates.

These addresses are complementary, not interchangeable. A text character extracted from a content stream may have no direct one-to-one PDF indirect-object address. Its observation address and geometric address remain useful, but must not be presented as an object-level source address.

For PyMuPDF-derived observations, preserve original API indices and source values as returned. Where an API exposes a character, span, block, drawing sequence number, image xref, or other identifier, retain it with the API/version context. Do not assume that indices are stable across different extraction methods, PyMuPDF/MuPDF versions, repaired documents, or changed source revisions.

### 2.3 Addressing reconstructed elements

Every reconstructed element and material relationship must reference one or more source evidence addresses. A single source address may support several reconstructed elements, and one reconstructed element may be supported by multiple discontiguous source addresses.

| Reconstructed item | Minimum source linkage | Additional linkage when available |
|---|---|---|
| Character / glyph | Source identity, page, originating observation method and character observation address | Font/resource identity, glyph ID, text-trace sequence, content-stream/object address |
| Word / text run | All contributing character/span observation addresses, with contribution order | Source regions, gaps, inserted/removed separator decisions |
| Line / paragraph | Constituent source text addresses and their source order | Discontiguous regions, column/region memberships, layout relationships |
| Equation / notation construct | All source character and drawing/image observations used | Baseline/geometry evidence, structure-tree/marked-content links |
| Table / cell | Source region plus every contributing text/drawing/image observation | Cell boundary evidence, row/column topology, split/merged/discontiguous source regions |
| Figure / panel / label | Source image/drawing/text observations and source regions | Xrefs, form XObject/resource references, clipping and transformation context |
| Relationship | The addresses of both endpoints and the evidence supporting the relationship | Competing/contradicting evidence and the rule or review that established it |

A page number plus a bounding box is an acceptable coarse locator when stronger source addressing is unavailable. It is not sufficient to claim exact object-level traceability.

## 3. Solution set

### 3.1 PD-21-S1 — Immutable source identity and revision context

**Purpose:** Establish the exact source artifact and the PDF revision context against which observations and reconstruction claims were produced.

**Approach:**

- Identify the source file by a cryptographic digest over the exact original bytes (SHA-256 is the required baseline), byte length, and media type/format identification. Preserve the submitted filename and other names as descriptive metadata only.
- Treat each distinct byte sequence as a distinct source artifact, even if filenames, metadata, or visible pages are identical.
- Preserve the capture-run identity separately from source identity. A second extraction of the same bytes with a different library version or method is a new observation activity, not a new source artifact.
- Record the PDF header version and the effective version information reported or derived for the examined revision, without treating the declared version as proof of conformance.
- Record document repair/recovery indicators, encryption/access status, page count, and any parser warnings or errors that affect interpretation.
- Where revision history is available or relevant, identify incremental updates and the revision boundary used for each observation. Do not flatten or rewrite the original before source evidence has been captured.
- For signed PDFs, distinguish the current file, each signature's covered byte range, the revision represented by that byte range, cryptographic validation result, certificate/path and revocation/timestamp validation context, and changes after signing. A signature's validity must not be generalized to the entire current file when later bytes are outside its signed range.
- Preserve the original bytes as the comparison authority for the duration of the reconstruction workflow. Derived, repaired, normalized, decrypted, or rendered derivatives are separate entities linked to the source by an explicit activity.

**Inputs:** Original PDF bytes; file identity and ingestion context; PDF parser document properties; revision/cross-reference/signature observations when available.

**Outputs:** Source artifact identity; capture-run identity; revision inventory or explicit revision-inspection limitation; integrity and signature assessment references.

**Relationships:** Foundational dependency for every PD-21 solution and all PD-00/page-content observations.

**Assumptions and hypotheses:** The current observation capture records a source SHA-256 and selected document properties. It is not yet established that it records a full revision inventory, per-revision object state, or signature validation evidence.

**Trade-offs:** Full forensic revision/signature inspection is more expensive than recording a file hash and ordinary document metadata. It is required only when revision history, signature status, or evidentiary authenticity is in scope; the source hash and capture context remain required for all documents.

**Status:** Candidate design; corpus qualification remains open.

### 3.2 PD-21-S2 — Lossless source-observation preservation and address mapping

**Purpose:** Ensure observations remain inspectable after reconstruction groups, reorders, transforms, filters, or classifies them.

**Approach:**

- Preserve the captured source observations as an immutable evidence layer. Do not rewrite original character values, original coordinates, extraction order, font properties, drawing paths, image references, or source identifiers to match reconstructed output.
- Give each captured observation a stable identity within its source artifact and capture run. The identity must include the observation family and source address; a bare list index without its parent context is insufficient.
- Preserve exact raw values alongside any normalized or transformed values. Examples include original bbox and normalized bbox; original character sequence and reconstructed reading sequence; original coordinate frame and transformed coordinate frame.
- Keep source order, geometric order, reconstructed reading order, and semantic grouping as distinct relations. A reconstructed paragraph may reference source observations in an order different from their extraction order, but must not overwrite that order.
- Maintain explicit contribution mappings for groupings and transformations. Mapping must support one-to-many, many-to-one, and many-to-many relationships, including discontiguous source regions.
- For each output component, record whether its content is copied, reordered, normalized, synthesized as a separator/boundary, corrected, omitted, or inferred. Any inserted content must be explicitly marked as derived and must not masquerade as source text.
- If a source observation cannot be retained, identify the limitation and preserve the strongest available reference to its original capture artifact. Never silently replace unavailable raw evidence with a reconstructed value.

**Inputs:** PD-00 source/page envelope; rawdict/dict/words/blocks, text trace, drawings, image observations, fonts, links, annotations, bbox logs, and other captured observation families as available.

**Outputs:** Immutable observation identities; source-address references; contribution mappings; original/derived value pairs; explicit transformation dispositions.

**Relationships:** Complementary to every domain-specific reconstruction solution. Depends on PD-00 for source/page/coordinate context and on owning PDs for observation semantics.

**Assumptions and hypotheses:** Current exporter captures multiple overlapping views of text and page content. The identity and overlap semantics across those views require qualification; the same source glyph appearing in rawdict and text trace must not be treated as two independent source characters.

**Trade-offs:** Retaining original observations and explicit mappings increases artifact size. This is preferable to losing the ability to explain or verify reconstruction decisions. Deduplication may be used for storage only when it preserves each original observation address and the relationship between views.

**Status:** Candidate design; mapping rules require source-corpus validation.

### 3.3 PD-21-S3 — Derivation and transformation lineage

**Purpose:** Explain how each reconstructed element and relationship came into existence.

**Approach:**

Represent lineage as a directed acyclic derivation graph:

- **Entities:** source artifact, source revision, page context, captured observation, rendered evidence, derived feature, candidate claim, accepted reconstructed element/relationship, and emitted representation.
- **Activities:** capture, extraction, rendering, normalization, grouping, ordering, classification, relation inference, correction, review, validation, and emission.
- **Agents:** software/library and version, configured processing method, and human reviewer or external authority where applicable.

Each activity records its inputs, outputs, activity type, execution time, software/tool identity and version, relevant options/configuration, and outcome. Each derived entity identifies the activity that generated it and the entities it used. Where a transformation is nondeterministic or model-assisted, record the model/provider/version and the relevant prompt/configuration or a stable reference to it, subject to security and data-retention constraints.

The lineage graph must answer:
- Which exact source artifact and revision support this output?
- Which observations contributed to it?
- Which transformation or decision produced it?
- Which configuration, software version, and responsible agent participated?
- Which source observations were excluded or contradicted?
- Which later transformations depend on this result?

Use W3C PROV's Entity, Activity, Agent, Usage, Generation, Derivation, and Association concepts as a conceptual interoperability model. Do not require a full generic PROV engine or adopt the entire ontology when a compact typed lineage record is sufficient. PREMIS provides a complementary preservation-oriented vocabulary for Objects, Events, and Agents, particularly for recording fixity and preservation events.

**Inputs:** Observation and evidence identities; transformation outputs; processing configuration; tool/agent identities; review records.

**Outputs:** Lineage edges and activity records; traceable references from output elements to source observations; provenance bundle/version for a reconstruction result.

**Relationships:** Consumes outputs from S1 and S2 and is used by all reconstruction owners and downstream consumers.

**Assumptions and hypotheses:** Stable source and observation identities are prerequisites. The exact granularity of activity records should be chosen to explain meaningful transformations without creating a separate provenance event for every trivial in-memory operation.

**Trade-offs:** A lineage graph is more expressive than a flat list of source references, but a graph can become expensive if every internal operation is recorded. Record semantically meaningful transformations and retain direct observation references; do not log incidental execution mechanics.

**Status:** Candidate design; lineage granularity and serialization remain to be qualified.

### 3.4 PD-21-S4 — Source-fidelity assessment and discrepancy accounting

**Purpose:** Make fidelity assessable without collapsing different kinds of correctness into a single opaque score.

**Approach:**

Assess fidelity at the level of the reconstructed claim or element, with dimensions applicable to its type:

- **Content fidelity:** source character/value preservation, including glyph/Unicode discrepancies, omissions, additions, substitutions, and corrections.
- **Geometric fidelity:** preservation of original geometry and explicit identification of transformed coordinate frames, clipping, scaling, and region approximation.
- **Ordering fidelity:** preservation of source extraction order and explicit derivation of any reading or semantic order.
- **Structural fidelity:** traceability of group membership, hierarchy, topology, and relationships to source observations.
- **Context fidelity:** preservation of page identity, orientation, page boxes, visibility/rendering context, and relevant document/revision context.
- **Transformation transparency:** whether all meaningful normalization, grouping, reordering, correction, and inference steps are identified.
- **Evidence coverage:** whether the source modalities and regions needed to assess the claim were actually observed.

Do not compute a universal weighted fidelity score. A high text-content match cannot compensate for a wrong page, an incorrect table-cell assignment, missing superscript, or unrecorded post-signature revision. Where a numeric metric is useful for a specific qualified task, define its denominator, matching rules, tolerance, applicability population, and independently measured limitations.

For each discrepancy, record the affected output, source address, discrepancy type, observed source value, reconstructed value, disposition, and rationale. Dispositions include preserved, normalized with mapping, reordered with mapping, corrected with separate source value, inferred, omitted, unavailable, contradicted, and unresolved.

Fidelity assessment is distinct from PD-20 confidence. Fidelity asks what source information and transformations are preserved; confidence asks how strongly evidence supports a particular claim. A fully traceable inference may remain ambiguous. A directly observed value may be faithfully preserved while the original PDF itself contains an error.

**Inputs:** Source observations; reconstruction outputs; contribution mappings; rendering/review evidence; PD-20 claim and uncertainty assessments; PD-22 completeness findings.

**Outputs:** Dimension-specific fidelity assessments; discrepancy records; explicit limitations and qualified acceptance decisions.

**Relationships:** Cross-cutting consumer of all source/reconstruction owners; complements PD-20 and PD-22 without replacing them.

**Assumptions and hypotheses:** Fidelity dimensions and applicable tests vary by content type. The exact metric set must be validated against the corpus rather than imposed as a universal numeric rubric.

**Trade-offs:** Qualitative, dimension-specific assessment requires more explicit reasoning than a single score. It prevents a misleading score from hiding a material loss in one dimension.

**Status:** Candidate design; empirical thresholds and task-specific metrics remain open.

### 3.5 PD-21-S5 — Provenance-preserving correction and review

**Purpose:** Permit corrections and human adjudication without rewriting source evidence or erasing earlier decisions.

**Approach:**

- Treat a correction as a new derived assertion linked to the original observation and the activity that produced the correction.
- Preserve the original extracted/OCR value, corrected value, source region, correction rationale, evidence inspected, and reviewer/model identity.
- Distinguish a correction of extraction error from a semantic interpretation or normalization. For example, changing a misdecoded glyph is different from expanding an abbreviation or correcting an apparent author typo.
- Retain prior claims and their dispositions when a later claim supersedes them. Mark supersession explicitly; do not mutate the earlier record so the decision history disappears.
- Record review scope: exact page/region/elements, render configuration if visual evidence was used, evidence classes inspected, reviewer identity/role, timestamp, decision, and remaining limitations.
- Where independent reviewers disagree, preserve both adjudications and the unresolved state. Do not silently choose the latest or majority answer without an explicit decision rule.

**Inputs:** Source observations; candidate reconstruction claims; rendered evidence; PD-20 ambiguity groups; review instructions and reviewer actions.

**Outputs:** Versioned correction/review assertions; links to original and superseded claims; review activity provenance.

**Relationships:** Complementary to all domain owners and PD-20; consumes evidence but does not take over domain-specific decisions.

**Assumptions and hypotheses:** Review tooling and reviewer identity assurance are not defined by this solution. The record must still preserve enough context to make the decision auditable.

**Trade-offs:** Append-only correction history avoids evidence erasure but can create multiple claim versions. Consumers need a clear current disposition while retaining access to earlier versions.

**Status:** Candidate design; human-review workflow details are out of scope.

## 4. Lifecycle participation

The lifecycle is not necessarily a single linear pass. Provenance is established early, carried through every applicable transformation, and checked again before emission.

| Lifecycle stage | Participation | Available context | Responsibility / processing | Output / evidence | Flow behavior |
|---|---|---|---|---|---|
| **Ingest** | Applicable | Original bytes and submission context | Establish byte identity, byte length, source format, and source artifact identity; preserve original bytes as the authority | Source artifact identity and ingest activity | Capture / pass-through |
| **Segment** | Applicable | Source identity, page context, source observations | Ensure each page/region/observation receives a source-scoped address; preserve raw observation identity | Page and observation addresses | Enrich |
| **Detect** | Applicable | Addressed source observations | Require candidates to retain references to the exact observations that triggered detection; distinguish candidate from source fact | Candidate claim with evidence references | Branch / enrich |
| **Resolve** | Applicable | Candidate claims, observations, alternatives | Preserve contribution maps, transformation records, and links to source addresses as candidates are grouped, ordered, normalized, or related | Derived claims and lineage edges | Transform / branch |
| **Verify** | Applicable | Source evidence, claims, lineage, rendering/review context | Check address resolvability, source identity consistency, preservation invariants, fidelity dimensions, and unresolved discrepancies | Fidelity assessment and verification outcome | Verify / reject / qualify |
| **Emit** | Applicable | Verified/qualified claims and lineage | Emit source references and provenance with reconstructed content; ensure exported values remain traceable to evidence | Provenance-linked reconstruction | Transform / pass-through |
| **Structure** | Applicable | Emitted elements and their source mappings | Preserve source-to-element and element-to-element relationships; do not replace source order with semantic order | Structured elements with contribution maps | Enrich |
| **Attach** | Applicable | Structured content and provenance records | Attach or reference provenance records and source context so consumers can inspect the evidence chain | Attached provenance bundle/references | Attach / pass-through |

### 4.1 Stage invariants

1. No stage may overwrite the original source observations with normalized or reconstructed values.
2. Every material output element and relationship must have resolvable source evidence references or an explicit classification explaining why source evidence is unavailable.
3. Every derived output must identify the activity that generated it and the input entities used.
4. Transformations must preserve the original source address and coordinate-space meaning; transformed geometry must be explicitly identified as derived.
5. Reordering and grouping must not erase source order or source membership.
6. Corrections and supersessions must retain earlier values and decision history.
7. Missing provenance must not be silently repaired by guessing a source address.
8. A provenance verification failure must block an unqualified fidelity claim; it need not erase otherwise useful content, which may be emitted as explicitly unverified if the consuming contract permits it.

## 5. Available inputs and capture limitations

The current PD-00 investigation describes a source-observation exporter that records source SHA-256, file length and metadata; PyMuPDF/Python/platform capture context; document properties; page labels and table of contents; page geometry and coordinate matrices; and multiple observation families including text extraction views, text trace, drawings, image references/placements, page fonts, links, annotations, and bbox logs.

These observations provide a useful basis but do not automatically provide complete source-level provenance.

| Evidence / field | Current baseline status | PD-21 treatment |
|---|---|---|
| Original source SHA-256 and byte length | Captured per PD-00 | Required source identity; verify digest against exact original bytes |
| Original filename and PDF metadata | Captured | Descriptive only; never use as unique identity or proof of authorship |
| PyMuPDF/MuPDF/Python/platform versions and capture time | Captured | Required capture activity context; preserve exact versions and options |
| Document repair and version-count indicators | Captured | Preserve as parser observations; do not infer full revision inventory |
| Page index, labels, boxes, rotation and matrices | Captured | Required page address and coordinate context |
| Text rawdict/dict/words/blocks and text trace | Captured in multiple views | Preserve method-specific identity and source values; investigate cross-view correspondence and duplication |
| Drawings and image references/placements | Captured | Preserve drawing sequence and image xrefs/placement data where available; distinguish image resource from each page occurrence |
| Fonts, links, annotations and bbox logs | Captured | Preserve observation identity and capture errors; establish which relationships/objects are directly exposed |
| PDF indirect object and content-stream operator addresses | Not established as complete in current capture | Do not claim object-level traceability unless separately observed |
| Full incremental revision inventory and per-revision object states | Not established | Required only for revision-sensitive or forensic workflows; otherwise record limitation |
| Signature cryptographic/path/revocation validation | Not established | Do not infer from metadata or presence of signature dictionary |
| Original rendered page/region images and renderer configuration | Not captured in current exporter baseline | Needed for visual fidelity qualification; record renderer/version/options and render identity |
| Embedded file payloads and C2PA manifest validation | Not established | Optional authenticity/provenance evidence; never assume metadata or manifest presence proves validity |
| Stable source-to-reconstruction contribution mapping | Not yet demonstrated by source-observation capture | Required reconstruction output contract across all owners |

The absence of a field from the current capture must be represented as **not captured / unavailable**, not as evidence that the corresponding PDF feature does not exist.

## 6. Failure modes and required handling

| Failure / risk | Why it matters | Required handling |
|---|---|---|
| Same filename, different bytes | Filename-based identity aliases distinct source documents | Identify by exact byte digest; preserve filename only as metadata |
| Same bytes, different capture versions | Results may differ due to parser/API behavior | Keep one source identity and separate capture-run/observation identities |
| Incremental update after signature | Current visible content may differ from signed revision | Identify signed byte range and later revisions; scope signature result to covered bytes |
| Parser repair or malformed xref recovery | Different recovery paths can produce different PDF object models | Record repair/recovery state and warnings; qualify source addresses and reproducibility |
| Multiple extraction views of same glyph | False corroboration and duplicate content | Preserve view identity and cross-view correspondence; do not count correlated views as independent evidence |
| Text has no direct object address | Overclaiming source precision | Use page + API observation path + geometry; label object address unavailable |
| Reconstructed group spans discontiguous regions | One bounding box can include unrelated content or hide gaps | Preserve all constituent source addresses and explicit region list |
| Geometry transformed without coordinate-space identity | Comparisons become invalid or appear precise while being wrong | Preserve original geometry and identify each transform and coordinate space |
| OCR or model correction overwrites raw text | Original recognition error and correction history disappear | Keep raw OCR and correction as separate derived assertions with lineage |
| Metadata conflicts with visible/source structure | Metadata may be stale, edited, misleading, or merely descriptive | Preserve each metadata source and conflict; do not privilege metadata without authority |
| Provenance reference points to missing capture data | Traceability cannot be independently verified | Mark unresolved/unavailable; never synthesize a replacement reference |
| Derived output omits unsupported source content | Consumers may mistake partial reconstruction for complete fidelity | Record omissions and coverage limitations; coordinate with PD-22 |
| Lineage cycle or contradictory supersession | History becomes impossible to interpret | Require acyclic derivation lineage; represent supersession separately from derivation |

## 7. Fidelity and provenance validation

Validation must test observable preservation and traceability, not merely the presence of provenance fields.

| Test family | Required cases | Expected behavioral assertion |
|---|---|---|
| Source identity | Same filename/different bytes; same bytes/different filename; zero-byte/truncated/invalid files | Exact byte identity is stable and descriptive metadata cannot alias source artifacts |
| Capture reproducibility | Same source and same capture configuration; same source with changed library version/options | Source identity remains constant; capture runs remain distinct and differences are attributable |
| Revision awareness | PDFs with incremental updates, signed revisions, and post-signature changes | Each revision and signature scope is distinguished; current-file status is not overstated |
| Address resolution | Page, object, observation, and geometric addresses; missing object-level address | Every emitted address resolves at its declared granularity; unavailable precision is explicit |
| Observation preservation | Characters, spans, text trace, drawings, images, fonts, annotations | Original values, ordering, geometry, and identifiers remain unchanged after reconstruction |
| Cross-view correspondence | Same visible text represented in multiple PyMuPDF views | Duplicate API observations are recognized as correlated views, not duplicated source content |
| Grouping and discontiguity | Paragraph from multiple spans/columns; table cell from text plus drawing; split figure panels | Output maps to every contributing source region and preserves discontiguous boundaries |
| Transformations | Coordinate conversion, normalization, reordering, grouping, correction | Original values remain accessible; every derived value identifies its inputs and transformation |
| Provenance graph | Multi-stage derivation, shared inputs, superseded claim, rejected candidate | Lineage remains resolvable and acyclic; each result can be traced to its original evidence |
| Fidelity discrepancies | Missing, inserted, substituted, corrected, reordered and normalized content | Each discrepancy is classified and accounted for; no unmarked content change is accepted |
| Visual fidelity | Rendered page with crop, rotation, optional content, transparency, clipping | Visual evidence is reproducible under recorded settings and tied to source page/revision |
| Negative/failure paths | Missing source bytes, capture errors, absent page, unavailable render, conflicting evidence | System reports the exact limitation and does not claim full provenance/fidelity |
| End-to-end reconstruction | Representative PDFs through observation, reconstruction, and emission | Each reconstructed element and relationship can be followed back to source evidence and transformations, and independently compared with the original |

### 7.1 Required behavioral assertions

- A source observation's original value, source address, and capture context are unchanged after all downstream transformations.
- For each reconstructed element, the set and order of contributing observations can be recovered.
- For each reconstructed relationship, the evidence supporting the relationship can be recovered independently of the relationship itself.
- A transformed coordinate can be traced to its original coordinate and the exact transform/coordinate spaces.
- An output correction does not destroy the original extracted value.
- A source reference that cannot be resolved causes a provenance qualification failure, not a silent pass.
- A valid signature for an earlier revision is never reported as validation of later unsigned bytes.
- Multiple views derived from the same source content are not treated as independent corroboration.
- A reconstructed result may be useful while remaining qualified or incomplete; provenance does not imply semantic correctness.

Validation status remains **designed, not executed**. Representative fixtures and independently established expected results are required before any solution can be marked empirically validated.

## 8. Relationship to PD-20 and PD-22

| Concern | PD-20 — Structural Ambiguity and Confidence | PD-21 — Source Fidelity and Provenance | PD-22 — Completeness and Information Loss |
|---|---|---|---|
| Primary question | How strongly is a claim supported, and what alternatives remain? | Where did the evidence and result come from, and what transformations occurred? | What relevant source information is missing, unrepresented, or lost? |
| Core output | Claim assessments, alternatives, confidence semantics, abstention | Source addresses, immutable observations, lineage, fidelity/discrepancy assessments | Coverage and loss assessment, omissions, unsupported/inaccessible information |
| Must not claim | Certainty from plausibility or uncalibrated scores | Authenticity or correctness from a traceable chain alone | Completeness merely because emitted structure appears coherent |
| Shared dependency | Exact evidence references | Exact evidence references | Exact evidence references |
| Interaction | Provenance makes evidence inspectable; ambiguity remains explicit | Records provenance and fidelity without resolving unsupported claims | Identifies gaps that reduce fidelity and confidence |

A source-faithful reconstruction can still contain an ambiguous relationship. A fully traceable reconstruction can still omit source content. A complete inventory can still contain an incorrect interpretation. These concerns must remain independently assessable.

## 9. Design decisions and open questions

| ID | Decision / question | Disposition | Rationale / next investigation |
|---|---|---|---|
| D21-01 | Use exact source-byte digest as primary source artifact identity | Decided | Filenames and metadata are mutable and non-unique |
| D21-02 | Keep source artifact identity separate from capture-run identity | Decided | Re-extraction under new tools/configuration must not create a false new source document |
| D21-03 | Preserve source observations immutably and store derived values separately | Decided | Required to inspect and reproduce reconstruction decisions |
| D21-04 | Support one-to-many, many-to-one, and many-to-many contribution mappings | Decided | Grouping and reconstruction can combine discontiguous evidence |
| D21-05 | Use W3C PROV and PREMIS as conceptual references, not mandate full framework adoption | Decided | Reuse established entity/activity/agent and preservation-event concepts without speculative infrastructure |
| D21-06 | Do not define a universal numeric fidelity score | Decided | Fidelity dimensions are not safely interchangeable or compensatory |
| D21-07 | Determine source-address granularity available from each PyMuPDF observation family | Open | Inspect rawdict, text trace, drawings, images, and PDF object access on the seven source PDFs |
| D21-08 | Determine whether revision inventory and signature validation belong in the baseline capture or an optional forensic qualification | Open | Depends on current use cases, source corpus, and evidentiary requirements |
| D21-09 | Establish the minimum rendered-evidence capture needed for visual fidelity | Open | Current exporter does not capture render images/configuration |
| D21-10 | Establish how duplicate/correlated PyMuPDF observation views map to the same source content | Open | Prevent double counting and unstable source addresses |
| D21-11 | Establish lineage granularity and serialization shape | Open | Balance traceability with storage and operational cost |
| D21-12 | Define content-type-specific fidelity metrics and tolerances | Open | Requires independently labeled source cases; no global thresholds assumed |
| D21-13 | Determine whether C2PA manifests or other external attestations occur in the corpus | Deferred pending evidence | C2PA is an optional authenticity/provenance signal, not a prerequisite for ordinary reconstruction; reconsider if source documents contain manifests or consumers require credential validation |

## 10. Research basis and design implications

1. **W3C PROV-DM.** The Entity, Activity, Agent, Usage, Generation, Derivation, and Association concepts provide a well-established way to describe how data was produced and who or what participated. PD-21 adopts these concepts for reconstruction lineage but does not require a general-purpose PROV implementation.  
   https://www.w3.org/TR/prov-dm/

2. **PREMIS 3.0 (Library of Congress).** PREMIS defines preservation metadata around Objects, Events, Rights, and Agents and provides a practical reference for fixity and preservation-event recording. It informs source identity and capture/validation event design, but is not a complete model for fine-grained character-to-source reconstruction mappings.  
   https://www.loc.gov/standards/premis/v3/

3. **PDF Association — Challenges in the forensic analysis of PDF files.** The paper highlights pre-DOM parsing, cross-reference recovery, incremental updates, signature scope, object identity, redundant structures, and implementation differences. These findings justify recording parser recovery context and avoiding unqualified claims that the final viewer state represents every signed or historical revision.  
   https://pdfa.org/challenges-in-the-forensic-analysis-of-pdf-files/

4. **PDF Association — Files inside PDF.** PDF incremental updates can retain earlier object data even when the final visible document no longer exposes it. Ordinary processing may discard or overlook embedded files and other file-like streams. This supports preserving the original bytes and treating rewriting/normalization as a distinct derived artifact.  
   https://pdfa.org/files-inside-pdf

5. **C2PA Technical Specification.** C2PA describes signed provenance assertions and PDF-specific manifest embedding through associated files. It is relevant when such credentials exist, but a manifest must be validated and interpreted within its specification; presence alone is not proof of authenticity. It remains optional for this reconstruction problem.  
   https://spec.c2pa.org/specifications/specifications/2.3/specs/C2PA_Specification.html

6. **Berg, Oepen, and Read — Towards High-Quality Text Stream Extraction from PDF.** The work explains why PDF's display-oriented representation makes reading order and logical structure difficult even for born-digital documents, and discusses layout analysis and character geometry. It supports preserving extraction order and geometric observations separately from reconstructed reading order.  
   https://aclanthology.org/W12-3211/

7. **Bast and Korzen — A Benchmark and Evaluation for Text Extraction from PDF.** The benchmark paper emphasizes that PDF stores positioned characters rather than semantic units such as paragraphs, and that extraction quality varies across tools. This supports source-to-output mappings and task-specific fidelity validation rather than treating one extractor's output as ground truth.  
   https://ad-publications.cs.uni-freiburg.de/benchmark.pdf

## 11. Scope classification

| Classification | Included concerns |
|---|---|
| **Required now** | Exact source identity; capture-run identity; page/observation source addresses; preservation of raw observations; explicit mapping from reconstructed elements and relationships to source evidence; lineage for meaningful transformations; discrepancy and limitation accounting |
| **Extensibility seam** | Revision-aware identity; optional PDF signature validation; rendered-evidence identity; external attestation references; typed provenance export compatible with PROV/PREMIS concepts |
| **Deferred** | Full archival preservation workflow; universal provenance ontology implementation; mandatory C2PA support; global numeric fidelity score; cryptographic signing of every internal reconstruction activity |

The required baseline is the smallest design that prevents source evidence from being overwritten or detached from reconstructed output. Revision forensics, external attestations, and archival workflows should be expanded only when source cases or consumer requirements demonstrate the need.

---

**Design conclusion:** PD-21 is satisfied at the design level only when the reconstruction can explain, for every material output element and relationship, the exact source artifact and page, the strongest available source address, the observations used, the transformations applied, and any fidelity limitation. Where that chain cannot be established, the result must remain explicitly qualified rather than being presented as fully source-faithful.
