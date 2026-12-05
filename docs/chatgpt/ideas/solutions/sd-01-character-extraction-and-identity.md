# SD-01 — Character Evidence Inventory and Glyph Correspondence

> **Working solution design — 2026-12-05**
>
> This is the first worked Solution Design (SD) for PD-01. It records a candidate solution set and evidence gathered so far. It is not a validated algorithm, an approved production data model, or implementation authorization. Refine it as the investigation proceeds; preserve earlier reasoning and record superseding decisions explicitly.

## Design status and evidence discipline

| Field | Value |
|---|---|
| Solution Design ID | SD-01 |
| Parent Problem Definition | PD-01 — Character Extraction and Identity |
| Primary objective | Establish and preserve character-level evidence reported by PyMuPDF and assess correspondence to text-trace glyph events without silently correcting or semantically reinterpreting the source |
| Current state | Working design; exploratory corpus inspection performed; algorithm validation incomplete |
| Primary sample | `e_equations.pdf` |
| Corpus | Seven one-page PDF fixtures and their captured PyMuPDF observation bundles |
| Authoritative evidence | Original PDF bytes and the corresponding source-hash-bound PyMuPDF observation bundle |
| Excluded evidence | Existing learning-platform pipeline output as an oracle for expected source behavior |
| Implementation status | No production implementation authorized or performed |
| Existing investigation record | docs/chatgpt/ideas/solutions/pd-01-character-extraction-and-identity.md (retained as the evolving investigation record; this SD does not replace it) |

### Evidence classifications

| Classification | Meaning |
|---|---|
| **Direct observation** | A value or structure present in the original PDF or captured PyMuPDF observation bundle |
| **Source-visible** | A feature visible in a rendering of the original PDF, with renderer/version recorded |
| **Evidence-supported interpretation** | A conclusion supported by identified observations and corroborating evidence |
| **Hypothesis** | A proposed explanation or algorithmic approach that has not yet been established |
| **Ambiguous / undetermined** | Available evidence does not distinguish competing interpretations |
| **Unavailable** | Required evidence was not captured or is not exposed by the selected observation path |

A PyMuPDF character value is not automatically proof of the visual or semantic identity of a rendered mark. A visible mark is not necessarily a text character. A correspondence between two extraction observations is not, by itself, proof of the underlying PDF character code or semantic meaning.

## 1. Problem context and evidence boundary

PD-01 asks what characters are represented in the PDF, what character and glyph information is available, and where extracted character observations differ from their visual representation.

This design approaches the problem independently of the existing document pipeline. The objective is to establish what can be reconstructed from the original PDF and deterministic PyMuPDF observation structures—not to make existing pipeline output look more plausible.

The design has four cooperating responsibilities:

1. Preserve each character observation exactly as reported by PyMuPDF, including its original extraction hierarchy and provenance.
2. Preserve text-trace glyph events independently and assess whether they correspond to character observations.
3. Enrich unresolved or conflicting cases with font/PDF mapping evidence owned by PD-23.
4. Use source rendering to adjudicate selected visual-correspondence questions without claiming semantic meaning that the evidence does not establish.

The output is an evidence inventory and a set of separately recorded assessments. It is not a corrected text string, reading-order reconstruction, mathematical parser, or semantic character classifier.

### 1.1 Identity distinctions that must remain separate

The design must not collapse these distinct concepts:

1. **PDF character code** — the code value represented in a PDF text-showing operation.
2. **CID** — a character identifier used by applicable composite-font mechanisms.
3. **Glyph ID** — an index in a particular font program's glyph set.
4. **Unicode value** — the Unicode value reported by PyMuPDF or established through a PDF/font mapping.
5. **Glyph outline / rendered mark** — the shape produced by the font and rendering process.
6. **Grapheme / user-perceived character** — a character as perceived by a reader, potentially represented by multiple Unicode values.
7. **Semantic role** — a contextual interpretation such as Greek letter, vector marker, operator, exponent, footnote marker, or prose character.

These may correspond one-to-one in simple cases. The design must also support one-to-many, many-to-one, conflicting, and unresolved relationships.

### 1.2 Evidence boundary

The normal input is a captured PyMuPDF observation bundle with a known source hash, capture version/configuration, page context and observation hierarchy. It is not an arbitrary customer-data interface and does not require every downstream operation to reopen an arbitrary PDF.

The original PDF remains available as an authoritative source for targeted investigation, including PDF-object/font mapping inspection and reproducible rendering. Those activities are triggered when the captured observations do not answer a question. They do not replace or mutate the original capture.

PD-01 must provide character evidence and explicit absence/uncertainty to adjacent problems. It does not own:
- Reading-order reconstruction — PD-02.
- Word, sentence, paragraph and grapheme grouping — PD-03, with character evidence retained by PD-01.
- Baseline and spatial relationship interpretation — PD-04.
- Mathematical recognition and structure — PD-05 through PD-09.
- Table and figure structure — PD-10 through PD-16.
- Vector drawing reconstruction — PD-17.
- Ambiguity, provenance and completeness concerns — PD-20 through PD-22.

### 1.3 Identity and interpretation boundary

A character record may state what PyMuPDF reported. A glyph correspondence or semantic interpretation must state what additional evidence supports it. If the source evidence does not establish the relationship, preserve the uncertainty.

## 2. Available input and context

PD-00 owns source/document/page identity, page geometry, coordinate systems, transformations and shared observation context. SD-01 consumes that context by reference. PD-23 owns font resource and glyph characterization. SD-01 retains applicable font-context references and consumes PD-23 findings rather than independently redefining font evidence.

