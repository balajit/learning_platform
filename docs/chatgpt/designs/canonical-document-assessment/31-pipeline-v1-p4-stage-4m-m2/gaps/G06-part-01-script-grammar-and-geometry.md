<!-- GENERATED NAVIGATION METADATA: original source blocks follow with reversible markers. -->
# G06 continuation — script grammar and geometry

[Master index](../README.md)

Source content below is preserved as original blocks. Cross-reference links are mechanical and reversible; see `traceability/decomposition-manifest.json`.

## Included original sections

- §6.5.3.4 — 6.5.3.4 Recursive script operands, explicit markers and prescript grammar
- §6.5.3.7 — 6.5.3.7 Unicode script direction evidence — exact, non-normalizing

## Original source blocks

<a id="src-b0099"></a>
<!-- SOURCE_BLOCK_START id="B0099" sha256="af977c6b7bb09ed9b4cc2b2c6dff2db3a886d6e9b45e0e9fdd676a0b05ee318f" -->
##### 6.5.3.4 Recursive script operands, explicit markers and prescript grammar

Verified limitation: `build_notation_candidate_set` groups contiguous characters only while character class, source address and source index remain contiguous. A Unicode script run in one provider span becomes one `NotationToken`; separate script runs in separate spans/addresses become separate `@script` tokens. Current `Postfix -> Primary @script` and `Postfix -> Unary @script` productions accept only one run and have no pre-script production. The current `Postfix -> Primary @lower_marker Expression` accepts one explicit lower marker only. The current power grammar also interprets `^ ` as exponentiation. Geometry may find multiple script runs, but the grammar cannot represent a general pre/post script cluster.

Replace the three current productions `sd05.expression.script_attachment.v1`, `sd05.expression.script_attachment.unary.v1` and `sd05.expression.subscript_candidate.v1` with these sixteen nonempty productions (no epsilon):
```python
GrammarProduction("sd05.script_operand.unicode.v1", "ScriptOperand",
                  ("@script",), "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.superscript.v1", "ScriptOperand",
                  ("@upper_marker", "Postfix"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.subscript.v1", "ScriptOperand",
                  ("@lower_marker", "Postfix"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.superscript.braced.v1", "ScriptOperand",
                  ("@upper_marker", "@open_brace", "Expression", "@close_brace"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand.subscript.braced.v1", "ScriptOperand",
                  ("@lower_marker", "@open_brace", "Expression", "@close_brace"),
                  "script_operand_candidate", "scripts"),
GrammarProduction("sd05.script_operand_list.single.v1", "ScriptOperandList",
                  ("ScriptOperand",), "script_operand_list_candidate", "scripts"),
GrammarProduction("sd05.script_operand_list.recursive.v1", "ScriptOperandList",
                  ("ScriptOperandList", "ScriptOperand"),
                  "script_operand_list_candidate", "scripts"),
GrammarProduction("sd05.expression.script_attachment.postfix_list.v1", "Postfix",
                  ("Primary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "post"))),
GrammarProduction("sd05.expression.script_attachment.prescript_list.v1", "Postfix",
                  ("ScriptOperandList", "Primary"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "pre"))),
GrammarProduction("sd05.expression.script_attachment.both_lists.v1", "Postfix",
                  ("ScriptOperandList", "Primary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "both"))),
GrammarProduction("sd05.expression.script_attachment.unary_postfix_list.v1", "Postfix",
                  ("Unary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "post"))),
GrammarProduction("sd05.expression.script_attachment.unary_prescript_list.v1", "Postfix",
                  ("ScriptOperandList", "Unary"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "pre"))),
GrammarProduction("sd05.expression.script_attachment.unary_both_lists.v1", "Postfix",
                  ("ScriptOperandList", "Unary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "both"))),
GrammarProduction("sd05.prescript.anchor.empty_group.v1", "PrescriptAnchor",
                  ("@open_brace", "@close_brace"),
                  "prescript_anchor_candidate", "scripts"),
GrammarProduction("sd05.expression.script_attachment.prescript_anchor.v1", "Postfix",
                  ("PrescriptAnchor", "ScriptOperandList", "Primary"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "pre"))),
GrammarProduction("sd05.expression.script_attachment.prescript_anchor_both.v1", "Postfix",
                  ("PrescriptAnchor", "ScriptOperandList", "Primary", "ScriptOperandList"),
                  "scripted_expression_candidate", "scripts",
                  attributes=(("structural_prerequisite", "sd06.script_attachment"),
                              ("script_side", "both"))),
```

