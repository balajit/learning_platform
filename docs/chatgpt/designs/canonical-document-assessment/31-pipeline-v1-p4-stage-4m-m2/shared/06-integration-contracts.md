<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# Integration contracts and boundaries

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

<a id="src-b0070"></a>
<!-- SOURCE_BLOCK_START id="B0070" sha256="f4c6d33767e5d5ba69e124bf07f3e3ea1ed2158a73c1ba759579db94350558f7" -->
## 6. Updated architecture — existing components, native PDF only

This is a component dependency view, not a verified runtime call sequence. All named functions/classes in the diagram are existing repository symbols; the final specialist integration edge requires verification and completion ([G15](../gaps/G15-canonical-composition-and-orchestration.md#src-b0022)).

```mermaid
flowchart TD
 P1["PyMuPDFPageCaptureWorker"] --> P2["build_page_spatial_map / PageSpatialMap"]
 P2 --> G["build_notation_relationship_graph / NotationRelationshipGraph"]
 G --> P["build_notation_policy_context / NotationPolicyContext (proposed pure helper)"]
 G --> C["build_notation_candidate_set / NotationCandidateSet"]
 C --> E["BoundedEarleyParser"]
 G --> R["resolve_notation_candidates / NotationResolutionResult"]
 C --> R
 P --> R
 E --> J["reconstruct_notation_jointly"]
 R -->|"all structural hypotheses, not only accepted structures"| J
 J --> A["equation_payload_from_notation_artifact / EquationPayload"]
 A -. G15 integration .-> D["CanonicalDocumentBuilder"]
```

| Existing module | Existing contract to extend | Work |
|---|---|---|
| capture/pymupdf/page_capture.py | PyMuPDFPageCaptureWorker | [G01](../gaps/G01-reuse-existing-native-capture-evidence.md#src-b0007): enrich capture only where needed |
| specialists/notation_evidence.py | build_page_spatial_map, SpatialObservation, PageSpatialMap | [G02](../gaps/G02-evidence-correlation-and-lexical-fidelity.md#src-b0008): evidence correlation and lexical fidelity |
| specialists/notation_relationships.py | build_notation_relationship_graph, ScriptPositionEvidence, NotationRelationshipCandidate, NotationScopeQualification | [G03](../gaps/G03-rotation-aware-pair-geometry-local-scale-and-uncertainty.md#src-b0010)–[G07](../gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md#src-b0014): pair geometry, scope and rule hypotheses |
| specialists/notation_resolver.py | resolve_notation_candidates, _neutral_script_attachment_candidates, _script_decisions, _fraction_decisions, _resolve_fraction_component_exclusivity, ResolvedNotationStructure | [G06](../gaps/G06-script-candidate-completeness-and-evidence-only-geometry.md#src-b0013)–[G10](../gaps/G10-radical-scope-and-marker-evidence.md#src-b0017): attachment, ownership, nested structures |
| specialists/notation_candidates.py | build_notation_candidate_set, NotationCandidateSet, NotationLexicalAlternative | [G02](../gaps/G02-evidence-correlation-and-lexical-fidelity.md#src-b0008)/[G11](../gaps/G11-structural-and-domain-coverage.md#src-b0018): preserve alternatives |
| specialists/notation_grammar.py | existing grammar productions | [G11](../gaps/G11-structural-and-domain-coverage.md#src-b0018): extend coverage |
| specialists/notation_earley.py | BoundedEarleyParser | retain; change only for demonstrated defects |
| specialists/notation_reconstruction.py | reconstruct_notation_jointly, _build_geometry_parse_roots, _build_joint_graph, JointNotationReconstructionResult, equation_payload_from_notation_artifact | [G11](../gaps/G11-structural-and-domain-coverage.md#src-b0018)–[G12](../gaps/G12-joint-ambiguity-resolution-and-existing-graph.md#src-b0019)/[G15](../gaps/G15-canonical-composition-and-orchestration.md#src-b0022): joint constraints and existing payload adapter |
| specialists/registry.py | SpecialistRegistry, SpecialistRunner | [G15](../gaps/G15-canonical-composition-and-orchestration.md#src-b0022): verify and complete existing specialist integration |
| models/v1/notation.py | existing notation artifact and interpretation contracts | extend only when existing fields cannot represent required evidence |
| existing tests, source oracle and CI | existing qualification infrastructure | [G16](../gaps/G16-qualification-infrastructure.md#src-b0023): baseline and regression qualification |

No new pipeline, source index, region processing stage, evidence fusion stage, parser, authoritative tree or composition framework is approved. [G04](../gaps/G04-optional-font-metrics-are-unavailable-evidence.md#src-b0011) optional metrics are helper evidence within existing components, not a new stage. [G05](../gaps/G05-region-admission-and-scope-in-the-existing-page-graph.md#src-b0012) scope belongs in existing relationship graph and layout contracts. [G07](../gaps/G07-reuse-drawing-observations-and-neutral-geometry-candidates.md#src-b0014) rule evidence belongs in existing graph/resolver. [G13](../gaps/G13-recognizer-admission-excluded.md#src-b0020)–[G14](../gaps/G14-multimodal-fusion-excluded.md#src-b0021) are excluded. The policy helper and contracts in sections 5.1–5.3 are the selected design proposal; other proposed symbols elsewhere in this document are illustrative, not approved additions: first demonstrate an existing contract cannot be extended safely, then document the concrete defect, alternatives, and minimal change. Verify actual callers and signatures before implementation; do not infer orchestration from the diagram. Preserve existing source identity and ambiguity contracts.

<!-- SOURCE_BLOCK_END id="B0070" -->

<a id="src-b0071"></a>
<!-- SOURCE_BLOCK_START id="B0071" sha256="24b513a218842eac96daabbea001d4a5dfc27e38a86ce986f353ee2e97de9f23" -->
### 6.1 Normative data contracts and integration boundaries

| Existing producer | Required output and consumer contract |
|---|---|
| PyMuPDFPageCaptureWorker / build_page_spatial_map | Preserve original observation identities; attach optional capture and correspondence evidence. |
| Proposed pure notation_policy.py helper | Build one immutable `NotationPolicyContext` from the existing `PageSpatialMap`, policy-independent `NotationRelationshipGraph`, and digest-verified `NotationPolicyManifest`; resolve candidate-specific `EffectiveMathPolicy` values for the existing resolver. No independent stage, second source index, graph mutation or runtime threshold fitting. |
| build_notation_relationship_graph | Carry only source-neutral measurements, scope and pair/rule evidence. Preserve unknown features; do not embed policy or calibration state. |
| build_notation_candidate_set / existing grammar | Preserve lexical alternatives and packed roots; geometry seeds may span provider lines within qualified scope. |
| resolve_notation_candidates | Consume the exact page `NotationPolicyContext` and P3 claim result; emit role-labelled structural hypotheses including unresolved alternatives and candidate-specific adjudication records. Direct ownership constraints are interpretation-local, not global token exclusion. |
| reconstruct_notation_jointly | Consume all hypotheses and packed roots; evaluate identity, scope, ownership, acyclicity and grammar compatibility; preserve residual ambiguity and incomplete search. |
| equation_payload_from_notation_artifact | Derive payload from supported interpretation projections; persist policy digest and adjudication references in existing notation artifact. |
| SpecialistRegistry / SpecialistRunner / CanonicalDocumentBuilder | Verify actual caller and composition contracts before modifying integration; no parallel orchestration. |

The diagram remains a dependency view, not a verified call sequence. Policy is an in-process helper invoked by the graph builder, not an orchestrated stage. Downstream consumers validate the same policy digest; do not recalibrate independently. [G15](../gaps/G15-canonical-composition-and-orchestration.md#src-b0022) caller verification and production-level grammar review remain open implementation-readiness blockers.

<!-- SOURCE_BLOCK_END id="B0071" -->

<a id="src-b0072"></a>
<!-- SOURCE_BLOCK_START id="B0072" sha256="3f9e05468657ad9477f0307be363d777e6e3759bd1648628b3885ce927a416b7" -->
### 6.2 Verified execution substrate and composition safety contract

Branch inspection: registry.py, builder.py, notation_claims.py and specialists/__init__.py (2026-12-19). This verifies callable boundaries, not a production entry-point trace. Branch tree discovery (GitHub Git tree recursive response, truncated=false) corrects the earlier assumed path: mapper is a package, not mapper.py. See 6.2.1 for verified mapper and existing integrated specialist boundaries. Application-level invocation remains to be traced.

- SpecialistRunner.run(specialist_id, inputs) delegates directly to descriptor.execute(inputs); it does not construct dependencies, schedule stages, catch exceptions or commit mutations. Missing execution raises NotImplementedError. SpecialistRegistry.register rejects duplicate IDs. SpecialistProbe.probe_page permits overlapping applicability; probe results cannot grant exclusive ownership.
- register_notation_claim_stage registers notation_claims version 1.0 with run_notation_claim_stage. NotationClaimStageInput is frozen and contains archive, source_index, candidate_set. The stage rejects wrong input types, constructs claims/evidence and checks one claim per candidate. NotationClaimStageResult checks archive/index identity, unique claims and terminal units, equal claim/terminal counts, unique and disjoint tokenized/unconsumed observations whose union equals the source-text inventory, terminal membership and facet coverage digest. Preserve all these checks; additionally test candidate-to-terminal bijection rather than relying on counts alone.
- CanonicalDocumentBuilder.add_root and add_child mutate the document and maintain root/child references; mark_source_consumed requires a unique page inventory and unique source ID. validate revalidates the complete model and replaces the builder's document with an independent validated instance. None of these methods is a transaction or a semantic resolver.

Proposed integration safety rules (binding for [G15](../gaps/G15-canonical-composition-and-orchestration.md#src-b0022)): prepare all page reconstruction results against one unchanged working-document snapshot; validate archive/index/page/owner identities and policy digest before mutation. Build a composition plan without modifying the input. Apply it to a deep copy using the existing builder, validate, and return the validated copy only on success. Never mark a source consumed merely because it appears in a competing hypothesis or P3 claim. An unresolved interpretation must not silently replace existing text. Repeated application must either return the identical validated result or reject an already-applied plan before mutation; never append duplicate roots. The exact element insertion/replacement API remains gated on inspection of the actual document payload and composition callers; do not invent a second canonical document owner.

Adversarial acceptance cases: duplicate specialist registration; missing execute; wrong stage input; archive/index mismatch; equal claim counts with mismatched terminal identities; overlapping probe proposals; a composition plan whose second mutation fails after its first succeeds (original document byte-equivalent); duplicate application; missing source inventory; unresolved equation retaining original text. These are proposed tests, not executed results.


<!-- SOURCE_BLOCK_END id="B0072" -->
