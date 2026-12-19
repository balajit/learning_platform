<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G15 part 2 — canonical composition and integration

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.2.2 — 6.2.2 Application execution boundary and migration gate
- §6.2.3 — 6.2.3 Normative notation-to-CanonicalDocument B composition contract
- §6.2.3.1 — 6.2.3.1 Existing canonical payload and owner rules
- §6.2.3.2 — 6.2.3.2 Required V1 call order and single working B
- §6.2.3.3 — 6.2.3.3 Accepted artifact selection and exact source-range partition
- §6.2.3.4 — 6.2.3.4 Minimal CanonicalDocumentBuilder extension and atomic application
- §6.2.3.5 — 6.2.3.5 Footnote/list marker preservation during segment replacement
- §6.2.3.6 — 6.2.3.6 Determinism, idempotency and required tests
- §6.2.3.5 — 6.2.3.5 Fail-closed P2 references and parser exception handling (current-code corrections)
- §6.2.4 — 6.2.4 P3 claim-stage invocation — existing runner, exact hand-off

## Original source blocks

<a id="src-b0079"></a>
<!-- SOURCE_BLOCK_START id="B0079" sha256="87a36a2d85a7ed5c211c35e24c68e37199d33d4b208f606a42165c190dbea242" -->
#### 6.2.2 Application execution boundary and migration gate

Verified branch source: scripts/prove_pipeline_fresh_run.py:38,60 imports and awaits pipeline.document.runner.run_pipeline(process_id, resolved, factory). src/learning_platform/pipeline/document/runner.py:707–727 wraps _run_pipeline_impl in finally cleanup of a verified private source copy. At 433–530 the implementation validates process/document/run identity, resource ownership and receipt digest, and uses the verified execution path. At 600–705 it withholds Resource attachment for incomplete units, otherwise dispatches to structure.attach_resource or attach_book with all_layouts; it records attachment status and commits. This is a PageLayout-based application path, not the v1 CanonicalDocument B path. Separately pipeline/factory.py:17–69 wires UrlAwareParser and PipelineOrchestrator with normalizer/enricher/unit/concept/graph/sequence stages; it does not wire the v1 notation specialist. Neither inspected entry point directly invokes the v1 mapper or reconstruction. This is a positive finding about these entry points, not a repository-wide absence proof.

