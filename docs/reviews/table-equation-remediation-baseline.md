# Table and Equation Remediation Baseline

## Baseline identity

- Prompt starting revision: `5ebb3d2eb4b66a45b6212e215e6cdaec923b833a`
- Current revision: `7b5587c4fcd7e9c7fd14a904997450f3f3a1fd40`
- Branch: `feat/pdf-extraction-integrity-reconstruction`
- Baseline date: 2026-11-28
- Working tree: clean before this report; the recommendations ledger contains the planned execution entry.
- Python command prefix: `PYTHONDONTWRITEBYTECODE=1 uv run --frozen`

The current revision is a descendant of the requested starting revision. The
fixture corpus also changed between historical checkpoints. A same-selection
parent comparison was run in an isolated worktree; OCR model availability
differed there, so the comparison is useful for failure presence and absence
but not for attributing OCR-sensitive outcomes without an environment match.

## Current test results

### Full configured suite

Command:

```text
PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=no -p no:cacheprovider
```

Result:

```text
36 failed, 1607 passed, 15 skipped, 12 deselected, 14 warnings
```

Duration: approximately 194 seconds.

### Focused table, math, extraction, and verification suite

Command:

```text
PYTHONDONTWRITEBYTECODE=1 uv run --frozen pytest -q --tb=short -p no:cacheprovider \
  tests/unit/test_table_topology.py \
  tests/unit/test_table_typing.py \
  tests/unit/test_table_contract.py \
  tests/unit/test_table_verify.py \
  tests/unit/test_synth_table_e2e.py \
  tests/unit/test_math_helper.py \
  tests/unit/test_merged_assembly.py \
  tests/unit/test_script_fragment_join.py \
  tests/unit/test_table_x_equations.py \
  tests/unit/test_document_extraction.py \
  tests/unit/test_extraction_loop.py \
  tests/unit/test_completeness.py \
  tests/unit/test_verification.py
```

Result:

```text
22 failed, 123 passed, 7 warnings
```

## Production call graph

The two active page-processing paths currently converge on the following
sequence:

```text
PDF page
  -> capture_page()
  -> segment_page()
  -> detect_page()
  -> resolve_page()
  -> verify_layout()
  -> emit_nodes()
  -> canonical assembly / persistence / completeness
```

`extract_page_layout()` additionally runs a bounded repair loop after the
initial verification. `_process_unit_pages()` processes pages concurrently,
persists the layout and extraction archive, and does not use the repair-loop
entry point.

Within `resolve_page()`, table regions are detected and table text is folded
before `_attach_table_topologies()` is called. The topology is attached to
blocks and serialized, but canonical table construction still reads legacy
cell/grid fields in important paths. Native table observations are passed to
the topology adapter when available.

Mathematical content is assembled during segmentation/resolution, tokenized by
`math_helper.tokenize()`, reconstructed by `math_reconstruction`, and emitted
through table-cell and standalone equation paths. The reconstruction result
contains accounting metadata, but the parser ownership and source-provenance
contract still require stricter production-path verification.

## Current information-loss boundaries

1. Native table observations are adapted to topology, while legacy grids still
   determine important logical-cell and span behavior.
2. Native candidate association previously used a first matching overlap
   candidate; the current checkpoint now ranks geometry/dimension evidence and
   leaves equal matches unresolved.
3. Compatibility grid adaptation synthesizes physical cells without native
   source references, so compatibility evidence can be confused with source
   observation unless downstream status is preserved.
4. Topology validation checks bounds and overlap but does not yet make every
   grid coordinate and every physical observation carry an exhaustive
   disposition.
5. Canonical emission and topology metadata can represent two different table
   structures when projection logic and legacy fields disagree.
6. Header promotion and row filtering require explicit source-to-canonical row
   mappings to avoid coordinate shifts and invalid rowspan continuity.
7. `math_helper.tokenize()` now consumes `Span.provenance` references and
   transformation IDs, but capture-path coverage remains incomplete.
8. Parser-created mathematical ownership is annotated after parsing and must be
   made parser-native rather than text-match based.
9. Native character geometry, word fallback geometry, and span subdivision are
   not yet represented as a uniformly auditable geometry-authority contract.
