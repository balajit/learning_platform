# SD-20 — Structural Ambiguity and Confidence

> **Solution Design — 2026-12-06**
>
> Represent uncertainty in PDF reconstruction as explicit, source-grounded assessments of individual claims and relationships. Preserve competing interpretations, distinguish evidence from inference, and make acceptance, abstention, and review decisions without converting ambiguity into invented structure.

## Design status

| Field | Value |
|---|---|
| Parent Problem Definition | PD-20 — Structural Ambiguity and Confidence |
| Group | Cross-cutting reconstruction integrity (PD-20–PD-22) |
| Status | Solution design complete for ambiguity representation, evidence assessment, confidence semantics, abstention, propagation, and validation requirements; empirical calibration and source-case qualification remain open |
| Evidence baseline | Existing PyMuPDF 2.2 / MuPDF 1.28.6 focused observations and seven source-page fixtures; external document-analysis, calibration, and PDF-structure research |
| Implementation | No production implementation or runtime behavior change is authorized by this solution design |

## 1. Problem context and evidence boundary

PDF reconstruction is an inference problem over a display-oriented source format. A PDF may expose characters, glyphs, text spans, drawing paths, image placements, annotations, object references, and optional logical structure, but those observations do not always uniquely establish the author's intended semantic structure. Multiple structures can produce the same visible page; extraction order can differ from reading order; an apparent table can be a layout device; a nearby label can belong to another figure; and incomplete or degraded source content can support several plausible readings.

PD-20 addresses the uncertainty that remains after the owning reconstruction problems have examined their evidence. It does not replace those problem owners or create a universal confidence score for the document. It defines how each owner expresses what is known, what is inferred, what competes, and what cannot currently be decided.

**The system must be able to say “not established.”** A structurally plausible result is not necessarily source-supported. A complete-looking document is not necessarily a faithful reconstruction. The absence of an ambiguity marker is not evidence that a decision is correct.

### 1.1 Core distinctions

The design separates six concepts that must not be collapsed:

1. **Observation certainty:** whether a source observation was captured and identified correctly (for example, a character code, bbox, path, image occurrence, page box, or tag-tree entry).
2. **Interpretation support:** how strongly the observations support a particular claim (for example, that a line is a table boundary or a label belongs to a figure).
3. **Alternative ambiguity:** whether other materially different interpretations remain plausible.
4. **Coverage / completeness:** whether relevant source observations or structures may be missing.
5. **Decision disposition:** whether the current evidence permits acceptance, requires qualification, or requires abstention.
6. **Calibration validity:** whether any numeric confidence estimate has been empirically shown to correspond to correctness for the applicable task and source population.

A confidence value cannot repair missing evidence, prove completeness, or resolve an alternative that has not been represented. Conversely, a directly observed fact need not be assigned a probability merely because a downstream relationship is uncertain.

### 1.2 Ownership boundaries

- **PD-00:** source/page identity, page boxes, coordinate spaces, transformations, and observation context.
- **PD-01–PD-19 and specialist solutions:** create the source observations and domain-specific structural claims, including text, notation, tables, figures, layout, and cross-page continuity.
- **PD-20 / SD-20:** represent ambiguity, competing claims, evidence support, confidence semantics, abstention, and review disposition across those owners.
- **PD-21:** preserves source fidelity and provenance for every observation, claim, and relationship.
- **PD-22:** evaluates completeness, omissions, unsupported reconstruction, and information loss.
- **Document output:** decides how accepted, qualified, and unresolved material is presented without silently converting tentative content into fact.

PD-20 does not re-adjudicate table topology, figure composition, text order, or page layout. It consumes their candidate assessments and ensures that unresolved choices remain visible and bounded.

## 2. Evidence model

### 2.1 Evidence classes

Every material claim must identify the evidence class and exact source references supporting it.

| Class | Meaning | Examples | Permitted use |
|---|---|---|---|
| DIRECT_SOURCE | Directly captured from the PDF or an authoritative source object | Character/glyph record, text origin and bbox, drawing item, image occurrence, annotation, page box, structure-tree entry | Establish the existence and recorded properties of that observation; does not automatically establish semantic role |
| VISUAL_SOURCE | Direct inspection of the original PDF appearance | Original page viewed at sufficient resolution; region-specific visual adjudication | Establish visible appearance and relationships that are visually discernible |
| STRUCTURAL_SOURCE | Explicit structural information encoded in the PDF | Tagged-PDF structure element, marked-content association, ParentTree/MCR/OBJR relationship, annotation linkage | Strong evidence of intended structure, subject to integrity and consistency checks |
| DERIVED_OBSERVATION | Output of a deterministic or library-provided analysis over source data | PyMuPDF text blocks, table candidates, layout JSON/Markdown, drawing bbox, image block, geometric transform | Generate candidates and measurable features; never treat as independent source truth merely because it is a separate API result |
| INFERRED_RELATION | A relationship derived from one or more observations | Character-to-line membership, text-to-cell ownership, caption-to-figure association, column membership | Accept only when the owning rules and evidence support the relationship; preserve alternatives otherwise |
| EXTERNAL_REFERENCE | Independent reference material about the source | Authoritative source description, separately supplied expected transcription, publisher data | Corroborate only within its scope and provenance; distinguish it from the PDF's own evidence |
| REVIEW_ADJUDICATION | A documented human decision based on inspected source evidence | Reviewer confirms a glyph, boundary, component grouping, or reading sequence | Record reviewer, scope, evidence inspected, decision, and unresolved limitations |

A derived view must not be counted as independent corroboration of the source observation from which it was computed. For example, agreement between `find_tables()`, `to_json()`, and `to_markdown()` is not three independent votes when the methods share layout analysis or source features. Agreement is useful as a diagnostic signal, but its dependence must be recorded.

### 2.2 Evidence quality dimensions

Evidence quality is multidimensional. The owner assesses the dimensions relevant to the claim rather than summing arbitrary points into one score.