`ScriptOperand` is `STRUCTURAL_COMPONENT`, allowed only for `script_operand`. Its role map is:
- Unicode: one source-addressed `@script` token.
- Explicit unbraced upper/lower: one marker (`script_upper_marker`/`script_lower_marker`) plus one Postfix child.
- Explicit braced upper/lower: one marker, one Expression child and exact `delimiter_open`/`delimiter_close` marker references.
`ScriptOperandList` is `STRUCTURAL_COMPONENT`, allowed only for `script_operand_list` or `prescript_operand_list`; each recursive extension adds one additional ScriptOperand. `PrescriptAnchor` is `STRUCTURAL_COMPONENT`, allowed only for `prescript_anchor`; its two RHS terminals are delimiter marker references and it has no operand child. The eight Postfix productions are `CONDITIONAL_ROOT` and require `sd06.script_attachment`. Their exact RHS role maps are:
- postfix: `script_base`, `script_operand_list`;
- prescript: `prescript_operand_list`, `script_base`;
- both: `prescript_operand_list`, `script_base`, `script_operand_list`;
- anchored prescript: `prescript_anchor`, `prescript_operand_list`, `script_base`;
- anchored both: `prescript_anchor`, `prescript_operand_list`, `script_base`, `script_operand_list`.
Unary variants use the same role maps with `Unary` as the base nonterminal.

Update `sd05.expression.indexed_radical.v1` RHS from `@script @radical Expression` to `ScriptOperand @radical Expression`; keep its composite `sd06.script_attachment+sd07.radical_scope` prerequisite and map `radical_index`, radical marker, `radicand`. Update `sd05.chemistry.atom_count_subscript.v1` RHS from `ChemicalFormula @script` to `ChemicalFormula ScriptOperand`; keep chemical-context and script-attachment prerequisites and require the family policy to assign the operand to `subscript`, not `superscript`. These two existing IDs remain but their RHS changes under grammar version 1.19.

Flatten each admitted operand list into ordered direct `script_operand` component references; preserve original token/source IDs and list production provenance. Request a nested parse for an explicit script operand only when its Postfix child (unbraced) or Expression child (braced) has multiple tokens or the parent role requests it. Determine script_side from the containing Postfix RHS list; determine vertical_role from explicit marker first, exact homogeneous Unicode role second, and qualified geometry policy third. Map the pair to superscript, subscript, prescript_superscript or prescript_subscript. A generic script_character_candidate, modifier letter or conflicting signal remains role-unknown; unresolved assignments remain generic script_operand alternatives. A `script_cluster` hypothesis has exactly one base and 1–64 script operands (`MAX_SCRIPT_OPERANDS_PER_CLUSTER=64`, a resource cap). More than 64 produces an incomplete enumeration report; never truncate. At most one operand may be assigned to each semantic role in a single flat cluster; multiple operands assigned to the same role must be represented as nested/competing hypotheses, not silently merged.

The existing power productions remain a competing arithmetic interpretation of ^; do not suppress either parse. **Unbraced scope is one postfix atom, not an unrestricted Expression.** The two unbraced ScriptOperand productions therefore consume Postfix; only the braced variants consume a full Expression between explicit brace terminals. This prevents x_i^j+k from silently absorbing +k into the subscript and preserves nested forms such as x_{i_j} through the braced expression. The recursive grammar consumes source tokens on every cycle; no epsilon production is introduced.

