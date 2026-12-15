# 26 — Pipeline V1 P4 Stage 4_M.0 Qualification Progress

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Date:** 2026-12-15  
**Status:** M.0 qualification complete on current head, within the explicitly stated scope and limitations below.

## Executive disposition

The M.0 contract decisions are recorded in Part 25. All five qualification work items now have passing current-head execution evidence, and the current-run P1/P2 ledger has been downloaded and reviewed. This closes the M.0 qualification workstream; it does not certify mathematical recognition accuracy, select a production parser, or implement the post-M.0 source-range composition engine. Expected notation outcomes remain future Stage 4_M recognition oracles.

## M.0 work items

| Work item | Artifacts now on branch | Current status | Exit evidence |
|---|---|---|---|
| **M0_1 — Validate test infrastructure** | `.github/workflows/ci.yml` runs generator unit tests, JSON generation CLI/schema output, generated-corpus P1/P2 integration, slow real-PDF smoke and notation evidence/relationship tests | **Passed on run #767**, exact head `ef270475655c4fd3cfbea9e8ec8cadbc0d7b9ce2`: generator unit tests 10 passed; CLI/schema generation succeeded; generated-corpus integration 1 passed; slow AP Physics real-PDF smoke 1 passed; final notation/evidence/relationship/parser-alternative/composition suite 65 passed. Entire Actions job succeeded. | **Satisfied.** Current-head workflow completed successfully. |
| **M0_2 — Build adversarial notation corpus** | `controlled_suite.json` has 22 generated cases; `expected_results.json` is independent | **Passed on run #767.** The generated artifact contains 22 PDFs, generation manifest and JSON Schema. Cases cover fraction/competing bars/underline/minus, script/footnote, paragraph/list/table owners, precedence, radical/checkmark, quantity/unit, chemical reaction/charge, matrix ambiguity, nested delimiters, limits, vector-arrow ambiguity and centered-text/display-equation controls. Six multi-case control groups are present; six other pair labels currently identify singleton exploratory cases, so this is not a fully pair-matched benchmark for every family. | **Satisfied for M.0 corpus qualification.** The generator and P1/P2 integration passed every authored case. Singleton families remain explicit corpus limitations, not claimed matched controls. |
| **M0_3 — Establish evidence qualification** | `test_notation_pdf_generator_e2e.py` resolves evidence selectors against actual P2-backed spatial observations and writes `source_evidence_ledger.json`; workflow uploads the ledger | **Passed and reviewed on run #767.** The downloaded ledger contains 69 evidence records across 22 cases, 62 distinct P2 parent identities and 69 unique observation IDs. All 69 records have archive locations and source-index digests; all 29 drawing-component records have nested paths. Integration compared every current evidence selector and P2 reference against the committed `expected_source_evidence.json.gz` baseline. Representative nested paths and shared-parent/multiple-component cases were inspected directly. No identity is inferred from generator element IDs. | **Satisfied.** Current ledger is reviewed and the exact-reference baseline comparison passed. |
| **M0_4 — Evaluate recognition alternatives** | `tests/unit/test_notation_recognition_alternatives.py`; recognition-alternatives evaluation recorded in the M.0 design notes | **Passed on run #767.** The bounded comparison exercises SymPy 1.14.0/Lark 1.3.1: supported algebraic examples parse; matrix and `\\ce` chemistry markup fail; `x/y/z` becomes `x/(y*z)`, so backend defaults do not define project semantics. No production parser selected. The full alternatives test is included in the 65-passing final suite. | **Satisfied as a bounded alternatives assessment, not a parser accuracy benchmark.** Production selection remains deferred; the deterministic candidate/constraint baseline remains the current direction. |
| **M0_5 — Canonical composition qualification** | `test_notation_composition_contract.py` tests standalone, paragraph, list-item and table-cell contexts, including actual P2 SourceAddress lineage | **Passed on run #767.** The final suite verifies one complete Equation, exact owner chain, source-address uniqueness, one-time inventory consumption and serialization/reload. A parametrized integration-style test uses an actual captured P2 SourceAddress in each of the four owner contexts. | **Satisfied for complete-source-span composition qualification.** Partial-span splitting/replacement is explicitly outside this M.0 qualification and remains post-M.0 implementation work. |

## Corpus and oracle boundary

The generator reads only `controlled_suite.json`. The separate oracle is loaded only after normal admission, P1 capture, archive reload, P2 indexing and baseline mapping. It records family, owner context, expected outcome, pair identity and source-evidence selectors.

The original two-page mixed-layout case remains a capture smoke test. The 21 adversarial cases are:
- fraction positive, competing bars and underline negative control;
- raised script and raised prose-footnote ambiguity;
- inline paragraph, worked list-item and table-cell expressions;
- arithmetic precedence;
- vector radical and radicand;
- quantity/unit;
- chemical reaction text;
- bracketed matrix ambiguity; and
- centered ordinary prose versus centered display equation;
- subtraction versus fraction-bar controls and nested delimiters;
- limit notation with a lowered condition;
- vector-arrow versus diagram-arrow ambiguity and a checkmark negative control; and
- chemical charge scripts.

Expected notation outcomes are not asserted by the current mapper. They become recognition oracles only when Stage 4_M recognition/composition exists.

## P1/P2 evidence ledger

For each independent selector, the integration test matches by observation kind and captured text/component attributes, then verifies that the actual P2 identity key exists in the freshly built source index. It records the exact `evidence_location` and `nested_path`; no P2 identity is inferred from a generator element ID.

