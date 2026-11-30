# PyMuPDF Table Extraction Validation Report

## Scope and revision

This report qualifies the first-row merge and last-row duplication remediation for `tests/unit/fixtures/pdfs/a2_p16.pdf`. The repository `HEAD` during validation was `034eac9d716ccf017ed090ee87cc839ce936a932`; the remediation changes are uncommitted in the working tree.

## Required reproduction

The exact command completed successfully after remediation:

```text
uv run python pdfs/scripts/table_driver.py tests/unit/fixtures/pdfs/a2_p16.pdf output/a2_p16_view.html
tables: 3
table 0 [lattice] ... 3x3
table 1 [matrixed] ... 7x3
table 2 [matrixed] ... 6x2
total cells: 42, total fenced lines: 134
wrote output/a2_p16_view.html
```

The corrected HTML shows DD as seven separate rows, with `Name` followed by `alpha particle`, and one final `positron` row. FF shows six separate rows, with `Constant` followed by `mass of an electron` and one final `Curie (Ci)` row.

## Before/after canonical evidence

Before remediation, the canonical DD and FF row mapping was:

```text
DD: row 0 = Name + alpha particle; rows 1–5 = beta through positron; row 6 = duplicated positron
FF: row 0 = Constant + mass of an electron; rows 1–4 = proton through Curie; row 5 = duplicated Curie
```

After remediation, the canonical representations are:

```text
DD:
Name | Notation | Symbol
alpha particle | 42He or 42α | α
beta particle (electron) | -10e or -10β | β−
gamma radiation | 00γ | γ
neutron | 10n | n
proton | 11H or 11p | p
positron | +10e or +10β | β+

FF:
Constant | Value
mass of an electron (me) | 0.00055 amu
mass of a proton (mp) | 1.00728 amu
mass of a neutron (mn) | 1.00867 amu
Becquerel (Bq) | 1 disintegration/second
Curie (Ci) | 3.7 x 1010 Bq
```

The baseline intermediate and canonical evidence is retained in `verification/fixtures/phase4/table_row_defect_20261129/a2_p16_baseline.json`. Regression assertions use line text, bbox, row ID, and column ID rather than row text alone, so legitimate repeated text remains distinguishable.

## Test results

### New regression tests

```text
.venv/bin/pytest -q tests/unit/test_a2_p16_table_row_integrity.py
4 passed, 7 warnings
```

The tests cover the named regression-fixture dimensions and source ownership, first/final row separation, exact-once final-row content, lattice preservation, graph presence, page-level table independence despite reused row IDs, and a synthetic `pre_row` mapping case. The fixture identifiers are not product concepts. The synthetic mapping case does not establish source-backed two-tier-header support.

### Focused table and document tests

```text
.venv/bin/pytest -q tests/unit/test_a2_p16_table_row_integrity.py tests/unit/test_table_reconstruction_tdr.py tests/unit/test_table_topology.py tests/unit/test_table_regions.py tests/unit/test_table_typing.py
75 passed, 7 deselected, 7 warnings

.venv/bin/pytest -q tests/unit/test_completeness.py tests/unit/test_document_extraction.py tests/unit/test_extraction_resource_limits.py tests/unit/test_pipeline_document.py -m 'not slow and not server'
213 passed, 1 skipped, 6 warnings

.venv/bin/pytest -q tests/unit/test_table_topology.py tests/unit/test_table_ledger.py tests/unit/test_table_typing.py tests/unit/test_table_regions.py tests/unit/test_table_phase4_adversarial.py tests/unit/test_script_fragment_join.py tests/unit/test_table_operators.py
98 passed, 6 deselected, 6 warnings
```

### Fast non-server qualification

```text
.venv/bin/pytest -q -m 'not slow and not server'
1701 passed, 13 failed, 12 skipped, 79 deselected, 14 warnings
```

The 13 failures are all members of the previously approved residual 16-node set. The three prior merged-assembly failures are resolved; no new failure node was introduced. The full tier remains a bounded qualification with the pre-existing residual failures, not an all-green suite.

## Remaining limitations

The remediation does not change the existing unsupported nested/cross-page/shaded/no-stroke/scanned-image-only scope, OCR/provider limitations, or other approved residual failures. The intended semantics of the existing `pre_row` mapping remain unqualified; no claim of two-tier-header support is made without source-backed evidence. No page number, filename, fixture identifier, row count, or grid-row constant was added as production behavior.

## Status

The defect-specific acceptance criteria are **VERIFIED** for the reproduced fixture and qualified scope. At the time this report was first written, the changes were uncommitted. They were subsequently committed and pushed in `f33d92e52329bb6709c97a59123b035c2123d98d`; see the repository/evidence reconciliation below.

## Repository and evidence reconciliation (2026-11-30)

The test results above are historical results from the pre-commit validation run. The defect remediation was subsequently committed and pushed:

- Validation revision before the defect-fix commit: `034eac9d716ccf017ed090ee87cc839ce936a932`.
- Defect-fix commit: `f33d92e52329bb6709c97a59123b035c2123d98d`.
- Commit message: `fix(document): preserve matrixed table row ownership`.
- Branch: `feat/pdf-extraction-integrity-reconstruction`.

The commit operation is not a test rerun. Do not describe the repository changes as uncommitted, and do not imply that the listed tests were rerun at `f33d92e`.

### Subsequent adversarial-review disposition

The reproduced first-row merge and final-row duplication are **VERIFIED for the regression fixtures and reported test scope**. This is not full qualification of structural-row classification, `pre_row` semantics, or document-wide source ownership.

Three P1 follow-ups remain OPEN:

- **RV-08:** remove occupancy-only title-row inference; require explicit structural evidence and atomic metadata reconciliation.
- **RV-09:** require ownership-aware source-line admission; geometric containment alone is insufficient.
- **RV-10:** prove exactly-once source-to-canonical/flow/unresolved/failure disposition through archive reload and completeness.

See `table-extraction-remediation.md` and `docs/chatgpt/designs/table-structure-reconstruction-gap-review-20261129.md` §12 for full acceptance criteria. The 13 residual fast non-server failures remain as recorded in the historical run; they were not re-executed as part of the commit operation or this documentation review.