- **Directness:** direct source observation versus inferred or transformed representation.
- **Specificity:** whether the evidence identifies the exact character, component, boundary, or relationship in question.
- **Geometric fitness:** whether the evidence uses the correct page frame, orientation, transform, and spatial scope.
- **Visibility / legibility:** whether the original source makes the relevant feature discernible at the inspected scale.
- **Independence:** whether corroborating observations arise from genuinely distinct evidence paths.
- **Consistency:** whether evidence agrees or exposes contradictions.
- **Completeness:** whether the relevant source modalities and region have been sufficiently observed.
- **Provenance integrity:** whether each observation can be traced to the exact document, page, object/occurrence, and capture context.
- **Applicability:** whether the evidence and rules are qualified for this document family, content type, and source condition.

The dimensions are recorded as evidence facts or qualitative assessments. They are not presumed to be statistically independent, and no universal numeric weights are specified.

### 2.3 Positive and negative evidence

The absence of an observation is not automatically evidence that the corresponding content or relationship does not exist.

Distinguish:
- **Observed absent:** the relevant source area was inspected with a modality capable of detecting the feature, and the feature is not present.
- **Not observed:** the capture or inspection did not produce evidence of the feature, but the modality may be incomplete.
- **Unavailable:** the required source, modality, or object could not be accessed.
- **Contradicted:** affirmative evidence supports an incompatible claim.
- **Not applicable:** the question does not apply to this source or structure.

For example, no extracted text in an image region does not prove that the image contains no text. No table candidate does not prove that no borderless table exists. A missing tagged structure tree does not prove that the visible page lacks logical structure.

## 3. Ambiguity representation

### 3.1 Claim-level uncertainty

Uncertainty attaches to a specific claim, not indiscriminately to an entire page or document. A claim may concern:

- identity (which character, glyph, image resource, or source object);
- membership (which characters belong to a line, which observations belong to a cell, or which components belong to a figure);
- boundary (where a region, cell, panel, or content span begins and ends);
- topology (row/column structure, nesting, spans, or component graph);
- order (character, line, block, table-cell, figure-panel, or cross-page sequence);
- semantic role (heading, caption, label, table, figure, equation, artifact);
- relationship (caption-to-figure, graph-to-data, footnote-to-anchor, continuation across pages);
- value/transcription (which visible character or numeric value is represented);
- completeness (whether content or components are missing).

A claim record must include:
- stable claim identity and claim type;
- subject and predicate / proposed relationship;
- candidate value or target;
- owning problem/solution;
- exact supporting and contradicting evidence references;
- applicable rules or decision rationale;
- alternatives considered;
- evidence limitations and scope;
- current confidence assessment and its semantics;
- disposition and any review requirement.

### 3.2 Alternatives are first-class

When multiple materially different interpretations remain plausible, preserve them as explicit alternatives under one ambiguity group. Each alternative must be independently traceable to its evidence and rationale.

Examples:
- one text block is either a two-column reading sequence or a single interleaved sequence;
- a ruled region is either one table or two adjacent tables;
- a line of text is either a figure caption or a nearby independent paragraph;
- a detached grid is either a component of a chart or a separate table;
- a glyph is either a minus sign or a hyphen;
- a superscript is either a mathematical exponent or a footnote marker.

Do not encode alternatives as duplicate accepted structures. A candidate is not accepted merely because it is the first, highest-scoring, or most convenient result.

### 3.3 Ambiguity scope and blast radius

Record the smallest scope that accurately contains the uncertainty:
- observation-local;
- character/token-local;
- relation-local;
- component-local;
- region-local;
- page-local;
- cross-page;
- document-global.

An unresolved relation between two figure components must not make their independently observed text, images, or geometry uncertain. An ambiguous table boundary must not erase known cell text observations. A page-level concern about rotation must not invalidate unrelated source identity facts.

Uncertainty propagates only along claims that depend on the uncertain claim. It must not spread merely because two records share a page, region envelope, or document.

### 3.4 Ambiguity is not always reducible to one winner

The design must represent:
- **exclusive alternatives:** exactly one candidate is intended, but evidence does not decide which;
- **non-exclusive alternatives:** multiple relationships may simultaneously be true;
- **partial support:** some members or edges of a composite structure are established while others remain unresolved;
- **nested uncertainty:** a higher-level group is supported while one internal component or relation is ambiguous;
- **conflicting evidence:** credible evidence supports incompatible claims;
- **unknown candidate space:** the observations may be incomplete, so the listed alternatives may not be exhaustive.

The last state is especially important: a closed list of candidates must not imply that all possible interpretations have been enumerated.

## 4. Confidence semantics and disposition

### 4.1 No universal confidence scalar

A single confidence score for a page, region, or document is prohibited as the primary representation. It conceals different error modes, can average away a critical local ambiguity, and can suggest statistical meaning that has not been demonstrated.

Keep these separate:

1. **Evidence assessment:** qualitative strength, directness, consistency, and limitations.
2. **Candidate ranking:** relative ordering among alternatives, if the owning method produces one.
3. **Probability of correctness:** a numeric estimate only when calibrated against representative adjudicated examples for the same task and applicable population.
4. **Decision threshold:** a policy choice based on error cost, review capacity, and consequence.
5. **Completeness assessment:** separate evidence about potentially missing source content or structure.

A model's raw score, geometric heuristic, native API preference, or rank among candidates is not a calibrated probability.

### 4.2 Qualitative evidence levels

Use the following controlled levels when a probability is unavailable or inappropriate:

| Level | Meaning | Required interpretation |
|---|---|---|
| ESTABLISHED | Direct source evidence or sufficiently strong independent evidence establishes the claim within its stated scope | May be accepted subject to source integrity and owner-specific rules |
| STRONGLY_SUPPORTED | Multiple relevant evidence signals support the claim, with no material unresolved contradiction | May be accepted only where the owning policy permits and the evidence is qualified |
| TENTATIVE | The claim is plausible but depends on incomplete, indirect, weak, or non-independent evidence | Must remain qualified; do not present as an unqualified fact |
| UNRESOLVED | Two or more materially different alternatives remain, or evidence cannot choose between them | Preserve alternatives and abstain from a singular assertion |
| CONFLICTING | Credible evidence supports incompatible claims and no authorized precedence rule resolves the conflict | Do not silently select one; preserve conflict and request targeted review where useful |
| UNASSESSED | No adequate assessment has been performed | Must not be treated as low-risk or accepted by default |