| Input / context | Source | Use in SD-01 | Boundary / qualification |
|---|---|---|---|
| Capture envelope | Captured observation bundle | Establish source hash, capture identity, PyMuPDF/MuPDF versions, capture configuration and page count | Different source hashes or incompatible capture runs must not be silently combined |
| Page context | PD-00 and page observations | Establish page identity, coordinate space and page transformations | SD-01 does not redefine page geometry or coordinate transforms |
| Raw character observations | Page.get_text("rawdict", sort=False) | Primary character observations: exact c, origin, bbox, synthetic and original block/line/span/character path | Preserve every entry and its native hierarchy; do not normalize or discard |
| Text structure context | rawdict / dict | Retain containing block, line and span context and original extraction order | Extraction hierarchy is not necessarily semantic document structure |
| Word observations | words extraction | Optional comparison evidence | Not a substitute for character observations and not authoritative for character identity |
| Text-trace events | Page.get_texttrace() | Independent glyph-event observations, including character value, glyph ID, origin, bbox, font and rendering properties | Different hierarchy and potentially different cardinality/content from rawdict; no index-based pairing |
| Page font observations | Document.get_page_fonts() capture and PD-23 | Retain font-context references for each applicable character/glyph event | Font names alone do not establish resource or font-program identity |
| PDF-level mapping evidence | Original PDF font dictionaries, encodings, CMaps, ToUnicode, marked content such as /ActualText, and font programs | Targeted enrichment when captured observations are insufficient | PD-23 owns the font/resource investigation; availability varies by PDF |
| Rendered source region | Original PDF rendered with recorded renderer/version and page transform context | Visual correspondence checks for selected cases | Visual appearance does not by itself prove Unicode or semantic identity |
| Drawing/image observations | Captured drawing and image observations; PD-13/14/17 | Establish whether a source-visible mark may have no text-character observation and route it to the correct problem | SD-01 does not fabricate a character record for a path or image |

### 2.1 Current corpus evidence

The repository contains seven one-page PDFs and corresponding observation bundles. The capture metadata identifies PyMuPDF/MuPDF 1.28.2 for all seven. The source PDF hash recorded in the e_equations.pdf observation bundle was checked against the supplied fixture; the hashes matched.

The following exploratory analysis was performed directly against the stored observation bundles. The exact-key comparison used page, reported Unicode value, exact origin coordinates and reported font name. It is a diagnostic comparison, not an approved matching algorithm or proof of glyph identity.

| Source PDF | Rawdict characters | synthetic=true | Non-synthetic rawdict | Text-trace character events | Exact-key candidate matches | Unmatched rawdict / trace events |
|---|---:|---:|---:|---:|---:|---:|
| a2_p09.pdf | 1,914 | 29 | 1,885 | 1,890 | 1,885 | 0 / 5 trace-only |
| e_equations.pdf | 1,882 | 8 | 1,874 | 1,874 | 1,874 | 0 / 0 |
| chem_p12.pdf | 3,825 | 22 | 3,803 | 3,803 | 3,801 | 2 / 0 |
| a2_p19.pdf | 2,405 | 15 | 2,390 | 2,446 | 2,390 | 0 / 56 trace-only |
| t_periodic.pdf | 2,228 | 0 | 2,228 | 2,229 | 2,228 | 0 / 1 trace-only |
| t_quantities.pdf | 1,741 | 19 | 1,722 | 1,722 | 1,722 | 0 / 0 |
| bigler_p314.pdf | 1,861 | 2 | 1,859 | 1,859 | 1,859 | 0 / 0 |

**What this establishes:**

- The two observation views are not guaranteed to have identical cardinality.
- The exact-key comparison found complete rawdict-to-trace candidate coverage in e_equations.pdf, t_quantities.pdf and bigler_p314.pdf.
- a2_p09.pdf, a2_p19.pdf and t_periodic.pdf contain trace-only events under this comparison. The unmatched events inspected were spaces.
- chem_p12.pdf contains two rawdict entries reported as U+0001 where text trace reports U+FFFD at the same origin and font context, with glyph ID 1. The different reported values must remain a discrepancy; neither value may be silently substituted for the other.
- In e_equations.pdf, 1,874 non-synthetic rawdict character entries and 1,874 text-trace character events had exact matches on reported value, origin and font name. Eight rawdict entries were marked synthetic and had no corresponding text-trace character event in this count.

These are corpus observations from the stored 1.28.2 captures. They do not establish that the same key is sufficient for other PDFs, that all candidate matches are unique in every case, or that the resulting Unicode values describe the visible or intended symbols.

### 2.2 Capture-version qualification

The supplied original e_equations.pdf fixture was also inspected locally using PyMuPDF 1.26.7 / MuPDF 1.26.12. That extraction reported 47 text blocks, 228 spans and 1,884 rawdict character entries, compared with 46 text blocks, 233 spans and 1,882 characters in the stored 1.28.2 capture.

The source PDF hash is the same, but the extraction observations differ. A local rendering was also viewed using 1.26.7; it is useful for visual orientation only and is not a version-matched visual adjudication of the 1.28.2 capture.

**Design consequence:** capture version, MuPDF version, extraction options and source hash are part of the evidence identity. A new capture is a new observation set. It must not overwrite the previous one or be treated as interchangeable merely because the source PDF is the same.

## 3. Solution set

The candidate solutions below are complementary responsibilities. They are not mutually exclusive alternatives. Together they form the proposed SD-01 approach.

