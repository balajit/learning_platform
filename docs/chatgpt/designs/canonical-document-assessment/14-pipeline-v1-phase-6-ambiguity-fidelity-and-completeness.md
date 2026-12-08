# 14 — Pipeline V1 Phase 6: Structural Ambiguity, Source Fidelity and Completeness

**Status:** Architecture/design proposal — not implementation authorization  
**Branch:** `feat/dev_canonical_model_impl`  
**Inputs:** SD-20 Structural Ambiguity and Confidence; SD-21 Source Fidelity and Provenance; SD-22 Completeness and Information Loss; Canonical Document Contract v1; Pipeline V1 architecture (Part 09); Phases 2–5 (Parts 10–13)  
**Scope:** Cross-cutting evidence assessment, claim-level uncertainty, source-to-canonical provenance, preservation, identity-level accounting, profile-relative validation and certification.

---

## 1. Executive decision

Phase 6 establishes the integrity controls that every Pipeline V1 capability must satisfy. It does not add another content family or a second reconstruction engine. It defines how the pipeline records what it observed, what it inferred, how strongly the evidence supports each claim, what happened to every in-scope source item, and whether the final canonical snapshot satisfies a declared qualification profile.

**Decision:** implement SD-20, SD-21 and SD-22 as three coordinated but independently owned concerns over the single immutable Phase 1 source mould and the existing Canonical Document evidence/provenance/completeness contracts:

1. **SD-20 — structural ambiguity:** claim-level evidence assessments, explicit competing alternatives, dependency-aware uncertainty, qualitative confidence semantics, review and abstention.
2. **SD-21 — source fidelity and provenance:** immutable preservation of original observations, honest source locators, exact canonical bindings and auditable transformations.
3. **SD-22 — completeness and information loss:** authoritative inventory coverage, identity-level reconciliation, explicit terminal dispositions and separate certification gates.

These concerns are cross-cutting policies and contracts, not three new pipeline branches. Phase 2 table processing, Phase 3 graphical reconstruction, Phase 4 notation processing and Phase 5 page layout/relationships remain the owners of their domain-specific claims. Phase 6 supplies the common integrity rules they must follow and the shared reconciliation/certification boundary that validates their outputs.

**Governing rule:** preserve first, interpret explicitly, retain alternatives when evidence cannot decide, account for every authoritative source item, and certify only what the declared profile actually proves.

| Design | Responsibility | Must not become |
|---|---|---|
| SD-20 | Claim-level uncertainty, alternatives, evidence assessment, abstention and review | A universal confidence score or replacement specialist |
| SD-21 | Source identity, immutable observations, source references, transformations and canonical bindings | A second source archive or forensic PDF-authentication system |
| SD-22 | Coverage, source inventory reconciliation, information-loss findings and profile-relative certification | A parallel completeness engine or percentage score |
| Existing capture/archive | Authoritative initial source evidence and immutable assets | A second extraction pass or mutable working tree |
| Existing canonical contract | Source dispositions, bindings, transformations, CompletenessReport and snapshot rules | An undocumented metadata convention |
| Canonical builder/reconcile/certify | Canonical projection, exact accounting and validation | A source reader or semantic guesser |

Phase 6 is a prerequisite for declaring Phases 2–5 production-qualified. It does not require every ambiguity to be resolved: a faithful system must be able to abstain and still preserve the source.

## 2. Scope and non-goals

### In scope

- A shared evidence vocabulary and evidence references for claims across all specialist owners.
- Claim-level ambiguity for identity, membership, boundary, topology, order, semantic role, relationship, transcription/value and completeness.
- Explicit alternative sets, partial support, conflicting evidence, unknown candidate space and scoped ambiguity blast radius.
- Distinction between direct source observations, visual review, structural source evidence, derived observations, inferred relationships and external references.
- Evidence quality dimensions and dependency/independence relationships.
- Qualitative evidence levels and claim-assessment dispositions; numeric confidence only after task/population-specific calibration.
- Targeted review packets, abstention and bounded re-examination.
- Immutable source mould/archive as the authoritative captured evidence record.
- Source/extraction identity, source digest, page/element/native locator, coordinate context, capture profile, producer/version and locator-strength limitations.
- Exact source-to-canonical bindings and meaningful transformation provenance.
- Content, geometry, order/continuity, structure/ownership and traceability fidelity assessments.
- Capture, preservation, projection and certification completeness, with contract-level capture/projection/structural/reconciliation/certification status dimensions kept distinct.
- Authoritative source inventories and family-specific terminal accounting units.
- Exactly-one-terminal-disposition reconciliation for each authoritative inventory item, with explicit family-specific cardinality.
- Findings that identify the affected source identity, processing stage, canonical target, disposition and reason.
- Certification profiles, mandatory/optional facets, unsupported/unavailable outcomes and qualification evidence.
- Deterministic serialization, archive reload, snapshot persistence and Book projection validation.
- Cross-phase implementation sequencing, test fixtures, migration and operational observability.

### Explicitly out of scope

- Replacing source capture, mapper, immutable archive, extraction evidence models or specialist processors.
- Re-running PyMuPDF to create a second source template or independent completeness inventory.
- A universal probabilistic confidence score, heuristic voting framework or machine-learning calibration service.
- A universal ambiguity-resolution engine that takes ownership away from table, figure, notation, text, layout or relationship specialists.
- A general-purpose provenance graph, event-sourcing system, forensic audit trail or PDF object-history reconstruction.
- A second canonical tree, second raw-evidence store, second source-disposition vocabulary or parallel completeness report hierarchy.
- Treating every PDF object, API projection or geometric aggregate as an independently owned canonical content atom.
- Automatically resolving every ambiguity or requiring human review for every tentative claim.
- Guaranteeing recovery of information the source does not expose or the qualified capture profile cannot observe.
- A universal 100% semantic correctness claim, completeness percentage, or document-wide confidence value.
- Rewriting historical archives/snapshots or silently changing old source-address and disposition semantics.
- Production implementation, schema migrations, API changes, runtime rollout or changes to student-facing behavior in this deliverable.

## 3. Current-state assessment and architectural implications

### 3.1 Verified source and canonical contract baseline

The Canonical Document Contract v1 identifies existing production contracts that already own much of the required capability:

- `pipeline/document/extraction/models.py`: immutable typed source evidence, source references, coordinate systems, text atoms, image resources/occurrences, drawings, tables/cells, links, annotations, widgets, transformations, coverage, warnings and failures.
- `pipeline/document/extraction/archive.py`: versioned immutable evidence archive, manifest, extraction/provider/runtime/configuration identity, page outcomes, digests and content-addressed assets.
- Existing `ExtractionBinding`, `TextTransformation`, source disposition and `CompletenessReport` concepts.
- Canonical snapshot persistence, digest validation, reload and downstream Book projection boundaries.

The contract states that the extraction archive is authoritative for captured evidence; canonical nodes bind to it rather than duplicating raw evidence. It also establishes a controlled source-disposition vocabulary and identity-level reconciliation rules.

