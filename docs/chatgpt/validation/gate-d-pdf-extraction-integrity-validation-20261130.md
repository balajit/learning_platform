# Gate D — PDF Extraction Integrity Validation

**Date:** 2026-11-30
**Branch:** `feat/pdf-extraction-integrity-post-implementation`
**Gate:** D — reproducibility and supported scope
**Authorized findings:** PIR-11 and PIR-12

## 1. Scope and closure decision

Gate D was explicitly authorized after Gate C approval. This gate covered deterministic effective configuration identity, archive manifest reproducibility, secret/path exclusion, and bounded supported-PDF scope classification. Gate E was excluded and was not started.

**Closure decision: VERIFIED and owner-approved for the authorized Gate D exit condition.** Effective behavior-affecting configuration is persisted in deterministic archive manifests, configuration mutations change manifest identity, archive reload preserves it, and unsupported/unqualified PDF classes have explicit non-success dispositions.

## 2. Completion inventory

| ID | Requirement | Provenance | Status | Evidence |
|---|---|---|---|---|
| D-01 | Persist normalized effective limits and strategy/configuration identity | ORIGINAL_REQUIREMENT / PIR-11 | VERIFIED | Effective configuration archive-binding test and manifest model |
| D-02 | Configuration mutation changes manifest identity | ORIGINAL_REQUIREMENT / PIR-11 | VERIFIED | `test_effective_configuration_changes_manifest_identity_without_secrets_or_paths` |
| D-03 | Archive configuration is deterministic and reloadable | ORIGINAL_REQUIREMENT / PIR-11 | VERIFIED | Archive determinism, write/reload, and effective configuration tests |
| D-04 | Exclude secrets, absolute paths, and transient nondeterministic values | ORIGINAL_REQUIREMENT / PIR-11 | VERIFIED for exercised manifest fields | Manifest test asserts path/secret exclusion and normalized source filename |
| D-05 | Classify supported and unsupported PDF scope explicitly | ORIGINAL_REQUIREMENT / PIR-12 | VERIFIED for bounded matrix | `gate_d_supported_pdf_matrix.json` |
| D-06 | Preserve non-success disposition for unsupported/unqualified content | ORIGINAL_REQUIREMENT / PIR-12 | VERIFIED by scope contract and prior completeness gates | Matrix classifications and Gate A–C fail-closed outcomes |
| D-07 | Complete Gate D qualification population | DERIVED_REQUIREMENT | VERIFIED | `gate_d_full_current.txt`; 1,815 passed, 9 skipped, 14 warnings, 0 failed |

## 3. Implemented behavior

### PIR-11 — Effective configuration

- Archive binding now persists a normalized `effective-extraction-configuration.v1` payload.
- The payload includes configured limits, resolved table limits, table strategies, OCR provider/version/policy/render metadata, algorithm versions, and Python runtime identity.
- Manifest identity changes when behavior-affecting configuration changes.
- Source filenames are normalized to basenames; absolute paths and secrets are not included.
- Archive write/reload preserves the manifest configuration deterministically.

### PIR-12 — Supported PDF matrix

- Added a machine-readable supported-PDF scope matrix covering native text, image-only/OCR, blank/empty OCR, malformed/truncated, encrypted/credentialed, tagged/structured, signed, XFA/form-heavy, unusual color/transparency, embedded-file, and large-object-graph classes.
- Qualified native and bounded image/OCR paths are distinguished from unresolved and unqualified classes.
- No new success claims are made for unsupported or unqualified table/OCR/PDF classes.

## 4. Qualification evidence

### Focused Gate D population

```text
pytest -o addopts='' -q tests/unit/test_document_extraction.py tests/unit/test_completeness.py tests/unit/test_pipeline_document.py tests/unit/test_extraction_resource_limits.py tests/unit/test_table_topology.py
```

Result: **255 passed, 1 skipped, 6 warnings**.

### Complete population

```text
DATABASE_URL=postgresql+asyncpg://postgres_user:<local-test-password>@localhost:5433/learning_platform_testing pytest -o addopts='' -q
```

Result: **1,815 passed, 9 skipped, 14 warnings, 0 failed** in **314.83 seconds**.
Summary output: `verification/fixtures/phase4/pir0_20261129/gate_d_full_current.txt`
SHA-256: `6de5b9535914f0cc6ed86dc617c491955fb48e5c019fb878516584e6a965bc04`

## 5. Boundaries and next gate

- Gate D does not promote unsupported PDF classes or unqualified provider capabilities to success.
- Gate E current-head qualification, baseline comparison, serial/xdist equivalence, and status-record evidence remain outstanding and unauthorized.
- Owner approved Gate D and authorized Gate E on 2026-11-30. Gate E work may proceed within its plan.
- No commit or push was performed.