| Solution ID | Candidate solution | Purpose | Relationship | Current status |
|---|---|---|---|---|
| SD-01-S1 | Source-preserving character inventory | Preserve each rawdict character observation and its native provenance | Mandatory baseline; feeds all other solutions | Proposed |
| SD-01-S2 | Conservative character-to-glyph correspondence | Correlate rawdict character observations with text-trace glyph events while preserving mismatches and ambiguity | Consumes S1 and independent text-trace observations | Proposed; matching strategy unresolved |
| SD-01-S3 | Targeted PDF/font mapping enrichment | Investigate PDF character codes, CIDs, mappings and font/glyph evidence for selected unresolved cases | Cooperates with PD-23; invoked on demand | Proposed; PD-23 evidence required |
| SD-01-S4 | Source-visible correspondence adjudication | Compare selected character/glyph observations with the rendered original PDF | Verification/enrichment path; not required to semantically classify every character | Proposed; renderer/version controls unresolved |

### 3.1 Lifecycle participation

Each candidate solution has its own lifecycle participation table. The repetition is intentional: it makes the responsibility of each solution explicit at every stage. A stage must not be omitted.

- **Applicable** means this solution performs work at the stage.
- **Not Applicable** means this solution has no responsibility at that stage.
- **Undetermined** means participation depends on an unresolved contract or design decision; it is not a synonym for Not Applicable.

#### SD-01-S1 — Source-preserving character inventory

| Stage | Participation | What happens in the context of this solution |
|---|---|---|
| Ingest | Applicable | Validate capture identity and consume the rawdict observation plus PD-00 page context |
| Segment | Applicable | Enumerate every rawdict character entry and preserve its original block/line/span/character address |
| Detect | Applicable | Identify malformed or unavailable character observations and preserve unusual values/flags for downstream assessment; do not assign semantic roles |
| Resolve | Not Applicable | S1 does not correlate rawdict characters with text-trace events or resolve font mappings; those responsibilities belong to S2/S3 |
| Verify | Applicable | Check that every captured rawdict character entry is represented once in the inventory and remains traceable to its original location |
| Emit | Applicable | Emit immutable RawCharacterObservation records with exact values, geometry, parent context and provenance |
| Structure | Undetermined | The inventory preserves the rawdict parent hierarchy before Structure. Whether and how those evidence records are linked into canonical document nodes remains unresolved |
| Attach | Undetermined | The mechanism for persisting or attaching detailed character records to canonical output has not been decided |

#### SD-01-S2 — Conservative character-to-glyph correspondence

| Stage | Participation | What happens in the context of this solution |
|---|---|---|
| Ingest | Applicable | Consume S1 character observations, text-trace observations and their shared capture/page context |
| Segment | Applicable | Enumerate text-trace runs and glyph events independently, retaining run/event locators and run-level properties |
| Detect | Applicable | Identify strict matches, unmatched events, Unicode disagreements, multiple candidates and other correspondence anomalies |
| Resolve | Applicable | Generate and assess candidate links between rawdict characters and text-trace glyph events without index-based pairing or forced one-to-one matching |
| Verify | Applicable | Verify candidate uniqueness and correspondence rules against source evidence and controlled cases; retain unsupported candidates as ambiguous/conflicting |
| Emit | Applicable | Emit separate correspondence assessments linking immutable rawdict and trace observations |
| Structure | Not Applicable | S2 establishes evidence correspondence only; it does not reconstruct reading order, mathematical structure or semantic document hierarchy |
| Attach | Undetermined | The persistence/linkage mechanism for correspondence assessments has not been decided |

#### SD-01-S3 — Targeted PDF/font mapping enrichment

| Stage | Participation | What happens in the context of this solution |
|---|---|---|
| Ingest | Applicable | Consume selected S1/S2 observations, PD-23 font evidence and the original PDF reference needed for targeted inspection |
| Segment | Not Applicable | S3 does not segment page text or create character observations; it investigates selected font/resource mappings |
| Detect | Applicable | Select cases requiring lower-level evidence, including private-use/control values, glyph ID zero, Unicode conflicts or unresolved correspondence |
| Resolve | Applicable | Investigate applicable PDF character codes, CIDs, encodings, CMaps, ToUnicode mappings and font-program evidence through PD-23 |
| Verify | Applicable | Check mapping claims against the actual PDF/font evidence and record missing, conflicting or unavailable evidence |
| Emit | Applicable | Emit a linked PDF/font mapping assessment without changing the original character or trace observations |
| Structure | Not Applicable | S3 does not reconstruct page, text or semantic document structure |
| Attach | Undetermined | The persistence/linkage mechanism for PD-23 enrichment evidence has not been decided |

#### SD-01-S4 — Source-visible correspondence adjudication

| Stage | Participation | What happens in the context of this solution |
|---|---|---|
| Ingest | Applicable | Consume selected character/correspondence records, the original PDF reference and PD-00 page/coordinate context |
| Segment | Not Applicable | S4 does not create character or glyph-event segments; it inspects a selected source region identified by existing evidence |
| Detect | Applicable | Select ambiguous, conflicting, unusual, missing-text or validation-sample cases for visual inspection |
| Resolve | Applicable | Assess whether the selected extracted character/glyph evidence corresponds to the visible mark, without assigning semantic role solely from appearance |
| Verify | Applicable | Render the source with recorded renderer/version and compare the selected region against the captured observations and applicable PD-23 evidence |
| Emit | Applicable | Emit a visual correspondence assessment with source-region, renderer and provenance references |
| Structure | Not Applicable | S4 does not reconstruct mathematical, graphical or document hierarchy |
| Attach | Undetermined | The persistence/linkage mechanism for rendered evidence and visual assessments has not been decided |

**Stage mapping qualification:** the agreed lifecycle vocabulary includes Emit as a distinct transformation responsibility. The package documentation lists Ingest, Segment, Detect, Resolve, Verify, Structure and Attach; emit.py documents the bridge from verified layout blocks to canonical node dictionaries before Structure. This mapping describes the current repository implementation, not an assertion that its existing output is the expected result of this independent investigation. No Scan stage is introduced.

