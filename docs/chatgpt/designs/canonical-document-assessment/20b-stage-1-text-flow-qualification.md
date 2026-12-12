# P4 Stage 1 — Text Flow Qualification Record

## Qualification target

| Field | Value |
|---|---|
| Repository | `balajit/learning_platform` |
| Branch | `feat/dev_canonical_model_impl_p4` |
| Exact implementation commit | `6e4805dbbaa86fc7dafeabc9a0ed2201b3d4bd51` |
| Parent implementation commit | `828f960184bee5024b7b530ec39b879fdb427198` |
| Specialist | `text_flow` v1.0 |
| Qualification executor | Luna |
| Qualification evidence date | 2026-12-12 |
| Qualification type | Stage-local behavioral and static-analysis qualification |
| Final P4 CI | Deferred to the P4-wide qualification gate by owner direction; CI is not a per-stage gate. |

The tested implementation tree is the tree at the exact target commit above. Commit `6e4805d` contains the Ruff/mypy cleanup and probe narrowing made after the initial implementation commit. Do not attribute results from this record to `828f960` alone.

## Scope qualified

The Stage 1 slice consumes P1 archived RAWDICT/text-span observations through the P2 source index and resolver, preserves source-span identity, composes conservative page-local text-flow/paragraph candidates, records P3 boundary claims and evidence references, reconciles source dispositions, and projects results into the single working CanonicalDocument B. The archive-backed behavioral tests cover a generated controlled PDF and the real one-page textbook fixture `tests/unit/fixtures/pdfs/ap_p0075.pdf`, including serialization/reload.

This is not a claim that the specialist establishes definitive semantic paragraphs, headings, global reading order, cross-page continuation, lists, footnotes, tables, or mathematical structure.

## Luna-reported execution results

The following results were reported by Luna for the working tree subsequently committed as `6e4805dbbaa86fc7dafeabc9a0ed2201b3d4bd51`:

| Gate | Reported result | Command/provenance detail |
|---|---:|---|
| Specialist unit tests | 19 passed | Exact pytest invocation and duration were not retained in the qualification handoff. |
| Pipeline V1 unit tests | 190 passed | Exact pytest invocation and duration were not retained in the qualification handoff. |
| Ruff | Passed | `uv run --locked ruff check src/learning_platform/pipeline/v1/specialists tests/unit/pipeline/v1/specialists` |
| Mypy | Passed | `uv run --locked mypy src/learning_platform/pipeline/v1/specialists` |

The architecture recommendation ledger records these results and explicitly states that the static-analysis fixes were committed in `6e4805db`. The exact Python/PyMuPDF/MuPDF/OS versions, test durations, warning counts, and raw command logs were not retained. They are intentionally recorded as unavailable rather than reconstructed or guessed.

The GitHub workflow run associated with the follow-up commit was still in progress when inspected during the handoff. Per owner direction, no per-stage CI pass is required; the final P4-wide CI run is the CI qualification gate. This record does not claim a CI result.

## Paragraph-boundary alternatives decision

The implementation records every adjacent-line decision as a typed `TextLineBoundaryDecision` and emits a P3 material claim with archive-backed evidence and a tentative assessment. The current output vocabulary is deliberately conservative:

- A supported same-native-block continuity decision is `join_candidate`.
- A boundary that fails the conservative continuity rule is `preserve_separate_flow_units`.
- Missing geometry/direction evidence does not cause a merge; it preserves separate flow units and records a warning/finding where applicable.
- Emitted paragraphs remain `paragraph_candidate` flow units with `reading_order_status=source_order_only`; this specialist does not claim definitive paragraph semantics.

**Decision for this Stage 1 scope:** a boundary for which the evidence does not support joining is preserved as separate flow units, not forced into a paragraph. The two possible interpretations are not emitted as a `ClaimAlternative` set in this implementation. The P3 claim records the actual conservative decision as tentative/accepted-with-qualification; it must not be read as proof that the competing grouping hypothesis was independently represented.

This is a deliberate scope limitation, not an assertion that explicit alternatives are unnecessary in every future case. If a later profile needs to retain two live competing paragraph-grouping hypotheses (rather than abstain from joining), it must add explicit `ClaimAlternative` objects and tests before making that stronger claim. Stage 1 qualification is limited to conservative flow-unit composition and preservation.

## Identity and lineage invariants verified by source review

- P1 `SourceAddress.stable_id` is the immutable identity of the captured source observation.
- Stage 1 does not rewrite or replace that source identity.
- Canonical output identities are derived deterministically from their source identities: text-segment IDs derive from the source-span identity; paragraph-candidate IDs derive from document/page/native-block and contributing source-span identities.
- Source addresses remain attached to the output elements as provenance. A canonical element ID is not a replacement for a source observation ID.
- A and the capture archive remain unchanged; Stage 1 mutations apply to the independent B working copy.

