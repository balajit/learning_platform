# Source Atom, Canonical Row, and Certification Plan

**Status:** Proposed plan; implementation unauthorized pending owner approval of the applicable phase.

**Scope:** Provider-neutral source identity, semantic-neutral canonical table rows, exactly-once source ownership, structural inference boundaries, `pre_row`, and certification outcomes.

**Explicit exclusion:** This is a separate plan. It does not include, reopen, or absorb the reverted Gate 0 test-failure work.

## 1. Owner-approved architectural decisions

### D1 — Semantic-neutral canonical rows

Every preserved source row receives a stable source-row identity and appears exactly once in the canonical row collection. Header/title/data/section/grouping roles are optional semantic annotations or projections. A semantic projection references canonical row identities and never consumes or owns those rows. The canonical table does not require a header property.

### D2 — No initial structural-row removal

The first implementation slice performs no structural-row removal or row promotion from the canonical source representation. Ambiguous rows remain preserved. Future semantic exclusion must not delete the source row and requires a versioned evidence-backed disposition.

### D3 — Provider-neutral `TextRunAtom`

`TextRunAtom` is the authoritative terminal text-content granularity. PyMuPDF spans populate this provider-neutral abstraction; the permanent contract must not depend directly on raw provider span objects.

The hierarchy is:

```text
Document
  Page                         aggregate container
    TextBlock                  aggregate container
      TextLine                 aggregate container
        TextRunAtom            primary terminal text atom
          CharacterEvidence    child evidence
          WordProjection       derived alternate view
    ImageResource              resource declaration
      ImageOccurrence          page placement
    TableObservation           physical evidence
      LogicalTable             derived structure
        CanonicalRow
          CanonicalCell
            SourceMapping      explicit source-to-canonical edge
```

Text blocks, lines, characters, and words are not independent terminal text dispositions merely because they exist in the evidence hierarchy. Parent/child and alternate-view mappings must be explicit.

### D4 — Explicit source ownership

Source identity and canonical identity are different identities. Every canonical cell/row mapping names its source atom(s), target, mapping direction/cardinality, evidence references, and policy/version where applicable. No synthetic ordinary-flow fallback is permitted.

### D5 — Structured `pre_row`

`pre_row` remains an implementation mechanism only. It is not presumed to represent a two-tier header. It may activate only from a first-class, validated formation record containing mapping ID, source row IDs, target row ID, reason, evidence references, and policy version. Source rows, targets, mapping cardinality, ownership, serialization, and reload must validate. No source-backed fixture means no two-tier-header capability claim.

### D6 — Mutually exclusive certification outcomes

| Outcome | Meaning | Certification treatment |
|---|---|---|
| `represented` | Valid source-backed canonical/layout target and mapping | Eligible after all validation |
| `empty` | Source-backed object exists and is independently proven empty | Eligible only under policy |
| `absent` | Independent evidence proves the object/content category is absent | Eligible only under policy |
| `excluded` | Existing content intentionally omitted by named versioned policy | Eligible only under policy |
| `unsupported` | Required content is outside qualified support | Blocks |
| `unresolved` | Ownership/mapping/evidence is incomplete or ambiguous | Blocks |
| `failed` | Required processing/validation failed | Blocks |
| `extraction_failure` | Capture/extraction operation failed | Blocks when required |

Missing source content must never be converted to `absent` merely because extraction did not find it. Resource refusal and inaccessible evidence remain explicit non-success outcomes unless an approved policy independently establishes absence.

## 2. Implementation sequence

### Phase 0 — Contract and current-tree revalidation

**Purpose:** Revalidate the current code against these decisions before source changes. This is separate from the reverted Gate 0 work.

**Actions:**

1. Inventory current source references, extraction models, archive reference index, canonical metadata, table topology, completeness, and flow contracts.
2. Identify every provider-specific text identity and every current source-to-canonical mapping.
3. Record current focused baselines for source identity, table rows, completeness, archive reload, OCR, and canonical emission.
4. Produce a contract discrepancy table: current behavior, owner decision, required change, risk, and test evidence.

**Exit:** Owner approves the contract shape and implementation phase.