### 3.2 Process overview

The proposed end-to-end process is:

1. **Validate the evidence envelope.** Confirm source hash, capture identity, page identity, PyMuPDF/MuPDF versions, extraction options and PD-00 coordinate context. Reject or quarantine incompatible evidence combinations.
2. **Inventory rawdict characters.** Traverse the captured rawdict in its original order. Create one observation record for every character entry and retain the original block, line, span and character indexes. Preserve the exact c string and all reported properties.
3. **Inventory text-trace glyph events independently.** Traverse every text-trace run and its character events. Preserve the run context, event index, reported Unicode value, glyph ID, origin, bbox, font and available rendering properties. Do not zip or align the two arrays by index.
4. **Run conservative candidate correlation.** Generate candidate links using explicitly recorded evidence. Start with strict equality evidence. Keep rawdict-only and trace-only events. A differing Unicode value must be recorded as a discrepancy, not normalized into a match.
5. **Detect cases requiring enrichment.** Route ambiguous, unmatched, conflicting, private-use, control, unknown-mapping or otherwise unusual cases to targeted investigation. Do not require expensive PDF-object or visual analysis for every ordinary character.
6. **Enrich from PD-23 and the original PDF where necessary.** Resolve font-resource identity, PDF character codes, CIDs, CMaps, ToUnicode and glyph evidence only where available and relevant. Record the exact source and method of each additional observation.
7. **Adjudicate selected visual correspondence.** Render the original page under a recorded renderer/version and compare the selected source region. Record whether appearance is corroborated, inconsistent or unresolved. Do not infer semantic role solely from appearance.
8. **Emit the evidence inventory.** Emit raw character observations, trace events, correspondence assessments, provenance and unresolved cases as distinct linked records.
9. **Hand off without semantic overreach.** Make the evidence available to downstream problem solutions. Reading order, mathematical role, superscript/subscript, graphical composition and other semantic relationships remain with their owning PDs.

The process has two important properties:

- **Evidence is additive, not destructive.** Enrichment adds an assessment or a new evidence reference. It never replaces the original PyMuPDF observation.
- **Uncertainty is a valid result.** A character may remain observed but uncorrelated, correlated but visually unresolved, or visibly represented without a corresponding text-character observation.

### 3.3 Algorithm design

#### 3.3.1 Algorithm A — Build the source-preserving character inventory (SD-01-S1)

**Purpose:** create a complete, addressable inventory of rawdict character observations without changing their reported content.

**Inputs:**
- Source/capture identity and PD-00 page context.
- pages[].text.rawdict.
- Extraction options and capture metadata.

**Candidate procedure:**

1. Validate that the page and rawdict observation are present and that capture state is known.
2. Traverse the rawdict blocks, lines, spans and chars arrays in their captured order.
3. For every character entry, retain its exact location in the source hierarchy: page index, block index, line index, span index and character index.
4. Preserve the exact c string. Record its Unicode code-point sequence as a derived descriptive value; do not normalize, replace, trim or split the original string.
5. Preserve origin, bbox, synthetic and all applicable containing-span properties as reported.
6. Retain the parent span/font context by reference to PD-23. Do not treat the reported font name as a globally unique font identity.
7. Emit one raw-character observation record per captured character entry, including entries marked synthetic.
8. Preserve malformed, missing or unavailable fields as explicit observation conditions; do not interpret null or absence as an empty value.

**Conceptual output record — RawCharacterObservation**

| Field group | Candidate content | Rule |
|---|---|---|
| Evidence identity | Source hash, capture ID, page index | Identifies the exact source and capture run |
| Observation locator | View name, block/line/span/character indexes | Locator is capture-specific; it is not a semantic or cross-version character identity |
| Reported value | Exact c string and derived code-point list | Exact source observation is immutable |
| Geometry | Original origin and bbox, coordinate-space reference | Preserve the native values; derived geometry must be separate |
| Parent context | Block/line/span references and captured span properties | Preserve native hierarchy and source order |
| Font context | PD-23 evidence reference plus captured font properties | Font characterization is owned by PD-23 |
| Extraction properties | synthetic and applicable extraction options | Preserve reported values; semantics of synthetic remain to be verified |
| Provenance | Capture bundle reference and exact observation path | Every assessment must be traceable to its source observation |

**Output:** a page-level inventory of rawdict character observations.

**Preservation rules:**
- No Unicode normalization.
- No inferred spaces or removed whitespace.
- No replacement of private-use, control, replacement or unknown values.
- No deduplication of repeated or overprinted observations.
- No semantic grouping into words, equations, vectors, exponents or footnote markers.
- No fabrication of character observations for visible paths or image content.

#### 3.3.2 Algorithm B — Preserve text-trace glyph events (input to SD-01-S2)

**Purpose:** represent text-trace evidence independently so it can be compared with rawdict without losing information or assuming identical extraction structure.

**Inputs:** pages[].text.texttrace and applicable PD-00/PD-23 context.

**Candidate procedure:**

1. Traverse each text-trace run and retain its run index and all available run-level properties.
2. Traverse the run's character events and retain the event index and tuple values: reported character value, glyph ID, origin and bbox.
3. Retain run-level font, direction, writing mode, flags, bidi information, opacity, rendering type, sequence number and other captured properties.
4. Preserve every event, including whitespace and events that do not have a rawdict counterpart.
5. Link the run's font context to PD-23 without interpreting glyph IDs outside the identified font program/resource context.

**Conceptual output record — TextTraceGlyphObservation**

The record is distinct from RawCharacterObservation. A later correspondence record links them; neither observation is overwritten or collapsed into the other.

**Output:** a page-level inventory of text-trace glyph events.