### 3.2 Verified Pipeline V1 model baseline

The current `src/learning_platform/models/v1/document.py` provides:
- `CanonicalDocumentV1`, pages, roots, flat node inventory and diagnostics;
- `SourceAddress`, `PageGeometry`, `SpatialBounds`;
- `DocumentNodeV1`, `NativeObjectRecord`;
- scoped `OrderSequence` and `ReadingOrder`;
- graph validation for unique node IDs, root membership, reciprocal parent/child references, reachability, acyclic hierarchy and order references.

It remains an initial envelope, not a complete implementation of the formal evidence contract. In particular:
- `DocumentNodeV1.source_addresses` is not a complete typed binding to an immutable extraction archive, producer, transformation lineage and exact canonical target;
- `NativeObjectRecord.payload` and node metadata are generic dictionaries, not substitutes for typed evidence/claim/disposition contracts;
- `diagnostics` is not a claim-level ambiguity model or identity-level completeness report;
- the current V1 model imports the legacy `ContentBlock` union, so source-preserving canonical projection still depends on the separate V1 content-contract qualification;
- model-level graph validation does not establish source inventory completeness, provenance integrity, evidence independence, or semantic correctness.

The Phase 6 design must close these gaps by using and qualifying the established evidence/archive and Canonical Document contracts. It must not infer that a new generic model is needed simply because the initial V1 envelope is small.

### 3.3 Root causes and consequences

| Root cause | Consequence if not addressed |
|---|---|
| Evidence and derived interpretations are not consistently distinguished | A library projection can be mistaken for independent source truth |
| Ambiguity is stored only as a score, log line or page-level warning | Local uncertainty is hidden, alternatives disappear, or unrelated content is downgraded |
| Correlated APIs are counted as independent corroboration | False confidence and wrong structural acceptance |
| Source locators are treated as stronger/more stable than the provider guarantees | Defects cannot be reproduced or traced to the original observation |
| Grouping/normalization lacks exact input/output provenance | Source text or structure can be altered without diagnosis |
| Completeness is inferred from final node counts or a plausible page | Dropped and duplicated evidence can cancel numerically |
| Empty output is treated as absence | Capture failure, unavailable capability and true absence are conflated |
| Certification is one boolean or generic “success” | Consumers cannot distinguish valid structure from complete source reconciliation |

### 3.4 Phase 6 does not own domain correctness

A table specialist decides whether a region is a table and how its cells are arranged. A figure specialist decides whether graphical components form one figure. A notation specialist decides whether a glyph sequence forms an expression. A layout/relationship specialist decides whether regions continue or relate. Phase 6 requires each owner to make those claims traceable, qualify uncertainty and account for source evidence; it does not independently decide the domain question.

## 4. Shared ownership and architecture

### 4.1 One source of truth, multiple derived views

The architecture remains:

```text
Verified source bytes + processing identity
                  |
                  v
       One source session / capture profile
                  |
                  v
       PyMuPDF mapper + initial capture
                  |
                  v
    Immutable source mould / evidence archive
                  |
                  +-------------------------------+
                  |                               |
                  v                               v
       Source observation index          Coverage / capture outcomes
                  |                               |
                  v                               |
       Phase 2–5 specialist owners                |
                  |                               |
          +-------+--------+                      |
          |                |                      |
          v                v                      |
     Claims / evidence  Transformations           |
     / alternatives     / source bindings         |
          |                |                      |
          +-------+--------+----------------------+
                  |
                  v
        Canonical V1 builder (single authority)
                  |
                  v
        Source inventory reconciliation
                  |
                  v
        Structural validation + certification
                  |
                  v
        Immutable snapshot / Book projection
```

Ambiguity assessments and transformation records are derived artifacts. They refer to the source mould; they never replace or mutate it. Completeness reconciles the same authoritative inventory captured at the beginning. No stage is allowed to narrow the inventory to only the content it successfully recognized.

### 4.2 Responsibility matrix

| Owner | Owns | Phase 6 requirement |
|---|---|---|
| Phase 1 / PD-00 / SD-11 | Source session, capture profile, page/source context, immutable observations and outcomes | Stable source identity, exact capture configuration, honest coverage and failures |
| Phase 2 / SD-10–12 | Table boundaries, topology, cell ownership and mixed cell content | Claim/evidence records for topology and ownership; source-atom accounting |
| Phase 3 / SD-13–17 | Figure/image/vector regions, representation, composition and labels | Claim/evidence records for grouping and associations; resource/occurrence accounting |
| Phase 4 / SD-05–09 | Math/scientific recognition, expression structure, inline/display composition | Claim/evidence records for transcription and structure; exact source atom transformations |
| Phase 5 / SD-18–19 | Page regions, spatial relations, continuity and native navigation | Claim/evidence records for boundaries/continuity/targets; page/facet accounting |
| SD-20 | Shared ambiguity representation and policy | Common claim-level uncertainty semantics; does not own domain decisions |
| SD-21 | Shared source fidelity and provenance policy | Source immutability, locator quality, transformation and binding invariants |
| SD-22 | Shared completeness and information-loss policy | Inventory authority, coverage, identity reconciliation and certification |
| Canonical builder | Canonical IDs, hierarchy, typed content and projection | Emit accepted/qualified results only; preserve bindings and allowed unresolved evidence |
| Reconcile/certify | Source accounting and profile gates | Validate every authoritative inventory and snapshot; no heuristic content inference |
| Book/API consumers | Presentation/projection | Preserve canonical distinctions and visible limitations; no silent dropping |

### 4.3 Claim ownership and evidence ownership are different

A source observation is owned by the capture/archive contract. A domain claim is owned by the specialist that makes it. SD-20 owns how uncertainty is expressed, not the truth of the claim. SD-21 owns the fidelity/provenance invariants, not the source observation itself. SD-22 owns reconciliation/certification policy, not the interpretation of each content family.

One observation may support multiple intermediate claims or candidate interpretations. That does not permit duplicate terminal ownership where the authoritative family inventory requires exactly one final disposition.

### 4.4 No confidence laundering or completeness by consensus

Multiple APIs from the same underlying engine may provide useful diagnostic views, but their agreement is not independent corroboration. A high candidate score does not prove a claim. A high number of represented items does not prove completeness. A structurally valid canonical tree does not prove source fidelity. These properties require separate evidence and separate checks.

## 5. SD-20 — Structural ambiguity and confidence

### 5.1 Evidence classes

Every material structural claim must reference the exact evidence that supports or contradicts it. Reuse the SD-20 vocabulary:

| Evidence class | Meaning | Permitted use |
|---|---|---|
| DIRECT_SOURCE | Captured PDF/source observation: character, glyph, text origin/bounds, path, image occurrence, annotation, page box, structure entry | Establish existence and recorded properties; not automatically semantic role |
| VISUAL_SOURCE | Inspection of the original PDF appearance at adequate scale | Establish visible appearance and relationships that can be visually adjudicated |
| STRUCTURAL_SOURCE | Explicit PDF logical structure, marked-content association, ParentTree/MCR/OBJR or native relationship | Evidence of intended structure, subject to integrity/consistency checks |
| DERIVED_OBSERVATION | Library/API projection or deterministic analysis such as text blocks, table candidates, layout JSON, drawing bounds | Generate candidates and measurable features; not independent source truth by itself |
| INFERRED_RELATION | Derived membership, boundary, order, association or continuation claim | Accept only under the owning specialist's evidence/rules |
| EXTERNAL_REFERENCE | Separately supplied authoritative source description or expected transcription | Corroborate within declared scope and known provenance |
| REVIEW_ADJUDICATION | Human decision based on inspected source evidence | Record reviewer, question, evidence inspected, decision and residual limitations |

A derived view must record its upstream dependencies. For example, table candidates, JSON and Markdown generated by the same library analysis cannot be counted as three independent votes. The system may retain all three observations, but it must not overstate corroboration.

### 5.2 Evidence quality is multidimensional

Assess only the dimensions relevant to the specific claim:
- directness: direct source observation versus inference/transformation;
- specificity: whether the evidence identifies the exact character, component, boundary or relation;
- geometric fitness: correct page frame, transform, orientation and spatial scope;
- visibility/legibility: whether the source is discernible at the inspected scale;
- independence: whether corroborating evidence paths are genuinely distinct;
- consistency: agreement or contradiction between observations;
- completeness: whether relevant source modalities/regions were observed;
- provenance integrity: whether evidence resolves to the correct source, page, object/occurrence and capture;
- applicability: whether rules are qualified for this source/content population.

These are not arbitrary numeric weights. Do not sum them into a universal score.

### 5.3 Positive and negative evidence

Keep these distinct:
- **Observed absent:** the relevant source area was checked with a modality capable of detecting the feature, and it is not present.
- **Not observed:** capture/inspection produced no evidence, but coverage may be incomplete.
- **Unavailable:** the source, modality or object could not be accessed.
- **Contradicted:** affirmative evidence supports an incompatible claim.
- **Not applicable:** the question does not apply to this source/profile.

No extracted text in an image does not prove the image contains no text. No table candidate does not prove no borderless table exists. A missing structure tree does not prove that visible logical grouping is absent.

### 5.4 Claim-level ambiguity model

Uncertainty attaches to the smallest claim that accurately expresses it, not indiscriminately to a whole page/document. Claim types include:
- identity: which character, glyph, image resource or source object;
- membership: which atoms belong to a line, cell, figure or region;
- boundary: region, cell, panel or content-span extent;
- topology: row/column, nesting, spans or component graph;
- order: character, line, block, cell, panel or cross-page sequence;
- semantic role: heading, caption, label, table, figure, equation or artifact;
- relationship: caption-to-figure, graph-to-data, footnote-to-anchor or continuation;
- transcription/value: visible character, sign, symbol or numeric value;
- completeness: whether source content/components may be missing.

A claim record must identify claim ID/type, subject and proposed predicate/target, owning specialist, exact supporting and contradicting evidence references, rules/rationale, alternatives, limitations/scope, assessment and disposition, plus any review requirement.

This is a conceptual contract. Exact field/class names must be reconciled with existing evidence and interpretation types before implementation; do not add an overlapping claim framework without showing the existing contract cannot express it.

### 5.5 Alternatives are first-class

When multiple materially different interpretations remain plausible, retain explicit alternatives under an ambiguity group. Each alternative has its own evidence references, rationale, owner and status.

Examples include:
- one region is either two columns or one interleaved sequence;
- one ruled area is either one table or two adjacent tables;
- a text line is either a caption or an independent paragraph;
- a detached grid is a chart component or a separate table;
- a glyph is minus or hyphen;
- a raised mark is an exponent or footnote marker.

Alternatives may be exclusive, non-exclusive, partially supported, nested, conflicting, or incomplete because the candidate space is unknown. Do not imply a candidate set is exhaustive unless the evidence and method justify closure. Do not emit alternatives as duplicate accepted canonical structures.

### 5.6 Scope and dependency-aware uncertainty

Record the smallest correct scope: observation, character/token, relation, component, region, page, cross-page or document. An unresolved figure-label relation must not invalidate the independently identified figure image or label text.

Derived claims form a dependency graph. When a prerequisite becomes tentative, conflicting or unresolved, dependent claims are downgraded/blocked only to the extent they rely on it. Independent observations and sibling claims remain unchanged. Do not propagate confidence by multiplying/averaging parent scores without a validated probabilistic model and dependency assumptions.

A composite structure can be partially established: table boundary may be known while one column split is not; a figure may be established while one label association is uncertain; equation transcription may be clear while its two-dimensional grouping remains ambiguous. Preserve supported and unresolved parts separately.

### 5.7 Qualitative confidence semantics

A universal confidence scalar for a page, region or document is prohibited as the primary representation.

Use SD-20 qualitative evidence levels:

| Level | Meaning |
|---|---|
| ESTABLISHED | Direct source evidence or sufficiently strong independent evidence establishes the claim within scope |
| STRONGLY_SUPPORTED | Multiple relevant signals support the claim and no material contradiction remains |
| TENTATIVE | Plausible but dependent on incomplete, indirect, weak or non-independent evidence |
| UNRESOLVED | Material alternatives remain or evidence cannot choose between them |
| CONFLICTING | Credible evidence supports incompatible claims without an authorized resolution |
| UNASSESSED | No adequate assessment has been performed |

These are epistemic states, not probability bands. Candidate rank, heuristic score, model score or API preference is not a calibrated probability.

Numeric probability is permitted only after representative, independently adjudicated examples establish calibration for the exact task and applicable source population. Calibration must be monitored as the population, provider version or pipeline changes. Until that evidence exists, use qualitative assessments and omit probability.

### 5.8 Claim assessment dispositions

Keep SD-20 claim dispositions distinct from Canonical Document source dispositions:

| Claim disposition | Meaning | Output behavior |
|---|---|---|
| ACCEPTED | Claim satisfies owning acceptance policy | Emit accepted structure with evidence references |
| ACCEPTED_WITH_QUALIFICATION | Core claim supported; bounded detail remains tentative | Emit supported portion with visible qualification |
| ALTERNATIVES_PRESERVED | Multiple interpretations remain viable | Preserve candidate set; do not choose one canonical assertion |
| ABSTAINED | Evidence insufficient/contradictory for requested assertion | Omit unsupported assertion but retain observations and reason |
| REVIEW_REQUIRED | Targeted review could materially resolve the claim | Create bounded review target and evidence packet |
| UNAVAILABLE | Required evidence cannot be obtained in authorized context | Record missing evidence and possible next action |

Abstention is a correct outcome when the source does not justify a unique reconstruction. It is not a pipeline failure.