10. The full miss ledger and completeness report must be proven to account for
    all table cells and equation tokens through production emission.

## Current failure inventory

| Cluster | Tests | Current status |
| --- | ---: | --- |
| Table extraction, transcription, topology, and verification | 17 | Observed; branch causality and root causes require parent comparison and source inspection. |
| Math assembly and table-cell equations | 12 | Observed; includes source-selector misses, geometry/bar admission, ordering, and conservation failures. |
| Figure and page layout | 4 | Observed; requires separate image/drawing ownership investigation. |
| Render pins | 2 | Observed behavior drift; pins remain unchanged pending source evidence. |
| Script fragment joining | 1 | Observed; requires source geometry and fragment ownership investigation. |
| **Total** | **36** | **Not ready.** |

### Parent comparison

The same focused failure selection at `5ebb3d2` produced `39 failed, 50
passed, 6 warnings`. The parent worktree had to create a fresh virtual
environment and could not obtain RapidOCR detector weights, so OCR-sensitive
failures are environment-qualified. The current branch removes or improves
multiple parent failures, but fixture deletion and environment differences
prevent using the aggregate delta as a complete regression classification.

The focused run additionally exposed the inferred-grid shape and fixture-count
contract failures that are included in the table cluster above.

## Source corpus available for qualification

The following read-only source evidence is available under `~/Downloads/Adhu`:

| Source | Pages | SHA-256 |
| --- | ---: | --- |
| `AP-physics1/mrbigler/Notes-Physics-1.pdf` | 627 | `a25de16121d47e74d27a2cecd801b7ca8c2b1b3dd1ffa23eccf4c443a82a37bf` |
| `AP-physics1/rosephysics/AP_Physics_1_Review2.pdf` | 18 | `a5499f0552217eba31e9182d59173cde0215895374d536bf65cee3ec6e053102` |
| `AP-physics1/mrbigler/A1_AP Physics 1 Equation Tables.pdf` | 2 | `920b661f9bbd1cec0364a47bd7c58afa8cacacfd44365259af35fee6782f9436` |

Additional chemistry, precalculus, physics, table, and mixed-layout PDFs are
available in the same corpus. Source files will remain outside the repository
unless a specific fixture is copied with provenance and licensing notes.

## Finding verification plan

The following classifications are provisional until the same focused failure
selection is run at the parent revision:

| ID group | Initial status | Verification action |
| --- | --- | --- |
| T-01 | Partially reproduced | Prove both runner paths invoke one authoritative topology stage. |
| T-02 | Reproduced capability limitation | Confirm native capture does not establish merge facts; preserve this as an explicit limitation. |
| T-03/T-04 | Open | Add exhaustive state and coordinate-accounting probes. |
| T-05 | Partially addressed | Compare candidate retention, promotion, and rejection behavior for borderless tables. |
| T-06/T-07 | Reproduced risk | Trace source-row mappings and filtered-row span projection. |
| T-08 | Reproduced and corrected locally | Native matching now uses deterministic geometry/dimension ranking; add runner-level competing-candidate coverage. |
| E-01 | Reproduced and corrected locally | Real-`Span` tokenizer test now proves `Span.provenance` and transformation propagation. |
| E-02 | Reproduced risk | Trace parser consumption and remove ownership dependence on post-parse text matching. |
| E-03/E-04 | Partially addressed/open | Audit unsupported constructs and centralize symbol semantics. |
| E-05 | Partially addressed | Prove all non-success outcomes enter the miss ledger. |
| E-06 | Open | Audit native character, word, and inferred span geometry authority. |
| C-01 | Partially addressed | Require physical and logical cell dispositions in completeness. |
| C-02 | Reproduced risk | Add runner-level integration tests for all evidence and emission contracts. |

## Gate G0 decision

**G0: PASS WITH IMPLEMENTATION BLOCKERS DOCUMENTED.**

The current baseline, production call graph, source evidence, parent
comparison, and finding map are recorded. Implementation may proceed through
the gated sequence in the remediation plan. The readiness decision remains
`NOT READY` until failure classifications and later gates are complete.