#### 3.3.3 Algorithm C — Conservative character-to-glyph correspondence (SD-01-S2)

**Purpose:** assess whether a rawdict character observation and a text-trace glyph event represent corresponding extraction evidence.

**Important constraint:** the current corpus demonstrates that rawdict and texttrace may differ in cardinality and reported Unicode values. A positional zip, same-index join or forced one-to-one mapping is not defensible.

**Candidate matching stages:**

1. **Strict candidate generation.** Compare page identity, exact reported Unicode value, exact origin coordinates and compatible captured font context. The exploratory corpus comparison used the reported font name; a production-quality comparison must use the font-resource identity established by PD-23 where available.
2. **Unique-candidate assessment.** If the strict key yields exactly one candidate on each side, record the evidence and candidate correspondence. Do not treat this alone as proof of the PDF character code, glyph outline or semantic meaning.
3. **Conflict candidate generation.** If no strict match exists, look for same-page events with compatible font context and matching origin/geometry evidence. A different Unicode value is an explicit conflict, not a correction opportunity.
4. **Sequence-context assessment.** Where multiple candidates remain, consider neighboring events, run context and text-trace sequence information. The relationship between rawdict order and text-trace sequence order must be established empirically; do not assume they are equivalent.
5. **Ambiguity preservation.** If multiple candidates remain plausible, retain the candidate set and classify it as ambiguous. Do not select the highest-scoring candidate unless a validated rule and threshold justify doing so.
6. **Unmatched preservation.** Retain rawdict-only and trace-only events as first-class results. Do not drop whitespace or synthetic entries merely because the other view lacks a counterpart.
7. **Assessment emission.** Emit a separate correspondence assessment referencing both source observations and the exact evidence used.

**Candidate correspondence statuses:**

| Status | Meaning |
|---|---|
| Not attempted | No comparison has yet been performed |
| Unique strict candidate | Exactly one candidate satisfies the strict comparison key; still requires qualification against font/resource identity and source evidence |
| Supported correspondence | Additional evidence establishes the correspondence to the required standard |
| Ambiguous | Multiple candidates remain plausible |
| Conflicting | Evidence points to a possible correspondence but relevant properties disagree |
| Rawdict-only | No trace event has been matched to this rawdict observation |
| Trace-only | No rawdict observation has been matched to this trace event |
| Unavailable | Required evidence is absent |
| Not investigated | The question has not yet been examined |

**Unresolved algorithm alternatives:**

| Candidate approach | Benefit | Risk / limitation | Current disposition |
|---|---|---|---|
| Strict exact-signature matching only | Simple, explainable, low risk of false correspondence | Leaves legitimate Unicode discrepancies, trace-only events and non-identical representations unresolved | Use as an initial candidate-generation pass only |
| Staged matching using exact values, geometry and local sequence context | May resolve more cases while retaining explicit ambiguity | Requires justified coordinate tolerances and validated sequence rules; can create false matches | Investigate with controlled fixtures and corpus anomalies |
| Graph/bipartite assignment with explicit unmatched nodes | Can represent one-to-one and non-one-to-one candidate relationships globally | More complex; scoring and constraints are not yet justified by the evidence | Keep as an alternative, not selected |
| PDF-content/font mapping as primary correspondence | May establish lower-level code/CID/mapping evidence | Requires PDF object and font-program inspection; mapping may be absent or incorrect | Targeted enrichment owned by PD-23, not the default path |

**Current recommendation:** use strict matching as a transparent first pass, preserve every unmatched/conflicting event, and defer fuzzy or global assignment until controlled fixtures and corpus cases establish defensible matching rules. Do not choose a final correlation algorithm yet.

#### 3.3.4 Algorithm D — Targeted PDF/font mapping enrichment (SD-01-S3)

**Purpose:** investigate cases where PyMuPDF's character and text-trace observations do not adequately establish character/glyph correspondence.

**Trigger examples:**
- Private-use or control values.
- Replacement or unknown Unicode values.
- Glyph ID zero or other values requiring font-specific interpretation.
- Rawdict/texttrace Unicode disagreement.
- Unmatched or ambiguous events where mapping evidence could resolve the question.
- A visible mark for which text-character evidence appears absent.

**Candidate procedure:**

1. Identify the exact rawdict and/or trace observation and its PD-23 font-context reference.
2. Locate the applicable PDF font resource and, where available, its encoding, CMap, ToUnicode mapping and embedded font program.
3. Keep PDF character code, CID, glyph ID, Unicode value and font glyph identity separate.
4. Record the mapping evidence and its source. Record missing, malformed, conflicting or unavailable mapping data explicitly.
5. Link the result back to the original character and trace observations.
6. Do not replace the captured Unicode value or infer semantic meaning from a font name, glyph ID, glyph name or private-use code point alone.

**Output:** a linked PDF/font mapping evidence assessment owned by PD-23 and consumed by SD-01.

**Boundary:** SD-01 does not implement a second font-resource characterization system. PD-23 owns the reusable font evidence and its validation.

#### 3.3.5 Algorithm E — Source-visible correspondence adjudication (SD-01-S4)

**Purpose:** establish whether a selected extracted observation is consistent with the visible mark in the original PDF.

**Candidate procedure:**

1. Select a region because of a discrepancy, ambiguity, unusual value, missing text evidence or validation sampling requirement.
2. Resolve the exact source hash, page, region and coordinate transforms through PD-00.
3. Render the original PDF with a recorded renderer and version. Record relevant rendering configuration and any font substitution or rendering limitations known.
4. Compare the rendered region with the character and glyph observations and applicable PDF/font mapping evidence.
5. Record whether the visible appearance is corroborated, inconsistent or unresolved.
6. Preserve the rendered evidence reference and rationale. Do not infer semantic role solely from visual similarity.