[G15](G15-canonical-composition-and-orchestration.md#src-b0022) implementation boundary: first qualify native notation against the existing v1 archive/P2/A/B contracts in 6.2.1. Do not insert a CanonicalDocument into all_layouts or change attach_resource/attach_book payloads; they are different contracts. Do not bypass verified execution-copy source integrity, resource ownership or incomplete-unit attachment checks. Application adoption requires an explicit canonical B consumer/persistence contract and a caller trace; no claim that adding a specialist registration enables application execution. The existing application pipeline remains unchanged until that contract is established. This is a migration gate, not a proposal for a second application pipeline.

Acceptance: the existing fresh-run proof continues to use its current contract; a v1 integration test starts from a real native PDF archive and independently creates A/B, reconciles P2, reconstructs and composes B, verifies A unchanged and checks every emitted source reference against P2. An application adoption test must additionally prove that the actual application caller invokes the qualified v1 path and persists the intended result under the correct process/document/run identity. Do not substitute the v1 test for the application test.

<!-- SOURCE_BLOCK_END id="B0079" -->

<a id="src-b0080"></a>
<!-- SOURCE_BLOCK_START id="B0080" sha256="0a4d75c2c8c043d8497023eff6cfe260d70641cf67672093f2219414abffb358" -->
#### 6.2.3 Normative notation-to-CanonicalDocument B composition contract

This section closes the earlier “exact element insertion/replacement API remains gated” gap using the actual V1 models and the existing text/list/footnote handoffs. It is a narrow extension of the existing specialist path, not a second document model or a new pipeline.

<!-- SOURCE_BLOCK_END id="B0080" -->

<a id="src-b0081"></a>
<!-- SOURCE_BLOCK_START id="B0081" sha256="b09f843723c4ce390487e63827525d9a5d611f223e284e2b55fe7cc588259ec2" -->
##### 6.2.3.1 Existing canonical payload and owner rules

The following contracts are already present and must be reused:

- models/v1/document.py defines ElementType.EQUATION and EquationPayload(type="equation", latex, mathml, plain_text, display, label, notation_artifact). Do not add a second equation payload or store the notation artifact only in metadata.
- DocumentElement already carries id, type, parent_id, child_ids, payload, page_number, sequence, bounds, source_addresses and metadata. Equation elements must use those fields; the notation artifact remains the typed payload's notation_artifact. Add a typed source_ranges tuple to TextSegmentPayload and a typed marker_source_ranges tuple to ListItemPayload, both using the existing NotationSourceRange model. Do not make source ranges authoritative in metadata.
- _ALLOWED_CHILDREN already permits inline Equation children under Paragraph, Heading, Caption, Link, ListItem and TableCell. The document validator rejects an inline equation as a root, rejects display equations under Paragraph/Heading/Caption/Link, and permits display equations as roots or block children where the parent permits block elements. Respect these checks; do not weaken the validator.
- NotationArtifact already stores archive_id, source_index_sha256, page_number, owner_path, source_token_ids, source_references, interpretations, geometry_parse_roots, joint_graph and projection. NotationSourceRange is a half-open rawdict_span_character_index range within one SourceAddress. Use these ranges as the authoritative character offsets for composition. Do not infer offsets from LaTeX, normalized text, visual bounds or string search.
- CanonicalDocument.page_element_inventory is unique by source_id. TextFlow/Table/List have already marked their original span source IDs consumed. Notation must not call mark_source_consumed a second time; it refines the canonical projection of an already-consumed source span.
- FootnoteAssociation is a document-level relation to one exact TextSegment element ID and one half-open range in that segment's current payload text. Its marker_start/marker_end are Python Unicode-codepoint offsets into TextSegmentPayload.text (the model checks end-start == len(marker_text)); they are not RAWDICT character indices. A notation rewrite must preserve or explicitly remap that target; silently deleting it makes the CanonicalDocument invalid.
- Current implementation detail: ListReconstruction stores LIST_ITEM.metadata.marker_source_ranges and partial TextSegment.metadata.source_text_range, both calculated from Python string/regex offsets over CapturedTextSpan.text. TextFlow and TableComposer create full-span TextSegments without a source range. Migrate these to typed ListItemPayload.marker_source_ranges and TextSegmentPayload.source_ranges. Convert Python codepoint boundaries to RAWDICT character-index boundaries through the exact per-character mapping; do not copy the current metadata integers into NotationSourceRange. List marker ranges are excluded from list-item content ownership and must not be turned into equation content.

<!-- SOURCE_BLOCK_END id="B0081" -->

<a id="src-b0082"></a>
<!-- SOURCE_BLOCK_START id="B0082" sha256="aceeaf3fa9a2d9977d98d7d81930e4a231e2280eeb648681aad1c84e620844d1" -->
##### 6.2.3.2 Required V1 call order and single working B

Implement one thin run_notation_vertical_slice adapter in the existing specialists/notation_reconstruction.py module. It consumes the existing P4 handoffs; it does not schedule or replace them.

Input contract (frozen dataclass; exact field types are normative):
- `archive: CaptureArchive`
- `source_index: SourceObservationIndex`
- `baseline: SealedCanonicalDocument`
- `mapping_report: BaselineMappingReport`
- `capture: CaptureObservationDocument`
- `page_number: int` (one-based physical page; required, never inferred from a result)
- `table_result: TableVerticalSliceResult | None`
- `text_flow_result: TextFlowExecutionResult`
- `list_result: ListReconstructionExecutionResult | None`
- `footnote_result: FootnoteReconstructionExecutionResult`
- `policy_manifest: NotationPolicyManifest` (immutable parsed manifest whose canonical SHA-256 is recomputed and checked at entry)
- `specialist_runner: SpecialistRunner` (the existing runner configured with the existing registry containing `register_notation_claim_stage`; no new runner or registry is created)
- `max_page_candidate_tokens: int = 50_000` and `max_owner_candidate_tokens: int = 2_000` (positive, explicit resource limits; these names are distinct because the existing candidate builder uses separate page and per-owner limits).
The adapter result is a frozen `NotationVerticalSliceResult` with: `status: Literal["completed","partial","failed"]`; `page_number`; `working_document: CanonicalDocument | None` (present only for completed/partial success); `candidate_set: NotationCandidateSet | None`; `claim_stage_result: NotationClaimStageResult | None`; `relationship_graph: NotationRelationshipGraph | None`; `policy_context: NotationPolicyContext | None`; `resolution_result: NotationResolutionResult | None`; `reconstruction_result: JointNotationReconstructionResult | None` (including internal reconstruction details); `composition_plan_digest: str | None`; `source_dispositions: tuple[SourceDisposition,...]`; `transformations: tuple[TransformationRecord,...]`; and stable `failure_code/reason_codes`. A validation or internal exception returns `status="failed"`, `working_document=None`, and the caller's original B remains unchanged; evidence/resource abstention returns `status="partial"` with the unchanged or safely composed B and explicit unresolved dispositions. Do not return a partially mutated B.

The final working B is footnote_result.working_document. Do not accept a second independent working_document argument; that would allow the caller to pass a graph different from the checked handoff. The table result is optional because a page may have no selected table. The list result is required exactly when TextFlowPageResult.deferred_list_item_source_ids is non-empty. Footnote result is required even when its result status is not_applicable: it is the final owner/association handoff and returns the validated B.

Validate before constructing the spatial map:
1. baseline.verify() is true; baseline.load_mapping_report() equals mapping_report; mapping_report.archive_id and source_sha256 equal archive manifest identity.
2. ArchiveToMapperAdapter().to_mapper_input(archive) equals capture; source_index.archive_id equals archive.archive_id; reconcile_source_observation_index(archive, source_index) succeeds.
3. `text_flow_result.page_result.specialist_id/version` is `text_flow/1.1` and `page_result.page_number == page_number`. If table_result is supplied, its B must be an ancestor of TextFlow B: every table result node and table root/child reference must still exist unchanged in text_flow_result.working_document; its reserved_text_source_ids must be represented by the Stage-1 unresolved dispositions and must not be represented by a TextFlow paragraph/segment.
4. If TextFlow deferred list IDs are non-empty, `list_result` must be present; if empty, it may be absent or present only with an empty Stage-2 disposition set. When present, `list_result.page_result.specialist_id/version` is `list_reconstruction/1.0`, its page matches, its source dispositions account for exactly the deferred IDs, and every Stage-1 node remains unchanged in `list_result.working_document`.
5. `footnote_result.page_result.specialist_id/version` is `footnote_reconstruction/1.0` and `page_result.page_number == page_number`. Its B must contain all nodes from the preceding text/list B unchanged. Every FootnoteAssociation must resolve to an existing TextSegment and its exact marker range must still equal marker_text.
6. `footnote_result.working_document.document_id == capture.document_id`; `metadata.extraction.archive_id == archive.archive_id`; the requested page and page inventory each occur exactly once. No source inventory ID is duplicated.
7. Capture the sealed A canonical_json and mapping-report hashes before work; recheck both immediately before returning.

The adapter's internal call order is fixed:
1. `spatial_map = build_page_spatial_map(archive, source_index, page_number, max_glyph_quad_derivations=max_page_candidate_tokens)`. The glyph-quad derivation budget is the page token budget (50,000), not the per-owner candidate cap.
2. If `table_result` exists, `table_refs = build_table_page_layout_references(table_result.page_result, final_B)`; otherwise `table_refs = ()`. Reuse the existing table-to-layout adapter and preserve selected table/table-cell canonical owners.
3. `layout_map = build_page_layout_map(spatial_map, canonical_region_references=table_refs)`.
4. `relationship_graph = build_notation_relationship_graph(spatial_map, final_B, layout_map=layout_map, with the existing 100,000-edge / 1,000,000-comparison graph budgets)`. This is the existing policy-independent graph builder; do not pass a policy context that cannot exist until the graph has supplied owner attribution.
5. `policy_context = build_notation_policy_context(spatial_map, relationship_graph, policy_manifest)`. Verify its archive/index/page/spatial-map/graph/manifest digests and retain this exact immutable object for the remaining calls.
6. `candidate_set = build_notation_candidate_set(spatial_map, relationship_graph, max_tokens=max_page_candidate_tokens, max_candidate_tokens=max_owner_candidate_tokens)`.
7. `claim_stage = specialist_runner.run("notation_claims", NotationClaimStageInput(archive=archive, source_index=source_index, candidate_set=candidate_set))`. Verify archive/index/candidate-set/page IDs, ClaimEvidenceIndex binding and the candidate→claim→terminal bijection. This is the single P3 invocation required by [§6.2.4](G15-part-02-canonical-composition-and-integration.md#src-b0088); do not call `run_notation_claim_stage` separately.
8. `resolution = resolve_notation_candidates(spatial_map, relationship_graph, candidate_set, policy_context=policy_context, claim_stage_result=claim_stage)`. The resolver must retain the same policy-context and P3 result digests in its identity.
9. `joint = reconstruct_notation_jointly(spatial_map, relationship_graph, candidate_set, resolution, policy_context=policy_context, claim_stage_result=claim_stage, max_geometry_seeded_parse_requests=128, max_geometry_seeded_parse_tokens=64)`. Enforce the existing 4,096-node / 16,384-edge joint-graph caps and the new edge-attempt/structural-tuple budgets specified in [§5.6](../shared/03-bounded-candidate-enumeration.md#src-b0044); exhaustion is incomplete, never unique acceptance.
10. Build and validate the complete composition plan from paired `joint.reconstruction_details` and `joint.artifacts` (internal detail proves interpretation eligibility; the external artifact supplies the canonical payload/provenance). Do not mutate `final_B` while planning.
11. Deep-copy `final_B` through `CanonicalDocumentBuilder.for_transaction(final_B)`, apply the complete plan through the existing builder, validate the whole copied graph, verify A and the mapping-report hashes again, and return the validated B plus all P3/P4 evidence outputs.

If any identity, handoff, policy-manifest, enumeration-integrity, source-range, ownership or composition invariant fails, return the typed `failed` result and leave the original `final_B` unchanged. Expected evidence/resource abstention returns `partial` with explicit reports and unchanged source content where no safe composition exists. Do not catch programming errors and relabel them as unsupported/unavailable; do not return a partially mutated graph. The adapter must not invoke pipeline/document/runner.py or modify its all_layouts/Resource contract; that application path is separate and still not wired to V1.

<!-- SOURCE_BLOCK_END id="B0082" -->

<a id="src-b0083"></a>
<!-- SOURCE_BLOCK_START id="B0083" sha256="6463378a7a53465cb41aced90bdc649bda4415ffa6b21a8d6ccbed9b57955660" -->
##### 6.2.3.3 Accepted artifact selection and exact source-range partition

An artifact is eligible to create a canonical Equation only when all conditions hold:
- Its paired internal `NotationReconstructionDetail` exists, its `artifact_id` equals the external artifact ID, and its archive/index/page/owner/source-range/policy identities match exactly.
- For `status="recognized"`, the detail contains exactly one selected interpretation with internal status `recognized`, all required constraints are satisfied, and `composition_scope="complete_expression"`.
- For `status="ambiguous"`, the detail contains at least two compatible source-complete notation interpretations over the exact same source interval and canonical owner; every interpretation satisfies source coverage/owner/page constraints, and the ambiguity is not notation-versus-prose. The external artifact must have `composition_scope="complete_expression"`, no selected alternative and no disputed normalized projection. The adapter may compose this as one Equation carrying exact source text only.
- All other statuses/scopes are non-composing. Never look for `NotationInterpretation` inside the external schema-2.0 artifact.
- candidate-set and joint reconstruction identities match archive, P2 index, page and relationship graph;
- the interpretation has satisfied source_coverage, owner_scope and page_scope constraints, and no unresolved structural prerequisite;
- no relevant enumeration report is incomplete, no joint resource limit is exceeded, and the artifact is not listed in unprocessed geometry candidates;
- every `source_ranges` entry is within its exact P2 RAWDICT span; each has exactly one matching span-level `source_references` entry; all geometry-marker/supporting references resolve to their exact P2 locators;
- all source ranges map to existing TextSegment children under the exact same canonical owner, or to one exact owner group that can be replaced atomically;
- no source range overlaps a reserved list marker range or an established FootnoteAssociation marker range;
- the artifact does not conflict with another selected artifact's consuming source ranges.

All other artifacts remain in the returned notation evidence and P3 claim set, but do not replace canonical source text. In particular, `pattern_only`, `partially_recognized`, `insufficient_evidence`, `unsupported`, `unavailable`, `excluded_by_scope`, `failed`, `resource_limit_exceeded`, and ambiguous artifacts whose `composition_scope` is not `complete_expression` are non-composing.

For each eligible artifact:
1. Read `artifact.source_ranges` directly. It already contains one canonical contiguous interval per source address; do not reconstruct ranges by deduplicating per-character references. Verify that each range has exactly one matching `reference_kind="text_span"` source reference and that no extra text-span reference exists without a range.
2. For each source_address_id, resolve the exact RAWDICT span through its P2 EvidenceLocation and read rawdict_span["chars"]. Validate offset_unit == rawdict_span_character_index, indexing == half_open, and 0 <= start < end <= len(rawdict_span["chars"]). Do not compare a RAWDICT character index to len(CapturedTextSpan.text): one RAWDICT char c value may contain more than one Unicode codepoint. Validate that the source address belongs to artifact.page_number and the archive/index.
3. Sort intervals by the original P1 SourceAddress.native_position and then start/end. Within each source span, intervals must form the exact contiguous source interval assigned to this artifact. A gap is allowed only when the gap is itself represented by source-addressed whitespace token ranges in the same artifact; never absorb an unreferenced punctuation/prose range between the first and last token.
4. Locate the current TextSegment whose TextSegmentPayload.source_ranges contains the interval for the same source_address_id. Reconstruct the expected payload by concatenating rawdict_span["chars"][start:end][i]["c"] in order; require exact equality with TextSegmentPayload.text. A full-span segment has range [0,len(rawdict_span["chars"])] even when no notation is present. Migrate TextFlow and TableComposer to write this typed full-span range and ListReconstruction to write typed content-only ranges before enabling notation composition; there is no metadata fallback in the final contract.
5. Every segment to be replaced must be a direct child of the artifact's exact final owner element. Selected child IDs must form a contiguous run in parent.child_ids and their source order must match the artifact ranges. If a non-text child, a different owner, an unrepresented source gap or an owner boundary interrupts the run, do not compose that artifact.
6. Build a single ordered replacement stream for all selected artifacts in that owner. Split original source segments at exact accepted interval boundaries. Emit unchanged residual text slices and one Equation element per non-overlapping artifact. Multiple equations in one paragraph are supported only when their source intervals do not overlap and their replacements can be ordered unambiguously. A nested fraction/radical/script is part of one artifact's NotationExpressionNode tree; it is not a second overlapping Equation element.
7. Verify the replacement stream is an exact partition using RAWDICT character indices: for every original TextSegment range, the ordered residual `TextSegmentPayload.source_ranges` and `EquationPayload.notation_artifact.source_ranges` partition every character index exactly once, with no gaps or overlaps. Reconstruct each output text by concatenating its rawdict char c values and compare to its payload. Whitespace before/after the equation remains in residual text. Whitespace between the first and last equation token must be explicitly represented by source references in that artifact; otherwise the artifact is non-contiguous and cannot be composed as one Equation. Never leave a residual whitespace slice interleaved inside a single Equation element. Punctuation/prose between expression tokens is never absorbed.

The equation element contract:
- type=ElementType.EQUATION; payload=equation_payload_from_notation_artifact(artifact, display=<derived by the display rule below>).
`source_addresses` is the unique ordered set of all original P1 `SourceAddress` records referenced by the artifact's text ranges and geometry/supporting P2 references; order by each address's exact `native_position`. Do not create synthetic source addresses.
- page_number is artifact.page_number; bounds is the union of all compatible source-token and marker-observation bounds. If there are no usable bounds, set bounds=None; never invent a zero rectangle.
- metadata includes p4_specialist="notation_reconstruction", notation_artifact_id, notation_composition_rule_version and policy_digest. The authoritative ranges remain in EquationPayload.notation_artifact.source_references; do not duplicate them as untyped metadata. Preserve source lineage and the artifact itself in EquationPayload.notation_artifact.
- For an inline equation, parent_id is the existing paragraph/list_item/table_cell owner ID and display=False. sequence is the exact position in the parent's child_ids after the replacement stream is applied.
- For a display equation, display=True only when the artifact consumes every non-whitespace source range in one entire owner content unit, leaves no residual text, and there is exactly one accepted artifact for that unit. A paragraph root that is wholly replaced becomes a display Equation root; a whole list-item or table-cell content unit may contain a display Equation child because those parent types permit block children. Never mark a partial formula display merely because its font is larger, centered or visually separated. If complete-unit coverage cannot be proven, compose inline (where permitted) or retain source text unresolved.

<!-- SOURCE_BLOCK_END id="B0083" -->

<a id="src-b0084"></a>
<!-- SOURCE_BLOCK_START id="B0084" sha256="1e7363c9a379641cade2160aaa0916d2b038a0b1edcf1dd66ef7ee697aab4b42" -->
##### 6.2.3.4 Minimal CanonicalDocumentBuilder extension and atomic application

Before enabling range-aware notation composition, make these exact typed model changes in the existing models/v1/document.py and inventory/source_observation_index.py; do not store authoritative ranges in DocumentElement.metadata:

- Extend TextSegmentPayload with source_ranges: tuple[NotationSourceRange, ...] = (). For a PDF-backed text segment, require exactly one range for its one SourceAddress in this increment; the range uses the existing NotationSourceRange.offset_unit="rawdict_span_character_index" and half-open indexing. A full-span TextFlow/TableComposer segment is [0, len(rawdict_chars)]. A list-content segment is its marker-excluded interval. Non-PDF segments with no source addresses may have no source_ranges.
- Extend ListItemPayload with marker_source_ranges: tuple[NotationSourceRange, ...] = (). These ranges identify the marker source characters excluded from child TextSegment content. The existing LIST_ITEM.metadata.marker_source_ranges key is removed; there must be one typed authority.
- Extend the existing `SourceObservationResolver.resolve_entries(archive, index)` with optional `identity_keys: Sequence[tuple[str,...]] | None`. It calls `verify_index` exactly once, validates that requested keys are unique and all belong to `index.entries`, then resolves only those entries through the existing `_resolve_entry_verified`; `None` preserves the current complete-index behavior. Do not create a second resolver class or call `resolve_entry` repeatedly (that would re-verify the full archive/index for every address).
- Add `SourceObservationResolver.resolve_rawdict_characters(archive, index, source_address_id, *, resolved_entries=None) -> tuple[str,...]` in the same existing module. It looks up identity key `("source", source_address_id)`, finds the unique `EvidenceLocation(section="page_observations", role="supporting")` that resolves the exact RAWDICT span, and returns its ordered `chars[i]["c"]` tuple. It verifies the span against the typed mapper-input record's captured text and never reopens the PDF. If `resolved_entries` is supplied, it uses that already verified subset. A missing/duplicate RAWDICT locator, mismatched SourceAddress or text mismatch is an integrity error, not a guessed fallback.
- Add rawdict_char_counts_by_source_id to TableCompositionInput. TableVerticalSlice computes this map from its existing archive/source_index using resolve_rawdict_characters; TableComposer uses it to write the full-span TextSegmentPayload.source_ranges. Do not make TableComposer reopen or independently resolve the archive.
- TextFlowSpecialist writes one full-span TextSegmentPayload.source_ranges entry per emitted text segment. ListReconstructionSpecialist converts its current Python-string marker/content boundaries to RAWDICT character boundaries using the resolver result: construct prefix sums p[0]=0, p[i+1]=p[i]+len(char_text[i]); a codepoint boundary k maps only if k equals one p[i], in which case the RAWDICT boundary is i. If a boundary falls inside a multi-codepoint char_text, reject that list projection as unavailable; never split a RAWDICT char. Store the marker interval in ListItemPayload.marker_source_ranges and content interval in TextSegmentPayload.source_ranges. TableComposer writes [0,char_count] for each full-span table-cell text segment.
- FootnoteAssociation.marker_start/marker_end remain Unicode-codepoint offsets into the current TextSegmentPayload.text by existing model contract. They are not changed to RAWDICT indices. All remapping between footnote offsets and source ranges must use the same prefix-sum mapping above.

The current CanonicalDocumentBuilder has add_root, add_child, add_footnote_association, mark_source_consumed and validate; it has no remove/replace operation. Add only these two narrowly scoped methods in the existing specialists/builder.py:

- replace_children_with_sequence(parent_id, old_child_ids, replacement_elements): old_child_ids must be a non-empty contiguous slice of parent.child_ids; every old child must exist, have parent_id equal to parent_id, and be a TEXT_SEGMENT selected by the validated plan. Every replacement must have parent_id equal to parent_id and a unique ID not already in the document. Replace the child-ID slice in place with replacement IDs; remove the old TextSegment nodes from document.nodes and _nodes; add the replacement nodes to document.nodes and _nodes; renumber every direct child's sequence to its zero-based index in the resulting child_ids. Reject any old child referenced by an unremapped FootnoteAssociation, OrderSequence or other canonical relation.
- replace_root_with_element(old_root_id, replacement_root): old_root_id must identify a parentless Paragraph root whose entire child subtree is included in the plan; replacement_root must be a parentless display Equation with a fresh deterministic ID. Replace old_root_id in roots and reading_order.root_ids at the same index; replace it in reading_order.node_ids and every OrderSequence.node_ids; remove the old paragraph and all its now-unreferenced descendants from nodes/_nodes; add replacement_root; preserve page/source ordering. Reject promotion if any child is still referenced by a footnote relation or another canonical relation.

Do not add a generic transaction manager or a second document builder. Add CanonicalDocumentBuilder.for_transaction(document), which constructs the existing builder over CanonicalDocument.model_validate(document.model_dump(mode="python")); the caller retains the original unchanged until the validated copy is returned. Use this same factory in TextFlowSpecialist.run, ListReconstructionSpecialist.run, FootnoteReconstructionSpecialist.run, TableComposer.compose and run_notation_vertical_slice. Each specialist validates its private B and publishes it only on success. This is a small atomicity extension to the existing builder, not a new flow. The notation adapter builds all plans first; then applies them in stable owner/source order; calls builder.validate() once after all planned changes. If any mutation or validation fails, discard the private copy and return no replacement B. Recheck baseline.verify() and baseline canonical/report digests before publication.

Do not call mark_source_consumed for notation replacements. The upstream TextFlow/Table/List stage already consumed each original source span exactly once. The notation transformation records the refined projection:
- input_source_ids: every original span ID touched by the artifact;
- output_element_ids: the new Equation ID plus every residual TextSegment ID;
- operation: "compose_source_ranges_into_equation";
- rule_version: exact notation composition version;
- evidence: artifact ID, source ranges, P2 identity, owner element ID and policy digest.
For each affected original source span, the notation page result emits one source-disposition override that replaces the earlier canonical target list with the exact new Equation/residual TextSegment IDs. It does not emit a second terminal inventory disposition. The union of replacement output source ranges must equal the original source span range exactly.

<!-- SOURCE_BLOCK_END id="B0084" -->

<a id="src-b0085"></a>
<!-- SOURCE_BLOCK_START id="B0085" sha256="0641f0a075157c8c3552aeb882ce60ff333efa29f6f987347e57fe16a5fed050" -->
##### 6.2.3.5 Footnote/list marker preservation during segment replacement

Before planning replacements, collect:
- every FootnoteAssociation marker interval keyed by (marker_source_id, marker_start, marker_end), where start/end are codepoint offsets in the current TextSegment payload;
- every ListItemPayload.marker_source_ranges interval keyed by source_address_id, where start/end are RAWDICT character indices.

A notation artifact whose consuming source range intersects any of those protected intervals is not composable; retain the artifact as unresolved and preserve the existing text. Do not decide whether the marker is math or footnote/list syntax by deleting either interpretation.

When a notation interval does not overlap a protected marker but splits the same TextSegment:
1. The residual text slices must include the complete protected marker interval in exactly one slice.
2. Preserve the existing marker source ID and exact marker text.
3. Remap FootnoteAssociation.marker_element_id to the new residual TextSegment ID. Convert the old codepoint marker boundaries to RAWDICT character-index boundaries using the old TextSegmentPayload.source_ranges mapping (prefix sums of len(char["c"])); boundaries inside one RAWDICT char are invalid. Then convert those RAWDICT boundaries to codepoint offsets in the new residual payload using the new segment's own prefix sums. Set marker_start/marker_end to those new codepoint offsets and verify payload.text[marker_start:marker_end] equals FootnoteAssociation.marker_text. Never subtract a RAWDICT character index directly from a codepoint offset.
4. Keep association_id, marker_source_id, note_body_element_id, note_body_source_ids, page_number, evidence_source_ids and rule_version unchanged; the relation's source identity has not changed, only its canonical projection target and local slice offsets.
5. For ListItemPayload.marker_source_ranges, retain the exact typed RAWDICT character-index ranges unchanged. A list marker is not a child TextSegment and is never moved into an equation.

If a protected marker interval is split across residual slices, absent from the resulting text, or no longer resolves to one TextSegment, reject the entire affected notation composition plan before mutating B.

<!-- SOURCE_BLOCK_END id="B0085" -->

<a id="src-b0086"></a>
<!-- SOURCE_BLOCK_START id="B0086" sha256="de460fd1b2034e119b8955e15139bf96754eb74f6c6ee39263ab60ef486d72a2" -->
##### 6.2.3.6 Determinism, idempotency and required tests

- Equation IDs are UUID5 values in a fixed notation-composition namespace over (archive_id, page_number, owner_element_id, artifact_id, composition_rule_version). Residual TextSegment IDs are UUID5 values over (source_address_id, source_range_start, source_range_end, composition_rule_version). Never use random UUIDs.
- Re-running the same adapter on an already-composed B must detect an existing Equation whose payload.notation_artifact.artifact_id and source ranges exactly match the selected artifact and return an idempotent no-op for that artifact. If a different artifact overlaps an existing equation's source ranges, return a conflict and do not create duplicate nodes.
- Source text, source ranges, P2 locators, page inventory, A, mapping report, table/list/footnote owners and all unaffected canonical nodes must remain unchanged.
- The final CanonicalDocument must pass its existing complete graph validator, including root reachability, parent/child identity, allowed-child types, equation display rules, footnote associations and reading-order root identity.
- Required tests: inline equation between prose text slices; equation crossing two adjacent provider spans; two disjoint equations in one paragraph; overlapping artifacts rejected atomically; equation in a table cell; equation in a list item while preserving its marker; established footnote marker outside an equation remapped to the correct residual segment and adjusted offsets; footnote marker inside an equation blocks composition; display equation replacing an entire paragraph root; display equation rejected when residual prose remains; exact source-range partition with Unicode/multi-codepoint tokens; malformed/out-of-range source references; cross-owner candidate rejected; geometry-only marker source addresses retained; ambiguous/resource-limited artifacts leave original text unchanged; injected failure on the second replacement leaves caller B byte-equivalent; repeated invocation is idempotent; A and mapping report hashes remain unchanged; B reload preserves EquationPayload.notation_artifact and all source references.
- Multi-codepoint RAWDICT test: one rawdict char record with c="fi" contributes one RAWDICT character index and two payload codepoints. Source range [0,1] must reconstruct "fi"; [0,1] is valid and a split at payload codepoint offset 1 is invalid because it would split one source character. Test the reverse prefix-sum mapping and fail closed when a footnote/list marker boundary is not a rawdict-character boundary.
- Full-span source-range migration tests: TextFlow and TableComposer emit [0,char_count] for every PDF TextSegment; ListReconstruction emits content-only TextSegmentPayload.source_ranges and typed ListItemPayload.marker_source_ranges; no new output relies on metadata.source_text_range or metadata.marker_source_ranges.
- Atomic builder tests: CanonicalDocumentBuilder.for_transaction leaves the input unchanged on exceptions in TextFlow, ListReconstruction, FootnoteReconstruction, TableComposer and notation replacement; successful results preserve page inventory, owner child order, footnote associations and reading order.

This contract deliberately leaves display inference conservative: only complete-owner coverage yields display=True. It does not add a font-size/centering heuristic or claim display classification for mixed-content paragraphs.


<!-- SOURCE_BLOCK_END id="B0086" -->

<a id="src-b0087"></a>
<!-- SOURCE_BLOCK_START id="B0087" sha256="58cc8fe9c51c5c1a09b1aa4d797b9c5399e5cd2f73b78aa0436f6c881119f2fd" -->
##### 6.2.3.5 Fail-closed P2 references and parser exception handling (current-code corrections)

The current implementation has three concrete integrity defects that this design must remove; these are not optional hardening:
- `specialists/notation_reconstruction.py::_source_references` silently `continue`s when a token or additional observation ID is absent from `observations_by_id`. Replace this single function with `_internal_observation_references(...)` and `_external_source_references(...)`. The internal helper emits one `NotationObservationReference` for every token-character and selected geometry/supporting observation. If any requested ID is absent, raise `NotationEvidenceIntegrityError` (defined in the existing `specialists/notation_evidence.py`); never omit it.
- The external helper emits exactly one `reference_kind="text_span"` record for each `NotationSourceRange.source_address_id`, by finding exactly one `SpatialObservation(kind="text_span", source_address_id=...)` and copying its exact P2 locator. It then emits each required geometry-marker/supporting observation once. It does not emit per-character references and does not attach ranges to references. Zero or multiple text-span observations for one source address is an integrity failure.
- `specialists/notation_reconstruction.py::_make_artifact` currently constructs `source_text` from selected `token.text` values. Replace this with the verified `source_ranges` projection: resolve each exact RAWDICT span using the existing `SourceObservationResolver`, concatenate `chars[i]["c"]` for each half-open range, and compare with the captured typed text. Token text is only lexical evidence; it is not a source-preservation representation and can omit whitespace or other un-tokenized characters.
- `specialists/notation_candidates.py::build_notation_candidate_set` currently catches every `Exception` from `parse_notation_tokens` and converts it into an empty `GrammarResult` plus `grammar_failure_code`. Remove this catch and the exception-derived failure code. A valid no-match is a normal `GrammarResult` with no alternatives; a parser budget is a normal result with explicit limit events. Invalid context, broken invariants, programming defects and configuration errors must propagate.
- `specialists/notation_reconstruction.py::reconstruct_notation_jointly` currently catches every `Exception` around geometry-seeded parsing and converts it to an `outcome="unavailable"` request. Remove this catch. A no-match or budget exhaustion is represented by the returned `GrammarResult`; unexpected exceptions propagate to the page adapter, which returns `status="failed"` with the original B unchanged. Do not turn programming failures into evidence absence.
- The only non-fatal unavailable path is an explicitly represented missing/unsupported P2 facet or absent geometry evidence detected before parser invocation; it produces a stable typed reason code and an incomplete/partial result. Do not catch `Exception` or `BaseException` to implement that path.

**Required regression tests:** (1) delete one token observation from the spatial map and assert `NotationEvidenceIntegrityError`; (2) duplicate a text-span observation for one source address and assert external-reference projection fails; (3) monkeypatch `parse_notation_tokens` to raise `RuntimeError` in candidate building and assert it propagates; (4) monkeypatch the geometry-seeded parser to raise `RuntimeError` and assert the page adapter returns failed with original B byte-identical; (5) no-match and each parser budget return explicit normal result statuses, not exceptions; (6) source-range reconstruction preserves spaces, punctuation checks and multi-codepoint RAWDICT `c` values exactly; (7) selected P2 identity keys resolve once with one index verification and no full-PDF access.

<!-- SOURCE_BLOCK_END id="B0087" -->

<a id="src-b0088"></a>
<!-- SOURCE_BLOCK_START id="B0088" sha256="346e1020db150b39a575870b3d8ffeae3f84011b0f699a46686cb71c081c3e42" -->
#### 6.2.4 P3 claim-stage invocation — existing runner, exact hand-off

The P3 claim builder is implemented but the inspected source does not establish a production invocation from the notation reconstruction path:
- `notation_claims.py::NotationClaimStageInput` contains `archive`, `source_index`, `candidate_set`.
- `run_notation_claim_stage` builds one material claim per M2 candidate, a `ClaimEvidenceIndex`, and exact tokenized/unconsumed source accounting.
- `register_notation_claim_stage` registers specialist ID `notation_claims`, version `1.0`, with `execute=run_notation_claim_stage`.
- `SpecialistRunner.run` dispatches directly to the descriptor's `execute`; it does not schedule, catch errors, or create transactions.
- The current `NotationClaimStageResult` checks claim count equals candidate count, but does not expose an explicit candidate-ID→claim-ID bijection for downstream structure provenance.

**Required hand-off:** invoke the existing registered P3 specialist exactly once per `NotationCandidateSet`, after candidate construction and before initial resolution:
```python
claim_result = specialist_runner.run(
    "notation_claims",
    NotationClaimStageInput(
        archive=archive,
        source_index=source_index,
        candidate_set=candidate_set,
    ),
)
resolution = resolve_notation_candidates(
    spatial_map,
    relationship_graph,
    candidate_set,
    policy_context=policy_context,
    claim_stage_result=claim_result,
)
reconstruction = reconstruct_notation_jointly(
    ...,
    claim_stage_result=claim_result,
)
```
The code above describes the existing runner contract and required keyword-only additions; it is not a claim that a production caller currently exists. The thin run_notation_vertical_slice adapter in [§6.2.3](G15-part-02-canonical-composition-and-integration.md#src-b0080) receives this existing runner and performs this call once. The single M2 caller that assembles the candidate set and invokes reconstruction owns this invocation. Do not create a second registry, a second runner, or a new notation pipeline.

**P3 result contract change:** add frozen `CandidateClaimLink(candidate_id, claim_id, terminal_unit_id)` and `candidate_claim_links` to `NotationClaimStageResult`; bump its schema version to `2.0`. In `run_notation_claim_stage`, construct one link per candidate using the exact deterministic claim ID produced for that candidate and its terminal disposition's `terminal_unit_id`. Validate:
- candidate IDs, claim IDs and terminal unit IDs are each unique;
- link count equals candidate count, claim count and terminal-disposition count;
- link claim-ID set equals the claim-set claim-ID set;
- link terminal-unit-ID set equals the terminal-disposition terminal-unit-ID set;
- each link is sorted by candidate ID and the result remains bound to the exact archive/index/candidate-set/page digests.

Pass the immutable result into the resolver and reconstruction detail. Validate archive ID, source-index SHA-256, candidate-set ID and page number on every call. For each direct text component, attach sorted `CandidateClaimCoverage(candidate_id, claim_id, covered_token_ids)` records for every P3 candidate whose token set intersects the component's token set and whose page/owner match; `covered_token_ids` is the exact intersection. The union of covered token IDs must exactly equal the component's direct token IDs; if it does not, record `claim_coverage_incomplete` and keep the hypothesis unresolved. A line-level P3 claim may support several components with different coverage slices; this is provenance only, not semantic ownership. Retain all overlapping contributing claims; do not choose one by score. Geometry-only marker components (fraction bar, radical stroke, accent path) have no text claim and instead carry exact P2 source observation references. A hypothesis with no supporting P3 coverage is unresolved unless every uncovered component is a geometry-only marker (`source_token_id=None`) and its P2 evidence is independently indexed.

**Failure behavior:** a P3 exception, invalid claim/evidence index, missing candidate link or identity mismatch produces a failed/incomplete reconstruction result and no accepted Equation. Do not convert a P3 failure to unsupported or retained_non_notation. The P3 stage is not rerun on each fixed-point pass; the same immutable claim result is reused as provenance while new geometry-seeded parse evidence is accumulated.

**Tests:** register/run via `SpecialistRunner`; assert exactly one execution per candidate set; assert candidate/claim/terminal bijection; tamper archive/index/candidate-set/page IDs; remove a claim link; mismatch terminal unit; simulate stage exception; verify fixed-point resolver retains the same claim result ID across passes and external `NotationArtifact` exposes no claim IDs.

<!-- SOURCE_BLOCK_END id="B0088" -->
