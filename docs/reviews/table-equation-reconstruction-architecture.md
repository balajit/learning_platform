# Table and Equation Reconstruction Architecture

## Purpose

This document defines the target architecture for evidence-preserving table
and mathematical reconstruction. It separates native PDF observations from
derived interpretations and prevents canonical output from claiming more
certainty than the source evidence supports.

## Target data flow

```mermaid
flowchart TD
    PDF[PDF page] --> GEO[Page geometry normalization]
    GEO --> CAP[Immutable PyMuPDF capture]
    CAP --> NATIVE[Native observations]
    CAP --> TEXT[Text / character / word observations]
    CAP --> DRAW[Drawing / line observations]
    CAP --> IMG[Image / OCR observations]
    NATIVE --> TC[Table candidate discovery]
    TEXT --> TC
    DRAW --> TC
    TC --> TR[Candidate reconciliation]
    TR --> PHYS[Physical table observations]
    PHYS --> LOG[Logical table reconstruction]
    LOG --> TV[Topology validation]
    TV --> TP[Canonical table projection]
    TP --> EMIT[Canonical emission]
    TEXT --> MC[Mathematical candidate detection]
    DRAW --> MC
    MC --> TOK[Provenance-aware tokenization]
    TOK --> GEO2[Geometric relationship analysis]
    GEO2 --> AST[Grammar and AST construction]
    AST --> MV[Math reconstruction validation]
    MV --> MOUT[One authoritative math result]
    MOUT --> EMIT
    CAP --> LEDGER[Source disposition ledger]
    TV --> LEDGER
    MV --> LEDGER
    EMIT --> LEDGER
    LEDGER --> VERIFY[Source-to-canonical verification]
```

## Evidence ownership

| Layer | Owns | Must not claim |
| --- | --- | --- |
| Native capture | PyMuPDF text, characters, words, drawings, images, tables, geometry, source references | Logical merges or semantic table ownership not supplied by the provider |
| Candidate detection | Alternative table/math/figure proposals and supporting evidence | Accepted canonical structure |
| Physical table model | Observed cell positions, extraction state, geometry, native source references | Inferred merge authority |
| Logical table model | Grid ownership, spans, origin/continuation relationships, supporting physical cells | Native authority for inferred relationships |
| Math tokens | Original/normalized text, source references, transformations, geometry authority | Parser semantics without grammar evidence |
| Math AST | Parser-consumed token indexes, child relationships, source lineage, inference | Successful reconstruction when required tokens remain unresolved |
| Canonical projection | Explicit source-to-logical-to-canonical mapping | Source truth independent of the mapping and validation result |
| Verification | Conservation, contradiction, completeness, comparison status | Visual fidelity when an independent rendered comparison is unavailable |

## Table contracts

### Physical cells

Each physical cell retains:

- Stable source references.
- Page and table identity.
- Original row and column coordinates when available.
- Bounding box and coordinate system.
- Extracted text and extraction status.
- Geometry status.
- Detection method.
- Native, inferred, compatibility, or unresolved evidence kind.
- Supporting observations and errors.

### Logical cells

Each logical cell retains:

- Logical origin and rectangular coverage.
- Rowspan and colspan.
- All contributing physical cell coordinates.
- Source references.
- Merge provenance and confidence.
- State: content, empty, continuation, failed, uncertain, unsupported, or
  unresolved.

Native merge observations, geometry-derived inferences, compatibility spans,
and unresolved proposals remain distinct.

### Coordinate conservation

For table dimensions `R × C`, every coordinate has exactly one disposition:

- Logical-cell ownership.
- Merged continuation.
- Explicit logical absence.
- Unresolved position.

Every physical observation has exactly one disposition:

- Represented.
- Transformed.
- Merged into a logical cell.
- Explicitly empty.
- Unsupported.
- Failed.
- Unresolved.

### Validation dimensions

Table validation separates:

1. Structural validity.
2. Observation completeness.
3. Content completeness.
4. Reconstruction confidence.
5. Canonical emission status.

An internally consistent but incomplete table is not a complete successful
reconstruction.

## Mathematical contracts

### Token lineage

Every token retains:

- Token index and original text.
- Normalized parser text, when different.
- Category and parser role.
- Source references from `Span.provenance`.
- Transformation IDs from provenance and transformation records.
- Bounding box.
- Geometry authority: native character, native word, or inferred span.
- Original extraction order.

### AST ownership

Parser operations record consumed token indexes while constructing nodes. A
node's provenance is the union of the exact tokens it consumes and its child
nodes. Text matching after parsing is permitted only as a diagnostic check, not
as the ownership authority.

### Token conservation

```text
input tokens = represented tokens
             + explicitly excluded tokens
             + unresolved tokens
```

These sets are disjoint and exhaustive. Unsupported or ambiguous constructs
retain the original evidence and produce an explicit non-success status.

### One reconstruction result

The same result drives:

- Canonical LaTeX.
- Math metadata.
- Source references.
- Transformations.
- Diagnostics.
- Miss-ledger entries.
- Verification.

No emitter path independently reparses the same equation.

## Coordinate projection

Table projection uses named transforms:

```text
source coordinate
    ↓ source-to-topology mapping
logical topology coordinate
    ↓ topology-to-canonical projection
canonical emitted coordinate
```

Header promotion, row filtering, row splitting, and span interruption operate
on these mappings. A rowspan cannot cross a removed source row without being
split or marked unresolved.

## Failure semantics

The architecture preserves separate outcomes for:

- Extraction failure.
- Candidate ambiguity.
- Missing geometry.
- Inferred geometry.
- Unsupported construct.
- Unresolved ownership.
- Structural validation failure.
- Canonical projection failure.
- Serialization failure.
- Source-comparison limitation.

Empty output is never used as a substitute for a failed or uncertain source
element.

## Current implementation boundary

The current branch already provides immutable extraction models, a shared
topology data structure, structured math reconstruction results, completeness
accounting, and a document-level fidelity comparator. The next implementation
work makes those contracts authoritative rather than compatibility metadata:

1. Complete lifecycle integration and runner-level tests.
2. Build physical-to-logical topology directly from native observations.
3. Route canonical emission through validated topology projections.
4. Complete provenance and geometry authority propagation.
5. Make parser ownership and token conservation authoritative.
6. Expand source-grounded qualification and adversarial verification.