**Output:** a visual correspondence assessment linked to the relevant observations.

**Boundary:** visual adjudication does not reconstruct mathematical, graphical or document semantics. A visible vector arrow, radical bar, fraction line or circuit symbol may be drawing/image evidence and must be routed to the relevant PD rather than fabricated as a text character.

#### 3.3.6 Evidence and assessment separation

The emitted inventory must keep these result dimensions separate rather than compressing them into one confidence score:

| Dimension | Candidate values |
|---|---|
| Observation availability | Captured, captured-empty, failed, unsupported, not requested, unavailable, not investigated (using PD-00 capture-state semantics) |
| Character observation | Exact reported value and properties; immutable |
| Glyph correspondence | Not attempted, unique strict candidate, supported, ambiguous, conflicting, rawdict-only, trace-only, unavailable, not investigated |
| PDF/font mapping | Supported, conflicting, ambiguous, unavailable, not investigated |
| Visual correspondence | Not inspected, appearance corroborated, inconsistent, visually unresolved |
| Semantic role | Not assigned by PD-01; deferred to the owning problem |

Do not combine these dimensions into an unqualified numeric confidence value. If a downstream consumer chooses a representation, it must retain the observation references and assessments that support or limit that choice.

### 3.4 Reprocessing and recursion

**Recursive semantic processing: Not Applicable.** Character inventory and correspondence do not recursively parse mathematical or document structures. Nested radicals, fractions, scripts and other constructs belong to their respective problem definitions.

**Targeted reprocessing: Applicable under controlled conditions.**

| Trigger | Scope | Required behavior |
|---|---|---|
| New PD-23 font/resource evidence becomes available | Only affected character/trace observations and their relevant page context | Recompute the correspondence assessment; preserve the original observations and prior assessment |
| A diagnostic extraction variant is required | New observation run for the relevant source/page under explicit flags | Create a distinct capture identity; never overwrite the baseline capture |
| Capture version or configuration changes | New capture of the source document | Preserve both runs and record their versions/configuration; do not mix their observation locators |
| New rendered evidence becomes available | Selected page region | Add a visual assessment linked to the existing observations |
| A previous assessment is found to be incorrect | Affected assessment and dependent conclusions | Record the correction, rationale, date and superseded assessment; retain history |

Reprocessing must preserve source identity and observation provenance. New evidence creates a new assessment or a superseding assessment; it does not mutate the original rawdict or text-trace observation.

**Progress and termination:** the process is bounded. If targeted enrichment does not resolve a discrepancy, retain the unresolved status. Do not repeatedly retry the same comparison without new evidence. No-progress is a valid terminal result.

**Identity and duplicate control:** observation locators are capture-specific. A new capture must not reuse an old observation identity merely because the source page and approximate coordinates are the same. Any cross-capture correspondence is a separate assessment.

### 3.5 Solution interactions and dependencies

| Related problem / component | Relationship | Contract / boundary |
|---|---|---|
| PD-00 — Page-Level Source Information and Observation Context | Foundational dependency | Supplies source identity, capture context, page identity, coordinate spaces and transformations |
| PD-23 — Font Resource and Glyph Characterization | Foundational enrichment dependency | Owns font resources, font programs, encodings, CMaps, PDF character-code/CID mappings, glyph identity and metrics |
| PD-02 — Text Ordering and Reading Sequence | Consumer | Consumes character observations and their original extraction order; owns reading-order conclusions |
| PD-03 — Text Grouping and Continuity | Consumer | Consumes character identity and parent context; owns grouping into words, sentences, paragraphs and grapheme-related structures |
| PD-04 — Text Geometry and Baseline Reconstruction | Consumer | Consumes origins, bboxes and coordinate context; owns baseline and relative-position interpretation |
| PD-05 through PD-09 — Mathematical reconstruction | Consumers | Consume character/glyph evidence; own mathematical recognition, scripts, expression structure and equation layout |
| PD-13 through PD-17 — Image, figure and drawing reconstruction | Consumers / adjacent evidence owners | Consume reports of missing text-character evidence and relevant image/drawing references; own graphical reconstruction |
| PD-20 — Ambiguity and uncertainty | Cross-cutting consumer | Consumes unresolved and conflicting assessments; must not erase uncertainty |
| PD-21 — Provenance | Cross-cutting dependency/consumer | Supplies or consumes stable source and observation references; every derived assessment must be traceable |
| PD-22 — Completeness | Cross-cutting consumer | Uses inventory coverage and explicit unavailable/unmatched states to assess evidence completeness |

No consumer may treat a rawdict-to-texttrace candidate match as proof of semantic meaning. No downstream solution may rewrite the immutable source observation.

## 4. Limitations and uncertainty

