# HCDM — Hierarchical Canonical Document Model

This is an isolated, executable-oriented architecture scaffold for `learning_platform`.
It is deliberately separate from `src/learning_platform` and does not change production
behavior, dependencies, schemas, or existing qualification results.

## Architecture decision

**The canonical document model and pipeline are generic; adapters are format-specific.**

- `core/` owns format-neutral contracts, hierarchy, relationships, provenance, validation,
  normalization orchestration, and source-to-canonical reconciliation.
- `adapters/` own format-specific acquisition and interpretation: PyMuPDF/PDF, DOCX,
  HTML, and future formats.
- `gates/` define independent qualification boundaries. Luna can implement and qualify
  one gate at a time.
- `tests/` exercise generic contracts and adapter-specific fidelity separately.

The adapter may expose native format concepts as source evidence, but must not leak its
library-specific types into the canonical model.

## Important distinction

HCDM is a canonical projection over immutable source evidence. It does **not** replace
the existing `DocumentExtraction`, `PageExtraction`, `SourceReference`, `PageLayout`,
table topology, `CompletenessReport`, or archive contracts in the current pipeline.
The current PDF pipeline remains the behavioral reference until explicit migration
approval and parity evidence exist.

## Package map

```text
hcdm/
  core/
    model.py             Recursive canonical node + metadata
    evidence.py          Immutable source evidence and provenance
    relationships.py     Non-containment relationships
    contracts.py         Adapter and pipeline protocols
    reconcile.py         Exactly-once source disposition validation
    pipeline.py          Format-neutral orchestration
    validation.py        Structural and referential validation
  adapters/
    base.py              Adapter base and shared adapter result
    pdf/
      pymupdf_adapter.py  PDF-specific capture and interpretation boundary
    docx/
      python_docx_adapter.py
    html/
      html_adapter.py
  gates/
    gate_0_contracts.md
    gate_1_html_docx.md
    gate_2_pdf_native.md
    gate_3_tables.md
    gate_4_reconciliation.md
    gate_5_migration.md
  tests/
    test_core_model.py
    test_reconciliation.py
```

## Run the dependency-free core tests

```bash
python -m unittest discover -s tests -v
```

The adapters import optional libraries lazily. Install only the relevant extras when
implementing an adapter (`pymupdf`, `python-docx`, etc.). No dependency declaration is
added here because the repository's dependency policy must be checked by Luna first.

## Non-goals

- No production import or caller changes.
- No replacement of existing PDF detection/resolve/emit/table logic.
- No automatic header/title classification from position, occupancy, or appearance.
- No geometry-only ownership.
- No synthetic ordinary-flow assignment to hide missing ownership.
- No claim of nested/cross-page/scanned/shaded table success without independent fixtures.
- No OCR in the native PDF path. OCR remains a later, separately gated capability.
