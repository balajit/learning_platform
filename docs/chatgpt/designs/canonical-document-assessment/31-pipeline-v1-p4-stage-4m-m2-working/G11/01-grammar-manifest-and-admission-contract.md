# G11 — grammar manifest, role mapping and production admission

**Disposition:** authoritative bounded SD-05 grammar/admission contract; the G11 implementation and scoped test population are verified, with unrelated/dependent workstreams still deferred. This amendment supersedes source blocks B0089–B0091 and B0094–B0111 only where explicitly stated below.

**Reviewed repository:** \`balajit/learning_platform\`, branch \`feat/dev_canonical_model_impl_p4\`, inspected HEAD \`a359a87202478f9d22c6b9202718beffc1176734\`.

## 1. Engineering findings

The current parser is a bounded, source-agnostic Earley parser with an SPPF. The architecture is appropriate; the defects are in production inventory/admission, structural role projection, and materialization completeness—not in the choice of parsing algorithm.

### Pre-G11 review baseline (historical)

1. \`notation_grammar.py\` declares \`GRAMMAR_VERSION="sd05-compositional-1.18"\`, \`CONVENTION_PROFILE_VERSION="sd05-conventions-1.13"\`, and \`PARSER_VERSION="bounded-earley-sppf-1.6"\`.
2. The pinned 1.18 source inventory contains 150 unique \`GrammarProduction\` declarations. The decomposed G11 manifest reconciles IDs, LHS, ordered RHS, node kind/family, profile and source attributes. The proposed 1.19 target manifest contains 171 entries: 150 − 3 replaced script-attachment productions + 8 recursive array/system productions + 16 script operand/list productions. The indexed-radical RHS and chemistry atom-count RHS also change in place.
3. The current materializer uses \`_SD05_STRUCTURAL_PRODUCTION_PREFIXES\` and a separate \`_EARLEY_TRANSPARENT_PRODUCTIONS\` set. Root admission is therefore based on any matching descendant production prefix, not the exact root production's intended disposition or caller context.
4. \`allow_single_atom_operands\` is a boolean parser/materializer input. It cannot distinguish document roots, geometry-seeded components, or a lexical operand requested by an exact parent role.
5. \`GrammarResult\` reports a single primary limit name/value and does not preserve every simultaneous truncation cause. \`MaterializationDiagnostics\` lacks depth-sensitive expansion, cycle, invalid-reference, and frontier diagnostics.
6. The materializer memo is keyed only by \`node_id\`; it checks the global work-limit flag before cache lookup, and it returns empty tuples for depth overflow, active cycles, and missing forest references. These cases are not equivalent to grammatical absence.
7. The target role-map design is already specified in G11 part 4, but runtime source has no complete immutable \`SD05ProductionAdmission\` registry or exact per-RHS child/token/marker maps.
8. \`notation_earley.py\`'s Earley chart/SPPF algorithm and resource limits are independently bounded. No algorithm change is needed to add a source manifest or semantic admission registry.

### Actual deficiencies

- No authoritative, executable 171-production manifest and no startup parity check against \`SD05_GRAMMAR_PRODUCTIONS\`.
- No exact registry disposition for every production (root, component, wrapper, lexical-only, conditional root/component).
- No deterministic RHS position mapping for child hypotheses, consuming token roles, and non-consuming marker roles.
- No exact parent-requested admission context; component and lexical productions can leak through broad prefix checks.
- No named prerequisite evaluation with tri-state \`satisfied/violated/unknown\`; missing evidence can be confused with negative evidence.
- No production-order-independent, diagnosable admission behavior.
- Materialization incompleteness is collapsed into empty alternatives and a coarse limit flag; depth-sensitive memoization can reuse results under the wrong depth and global budget exhaustion can suppress a valid completed cache hit.
- No atomic version/provenance identity for grammar, conventions, parser and materializer semantics.

### Runtime implementation snapshot — 2026-12-20

The working tree declares the active 174-entry target (171 immutable baseline rows plus the three authorized prime productions), conventions 1.14, Earley parser 1.6, materializer 2.0, admission registry 1.1, and RHS role registry 1.2. The independent static manifest and runtime parity tests are present. Public parsing requires an explicit admission context; the compatibility operand boolean and prefix-based root admission have been removed. Materialization records complete-only depth-keyed cache entries, frontier/cycle/reference incompleteness, and ordered Earley/materialization/public-projection limit events; derivation combinations are charged once and an over-cap frontier probe is reported separately. Parse/candidate identities and serialized alternatives carry all active version identities and exact RHS children/positions.

Owner-authorized RHS-role amendment (2026-12-20): `argument_separator` is the explicit marker role for the `@comma` terminal in the exact pair and n-ary function argument-list productions. The pair production has two ordered `function_argument` children and one separator; each n-ary append production has one prior argument-list child, one separator, and one appended argument child. The single-argument production has no separator. The resolver admits only these exact production IDs and role tuples, preserves comma source-token and claim ownership as a direct marker reference, and rejects malformed or unsupported list structures rather than flattening them. This is a role-map contract change only: grammar version, manifest version, production tuples, admission registry, and the immutable 171-row baseline remain unchanged; candidate identity includes RHS role-map version 1.2.

The reconciled materializer also evaluates conditional prerequisites for nested occurrences of the same production independently, using parse-node identity rather than suppressing descendants by production ID. `test_nested_conditional_formula_productions_evaluate_each_occurrence` verifies that each nested formula occurrence retains its own source-token scope.

The G08 bridge is not architecturally limited to script roots. Under the owner-authorized G11 extension, it dispatches only the exact prime-postfix, after-prime-script and prime-qualified-function production IDs, verifies each complete RHS role map before projecting, and retains source-token and prime-marker provenance through ownership validation. Repeated source observations for one marker token remain distinct, ordered evidence with source-observation-local codepoint ranges and count as one owner; repeated prime tokens and combined Unicode glyph multiplicity remain distinguishable. The existing postfix-script root path and its exact parent/RHS admission are preserved. At the prior prime-only G11 qualification, resolver identity was 1.18, candidate identity was 1.17, and the structure-kind schema registry was version 3; current resolver identity is 1.20, candidate identity remains 1.17, and the structure-kind schema registry is version 5. ASCII apostrophes receive a prime alternative only with explicit mathematical evidence; a standalone unit alternative does not turn quoted prose into prime notation. No generic postfix fallback was introduced, and prime syntax does not infer derivative semantics. Resolver-built hypothesis identities are hashed from the normalized model projection. Geometry-seeded parsing resolves the exact valid grammar-root hypothesis, production, role and RHS index before invoking the parser. A geometry-only fraction or a raised ordinary numeral that has no exact grammar-root parent remains an explicit unavailable request; geometry cannot self-authorize document-root or operand parsing. M1-B, PHY-01, G09/G10, G12, G15 and G16 remain deferred. All 278 tests in the notation test population passed when run in resource-bounded groups (135 + 25 + 116, with the two RSS-limited relationship cases passing on isolated rerun). The original monolithic command had 228 passed and 48 capture-RSS failures, not assertion failures; the configured 4 GB limit and test assertions were not weakened. Ruff, compileall and diff checks pass. Strict mypy still reports 12 errors in pre-existing candidate/resolver typing regions, and Ruff format check reports 13 touched files would be reformatted; broad formatter churn was not applied. This is scoped G11 verification, not production readiness or qualification of deferred workstreams.

### Corrective projection update — 2026-12-20

This update supersedes the resolver and structure-kind schema version values in the preceding implementation snapshot: the resolver rule is now 1.21 and the structure-kind schema registry is `notation-structure-kinds-v6`. The grammar version, conventions, parser/materializer versions, 174-entry manifest, admission registry, RHS-role map, and immutable 171-row baseline remain unchanged. Composite prime-base projection now follows registered transparent-wrapper and lexical-leaf dispositions, uses exact RHS roles for supported structural operands (including numeric leaves, implicit/explicit multiplication, right division, powers, unary expressions, and postfix script attachments), and retains the complete dependency closure. Unsupported registered structural subtrees yield source-scoped unresolved decisions instead of being silently omitted. The registered single-letter-product-after-division alternative remains explicit unresolved output: its adjacent-identifier split has no approved distinct-token ownership contract yet; reconsider when the grammar/token contract defines source and claim ownership for that split. Root projection stages dependencies and publishes the closure only after the parent hypothesis is constructed successfully.

## 2. Binding architecture and scope

Keep the existing flow:

\`source-addressed tokens → lexical lattice → bounded Earley chart/SPPF → depth-safe AST projection → exact production admission → role-mapped structure hypotheses\`.

G11 defines the contract between the SPPF and the shared structure-hypothesis layer. It does not create another parser, semantic graph, tokenization path, or recognizer.

### Version decisions

| Component | Target | Reason |
|---|---|---|
| \`GRAMMAR_VERSION\` | \`sd05-compositional-1.20\` | 1.19 production/admission contract plus the owner-authorized prime-postfix family |
| \`CONVENTION_PROFILE_VERSION\` | \`sd05-conventions-1.14\` | Preserve committed unit-lexical admission behavior; G11 does not modify that convention |
| \`PARSER_VERSION\` | \`bounded-earley-sppf-1.6\` | Earley chart/SPPF algorithm remains unchanged |
| \`MATERIALIZER_VERSION\` | \`sd05-materializer-2.0\` | Depth-aware expansion, exact admission, diagnostics and role mapping |
| target production manifest | \`sd05-production-manifest-1.20\` | Immutable 171-row baseline plus three active prime-family declarations |
| admission registry | \`sd05-production-admission-1.1\` | Explicit dispositions, prime candidate conditions, roles and context allow-lists |
| RHS role registry | \`sd05-rhs-role-map-1.2\` | Exact child/token/marker positions including prime ownership and typed function-argument separators |

Owner version reconciliation (2026-12-20): preserve \`sd05-conventions-1.14\`, introduced by commit \`a1f61930\` for unit-lexical admission. The earlier 1.13 target was stale relative to committed behavior; do not downgrade the version or add aliases/fallbacks. The owner also authorized a prime-postfix extension: bump grammar/manifest to 1.20, admission/RHS registries to 1.1, and retain parser 1.6/materializer 2.0. The later comma-role amendment supersedes only the RHS role registry target, now 1.2; it does not change grammar or manifest rows. Include all resolved identities in \`GrammarResult\`, parse/candidate identity, diagnostics, enumeration reports and producer-version provenance. No compatibility adapter or dual-version fallback.

## 3. Production manifest and registry

### 3.1 The active 174-entry target manifest is normative

Use the complete 171-row set in immutable baseline artifact [G11 part 2 — target grammar manifest](../../31-pipeline-v1-p4-stage-4m-m2/gaps/G11-part-02-target-grammar-manifest.md), plus the three owner-authorized prime rows in §11 below. The active 174-entry manifest records all production IDs, LHS, ordered RHS, node kind/family, profile, attributes, structure kind, component-list kind, completeness and disposition; immutable baseline files remain unchanged.

The arithmetic is a consistency check, not the source of truth:

\[
150 - 3 + 8 + 16 = 171; 171 + 3 prime-family productions = 174.
\]

The three removed script-attachment productions are replaced by the role-labelled script/list forms; the eight recursive productions add bounded array/system tails; the sixteen script operand/list productions add Unicode, superscript/subscript, braced forms, recursive lists and pre/post/both attachment variants. The existing indexed-radical and chemistry atom-count productions retain their IDs but change RHS as specified in the target manifest.

The manifest validator MUST compare every declaration field:
- unique production ID;
- exact LHS;
- exact ordered RHS tuple;
- exact node kind and family;
- exact profile ID;
- exact source attributes;
- exact declared aliases/prerequisites;
- target structure kind, list kind, completeness and admission disposition.

Do not compare only IDs/counts. A reordered RHS is a semantic change even if the ID set is unchanged.

### 3.2 Admission disposition

Every target production has exactly one of:

- \`STRUCTURAL_ROOT\`: may be a complete syntax candidate in document-root context; it is not accepted mathematical meaning.
- \`STRUCTURAL_COMPONENT\`: may only be materialized as a separately requested component.
- \`TRANSPARENT_WRAPPER\`: exactly one child; preserves wrapper provenance and child semantics; cannot be a public root.
- \`LEXICAL_ONLY\`: source token/operand evidence; cannot establish a structure root.
- \`CONDITIONAL_ROOT\`: candidate root subject to named prerequisites.
- \`CONDITIONAL_COMPONENT\`: requested component subject to named prerequisites.

The disposition is explicit per production. It is never inferred from a production ID prefix, LHS name, node family, or arbitrary descendant.

The registry is frozen and keyed by exact production ID. Each record contains: grammar version, LHS/RHS digest, disposition, structure kind, component-list kind, completeness, allowed parse-component roles, optional requested structure role, ordered child/token/marker role maps, prerequisite validator IDs, alias equivalence declaration, and stable registry record ID.

Unknown production IDs, duplicate IDs, mismatched RHS digests, duplicate registry records, or missing role maps are startup configuration errors. Do not skip unknown IDs or silently downgrade them to untyped semantics.

## 4. Exact RHS role mapping

For every production, partition every RHS index exactly once into:
- \`rhs_child_role_map\`: nonterminal child → semantic component role and ordinal;
- \`rhs_token_role_map\`: terminal operand → consuming token role and ordinal;
- \`rhs_marker_role_map\`: terminal marker → non-consuming marker role and ordinal;
- explicit \`untyped_child/token/marker\` only where no semantic role is defined.

### 4.1 Deterministic construction

Apply the exact explicit token and marker maps first. Both must point to terminal symbols (RHS symbols beginning with \`@\`). Enumerate remaining nonterminal RHS positions in ascending index order and zip them to the declared ordered child-role sequence after removing terminal roles. If no semantic child roles are declared, assign \`untyped_child[i]\`. A count mismatch is a registry defect and MUST fail startup.

This positional rule is deterministic and is not inferred from node kind, family, text, geometry or parse-tree child order after flattening.

### 4.2 Required exact examples

| Production | Exact RHS | Required mapping |
|---|---|---|
| \`sd05.expression.radical.v1\` | \`("@radical", "Expression")\` | marker 0 → \`radical_sign\`; child 1 → \`radicand[0]\` |
| \`sd05.expression.indexed_radical.v1\` | \`("ScriptOperand", "@radical", "Expression")\` | child 0 → \`radical_index[0]\`; marker 1 → \`radical_sign\`; child 2 → \`radicand[0]\` |
| \`sd05.chemistry.atom_count_subscript.v1\` | \`("ChemicalFormula", "ScriptOperand")\` | child 0 → \`chemical_formula[0]\`; child 1 → \`atom_count_script[0]\` |
| \`sd05.calculus.integral_bounds.v1\` | \`("@lower_marker", "Expression", "@upper_marker", "Expression")\` | marker 0 → lower marker; child 1 → \`lower_limit[0]\`; marker 2 → upper marker; child 3 → \`upper_limit[0]\` |
| \`sd05.array.separated_entries.v1\` | \`("@open_paren", "Expression", "@comma", "Expression", "@close_paren")\` | marker 0/2/4 → open/separator/close; child 1/3 → \`array_entry[0/1]\` |
| \`sd05.array.entry_tail.append.v1\` | \`("ArrayEntryTail", "@comma", "Expression")\` | child 0 → \`array_entry_list[0]\`; marker 1 → separator; child 2 → \`array_entry[1]\` |
| \`sd05.operator.application.v1\` | \`("@large_operator", "@lower_marker", "@open_brace", "Relation", "@close_brace", "@upper_marker", "Expression", "Expression")\` | child 3 → \`operator_body_relation[0]\`; child 6 → \`operator_upper_limit[0]\`; child 7 → \`operator_body[0]\`; all terminals have exact marker roles |
| \`sd05.function.argument_list.pair.v1\` | \`("Expression", "@comma", "Expression")\` | child 0/2 → \`function_argument[0/1]\`; marker 1 → \`argument_separator\` |
| \`sd05.function.argument_list.nary.v1\` | \`("ArgumentList", "@comma", "Expression")\` | child 0 → \`function_argument_list[0]\`; marker 1 → \`argument_separator\`; child 2 → appended \`function_argument\` |

The full production maps are generated from the normative role tables in G11 part 4 and validated against every exact RHS tuple. These examples are not an alternative partial registry.

For recursive function arguments, each exact n-ary production node owns exactly one comma marker; following the prior-list child recursively yields one marker between each adjacent pair of ordered arguments. A comma is structural evidence only and never an operand or operation. The resolver does not infer this role from token text or punctuation position.

### 4.3 Source accounting and marker ownership

A token role consumes its exact source token once. A marker role references exact source token/observation and P3 claim coverage but is not a child operand. Every RHS index and every source terminal must be accounted for; no marker is absorbed into an operand child and no token is duplicated as both marker and consuming component.

Within one hypothesis, recursive child leaf sets and direct consuming token leaves are pairwise disjoint. A token may appear in competing hypotheses, not twice in one selected interpretation. Geometry-only marker references have no source token and do not alter token coverage.

### 4.4 ScriptOperand is role-only

\`ScriptOperand\` does not create a standalone \`NotationStructureHypothesis\`. It creates one parent-requested \`NotationComponentRoleAssignment\` preserving exact production, RHS indices, token/observation IDs, P3 claim IDs and vertical-role evidence.

- Unicode \`ScriptOperand\`: exact source token assignment plus Unicode direction evidence; unknown/mixed direction stays generic/unresolved.
- Superscript/subscript ScriptOperand: exact nested Postfix child assignment; upper/lower marker is a separate non-consuming marker reference on the owning list/parent.
- Braced ScriptOperand: exact nested Expression child assignment; upper/lower and both delimiter tokens are separate marker references.
- ScriptOperandList: one component-list hypothesis with contiguous source-ordered ordinals 0..N−1, 1≤N≤64.
- Parent Postfix production selects post, pre or both list kinds from its exact production identity/attributes; geometry cannot choose the list kind.
- Prescript anchor: exact marker bundle with paired delimiters; it consumes no operand.

Family-specific parent roles override generic \`script_operand\`: indexed radical → \`radical_index\`; chemistry atom count → \`atom_count_script\`. The atom-count parent must satisfy its chemistry/lower-script prerequisite; do not infer subscript from the production name alone.

## 5. Parse admission context

Replace \`allow_single_atom_operands\` with required keyword-only \`admission_context\`:

\`Literal["document_root", "geometry_component", "operand_component"]\`.

The public parse entry points and materializer use the same context and exact parent identity.

| Context | Required caller data | Allowed root dispositions |
|---|---|---|
| \`document_root\` | no parent/role fields | structural roots; conditional roots retained with diagnostics |
| \`geometry_component\` | exact parent hypothesis ID, parent production ID, ParseComponentRole and NotationStructureComponentRole | root/component only if both registry allow-lists and exact RHS map authorize the requested role |
| \`operand_component\` | exact parent hypothesis ID/production ID and requested lexical role | lexical-only production only if that parent RHS token map explicitly requests it |

Invalid context/role/parent combinations are configuration errors. A caller cannot self-authorize a component by passing an arbitrary role; the parent production registry must declare it.

Every \`ParseAlternative\` and \`GrammarResult\` records context, requested roles, parent IDs and stable admission diagnostic IDs. These values participate in deterministic identity, so a component parse cannot be reused as a document root.

### 5.1 Admission algorithm

For each materialized root:

1. Resolve every root, descendant and provenance/alias production ID in the registry. Unknown ID fails publication.
2. Flatten only \`TRANSPARENT_WRAPPER\` entries, each with exactly one child; preserve wrapper production IDs/aliases and child profile/family. Do not use a second hard-coded wrapper set.
3. Classify the actual resulting root production:
   - structural root: document root allowed;
   - conditional root: run exact named validators; satisfied → structurally eligible, unknown → retain unresolved, violated → retain rejected diagnostic;
   - structural component: only exact geometry-component request;
   - conditional component: same plus satisfied prerequisite to fulfill the role;
   - lexical-only: only exact operand-component request authorized by parent RHS token role;
   - transparent wrapper: cannot be a public root.
4. Validate each descendant against the exact parent RHS map. Component and lexical descendants are legal only at the mapped child/token positions and roles. An untyped role cannot satisfy a named semantic requirement.
5. Validate source token coverage, marker coverage, child intervals/order, page/owner/coordinate identity, recursive disjointness and required marker references.
6. Emit a \`ProductionAdmissionDiagnostic\` for every retained/rejected alternative with root ID, production, context, requested role, prerequisite statuses, failed conditions, source IDs and reason codes.
7. Deduplicate structurally, then apply public per-span alternative limits. A component root is not counted as a complete document expression.

Prerequisites are tri-state:
- \`satisfied\`: exact required evidence exists and validator confirms it;
- \`violated\`: positive evidence proves the condition false;
- \`unknown\`: evidence is absent, incomplete, conflicting or unqualified.

Missing evidence is never a violation. A prerequisite string in grammar attributes is a declaration of what to validate, not proof that it passed.

### 5.2 Named conditional validators

- \`sd05.lexical.identifier_alternative.v1\`: a single identifier is a document root only with exact chemical-element/chemical-sequence terminal evidence. Otherwise reject it as a document root; it may still be a parent-requested component.
- \`sd05.physics_style.quantity_relation.v1\`: require a complete exact PhysicsPatternRule match across the whole relation and its declared roles. Current F=ma and v²=u²+2as patterns remain \`unknown\` / deferred-owner-adjudication until PHY-01 is qualified. Descendant family labels are not a classifier.
- \`sd05.chemistry.atom_count_subscript.v1\`: exact ScriptOperand child plus chemistry context and lower-script attachment evidence. Preserve arithmetic and generic-script alternatives.
- \`sd05.chemistry.formula_group.multiplier.v1\`: exact closed formula group and source-adjacent multiplier role; no nearest-script inference.
- All other conditional productions name their exact prerequisite validator in the manifest. Unknown remains visible/unresolved.

## 6. Depth-safe SPPF materialization and completeness

The current materializer's \`memo[node_id]\` is unsound because a node's legal expansion depends on remaining depth. It also checks global work exhaustion before cache lookup, so a completed shared subtree can disappear after an unrelated branch consumes the global budget.

### 6.1 Required expansion result

Use an internal frozen record:

\`\`\`python
@dataclass(frozen=True)
class ExpansionResult:
    alternatives: tuple[ParseNode, ...]
    complete: bool
    reason_codes: tuple[str, ...]
    omitted_packed_alternative_ids: tuple[str, ...]
\`\`\`

Memo key: \`(node_id, remaining_depth)\`. Cache only complete results. An incomplete result may carry successful alternatives to the current caller but is never reusable as a complete subtree.

### 6.2 Required lookup and budget order

1. Check depth first; over-depth invocation returns incomplete \`DEPTH_LIMIT\`.
2. Compute remaining depth and check the complete-result cache. A complete cache hit is valid even after global work/combination exhaustion because it requires no new expansion.
3. For an uncached invocation, charge one expansion attempt before cycle/forest-reference validation. The cap is 100,000 per parse result.
4. Detect active cycle; return incomplete \`ACTIVE_CYCLE\`, never cache it.
5. Resolve forest node; missing node returns incomplete \`INVALID_FOREST_REFERENCE\`, never grammatical absence.
6. Expand packed alternatives, preserving already emitted alternatives. Charge each derivation combination immediately before evaluation; retain a separate single frontier-probe counter/key to determine whether work remains after the cap.
7. Remove active node in \`finally\`.
8. Cache only when every relevant packed alternative and child expansion is complete.

Keep \`MAX_MATERIALIZATION_COMBINATIONS=20_000\` separate from \`MAX_MATERIALIZATION_EXPANSION_ATTEMPTS=100_000\`. Cache hits charge neither. Never materialize the full Cartesian product before applying the budget.

### 6.3 Diagnostics and result semantics

Retain existing counters and add:
- expansion attempts and cache hits;
- frontier probes;
- active-cycle encounters;
- invalid forest references;
- depth-truncated and work-truncated expansions;
- stable incomplete node IDs and omitted packed-alternative IDs;
- ordered \`limit_events\` with stage, limit, value, attempted count, root/scope, last examined key and reason.

Replace the single primary \`limit_name/limit_value\` with \`limit_events\`; update consumers atomically. Do not preserve a compatibility summary. Distinguish grammar rejection from incomplete materialization and public projection truncation. Any incomplete root/child expansion remains incomplete even if another alternative materializes successfully. A unique interpretation cannot be established from an incomplete frontier.

### 6.4 Worked numerical example

Let max nesting depth be 3. Shared node S has child T, which has child terminal U. If S is reached at depth 2, U would be at depth 4 and is inadmissible. If S is reached at depth 1, U is at depth 3 and is admissible. A \`memo[node_id]\` entry from the shallow path cannot be reused for the deep path. With key \`(node_id, remaining_depth)\`, the shallow expansion is cached at remaining depth 2; the deep invocation at remaining depth 1 is separately evaluated and returns incomplete. Reverse visitation order must produce the same per-root results.

Suppose the combination cap is 20,000 and a completed child subtree is already cached when a different branch reaches the cap. The cached child remains available: cache lookup precedes global budget rejection. A new uncached expansion is incomplete and cannot be cached.

## 7. Recursive and domain grammar contracts

Use the exact target productions in the G11 part 2 manifest and the recursive production definitions in G11 part 3. The following invariants are binding:

- Recursive list productions use a nonempty singleton base and a recursive extension that consumes at least one new source item plus its separator. No epsilon productions: \`GrammarProduction\` rejects empty RHS.
- Array entry and system relation tails preserve source order and exact separator ownership. A two-item production remains a valid short alternative, but does not cap the recursive list at two.
- Multi-row matrices are assembled from existing row hypotheses and cell hypotheses. Row grouping uses G03 common writing-frame normal intervals, not page-y-only grouping. Every row must have the same cell count; no synthetic row token or source glyph.
- Script operands preserve independent upper/lower, Unicode, braced and multi-token alternatives. A script production never consumes its marker as an operand.
- Indexed radical uses \`("ScriptOperand", "@radical", "Expression")\`; RHS 0 is \`radical_index\`, RHS 1 is \`radical_sign\`, RHS 2 is \`radicand\`. The SD06 upper-role prerequisite is required for radical-index interpretation; unknown/mixed direction remains unresolved. This is the exact G10 integration contract.
- Chemistry atom-count scripts use a ScriptOperand child and lower-script prerequisite; charge/isotope/coefficient alternatives remain distinct and source-addressed.
- Integral/operator bounds preserve exact lower/upper marker-child pairing. Partial operator productions remain partial candidates; they cannot become complete applications without required body/differential roles.
- Reaction sides require complete species children and exact separators; reaction arrows remain source markers. Chemistry lexical segmentation is case-sensitive.
- Physics-style productions remain excluded unless explicitly requested and their exact rule validator returns satisfied; current deferred rules remain unresolved.

No recursive production may be admitted solely because it shares a family prefix with an existing root.

## 8. Repository-aligned implementation sketch

\`\`\`python
def validate_registry(productions, manifest, admission, role_maps):
    by_id = {p.production_id: p for p in productions}
    if len(by_id) != len(productions):
        raise GrammarAdmissionConfigurationError("duplicate production id")
    if set(by_id) != set(manifest):
        raise GrammarAdmissionConfigurationError("manifest id mismatch")
    for production_id, production in by_id.items():
        expected = manifest[production_id]
        if (production.lhs, production.rhs, production.node_kind,
            production.family, production.profile_id, production.attributes) != expected.source_tuple:
            raise GrammarAdmissionConfigurationError(production_id)
        validate_rhs_partition(production.rhs, role_maps[production_id])
        validate_admission_entry(admission[production_id], production, role_maps[production_id])


def expand(node_id, depth, active):
    if depth > max_depth:
        return ExpansionResult((), False, ("DEPTH_LIMIT",), ())
    remaining = max_depth - depth
    cached = memo.get((node_id, remaining))
    if cached is not None:
        return cached
    charge_expansion_attempt()
    if node_id in active:
        return ExpansionResult((), False, ("ACTIVE_CYCLE",), ())
    node = forest_by_id.get(node_id)
    if node is None:
        return ExpansionResult((), False, ("INVALID_FOREST_REFERENCE",), ())
    active.add(node_id)
    try:
        result = expand_packed_alternatives(node, depth, active)
    finally:
        active.remove(node_id)
    if result.complete:
        memo[(node_id, remaining)] = result
    return result


def admit_root(root, context, parent, registry):
    entry = registry.require(root.production_id)
    validate_all_descendant_provenance(root, registry)
    validate_exact_rhs_roles(root, entry.rhs_roles)
    prerequisite_results = tuple(
        run_named_validator(v, root, parent) for v in entry.prerequisite_validator_ids
    )
    disposition = decide_disposition(entry, context, parent, prerequisite_results)
    return root_with_admission_diagnostic(root, disposition, prerequisite_results)
\`\`\`

This sketch expresses ordering and invariants; production code must use repository dataclasses, stable IDs, immutable result types and existing diagnostic conventions. It must not add a second parser or bypass the SPPF.

## 9. Adversarial examples and required behavior

| Input / attack | Incorrect behavior | Required behavior |
|---|---|---|
| Parse a lone number in document-root context | Prefix filter publishes lexical operand as expression | No complete document root; operand only under exact parent request |
| Parse a ScriptOperand child as document root | Broad script prefix admits it | Component/role-only; reject document-root admission |
| Unknown production ID in a forest | Silently omit it | Fail candidate publication with configuration error |
| Production RHS reordered but ID unchanged | ID-only parity passes | Startup manifest mismatch |
| Child RHS count differs from role list | Zip/truncate or infer from node kind | Startup failure |
| Missing prerequisite evidence | Treat as violated or silently drop | Retain unknown/unresolved diagnostic |
| Invalid positive prerequisite evidence | Retain as satisfied | Violated/rejected diagnostic |
| Transparent wrapper has 0 or 2 children | Flatten arbitrarily | Configuration/forest validation error |
| Same node reached at different depths | Reuse one memoized expansion | Distinct remaining-depth cache entries |
| Global budget exhausted, completed child cache exists | Return empty before cache lookup | Reuse complete cached child |
| Active cycle with another valid packed alternative | Treat entire node as no parse | Preserve valid alternative and mark projection incomplete |
| Missing forest child reference | Treat as grammar rejection | Invalid forest evidence; incomplete |
| 2×3 matrix | Flatten into arbitrary six-cell list | Two ordered rows, three cells each; rectangularity check |
| 3+ item array/system | Stop at two entries | Recursive list alternatives, exact separators |
| \`2^3√x\` | Reassign exponent silently to radical index | Preserve power and indexed-radical alternatives; exact SD06 prerequisite |
| \`H₂O\` vs arithmetic/script | Force chemistry or generic script | Preserve alternatives; atom-count requires chemistry + lower-script evidence |
| F=ma with deferred PHY-01 | Family label auto-admits physics | Unknown/unresolved, no accepted physics root |

## 10. Explicit supersession and remaining gates

This amendment supersedes G11 source blocks B0089–B0091 and B0094–B0111 only for:
- the 1.19 exact production manifest and version decisions;
- the registry-based disposition and root-context admission algorithm;
- exact RHS child/token/marker partition and ScriptOperand role-only behavior;
- tri-state prerequisite semantics;
- depth-aware SPPF expansion, complete-only memoization and detailed limit events;
- recursive list, matrix, chemistry, calculus and physics admission invariants;
- the exact indexed-radical RHS role map consumed by G10.

Unchanged baseline details and other gap contracts remain authoritative.

**Implementation dependencies / qualification gates:** G03 writing-frame row geometry; G06 script-position and ScriptOperand implementation; G10 radical hypothesis consumer; G12 joint ambiguity/source accounting; G15 composition; G16 held-out qualification. G11 design closure does not imply those dependencies are implemented or empirically qualified. No application source or test changes are part of this deliverable.

## 11. Owner-authorized prime-postfix extension

The owner authorized prime support as an active G11 extension on 2026-12-20. Prime marks are distinct from ordinary superscript operands: A′/A″/A‴/⁗ may qualify an identifier or transformed point, f′(x) may be a prime-qualified function, and A′² is a power of a prime-qualified expression. Prime notation never implies differentiation without independent domain evidence.

The immutable 171-row G11 part 2 baseline remains unchanged. This active amendment adds exactly three productions, making the runtime target manifest 174 entries and the active manifest version 1.20:

| Production ID | LHS | Ordered RHS | Node kind / family | profile_id | Source attributes | Structure kind | Component-list kind | Completeness | Disposition |
|---|---|---|---|---|---|---|---|---|---|
| notation.prime.postfix.v1 | Postfix | Postfix @prime | prime_qualified_candidate / prime_notation | standard | — | prime_qualified_expression | — | complete | STRUCTURAL_ROOT |
| notation.expression.script_attachment.after_prime.v1 | Postfix | Postfix ScriptOperandList | scripted_expression_candidate / scripts | standard | structural_prerequisite=sd06.script_attachment+notation.prime_postfix_base; script_side=post | script_cluster | — | complete | CONDITIONAL_ROOT; requires both prerequisites |
| notation.function.application.prime.v1 | Primary | Postfix @open_paren ArgumentList @close_paren | function_application / functions | standard | structural_prerequisite=notation.prime_function_application | function_application | — | complete | CONDITIONAL_ROOT; requires notation.prime_function_application |

Exact RHS roles are: prime postfix child 0 → prime_base via role-only source projection; terminal 1 → prime_marker; script-after-prime children 0/1 → script_base/script_operand_list; prime-function application child 0/2 → function_name/function_argument_list and terminals 1/3 → delimiter_open/delimiter_close. The prime marker keeps its original source token/observation and claim lineage. Unicode double/triple/quadruple-prime codepoints retain their intrinsic multiplicity in exact source text; repeated individual prime tokens are represented by recursive postfix hypotheses and ordered marker references. Do not normalize these forms into ScriptOperand.

Unicode prime characters U+2032, U+2033, U+2034 and U+2057 create non-exclusive prime-marker lexical alternatives. Repeated individual prime characters remain separately source-addressed. ASCII apostrophe receives a prime lexical alternative only in an explicitly supported mathematical context; ordinary prose quotation/punctuation remains preserved and cannot be promoted merely by proximity. Native superscript-position evidence may be retained on the exact source observation, but it does not identify a prime marker without source-backed prime lexical evidence.

The prime-postfix-base validator is satisfied only when the exact Postfix child contains a source-backed prime attachment under the same owner and source interval. The prime-function validator additionally requires the exact prime-qualified function-name child, paired source delimiters and complete argument-list child. Missing/conflicting evidence is unknown; a positive non-prime base is violated. Neither validator assigns derivative semantics. Preserve prime-qualified identifiers, transformed-point interpretations, ordinary powers and function applications as distinct candidates. A′² remains a power whose base is prime-qualified; f′(x) is a prime-qualified function application, not an accepted derivative.

Required end-to-end coverage includes A′, A″, A‴, ⁗, repeated individual primes, ASCII apostrophe under mathematical and quotation contexts, A_i′ and A′_i, A′², and f′(x), with exact token/observation/P3 lineage, marker cardinality, ownership, serialization and candidate/resolver/reconstruction flow. Negative cases must preserve prose quotation, ordinary superscripts, and prime-qualified transformed-point interpretations without derivative promotion.