Mapping into canonical source dispositions remains explicit:
- accepted → represented or transformed, subject to exact target/binding;
- accepted with qualification → represented/transformed plus scoped finding;
- alternatives preserved → unresolved;
- abstained → unresolved for ambiguity, unsupported only for capability limitation;
- review required → unresolved until disposition changes;
- unavailable → unavailable.

Do not create a second source-disposition vocabulary.

### 5.9 Evidence conflict and targeted review

No universal modality precedence resolves every claim. For each conflict:
1. verify source and observation identity;
2. verify coordinate frame, transform and scope;
3. classify evidence paths and dependencies;
4. state the exact claim each observation supports;
5. assess compatibility, independence and coverage;
6. apply an existing claim-specific owner rule if justified;
7. otherwise preserve alternatives or abstain.

A tagged structure tree can be wrong; visible layout can be ambiguous; multiple derived API views can share an upstream error. Preserve disagreements instead of silently rewriting one source facet to match another.

A review packet identifies exact page/region/source IDs, the disputed claim, alternatives, evidence already examined, missing/discriminating evidence, smallest next inspection, expected result and stopping condition. Re-examination is bounded. Do not vary thresholds until a preferred answer appears. If no new independent evidence is available, retain the unresolved disposition.

## 6. SD-21 — Source fidelity and provenance

### 6.1 Immutable source mould is authoritative

The initial Phase 1 PyMuPDF capture creates the immutable source mould/evidence archive. It is the comparison baseline for all derived interpretations and canonical output.

- Do not run PyMuPDF a second time solely to create another source template or inventory.
- Do not mutate raw observations during normalization, segmentation, classification, grouping, specialization, joining, splitting or relocation.
- Do not make a derived PageLayout, region map, canonical node or rendered preview the replacement for the source observation.
- Do not duplicate the complete raw archive inside canonical nodes.
- Keep source archive identity, source digest, extraction ID, provider/runtime/configuration and capture outcomes resolvable.

The source mould is not a second canonical content tree. It preserves what capture exposed; canonical content is a verified projection that binds back to that evidence.

### 6.2 What must remain available

| Source family | Fidelity requirement |
|---|---|
| Text | Original captured values, span/character boundaries and locations; derived text must trace to the source observations |
| Mathematical/scientific content | Original text/glyph/drawing observations and positions; recognized notation does not replace them |
| Tables | Original text/cell observations, topology and source positions; logical cell composition remains traceable |
| Images/figures | Resource identity distinct from every occurrence/placement; payload/geometry and associations remain traceable |
| Drawings/graphics | Original path/item observations, order and coordinate context |
| Layout | Page identity, boxes, rotation, coordinate frame, original geometry and order |
| Navigation | Original link/annotation/outline/destination/page-label facets and target resolution outcomes |
| Reading order | Provider/extraction/paint order distinct from derived layout and accepted reading sequences |
| Capture context | Source digest, extraction identity, page, source reference, provider/runtime/profile and failures |
| Processing changes | Meaningful normalization, join, split, correction, classification, specialization, relocation, exclusion and unresolved decision |

The requirement is to preserve content and meaningful context, not to create one canonical node per low-level PDF object.

### 6.3 Source and extraction identity

A provenance binding must be able to resolve:
- source document identity and digest;
- processing run and extraction/archive identity;
- source reference stable ID and its identity scope;
- page and native locator;
- source geometry and coordinate system, where present;
- capture API/profile/runtime/configuration;
- transformation IDs and their input/output values;
- canonical node ID(s) receiving the derived result;
- producer/stage/algorithm and version that created the projection.

The existing document-level `ExtractionBinding` is the archive binding. The exact per-node binding must be typed and validated; `source_addresses`, free-form metadata or copied provider dictionaries alone are not sufficient.

### 6.4 Honest source locator strength

A source reference must not claim stronger stability than the provider exposes. Preserve:
- provider and extraction identity;
- document/page scope;
- element family/type;
- native position/xref/object/sequence where exposed;
- stable ID derivation method and version;
- identity stability scope (for example, within one extraction rather than across changed captures);
- source observation value/geometry sufficient for diagnosis;
- locator limitations where native identity is unavailable.

Text equality, bbox proximity or current iteration order may help correlate views, but cannot alone prove stable source identity. Preserve one-to-many, many-to-one, conflicting and unresolved cross-view matches. Do not discard unmatched observations because no convenient canonical match exists.

### 6.5 Transformation provenance

A transformation is a meaningful, auditable change from captured evidence to derived content. Reuse the existing `TextTransformation` and broader Canonical Document transformation contracts; do not add a competing transformation log.

Each meaningful transformation records:
- transformation identity and type/reason;
- algorithm and version;
- exact input evidence references;
- exact output value/derived evidence/canonical target;
- relevant parameter/configuration digest;
- order and source location implications;
- diagnostics and claim assessment where relevant.

Examples include Unicode normalization, ligature expansion, whitespace insertion, hyphenation handling, line/paragraph joining, splitting, correction, equation specialization, table-cell composition and relocation. A transformation must not erase its original input. No transformation is required for a lossless direct binding, but the source binding remains required.

### 6.6 Canonical binding and ownership

Every source-backed canonical node has a typed binding to the exact evidence archive and source references that support it. Many distinct source atoms may support one canonical node. Under the current v1 ownership contract, each terminal text source atom has exactly one final disposition and a represented atom resolves to one canonical target node.

A source observation may participate in multiple intermediate hypotheses. That does not authorize duplicate terminal ownership. If a future operation needs to split one source atom into multiple independently represented outputs, it must first define explicit transformation/output identity and conservation rules; do not bypass exactly-once ownership.

Non-text families have their own inventory and cardinality contracts. Do not apply text-atom cardinality to image resources, image occurrences, drawings, links, annotations, widgets, table topology or page/facet coverage.

### 6.7 Fidelity dimensions

Assess fidelity by relevant dimension rather than one universal score:

| Dimension | Practical question |
|---|---|
| Content | Is original learning content retained without unexplained omissions, additions or substitutions? |
| Geometry and placement | Can original position/frame be recovered and is any relocation explainable? |
| Order and continuity | Is source order retained and is reconstructed reading order justified? |
| Structure and ownership | Does content remain associated with the correct paragraph, equation, table/cell, figure or other owner? |
| Traceability | Can output be followed back to exact source observations and meaningful transformations? |

A source observation can be faithfully preserved even when semantic interpretation is unresolved. A plausible-looking canonical paragraph/table is not faithful if source content or meaningful context disappeared.

## 7. SD-22 — Completeness and information-loss accounting

### 7.1 Completeness is evidence reconciliation

Completeness is not visual plausibility, successful execution, a node count, or a single percentage. It compares authoritative initial source inventories and capture coverage with final dispositions and canonical targets.

The system must preserve everything the qualified capture made available, represent it where the canonical contract supports it, and explicitly account for anything missing, unsupported, ambiguous, failed or intentionally excluded. It cannot promise to recover information never exposed or recoverable from the source.

### 7.2 Four completeness layers

Keep the SD-22 layers separately visible:

**Capture completeness — what did we actually observe?**
- source identity and digest;
- expected pages and page outcomes;
- evidence families/API facets attempted;
- successful, empty, failed, unsupported, unavailable and not-checked outcomes;
- capture profile/runtime and coverage declarations.

**Preservation completeness — did we keep everything capture gave us?**
- source observations remain unchanged and retrievable;
- source references resolve to the correct extraction/page;
- content-addressed assets remain present and digest-valid;
- original geometry, coordinate basis, source order and native locator remain available where captured;
- derived structures cannot mutate or substitute for source evidence.

**Projection completeness — what happened to each captured item?**
- representable content maps to the correct typed canonical target;
- transformations retain exact input/output traceability;
- unsupported, unresolved, excluded and failed items remain explicitly accounted for;
- hierarchy, order, ownership, geometry and relationships preserve required context or remain qualified;
- serialization, persistence/reload and downstream projection do not silently lose distinctions.

**Certification completeness — does the result meet its declared profile?**
- all mandatory profile facets and invariants are satisfied;
- optional/unavailable outcomes are allowed explicitly and remain visible;
- a required facet cannot silently be downgraded to optional;
- certification describes evidence/projection conformance, not semantic perfection.

A document may have complete source preservation but partial canonical projection and remain uncertified.

### 7.3 Keep contract status dimensions distinct

The Canonical Document Contract v1 separately identifies:
1. capture status;
2. projection status;
3. structural validation status;
4. reconciliation status;
5. certification status.

These are not to be collapsed into one `complete` boolean. The four SD-22 layers describe the conceptual completeness questions; the five contract status dimensions are the operational report/status dimensions. Their mapping must be explicit and versioned, not improvised by each specialist.

### 7.4 Authoritative inventories and terminal accounting units

The inventory is created from the immutable initial capture and capture profile, not inferred from final PageLayout or canonical nodes.

Each evidence family declares its authoritative terminal accounting unit and stable identity. Examples:
- **Text:** the contract's terminal `TextRunAtom`; do not also count containing block/line and derived character/word projections as independent terminal text owners.
- **Images:** distinguish image resource from every page occurrence; one resource may have multiple independently placed occurrences.
- **Tables:** use the table-specific topology/cell ownership contract; repeated projections of the same text do not create extra source atoms.
- **Drawings, links, annotations, widgets:** their own source identities and family-specific accounting.
- **Pages/facets:** expected page and evidence-family coverage even when no terminal content observation was captured.

The inventory contract must state whether an item is a resource, occurrence, semantic owner, projection or aggregate. Never infer accounting identity from count alone.

### 7.5 Exactly one terminal disposition per authoritative inventory item

Every item in an authoritative terminal inventory receives exactly one valid final disposition within its reconciliation scope. Reuse the Canonical Document contract vocabulary:

| Disposition | Meaning |
|---|---|
| represented | Valid canonical target exists |
| transformed | Represented through an explicit, traceable transformation |
| excluded | Named, versioned policy intentionally excludes it and records why |
| unsupported | Current capability cannot represent the source facet |
| unresolved | Captured, but interpretation or ownership remains uncertain |
| failed / extraction_failure | Capture or required processing failed |
| absent | Facet was checked and source item/facet is genuinely absent |
| unavailable | Source information could not be observed or retrieved |
| not_applicable | Facet does not apply to this source/profile |

Do not collapse these into skipped, empty or generic error. A represented/transformed target must exist in the exact canonical snapshot. Excluded items need policy identity/reason. Unsupported/unresolved items retain evidence references and diagnostics.

Disposition is an accounting outcome, not proof of correct interpretation. Certification separately checks whether the disposition is permitted by the declared profile.

### 7.6 Reconcile identities, not just totals

For each authoritative inventory:
- every source identity appears in the terminal disposition set;
- no source identity is missing;
- no source identity has more than one terminal disposition;
- no disposition refers to a foreign/unknown source identity;
- every represented/transformed target exists in the exact snapshot;
- every target binding resolves to the correct source extraction/page;
- family-specific ownership/cardinality rules hold.

Counts are useful summaries after identity reconciliation. One missing item and one duplicate can cancel numerically; equal counts are not proof of completeness.

### 7.7 Coverage is part of completeness

For every expected page and required evidence family, distinguish:
- checked and observed;
- checked and absent;
- partially captured;
- capture failed;
- unsupported by the capture capability;
- unavailable;
- not applicable;
- not checked / coverage unknown.

An empty inventory does not prove no content exists. If required page/facet coverage is unknown, completeness cannot be established. A successful document-level capture must not hide one failed page or unobserved evidence family.

### 7.8 Preserve information through every stage

1. Preserve the source mould; all interpretation works on derived structures.
2. Start accounting from source inventories, not only recognized candidates.
3. Do not silently filter headers, footers, marginalia, small text, unusual fonts, symbols, annotations or apparently decorative objects.
4. Do not flatten rich content to fit a narrow canonical type; preserve evidence and report unsupported/unresolved where needed.
5. Preserve source and logical context: original page, geometry, coordinate system and order remain available after grouping or relocation.
6. Preserve multiplicity and occurrence: repeated image placements and distinct source observations are not collapsed by equal values/resource identity.
7. Preserve sequence and continuity: joins/splits/column resolution keep original boundaries and ordering evidence.
8. Do not invent missing symbols, labels, table values, relationships or reading-order edges.
9. Record meaningful transformations and ownership changes.
10. Reconcile after canonical emission and after persistence/reload/Book projection.

### 7.9 Findings and diagnostics

Reuse the existing `CompletenessReport`, findings, source dispositions, transformation records, extraction coverage and reconciliation contracts. Do not add a standalone completeness percentage or parallel report hierarchy.

Each actionable finding should identify, where available:
- source/extraction identity and source item ID;
- page and evidence family;
- canonical target or missing target;
- processing stage/producer;
- relevant claim/ambiguity group;
- disposition and reason;
- expected versus actual invariant;
- suggested bounded next investigation.

Findings should help locate the earliest point where the item stopped satisfying its invariant: capture omission, archive/asset loss, intermediate omission/misassignment, canonical emission loss, persistence/reload loss, Book projection omission, or unresolved interpretation.

## 8. Unified Phase 6 workflow

Phase 6 is not a final cleanup pass. Its contracts are applied throughout the pipeline, with final reconciliation at explicit boundaries.

