# G12 — joint hypothesis feedback and fixed-point reconstruction

**Disposition:** design-complete for the bounded native-PDF joint-solver contract. This amendment supersedes G12 source block B0019 and continuation blocks B0065–B0068 only where explicitly stated. It does not claim runtime implementation or empirical qualification.

**Reviewed repository:** balajit/learning_platform, branch feat/dev_canonical_model_impl_p4, inspected HEAD 972ad0f29f676950dcc9196bb3c08fb648449d67.

## 1. Executive finding

The repository already has the right components: source-addressed tokens, bounded Earley/SPPF parsing, neutral geometry candidates, a resolver, NotationJointGraph, NotationInterpretation and a reconstruction coordinator. The missing capability is feedback.

Verified current flow:

1. resolve_notation_candidates(spatial_map, relationship_graph, candidate_set) runs once.
2. reconstruct_notation_jointly(..., resolution_result) calls _geometry_seed_specs(..., resolution_result).
3. Geometry-seeded parse requests are parsed and retained as GeometrySeededParseRequest.
4. _make_artifact and _build_joint_graph receive the original resolution_result.
5. Parsed geometry roots are linked to the graph as candidate evidence, but are not passed to the resolver. They cannot create new structure hypotheses, change competing attachment assignments, or seed subsequent requests.

Therefore the existing implementation is a one-pass evidence join, not the bounded joint fixed-point solver required by G12.

## 2. Verified implementation deficiencies

### 2.1 Resolver feedback is absent

notation_reconstruction.py::reconstruct_notation_jointly accepts a fixed NotationResolutionResult; it never calls resolve_notation_candidates. notation_resolver.py::resolve_notation_candidates accepts only spatial map, relationship graph and candidate set. There is no geometry-parse-evidence input.

### 2.2 Only accepted structures are used as structural seeds

_geometry_seed_specs consumes resolution_result.structures plus neutral script candidates, relationship candidates, page-geometry candidates and row hypotheses. structures contains accepted ResolvedNotationStructure objects only. Resolver decisions include ambiguous/unresolved/rejected alternatives, but those do not become typed NotationStructureHypothesis records and are not uniformly available to later enumeration.

### 2.3 Parse output is attached, not interpreted jointly

GeometrySeededParseRequest preserves alternatives and root IDs. _build_joint_graph creates grammar-root nodes and geometry_parse_overlap edges with disposition unknown. That is appropriately conservative, but no role-labelled hypothesis is formed from the parse root and no constraint evaluator can compare it against a competing spatial assignment.

### 2.4 Eager enumeration defeats the intended pre-construction budget

_geometry_seed_specs builds and sorts a complete tuple before the request cap is enforced. The consumer checks the cap before parser invocation, but after all specs have already been allocated. At scale, the request budget does not bound enumeration memory or work. Shared §5.6.6 requires deterministic lazy family enumeration and a frontier digest.

### 2.5 Request identity is incomplete for a fixed-point solver

Current request identity includes geometry candidate, kind, component role, source/token IDs, grammar/parser/reconstruction versions and a boolean allow_single_atom_operands. It does not include parent hypothesis/production, both G11 parse/structure role enums, admission context, policy digest or materializer/role-map version. Distinct parent-role parses can collide semantically if the same geometry candidate and token interval recur under different requests.

### 2.6 Incompleteness and convergence are under-reported

The result retains unprocessed candidate IDs and a boolean resource flag. It does not preserve all source-family cursors not visited after budget exhaustion, a stable frontier digest, resolver pass count and fixed-point status, parse completeness independently of alternative count, or proof that the final resolution consumed every accumulated parse-evidence record.

### 2.7 Model gaps

The current NotationJointGraphNode lacks parent/structure hypothesis IDs, typed structure/parse component roles and policy digest. NotationJointEdgeKind lacks direct ownership, recursive containment, marker, policy, semantic-support, operator-scope and frontier edges. NotationConstraint.kind lacks ownership, operator convention, semantic domain, candidate completeness and family policy. NotationInterpretation lacks support references, policy identity, completeness and unresolved reason codes. These are explicit gaps in source block B0019.

