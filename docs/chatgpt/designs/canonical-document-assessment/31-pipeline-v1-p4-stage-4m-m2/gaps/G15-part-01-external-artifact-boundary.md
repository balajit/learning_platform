<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G15 part 1 — external artifact boundary

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §5.10 — 5.10 External notation artifact boundary — adversarial contract correction

## Original source blocks

<a id="src-b0064"></a>
<!-- SOURCE_BLOCK_START id="B0064" sha256="3aceb3e1c5ab246d6fd87cff3788c43188f99c59bcf44c5178626347e3611b09" -->
### 5.10 External notation artifact boundary — adversarial contract correction

**Verified conflict:** Part 25 explicitly says the artifact attached to `EquationPayload` is an external typed artifact and must not expose parser-specific AST/SLT/packed-forest classes, scoring internals or candidate graphs. The current `models/v1/notation.py::NotationArtifact` violates that contract: it exposes `interpretations` containing expression nodes/roots, `geometry_parse_roots`, `joint_graph`, and internal `source_token_ids`. `notation_reconstruction.py::_make_artifact` populates those fields, and `equation_payload_from_notation_artifact` attaches the complete model to `EquationPayload`. This is not merely a future concern; it is an existing design-contract mismatch.

**Required correction:** split the internal reconstruction result from the external canonical artifact. Do not create another pipeline or parser:
- Add internal frozen `NotationReconstructionDetail` in `specialists/notation_reconstruction.py` with exact fields: `detail_id`, `artifact_id`, `archive_id`, `source_index_sha256`, `page_number`, `owner_path`, `candidate_id`, `source_token_ids`, full per-character `observation_references: tuple[NotationObservationReference,...]`, `source_ranges`, `interpretations`, `geometry_parse_roots`, `joint_graph`, structural hypotheses and role assignments, geometry parse requests, `ThresholdAdjudicationRecord` values, `NotationEnumerationReport` values, producer versions and diagnostics. Its `detail_id` is SHA-256 over canonical JSON of every field except itself. Exactly one detail is paired to each external artifact ID; duplicate or missing pairs are a failed reconstruction result. It is consumed by internal resolution, claims, replay and diagnostics only.
- Keep `JointNotationReconstructionResult` as the internal stage result. Add `reconstruction_details: tuple[NotationReconstructionDetail,...]`; its `artifacts` field contains only external `NotationArtifact` projections. Internal result identity commits to both details and external artifact IDs.
- Change `_make_artifact` into two pure functions: `_make_reconstruction_detail(...)` builds the full graph/interpretations/geometry roots; `_make_external_artifact(detail, ...)` projects the allowed fields. Do not copy internal node/edge arrays into the external artifact.
- Keep `equation_payload_from_notation_artifact(artifact: NotationArtifact)` as the existing adapter. `EquationPayload` shape and the existing canonical owner/builder boundary remain unchanged.

**External `NotationArtifact` schema v2.0:** retain only:
- `artifact_id`, `schema_version="notation-artifact-2.0"`;
- archive ID, source-index digest, page number and canonical owner path;
- outcome/status using the existing `NotationArtifactStatus` vocabulary;
- exact `source_text`, a tuple of typed `source_ranges` (one contiguous RAWDICT interval per consumed P1 text SourceAddress), and compact P2 `source_references` (one span-level reference per text SourceAddress plus every required geometry-marker/supporting observation reference; no parser token IDs);
- optional `NotationAlternativeSummary` entries containing alternative-group ID, alternative count, selected flag, domain (mathematics/physics/chemistry/unspecified), opaque sorted `structure_family_ids` and role-ordered `font_profile_ids`, outcome and ambiguity reason codes only—no raw font names, metrics, AST nodes, grammar production IDs, parse roots or candidate graph;
- `NotationProjection` (plain text/LaTeX/MathML, renderer/version, projection status);
- compact `NotationLayoutOutcome` (display/inline/unknown, line grouping, alignment, label and continuation statuses; unknown when SD-09 evidence is absent);
- opaque `NotationPolicyProvenance` (policy ID/digest and qualification status);
- bounded `NotationEnumerationSummary` (overall completeness plus per-stage attempted/emitted/omitted counts and budget names/values; no candidate IDs, last keys or frontier contents);
- producer/rule version map, bounded diagnostic codes/counts. Do not expose candidate IDs, graph nodes/edges, frontier contents, parser counters per production, threshold-adjudication IDs or calibration samples.

Remove `source_token_ids`, `interpretations`, `geometry_parse_roots` and `joint_graph` from external `NotationArtifact`; move their content into `NotationReconstructionDetail`. The following concrete schema-2.0 records are normative (all models frozen with `extra="forbid"`; collections are tuples, not mutable lists):

