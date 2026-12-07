# PyMuPDF 2.2 Upgrade — Adversarial Source Review

**Review date:** 2026-12-06
**Review scope:** Production source, scripts, dependency metadata, and lockfile only. Tests and fixtures were excluded as requested.
**Review basis:** Local worktree at `2d5e68b`; this branch reports 14 commits behind its upstream. The review does not include those upstream commits.

## Executive assessment

The necessary PyMuPDF migration is small in concept: declare PyMuPDF 2.2, lock it, use the canonical `pymupdf` module instead of the deprecated `fitz` module, and read the documented version attributes. The explicit `use_layout=False` on the strict-line and text table strategies is also justified by the requirement to preserve the existing native detection boundary.

The current source diff is broader than the package migration alone: it contains graph-reporting and pagewise-attachment behavior changes, plus formatter churn in the observation scripts. The owner has accepted the production behavior changes and reduced wheel coverage; the dependency is constrained to the 2.2 series. Formatter churn and outstanding full-suite qualification remain.

## Findings

### The package constraint was broader than the target series (resolved)

**Initial evidence:** `pyproject.toml:25` declared `pymupdf>=2.2.0`, while the lock pinned `pymupdf==2.2`.

The manifest could previously resolve a later major release after a lock refresh. The owner selected the 2.2 series as the supported range.

**Disposition:** `pyproject.toml` now declares `pymupdf>=2.2,<2.3`; `uv.lock` records the same root specifier and still resolves PyMuPDF 2.2.

### Platform wheel coverage is narrower than 1.28.2 (accepted)

**Evidence:** PyPI lists PyMuPDF 2.2 wheels for macOS ARM64, manylinux ARM64/x86_64, and Windows x86_64; its 1.28.2 release also listed macOS x86_64 and Windows ARM64 wheels. The current lock resolves `onnxruntime==1.32.0`, which has no macOS x86_64 wheel but does have Windows ARM64 wheels. PyMuPDF itself has no Windows ARM64 wheel in 2.2, so the transitive ONNX wheel does not restore that platform's coverage.

**Owner disposition:** Accepted. The reduced wheel coverage is an accepted limitation; no additional platform-compatibility work was requested.

### Probe metadata references the 2.2 API series (closed by the version constraint)

**Initial evidence:** `scripts/explore_pymupdf_tables.py` records the runtime version dynamically but writes the probe policy’s `api_reference` as the fixed string “PyMuPDF 2.2 source and documentation.”

**Disposition:** The manifest now constrains the dependency to `>=2.2,<2.3`, so the fixed API reference is aligned with the permitted release series. No observation-schema change is needed.

### Unrelated production behavior changes (accepted by owner)

**Disposition:** Accepted for inclusion in the current change by the owner.

**Evidence:** `src/learning_platform/agentic_ops/reporting/scope.py` changes composite-key graph seeding. `src/learning_platform/pipeline/pagewise/attach.py` adds extraction-archive binding, and `src/learning_platform/pipeline/pagewise/nodes.py` flattens/deduplicates persisted page nodes.

These changes do not perform the PyMuPDF import/API migration or preserve a PyMuPDF-specific invariant. The owner has explicitly accepted their inclusion; no further separation or rollback action is requested.

### P3 — Formatting churn obscures the script migration

**Classification:** Out of scope for the minimal patch

**Evidence:** The current diffs for `scripts/explore_pymupdf_tables.py` and `scripts/export_pymupdf_observations.py` are substantially larger than their semantic import/version changes because the files were reformatted.

This style-only churn is not necessary for PyMuPDF 2.2 and makes it harder to verify that capture behavior and historical schemas stayed stable.

**Recommendation:** Reduce these files to the required import, version-attribute, and evidence-reference changes when the owner prepares the final minimal patch. Keep existing observation artifacts unchanged.

## Minimal change set

The smallest defensible upgrade consists of:

1. The PyMuPDF version constraint and a valid `uv.lock` resolution.
2. First-party imports using `pymupdf` (an internal `as fitz` alias is acceptable where it avoids unrelated identifier churn).
3. Version metadata using `pymupdf_version` and `mupdf_version`.

No separate direct dependency on `pymupdf-layout` is needed for the package migration. Adoption of layout/LLM output as production authority is deferred until a separate source-evidence review and owner authorization.

## Source references

- [PyMuPDF 2.2 change log](https://pymupdf.readthedocs.io/en/latest/changes.html) — 2.0 bundle/default-layout changes and 2.2 fixes.
- [PyMuPDF `Page.find_tables` API](https://pymupdf.readthedocs.io/en/latest/page.html#Page.find_tables) — `use_layout` behavior.
- [PyMuPDF 2.2 on PyPI](https://pypi.org/project/pymupdf/2.2/) — release metadata, dependencies, and available artifacts.
- [PyMuPDF 1.28.2 on PyPI](https://pypi.org/project/pymupdf/1.28.2/) — prior release artifacts used for the platform comparison.

**Review disposition:** The owner resolved the version-range concern, accepted the wheel-coverage limitation, and accepted inclusion of the unrelated production behavior changes. Formatter churn remains outside the smallest defensible patch, and full-suite qualification remains outstanding. **Owner disposition:** The native-census concern was withdrawn because no behavior or test impact was demonstrated; the associated code change and regression test were reverted.