The literal TeX-style prescript example {}^{a}_{b}X begins with an empty brace group. The current 16-production proposal could not parse that source because it had no empty-group anchor. The 16 nonempty productions shown above include the nonempty PrescriptAnchor production and the two anchored Postfix productions. PrescriptAnchor consumes the two real brace tokens; it is not an empty/epsilon production and creates no synthetic token. Its role map contains exactly delimiter_open and delimiter_close marker references and no operand token. The new script grammar therefore contains **16 productions**; the count is five ScriptOperand productions, two ScriptOperandList productions, six script-attachment Postfix productions, one PrescriptAnchor production and two anchored Postfix productions.

The resolver joins explicit-marker and Unicode-run evidence into the same script_cluster without consuming a source token twice. A literal ^/** token is an upper-marker source reference and _ is a lower-marker source reference; this establishes the syntactic requested role, not by itself the physical base attachment. The attachment still requires the existing sd06.script_attachment prerequisite unless a separately approved and independently qualified textual-convention rule explicitly discharges it. A Unicode @script run has no explicit upper/lower marker and remains role-neutral until SD-06 geometry and the qualified family policy distinguish it. The native superscript flag remains corroboration only. For x_i^j, the base x is owned once; i and j are separate direct script operands. For {}^{a}_{b}X^{c}_{d}, the empty anchor is retained as two marker references, X is owned once, and a,b,c,d are four script operands with pre/post position hypotheses. If source order or geometry cannot distinguish assignments, retain alternatives and return ambiguous.
**Role resolution is a two-axis mapping, not four mutually exclusive geometric classes.** The parent Postfix determines whether an operand list is pre-base or post-base. The operand marker/codepoint/geometry determines upper or lower. Thus a single prescript list may legally contain both an upper and a lower operand, as in {}^{a}_{b}X; the two operands map to prescript_superscript and prescript_subscript. A postscript list may similarly contain both superscript and subscript. The four-role cardinality rule applies to those combined roles, not to a single pre/post flag.

**Unicode role classification migration:** notation_candidates.py::_is_script_character currently accepts Unicode names containing SUPERSCRIPT, SUBSCRIPT or starting MODIFIER LETTER, but _lexical_alternatives emits only the generic script_character_candidate. Extend the existing lexical alternative kind set with unicode_superscript_candidate and unicode_subscript_candidate. Emit one of those only when every codepoint in the token has the same exact Unicode-name role (SUPERSCRIPT or SUBSCRIPT); otherwise emit only script_character_candidate. Keep MODIFIER LETTER in the generic candidate path. notation_grammar.py::_sd05_terminal_kinds maps all three alternatives to the same @script terminal; the lexical role remains attached to the source token for the resolver. Update _script_token_ids, _neutral_script_attachment_candidates and _interpretation_status to recognize all three kinds. Do not split or rewrite the original source token. Add tests for ², ⁺, ₓ, ₁, mixed ⁺₁, modifier-letter ʰ, and unknown script glyphs; only the homogeneous named Unicode cases receive a vertical role.

**Exact existing-code migration required by replacing the three production IDs:**

| Existing source/call site | Current behavior verified in the branch | Required atomic change |
|---|---|---|
| specialists/notation_earley.py::SD05_GRAMMAR_PRODUCTIONS | Declares the old postfix, unary-postfix and subscript productions; indexed radical and chemistry atom-count productions also consume raw @script. | Replace the three IDs with the 16-production set above; change indexed-radical RHS to ScriptOperand @radical Expression and atom-count RHS to ChemicalFormula ScriptOperand; keep their existing SD-06/SD-07 prerequisites. Update exact admission entries, child-role maps, transparent-wrapper registry, grammar version and production-count assertions in the same commit. |
| specialists/notation_grammar.py::_sd05_terminal_kinds | Already maps ^ and ** to both power and upper_marker, _ to lower_marker, and literal braces to open/close brace terminals. | Preserve these mappings; add exact lexical tests for each terminal and assert the same caret token can retain both arithmetic-power and script-marker alternatives. Do not synthesize marker tokens. |
| specialists/notation_resolver.py::_script_decisions | Filters recognized candidates using only the old postfix production ID or juxtaposition; it loops only over Unicode script-position observations. | Replace the old-ID test with the six postfix-list IDs plus the two anchored IDs. Resolve explicit marker references separately from Unicode script-position observations. Enumerate all neutral base groups before role assignment; a ScriptOperand component root alone is not a complete script attachment. Preserve an unresolved hypothesis when the parser root or SD-06 attachment evidence is absent; do not silently skip the script token. |
| specialists/notation_reconstruction.py::_interpretation_status | Detects script syntax using only the old postfix production ID (plus the physics v-squared special case), and identifies script tokens only by Unicode script-character lexical alternatives. | Recognize all new Postfix production IDs; derive explicit upper/lower marker references from the parse tree and retain Unicode script tokens separately. Emit script_position/geometry_attachment constraints per operand; explicit marker role does not imply accepted physical attachment. |
| specialists/notation_candidates.py::_GRAMMAR_SCRIPT and legacy _grammar_evidence helpers | The dead flat matcher inserts the old production ID while scanning Unicode script runs; production candidate construction actually calls parse_notation_tokens. | Do not retain a fabricated old production ID. Remove the unused flat matcher/helper chain if repository-wide caller search confirms no runtime caller; if a diagnostic pattern is still required, record it in NotationCandidate.pattern_labels (e.g. unicode_script_run_candidate) rather than grammar_production_ids. The Earley forest is the sole source of grammar production IDs. Replace any test of the legacy matcher with public-parser/forest tests. |
| GeometrySeededParseRequest and _geometry_seed_specs in specialists/notation_reconstruction.py | The model still permits generic roles source, target, base, script, numerator, denominator, row_member, attachment, component, evidence; generic relationship/page-geometry candidates currently seed source/target parse requests. | Replace generic roles with `structure_component_role: NotationStructureComponentRole` plus the exact registry-mapped `parse_component_role: ParseComponentRole`. Require `parent_hypothesis_id` and `parent_production_id`; `admission_context` is `geometry_component` or `operand_component`. Map script base/operand to `script_base`/`script_operand`, fraction operands to `fraction_numerator`/`fraction_denominator`, and all other families through the parent's explicit `parse_role_map`. Generic source/target adjacency and row-member evidence remain graph/layout context; they do not issue parser requests until a typed parent hypothesis assigns a role. Remove allow_single_atom_operands; use the request's explicit `admission_context`, both role enums and parent production ID; no boolean fallback. |


Remove the three old production IDs from `SD05ProductionAdmission`; do not retain compatibility productions. Add the sixteen new IDs and exact role maps. The target registry count becomes 171: 150 current minus three replaced script productions, plus eight recursive array/system productions and sixteen script productions. Update production inventory/admission tests and bump `specialists/notation_grammar.py::GRAMMAR_VERSION` to 1.19.

**Normative structure-kind mapping for the sixteen added productions:** the five `sd05.script_operand.*` productions and `sd05.prescript.anchor.empty_group.v1` are role-only components with `structure_kind=None` (the former project their token/child into the parent's `script_operand` role; the latter projects exactly two delimiter markers into `prescript_anchor`). The two `sd05.script_operand_list.*` productions map to `component_list` with allowed list kinds `script_operand_list` or `prescript_operand_list`; the containing Postfix RHS role selects which one is used. The anchored Postfix RHS maps the PrescriptAnchor child to a `prescript_anchor` role assignment with `component_kind="marker_bundle"`; its two terminal marker refs are `prescript_anchor_open` and `prescript_anchor_close`. All six `sd05.expression.script_attachment.*_list.v1` and both `sd05.expression.script_attachment.prescript_anchor*.v1` roots map to `script_cluster`. All eight Postfix roots are conditional roots with `sd06.script_attachment`; the operand/list/anchor productions are component-only. The existing indexed-radical and chemistry atom-count productions retain their current `radical` and `chemical_formula` structure kinds respectively, with their exact revised RHS role maps. These sixteen entries, plus the eight array/system entries, bring the admission registry to 171 IDs after removing the three superseded script IDs. The `PrescriptAnchor` component has `structure_kind=None` and `role_only_component=True`; its parent `prescript_anchor` role assignment has `component_kind="marker_bundle"` and references the two ordered marker refs, not a child hypothesis.

<!-- SOURCE_BLOCK_END id="B0099" -->

<a id="src-b0102"></a>
<!-- SOURCE_BLOCK_START id="B0102" sha256="283f4ff37a873813ff955b0f4ba298fe4b40947f076ae62d9f6c7317637b4252" -->
#### 6.5.3.7 Unicode script direction evidence — exact, non-normalizing

The current _is_script_character helper in notation_candidates.py classifies a token as script-like when unicodedata.name contains SUPERSCRIPT or SUBSCRIPT or begins MODIFIER LETTER. That is a lexical candidate test only; it does not distinguish upper/lower direction. Add immutable UnicodeScriptDirectionEvidence to notation_candidates.py and attach it to NotationToken for every script_character_candidate.

Fields: direction: Literal["upper","lower","mixed","unknown"]; codepoints: tuple[int,...] in source order; unicode_data_version: str from unicodedata.unidata_version; mapping_rule_id="unicode-script-direction/name-v1"; reason_codes: sorted unique tuple. Token ID remains based on exact RAWDICT source locator/text and excludes this derived field; candidate-set identity includes it.

Exact algorithm, no Unicode normalization:
1. Preserve the original token text and codepoint sequence exactly. Do not apply NFKC/NFKD, case folding, confusable mapping or compatibility decomposition.
2. For each codepoint, read unicodedata.name(codepoint, ""). If the name contains the exact substring "SUPERSCRIPT", classify that codepoint upper. Else if it contains "SUBSCRIPT", classify lower. Else classify unknown. In particular, "MODIFIER LETTER ..." is lexically script-like but direction unknown unless its Unicode name also explicitly contains SUPERSCRIPT or SUBSCRIPT.
3. If every codepoint is upper, token direction is upper. If every codepoint is lower, direction is lower. If at least one upper and one lower, direction is mixed. If any codepoint is unknown, direction is unknown, even if the remaining codepoints agree.
4. Empty text, non-script token or unsupported codepoint is unknown with a stable reason code. Do not infer direction from font, glyph ID, nonzero offset, visual appearance or family prior.
5. The helper is pure and versioned. Include unicode_data_version and mapping_rule_id in the evidence record and candidate-set digest. A Python/Unicode database upgrade therefore changes the derived evidence identity and requires the Unicode fixture suite to be rerun.

**Examples:** U+00B2 "²" and U+207F "ⁿ" → upper; U+2083 "₃" and U+2099 "ₙ" → lower; U+1D43 "ᵃ" (MODIFIER LETTER SMALL A) → unknown; "²₃" → mixed; a script run containing one unclassified modifier letter → unknown. No case is rewritten into an ordinary digit/letter.

**Resolver use:** explicit RHS @upper_marker/@lower_marker always controls vertical_role. Otherwise only direction=upper/lower may satisfy the Unicode vertical-role evidence for ScriptOperand. mixed/unknown never satisfies a required upper/lower role. For indexed radical, require upper; for chemical atom-count subscript, require lower. The parent production still supplies script_side and the direct child/base relation. If direction is unknown, retain the ScriptOperand and parent structure as unresolved; do not fall back to the current 0.5 grouping band. Geometry-derived direction remains separately gated by M1-B.

**Tests:** exhaustive codepoint tests over every codepoint accepted by the pinned Python Unicode database as a script character; explicit upper/lower/modifier/mixed/unassigned examples; Unicode database version in golden output; no normalized text changes; source token ID unchanged when only derived direction metadata changes; candidate-set ID changes when Unicode data version changes.

<!-- SOURCE_BLOCK_END id="B0102" -->
