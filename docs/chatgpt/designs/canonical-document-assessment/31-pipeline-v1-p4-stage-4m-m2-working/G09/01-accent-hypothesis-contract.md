# G09 — accent marker and base-hypothesis contract

**Disposition:** design-complete for the bounded native-PDF accent-hypothesis contract. This amendment supersedes source blocks **B0016** (G09 gap definition) and **B0104** (accent hypothesis enumeration) only where explicitly stated below. It does not qualify drawing-derived recognition, introduce a shape recognizer, or authorize application-source changes.

**Reviewed implementation baseline:** \`879bc6dca5546033852727afce9aa798dc057b5a\`.  
**Active design branch head before this amendment:** \`c8ac2101913ddc5b31fbc365ce8625b788c506a9\` on \`feat/dev_canonical_model_impl_p4\`.

## 1. Engineering finding

G09 is not a request to add a shape recognizer or a new drawing-evidence subsystem. The repository already has the evidence primitives; the missing behavior is a source-preserving, ambiguity-preserving accent hypothesis path.

Verified current behavior:

1. \`notation_evidence.py::build_page_spatial_map\` derives one parent \`SpatialObservation(kind="drawing")\` from a P2 drawing source address and child \`drawing_component\` observations for captured \`payload.items[i]\`. A child retains the parent's P2 identity, evidence location and source-address ID, plus the exact nested locator \`("payload", "items", i)\`.
2. The parent drawing observation retains paint/style context such as sequence/type, fill/color/width, opacity, line cap/join, dashes, scissor and blend fields when present. A child retains provider primitive kind, bounds, and provider points for line/cubic items. Cubic bounds are a conservative control-point envelope, not a tight curve bound.
3. \`notation_relationships.py\` already owns neutral, source-addressed relationship candidates, page geometry candidates and exact owner-attribution records. The current runtime \`RelationshipKind\` does not yet include the proposed \`owner_scoped_geometry_pair\`; that is a shared G03/G07 design extension, not an existing runtime capability.
4. G03 defines bounded glyph-local writing frames and pair measurements. It does not claim arbitrary affine/CTM recovery. A direction-only fallback is conservative and must retain its capability label.
5. G05 defines the exact canonical owner boundary and the local-blocker path for unowned drawings. Region membership is contextual and cannot repair missing ownership.
6. \`notation_resolver.py\` currently handles script/fraction resolution; there is no accent enumerator or attachment adjudicator.
7. \`models/v1/notation.py\` currently has joint graph and interpretation contracts, but no implemented \`NotationStructureHypothesis\`, \`NotationComponentRoleAssignment\`, or \`NotationMarkerRoleReference\` model. Those are shared proposed contracts, not existing classes.
8. The current tokenizer/SD05 grammar does not define an accent production. Its _character_class() maps Unicode combining marks such as U+0302 to unknown while base letters are letter-class; build_notation_candidate_set() flushes when the class changes. A base letter and combining mark are therefore separate adjacent tokens. TeX-like control words such as \`\\hat\` and \`\\bar\` remain unrecognized.

The actual deficiencies are: no exact accent marker representation; no source-preserving combining-mark projection; no complete single/group/composite base enumeration; no generic marker-role hypothesis path; no accent-specific feature/provenance contract; no validation of non-consuming marker ownership; no bounded enumeration report; and no independently qualified drawing-to-accent decision rule.

## 2. Binding architecture

Retain the existing flow:

\`CaptureArchive/P2 → PageSpatialMap → PageLayoutMap/NotationRelationshipGraph → existing candidate and claim stages → shared structure hypotheses → existing joint resolver/reconstruction\`.

- Reuse \`SpatialObservation\`, \`PageSpatialMap\`, \`NotationRelationshipGraph\`, \`PageGeometryCandidate\`, G03's \`owner_scoped_geometry_pair\`, G05 owner attribution, G07 parent/primitive evidence, and the shared structure/marker/policy registries.
- Do not add \`ShapeHypothesis\`, \`AccentAttachmentCandidate\`, an accent-specific graph, a second marker model, a new capture path, a new pipeline stage, or a second source index.
- Do not synthesize grammar tokens from drawing paths.
- Preserve the exact source token and P2 observation content. Semantic projection is derived; source evidence is immutable.
- Geometry proposes alternatives. It does not assign a mathematical role or meaning.

### 2.1 V1 marker source forms

Only two source forms enter the G09 marker path:

1. **Unicode combining mark:** an allow-listed codepoint emitted by the current tokenizer as a separate, exact source token.
2. **Native drawing component:** a supported source-addressed drawing component with exact canonical owner attribution and exact parent drawing context.

TeX control words, standalone punctuation markers, OCR/image marks and synthetic glyph tokens are excluded. The immutable B0104 same-token assumption is superseded: current tokenization emits a base letter and a combining mark as separate adjacent tokens. The B0104 exclusion of standalone text markers applies to TeX-like macros/control words, not this exact Unicode combining-token case. A future macro marker requires an explicit tokenizer/grammar version, exact source token boundaries, production IDs, marker role maps and P3 claim coverage.

### 2.2 Source-preserving Unicode contract

Unicode offsets are half-open Python Unicode-codepoint indices local to the exact marker-token text. They are not UTF-8 byte offsets, UTF-16 code units, grapheme indices or offsets into normalized text. The marker reference also names the exact text_character observation containing that codepoint. Map the token-local offset by concatenating the marker token's exact source-ordered observation text. Require a one-to-one mapping for this V1 path; if a provider observation contains multiple codepoints and the mapping is not exact, retain unresolved source evidence. The current tokenizer itself assumes a one-codepoint text_character when it calls unicodedata.category(char); G09 does not broaden that input contract.

The current implementation proves the separate-token boundary: _character_class() returns unknown for U+0302 while a base letter is letter-class, and build_notation_candidate_set() flushes its run when the class changes. NotationToken records source_range_start and half-open source_range_end in rawdict_span_character_index units. Therefore x and U+0302 are distinct adjacent tokens, not one token with an internal marker range.

For a Unicode marker token and its base token, require the same page, exact owner path, identical source_range_address_id, non-empty matching coordinate space, and exact adjacency: base_token.source_range_end == marker_token.source_range_start. No whitespace or intervening source character is permitted. The base token must contain exactly one Unicode scalar value and one source-character observation. A multi-character base token is unresolved in this V1 combining-mark path; do not attach the mark to an entire identifier or guess its final glyph. Native drawing hypotheses handle composite nuclei.

Never normalize, case-fold, reorder or resegment source text. The base projection is the exact base token text; the combining mark remains a separate exact marker token. Original tokens, source observations and source digests remain unchanged. The marker codepoint range is local to marker_token.text; source_range_start/end are provider-span character indices and must not be substituted for that Unicode range.

The versioned V1 allow-list is an exact registry, not all Unicode characters with category M:

| Codepoint | Candidate decoration |
|---|---|
| U+0300 | grave |
| U+0301 | acute |
| U+0302 | circumflex |
| U+0303 | tilde |
| U+0304 | macron |
| U+0307 | dot-above |
| U+0308 | diaeresis/double-dot |
| U+030A | ring-above |
| U+030C | caron |
| U+20D7 | combining-right-arrow-above |

Registry version: accent-unicode-markers-v1. This is a proposed source-synthesis registry layered on the current tokenizer's separate-token output; it does not change tokenization. Unknown combining codepoints remain literal source and unresolved. Multiple supported marks in one marker token retain source order and receive separate marker references in a nested accent-structure chain.

### 2.3 Shared marker-role model contract

Use the shared \`NotationMarkerRoleReference(role="accent_mark")\`; do not create an accent-only marker model.

| Field | Required invariant |
|---|---|
| role | Exactly accent_mark |
| source_observation_id | Exact P2-derived observation containing the marker: text_character for Unicode, drawing_component for native drawing |
| source_token_id | Required for Unicode and identifies the separate marker token; None for native drawing. It is distinct from the base token ID. |
| source_text_codepoint_range | Unicode only; half-open range local to marker_token.text; source observation identifies the corresponding codepoint |
| consuming | Always False |
| claim_coverage | Empty; do not invent P3 coverage for a marker role |
| component_role_assignment_id | Exact ID of the one accent_base role assignment |
| geometry_evidence_id | Native drawing only; exact drawing-component observation ID |
| source_kind | unicode_combining or native_drawing; no implicit third form |

For Unicode, require 0 <= start < end <= len(marker_token.text), exact equality with one supported registry codepoint, a source-resolved marker token, and exact mapping to its source-character observation. The marker token ID is distinct from the base token ID. Its reference is non-consuming; the base token is the sole consuming lexical token for the atomic base.

For native drawing, require: \`kind == "drawing_component"\`; supported finite provider primitive geometry; exact parent drawing SourceAddress/P2 identity; exact nested locator; page and coordinate-space identity; and \`owner_attribution.status == "attributed"\` with canonical-owner basis and nonempty canonical owner path. Page-root fallback and region-only owner candidates do not qualify. A missing/unowned drawing follows G05's local-blocker path and cannot enter marker synthesis.

## 3. Accent structure and base enumeration

The shared structure schema remains authoritative: one accent structure has exactly one accent_base Expression child and one accent_mark marker reference. Do not weaken accent_base to accept a token reference. For the Unicode path, first use every source-valid grammar Expression root covering the exact base token. If the current grammar does not emit such a root, use the narrowly registered source-synthesis atomic Expression leaf m2.expression.atomic_source_token.v1 described in §3.4; it references the exact one-codepoint base token and creates no lexical token or grammar production. For a drawing marker, the base remains a source-valid complete/partial Expression root.

For each marker, enumerate bases in the same physical page, exact canonical owner path, and exact coordinate space.

### 3.1 Unicode combining marker

The base is the immediately preceding one-codepoint base token proven by exact half-open source-range adjacency. It must share the marker token's source span, page, exact owner path and coordinate space. No nearest-glyph geometry is consulted.

Prefer every existing grammar Expression root whose exact source coverage is the preceding base token. The current candidate builder calls parse_notation_tokens without allow_single_atom_operands, whose default is False, so a one-letter base is not guaranteed to have a grammar Expression root. Only when no such root exists, construct the registered source-synthesis atomic Expression leaf m2.expression.atomic_source_token.v1: one Expression hypothesis with one identifier token reference to the exact base token, null grammar production/root IDs, and no family/meaning claim. The accent structure references that Expression as its one accent_base child and the separate marker token through a non-consuming marker reference. The base token is consumed once; the marker token is accounted for by the marker reference, not by grammar evidence. This leaf is valid only as an accent_base child, never as a standalone accepted expression. If the preceding token has more than one Unicode scalar value, multiple source-character observations, a different source span/owner/page/frame, or a non-adjacent source range, retain the marker token as unresolved and do not create an accent hypothesis.

A stacked combining token may contain several supported codepoints. Emit one accent structure per codepoint, each with exactly one marker reference. Build a deterministic nested Expression chain in increasing codepoint/source order: the first accent wraps the atomic base Expression, and each subsequent accent wraps the preceding accent Expression. The marker references share the marker token ID but have distinct, disjoint codepoint ranges and exact source observation IDs. At token-accounting level the marker token is accounted once; at marker-role level every supported codepoint range is referenced exactly once. The recursive consuming-token leaf set contains the base token once and never contains the marker token. For native drawing markers, provider paint sequence or page-y order is not a semantic stack order; preserve all admissible orderings as competing hypotheses.

At the grammar-candidate stage the combining token may remain in unconsumed_token_ids, because SD05 has no accent production. Do not rewrite the grammar candidate's outcome to recognized. The later source-synthesis hypothesis is the explicit structural accounting for the marker token. The final joint/artifact source accounting must include both base and marker token/observation references and prove that the marker token is accounted once at token level and every supported marker codepoint range is referenced exactly once.

### 3.2 Native drawing marker

Enumerate every complete and partial Expression root whose recursive descendant text-character observation set has at least one exact G03/G07 \`owner_scoped_geometry_pair\` with the marker observation. The pair is directed; test both endpoint orientations. Preserve all single-token, grouped-expression and composite multi-token roots. Do not rely only on the nearest PageGeometryCandidate subset and do not require a positive overlap cutoff to enumerate a candidate.

Exclude roots with a different owner, page or coordinate space. A partial root remains a candidate with its incompleteness reason and cannot be accepted. An unowned drawing is not a marker candidate; propagate the G05 local blocker to every affected base hypothesis whose recursive source coverage includes the blocker target.

### 3.3 Hypothesis construction

For each marker/base pair, create one shared \`NotationStructureHypothesis\`:

- \`structure_kind="accent"\`;
- \`origin_kind="source_synthesis"\`;
- \`synthesis_rule_id="m2.accent.attachment_hypothesis.v1"\`;
- \`root_production_id=None\`;
- \`grammar_root_node_id=None\`;
- exactly one direct \`accent_base\` assignment to one Expression root;
- exactly one non-consuming \`accent_mark\` marker reference;
- complete feature/provenance record and all source-supported shape alternatives.

Keep hypotheses distinct when their base root, marker grouping, or stacked-marker order differs. Recursive descendant token leaves must be pairwise disjoint within one hypothesis. Competing hypotheses may reuse source tokens. The marker token is excluded from consuming-leaf accounting only because \`consuming=False\` and its exact codepoint range is independently validated.

Reject unknown role IDs, missing/duplicate base assignments, duplicate marker references, invalid codepoint ranges, unresolved P2 IDs, cross-owner/page/frame references, marker/base leaf overlap, or contradictory source digests. Missing or ambiguous prerequisites produce unresolved/ambiguous disposition, never automatic repair.

### 3.4 Registered synthesis-rule extension

The shared synthesis registry in §5.9.3.1B already registers m2.accent.attachment_hypothesis.v1 for output kind accent. Use that exact rule ID for both V1 marker source forms. Do not introduce accent/marker_base_association/v1 or any other unregistered accent rule: the shared NotationStructureHypothesis validator requires a registered synthesis_rule_id.

G09 requires one narrowly scoped supporting rule because the shared accent schema requires an Expression child, while the current grammar does not guarantee a root for a single-letter base. Add m2.expression.atomic_source_token.v1 to the same synthesis registry with output kind expression. Its only input is an existing NotationCandidateSet token plus its exact PageSpatialMap/source lineage. Its validator requires: one Unicode scalar value; one text_character observation; one source address/span; exact canonical owner/page/coordinate identity; lexical alternatives including identifier_candidate or single_symbol_candidate; and complete source lineage. It emits one source_synthesis Expression hypothesis with null grammar root/production IDs and exactly one identifier token reference. It is not independently accepted as a top-level expression or mathematical family; it is admissible only as the accent_base child of m2.accent.attachment_hypothesis.v1. No token is split, rewritten or synthesized.

The shared STRUCTURE_KIND_SCHEMAS expression row must therefore allow origin_kind=source_synthesis only for m2.expression.atomic_source_token.v1, with exactly one identifier token reference. Its existing grammar_root path and production-derived RHS roles remain unchanged. Add the immutable STRUCTURE_SYNTHESIS_RULES registry beside STRUCTURE_KIND_SCHEMAS in notation_resolver.py and register both G09 rule IDs there. This is a narrow G09-required exception to the generic Expression wrapper, not a general source-to-expression inference rule.

G09 extends the existing accent registry row's input/validator contract:

| Source form | Existing inputs to admit | Required G09 validator |
|---|---|---|
| Unicode combining | PageSpatialMap; NotationCandidateSet.tokens and their exact source observations; existing grammar Expression roots when available; otherwise m2.expression.atomic_source_token.v1 | Allow-listed marker-token codepoint; exact source-observation mapping; adjacent one-codepoint base token in same source span/page/owner/frame; use all grammar roots or the restricted atomic Expression leaf; non-consuming marker reference; exact token/source coverage |
| Native drawing | PageSpatialMap; NotationRelationshipGraph.candidates restricted to owner_scoped_geometry_pair; page_geometry_candidates; exact parent drawing/primitive observations | Exact parent P2 identity/nested locator; canonical G05 owner; common G03 writing frame and coordinate space; all paired complete/partial Expression roots; local blocker propagation; no nearest-only selection |

The accent schema row remains unchanged: one accent_base Expression child and exactly one accent_mark marker reference per accent structure. Both accent structures use origin_kind=source_synthesis, null grammar root/production IDs, and the registered m2.accent.attachment_hypothesis.v1 rule ID. The supporting atomic Expression leaf uses m2.expression.atomic_source_token.v1. The source-kind validator branches before feature adjudication.

Disposition is source-kind-specific. An allow-listed Unicode combining marker may establish a syntactic accent structure when exact adjacency, single-codepoint base, owner/source invariants, complete enumeration and source coverage all pass; this is exact source syntax, not a calibrated geometry decision. A native drawing marker remains candidate/evidence-only until G05 exact owner association and G16 independent family qualification pass. Do not let the drawing gate suppress exact Unicode syntax, and do not let Unicode acceptance weaken the drawing gate.

This is a targeted amendment to the existing shared registries, not a new model or pipeline stage. The immutable shared §5.9.3.1A/1B text remains the baseline; this G09 working amendment supplies the exact source-synthesis Expression exception and the additional accent inputs/conditional validator semantics for implementation.

## 4. Deterministic bounded enumeration

Use the shared candidate budget and \`NotationEnumerationReport\`. Stable order:

1. marker reference ID;
2. base Expression root ID;
3. base role-assignment ID;
4. shape-alternative ID.

Call \`budget.compare()\` before each marker/base comparison and \`budget.emit()\` before allocating each hypothesis. Record configured/consumed limits, emitted hypothesis IDs, unprocessed marker/base pairs and exact stop reason. On exhaustion retain emitted hypotheses, set completeness to incomplete, and prohibit accepted/unique output. Truncation is not evidence that the emitted candidate is the only candidate.

The production algorithm must validate both directed pair orientations, page/owner/frame identity, partial-root status, G05 blockers, exact source coverage, stable IDs and incomplete reports. The companion adversarial document contains a repository-aligned algorithm sketch and tests.

## 5. Feature schema: AccentMathFamilyPolicy accent/v1

Use the shared \`AccentMathFamilyPolicy\`/ \`EffectiveMathPolicy\` contract. It is a pure policy consumer, not a new pipeline stage. Initial policy is \`evidence_only\`. Store nullable finite measurements with explicit units, coordinate frame, uncertainty, method and source IDs. Missing/degenerate values are unavailable, never zero.

Required feature groups:

- **Marker primitive:** provider component kind, exact provider points, bounds basis (\`provider_primitive_geometry\`, \`control_point_envelope\`, \`unavailable\`), exact parent drawing paint/style fields when captured, coordinate space and geometry evidence ID. Do not infer tight cubic curve extrema, path length, tangent or curvature from a control-point envelope.
- **Base geometry:** source-ordered glyph observation IDs; per-character projected u/v intervals; union intervals; glyph count; base token/root IDs; G03 local-frame basis and capability label (\`quad_basis\` or \`direction_only\`). If geometry is unavailable, retain raw observations and mark features unavailable.
- **Attachment:** signed normal gap (positive separated, zero touching, negative overlap); gap/local-scale only for finite positive scale; marker/base center offset; marker span/base span ratio; left/right overhang; per-character along-axis overlap and glyph-coverage ratio; endpoint-to-base-edge distances; full per-character clearance vector.
- **Grouping:** single-glyph/grouped-expression/composite-root ID; source-order glyph IDs; marker span crossing whitespace/tokens; all alternative base IDs; stacked-marker order alternatives and ambiguity flags.
- **Provenance:** archive ID, source-index digest, page, exact canonical owner path, coordinate space, marker/base P2 observation IDs, parent source-address IDs, nested locators, P3 claim IDs for consuming text components, codepoint range, geometry-pair/PageGeometryCandidate IDs, P2/P3 digests, policy context/digest, feature schema version and enumeration report ID.

Use G03's pair-local glyph frame where available. Its direction-only fallback is conservative and must retain that label. Do not claim arbitrary affine/CTM invariance. Provider stroke width remains in its captured coordinate space; absent stroke, clipping, transparency or unavailable transforms must not be converted into effective visible thickness.

## 6. Worked numerical example

Let base glyph A have projected intervals u=[10,16], v=[12,22], and B have u=[18,24], v=[12,22]. A straight marker has u=[8,26], v=[8,10] in the same local frame.

- normal gap = 12 - 10 = 2 units (separated);
- marker span = 26 - 8 = 18;
- composite base span = 24 - 10 = 14;
- marker/base span ratio = 18/14 = 1.286;
- left/right overhang = 2 units each;
- per-character along-axis overlap = 6 units for A and 6 for B;
- if the exact compatible local scale is 10, normalized gap = 2/10 = 0.2.

These are descriptive measurements, not acceptance thresholds. If source-valid Expression roots exist for A and AB, retain both base hypotheses. Do not select AB because its span ratio is closer to one.

## 7. Binding acceptance semantics

| Source form | Structural disposition | Shape disposition | Meaning disposition |
|---|---|---|---|
| Allow-listed Unicode mark in a separate marker token, exact adjacent one-codepoint base token, valid owner/source invariants and complete enumeration | May be accepted as syntactic accent structure | Exact registry label | Separate interpretation; unspecified absent independent context |
| Unknown mark or invalid/ambiguous range | Unresolved; preserve literal source | Unknown | Unresolved |
| Exact-owner native drawing with candidate bases | Candidate/evidence-only until G05 owner qualification and G16 independent family qualification pass | Candidate alternatives/unknown only | Separate alternatives; never inferred from geometry |
| Unowned, region-only, cross-owner or wrong-frame drawing | Excluded from marker synthesis; retain G05 local blocker | None accepted | None |
| TeX control word or standalone punctuation marker under current grammar | Unconsumed/unresolved source | Not recognized | Not inferred |

Shape identity and mathematical meaning are separate. A recognized structural accent may have multiple \`NotationInterpretation\` alternatives or no selected meaning. An overline does not imply mean/conjugate; an arrow does not imply vector; glyph count does not determine semantic scope.

**G09 design closure:** all G09-specific implementation-blocking choices are explicit. This contract is design-complete for bounded native-PDF hypotheses. It does not claim drawing-derived recognition, runtime implementation, or empirical qualification. G05 exact owner association, G03/G07 geometry/pair runtime work, and G16 independent qualification remain hard gates.