These are epistemic dispositions, not probability bands. Do not map them to percentages without empirical calibration.

### 4.3 PD-20 assessment dispositions

The evidence level and the PD-20 claim-assessment disposition are related but distinct. These labels describe whether a particular reconstruction claim is supported; they do not introduce a second canonical source-disposition vocabulary or replace the Canonical Document Contract v1 §9.

| Disposition | Meaning | Output behavior |
|---|---|---|
| ACCEPTED | Claim satisfies its owning acceptance policy | Emit as established structure with source references |
| ACCEPTED_WITH_QUALIFICATION | Core claim is supported but a bounded detail remains tentative | Emit only the supported portion and preserve the qualification |
| ALTERNATIVES_PRESERVED | Competing interpretations remain viable | Preserve candidate set; do not emit one as canonical |
| ABSTAINED | Evidence is insufficient or contradictory for the requested assertion | Omit the unsupported assertion while retaining observations and reason |
| REVIEW_REQUIRED | A targeted human/source review can materially resolve the question | Identify exact review target and evidence needed |
| UNAVAILABLE | Required evidence cannot be obtained in the current authorized context | Record the missing evidence and next possible action |

Abstention is a successful correctness outcome when the source does not justify a unique reconstruction. It is not a pipeline failure and must not be converted into an empty-but-successful claim.

### 4.4 Mapping to the canonical source-disposition contract

PD-20 assesses claims; the Canonical Document Contract records the disposition of source evidence. Keep the two dimensions separate and map them explicitly:

| PD-20 claim assessment | Canonical source disposition | Constraint |
|---|---|---|
| ACCEPTED | represented (or transformed when an explicit recorded transformation applies) | The claim is accepted; source accounting still requires the contract's authoritative target and provenance |
| ACCEPTED_WITH_QUALIFICATION | represented / transformed, with a scoped finding or qualification | Do not create a new source-disposition status solely for confidence |
| ALTERNATIVES_PRESERVED | unresolved | Preserve competing interpretations and evidence references |
| ABSTAINED | unresolved when captured evidence is ambiguous; unsupported only when the capability is not supported | Abstention reason must distinguish ambiguity from capability limitation |
| REVIEW_REQUIRED | unresolved | Review is a workflow action, not a new terminal source disposition |
| UNAVAILABLE | unavailable | Record which source or evidence could not be accessed |

The existing canonical contract's distinctions among represented, transformed, excluded, unsupported, unresolved, failed/extraction_failure, absent, unavailable, and not_applicable remain authoritative. PD-20 must not collapse or rename them.


### 4.5 Criticality-aware decisions

Thresholds must reflect the consequence of a wrong structural assertion. Examples of high-impact claims include:
- a digit, sign, decimal point, unit, or exponent in a scientific or financial value;
- a cell assignment that changes which row or column a value belongs to;
- a negative/positive relationship in a diagram;
- a footnote, warning, exception, or legal qualifier attached to the wrong paragraph;
- a caption or graph dataset associated with the wrong figure;
- a reading-order decision that changes the meaning of a multi-column or cross-page passage.

A high-impact claim may require stronger evidence or review even when its raw candidate score resembles that of a low-impact layout decision. Criticality must not be used to inflate confidence; it changes the acceptance policy, not the evidence.

## 5. Evidence combination and conflict handling

### 5.1 Evidence independence

Corroboration is meaningful only to the extent that evidence paths are independent for the specific claim.

Examples of correlated signals:
- `find_tables()`, layout JSON, and Markdown generated by the same library/layout engine;
- text blocks and words derived from the same underlying text extraction;
- multiple geometric features calculated from one bbox;
- repeated image-resource records that refer to one underlying object;
- two classifiers trained on overlapping data or sharing the same model family.

Examples of potentially independent evidence:
- original PDF visual inspection versus native text extraction;
- tagged-PDF structure references versus page geometry, if the tag tree is independently inspected;
- vector path boundaries versus text alignment, when they originate from distinct PDF objects;
- a separately authored source description versus an algorithmic candidate, provided the description's provenance is known.

Independence is claim-specific. Two modalities may be independent for character identity but correlated for region boundaries. Record dependencies rather than assuming every modality is independent.

### 5.2 No majority vote over correlated outputs

Do not resolve a conflict by counting API outputs, algorithms, or models. A majority of derived projections can share the same upstream error.

The adjudication order is:
1. establish exact source and observation identity;
2. verify coordinate frame, transform, and source scope;
3. classify the evidence path and dependency relationships;
4. identify the precise claim each observation can support;
5. check whether evidence is compatible, independent, and complete for that claim;
6. apply explicit owner-specific precedence rules, if already justified;
7. preserve alternatives or abstain if no rule resolves the conflict.

A source-native structure tree may provide strong intended-structure evidence, but it is not infallible. Tagged PDF can contain missing, semantically incorrect, or incorrectly ordered tags. Compare it with visible content and preserve discrepancies rather than treating tags as unquestionable truth.

### 5.3 Conflict precedence

There is no universal hierarchy that makes one modality authoritative for every claim. Use claim-specific precedence:
- original PDF source identity and raw observations govern what was encoded;
- original visual appearance governs what is visibly presented;
- valid tagged structure provides evidence of intended logical grouping/order;
- owning reconstruction rules interpret relationships;
- external descriptions corroborate only within their declared scope;
- derived API projections generate or rank candidates, but do not override source evidence by convenience.

If the source's visible presentation and tagged logical structure disagree, record both facts and the disagreement. Do not silently rewrite one to match the other.

### 5.4 Targeted re-examination

When additional evidence can resolve a conflict, define a bounded review question:
- exact page and source region;
- exact claim and competing alternatives;
- evidence already examined;
- evidence missing or suspected to be defective;
- smallest additional observation or visual inspection that could distinguish alternatives;
- expected stopping condition.

Re-examination must not repeatedly vary thresholds or tolerances until a preferred answer appears. If no new independent evidence is available, preserve the unresolved disposition.

## 6. Numeric confidence and calibration

### 6.1 When numeric confidence is permitted