### 2.8 Existing behavior that must be preserved

- Exact archive/index/page/relationship-graph/candidate-set identity checks and global owner scope.
- Geometry candidates remain neutral; geometric overlap cannot independently establish semantic roles.
- Parser/materializer, geometry request, graph node/edge and structure tuple budgets remain separate named limits.
- Resolver decisions retain accepted, rejected, ambiguous, unresolved and unsupported.
- Existing NotationArtifact and EquationPayload remain the canonical consumer boundary. No second graph, authoritative AST, semantic-resolution pipeline or new public payload is introduced.
- LOS/non-LOS evidence remains in NotationRelationshipGraph; G12 does not build another visibility model.

## 3. Binding architecture

Keep the existing coordinator:

PageSpatialMap + NotationRelationshipGraph + NotationCandidateSet → initial resolver hypotheses → reconstruct_notation_jointly agenda → exact geometry-seeded SD-05 parses → role-projected parse hypotheses → resolver feedback → fixed point → existing NotationJointGraph / NotationInterpretation / NotationArtifact.

The resolver is pure: every pass receives the original immutable source inputs plus the complete accumulated parse-evidence tuple and returns a new immutable resolution. It must not mutate the previous result or call the parser/reconstruction coordinator.

No recursive resolver → reconstruction → resolver call chain. The agenda loop belongs only in reconstruct_notation_jointly.

## 4. Internal evidence and hypothesis contracts

### 4.1 NotationGeometryParseEvidence

Define a frozen internal record in specialists/notation_resolver.py with:
- stable evidence_id and request_id;
- geometry_candidate_id and geometry kind;
- exact structure_component_role and mapped G11 parse_component_role;
- G11 admission_context;
- optional parent_hypothesis_id and parent_production_id;
- canonical owner path, archive/index/page identity;
- exact source observation IDs and ordered token IDs;
- complete grammar root IDs, production IDs, family labels, grammar/convention/parser/materializer/role-map versions;
- parse outcome: parsed, no_match, resource_limit_exceeded or unavailable;
- explicit complete flag, parse limit events/reason codes and token coverage status;
- policy digest and stable request/source interval identity;
- role-projected NotationStructureHypothesis IDs.

It is a bounded summary and reference to internal parse alternatives, not an AST, new source identity or second graph. Complete GeometrySeededParseRequest records and parse alternatives remain in reconstruction's internal detail.

A parsed outcome does not imply complete=True: if parser/materializer reports truncation, evidence is incomplete and cannot satisfy a prerequisite requiring complete grammar evidence. A no_match is conclusive only when enumeration and parsing are complete.

### 4.2 NotationStructureHypothesis

Add the new internal immutable type explicitly required by B0019. It represents one feasible source-addressed structural alternative, not an accepted decision. Fields:
- deterministic hypothesis ID;
- hypothesis kind and exact production/grammar root IDs;
- owner path and archive/index/page identity;
- direct component token/observation IDs and typed component-role assignments;
- parent hypothesis/production IDs where nested;
- geometry candidate/edge IDs and parse request/evidence IDs;
- direct child hypothesis IDs and marker evidence IDs;
- hard-constraint results, soft feature references and policy digest;
- status candidate, ambiguous, unresolved or rejected;
- completeness and unresolved reason codes.

Every hypothesis has exact direct ownership. Recursive containment is represented separately and must be acyclic. The same token/observation may appear in competing hypotheses; it cannot be directly owned twice by siblings in one interpretation.

### 4.3 Resolver result extension

Extend NotationResolutionResult with deterministic hypotheses and consumed geometry_parse_evidence_ids. Keep structures as the accepted projection of those hypotheses for resolver-local consumers, not as the authoritative hypothesis inventory. Decisions remain auditable outcomes; they do not substitute for candidate hypotheses.

The resolver signature becomes:

~~~python
def resolve_notation_candidates(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    candidate_set: NotationCandidateSet,
    *,
    geometry_parse_evidence: tuple[NotationGeometryParseEvidence, ...] = (),
    policy_context: EffectiveMathPolicy,
) -> NotationResolutionResult:
    ...
~~~

policy_context is the already-selected shared family policy (default profile mandatory). G12 does not implement a second policy engine or add thresholds. Its stable digest is mandatory and included in all hypothesis/request/decision identities. If effective policy is unavailable, use the explicit unqualified default policy context and mark policy-dependent constraints unknown; never silently invent policy values.

### 4.4 Evidence-to-hypothesis projection

Use G11's exact production admission and RHS role map to project parse roots into role-labelled hypotheses. Do not infer child roles from node kind, family label, text or geometry. Unknown production/role-map identity is a configuration error; incomplete parser output yields incomplete hypotheses.

The resolver validates each incoming evidence record against the same archive/index/page, owner, candidate-set and policy identities. It merges hypotheses by deterministic ID, retaining every distinct source/role/production alternative. Duplicate IDs with different serialized content are a fatal identity collision.

## 5. Joint constraint semantics

### 5.1 Hard constraints

A hypothesis cannot be accepted unless every applicable hard constraint is satisfied:

1. archive/index/page identity;
2. exact canonical owner path and coordinate-space compatibility;
3. exact source token/observation lineage and coverage;
4. G11 production admission and exact RHS role compatibility;
5. direct component ownership and source-leaf disjointness;
6. acyclic direct containment;
7. required marker/source evidence;
8. required parent/child role and operator-scope consistency;
9. complete search/materialization for any uniqueness claim.

A hard constraint with violated rejects that hypothesis. A hard constraint with unknown leaves it unresolved; unknown is never treated as false or satisfied.

### 5.2 Soft evidence

Soft evidence may rank feasible alternatives but cannot create missing source evidence or override a violated hard constraint:
- geometry measurements and uncertainty;
- local family/font/style prior;
- qualified semantic-domain context;
- operator and notation conventions where convention is a qualified soft prior.

The shared family-policy contract governs all empirical thresholds. No new G12 absolute distance, overlap or score cutoff is approved. Store raw measurements, units, uncertainty, policy ID and adjudication references; do not collapse them into an opaque score without traceable features.

### 5.3 Semantic context

Semantic context may distinguish two already source-supported spatial/grammar hypotheses when a qualified rule applies. It cannot create a glyph, token, observation or marker; assign a role absent from the G11 RHS map; bridge owner/page/coordinate boundaries; repair missing or incomplete source coverage; turn unknown geometry into satisfied geometry; or choose a candidate solely because its formula is more familiar.

### 5.4 Projection and abstention

Evaluate all feasible complete interpretations. If every feasible interpretation yields the same requested projection, that projection may be emitted with residual ambiguity and supporting hypothesis IDs. If feasible interpretations disagree on the projection, abstain from that projection and retain the alternatives. If the frontier is incomplete, no uniqueness claim is allowed—even if only one alternative has been observed.

Keep syntax status, semantic-domain status and geometry/ownership status separate. NotationExpressionNode is a derived view of a selected interpretation, never an independent authority.

## 6. Deterministic bounded fixed-point agenda

### 6.1 Seed set

Seed the agenda from:
- all eligible initial NotationStructureHypothesis records, including candidate and ambiguous hypotheses;
- neutral script attachment/base candidates;
- existing relationship/page-geometry candidates;
- row hypotheses;
- existing accepted structures as hypotheses, not as the only structural seeds.

Do not seed from hypotheses already rejected by a hard scope/ownership constraint or unsupported candidates that cannot request a G11 role. Unresolved hypotheses may seed a bounded request if exact parent role and source interval are known; their unresolved status remains.

### 6.2 Request identity and stable ordering

A request ID commits to geometry_candidate_id, geometry_kind, structure_component_role, parse_component_role, admission_context, parent_hypothesis_id, parent_production_id, owner path, archive/index/page, exact source observation IDs, ordered token IDs, grammar/convention/parser/materializer/role-map versions and policy digest.

