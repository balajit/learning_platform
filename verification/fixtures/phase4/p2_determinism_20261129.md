# P2 Determinism Evidence — 2026-11-29

## Repeated production verification run

Fixture: `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`.

Command:

```text
.venv/bin/python - <<'PY'
from learning_platform.verification.dual_emit import run_pipeline_pages
first = run_pipeline_pages(path, list(range(1, 19)))
second = run_pipeline_pages(path, list(range(1, 19)))
assert first == second
PY
```

## Result

- Pages in first run: `18`
- Pages in second run: `18`
- Canonical nodes: `258`
- First normalized JSON SHA-256: `e5da866699e3c32e0cb7275e011cfd6307f36d9ee97a77b0169ea396b53b5e07`
- Second normalized JSON SHA-256: `e5da866699e3c32e0cb7275e011cfd6307f36d9ee97a77b0169ea396b53b5e07`
- Equality result: `True`

The comparison used sorted JSON keys and compact separators. No substantive output fields were excluded. Existing focused determinism coverage also remains green in `tests/unit/test_verification.py` and `tests/unit/test_table_topology.py`.

## Gate decision

The repeated-run determinism gate passes for the 18-page production verification path, including OCR-enabled pages and canonical output.