| Limitation | Why it matters | Required handling |
|---|---|---|
| Rawdict and texttrace differ in cardinality | Some text-trace events have no rawdict counterpart; synthetic rawdict entries may have no trace event | Preserve both observation sets and unmatched events |
| Unicode values can disagree | chem_p12.pdf contains two U+0001 rawdict observations where trace reports U+FFFD at the same origin/font context | Record the discrepancy; investigate PDF/font mapping; do not substitute either value |
| Font names are not font identity | Subset names and reused names do not establish a unique font program/resource | Use PD-23 resource/program identity |
| Glyph IDs are font-relative | Equal numeric IDs across different font programs need not identify the same glyph | Bind glyph IDs to PD-23 font identity |
| Private-use values | Private-use code points have no universal semantic assignment | Preserve the value and investigate the applicable font mapping and visible source |
| Glyph ID zero | Its meaning depends on the applicable font and extraction context | Do not assume it means missing glyph or a particular symbol |
| synthetic semantics | The capture records the flag, but its exact meaning and generation conditions in PyMuPDF 1.28.2 have not been verified | Preserve the flag; investigate with controlled fixtures and source/content evidence |
| Ligatures and combining marks | Glyph and Unicode cardinalities may differ; grapheme boundaries are not character-event boundaries | Preserve exact code-point sequences and event relationships; defer grapheme grouping |
| /ActualText and marked content | Extracted replacement text may differ intentionally from visible glyphs | Capture and compare diagnostic variants as separate observations when verified |
| Invisible, clipped or overprinted text | Extracted events may not correspond to visible marks in a simple way | Preserve all events and rendering/source context |
| Text represented as paths or images | A visible mark may have no text-character observation | Report the absence; use PD-13/14/17 evidence rather than inventing a character |
| Coordinate transforms | Raw coordinates from different spaces or versions cannot be compared blindly | Consume PD-00 coordinate contracts; preserve original geometry |
| Renderer-dependent appearance | Font substitution and rendering engines may affect visual comparison | Record renderer/version and qualify visual conclusions |
| Limited corpus | Seven one-page samples do not cover all PDF/font mechanisms | Add controlled fixtures and broaden corpus coverage before finalizing algorithms |
| Capture-version differences | The same PDF produced different extraction counts under 1.26.7 and 1.28.2 | Pin capture versions and treat each capture as a distinct evidence set |

### 4.1 Explicit non-character boundary

A visible mark may be:
- A text character emitted through a font.
- A glyph with missing or misleading Unicode mapping.
- A vector path or combination of paths.
- Part of a raster image.
- A composition of text and graphics.
- A marked-content/replacement-text construct whose extracted text differs from the visible presentation.

SD-01 inventories text-character evidence and reports where it is absent or uncertain. It does not define the page as a set of characters and does not claim that all visible symbols must have character records.

## 5. Examples

The examples below distinguish direct capture observations from source descriptions and hypotheses.

| Example | Evidence observed | SD-01 treatment | What remains unresolved |
|---|---|---|---|
| e_equations.pdf, U+F044 | Rawdict reports U+F044 in SymbolMT; corresponding text-trace events report Unicode 61508 and glyph ID 39 | Preserve the private-use value, font context, glyph ID and exact observation locators; correlate only to the extent supported by the captured evidence | Actual PDF character code/CID, ToUnicode mapping, glyph outline and intended semantic meaning |
| e_equations.pdf, U+F072 | Rawdict reports U+F072 in Calibri; corresponding trace events report Unicode 61554 and glyph ID 0 | Preserve U+F072 and glyph ID 0 without assigning a semantic interpretation | Font resource/program mapping and the meaning of glyph ID 0 in this context |
| chem_p12.pdf, two character events | Rawdict reports U+0001; trace reports U+FFFD at the same origin/font context and glyph ID 1 | Emit conflicting correspondence assessments; retain both reported values | PDF character code, mapping tables, font evidence and visible mark |
| a2_p19.pdf, whitespace events | 56 trace-only spaces under the exploratory exact-key comparison | Preserve trace-only events; do not silently discard because rawdict has no counterpart | Why the selected rawdict extraction view omits these events and whether the difference is expected for this source |
| a2_p09.pdf, Table O circuit symbols | Independent source description says exact symbol shapes require the original PDF; page capture contains drawing/image observations | Do not invent text-character entries for the symbols; route graphical evidence to PD-13/14/17 | Exact representation of each symbol in the PDF |
| e_equations.pdf, vector notation | Independent source description identifies vector notation; rendered page shows vector-marked mathematical expressions | Preserve any actual text characters and separately report drawing/image evidence if an arrow has no text-character observation | Whether each arrow is a font glyph, path, image or mixed construction; owned jointly by relevant math/graphics problems |

The independent English source descriptions are a useful human-readable reference but are not yet a fully adjudicated golden oracle. The original PDFs remain authoritative where a visual detail is uncertain.

## 6. Validation

The stored observation bundles have been inspected and the exploratory counts/correspondence comparisons in Section 2.1 were computed. This is corpus inspection, not validation of a final algorithm. No production code or repository tests were changed or executed for this design.

| Validation case | Source / setup | Evidence required | Current result |
|---|---|---|---|
| Capture/source identity | Seven corpus PDF/capture pairs | SHA-256 equality and capture metadata | e_equations.pdf fixture hash checked against its capture; other capture hashes recorded but not independently checked against local fixture bytes in this pass |
| Corpus inventory counts | All seven stored 1.28.2 captures | Rawdict character, synthetic and text-trace event counts | Exploratory inspection performed; counts recorded in Section 2.1 |
| Strict candidate correlation | All seven stored captures | Candidate counts, uniqueness, unmatched rawdict and trace events | Exploratory exact-key comparison performed; not an adjudicated matching algorithm |
| Unicode conflict | chem_p12.pdf | Exact rawdict/trace locators, font context, PDF mapping and visual region | Two U+0001/U+FFFD discrepancies observed; not resolved |
| Trace-only whitespace | a2_p09.pdf, a2_p19.pdf, t_periodic.pdf | Exact trace event locators and explanation of view differences | 5, 56 and 1 trace-only space events observed; not resolved |
| Private-use values | e_equations.pdf U+F044/U+F072 | Font resource, PDF mappings, glyph evidence and rendered source region | Values and trace glyph IDs observed; semantic/mapping adjudication not performed |
| Synthetic flag | Corpus entries marked synthetic | PyMuPDF 1.28.2 contract and controlled PDF behavior | Flag counts observed; semantics not verified |
| Version reproducibility | Same source under pinned PyMuPDF/MuPDF versions | Repeated captures with exact versions/options and explained differences | 1.26.7 local extraction differs from stored 1.28.2 capture; controlled same-version reproduction not performed |
| /ActualText | Controlled PDF fixture | Separate extraction observations and PDF marked-content evidence | Not executed |
| Missing/incorrect Unicode mapping | Controlled PDF fixture | Diagnostic flags, PDF mapping and rendered glyph comparison | Not executed |
| Ligatures and combining marks | Corpus example or controlled fixtures | Correct many-to-one/one-to-many representation and preserved code-point sequences | Not executed |
| Duplicate/overprinted text | Corpus example or controlled fixture | Distinct source events and no false deduplication | Not executed |
| Invisible/clipped text | Controlled PDF fixture | Extracted-versus-visible distinction with rendering context | Not executed |
| Text as vector paths / image content | a2_p09.pdf and vector notation candidates | Drawing/image evidence and exact visual regions | Not adjudicated in this SD |
| Provenance preservation | All output records | Navigation from assessment to exact source/capture/page/observation | Conceptual requirement only; no implementation exists |