```python
class NotationSourceRange(BaseModel):
    source_address_id: str
    start: int                 # RAWDICT character index, inclusive
    end: int                   # RAWDICT character index, exclusive; end > start
    offset_unit: Literal["rawdict_span_character_index"]
    indexing: Literal["half_open"]

class NotationSourceReference(BaseModel):
    page_number: int
    reference_kind: Literal["text_span", "geometry_marker", "supporting_observation"]
    source_address_id: str | None
    source_observation_id: str  # SHA-256 P2 observation identity
    p2_identity_key: tuple[str, ...]
    archive_section: str
    archive_path: str
    archive_role: str
    nested_path: tuple[str | int, ...]

class NotationObservationReference(BaseModel):
    # Internal-only: one record for every character/geometry observation used.
    page_number: int
    source_address_id: str | None
    source_observation_id: str
    observation_kind: str
    p2_identity_key: tuple[str, ...]
    archive_section: str
    archive_path: str
    archive_role: str
    nested_path: tuple[str | int, ...]

class NotationAlternativeSummary(BaseModel):
    alternative_group_id: str   # SHA-256
    alternative_count: int      # >= 1
    selected: bool
    domain: Literal["mathematics", "physics", "chemistry", "unspecified"]
    structure_family_ids: tuple[str, ...]  # sorted unique opaque IDs
    font_profile_ids: tuple[str, ...]      # ordered by semantic role
    outcome: Literal["recognized", "ambiguous", "partial", "unsupported", "unknown"]
    reason_codes: tuple[str, ...]

class NotationPolicyProvenance(BaseModel):
    policy_id: str
    policy_digest: str          # SHA-256
    qualification_status: Literal["qualified", "unqualified", "mixed", "unknown"]

class NotationLayoutOutcome(BaseModel):
    display_mode: Literal["display", "inline", "unknown"]
    line_grouping: Literal["single_line", "multi_line", "unknown"]
    alignment: Literal["left", "center", "right", "unknown"]
    label_status: Literal["present", "absent", "unknown"]
    continuation_status: Literal["continued", "not_continued", "unknown"]
    evidence_observation_ids: tuple[str, ...]

class NotationEnumerationStageSummary(BaseModel):
    stage_id: str
    budget_name: str
    budget_value: int
    attempted_count: int
    emitted_count: int
    omitted_count: int
    complete: bool

class NotationEnumerationSummary(BaseModel):
    completeness: Literal["complete", "limit_exceeded", "unavailable"]
    stages: tuple[NotationEnumerationStageSummary, ...]

class NotationArtifact(BaseModel):
    artifact_id: str            # SHA-256 of every other field's canonical JSON
    schema_version: Literal["notation-artifact-2.0"]
    archive_id: str
    source_index_sha256: str
    page_number: int
    owner_path: tuple[NotationOwnerReference, ...]
    status: NotationArtifactStatus
    composition_scope: Literal[
        "complete_expression", "incomplete_expression",
        "notation_or_nonnotation_ambiguous", "unknown"
    ]
    source_text: str
    source_ranges: tuple[NotationSourceRange, ...]
    source_references: tuple[NotationSourceReference, ...]
    alternative_summaries: tuple[NotationAlternativeSummary, ...]
    projection: NotationProjection
    layout_outcome: NotationLayoutOutcome
    policy_provenance: NotationPolicyProvenance
    producer_versions: tuple[tuple[str, str], ...]  # sorted unique key/value pairs
    enumeration_summary: NotationEnumerationSummary
    diagnostics: tuple[str, ...]  # bounded stable diagnostic codes only
```