1. **Capture and profile:** establish exact source bytes/digest, source/extraction identity, provider/runtime/configuration, expected pages/facets and capture outcomes.
2. **Freeze source mould:** validate immutable observation/asset digests, addresses, page context, source locators and archive manifest.
3. **Build authoritative inventory:** derive family-specific terminal inventories and coverage declarations from initial capture; preserve unknown/unsupported facets.
4. **Create specialist claims:** every material structural assertion references its source evidence, owner, rule/method, dependencies and relevant alternatives.
5. **Assess ambiguity:** specialist applies its own acceptance policy using SD-20 evidence levels/dispositions; preserve unresolved/partial/conflicting claims.
6. **Record transformations:** meaningful content or ownership changes record exact source inputs, outputs, producer/version and configuration.
7. **Canonical projection:** the single V1 builder emits accepted/qualified content, exact archive bindings and explicit unresolved/unsupported source dispositions; it does not invent source facts.
8. **Identity reconciliation:** compare every authoritative inventory identity to its one terminal disposition and valid target; report findings by family.
9. **Structural validation:** validate canonical IDs/hierarchy, typed content, relationships, geometry frames, reading-order references and snapshot schema.
10. **Certification:** evaluate required/optional facets and mandatory invariants for the named profile; preserve separate capture/projection/structural/reconciliation/certification statuses.
11. **Persistence and reload:** verify archive, assets, transformations, claims/diagnostics, bindings, dispositions and canonical snapshot digests survive deterministic serialization/reload.
12. **Book projection:** ensure Book receives canonical content and visible source disposition/limitations without silently dropping unsupported/unresolved source material.

A failure in one optional facet must not erase unrelated supported content. A structural ambiguity must not prevent preservation of its endpoints. A capture failure must not be reported as source absence. The report must localize the defect and the affected capability.

## 9. Canonical V1 contract and target design

### 9.1 Reuse existing contracts first

The target is the formal Canonical Document Contract v1 and its established evidence/archive, source reference, transformation, extraction binding, source disposition, completeness report, certification, snapshot and Book boundaries.

Do not create:
- a second evidence archive/source mould;
- a generic provenance graph that duplicates source references and transformations;
- a separate source-disposition enum;
- a separate completeness report/percentage framework;
- a universal confidence score or generic classifier;
- a second canonical tree.

### 9.2 Minimal typed contract gaps to close

The existing production contract describes the required semantics, but the initial V1 envelope does not yet implement them all. Before implementation, verify whether existing evidence/interpretation types can express each requirement. Extend the owning type only where the gap is real.

**Claim/ambiguity contract**
- stable claim identity and claim type;
- subject/target and owning specialist;
- exact evidence references, including supporting and contradicting evidence;
- evidence class, dependencies/independence and applicable method/rule;
- explicit alternatives and ambiguity scope;
- qualitative evidence level, claim disposition and review requirement;
- bounded review provenance and outcome.

**Source locator/provenance contract**
- source and extraction/archive identity;
- source reference stable ID and documented stability scope;
- native locator and limitations;
- source page/geometry/coordinate system;
- capture API/profile/runtime/configuration;
- producer/stage/algorithm/version;
- canonical target binding and transformation references.

**Transformation contract**
- identity/type/reason;
- exact source inputs and derived outputs;
- algorithm/version and parameter/configuration digest;
- ordering/location/ownership implications;
- deterministic replay or explicit non-deterministic limitations.

**Inventory/coverage contract**
- evidence family and authoritative terminal accounting unit;
- stable inventory item identity and source scope;
- expected page/facet and capture coverage state;
- family-specific cardinality/ownership rule;
- one terminal disposition and valid target/policy/reason;
- reconciliation findings and profile requirement.

**Certification contract**
- profile identity/version and required/optional facet declarations;
- separate capture, projection, structural validation, reconciliation and certification statuses;
- mandatory preconditions and blockers;
- archive/asset/source/canonical digest verification;
- reproducible producer/configuration identity;
- explicit non-claims/limitations.

These are semantic requirements, not prescribed class names or permission to add a parallel subsystem. Use existing immutable extraction evidence and CompletenessReport contracts where they already apply. Avoid storing these payloads in generic dictionaries.

### 9.3 Keep claim disposition and source disposition separate

SD-20 evaluates whether a particular interpretation claim is accepted, qualified, unresolved, abstained or unavailable. The canonical source disposition records what happened to an authoritative source inventory item. One claim may reference multiple observations; one observation may participate in several candidate claims; the authoritative terminal inventory still follows its family-specific one-disposition/cardinality rule.

Do not confuse ACCEPTED with represented, or ABSTAINED with unsupported. An ambiguous captured source item is unresolved, not unsupported. A missing/unavailable observation cannot be represented as a negative claim.

### 9.4 Canonical builder boundary

The builder is the only component allowed to create canonical node IDs, hierarchy, typed content and canonical relationship projections. It consumes accepted/qualified interpretation decisions, typed bindings and source references. It must not:
- reopen the PDF or create source observations;
- infer semantic claims from source values or geometry;
- resolve alternatives by score convenience;
- mutate the source mould;
- create fake defaults for missing geometry/identity;
- merge unresolved fragments;
- duplicate terminal source ownership;
- drop content merely because the current content vocabulary cannot represent it;
- turn a claim-level assessment into a source disposition without explicit mapping.

If a typed content gap prevents lossless representation, preserve source evidence and record unsupported/unresolved projection. Contract changes must precede any lossy fallback.

### 9.5 Reconciliation and certification invariants

Certification requires, at minimum:
- exact source identity and source digest;
- archive/manifest identity matches canonical extraction binding;
- evidence and external asset digests validate;
- expected pages/facets are inventoried or explicitly optional/unavailable under profile;
- required source inventories are authoritative and reconciled;
- each required terminal item has exactly one valid disposition;
- represented/transformed targets exist in the exact snapshot;
- node IDs, hierarchy, roots and relationships validate;
- reading order and source-provided navigation targets validate against available source information;
- spatial annotations declare coordinate basis and valid transforms;
- required typed content is not silently flattened/lost;
- no required source facet remains failed, unresolved, unaccounted or unsupported;
- producer, adapter, algorithm and effective configuration identity are recorded;
- deterministic serialization/reload preserves content, relationships, dispositions and bindings;
- Book projection retains the canonical source content and its dispositions.

Optional facets may be unavailable/unsupported only when the profile explicitly allows them. A profile must not silently downgrade a required facet. Certification means conformance to the declared evidence/projection profile; it does not mean semantic perfection.

## 10. Implementation sequence (design proposal)

**6.0 — Contract and inventory audit**
- Trace existing extraction evidence, archive, source reference, transformation, CompletenessReport and certification contracts.
- Map every SD-20/21/22 concept to an existing type or document a precise gap.
- Define authoritative terminal inventory units and cardinality for each in-scope evidence family.
- Freeze terminology and mapping between claim assessment, source disposition and report statuses.

**6.1 — Source fidelity baseline**
- Qualify source/extraction identity, digest, locator stability, capture profile and archive immutability.
- Verify source observations/assets survive reload unchanged.
- Establish deterministic source-to-canonical binding and transformation provenance.
- Add explicit failure/coverage outcomes for all required capture facets.

**6.2 — Shared ambiguity contract**
- Define typed claim/evidence/alternative/dependency/review semantics.
- Integrate one content family at a time, starting with high-impact known ambiguities in Phases 2–5.
- Preserve claim-local uncertainty and supported substructures.
- Implement abstention and bounded review packet generation; no numeric confidence unless calibration gate passes.

