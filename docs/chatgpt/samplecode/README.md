# HCDM sample code

This directory contains an isolated prototype of the Hierarchical Canonical Document Model. It is not imported by production code and is not a production-ready replacement for `src/learning_platform/pipeline/document`.

- `hcdm/core/`: format-neutral model, evidence contracts, reconciliation, validation, and orchestration.
- `hcdm/adapters/`: format-specific adapter examples (PyMuPDF, python-docx, HTML).
- `gates/`: staged implementation and qualification requirements.
- `tests/`: prototype contract smoke tests.

Run from this directory with `python -m unittest discover -s tests -v`. Optional adapter dependencies are lazy-imported. Passing these tests does not qualify adapter fidelity or production migration.

The initial adapters are intentionally skeletal: the PDF example does not bridge to the existing PDF pipeline; DOCX and HTML examples are lossy. Expand only through the documented gates.