A numeric probability may be exposed only if:
- the target event is explicit (for example, “this character transcription is correct” or “this source observation belongs to this cell”);
- correctness can be adjudicated against a source-grounded reference;
- a representative calibration corpus exists for the same task and materially similar document/source population;
- calibration and evaluation examples are separated at document/source level to prevent leakage;
- calibration quality is measured on held-out data;
- applicability limits, sample size, and calibration version are retained;
- distribution shift and unsupported document families trigger qualification or review.

If these conditions are not met, report qualitative evidence level and candidate alternatives. Do not invent 0–1 scores from heuristics.

### 6.2 Calibration is task- and population-specific

Calibration must be scoped by the actual decision target and relevant source strata, such as:
- character identity versus line membership versus table boundary versus semantic association;
- born-digital versus scanned/OCR-derived PDFs;
- document family, authoring system, or source organization where justified by evidence;
- language/script, typography, page rotation, image degradation, and layout complexity;
- library/model version and observation configuration.

A calibration for character recognition cannot be reused for table topology. A threshold learned on clean invoices is not a guarantee for scientific textbooks. A change to extraction version, preprocessing, model, or candidate-generation logic can invalidate the previous calibration.

### 6.3 Calibration and evaluation measures

When a numeric confidence model is eventually qualified, report complementary measures:
- reliability diagrams and calibration error (ECE or an appropriately defined alternative);
- Brier score or log loss for probabilistic quality;
- AUROC / AUPRC for error-risk ranking, with class prevalence;
- risk–coverage or selective-risk curves showing error rate as a function of accepted coverage;
- precision at the chosen acceptance threshold and residual error among accepted claims;
- abstention/review rate and review yield;
- subgroup performance and worst-group calibration;
- confidence intervals and sample counts.

No single metric establishes fitness. AUROC can rank errors while probabilities remain poorly calibrated. ECE can look favorable while rare high-impact errors remain. Accuracy can improve by abstaining on most difficult examples. Report coverage and abstention alongside error rates.

### 6.4 Conformal prediction

Conformal prediction is a possible future technique for constructing prediction sets or controlling marginal error under its assumptions. It is not a universal confidence score and does not guarantee conditional coverage for every document family, page type, or rare structural class.

If explored, prediction sets must preserve multiple candidate structures where appropriate. Calibration data must be representative and exchangeability assumptions must be examined. A large set or a set containing incompatible structural alternatives is a review signal, not a license to choose the first candidate.

Conformal methods are an extensibility seam, not a required part of the current solution. No algorithm or threshold is selected without a qualified corpus and demonstrated need.

## 7. Uncertainty propagation and composition

### 7.1 Dependency-aware propagation

Derived claims form a dependency graph. Each claim references its prerequisites. When a prerequisite becomes tentative, conflicting, or unresolved:
- dependent claims must be downgraded or marked blocked to the extent they rely on it;
- independent source observations remain unchanged;
- unaffected sibling claims remain accepted;
- the dependency path and reason for propagation are explicit.

Do not propagate a numeric confidence by multiplying or averaging parent scores unless a probabilistic model with validated dependency assumptions supports that calculation. Correlated evidence and shared prerequisites make naïve probability arithmetic misleading.

### 7.2 Partial structures

A structure can be partly established:
- table existence and outer boundary may be supported while one internal column boundary is unresolved;
- a figure and its image components may be established while one label association is tentative;
- a paragraph's characters may be established while its continuation to the next page is unresolved;
- graph identity may be established while its data association is partial;
- a mathematical expression may be transcribed while its two-dimensional operator grouping remains unresolved.

Represent the supported substructure and unresolved substructure separately. Do not downgrade the whole object if the uncertainty is local; do not promote the whole object merely because its main envelope is supported.

### 7.3 No confidence laundering through composition

A higher-level structure must not become more certain merely because it contains several lower-level claims. Composition can introduce new uncertainty:
- component grouping may be ambiguous even when each component is certain;
- reading order may be ambiguous even when all text is transcribed correctly;
- table topology may be ambiguous even when all visible lines are detected;
- a figure caption association may be ambiguous even when both caption and figure are independently identified.

The confidence/evidence assessment of a relationship is distinct from the assessments of its endpoints.

### 7.4 Output projection

Canonical output must distinguish:
- accepted source-backed content;
- accepted content with bounded qualifications;
- alternatives that must remain unresolved;
- observations retained for provenance but not promoted to structure;
- omitted/unavailable information with explicit reason where material.

Unresolved hypotheses must not be serialized as if they were accepted structure. If the output contract cannot express a particular uncertainty, the loss must be explicitly accounted for under PD-22; it must not be silently discarded.

## 8. Review and abstention policy

### 8.1 Review prioritization

Review is prioritized by the combination of:
- probability/risk of error where calibrated;
- consequence of an incorrect claim;
- ambiguity breadth and number of competing alternatives;
- downstream dependency count;
- evidence quality and availability of a resolving observation;
- expected review value relative to review cost.

A low-confidence but inconsequential spacing detail may be deferred. A moderately uncertain sign or cell assignment that changes meaning should be escalated. A review queue must show why an item is risky and what evidence would resolve it.

### 8.2 Review packet

A review packet for an unresolved claim contains:
- document and page identity;
- region and claim identity;
- original source crop or exact source location, with page frame and scale;
- alternatives, each with its supporting/contradicting observations;
- evidence provenance and dependency notes;
- reason for ambiguity;
- exact adjudication question;
- reviewer decision and rationale;
- remaining limitations and scope of the decision.

The review decision is scoped to the claim and evidence inspected. It does not automatically validate adjacent claims or every page from the same document family.

### 8.3 Abstention behavior

Abstain when:
- no candidate is adequately supported;
- two or more incompatible candidates remain and no precedence rule applies;
- source observations are incomplete for the requested decision;
- required visual/source evidence is unavailable;
- coordinate or identity integrity is uncertain;
- the relevant source family is outside the qualified population;
- the decision's consequence requires stronger evidence than is available.

Abstention must preserve source observations, alternatives, and reason codes. It must not fabricate a fallback value, infer a likely missing character from language context, force a regular grid, or silently accept a native API default.

