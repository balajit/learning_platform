# 23 — Pipeline V1 P7: Corpus Qualification, Operational Readiness and Rollout

> **Decision update — 2026-12-08 (supersedes production rollout language below):** P7 is offline corpus qualification and acceptance only. There is no production deployment, production migration, shadow rollout, feature-flag rollout or rollback plan in this phase. Acceptance proves that the pipeline accounts for captured source content and produces structurally valid, faithful canonical representations without data loss or malformed output. Qualification must be capability-specific and based on independently adjudicated fixtures, including text, tables, figures/images, notation, page layout, relationships, source accounting, serialization/reload and deterministic behavior where applicable. OCR is excluded; image-only/scanned content is assessed for evidence preservation, not OCR text recovery. The legacy implementation remains untouched until V1 has passed these gates; replacing it is a subsequent explicit activity. 

**Status:** Detailed implementation design — gated on P0–P6  
**Depends on:** Parts 15–22  
**Scope:** Independent adjudication, capability-specific quality measurement, profile qualification, staged deployment, rollback and reprocessing.

## 1. Objective

Prove that the pipeline performs reliably across the document archetypes it claims to support. P7 is not a final smoke test and not a single accuracy score. It qualifies capabilities and document profiles separately, with explicit false-acceptance, abstention, source-accounting and operational measures.

## 2. Proposed target files

```text
pipeline/v1/profiles/
  corpus_manifest.py
  fixture_loader.py
  adjudicated_truth.py
  evaluation_runner.py
  capability_metrics.py
  profile_qualification.py
  regression_report.py
pipeline/v1/observability/
  rollout_policy.py
  reprocessing_policy.py
  rollback_coordinator.py
  operational_readiness.py
```

Evaluation tooling may belong under `tests/` or a dedicated evaluation package depending on repository conventions; P0 must decide. Do not ship production runtime code just to hold test fixtures.

## 3. Corpus design

Stratify by:
- document type: textbook, guide, course pack, training manual, workbook, lab manual, slide deck, reference/specification;
- PDF characteristics: born-digital, scanned, hybrid, tagged/untagged, encrypted, malformed;
- page geometry: standard, mixed size, rotated, cropped, landscape, multi-column;
- structure: front matter, TOC, index, chapters, appendices, references, exercises, solutions;
- content family: text, tables, figures, vector diagrams, math, chemistry, links/outlines, footnotes;
- complexity: single-page, multi-page continuation, nested/mixed content, ambiguous/contradictory evidence;
- provider/runtime/configuration version.

Each fixture has source digest, license/retention status, expected capability profile, adjudication version and known ambiguity. Keep training/tuning fixtures separate from held-out qualification fixtures.

## 4. Ground truth and adjudication

- At least two independent reviewers for high-impact structure and navigation cases; adjudicate disagreements.
- Store source-addressed expected inventories, relationships, section boundaries, furniture roles and acceptable alternatives.
- Distinguish objectively observable source facts from semantic judgments.
- Record unknown/ambiguous cases as ambiguous; do not force a single label.
- Blind reviewers to system predictions where practical.
- Re-adjudicate when schema or interpretation policy changes.

## 5. Metrics

Report per capability and profile:
- source observation capture coverage;
- source-to-canonical disposition coverage;
- false acceptance rate for material claims;
- false rejection and abstention rate;
- table topology/ownership correctness;
- figure component/caption association correctness;
- notation token/structure correctness;
- furniture false suppression and missed-furniture rates;
- section boundary precision/recall;
- TOC/index/native link endpoint resolution precision and unresolved rate;
- cross-page continuation precision/recall;
- canonical graph validity and reading-order violations;
- archive/canonical reload and digest failures;
- latency, throughput, memory peak, worker failures and retry rate.

Do not collapse metrics into a universal confidence score. Optimize high-impact false acceptance separately from abstention.

## 6. Qualification profiles

Define explicit profiles such as:
- text-first study guide;
- structured textbook;
- technical/scientific material;
- table-rich workbook;
- navigation-rich reference manual;
- mixed-content course pack.

Each profile declares mandatory and optional facets, acceptable unresolved outcomes, minimum evidence coverage and consumer capabilities. A document can be certified for text structure but not for table topology or navigation. Store capability outcomes independently.

## 7. Rollout

1. Offline replay against frozen corpus.
2. Shadow execution against real processing runs; no publication.
3. Internal opt-in pilot with artifact inspection and failure triage.
4. Limited profile-specific publication behind a feature/version gate.
5. Gradual expansion by document archetype and provider/runtime profile.
6. Legacy read-path retirement only after consumer compatibility and snapshot migration criteria pass.

Use explicit rollout cohort, version pinning, error budgets and stop conditions. Never change output schema or quality semantics silently in place.

## 8. Rollback and reprocessing

- Keep immutable prior artifacts and published snapshot references.
- Roll back by selecting a previously certified snapshot/run under existing publication controls; do not rewrite archive history.
- New code/config/provider versions create new derived artifacts and processing identities.
- Define whether reprocessing is opt-in, automatic on new upload, or scheduled by profile.
- Preserve Book revisions and learner progress references; canonical reprocessing must not silently mutate downstream identities.
- Quarantine documents that exceed resource budgets or trigger repeated failures.

## 9. Quality gates

- Held-out corpus and adjudication process are independent from tuning.
- Each profile's mandatory capabilities meet pre-agreed thresholds.
- False acceptance for high-impact structural/navigation claims is bounded.
- Abstention and unresolved findings are measured, not hidden.
- Source inventory accounting and artifact integrity pass.
- Multi-worker output is deterministic for the same processing identity.
- Operational throughput and memory remain within declared budgets.
- Rollback and reprocessing have been exercised in staging.
- Consumer and publication contracts pass under production-like authorization.

## 10. Exit criteria

P7 exits only when every published profile has a named qualified corpus, adjudication method, measured capability results, operational limits, rollout policy and tested rollback/reprocessing plan. "Supports PDFs" is not an acceptable qualification statement.