### Phase 1 — Provider-neutral source atom hierarchy

**Primary areas:**

- `src/learning_platform/pipeline/document/extraction/models.py`
- `src/learning_platform/pipeline/document/extraction/capture.py`
- `src/learning_platform/pipeline/document/extraction/archive.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/emit.py`
- `src/learning_platform/pipeline/document/completeness.py`

**Actions:**

1. Define the minimal provider-neutral `TextRunAtom` contract using existing evidence/reference models where possible.
2. Give each atom a deterministic identity derived from document, page, native position, extraction ID, and atom type.
3. Preserve parent references to text line/block/page and child/alternate references to characters/words without assigning them independent terminal ownership.
4. Ensure dict/rawdict/words extraction modes map to stable atom semantics without assuming identical provider hierarchies.
5. Index atoms in the extraction reference index and archive validation.
6. Preserve source/canonical identity separation.

**Tests:**

- Same source under supported extraction modes produces deterministic atom IDs.
- Equivalent archive reload preserves atom identities.
- Character and word views resolve to parent `TextRunAtom` mappings.
- Wrong document/page/native-position mutations fail.
- Source atoms survive segmentation and canonical emission without identity changes.

**Exit:** Authoritative atom hierarchy and identity contract are verified through capture/archive reload.

### Phase 2 — Semantic-neutral canonical rows

**Primary areas:**

- `src/learning_platform/pipeline/document/models.py`
- `src/learning_platform/pipeline/document/table_topology.py`
- `src/learning_platform/pipeline/document/table_builder.py`
- `src/learning_platform/pipeline/document/emit.py`
- table/document regression tests

**Actions:**

1. Make canonical source rows authoritative and header-optional.
2. Remove first-row header promotion from the source-row representation.
3. Preserve every row in source order, including title-like, sparse, section, grouping, and one-cell rows.
4. Represent optional headers/title/data classifications as separate projections referencing row IDs.
5. Ensure row/cell/source mapping metadata survives topology, canonical emission, archive reload, and completeness.
6. Preserve empty cells distinctly from failed extraction.

**Tests:**

- Headerless/data-only table.
- Title without header.
- Conventional header plus data.
- No-title/no-header table.
- Sparse first row and ordinary one-cell row.
- Section/grouping row with explicit evidence retained in source rows.
- Repeated identical rows distinguished by source identity.
- No row count or content loss through canonical emission.

**Exit:** Canonical row collection is semantic-neutral and every preserved source row has exactly one canonical row identity.

### Phase 3 — Explicit ownership and exactly-once disposition

**Primary areas:**

- `src/learning_platform/pipeline/document/table_contracts.py`
- `src/learning_platform/pipeline/document/structure.py`
- `src/learning_platform/pipeline/document/completeness.py`
- canonical provenance and archive validation

**Actions:**

1. Replace recursive count-only reconciliation with primary-atom inventory plus explicit parent/child/alternate-view edges.
2. Define terminal disposition records as mutually exclusive and exhaustive for required primary atoms.
3. Remove synthetic ordinary-flow fallback.
4. Require actual retained layout/canonical targets for ordinary flow.
5. Validate mapping direction/cardinality, target existence, document/page scope, assignment IDs, and disposition uniqueness.
6. Make dropped, duplicate, foreign, orphan, targetless, unresolved, unsupported, failed, and extraction-failure states explicit.
7. Feed every disposition and failure into completeness/certification.

**Tests:**

- Delete source run/line/span before emission.
- Duplicate source assignment.
- Assign one source to table and ordinary flow.
- Foreign source identity.
- Orphan cached cell.
- Missing target.
- Invalid parent/child mapping.
- Archive identity mutation.
- Valid one-to-many/many-to-one mappings.
- Positive production source-flow certification through archive reload.

**Exit:** Every primary source atom has exactly one evidence-backed terminal disposition, and certification fails closed for every mutation.

### Phase 4 — Structural inference and `pre_row`

**Primary areas:**

- `src/learning_platform/pipeline/document/table_builder.py`
- `src/learning_platform/pipeline/document/segment.py`
- `src/learning_platform/pipeline/document/emit.py`
- topology evidence models/tests