The workflow publishes:
- `notation-m0-generated-pdfs`: generated PDFs, generation manifest and JSON Schema;
- `notation-m0-source-evidence-ledger`: actual P1/P2 observation references resolved by the integration run.

The current-run ledger was downloaded and inspected. The integration test resolves every selector and compares its actual P2 identity, archive ID, source-index digest, evidence location and nested path against the committed baseline.

## Recognition-alternatives conclusion

Keep the V1 deterministic candidate/constraint baseline as the production direction, but describe it as a narrow evidence-backed candidate recognizer, not a complete mathematical parser. SymPy Lark is a differential oracle for its accepted TeX subset only. The custom LaTeX parser is a trusted-source structure oracle. The research geometry reconstructor is useful for candidate exploration, but its heuristic scores are not production claim evidence. Generalized or learned parsing remains deferred pending a held-out corpus and evidence/ambiguity/resource comparison.

## Canonical composition conclusion

The tests validate the canonical model's current owner rules and builder accounting for a complete source span per Equation:
- standalone Equation is a display root;
- paragraph/list-item/table-cell equations are inline content under the existing owner chain;
- each source address appears exactly once in the canonical graph;
- each inventoried source is marked consumed exactly once;
- the Equation is complete and has no equation-fragment children; and
- the document round-trips through Pydantic validation.

This is not qualification of partial text-span splitting, global equation recognition, display-layout inference or production Stage 4_M composition.

## Current-head final verification — run #768

**Result:** GitHub Actions completed successfully on the exact branch head `fa446cd7b5585791ad11337b647d2982a102d744`. Run #767 qualified the implementation commit; run #768 reran the complete workflow after the documentation update, so the recorded closure applies to the final branch head.

| Step | Result |
|---|---:|
| Generator unit tests | 10 passed |
| JSON generation CLI and schema publication | Passed |
| Generated-corpus P1/P2 integration | 1 passed |
| Source-evidence ledger publication | Passed |
| Slow AP Physics real-PDF capture smoke | 1 passed |
| Notation evidence, relationships, alternatives and composition | 65 passed |
| Overall workflow | **Success** |

The final pytest step emitted one non-blocking warning: the optional FastMCP import is incompatible with the installed MCP package API, so the project falls back to `MCPServer`. GitHub Actions also emitted a Node.js 20 deprecation warning for the workflow's actions. Neither warning caused a test failure; both should be handled as separate maintenance items.

The current-run artifacts were downloaded:
- `notation-m0-generated-pdfs`: 22 PDFs, generation manifest and JSON Schema.
- `notation-m0-source-evidence-ledger`: 69 actual P1/P2 evidence records.

The evidence ledger was inspected. The integration test verified every selector against actual P2 observations and the committed golden baseline. There are no missing archive IDs, source-index digests or evidence locations; all drawing-component records have typed nested paths.

## M.0 disposition and explicit boundaries

**M.0 is closed** under the contract and exit criteria in Part 25. Closure is recorded against branch head `fa446cd7b5585791ad11337b647d2982a102d744`, whose full GitHub Actions run #768 completed successfully. This is not a claim that Stage 4_M has a production mathematical recognizer.

Remaining boundaries are intentionally preserved:
- The corpus has six multi-case control groups and six singleton exploratory groups; it is not a fully pair-matched benchmark for every notation family.
- The alternatives assessment is bounded and does not establish comparative parser accuracy or select a production parser.
- The deterministic candidate/constraint baseline remains the current direction; generalized/learned parsing is deferred.
- Composition is qualified for complete source spans across standalone, paragraph, list-item and table-cell ownership. Partial-span splitting/replacement is not implemented or claimed.
- Mathematical recognition accuracy, display-layout inference, renderer equivalence and textbook-table certification remain outside M.0.

The final-head run #768 repeated the complete workflow successfully: 10 generator unit tests, the CLI/schema exercise, generated-corpus P1/P2 integration, the real-PDF smoke, and 65 notation/evidence/relationship/alternatives/composition tests all passed. The parser-alternative and four-owner composition tests are included in that final 65-test suite. The generated P1/P2 evidence baseline is reviewed and pinned. These satisfy the M.0 exit rule without weakening assertions or converting unresolved cases into false positives.


## Observed P1/P2 evidence qualification (runs #730 and #731)

The expanded 22-case suite ran twice through the generated-corpus integration. Both runs passed and produced identical source-reference identities:

- 69 evidence records across 22 generated PDFs;
- 62 distinct P2 parent source identities;
- 69 unique derived spatial-observation IDs;
- all 69 records had an archived evidence location;
- every drawing-component record had a typed nested path;
- all 22 cases had actual source observations; and
- the second run reproduced the first run's P2 identities, observation IDs, archive IDs, source-index digests, evidence-location paths and nested paths exactly.

Repeated P2 parent identities are intentional: one captured drawing observation can contain multiple drawing components. The components have distinct nested paths and distinct derived observation IDs; they are not duplicate source observations.

The reviewed baseline is committed as `tests/fixtures/notation_pdf_generator/expected_source_evidence.json.gz`. The generated-corpus integration test now compares each current case's archive ID, source-index digest, P2 identity, evidence location and nested path against this baseline. This promotes the actual observations—not generator element IDs—into a repeatable source-evidence oracle.