The stable agenda key is:

~~~python
(
    owner_key,
    geometry_kind,
    structure_component_role,
    parse_component_role,
    parent_hypothesis_id or "",
    parent_production_id or "",
    source_observation_ids,
    token_ids,
    geometry_candidate_id,
)
~~~

No Python object identity, dictionary/set iteration order, unstable parser-local forest ID or request discovery timing enters a stable identity. Parser-local root IDs are wrapped in a request-scoped stable digest as the current geometry-root projection already does.

### 6.3 Agenda algorithm

1. Validate all page, graph, candidate, resolution and policy identities exactly once at entry.
2. Initialize hypothesis/evidence sets from the initial resolution. Preserve all initial alternatives.
3. Lazily enumerate source-family specs in prescribed priority order. Do not materialize/sort the complete cross-family spec set before checking request budget.
4. Before constructing request identity or invoking parser, check the 128-request budget and 64-token/request budget. Oversize requests are recorded with token/source IDs; budget exhaustion records every unvisited family cursor in a deterministic frontier digest.
5. Deduplicate by full request ID. Merge provenance only when exact owner, interval, parent role and parse role are identical.
6. Invoke existing bounded SD-05 parser once for the request. Pass exact G11 admission context and parent role; remove the G11-deprecated allow_single_atom_operands boolean from this call when G11 implementation lands.
7. Preserve all parse alternatives and explicit parser/materializer limit events. Create NotationGeometryParseEvidence; complete no-match, partial, limited and unavailable remain distinct.
8. Project every complete or partial grammar root through G11 role maps into new NotationStructureHypothesis records. Do not promote partial roots to accepted interpretations.
9. Call the pure resolver with the full accumulated parse-evidence tuple. It recomputes hard constraints, qualified soft adjudication, decisions and accepted projection without mutating prior results.
10. Add newly discovered hypotheses and derive further specs only from SPPF nested roles and typed geometry-role edges. Do not recursively reparse arbitrary overlapping token subsets.
11. Continue until a pass adds no new hypothesis IDs and no new request IDs. That is the fixed point. If a new request appears without a new hypothesis, it is still productive and must be processed.
12. Stop at a declared request/parser/materializer/graph/tuple budget. Retain frontier and mark final result incomplete.
13. Build final existing NotationJointGraph, interpretations and artifacts from final resolution plus all requests/evidence. Freeze final result before projecting external artifact.

With at most 128 unique requests, there can be at most 128 productive request additions/passes plus one final no-change pass: 129 resolver passes maximum. Do not add an unrelated arbitrary iteration cap. A resolver pass with no new evidence/hypotheses is not repeated.

### 6.4 Lazy family enumeration

Refactor _geometry_seed_specs from tuple[dict, ...] to an iterator. Keep §5.6.6 family priority and stable tie-breakers. Each family may yield its own deterministic ordered stream, but do not construct the union of all families before the cap. Preserve a cursor per family; frontier digest commits to all unvisited cursors, source-family IDs and request policy/version identities.

### 6.5 Shared budgets

Retain and report independently:
- 128 geometry-seeded parse requests;
- 64 tokens per request;
- parser chart/SPPF/materializer limits from G11;
- 4,096 joint graph nodes;
- 16,384 joint graph edges;
- 100,000 shared role-labelled structure tuple attempts from §5.6.7.

Charge a structure tuple attempt before constructing the tuple. No family receives a private budget that bypasses the shared page budget. Cache hits do not charge new parse or tuple work. A cap reached while unexplored alternatives remain makes the result incomplete.

## 7. Existing model extensions

Make only additive field/enum extensions to the existing graph and interpretation models identified in B0019.

### 7.1 NotationJointGraphNode

Add optional structure_hypothesis_id, parent_hypothesis_id, typed structure_component_role, typed parse_component_role and policy_digest. Retain existing kind, owner, source, evidence, request and grammar-root fields. Validate all referenced hypothesis/request IDs and exact owner/source scope.