Stage 2 must preserve the same rule: new list/list-item container identities are new deterministic IDs derived from the original marker/item source identities. Existing paragraph and text-segment IDs remain unchanged. Reparenting is a graph relationship change only; it must not rewrite any source or canonical element identity. If a source span must be split, child identities must derive from the original span identity plus exact, deterministic source ranges, while the original span identity and archived content remain immutable.

## Qualification verdict

**BEHAVIORALLY QUALIFIED — Stage 1 scope only.**

The reported specialist and Pipeline V1 test suites passed, and Ruff/mypy passed on the implementation tree committed as `6e4805db`. The qualification is limited by the provenance gaps listed above and by the explicit paragraph-boundary alternatives limitation. No final P4 CI result is claimed; that gate is deferred to the end of P4 as directed by the owner.

This verdict does not qualify other P4 specialists or establish global PDF support. The final P4 gate must still run the approved CI population and review all specialist qualification records together.



## P1 layout-list metadata compatibility note — 2026-12-12

This Stage 1 v1.0 qualification record predates P1 capture profile version 2 and does not qualify list-aware behavior. P1 archives PyMuPDF `Document.to_chunks()` list metadata as a P2-resolvable `layout_lists` collection. The original v1.0 implementation must not be treated as correct for source spans positively identified as list items.

The Stage 1 v1.1 amendment below now reserves mapped provider list-item spans from paragraph composition, leaves them unconsumed and hands them to P4 Stage 2. Luna reported the v1.1 stage-local capture, text-flow and P2 tests passing at commit `f87f036a4fa2577ab0a5ca5f66175d008608c327`. This closes the Stage 1 list-deferral dependency for starting Stage 2; it does not qualify the Stage 2 implementation or the final P4 pipeline. The final P4-wide CI gate remains at the end of P4.



## P4 Stage 1 v1.1 — list-metadata deferral amendment (not yet qualified)

**Implementation commits:** `a6a18d0c29bf6c59a634fd81d3dfb50b2bc30ed8`, `24c8d37bd6afa1ac5be85fc3b7e953fdf73fec4e`, `8631c5f3dd5773a2792385492d7fd0e614aa657e`, `073aee1d8ed5bd093af261706b3bc5477f3f8f84`, and `0469c2bbf8ddd0728cad6efa795cf00895bd7c3d`, `8631c5f3dd5773a2792385492d7fd0e614aa657e`, `b315d8868998a7a700067e16f5b722e1585a8986` (Stage 1 v1.1 source hardening), with unit coverage committed as `c25a79096c40d4e7621e5e9b3fac1a5cb28acbbb` and `b97ba23fb431408ce9e9633d6f61885107cb5806`.

P1/P2 now expose the optional `layout_lists` collection. Stage 1 v1.1 consumes that collection through the P2 resolver and reserves RAWDICT spans whose page/bbox falls within a provider list-item observation. When item geometry is unavailable or too tight, it attempts an exact contiguous source-text match on the same physical page. If PyMuPDF reports a list type but the item records are malformed or cannot be mapped, Stage 1 conservatively reserves the affected chunk page(s) rather than creating paragraph candidates from potentially list-owned spans. Reserved spans receive one explicit `unresolved` Stage 1 disposition, are not marked consumed in B's page inventory, and are excluded from paragraph candidate composition. A gap left by reserved native lines is a hard line-flow boundary; list-only native blocks also interrupt cross-block boundary claims.

This is a handoff to P4 Stage 2, not a semantic list classification by Stage 1. Stage 2 must still reconcile item text/page/bbox to the original P1 source spans before creating `LIST` / `LIST_ITEM`. The original `SourceAddress.stable_id` values and archived text remain unchanged. If provider metadata is absent, the original Stage 1 paragraph-flow behavior remains. Paragraph-to-list reclassification remains a conditional fallback, not the default.

A new end-to-end regression, `test_provider_list_metadata_prevents_intermediate_paragraph_creation`, verifies that a provider-identified item creates no intermediate paragraph or text-segment nodes and leaves its original source spans available for Stage 2. A line-gap regression verifies that ordinary text is not joined across a native line reserved for another specialist.

**Stage-local execution evidence:** Luna reported the Stage 1 v1.1 test run against branch commit `f87f036a4fa2577ab0a5ca5f66175d008608c327` as passing: 36 tests across layout-list capture, PyMuPDF capture, text-flow unit and text-flow end-to-end coverage, plus 43 source-observation-index tests. Exact v1.1 command lines, durations and environment details were not retained in the handoff and are not reconstructed here.

**Execution status:** STAGE-LOCAL BEHAVIORAL TESTS REPORTED PASSING — Stage 1 v1.1 list-deferral scope. The original v1.0 verdict remains limited to its exact earlier implementation tree; v1.1 has its own test evidence above. This is not a per-stage CI gate or final P4 qualification. The only P4-wide CI gate remains at P4 closure.
