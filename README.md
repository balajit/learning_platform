# learning_platform Module

The `learning_platform` module provides document ingestion, pipeline processing,
knowledge extraction, and study-plan generation as a FastAPI sub-application.

## What This Module Owns

- Authenticated document upload and processing endpoints.
- Pipeline orchestration from parser -> normalizer -> enrichment -> unit,
  concept, graph, and sequence generation.
- Persistence of canonical document outputs and pipeline logs.
- Background poller for queued processing (`lp_document_process`).

## Canonical Document Workstream

The current canonical-document design baseline is maintained under [`docs/chatgpt/designs/canonical-document-assessment/`](docs/chatgpt/designs/canonical-document-assessment/README.md), with the normative proposed contract in [`docs/chatgpt/designs/canonical-document-contract-v1.md`](docs/chatgpt/designs/canonical-document-contract-v1.md). The assessment records current source behavior and architecture recommendations; the contract defines the proposed invariants. The contract is design-only and does not authorize implementation.

Project-wide engineering guidance is in [`AGENTS.md`](AGENTS.md) and [`docs/architecture/design-evolution-and-scope-discipline.md`](docs/architecture/design-evolution-and-scope-discipline.md).

## Evidence-Led Interpretation and Rendering

**Evidence establishes what the system can know. Rules guide what it should infer. Rendering communicates the best-supported interpretation without overstating certainty.**

The platform should help the learner as accurately as the available evidence allows. Preserve observed source content and distinguish uncertainty at the correct level: uncertainty about semantic meaning must not erase a well-supported geometric or structural relationship. Rules and heuristics should guide best-effort interpretation and improve presentation, not impose unnecessary proof burdens or reject useful, imperfectly understood content.

Keep hard invariants for genuine data integrity, provenance, security, and system safety. Treat interpretive rules as evidence-weighted guidance where the underlying facts are uncertain. Preserve source evidence, canonical interpretation, and display representation independently so rendering can improve without rewriting the source. See [AGENTS.md](AGENTS.md) and the [design evolution and scope discipline](docs/architecture/design-evolution-and-scope-discipline.md) for the engineering rules.

## Architecture Entry Points

- LP app factory: `src/learning_platform/api/app.py`
- Main app mount point: `src/main.py` (`app.mount("/lp", get_lp_app())`)
- Orchestration service: `src/learning_platform/service.py`
- Pipeline orchestrator: `src/learning_platform/pipeline/orchestrator.py`

See detailed architecture notes: `docs/architecture-notes.md`.

## API Surface

When mounted by the main app, LP endpoints are available under `/lp`.

- `GET /lp/health`
- `GET /lp/api/courses/`
- `POST /lp/api/documents/upload`
- `POST /lp/api/documents/{doc_id}/process`
- `POST /lp/api/documents/{doc_id}/enrich`
- `GET /lp/api/documents/{doc_id}/tree`
- `GET /lp/api/documents/{doc_id}/units`
- `GET /lp/api/documents/{doc_id}/concepts`
- `GET /lp/api/documents/{doc_id}/study-plan`
- `GET /lp/api/documents/{doc_id}/export/json`

## Configuration

Primary settings live in `src/learning_platform/config.py`.

Important variables:

- `ENVIRONMENT`
- `DATABASE_URL`
- `UPLOAD_PATH`
- `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_BUCKET`
- `LLM_PROVIDER`, `LLM_MODEL`, `LLM_BASE_URL`
- provider-specific keys (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`)

Non-test environments fail fast when required secrets/config are missing.

## Runbook

### Load test environment

From repo root:

```bash
set -a
source .env.testing
set +a
```

This exports LP variables (including `DATABASE_URL`) for test-safe operations.

### Start LP module only

From repo root:

```bash
./scripts/start_lp.sh --testing
```

### Start main app (with LP mounted)

From repo root:

```bash
uv run fastapi dev src/main.py --port 5000
```

### Quality checks

```bash
uv run ruff check src/learning_platform tests
uv run ruff format src/learning_platform tests
uv run pytest
```

Run the notation relationship suite in six-test, fresh-process batches to bound memory use. The runner allows two concurrent batches by default; set `-n N` to change the maximum concurrency.

```bash
uv run --python 3.13 --group dev python scripts/run_notation_relationship_tests.py
uv run --python 3.13 --group dev python scripts/run_notation_relationship_tests.py -n 4
```

### Migrations

The LP schema uses the separate Alembic chain configured by alembic.lp.ini. Set DATABASE_URL to the intended database and verify it before applying changes.

```bash
uv run alembic -c alembic.lp.ini current
uv run alembic -c alembic.lp.ini upgrade head
```

The upgrade command applies migrations to the database selected by DATABASE_URL; it is not a production-safe wrapper or environment selector.

## Dependency Map

```mermaid
flowchart LR
    API[API Routers] --> SERVICE[LearningPlatformService]
    POLLER[FilePoller] --> SERVICE
    SERVICE --> ORCH[PipelineOrchestrator]
    ORCH --> STAGES[Pipeline Stages]
    SERVICE --> REPOS[Persistence Repositories]
    REPOS --> DB[(PostgreSQL/SQLite)]
    SERVICE --> CACHE[(pipeline_cache)]
```

## ADRs

- `docs/adr/ADR-0001-pipeline-orchestration.md`
- `docs/adr/ADR-0002-persistence-and-schema-governance.md`
