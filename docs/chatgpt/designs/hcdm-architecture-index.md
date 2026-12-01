# HCDM architecture index

The governing design is [Hierarchical Canonical Document Architecture v1](hierarchical-canonical-document-architecture-v1.md). Implementation is staged by [the Luna gate contract](hcdm-gate-implementation-contract-v1.md).

Prototype code lives under `docs/chatgpt/samplecode/hcdm/`. It is deliberately isolated and is not production-ready.

## Governing decision

The canonical document and orchestration pipeline are generic; source adapters are format-specific. The existing PDF extraction pipeline remains authoritative until a separately approved, evidence-backed migration.
