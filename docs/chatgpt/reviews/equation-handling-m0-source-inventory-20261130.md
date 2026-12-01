# Scientific Equation Handling — M0 Source Inventory and Adversarial Disposition

**Date:** 2026-11-30
**Branch:** `feat/math-equation-handling`
**HEAD:** `ba91ef40f483a61f281749b73921ba1e19091e6d`
**Merge base with `main`:** `25afaaf08c7d7101c750af591b6b045ae55ba023`
**Working tree at M0 start:** clean
**Execution:** source/document inventory only; no tests were run and no production code changed.

## 1. Current assessment

The branch contains documentation-only equation work after the Gate F implementation branch. The repository has a nontrivial geometry-aware generic math reconstruction foundation, but no domain-aware chemistry, physics, or solved-problem implementation. EQ-001–EQ-007 remain requirements/design gaps, not completed features.

## 2. Production call graph

```text
run_pipeline
  -> _process_unit_pages
     -> capture_page
     -> segment_page(extraction_context)
     -> detect_page(ocr=None in native runner)
     -> resolve_page(extraction_context)
     -> verify_layout
        -> emit_nodes
           -> _equation_latex
              -> _math_reconstruction_result
                 -> reconstruct_equation
                    -> tokenize / parse_equation
  -> page persistence
  -> attach_book
     -> layouts_to_nodes / build_pages_and_units
     -> _archive_binding
     -> _production_document_flow
     -> verify_completeness
     -> CanonicalDocument and Book persistence
```

### Stage responsibilities

| Stage | Production symbols | Equation behavior | Evidence/risk |
|---|---|---|---|
| Capture | `extraction/capture.py::capture_page` | Captures native spans, chars, words, geometry, fonts, transformations | Source evidence and mapping status begin here. |
| Admission | `markers.py::has_math_evidence`, `has_equation_mark`, `is_display_math_line` | Routes lines toward prose/math/display paths | `DISPLAY_REL_OPS` and related rules are narrower than scientific arrow vocabulary. |
| Segmentation/detection | `segment.py`, `detect.py` | Assigns math flags, script roles, equation rows, and geometry | Mutable layout projections must not replace source evidence. |
| Resolution | `resolve.py::resolve_page` | Merges/reorders equation fragments and resolves layout | Row/column/table ownership boundaries must be preserved. |
| Verification | `verify.py::verify_layout` | Emits nodes and runs page checks | Harness checks geometry/content; no scientific correctness claim. |
| Reconstruction | `math_helper.py::tokenize`, `parse_equation`; `math_reconstruction.py::reconstruct_equation` | Creates generic MathToken/MathNode tree, LaTeX, status, token dispositions | Generic math typesetting foundation; chemistry/domain semantics absent. |
| Emission | `emit.py::emit_nodes`, `_equation_latex`, `_equation_node` | Emits Equation nodes or inline equation runs/table-cell metadata | LaTeX-first projection; nonempty LaTeX is not semantic proof. |
| Archive/completeness | `structure.py`, `completeness.py` | Persists evidence, source flow, reconstruction status, and certification | Must remain native-only; OCR is downstream. |
| Canonical/persistence | `models/document.py::Equation`, `book.py::EquationItem`, `BookAssembler` | Stores LaTeX, optional MathML, labels, metadata, equation references | Additive schema required before typed domain fields. |
| Downstream | `content_mapper.py`, `learning_unit.py`, `equation_association.py`, concept extractor, verification | API/UI/search/enrichment consume LaTeX/labels/metadata | Consumer assumptions must be inventoried before M1 persistence changes. |

## 3. Consumer inventory

| Consumer | Current contract | Compatibility risk |
|---|---|---|
| `models/document.py::Equation` | `latex`, `mathml`, `label`, `is_block`, `metadata` | No typed expression/domain structure; additive fields required. |
| `models/book.py::EquationItem` | LaTeX, label, bbox, metadata | Book projection must preserve existing clients. |
| `stages/book_assembler/assembler.py` | Maps canonical Equation to EquationItem | Renderer output is effectively the current downstream source. |
| `presentation/mappers/content_mapper.py` | Maps Equation to API/UI EquationNode | MathML/structured expression parity is not demonstrated. |
| `infrastructure/persistence/models/learning_unit.py` | `equations_json` references | Ordering and stable IDs must survive additive schema evolution. |
| `equation_association.py` | Equation label/metadata and adjacent paragraph | Enrichment association only; no scientific validation. |
| `concept_extractor/text_strategy.py` | Equation label/plain-text projection | Must not replace source-backed structure. |
| `verification/fidelity.py`, `verification/checks.py`, `verification/census.py` | LaTeX/text and equation counts/metadata | Need explicit status/structure assertions in later phases. |
| parser2 Docling adapters | May construct Equation from FormulaItem | Alternate path requires compatibility audit; no second source of truth. |

## 4. EQ-001–EQ-007 traceability

| Finding | Disposition | Exact source evidence | Current test gap |
|---|---|---|---|
| EQ-001 arrows | CONFIRMED | `markers.py::DISPLAY_REL_OPS`; `math_helper.py::_SYMBOL_REGISTRY`/`_CMD` | No comprehensive chemistry-arrow admission/parser/render matrix. |
| EQ-002 chemistry semantics | CONFIRMED | Generic MathToken/MathNode; untyped Equation; table-cell text fallback | No element/charge/phase/coefficient/reaction representation. |
| EQ-003 unsupported constructs | CONFIRMED | `math_reconstruction.py::_UNSUPPORTED_GLYPHS` narrow list | Unsupported scientific symbols can become generic atoms/fallback render. |
| EQ-004 worked problems | CONFIRMED | `tests/unit/test_fixture_prose_math.py`, `test_fixture_equations.py` | Preservation/counts tested; step relationships/correctness not tested. |
| EQ-005 MathML/canonical | CONFIRMED | `Equation.mathml` optional; emission is LaTeX-first | No demonstrated populated/validated MathML parity. |
| EQ-006 table/mixed ownership | CONFIRMED | `emit.py` cell equation/text paths | No typed mixed chemistry/reaction runs or cross-cell relations. |
| EQ-007 scientific correctness | CONFIRMED | Structural parser validation/token accounting only | No separate dimensional, atom/charge, algebraic, or solution-step validators. |

## 5. Existing test inventory

- Generic parser/token tests: `tests/unit/test_math_helper.py`.
- Equation/prose fixture preservation: `tests/unit/test_fixture_equations.py`, `tests/unit/test_fixture_prose_math.py`.
- Table equation ownership: `tests/unit/test_table_math_ownership.py`, `tests/unit/test_table_x_equations.py`.
- Extraction/provenance/archive: `tests/unit/test_document_extraction.py`, `tests/unit/test_completeness.py`.
- Rendering and verification: render pins plus `tests/unit/test_verification.py` and verification checks.

No M0 tests were run. The existing corpus does not establish chemistry, broad physics notation, solved-problem graph semantics, MathML parity, or domain validation.