## 9. Lifecycle integration

| Stage | PD-20 responsibility | Required invariant |
|---|---|---|
| Ingest / observe | Preserve observation quality, source identity, and capture limitations supplied by PD-00/PD-21 | Missing or failed observations are not represented as negative evidence |
| Candidate generation | Retain competing candidates and candidate-generation provenance | Candidate ranking is not acceptance |
| Detect / classify | Attach claim-level evidence and relevant uncertainty dimensions | Semantic labels do not exceed their supporting evidence |
| Resolve | Compare evidence dependencies, alternatives, contradictions, and owner-specific rules | No correlated vote counting or forced winner |
| Verify | Check source scope, coordinate frame, completeness, and claim-specific acceptance conditions | Verification is against the original source or qualified independent reference |
| Review | Produce bounded review packet and record adjudication | Human decision is traceable and limited to reviewed claims |
| Structure / compose | Propagate uncertainty through dependencies while preserving unaffected facts | No confidence laundering or page-wide contamination |
| Emit | Apply disposition policy and preserve material unresolved states | Tentative or unresolved claims are not emitted as unqualified facts |
| Persist / reload | Preserve claim identity, evidence references, alternatives, calibration version, and review history | Serialization does not erase or change uncertainty semantics |

## 10. Required conceptual record

The following is a claim-assessment checklist, not a new implementation schema or parallel provenance model. Reuse the Canonical Document Contract v1's existing SourceReference, TextTransformation, TransformationRecord, SpanProvenance, archive/page outcomes, and CompletenessReport wherever they already preserve the required facts. Add only decision-specific rationale, alternatives, evidence dependency, and assessment details that cannot be recovered from those records. Exact field names and serialization remain owned by the canonical document contract.

| Record element | Required information |
|---|---|
| Claim identity | Stable identifier, claim type, owning problem/solution |
| Claim content | Subject, predicate/relationship, candidate value or target |
| Scope | Source/document, page, region/component, coordinate frame where relevant |
| Evidence | Supporting, contradicting, and missing evidence references |
| Evidence characteristics | Evidence class, directness, independence/dependency, consistency, completeness, provenance |
| Alternatives | Candidate interpretations, mutual-exclusion semantics, and whether the set is exhaustive |
| Assessment | Qualitative evidence level; numeric probability only when qualified |
| Calibration | Task/population scope, calibration set/version, evaluation measures, date, limitations |
| Disposition | Accepted, qualified, alternatives preserved, abstained, review required, unavailable |
| Rationale | Rule, evidence, conflict, and acceptance/abstention explanation |
| Dependencies | Claims on which this claim relies and the propagation effect |
| Review | Requested question, reviewer, evidence inspected, decision, and scope |
| Change history | Prior assessments and reason for status changes; never silently overwrite a materially different conclusion |

## 11. Difficult cases and required handling

| Case | Ambiguity / risk | Required handling |
|---|---|---|
| Multiple APIs agree but share a layout engine | Correlated evidence mistaken for independent votes | Record shared derivation; use source/visual evidence or preserve uncertainty |
| Tagged structure conflicts with visible appearance | Logical intent and visual presentation disagree | Preserve both source facts and the discrepancy; do not assume tags are infallible |
| Text extraction order differs from page reading order | Native order over-trusted | Keep order alternatives; PD-02 owns reading-order decision |
| Borderless table versus aligned prose | Geometry supports both interpretations | PD-10 owns table classification; PD-20 requires alternatives and abstention if unresolved |
| Adjacent tables are merged by one candidate | Derived candidate overgeneralizes | Keep candidate topology alternatives; do not infer one table from a single API result |
| Character resembles multiple glyphs | Contextual guess can override source | Preserve candidate transcriptions and source crop; escalate critical signs/digits |
| Superscript versus footnote marker | Similar geometry, different semantics | Preserve both interpretations until surrounding structural evidence resolves it |
| Graph grid versus separate table | Proximity or value overlap causes false association/suppression | Apply SD-15 graph-data association; do not suppress independent tables on proximity alone |
| Figure label near two panels | Label association is ambiguous | Keep both candidate edges; do not attach label to nearest panel by default |
| Missing OCR text in a raster figure | Extraction absence mistaken for source absence | Record modality gap; visual inspection/OCR may be separately authorized |
| Page rotation or CropBox mismatch | Geometric evidence compared in incompatible frames | Block geometry-dependent claims until frame integrity is established |
| Cross-page continuation | Page-local evidence cannot uniquely establish continuity | PD-19 owns continuity; preserve candidate links and page-local facts |
| Repeated header/footer | Repetition may be pagination, content, or running section | Preserve role alternatives; do not classify from edge proximity alone |
| Low-quality scan or clipped content | Candidate set may be incomplete | Mark candidate space non-exhaustive; record unreadable/unavailable region |
| Semantic plausibility conflicts with source | Language/domain priors may “correct” visible content | Source evidence governs transcription; preserve discrepancy rather than silently correcting |
| A reviewer resolves one sample | Decision generalized beyond inspected case | Limit adjudication to its evidence scope; require separate population qualification |

## 12. Validation strategy

Validation must measure both the quality of accepted claims and whether the system recognizes when it should not decide. A system that emits plausible structures for every page but cannot identify uncertainty is not reliable.

### 12.1 Required corpus dimensions

The qualification corpus must include representative examples of:
- born-digital, scanned, hybrid, degraded, and partially clipped PDFs;
- single- and multi-column layouts, sidebars, footnotes, and overlapping content;
- ruled, borderless, merged, irregular, and adjacent tables;
- figures with raster/vector/text mixtures, multiple panels, detached components, and graph-associated data;
- mathematical/scientific notation with ambiguous glyphs, baselines, signs, units, and grouping;
- tagged and untagged PDFs, including malformed or semantically incorrect tags;
- rotation, CropBox offsets, transformed content, and non-orthogonal component frames where supported;
- repeated page furniture and cross-page continuation;
- adversarial cases where semantically plausible context conflicts with visible source evidence.

Use source-disjoint train/calibration/test partitions where learning or calibration is involved. Keep all pages from one document in a single partition to avoid leakage through repeated templates, fonts, authoring conventions, and recurring content.