**Schema validators and cross-field rules:**
- SHA-256 fields are exactly 64 lowercase hexadecimal characters. `artifact_id` is recomputed from canonical JSON of every other field (sorted keys, compact separators, UTF-8, finite numbers only); a mismatch rejects deserialization/verification.
- `source_ranges` is unique by `source_address_id`, nonempty, within the P2 RAWDICT span, and sorted by exact P1 native source order. Each range has exactly one same-address `reference_kind="text_span"` reference. Every text-span reference has exactly one range. Geometry-marker/supporting references have no range. `source_references` is unique by `source_observation_id`; all references match artifact archive/page identity.
- Alternative group IDs are unique; counts are positive; family IDs are sorted/unique; font-profile IDs retain semantic role order. At most one alternative summary is selected. `status="recognized"` requires `composition_scope="complete_expression"`, exactly one selected summary with `outcome="recognized"`, and complete enumeration. A complete but semantically ambiguous expression has `status="ambiguous"`, `composition_scope="complete_expression"`, no selected summary and at least two compatible complete alternatives. Ambiguity between notation and ordinary prose uses `composition_scope="notation_or_nonnotation_ambiguous"` and is not composable. Partial recognition uses `incomplete_expression`; unknown/inapplicable cases use `unknown`.
- `enumeration_summary.completeness="complete"` only when every required stage is complete and report counts reconcile. Any exhausted required budget makes it `limit_exceeded`; missing required evidence makes it `unavailable`. The external summary never includes candidate IDs, last keys or frontier digests.
- `producer_versions` is sorted by unique key. Diagnostics are stable bounded codes, never raw source text, font names, stack traces or arbitrary parser messages.
- `source_text` must equal the exact concatenation of the P2-resolved `source_ranges`; this is checked by `validate_external_artifact_against_p2(artifact, archive, source_index)`, not by a Pydantic validator that lacks archive bytes.

Bump schema to 2.0 and update `EquationPayload` serialization/schema references, serializers, API schemas, fixture snapshots and all tests atomically. Part 30 states no production persisted parser artifacts or live external consumers exist; therefore follow the clean-design rule and do not add v1 compatibility adapters or legacy parsing paths.

**Exact source-text and P2-reference projection rule (required by the composition contract):**

The external artifact uses two separate ledgers. Do not overload a per-character evidence reference with a repeated token-range hull.

1. `NotationSourceRange` is the authoritative text-consumption record: `(source_address_id, start, end, offset_unit="rawdict_span_character_index", indexing="half_open")`. It identifies one nonempty contiguous range in one P1 RAWDICT text span. An artifact has at most one range per `source_address_id`; if a single expression needs disjoint ranges in the same span, it is not composable as one Equation. The tuple is sorted by the P1 `SourceAddress.native_position`, then start/end.
2. `NotationSourceReference` is the P2 evidence locator ledger and has no `source_range` field in schema 2.0. It carries `page_number`, `reference_kind` (`text_span`, `geometry_marker` or `supporting_observation`), optional `source_address_id`, unique `source_observation_id`, exact `p2_identity_key`, `archive_section`, `archive_path`, `archive_role` and `nested_path`. Emit exactly one `text_span` reference for each source address in `source_ranges`; retain each geometry marker/supporting observation as its own reference. A text-span reference must resolve to the exact P2 RAWDICT span for that source address. Geometry-only references have no text range and never create synthetic text tokens.
3. Keep all per-character source-observation IDs, token IDs, lexical alternatives and exact character locators in internal `NotationReconstructionDetail.observation_references: tuple[NotationObservationReference,...]`. Do not expose them as repeated external span references. The external `NotationSourceReference` tuple is a compact projection grouped to one verified span-level reference per text source address plus the required geometry/supporting observations.
4. For each `NotationSourceRange`, resolve the exact RAWDICT span through its P2 `EvidenceLocation` and reconstruct the range by concatenating `rawdict_span["chars"][i]["c"]` for `start <= i < end`. Validate the range against `len(rawdict_span["chars"])`, not `len(CapturedTextSpan.text)`; one RAWDICT character's `c` value may contain multiple Unicode codepoints. `source_text` is the concatenation of these exact range strings in source-address reading order. Never construct it from `token.text`, normalized text or invented separators.
5. The source-range hull may include only characters belonging to the expression plus intervening whitespace. Every consumed non-whitespace character must be represented by the selected expression's source-token/marker evidence. If unrepresented punctuation or prose lies between expression characters, or the range crosses an unowned source gap, reject composition and preserve the original TextSegment. Whitespace before/after the expression remains in residual segments; whitespace between expression tokens is included in the expression range and exact `source_text`.
6. P2 text-span references and `source_ranges` are cross-validated: each range has exactly one same-address `text_span` reference; every `text_span` reference has exactly one range; geometry/supporting references have none. The P2 resolver independently verifies archive/index/page identity, the exact source address, nested locator and reconstructed character sequence before any canonical mutation.
7. Source references are unique by `source_observation_id` and sorted by source order, then reference kind and observation ID. Source ranges are unique by `source_address_id` and sorted by native source order. The artifact identity digest commits to both ledgers and the exact `source_text`.

This split avoids the current model's ambiguity: `_source_references` emits one reference per character observation and repeats the entire token range on each reference, while the canonical composition contract needs one contiguous span interval. Schema 2.0 deliberately makes the span range and the P2 observation ledger separate typed fields.