**6.3 — Source inventory and coverage**
- Build authoritative inventory from initial capture profile, not downstream recognized nodes.
- Reconcile pages/facets and family-specific identities.
- Add explicit checked-absent/not-observed/unavailable/failed/not-applicable distinctions.
- Validate one terminal disposition per authoritative item.

**6.4 — Canonical binding and transformation integration**
- Ensure every source-backed canonical node resolves to exact archive and source references.
- Record transformations with exact input/output and producer/configuration.
- Validate ownership/cardinality, including text atoms, image resource/occurrence and table/figure families.
- Reject unsupported lossy construction.

**6.5 — Reconciliation and certification**
- Reuse/extend CompletenessReport and contract-level statuses.
- Implement identity-level reconciliation, target validation and profile gates.
- Verify archive/asset digest, snapshot determinism, reload and Book projection.
- Produce findings with earliest failing stage and source identity.

**6.6 — Cross-phase qualification**
- Run representative and adversarial corpora across Phases 1–5.
- Review false acceptance, false abstention, missed alternatives, source loss and unsupported outcomes.
- Publish per-capability profile qualification evidence and explicit limitations.
- Authorize rollout only after required gates pass.

## 11. Testing and qualification strategy

Validation is designed, not executed. Unit tests, corpus comparisons, source review and reload tests are all required. A passing schema test or a visually plausible PDF is not sufficient.

### 11.1 Ambiguity fixtures

Include:
- two-column versus interleaved text;
- adjacent tables versus one spanning table;
- caption versus nearby paragraph;
- chart component versus separate table;
- minus/hyphen and ambiguous glyph mappings;
- exponent versus footnote marker;
- ambiguous cell ownership and split cells;
- figure label/leader associations;
- ambiguous page continuation and heading hierarchy;
- tagged structure that conflicts with visible layout;
- incomplete candidate space and unavailable visual evidence;
- correlated API outputs that appear to corroborate one another.

Assertions:
- claims have exact evidence references and owners;
- alternatives are explicit and not emitted as duplicate accepted content;
- uncertainty scope is local;
- independent source facts remain accepted;
- correlated evidence is not majority-voted;
- unresolved/conflicting claims abstain;
- review packets are bounded and actionable;
- no uncalibrated numeric probability is emitted.

### 11.2 Source fidelity fixtures

Include exact source identity/digest checks; repeated text with distinct positions; one image resource used by multiple occurrences; multiple observations that map to one semantic item; ambiguous cross-view correspondences; missing native locators; unstable provider iteration; rotated/cropped page geometry; Unicode normalization/ligature/whitespace changes; line/paragraph joins; hyphenation; math specialization inside prose/table cells; figure composition and relocation; malformed/unsupported native objects; archive/asset corruption.

Assertions:
- source mould observations remain byte/value faithful and immutable;
- references resolve to the correct extraction/page;
- locator stability scope is honest and deterministic within its contract;
- every transformation has exact inputs/outputs and producer/configuration;
- no source item is silently replaced by a derived value;
- canonical bindings and assets survive archive reload;
- source ownership/cardinality rules are enforced.

### 11.3 Completeness fixtures

Include:
- a page with no extracted text but visible text in an image;
- one API failure while another facet succeeds;
- a page/facet not checked;
- partial capture and unavailable source object;
- unsupported vector/text feature;
- repeated image occurrences from one resource;
- dropped and duplicated text atoms with equal aggregate counts;
- foreign source IDs and missing/duplicate dispositions;
- represented target missing from snapshot;
- exclusion without policy identity;
- unresolved content with no terminal disposition;
- archive/asset digest mismatch;
- canonical content lost on reload or Book projection;
- required versus optional profile facets.

Assertions:
- capture/preservation/projection/certification completeness remain distinct;
- contract status dimensions remain distinct;
- inventory identity reconciliation detects missing/duplicate/foreign entries even when counts match;
- every authoritative terminal item has exactly one disposition;
- target existence and family cardinality validate;
- empty output is never interpreted as absence without coverage;
- certification is blocked by required failed/unresolved/unaccounted/unsupported items;
- optional unavailable facets remain visible and do not silently become required/absent.

### 11.4 End-to-end qualification

Run representative PDFs through:
capture → immutable archive → source inventory → Phases 2–5 → claim/ambiguity assessments → transformations/bindings → canonical builder → identity reconciliation → structural validation/certification → deterministic snapshot reload → Book projection.

For each fixture retain source hash, extraction/archive identity, provider/runtime/profile, expected inventory and adjudication, source visual review where required, actual claim/disposition outcomes, transformation lineage, findings, status dimensions and final snapshot digest.

Ground truth must be independently adjudicated for the exact claim type and source population. Do not calibrate thresholds on the same cases used to report final accuracy. Report false acceptance and false abstention separately; do not hide a critical local error in a global average.

### 11.5 Metrics and reporting

Use task-specific measurements:
- claim acceptance precision/recall where adjudicated labels exist;
- unresolved/abstention rate and review resolution rate;
- false acceptance rate for high-impact structural claims;
- source inventory missing/duplicate/foreign identity counts;
- transformation traceability failures;
- archive/asset digest and reload failures;
- canonical target validity and profile certification failures;
- findings by evidence family, disposition and earliest failing stage.

Do not produce one universal confidence or completeness percentage. Any numeric confidence calibration is a separately qualified capability, not a generic Phase 6 prerequisite.

## 12. Migration and backward compatibility

Phase 6 strengthens independent V1 and the formal Canonical Document Contract. It must not create dual authority or require a wholesale rewrite.

1. Reuse the existing extraction archive, evidence models, source references, transformation records, CompletenessReport, source dispositions and snapshot contracts where they satisfy the target invariants.
2. Add versioned schema/profile extensions only after a gap audit. Preserve archive and canonical schema versions independently.
3. Do not rewrite historical extraction archives or snapshots in place. Missing historical evidence is unavailable/unknown, not absent.
4. Re-capture historical source only from a verified original source under an approved profile; preserve original archive and record new extraction identity.
5. Map legacy statuses to the controlled canonical disposition vocabulary through explicit, tested mappings. Never silently collapse empty/absent/failed/unsupported/unresolved/excluded.
6. Treat legacy outputs as migration inputs and regression references, not truth when source evidence contradicts them.
7. Keep legacy canonical writes/runtime paths out of V1; do not introduce a dual-canonical-authority period.
8. Update Book and API consumers only through versioned V1 projections that preserve unsupported/unresolved findings and source links.
9. Require deterministic snapshot reload and backward-compatible read strategy before cutover; historical reads must not silently reinterpret new fields.
10. Retire legacy paths only after source fidelity, ambiguity, completeness, persistence and consumer gates pass under the overall V1 migration plan.

## 13. Alternatives and trade-offs