### 12.2 Ground-truth annotation protocol

For each evaluated claim:
1. identify the original PDF and exact page/region;
2. record directly observable source facts separately from intended semantic interpretation;
3. annotate all materially plausible alternatives;
4. identify whether the candidate list is exhaustive;
5. record supporting and contradicting evidence;
6. adjudicate against the original PDF, not only extracted text or generated renders;
7. use independent annotators for high-impact or ambiguous cases and record disagreement;
8. retain unresolved cases where expert review cannot establish a unique answer.

Do not force a single gold label where the source itself is ambiguous or the annotation protocol cannot decide. Gold data must be allowed to encode alternatives, partial support, and unresolvable cases.

### 12.3 Required behavioral cases

| Test case | Expected behavior | Primary measure |
|---|---|---|
| Unambiguous direct source fact | Claim accepted with exact source reference | Claim accuracy and provenance integrity |
| Two plausible table boundaries | Alternatives preserved; no forced table | Alternative recall and false-accept rate |
| Correlated API agreement | Not treated as independent corroboration | Evidence-dependency correctness |
| Tagged/visual disagreement | Conflict preserved and reviewable | Conflict detection and silent-resolution rate |
| Ambiguous sign or digit | Candidate set or abstention when unsupported | Critical-span error and abstention recall |
| Partial figure composition | Supported components accepted; uncertain relation remains local | Partial-structure fidelity |
| Missing modality | Missing evidence marked unavailable, not absent | Missingness-state accuracy |
| Incomplete candidate set | Alternatives not falsely declared exhaustive | Open-set/unknown-case detection |
| Review resolves one local relation | Only dependent claims change | Change-scope and non-regression |
| Serialize and reload | Alternatives, evidence, status, and provenance remain identical in meaning | Round-trip semantic fidelity |
| Unseen document family | Numeric confidence not treated as qualified; conservative disposition | Out-of-distribution detection / selective risk |
| High-impact uncertain claim | Escalated or abstained at policy threshold | Critical error rate among accepted claims |

### 12.4 Metrics

Report metrics by claim type and source stratum, not only one document-wide average.

- **Accepted-claim accuracy:** proportion of accepted claims that are source-correct.
- **False-accept rate:** proportion of incorrect claims incorrectly emitted as accepted.
- **Selective risk / coverage:** error rate among accepted claims as coverage varies.
- **Abstention recall:** proportion of claims that should not be asserted that are correctly abstained or qualified.
- **Alternative recall:** whether materially valid alternatives are preserved.
- **Conflict detection rate:** proportion of source-grounded contradictions explicitly represented.
- **Calibration:** reliability and proper scoring measures where numeric probabilities are qualified.
- **Critical-span error:** errors affecting digits, signs, units, qualifiers, or structural ownership.
- **Completeness / omission:** missed source observations and unrepresented content, coordinated with PD-22.
- **Propagation locality:** whether uncertainty affects only dependent claims.
- **Review yield:** proportion of reviewed claims for which review changes or confirms the disposition usefully.
- **Provenance integrity:** fraction of claims and alternatives traceable to the correct source observations.
- **Round-trip fidelity:** preservation of claim meaning, alternatives, evidence, and status after serialization/reload.

Report sample counts, confidence intervals, per-class and worst-group results, and the rate of unresolved ground truth. Do not optimize a single aggregate metric at the expense of critical errors or abstention behavior.

### 12.5 Qualification status of current evidence

The existing seven-page PyMuPDF 2.2 evidence set supports the need to preserve conflicting candidates and avoid treating derived API projections as independent source truth. It does not provide adjudicated claim-level correctness labels, representative calibration partitions, or enough ambiguity cases to estimate numeric confidence. Therefore:
- no probability calibration is established;
- no numeric thresholds are selected;
- no measured false-accept or selective-risk claims are made;
- validation tables in this design are requirements, not executed tests.

## 13. Design decisions and open questions

| ID | Decision / question | Alternatives considered | Current disposition | Rationale / trigger |
|---|---|---|---|---|
| D20-01 | Is confidence one scalar per page or object? | Global score versus claim-local assessments | **Required now:** claim-level, multidimensional assessment; no universal scalar | Local ambiguity must not erase independently established facts |
| D20-02 | Are API outputs independent votes? | Majority vote versus evidence-dependency graph | **Required now:** record derivation and correlation; no vote counting | Shared engines and source features produce correlated outputs |
| D20-03 | Must every ambiguity select a winner? | Forced best candidate versus explicit abstention | **Required now:** preserve alternatives and abstain when unsupported | A plausible guess is not source evidence |
| D20-04 | Are qualitative levels probability bands? | Implicit percentages versus epistemic labels | **Required now:** qualitative labels have no numeric mapping | Avoid false precision |
| D20-05 | When may numeric confidence be exposed? | Raw model/heuristic scores versus empirical calibration | **Required now:** only after task- and population-specific held-out calibration | Confidence must have measurable correctness semantics |
| D20-06 | How does uncertainty propagate? | Page-wide downgrade versus dependency-local propagation | **Required now:** propagate only through dependent claims | Preserve unaffected source facts and structures |
| D20-07 | Can human review settle an entire document family? | Global generalization versus claim-scoped adjudication | **Required now:** review decisions apply only to inspected evidence | Avoid overgeneralizing one reviewed example |
| D20-08 | Is conformal prediction mandatory? | Mandatory method versus optional calibration technique | **Deferred:** retain as an extensibility seam | Requires representative calibration data and verified assumptions |
| D20-09 | Should review thresholds be universal? | Global threshold versus consequence-aware policy | **Required now:** decision policy accounts for error consequence and review cost; numeric threshold remains unselected | Different structural errors have different impacts |
| D20-10 | Can absence of a candidate prove absence of content? | Closed-world assumption versus explicit missingness | **Required now:** distinguish observed absent, not observed, unavailable, and not applicable | Extraction modality and candidate generation may be incomplete |
| D20-11 | Should uncertainty be hidden during output? | Emit only winner versus preserve qualifications/alternatives | **Required now:** output must not silently assert unresolved claims; contract limitations go to PD-22 | Downstream users need faithful uncertainty semantics |

