# 26 — Pipeline V1 P4 Stage 4_M.0 Qualification Progress

**Branch:** `feat/dev_canonical_model_impl_p4`  
**Date:** 2026-12-14  
**Status:** In progress — do not mark M.0 complete until current-head tests and evidence-ledger review pass.

## Executive disposition

The M.0 contract decisions are recorded in Part 25. The five-item qualification workstream is separate. Expected notation outcomes are future Stage 4_M oracles; current P1/P2 tests do not claim mathematical recognition.

## M.0 work items

| Work item | Artifacts now on branch | Current status | Exit evidence still required |
|---|---|---|---|
| **M0_1 — Validate test infrastructure** | `.github/workflows/ci.yml` runs generator unit tests, JSON generation CLI/schema output, generated-corpus P1/P2 integration, slow real-PDF smoke and notation evidence/relationship tests | Workflow established. Run #716 exposed a stale suite-ID assertion (fixed in `207f31b`) and run #722 exposed a document-worker shutdown race. The worker now exits immediately after its result and completion marker are durably published. Run #729 has passed generator unit tests, CLI/schema generation and generated-corpus integration; its real-PDF smoke is running with an explicit 2 GB document-worker budget. Run #730 is exercising the expanded 22-case suite. | Current-head Actions run succeeds end-to-end, including slow real-PDF and composition tests. |
| **M0_2 — Build adversarial notation corpus** | `controlled_suite.json` has 22 generated cases; `expected_results.json` is separate | Authored. Cases cover fraction/competing bars/underline/minus, script/footnote, paragraph/list/table owners, precedence, radical/checkmark, quantity/unit, chemical reaction/charge, matrix ambiguity, nested delimiters, limits, vector-arrow ambiguity and centered-text/display-equation controls. | Generator and integration tests pass for every case; inspect missing glyph/span or generation outcomes and revise fixture/oracle before acceptance. |
| **M0_3 — Establish evidence qualification** | `test_notation_pdf_generator_e2e.py` resolves evidence selectors against actual P2-backed spatial observations and writes `source_evidence_ledger.json`; workflow uploads the ledger | Harness authored and executed on the 16-case pre-expansion suite. Run #728 produced 52 evidence records across 16 cases, with 49 distinct P2 parent identities and 52 unique observation IDs. All evidence locations were present; every drawing-component observation had a nested path. A separate run #729 reproduced all 52 observation IDs, P2 keys, evidence paths and nested locators exactly; archive IDs and source-index digests were also stable. The 22-case run #730 is the final expanded-corpus ledger still pending. The harness never guesses P1/P2 IDs from generator element IDs. | Download/review the current-run ledger; verify each oracle selector resolves to the intended actual observation and inspect its archive location/nested path. Only then promote fixed P2 references into a golden oracle. |
| **M0_4 — Evaluate recognition alternatives** | `notation-recognition-alternatives-evaluation-20261214.md`; `tests/unit/test_notation_recognition_alternatives.py` | Source-code comparison completed. SymPy 1.14.0/Lark 1.3.1 was exercised locally: supported algebraic examples parse; matrix and `\\ce` chemistry markup fail; `x/y/z` becomes `x/(y*z)`, so backend defaults do not define project semantics. No production parser selected. | The repository comparison test is now included in the workflow's final unit-test step (configured to run even if the slow smoke fails). Record its result. This is a bounded alternatives assessment, not a parser accuracy benchmark. |
| **M0_5 — Canonical composition qualification** | `test_notation_composition_contract.py` tests standalone, paragraph, list-item and table-cell contexts, including actual P2 SourceAddress lineage | Tests authored for one complete Equation, exact owner chain, source-address uniqueness, one-time inventory consumption and serialization/reload. A parametrized integration-style test uses an actual captured P2 SourceAddress in each owner context. | The repository workflow now includes the composition tests in its final unit-test step (configured to run even if the slow smoke fails). Current-head execution must pass. The current qualification uses complete captured source spans; partial-span splitting/replacement is not implemented or claimed. |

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

Review this ledger before promoting any actual observation ID to a checked-in expected reference.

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

## Required final verification

1. Check the latest Actions run for the exact branch head.
2. Confirm generator unit tests and JSON generation CLI/schema output pass.
3. Confirm every generated case traverses admission → P1 capture → archive reload → P2 index → mapper → spatial map.
4. Download and inspect both workflow artifacts; verify every evidence selector resolves to the intended actual observation.
5. Confirm the slow AP Physics real-PDF capture smoke passes.
6. Confirm notation evidence/relationship, parser-alternative and four-owner composition tests pass.
7. Record the exact passing commit SHA and any cases that remain ambiguous, unsupported or unavailable.

**M.0 exit rule:** do not declare M.0 complete until all five work items have passing execution evidence and the generated P1/P2 ledger has been reviewed. If any item fails, fix it and rerun; do not weaken assertions or convert unresolved cases into false positives.


## Observed 16-case P1/P2 evidence qualification (runs #728 and #729)

The 16-case suite ran twice through the generated-corpus integration. Both runs passed and produced byte-for-byte stable source-reference identities:

- 52 evidence records across 16 generated PDFs;
- 49 distinct P2 parent source identities;
- 52 unique derived spatial-observation IDs;
- all 52 records had an archived evidence location;
- all drawing-component records had a typed nested path;
- all 16 case PDFs mapped to their own source hash; and
- the second run reproduced the first run's observation IDs, P2 identity keys, evidence-location paths and nested paths exactly. Archive IDs and source-index digests were stable too.

Repeated P2 parent identities are intentional: one captured drawing observation can contain multiple drawing components. The components have distinct nested paths and distinct derived observation IDs; they are not duplicate source observations. This is precisely why the nested locator is required.

This is a successful interim evidence qualification for the original 16-case corpus. The suite has since grown to 22 cases; final M0_3 acceptance requires the 22-case run's ledger to pass the same checks and be reviewed.