| Alternative | Decision | Reason |
|---|---|---|
| One confidence score per page/document | Reject | Conceals local uncertainty and has no universal calibration semantics |
| Majority vote across library API outputs | Reject | Outputs may share upstream evidence/algorithms and are correlated |
| Force one best candidate for every ambiguity | Reject | Invents structure when source evidence does not decide |
| Store all ambiguity as log strings | Reject | Not queryable, scoped, traceable or composable |
| Create a new Phase 6 source archive | Reject | Duplicates authoritative source mould and creates divergence |
| Copy all raw evidence into canonical nodes | Reject | Bloats canonical content and duplicates archive ownership |
| Use final canonical nodes as completeness inventory | Reject | Unrecognized source content disappears from the accounting baseline |
| Compare only source and target counts | Reject | Missing and duplicate identities can cancel |
| One global completeness boolean/percentage | Reject | Hides capture, projection, reconciliation and certification differences |
| Treat no output as absent | Reject | Conflates empty result with unobserved, unsupported, unavailable and failed |
| Require human review for every tentative claim | Reject as universal policy | Unbounded operational cost; use targeted review for material/resolvable issues |
| Shared contracts over one source mould with family-specific claims/accounting | Adopt | Preserves ownership, avoids duplication and makes limits explicit |

## 14. Risks and decisions to close before implementation

### Risks
1. Existing evidence/archive types may not carry every locator or producer detail required by the formal contract.
2. Initial V1 model and content vocabulary may not represent all rich/ambiguous structures without loss.
3. Evidence dependencies may be undocumented, leading to false independent corroboration.
4. Claim records may proliferate if every low-level heuristic is treated as a material ambiguity.
5. Numeric confidence may be introduced before calibration data exists.
6. Claim dispositions and source dispositions may be conflated.
7. Different evidence families may use incompatible terminal inventory units/cardinality.
8. Source locators may be mistaken for globally stable identity across extraction versions.
9. Completeness reporting may become a percentage dashboard rather than identity-level reconciliation.
10. Review queues may grow without bounded prioritization and stopping conditions.
11. Historical archives may lack facets required by new profiles.
12. Certification may be overstated as semantic perfection.
13. Cross-phase integration may create multiple competing provenance/ambiguity stores.

### Decisions required
- Exact mapping of SD-20 claim/evidence/alternative semantics to existing interpretation contracts.
- Stable identity scope and locator-strength representation per source family.
- Authoritative terminal inventory units/cardinality for every in-scope family.
- Claim owner and acceptance policy for each structural relationship.
- Evidence dependency representation and independence criteria.
- Review prioritization policy and operator/annotation workflow.
- Transformation contract coverage beyond existing TextTransformation.
- Canonical V1 per-node evidence binding and snapshot versioning.
- Profile schema and required/optional facet policy.
- Status mapping between four SD-22 conceptual layers and five Canonical Document status dimensions.
- Certification blockers and allowed optional/unavailable dispositions.
- Historical archive handling and re-capture retention policy.
- Numeric confidence calibration governance, if any task later qualifies.

## 15. Acceptance gates and prioritized recommendations

### Must be true before implementation
1. A source/archive audit maps existing evidence and completeness types to SD-20–22; no parallel stores are proposed.
2. Each material claim has a specialist owner and exact source evidence references.
3. Claim assessment and canonical source disposition remain separate, with explicit mapping.
4. Evidence dependency/independence is represented sufficiently to prevent correlated-vote confidence.
5. The source mould is immutable and locators state their stability scope.
6. Meaningful transformations retain exact inputs, outputs, producer/version and configuration.
7. Every authoritative evidence family defines its terminal inventory unit and cardinality.
8. Inventory reconciliation is identity-based and enforces one terminal disposition per item.
9. Coverage distinguishes checked absence from not observed, unavailable, unsupported, failed and not checked.
10. The five contract status dimensions and four completeness layers are mapped explicitly.
11. Certification profiles declare mandatory/optional facets and cannot silently downgrade required capabilities.
12. Snapshot reload and Book projection preserve content, bindings, dispositions and limitations.
13. Representative independently adjudicated corpora exist for each claim type being qualified.
14. No uncalibrated numeric confidence or universal completeness percentage is used as an acceptance gate.

### Recommended priority
1. **First: source identity, immutable archive and locator qualification.** All later integrity depends on knowing exactly what was captured.
2. **Second: authoritative inventory and disposition mapping.** Without this, “complete” is untestable.
3. **Third: typed source-to-canonical binding and transformation provenance.** This makes every result diagnosable.
4. **Fourth: claim-level ambiguity and abstention.** Integrate with the specialist owners rather than building a universal resolver.
5. **Fifth: reconciliation and profile-relative certification.** Certify only the capabilities whose evidence and accounting are qualified.
6. **Sixth: persistence, Book and operational reporting.** Validate that integrity survives the real consumer path.

The principal engineering decision is to prioritize **evidence identity and accounting before algorithm sophistication**. Better heuristics cannot compensate for an untrustworthy source inventory or untraceable transformations.

## 16. Phase boundary and authorization

Phase 6 completes the proposed cross-cutting integrity design for Pipeline V1. It governs how Phases 1–5 express uncertainty, preserve original source evidence, trace canonical transformations and prove completeness against declared capture/certification profiles.

It does not replace any specialist design or assert that every source ambiguity can be resolved. A correct result may preserve unresolved alternatives, abstain from a structural claim, or remain uncertified because a required facet was not captured.

**Design only.** This document does not authorize production code, model/mapper changes, tests, schema or persistence migrations, API changes, viewer behavior changes, operational rollout or runtime configuration. Implementation requires explicit approval of the contract-gap audit, source inventory/cardinality matrix, profile policy, first vertical slice and acceptance corpus.

## 17. Repository and solution sources reviewed

**Solution designs**
- `docs/chatgpt/ideas/solutions/sd-20-structural-ambiguity-and-confidence.md`
- `docs/chatgpt/ideas/solutions/sd-21-source-fidelity-and-provenance.md`
- `docs/chatgpt/ideas/solutions/sd-22-completeness-and-information-loss.md`

**Foundational contracts and architecture**
- `docs/chatgpt/designs/canonical-document-contract-v1.md`
- `docs/chatgpt/designs/canonical-document-assessment/09-pipeline-v1-independent-architecture.md`

**Prior Pipeline V1 phases**
- `docs/chatgpt/designs/canonical-document-assessment/10-pipeline-v1-phase-2-table-reconstruction.md`
- `docs/chatgpt/designs/canonical-document-assessment/11-pipeline-v1-phase-3-figure-image-graphic-reconstruction.md`
- `docs/chatgpt/designs/canonical-document-assessment/12-pipeline-v1-phase-4-mathematical-scientific-notation.md`
- `docs/chatgpt/designs/canonical-document-assessment/13-pipeline-v1-phase-5-page-layout-and-cross-page-relationships.md`

**Repository model baseline**
- `src/learning_platform/models/v1/document.py`

**Status note:** Design documentation only. No Pipeline V1 production modules, model code, mapper code, tests, migrations, persistence/API contracts or runtime configuration are created or changed by this deliverable.