### 7.2 NotationJointEdgeKind

Add exactly:
- direct_component_role;
- recursive_containment;
- marker_attachment;
- policy_adjudication;
- semantic_support;
- operator_scope;
- enumeration_frontier.

Do not add aliases structure_containment or role_assignment. Edge disposition remains satisfied/unknown/violated; evidence IDs are exact source, hypothesis, policy or frontier references. Direct component-role edges encode direct ownership; recursive-containment edges encode transitive ancestry and must be acyclic. A shared token across competing alternatives is represented by separate edges in separate hypothesis branches, not duplicate direct ownership in one interpretation.

### 7.3 NotationConstraint.kind

Add structure_ownership, operator_convention, semantic_domain, candidate_completeness and family_policy. Keep unknown distinct from violated. Every constraint has stable identity, exact evidence IDs and a reason. No constraint may be satisfied by a family label alone.

### 7.4 NotationInterpretation

Add supporting_hypothesis_ids, supporting_joint_node_ids, policy_digest, complete and unresolved_reason_codes. Its identity includes all fields. If complete is false, status cannot imply unique acceptance. Residual ambiguity is preserved even when a common projection is safe. Keep existing domain, root/node, source-reference, grammar-production, constraint and diagnostic fields.

### 7.5 Internal reconstruction report

Extend JointNotationReconstructionResult (internal pipeline result, not public artifact) with ordered resolver pass count, fixed-point reached flag, accumulated parse-evidence IDs, hypothesis IDs by pass, per-budget counters and limit events, unprocessed family cursors and frontier digest, and aggregate completeness.

Completeness is monotone downward: once any prerequisite frontier is incomplete, downstream passes may add useful evidence but cannot reset aggregate completeness to true.

## 8. Worked examples

### 8.1 Nested script: x^(i_j)

Preserve three source-backed hypotheses:

| Hypothesis | Direct ownership | Interpretation |
|---|---|---|
| H-A | x owns i as raised; i owns j as lowered | Nested scripts |
| H-B | x owns grouped i_j as one raised subtree | Grouped superscript |
| H-C | No complete grouping/attachment role established | Unresolved grouping |

The transitive token leaf set may overlap between H-A and H-B because they are competing readings. Within H-A, x and i have distinct direct child ownership; within H-B, x owns one grouped subtree. Do not flatten all three into one structure or let the same token be directly owned twice at one level.

### 8.2 Semantic context may rank but not invent

Suppose source tokens are f, (, x, ). The parser/grammar may preserve function application and juxtaposition/multiplication alternatives where the exact grammar permits both. A qualified local convention may prefer function application, but it cannot erase a grammar-feasible alternative unless the convention is an explicitly qualified hard rule. If the source lacks a closing delimiter, semantic familiarity cannot synthesize it.

### 8.3 Common projection with residual ambiguity

Suppose two complete feasible readings differ only in whether a subscript belongs to the preceding identifier or to a grouped child, but both produce the same plain-text source projection xij. The source projection may be emitted with residual ambiguity and both supporting hypothesis IDs. A semantic tree projection that differs between readings must be withheld.

### 8.4 Budget exhaustion

With request budget 128, requests 1–128 are processed. The next source family still has 9 candidates. Record its cursor and all later family cursors in the frontier digest; set fixed_point_reached=False, complete=False, and prohibit unique acceptance. Do not report 128 requests as complete merely because all constructed requests finished.

### 8.5 Resolver pass bound

If each productive pass adds at least one previously unseen request ID, at most 128 productive additions occur. One final no-change pass establishes convergence: at most 129 resolver calls. If a pass adds a new hypothesis but no request, the next pass may still add a request; convergence requires neither new hypotheses nor new requests.

## 9. Repository-aligned implementation sketch