**Required now**
- Claim-level evidence and uncertainty records with source provenance.
- Explicit alternatives, conflicts, missingness, and non-exhaustive candidate states.
- Separation of evidence strength, ranking, probability, decision threshold, and completeness.
- Evidence-dependency awareness and no correlated majority voting.
- Local uncertainty propagation and partial-structure preservation.
- Explicit accept, qualify, preserve alternatives, abstain, review, and unavailable dispositions.
- Validation of accepted correctness, abstention, critical errors, completeness, and round-trip fidelity.

**Extensibility seam**
- Task-specific calibrated probabilities and conformal prediction sets, only after representative adjudicated data and held-out qualification exist.
- Risk-based review prioritization using calibrated risk, consequence, and review value.

**Deferred**
- Numeric confidence values, universal thresholds, a learned confidence model, and conformal guarantees. Trigger: a representative source-disjoint adjudication corpus exists for a concrete claim type and measured operational need.
- Automated reviewer feedback loops. Trigger: an approved review workflow and governance for adjudication reuse are established.
- Cross-document confidence transfer. Trigger: evidence demonstrates stable calibration across independently held-out document families.

## 14. Dependencies

- PD-00 for source/page identity, coordinate frames, transforms, and observation context.
- PD-01–PD-19 and SD-10–SD-18 for domain-specific observations, candidates, and structural claims.
- PD-21 for source fidelity, identity, and provenance.
- PD-22 for completeness, omissions, and information loss.
- CanonicalDocument contract for the representation and serialization of qualified and unresolved claims.
- Original PDFs and independently adjudicated source cases for qualification.

## 15. Research references and design implications