**Actions:**

1. Disable structural-row removal from canonical source rows in the initial slice.
2. Separate row-preserving reconstruction from optional semantic projection.
3. Replace incidental `pre_row` dictionaries with a structured validated mapping record.
4. Require source row IDs, target row ID, mapping ID, evidence references, reason, and policy version.
5. Reject adjacency-only, position-only, occupancy-only, or bare-row-ID activation.
6. Validate pre-row mappings after serialization/reload.

**Tests:**

- Ordinary sparse/one-cell rows remain.
- Ambiguous structural rows remain unresolved or preserved.
- Unannotated preceding row does not merge.
- A source-backed pre-row fixture is required before claiming two-tier support.

**Exit:** No semantic assumption can delete or consume a canonical source row; `pre_row` is evidence-backed or explicit non-success.

### Phase 5 — Certification predicate and outcome matrix

**Primary areas:**

- `src/learning_platform/pipeline/document/completeness.py`
- extraction coverage/failure models
- archive and canonical reference validation

**Actions:**

1. Implement the approved outcome matrix.
2. Make unresolved, unsupported required content, required failures, resource refusals, and unexplained omissions block certification.
3. Distinguish empty, absent, excluded, unresolved, failed, and extraction failure.
4. Validate that valid source references do not imply semantic success when mappings are lossy/unresolved.
5. Ensure certification consumes reconciliation findings rather than evidence availability alone.

**Tests:**

- Census mismatch.
- Missing source atom.
- Failed table cell/image occurrence.
- Unresolved glyph.
- Empty OCR.
- Resource refusal.
- Valid explicit exclusion.
- Independently proven absence.
- Archive reload and certification mutation matrix.

**Exit:** No missing or failed required content can produce certified output.

### Phase 6 — Qualification and durable replay

**Actions:**

1. Run focused, integration, archive, mutation, and supported-scope tests at the current HEAD.
2. Re-run the exact applicable fast/all-nonserver/server populations separately.
3. Preserve exact failure IDs, raw outputs, environment, counts, and hashes.
4. Prove deterministic disposition/certification after archive reload.
5. Update the implementation report, finding dispositions, design, validation manifest, recommendations ledger, and idea ledger.

**Exit:** All authorized phases are verified, or every unresolved item is explicitly blocked/deferred with owner decision.

## 3. Mandatory invariants

1. Every primary `TextRunAtom` has exactly one terminal disposition.
2. Aggregate containers and alternate views never receive independent terminal ownership without an explicit mapping rule.
3. Every canonical row has stable canonical identity and explicit source-row mapping.
4. Every preserved source row appears exactly once in canonical source rows.
5. Semantic projections never consume source rows.
6. No structural row is removed in the initial implementation slice.
7. `pre_row` requires structured source-backed formation evidence.
8. No synthetic ordinary-flow target is created for an unowned atom.
9. Missing is not absent; empty is not success; unresolved is not certified.
10. Archive reload preserves source identities, mappings, dispositions, policies, and certification result.

## 4. Owner decisions still required

1. Approve Phase 0 revalidation and Phase 1 source-atom contract work.
2. Approve the exact `TextRunAtom` identity fields and stable-ID algorithm after current-mode inspection.
3. Approve whether any existing public canonical schema must change to represent optional header projections; no schema migration is assumed.
4. Approve the required primary atom categories and parent/child mappings.
5. Confirm that no initial structural-row removal is authorized.
6. Confirm that no two-tier-header capability is claimed without a source-backed fixture.
7. Approve the certification blocking policy for optional/required content, exclusions, resource refusals, and unsupported classes.

## 5. Scope and closure

This plan does not include the reverted Gate 0 failure-fixing work. It does not authorize new OCR dependencies, Docling/PyMuPDF Layout work, migrations, nested/cross-page/shaded/scanned promotion, R5 expansion, or unrelated refactoring.

Implementation, commits, and pushes require separate explicit owner authorization. The overall plan is complete only when source identity, semantic-neutral rows, exactly-once dispositions, structural inference boundaries, certification outcomes, archive replay, and current-head qualification all agree in code, tests, evidence, and ledgers.
