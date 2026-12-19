# Wave 1 focused CI failure review

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Reviewed head:** `09f98392dda95c46b0c7633ad8d2cddaab4ee74a`  
**CI:** [Run 50546186114](https://github.com/balajit/learning_platform/actions/runs/50546186114)  
**Focused suite:** `tests/unit/pipeline/v1/specialists/test_notation_relationships.py`  
**Result:** 82 passed, 7 failed, 1 warning (642.19 seconds).

## 1. Scope and disposition

This review follows the Wave 1 G01 → G02 → G03 dependency flow, with G04 as a non-blocking policy input, and checks the failing integration tests against the G06 script-candidate contract where those tests cross that boundary.

The execution constraint for this review is explicit: **application source files must not be modified**. Source was inspected to locate causes, but no application source or test assertion was changed. The focused workflow remains narrowed to the notation-relationship test file. It must not be represented as a passing Wave 1 gate, and the full CI workflow must not be restored on the assumption that these defects are fixed.

The failures are not seven unrelated regressions. They reduce to four engineering causes plus two test-contract mismatches:

1. Parse ambiguity is classified from raw packed-forest alternative counts rather than normalized structural equivalence.
2. Complete and partial grammar evidence are intentionally disjoint, but one test reads the complete-evidence field for a partial root.
3. Isolated lexical operands can still be assigned the `recognized` outcome despite the candidate producer's own lexical-operand contract.
4. Script candidate generation/resolution incorrectly gates neutral alternatives and unresolved decisions on complete grammar evidence and qualified position labels.
5. The unit negative control incorrectly requires a grammar production to disappear when a lexical alternative is preserved; the correct gate is no accepted semantic attachment.
6. The focused workflow is an integration suite, not a complete isolated Wave 1 acceptance suite; its green result alone would not establish all G01/G02/G03/G04 exit criteria.

## 2. Failure-by-failure diagnosis

### F1 and F5 — equation parse is downgraded to ambiguous; resolver then fails the equation contract

**Failing tests**

- `test_notation_candidates_preserve_source_tokens_and_lexical_alternatives`
- `test_notation_resolver_does_not_mark_grammar_recognized_equations_unsupported`

**Observed CI evidence**

The candidate diagnostics show equation and relation productions together, including:

- `sd05.content.equation.v1`
- `sd05.content.relation.v1`
- `sd05.equation.equality.v1`

Both equation candidates are classified `ambiguous` with the diagnostic `multiple supported parses overlap; no alternative selected`. Consequently, the resolver test's prerequisite that at least one candidate be `recognized` is false; the unsupported-pattern assertion is downstream fallout, not a separate root cause.

**Source cause**

In `notation_candidates.py`, `ambiguous_parse` includes the blanket condition:

```python
complete_root_alternative_count > 1
```

That count measures packed derivations at the complete root. It does not establish that the derivations encode distinct source structures. A root may contain multiple derivations because lexical alternatives or equivalent grammar paths reach the same normalized structure. Conversely, an equation root and a relation root may share token coverage while representing genuinely different content classifications.

**Required correction (not applied)**

Replace the raw count test with a structural-equivalence classification over the root derivations:

- Normalize each derivation using node kind, terminal kind, ordered source-token coverage, child-role/order, and structure-bearing production identity.
- Coalesce only derivations with the same normalized structural signature; retain every production/lexical provenance item in the coalesced evidence.
- Keep different root kinds, different RHS role assignments, different operator trees, and different source-token coverage as competing alternatives.
- Apply owner/context admission only where the existing contract explicitly authorizes it. Do not globally prefer equation over relation merely because both contain equality.

Repository-aligned algorithm sketch:

```python
def normalized_derivation_signature(root_id: str, forest: Forest) -> tuple[object, ...]:
    # Memoized, cycle-checked traversal; preserve child order and role.
    node = forest.require(root_id)
    alternatives = []
    for derivation in node.alternatives:
        alternatives.append((
            derivation.production_id,
            tuple(normalized_derivation_signature(child, forest)
                  for child in derivation.child_node_ids),
            tuple(derivation.attributes),
        ))
    return (
        node.kind,
        node.terminal_kind,
        tuple(node.token_ids),
        tuple(sorted(alternatives)),
    )

signatures = {
    normalized_derivation_signature(root_id, forest)
    for root_id in complete_root_ids
}
ambiguous_parse = len(signatures) > 1
```

The production identity in the signature is deliberately retained initially. If two production IDs are later proven to be aliases under a versioned grammar contract, that equivalence belongs in an explicit registry, not a heuristic that discards the distinction.

**Worked example**

For ordered tokens `(x, =, y, +, 2)`, two parses that both cover all five tokens are not automatically equivalent:

- `equation(x, equality, add(y, 2))`
- `relation(x, equality, add(y, 2))`

Their token coverage is identical, but their root kinds differ; preserve the ambiguity unless the equation-owner admission contract resolves it. By contrast, two derivations that differ only in an equivalent lexical route for the same identifier leaf and preserve the same root, child roles, and token order can be coalesced while retaining both provenance paths.

**Counterexample to a naive fix:** removing `complete_root_alternative_count > 1` entirely would make the equation fixture green by also accepting genuinely different parses. That violates the requirement to preserve ambiguity.

**Representative tests**

- Same AST/roles/token coverage via two lexical derivations → one recognized structural interpretation, both provenance alternatives retained.
- Equation and relation roots over the same tokens → ambiguous unless an explicit owner-context admission resolves them.
- Different operator trees over identical token coverage → ambiguous.
- Permute packed-forest alternative order → identical candidate identity and outcome.

### F2 — inline partial math checks the wrong evidence field

**Failing test:** `test_sd05_compositional_grammar_extracts_inline_math_subregion_and_ranges`

**Observed assertion:** the test expects `grammar_evidence_token_ids` to contain `x, =, y, +, 2`, but that field is empty.

**Source contract**

`notation_candidates.py` explicitly sets complete evidence only when `complete_root` exists. Otherwise, partial-root token coverage is separately derived into `grammar_partial_token_ids`. The candidate model also enforces disjoint complete, partial, forest-only, and unconsumed token sets.

The fixture is prose containing an inline math subregion, not a complete expression covering the entire owner line. The parser correctly retains the math subregion as partial grammar evidence and the surrounding prose as unconsumed source.

**Disposition: test assertion defect, not a source defect.** The test is checking a complete-root field for a partial root.

**Correct assertion contract (not applied):**

```python
partial_math_text = {
    token_text_by_id[token_id]
    for token_id in candidate.grammar_partial_token_ids
}
assert {"x", "=", "y", "+", "2"} <= partial_math_text
assert not set(candidate.grammar_evidence_token_ids) & set(
    candidate.grammar_partial_token_ids
)
```

Keep the existing assertion that prose tokens remain in `unconsumed_token_ids`. Do not copy partial tokens into `grammar_evidence_token_ids`; that would falsify the complete-root contract and violate the model's disjointness invariant.

### F3 — isolated fraction operands are incorrectly marked as recognized

**Failing test:** `test_fraction_resolver_requires_sd05_grammar_candidate_before_using_geometry`

**Observed assertion:** at least one candidate has `outcome == "recognized"`, but the test requires the numerator and denominator to remain independent lexical operand candidates.

**Source cause**

`notation_candidates.py` explicitly computes `lexical_operand_candidate_token_ids` and comments that a single isolated lexical atom is not a complete mathematical expression. However, the later outcome selection still marks a candidate `recognized` whenever there is a complete grammar root, complete grammar coverage, and no structural prerequisite. A singleton number can satisfy those conditions because the grammar recognizes a number primary.

This is an internal contract inconsistency: the lexical-operand classification exists but does not constrain the candidate outcome.

**Required correction (not applied)**

Before the generic complete-root branch, identify a candidate whose significant token inventory consists solely of its lexical operand candidate(s), with no expression operator or composition production. Keep the grammar/lexical evidence and token provenance, but classify the candidate as a non-recognized operand/pattern candidate. Do not suppress the lexical operand IDs: M3's fraction resolver explicitly consumes them.

Sketch:

```python
significant_ids = {
    token.token_id for token in line_tokens if not token.text.isspace()
}
operand_only = (
    bool(lexical_operand_candidate_token_ids)
    and significant_ids == set(lexical_operand_candidate_token_ids)
    and not has_expression_operator_production(grammar_production_ids)
)

if operand_only:
    outcome = "pattern_only"
elif ambiguous_parse:
    outcome = "ambiguous"
elif complete_root is not None and complete_grammar_coverage and not has_structural_prerequisite:
    outcome = "recognized"
```

The operator predicate must be production-registry based, not a string-prefix guess. The candidate remains available to M3 through `lexical_operand_candidate_token_ids`.

**Worked example**

For numerator `3` and denominator `4`:

- M2 emits two lexical operand candidates: `{3}` and `{4}`.
- M2 does not claim that either token alone proves a complete fraction or a selected fraction structure.
- M3 may combine the two independent operand candidates only when the same-owner neutral bar evidence, projection relationships, and existing geometry/scope constraints support the fraction.

For `3 + 4`, the candidate is not operand-only: it has an expression operator and a compositional expression tree.

**Counterexample to a naive fix:** disabling number-primary grammar recognition would break ordinary numeric expressions and erase useful grammar evidence. The correction belongs in candidate outcome classification, not the grammar's lexical vocabulary.

**Representative tests**

- Singleton `3` → lexical operand retained; outcome not `recognized`.
- Singleton identifier `x` → same non-complete operand behavior.
- `3 + 4` → recognized expression when all other grammar conditions hold.
- Fraction PDF → exactly two lexical operand candidates; M3 still emits one accepted fraction when the bar and scope evidence qualify.
- Ambiguous/unowned bar → no accepted fraction even though operands remain available.

### F4 and F6 — script resolution loses partial/neutral candidates before the abstention gate

**Failing tests**

- `test_equation_corpus_pdf_retains_scripts_without_unqualified_attachment`
- `test_sd06_ambiguous_base_predecessors_abstain_instead_of_selecting_one`

**Source cause A: complete grammar evidence is the only script-candidate index**

In `notation_resolver.py`, `_script_decisions` admits a candidate only when it has non-empty `grammar_evidence_token_ids` and a script-attachment or juxtaposition production. Partial-root tokens are excluded, so no script decision reaches the measurement-qualification gate. This explains the missing unresolved decisions when the corpus candidate is represented by partial grammar evidence.

**Required correction A (not applied)**

Use a carefully scoped evidence union for *unresolved candidate tracking*, not for acceptance:

```python
candidate_evidence_ids = (
    *candidate.grammar_evidence_token_ids,
    *candidate.grammar_partial_token_ids,
)
```

Build unresolved candidate/token membership from that union only when the target token has a genuine source-backed script cue (explicit `^`/`_` syntax or the exact homogeneous Unicode script lexical alternative). Partial evidence may produce an unresolved decision; it must never be upgraded to complete grammar evidence or an accepted structure.

Do not use geometry alone to invent a superscript/subscript lexical role. An ordinary raised ASCII `2` is a counterexample: displacement by itself is not an explicit script marker.

**Source cause B: unresolved position prevents neutral base enumeration**

In `_neutral_script_attachment_candidates`, the predecessor/base enumeration is nested under `if position_label is not None`. When the script token's positional state is `unresolved`, the code sets `position_label = None` and skips all provider-sequence predecessor enumeration. That discards source-order base alternatives precisely when measurement qualification is unavailable.

The current `nested_base_supported` helper also requires measured token states and a coordinate offset to admit nested bases. That makes a geometry qualification result control candidate inclusion, contrary to G06's contract that geometry may rank/describe alternatives but must not remove plausible source-addressed alternatives.

**Required correction B (not applied)**

Enumerate same-owner provider-sequence predecessor/base groups independently of the positional classification. Use exact owner path, page, coordinate-space compatibility, source order, and existing bounded grouping to construct neutral alternatives. Record missing/unqualified geometry in measurements/status. Keep acceptance and semantic-role decisions behind the separate grammar/measurement gates.

**Worked example**

For source tokens `x`, `y`, and raised `2`, with two valid same-owner predecessor edges into `2`:

- Neutral candidate layer retains base alternatives `x` and `y`.
- The neutral candidate disposition is `ambiguous`.
- The semantic resolver emits no accepted script structure.
- If a genuine script cue exists but measurement uncertainty is unavailable, the decision is `unresolved`.
- If the `2` is only an ordinary ASCII digit with no explicit script cue, geometry alone must not manufacture a script semantic role.

**Counterexample to a naive fix:** admitting every raised token as an accepted script would turn a raised footnote marker or ordinary layout displacement into an exponent. The fix must preserve alternatives and abstain, not accept geometry.

**Representative tests**

- Unicode superscript with partial grammar evidence and unavailable uncertainty → unresolved script decision, no structure.
- Ordinary raised ASCII digit without explicit marker → neutral positional/base evidence only; no accepted semantic attachment.
- Ambiguous predecessor edges → all base alternatives retained; disposition ambiguous; no selected base.
- Same-owner and cross-owner predecessors → cross-owner alternative excluded regardless of geometry.
- Missing position measurement → candidate alternatives retained with unavailable measurement status.
- Permuting predecessor edge order → identical candidate IDs and order.

### F7 — unit negative control asserts absence of syntax rather than absence of semantic promotion

**Failing test:** `test_sd06_semantic_negative_controls_do_not_resolve_geometry_alone[unit_negative_control]`

**Source behavior**

`notation_grammar.py::_sd05_terminal_kinds` intentionally adds both `unit` and `identifier` terminals when a token has both lexical alternatives. The grammar can therefore retain a syntactic derivation using the identifier interpretation while preserving the unit interpretation. That is consistent with the G02 rule that lexical alternatives are non-exclusive and must not be erased.

**Disposition: test assertion is too strong.** Requiring the `sd05.expression.juxtaposition.v1` production to be absent rejects a legitimate alternative parse. The invariant is that an unresolved unit-vs-identifier ambiguity must not be promoted to a unique accepted semantic script/juxtaposition structure.

**Correct assertion contract (not applied):**

```python
m_token = next(token for token in candidate_set.tokens if token.text == "m")
assert "unit_candidate" in {item.kind for item in m_token.alternatives}
assert all(
    item.outcome != "recognized"
    for item in candidates_whose_parse_depends_on_ambiguous_unit_role
)
assert not any(
    item.structure_kind == "script_attachment"
    for item in result.structures
)
assert any(
    "unit lexical alternative preserved" in diagnostic
    for candidate in candidate_set.candidates
    for diagnostic in candidate.diagnostics
)
```

The test should identify the candidate containing `m` and assert its unresolved/ambiguous outcome. It should not globally prohibit a grammar production that is valid under another preserved lexical interpretation.

**Counterexample to a naive fix:** removing `identifier` terminal admission whenever `unit` is also present would incorrectly prevent a context from resolving `m` as a variable in a later expression. Preserve both interpretations until a source-supported context can distinguish them.

## 3. Shared numerical and boundary checks

The current failures expose why a single `recognized` boolean is insufficient:

| Source case | Grammar evidence | Lexical/structural evidence | Correct status |
|---|---|---|---|
| `3` alone | Complete number-primary parse | One lexical operand | Operand candidate, not complete structure |
| `3 + 4` | Complete additive parse | Operator and operands | Recognized expression |
| `x = y + 2` | Competing equation/relation roots | Same five source tokens | Coalesce only equivalent roots; otherwise ambiguous |
| Inline `x = y + 2` in prose | Partial math root | Prose tokens unconsumed | Partial grammar evidence |
| Unicode superscript `²`, no uncertainty bound | May be partial/complete syntax | Explicit script lexical cue; geometry unqualified | Unresolved attachment candidate, no accepted structure |
| Raised ASCII `2`, no explicit script cue | No script lexical cue | Geometry only | No semantic script promotion |
| `m` with unit + identifier alternatives | Multiple lexical terminal paths | Unit role remains plausible | Preserve ambiguity; no unique semantic promotion |

For the geometry boundary, a measured normal offset such as `-0.6` units may be retained as a raw measurement. It does not become a semantic exponent decision merely because it is below the historical `-0.5` baseline threshold. Candidate inclusion and semantic acceptance are separate questions.

## 4. Wave 1 verification gap

The current focused workflow executes only `test_notation_relationships.py`. That file contains G01/G02/G03-adjacent evidence and geometry integration, M2 grammar, fraction resolution, and G06 script tests. It is useful as a regression suite but does not replace the Wave 1 exit matrix.

Before declaring Wave 1 complete, run and record at least:

1. G01 evidence/capture tests, including ordered `qu` vertices and AABB consistency.
2. G02 correspondence tests, including shuffled RAWDICT/trace input, exact matching, unmatched inventory, ambiguity, and deterministic identities.
3. G03 geometry tests, including rotated writing frames, scale/rotation metamorphic cases, unavailable transforms, uncertainty propagation, and bounded enumeration.
4. G04 policy tests, including missing/unverified font identity, explicit default policy, unavailable metrics, digest continuity, and no font/network lookup.
5. The focused relationship suite after the source fixes and assertion corrections.
6. Full V1 notation specialist and relevant integration tests after the focused suite is green.

A successful rerun of the same focused file is necessary but not sufficient to close Wave 1.

## 5. Execution decision

No application source or test file was modified under the explicit no-application-source-change constraint. The focused CI result remains **82 passed / 7 failed**. The test mismatches identified above should be corrected in the test layer; the source defects identified in F1/F3/F4/F6 require application-source changes and cannot be fixed honestly by weakening tests or changing workflow selection.

Therefore **Wave 1 is not complete**. The blocking decision is precise: authorize the necessary source changes to `notation_candidates.py`, `notation_resolver.py` and, if grammar normalization requires it, the existing grammar/forest projection code; or keep the no-source-change restriction and accept that the implementation cannot reach a passing state from this branch head. No unrelated designs or application modules need to be changed.