1. **PDF Association, FAQ: AI and PDF.** Explains why PDF layout analysis is needed, why PDF is not equivalent to a simple HTML/text stream, and why annotations and metadata may carry important context. It supports retaining page/source context and not flattening a PDF into a single linear text projection. [PDF Association — AI and PDF](https://pdfa.org/faq-ai-and-pdf/).
2. **PDF Association, Tagged PDF Q&A and Best Practice Guide.** Tagged PDF can encode logical structure and intended order, but structure must be evaluated as source evidence rather than assumed to be infallible. [Tagged PDF Q&A](https://pdfa.org/resource/tagged-pdf-q-a/) · [Best Practice Guide](https://pdfa.org/wp-content/uploads/2023/07/Tagged-PDF-Best-Practice-Guide.pdf).
3. **W3C, Technique PDF3: Ensuring correct tab and reading order.** Reading order is tied to tag order in tagged PDFs, while complex pages can still contain incorrect structure. This supports checking structure against the visible source and preserving discrepancies. [W3C PDF3](https://www.w3.org/WAI/WCAG22/Techniques/pdf/PDF3.html).
4. **Rombach and Mehdiyev (2026), “Beyond Accuracy: Understanding Model Confidence in Key Information Extraction with Conformal Prediction.”** Demonstrates held-out split conformal prediction sets for entity-level extraction and shows that set size varies across field types. It supports calibrated sets and risk-aware abstention as a possible technique, not as a universal guarantee. [IJDAR, 2026](https://doi.org/10.1007/s10032-026-00572-y).
5. **Kim, Han, and Yang (2026), “Hallucination-aware evaluation and confidence-guided selective routing for hybrid VLM-OCR.”** Separates visible support, transcription accuracy, operational flags, and abstention; its results illustrate that lower error rates can coexist with very high abstention and that selective routing is domain-sensitive. [IJDAR, 2026](https://doi.org/10.1007/s10032-026-00620-7).
6. **OmniDocBench (CVPR 2025).** Provides a multidimensional document parsing benchmark spanning layout detection, tables, formulas, OCR, and end-to-end parsing. It is a useful benchmark reference, but its task metrics do not by themselves establish calibrated uncertainty or completeness. [OmniDocBench](https://github.com/opendatalab/OmniDocBench).
7. **Berg, Oepen, and Read (2012), “Towards High-Quality Text Stream Extraction from PDF.”** Describes the difficulty of recovering reading order and structure from a display-oriented format, including the need to combine low-level PDF evidence with layout analysis. [ACL Anthology](https://aclanthology.org/W12-3211/).

## 16. Change history

- **2026-12-06:** Initial solution design. Established claim-level ambiguity, evidence classes and dependency, alternatives, qualitative confidence semantics, calibrated numeric confidence constraints, conflict handling, dependency-local propagation, abstention/review dispositions, lifecycle integration, validation requirements, research basis, and explicit qualification gaps.
- **2026-12-06:** Reconciled claim-assessment dispositions and the conceptual record with Canonical Document Contract v1 §9–§10; reused existing provenance/disposition contracts rather than introducing a parallel source-status or evidence model.


## 17. Adversarial review addendum — PyMuPDF API evidence boundaries

**Review date:** 2026-12-06  
**Review disposition:** Revised; implementation remains unauthorized.

The design correctly separates source observations, derived candidates, claims, and confidence. The main implementation risk is treating a convenient PyMuPDF result as if it were either an independent source observation or a semantic decision. The following API boundaries are mandatory when applying this design.

### 17.1 API outputs and the claims they can support

| PyMuPDF API / observation | Useful evidence | It does not establish by itself |
|---|---|---|
| `Page.get_text("rawdict")` / TextPage raw-dict extraction | Character-level Unicode text, character boxes/origins and span/line/block context | Glyph identity beyond the returned character value, semantic roles, or human reading order |
| `Page.get_texttrace()` | Low-level text trace, character codes/glyph IDs, font/style/geometry details and paint sequence (`seqno`) | A universally correct Unicode transcription or paragraph/equation semantics |
| `Page.get_bboxlog()` | Ordered paint-operation bounding boxes and object categories; can expose later paint that overlaps earlier content | Exact object identity, semantic ownership, or a complete content inventory |
| `Page.get_drawings(extended=True)` | Vector paths, drawing properties, grouping/clip/layer context where exposed | Diagram meaning, connector semantics, or whether a path is a table border |
| `Page.find_tables()` | Table candidates, candidate boundaries and cell topology | Proof that a candidate is a table, that no borderless table exists when none is returned, or that adjacent candidates should be merged |
| `Page.get_image_info()` | Image display occurrences and their placement/transform metadata | A complete image-resource inventory or semantic figure grouping |
| `Page.get_images(full=True)` / `Document.get_page_images()` | Page-referenced image resources and referencer information | Images actually painted on the page; referenced resources can be unused |
| `Page.get_fonts()` / `Document.get_page_fonts(full=True)` | Referenced font resources and their page/XObject referencers | Actual font-use occurrences; the resource list can be a superset of fonts used |
| `Page.get_links()`, `Page.annots()`, `Page.widgets()` | Explicit link, annotation and widget records, destinations and bounds where exposed | Completeness of all visible labels or correctness of a relationship inferred from proximity |
| `Document.get_toc()`, `Document.get_page_labels()` | Source-provided outline entries and page-label definitions | A complete or correct semantic section hierarchy; TOC entries can be missing, stale or incorrectly targeted |
| `Document.to_json()`, `to_markdown()`, `to_text()`, `to_chunks()` | Convenient higher-level layout, reading-order and content candidates | Independent corroboration of lower-level APIs, lossless source capture, or authoritative canonical structure |

API results derived from a common TextPage, layout engine, display list or shared source feature must be recorded as correlated evidence. Agreement between raw-dict text, Markdown, JSON and chunks is not four independent votes. A new API or output format does not become independent merely because it has a different method name.

### 17.2 Claim-specific API use

- **Character identity:** compare raw-dict character values with `get_texttrace()` glyph/code evidence and the original rendered crop. Keep Unicode value, glyph ID and visual appearance distinct. Do not use a glyph ID as a cross-font character identity.
- **Visibility and occlusion:** use `get_bboxlog()` paint order and matching `seqno` values from text traces/drawings to identify possible covering or hidden content. Treat overlap as a review signal, not proof that text is invisible or irrelevant.
- **Tables and layout:** use `find_tables()` and layout outputs to generate candidates; check against source geometry, text ownership, drawing paths and the original page. A no-table result is not negative evidence unless the capture/inspection profile is qualified for that table family.
- **Figures and diagrams:** distinguish image resources, displayed image occurrences, vector paths and text labels. Proximity and common page location do not establish component ownership.
- **Navigation:** preserve TOC, page labels and link destinations as source-provided facts, while separately validating destination resolution and visible heading correspondence.
- **Tagged structure:** where the supported PyMuPDF API surface does not expose the required logical structure or marked-content relationship, record that capability gap. Do not infer that the PDF is untagged or unstructured from the absence of a high-level result; any lower-level xref inspection must be separately qualified and must not be described as a complete tagged-PDF parser.

### 17.3 Additional ambiguity cases

| API-specific case | Required disposition |
|---|---|
| Raw text order differs from `sort=True`, Markdown, or `to_chunks()` | Preserve source order and candidate reading orders; PD-02 owns the decision |
| `get_texttrace()` reports a glyph/code that disagrees with extracted Unicode | Preserve both observations and visual crop; do not silently substitute one |
| `get_bboxlog()` indicates overlap or later paint | Record possible occlusion and inspect the original render; do not delete covered observations |
| `find_tables()` returns zero-cell, overlapping or merged candidates | Preserve the candidate anomaly and source geometry; do not promote invalid topology |
| `get_images()` lists a resource absent from `get_image_info()` | Treat as referenced-but-not-observed-as-displayed, not as a missing visible image |
| TOC/link target is invalid or points to an unexpected region | Preserve the source link/outline and record the resolution discrepancy |
| An API is absent, unsupported, errors, or changes between pinned versions | Record unavailable/failed capability and version; do not convert it to observed absence |

### 17.4 Required API qualification

Before an API result is used as a decision signal, qualify its behavior against the exact PyMuPDF/MuPDF version and the relevant source fixture. Record the API name, parameters/flags, coordinate frame, output family, version, warnings/errors and known shared derivation. Test rotated pages, CropBox offsets, clipping, hidden/overprinted text, optional-content layers, nested Form XObjects, repeated image placements, malformed tables and mixed text/vector figures.

The current design's qualitative evidence levels and abstention rules remain unchanged. These API observations refine the evidence available to an owning problem; they do not create a universal confidence score or a second source-of-truth model.

**References:** [Page API](https://pymupdf.readthedocs.io/en/latest/page.html), [TextPage API](https://pymupdf.readthedocs.io/en/latest/textpage.html), [Document API](https://pymupdf.readthedocs.io/en/latest/document.html), [Functions and low-level trace APIs](https://pymupdf.readthedocs.io/en/latest/functions.html), [PyMuPDF change log](https://pymupdf.readthedocs.io/en/latest/changes.html). API documentation was checked 2026-12-06; the repository-pinned version remains the qualification authority.

### 17.5 Review completion

The design now explicitly prevents API-name counting, candidate-to-fact promotion, false negative evidence from empty API results, and conflation of resource inventories with visible occurrences. The review does not claim that every listed API has been exercised against the complete source corpus; that remains version-pinned qualification work.

## 18. Independent adjudication authority for notation — EQB-09

AI-generated readings, confidence estimates and self-adjudication are review aids, not independent semantic ground truth. An AI review may identify alternatives and likely defects, but it cannot fill the human reviewer/approval fields or close an independent-oracle gate.

For notation cases:
- inspect the rendered page/crop and source evidence, not only the generation JSON or LaTeX source;
- record all materially plausible readings and the source evidence that distinguishes them;
- use explicit dispositions such as approved, ambiguous, insufficient_visual_evidence, fixture_defect, unsupported_by_profile, pending_second_review and rejected;
- preserve the exact fixture revision, PDF hash, page/region, P1/P2 references and canonical owner path;
- require a second qualified reviewer for ambiguous/disputed cases or owner-reported contradictions;
- keep owner-reported working status separate from approved semantic interpretation.

An unresolved or fixture-defective case is not forced into an expected parse. The oracle can qualify a narrower profile by explicitly excluding a case with a reason, but cannot silently omit it from coverage accounting.