**Outcome mapping:** preserve the existing Part 30 recognition outcomes (`EXPLICITLY_IDENTIFIED`, `STRUCTURALLY_RECOGNIZED`, `PATTERN_ONLY`, `PARTIALLY_RECOGNIZED`, `AMBIGUOUS`, `UNSUPPORTED`, `INSUFFICIENT_EVIDENCE`) internally, and the Part 25 terminal dispositions (`consumed`, `retained_non_notation`, `unresolved`, `unsupported`, `unavailable`, `excluded_by_scope`, `limit_exceeded`, `failed`) for source accounting. Do not invent a new external `incomplete_budget` outcome. A report with incomplete enumeration maps to the existing `limit_exceeded`/resource-limit outcome and prevents unique acceptance. A complete but unresolved candidate maps to `PARTIALLY_RECOGNIZED`, `AMBIGUOUS` or `INSUFFICIENT_EVIDENCE` as appropriate. Keep `NotationRelationDecision.disposition` values `accepted`, `rejected`, `ambiguous`, `unresolved`, `unsupported`; use reason codes and report completeness rather than expanding that enum unnecessarily.

**Exact outcome/terminal mapping:**

| Internal Part 30 recognition outcome | External `NotationArtifact.status` | Part 25 source terminal disposition | Projection rule |
|---|---|---|---|
| `EXPLICITLY_IDENTIFIED` | `recognized` | `consumed` | Emit normalized projection only when family policy and all structural prerequisites are qualified. |
| `STRUCTURALLY_RECOGNIZED` | `recognized` | `consumed` | Emit projection only when one complete structure is selected; retain pattern/domain labels as provenance. |
| `PATTERN_ONLY` | `insufficient_evidence` | `unresolved` | No disputed LaTeX/MathML; retain source text and bounded evidence summary. |
| `PARTIALLY_RECOGNIZED` | `partially_recognized` | `unresolved` | Do not emit a complete Equation for the incomplete span; preserve recognized subparts and source coverage internally. |
| `AMBIGUOUS` | `ambiguous` | `consumed` only when `composition_scope="complete_expression"` and the exact source range is composed into one Equation; otherwise `unresolved` | A complete expression envelope with multiple compatible interpretations may be one Equation with source text only and no disputed LaTeX/MathML. Ambiguity between notation and prose is not composable. |
| `UNSUPPORTED` | `unsupported` | `unsupported` or `retained_non_notation` according to scope | Never fabricate a parse; preserve original content. |
| `INSUFFICIENT_EVIDENCE` | `insufficient_evidence` | `unavailable` or `unresolved` | Preserve source content; state which capture/evidence prerequisite is unavailable. |
| Any parser/graph/materializer budget exhausted | `resource_limit_exceeded` | `limit_exceeded` | No unique acceptance; preserve exact bounded summary and frontier digest internally. |
| Scope explicitly excludes the content | `excluded_by_scope` | `excluded_by_scope` | Leave it to the owning content path; do not create a notation Equation. |
| Internal execution/validation failure | `failed` | `failed` | Fail closed; do not silently convert to unsupported or no-candidate. |

`retained_non_notation` is used only when the complete candidate enumeration establishes that the source span is ordinary non-notation content; it is not a synonym for unsupported or unrecognized. A limit-exceeded search can never produce `retained_non_notation` because absence was not established.

**Canonical composition rule:** only a source-complete notation expression envelope becomes one canonical `ElementType.EQUATION`. A uniquely recognized expression may carry normalized projections only when its family policy and all structural prerequisites are qualified. A complete expression with multiple compatible interpretations may still become one Equation with `status="ambiguous"`, exact source text, and no disputed LaTeX/MathML. It is composable only when the ambiguity is between interpretations of the same complete notation expression, not between notation and ordinary prose, and all alternatives share the same page/owner/source interval. Incomplete, limit-exceeded, unsupported or insufficient-evidence material remains source-backed content with its terminal disposition; it is not fabricated into a complete Equation. The internal reconstruction detail remains available for investigation/replay but never leaks into the canonical document payload.

**Adversarial tests:** assert external artifact JSON contains no `joint_graph`, `geometry_parse_roots`, `interpretations.nodes`, parser root IDs, grammar production IDs or per-production scoring/counters; assert internal reconstruction detail retains them and round-trips. Verify ambiguous complete expression yields one Equation and no disputed projection; partial expression yields retained source content and no Equation; projection failure does not erase a valid source-backed artifact; policy/limit diagnostics survive external projection only as bounded summaries. Verify no internal field is reachable through `EquationPayload.notation_artifact`.

<!-- SOURCE_BLOCK_END id="B0064" -->