~~~python
def reconstruct_notation_jointly(..., policy_context: EffectiveMathPolicy):
    validate_page_graph_candidate_resolution_and_policy_identities(...)
    evidence_by_id = {}
    resolution = initial_resolution
    hypotheses = {h.hypothesis_id: h for h in resolution.hypotheses}
    request_ids = set()
    agenda = lazy_geometry_specs(
        spatial_map, relationship_graph, candidate_set, resolution
    )
    report = JointSolverReport()

    while True:
        new_request_ids = set()
        for spec in agenda.next_specs():
            if report.request_count >= MAX_GEOMETRY_SEEDED_PARSE_REQUESTS:
                report.mark_frontier(agenda.remaining_family_cursors())
                break
            if len(spec.token_ids) > MAX_GEOMETRY_SEEDED_PARSE_TOKENS:
                report.record_oversize(spec)
                continue

            request = build_request_after_budget_check(
                spec,
                grammar_version=GRAMMAR_VERSION,
                parser_version=PARSER_VERSION,
                admission_context=spec.admission_context,
                parent_hypothesis_id=spec.parent_hypothesis_id,
                parent_production_id=spec.parent_production_id,
                policy_digest=policy_context.digest,
            )
            if request.request_id in request_ids:
                continue
            request_ids.add(request.request_id)
            parsed = parse_exact_component(request)
            evidence = project_parse_evidence_and_hypotheses(
                request, parsed, role_registry=SD05_RHS_ROLE_MAP
            )
            evidence_by_id[evidence.evidence_id] = evidence
            new_request_ids.add(request.request_id)

        updated = resolve_notation_candidates(
            spatial_map, relationship_graph, candidate_set,
            geometry_parse_evidence=tuple(
                evidence_by_id[key] for key in sorted(evidence_by_id)
            ),
            policy_context=policy_context,
        )
        new_hypotheses = {
            h.hypothesis_id: h for h in updated.hypotheses
            if h.hypothesis_id not in hypotheses
        }
        hypotheses.update(new_hypotheses)
        report.record_pass(updated, new_hypotheses, new_request_ids)
        resolution = updated

        if not new_hypotheses and not new_request_ids:
            report.fixed_point_reached = True
            break
        if report.any_budget_exhausted:
            report.mark_incomplete()
            break
        agenda = lazy_geometry_specs(
            spatial_map, relationship_graph, candidate_set, resolution,
            newly_added_hypotheses=tuple(new_hypotheses.values()),
            already_requested=request_ids,
        )

    return freeze_joint_result_and_project_existing_artifacts(
        final_resolution=resolution,
        all_parse_evidence=tuple(evidence_by_id.values()),
        report=report,
    )
~~~

Production code must ensure agenda streams are resumed, not restarted from their beginning; each family cursor and dedup set is stable. The sketch is not permission to create a second graph, semantic engine or public artifact.

## 10. Explicit supersession and remaining gates

This amendment supersedes B0019 and B0065–B0068 only for:
- fixed-point feedback inside the existing reconstruction coordinator;
- internal parse-evidence and structure-hypothesis contracts;
- inclusion of all eligible candidate/ambiguous hypotheses in agenda seeding;
- exact parent/role/policy/version request identity;
- lazy family enumeration and stable frontier reporting;
- hard/soft/unknown constraint semantics and common-projection abstention;
- specified additive fields/edge/constraint kinds on existing graph and interpretation models;
- final completeness and uniqueness behavior.

Unchanged source contracts remain authoritative, especially §5.6.6–§5.6.9, G03–G11, family-policy §§5.1–5.3, G15 composition and G16 qualification.

**Dependencies:** G03 writing-frame/coordinate geometry; G05 owner attribution and local-blocker propagation; G06 ScriptOperand/role implementation; G08 direct ownership and acyclicity; G09/G10 marker hypotheses; G11 exact production admission/RHS role maps/materializer; shared family-policy contract; G15 canonical composition; G16 independent held-out qualification.

**Final disposition:** G12 design is implementation-ready within the existing architecture. Runtime fixed-point behavior, empirical operating points and production readiness remain unverified. No application source or test files were changed by this design deliverable.