### 6.1 Evidence required before the design can be considered established

- Pinned PyMuPDF/MuPDF version and extraction options.
- Reproducible capture of the same source under that pinned environment.
- Exact observation locators for all selected corpus anomalies.
- Font-resource and PDF-level mapping evidence for the selected private-use and conflicting values.
- Verified semantics of synthetic for the pinned version.
- Controlled fixtures for missing mappings, /ActualText, ligatures, combining marks, duplicate/overprinted text and invisible/clipped text.
- Version-matched rendered regions for selected cases.
- Independently adjudicated positive, negative, ambiguous and unavailable outcomes.
- A demonstrated correspondence algorithm that preserves unmatched and conflicting evidence and does not force unsupported one-to-one relationships.
- A defined persistence/attachment contract for the emitted evidence inventory.

A validation case does not pass merely because the algorithm produces a plausible character or string. It passes only when the emitted record accurately preserves the source observations and represents what the evidence does and does not establish.

## 7. Design decisions and open questions

### 7.1 Current recommendations

| Topic | Recommendation | Status |
|---|---|---|
| Primary representation | Preserve rawdict characters as immutable, individually addressable observations | Recommended |
| Text-trace representation | Preserve trace glyph events independently | Recommended |
| Correlation | Begin with strict candidate matching; retain unmatched and conflicting observations | Recommended for investigation |
| Fuzzy/global matching | Do not select until corpus anomalies and controlled fixtures establish justified rules | Open |
| Font evidence | Reuse PD-23 evidence and references; do not duplicate font characterization | Agreed boundary |
| Visual adjudication | Target unusual, conflicting, ambiguous and sampled cases; record renderer/version | Recommended |
| Unicode normalization | Never modify the source value; any normalized value must be a separate derived field with provenance | Recommended |
| Semantic role | Do not assign semantic meaning in PD-01/SD-01 | Agreed boundary |
| Canonical persistence | Preserve detailed character evidence and make it available to downstream consumers; exact embedding/reference mechanism remains undecided | Open |

### 7.2 Open questions requiring investigation or user decision

1. What is the exact meaning and generation behavior of synthetic in PyMuPDF 1.28.2?
2. Why do a2_p09, a2_p19 and t_periodic contain trace-only whitespace events under the current comparison?
3. Why does chem_p12 report U+0001 in rawdict and U+FFFD in texttrace for the same observed origin/font context?
4. What PDF character codes, CIDs, ToUnicode entries and font-program mappings underlie U+F044 and U+F072 in e_equations.pdf?
5. What is the appropriate fallback matching strategy when strict value/origin/font comparison does not produce a unique candidate?
6. Which coordinate precision/tolerance rules are justified by PD-00 and controlled observations?
7. Which PyMuPDF diagnostic flags are available in 1.28.2, what are their defaults, and what do they change? The previously noted TEXT_USE_CID_FOR_UNKNOWN_UNICODE and TEXT_IGNORE_ACTUALTEXT names remain investigation leads, not verified contracts.
8. Should the detailed character inventory be embedded in the canonical document, persisted as a separate evidence artifact referenced by canonical nodes, or supported through both forms? This must be decided against the actual canonical persistence contract; this SD does not assume a schema.
9. Which corpus or controlled fixtures are needed to validate many-to-one and one-to-many character/glyph relationships?
10. Is visual adjudication required for all character classes, or only for selected anomaly classes plus a defined validation sample?

### 7.3 Decisions not made by this document

- No final rawdict/texttrace matching algorithm or numeric confidence threshold is approved.
- No semantics are assigned to U+F044, U+F072, glyph ID 39 or glyph ID 0.
- No interpretation of synthetic is approved.
- No Unicode normalization or correction policy is implemented.
- No canonical data model or persistence change is approved.
- No production caller, migration, pipeline behavior or extraction configuration is changed.

## 8. Change and refinement history

| Date | Change | Reason / preserved context |
|---|---|---|
| 2026-12-05 | Initial SD-01 working design created from PD-01 and the existing character/glyph investigation record. | Establish a first worked Solution Design with a solution set, lifecycle participation, process, algorithms, reprocessing, dependencies, examples and validation evidence. |
| 2026-12-05 | Added exploratory comparison results across all seven stored PyMuPDF 1.28.2 observation bundles. | Demonstrate that rawdict/texttrace correspondence is not universally one-to-one and record concrete anomalies without prematurely resolving them. |
| 2026-12-05 | Recorded PyMuPDF 1.26.7 versus 1.28.2 extraction count differences for e_equations.pdf. | Establish capture version/configuration as part of evidence identity and prevent incompatible observations from being combined. |
