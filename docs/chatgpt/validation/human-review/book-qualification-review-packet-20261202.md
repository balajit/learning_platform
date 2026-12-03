# Phase 6 Book Qualification — Human Review Packet

**Packet status:** Review not performed. **B6 remains BLOCKED.**
**Fixture baseline:** committed Phase 6 fixture corpus at `b4683dd`; packet renderer and tests are added on the working tree derived from that commit.
**Purpose:** Give a designated educational reviewer a traceable source-to-generated-Book comparison. This packet does not certify source fidelity, educational usability, or readiness.

## Critical evidence limitation

All Q6-F01–F15 inputs are synthetic `CanonicalDocument` fixtures assembled in `tests/unit/test_book_qualification_fixtures.py`. The repository does not include original PDFs/source artifacts, independently authored expected outlines, or a specified intended learner level/curriculum for these fixtures. The fixture hierarchy oracle is automated test data, not independent human-authored evidence. Reviewers may assess the synthetic content and whether degraded states are communicated, but must use `unable to assess` where source comparison or pedagogical context is insufficient. Synthetic fixtures alone cannot establish source fidelity or close B6.

## Review dimensions

For representative content, assess (1) structure/order against source evidence and any separately supplied author outline, (2) learner navigation and findability, (3) LearningUnit mapping targets and evidence, (4) content-type and asset fidelity, (5) educational coherence and suitability for the stated learner level, and (6) whether ambiguous, unresolved, missing, or corrupt cases are visibly and correctly degraded. Include a narrative learner-goal walkthrough and rationale, not just a checklist of automated assertions. Record mismatches with source page, source-node label/UUID, generated stable key, and educational impact. Do not silently rewrite automated oracles; preserve disagreements for owner disposition.

## Reading the packet

Each fixture separates the automated expected hierarchy oracle from the generated Book hierarchy, then shows source nodes and generated content grouped by source page. Navigation targets/placements, source-node mappings, evidence, assets, readiness diagnostics, and blank durable review-record fields follow. `Source label` is a fixture-local alias for the exact UUID; `fixture://...` identifies the synthetic input, not a retrievable original file.

## Fixture index

| Fixture | Archetype | Expected readiness | Human-review scope | Source/author outline |
|---|---|---|---|---|
| `Q6-F01` | Simple explicit TOC | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F02` | Consistent headings without TOC | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F03` | Inconsistent heading typography without TOC | **BLOCKED** | Assess uncertainty/degraded-state communication; do not promote to READY | Unavailable |
| `Q6-F04` | Multiple sections on one page | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F05` | Cross-page section and paragraph continuation | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F06` | Section boundary within one page | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F07` | One-node learning unit | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F08` | Exercise-heavy textbook | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F09` | Tables equations code and nested lists | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F10` | Image-heavy book with shared assets | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F11` | Appendix glossary index and references | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F12` | Publisher headers and footers | **READY** | Assess generated content/navigation; source fidelity unavailable | Unavailable |
| `Q6-F13` | Corrupt and missing images | **BLOCKED** | Assess uncertainty/degraded-state communication; do not promote to READY | Unavailable |
| `Q6-F14` | Ambiguous learning-unit overlap | **BLOCKED** | Assess uncertainty/degraded-state communication; do not promote to READY | Unavailable |
| `Q6-F15` | Partially unresolved source-node ownership | **BLOCKED** | Assess uncertainty/degraded-state communication; do not promote to READY | Unavailable |

## Fixture review records

### Q6-F01 — Simple explicit TOC

- Synthetic source identity: `fixture://book-qualification/Q6-F01`
- Canonical source digest: `3ba01dc7fa74ed8e08fd822e5b54a4915f58afb32b92aeb8484e1307c1325a90`
- Fixture source document ID: `c4f83415-c033-5938-9441-f0c78f68dc5e`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `2d20bf1d-3348-515f-9135-b05202670dd3` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Foundations'; target_label=`chapter`; target_node_id=`64549186-b496-57ec-867e-c214562e9e06`
- TOC order=1; indent=1; page=1; label='1.1 Matter'; target_label=`section`; target_node_id=`499091d6-7106-5c43-81be-7d2c083cc67c`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Simple explicit TOC'
2. parent=`structure:d972f3ce88f674f5a52c2eec1bf037dc`; type=`chapter`; order=0; title='Chapter 1: Foundations'
3. parent=`structure:06ca71ff37af7bdcbcc60e42503cbe96`; type=`section`; order=0; title='1.1 Matter'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Simple explicit TOC'; stable_key=`structure:d972f3ce88f674f5a52c2eec1bf037dc`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Foundations'; stable_key=`structure:06ca71ff37af7bdcbcc60e42503cbe96`; parent=`structure:d972f3ce88f674f5a52c2eec1bf037dc`; source_labels=['chapter']; source_node_ids=['64549186-b496-57ec-867e-c214562e9e06']
    - order=0; type=`section`; title='1.1 Matter'; stable_key=`structure:934c9899f51dd19a5ffe94dcd7c5bfd5`; parent=`structure:06ca71ff37af7bdcbcc60e42503cbe96`; source_labels=['section']; source_node_ids=['499091d6-7106-5c43-81be-7d2c083cc67c']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body` | `b6d873ad-1967-50b9-9cb7-82c43e7f2435` | `included` | `included` |  | structure:934c9899f51dd19a5ffe94dcd7c5bfd5 |
| `chapter` | `64549186-b496-57ec-867e-c214562e9e06` | `included` | `included` |  | structure:06ca71ff37af7bdcbcc60e42503cbe96 |
| `section` | `499091d6-7106-5c43-81be-7d2c083cc67c` | `included` | `included` |  | structure:934c9899f51dd19a5ffe94dcd7c5bfd5 |
| `toc` | `2d20bf1d-3348-515f-9135-b05202670dd3` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body` | `b6d873ad-1967-50b9-9cb7-82c43e7f2435` | 1 | 2 | — | `paragraph` | `fixture://book-qualification/Q6-F01` page=1 offset=20 length=5 |
| `chapter` | `64549186-b496-57ec-867e-c214562e9e06` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F01` page=1 offset=0 length=5 |
| `section` | `499091d6-7106-5c43-81be-7d2c083cc67c` | 1 | 1 | — | `heading` | `fixture://book-qualification/Q6-F01` page=1 offset=10 length=5 |
| `toc` | `2d20bf1d-3348-515f-9135-b05202670dd3` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F01` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `64549186-b496-57ec-867e-c214562e9e06`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F01` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Foundations
```

- Source node `section` / `499091d6-7106-5c43-81be-7d2c083cc67c`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F01` page=1 offset=10 length=5:

```text
Heading level 2
1.1
1.1 Matter
```

- Source node `body` / `b6d873ad-1967-50b9-9cb7-82c43e7f2435`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F01` page=1 offset=20 length=5:

```text
Matter has measurable properties.
```

**Non-page source structures:**

- `toc` / `2d20bf1d-3348-515f-9135-b05202670dd3`; source page=0; location=`fixture://book-qualification/Q6-F01` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Foundations", "node_id": "64549186-b496-57ec-867e-c214562e9e06", "page_number": 1}, {"indent_level": 1, "label": "1.1 Matter", "node_id": "499091d6-7106-5c43-81be-7d2c083cc67c", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body` | `paragraph` | `paragraph` |
| `chapter` | `heading` | `heading` |
| `section` | `heading` | `heading` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:a2a37f453041fad5a08939422db70fb3`; payload type `heading`; source labels=['chapter']; source node IDs=['64549186-b496-57ec-867e-c214562e9e06'].

```text
Content block: content:a2a37f453041fad5a08939422db70fb3
Source nodes: 64549186-b496-57ec-867e-c214562e9e06
Source location: file=fixture://book-qualification/Q6-F01 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Simple explicit TOC[key=structure:d972f3ce88f674f5a52c2eec1bf037dc, ref_order=0] > chapter:Chapter 1: Foundations[key=structure:06ca71ff37af7bdcbcc60e42503cbe96, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Foundations
```

- Stable content reference `content:85c91c5cd85c9c629edc25b9950fb337`; payload type `heading`; source labels=['section']; source node IDs=['499091d6-7106-5c43-81be-7d2c083cc67c'].

```text
Content block: content:85c91c5cd85c9c629edc25b9950fb337
Source nodes: 499091d6-7106-5c43-81be-7d2c083cc67c
Source location: file=fixture://book-qualification/Q6-F01 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Simple explicit TOC[key=structure:d972f3ce88f674f5a52c2eec1bf037dc, ref_order=0] > chapter:Chapter 1: Foundations[key=structure:06ca71ff37af7bdcbcc60e42503cbe96, ref_order=0] > section:1.1 Matter[key=structure:934c9899f51dd19a5ffe94dcd7c5bfd5, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 2
1.1
1.1 Matter
```

- Stable content reference `content:b8764e66a874c37f20c4baa28407213e`; payload type `paragraph`; source labels=['body']; source node IDs=['b6d873ad-1967-50b9-9cb7-82c43e7f2435'].

```text
Content block: content:b8764e66a874c37f20c4baa28407213e
Source nodes: b6d873ad-1967-50b9-9cb7-82c43e7f2435
Source location: file=fixture://book-qualification/Q6-F01 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Simple explicit TOC[key=structure:d972f3ce88f674f5a52c2eec1bf037dc, ref_order=1] > chapter:Chapter 1: Foundations[key=structure:06ca71ff37af7bdcbcc60e42503cbe96, ref_order=1] > section:1.1 Matter[key=structure:934c9899f51dd19a5ffe94dcd7c5bfd5, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Matter has measurable properties.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `exact` | `structural_evidence` | `content:b8764e66a874c37f20c4baa28407213e` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `0f9ec6e3-ef15-5dba-ab37-a22875e3d26f`:** status=`exact`; method=`structural_evidence`; target=`content:b8764e66a874c37f20c4baa28407213e`; confidence=1.0; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "high",
    "kind": "canonical_source_node_overlap",
    "reference": "b6d873ad-1967-50b9-9cb7-82c43e7f2435"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:85c91c5cd85c9c629edc25b9950fb337` | `content/heading` | '1.1 Matter' | ['section'] / ['499091d6-7106-5c43-81be-7d2c083cc67c'] | (1,) |
| `content:a2a37f453041fad5a08939422db70fb3` | `content/heading` | 'Chapter 1: Foundations' | ['chapter'] / ['64549186-b496-57ec-867e-c214562e9e06'] | (1,) |
| `content:b8764e66a874c37f20c4baa28407213e` | `content/paragraph` | '' | ['body'] / ['b6d873ad-1967-50b9-9cb7-82c43e7f2435'] | (1,) |
| `structure:06ca71ff37af7bdcbcc60e42503cbe96` | `structure/chapter` | 'Chapter 1: Foundations' | ['chapter'] / ['64549186-b496-57ec-867e-c214562e9e06'] | (1,) |
| `structure:934c9899f51dd19a5ffe94dcd7c5bfd5` | `structure/section` | '1.1 Matter' | ['section'] / ['499091d6-7106-5c43-81be-7d2c083cc67c'] | (1,) |
| `structure:d972f3ce88f674f5a52c2eec1bf037dc` | `structure/book` | 'Simple explicit TOC' | [] / [] | () |

**Ordered placements:**

- target=`structure:d972f3ce88f674f5a52c2eec1bf037dc` parent=`[root]` order=0 depth=0
- target=`structure:06ca71ff37af7bdcbcc60e42503cbe96` parent=`structure:d972f3ce88f674f5a52c2eec1bf037dc` order=0 depth=1
- target=`content:a2a37f453041fad5a08939422db70fb3` parent=`structure:06ca71ff37af7bdcbcc60e42503cbe96` order=0 depth=2
- target=`structure:934c9899f51dd19a5ffe94dcd7c5bfd5` parent=`structure:06ca71ff37af7bdcbcc60e42503cbe96` order=0 depth=2
- target=`content:85c91c5cd85c9c629edc25b9950fb337` parent=`structure:934c9899f51dd19a5ffe94dcd7c5bfd5` order=0 depth=3
- target=`content:b8764e66a874c37f20c4baa28407213e` parent=`structure:934c9899f51dd19a5ffe94dcd7c5bfd5` order=1 depth=3

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:06ca71ff37af7bdcbcc60e42503cbe96` target=`structure:d972f3ce88f674f5a52c2eec1bf037dc` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:a2a37f453041fad5a08939422db70fb3` target=`structure:06ca71ff37af7bdcbcc60e42503cbe96` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:934c9899f51dd19a5ffe94dcd7c5bfd5` target=`structure:06ca71ff37af7bdcbcc60e42503cbe96` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:85c91c5cd85c9c629edc25b9950fb337` target=`structure:934c9899f51dd19a5ffe94dcd7c5bfd5` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:b8764e66a874c37f20c4baa28407213e` target=`structure:934c9899f51dd19a5ffe94dcd7c5bfd5` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 3,
      "disposition_counts": {
        "included": 3,
        "non_content": 1
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 4,
      "source_occurrence_count": 4,
      "structural_node_count": 3
    },
    "entity_key": "source-inventory",
    "id": "bfb5d673-0f2f-5a50-9390-6476189832b8",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Simple explicit TOC** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F01`
- Fixture source digest: `3ba01dc7fa74ed8e08fd822e5b54a4915f58afb32b92aeb8484e1307c1325a90`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F02 — Consistent headings without TOC

- Synthetic source identity: `fixture://book-qualification/Q6-F02`
- Canonical source digest: `44bb519364ccaeb4c4543b1dc20d6f14d7e9b689f3291f498060bd0080c3ee7b`
- Fixture source document ID: `f3689202-442b-51c8-9a24-461805fcdc83`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

No TOC is present in this fixture; no author outline is supplied.

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Consistent headings without TOC'
2. parent=`structure:5eb8fcb444755cbea381d6c6fea44109`; type=`chapter`; order=0; title='1 Foundations'
3. parent=`structure:71fff279dcc7bfaaf9a82be891887575`; type=`section`; order=0; title='1.1 Matter'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Consistent headings without TOC'; stable_key=`structure:5eb8fcb444755cbea381d6c6fea44109`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='1 Foundations'; stable_key=`structure:71fff279dcc7bfaaf9a82be891887575`; parent=`structure:5eb8fcb444755cbea381d6c6fea44109`; source_labels=['chapter']; source_node_ids=['b3d061c1-c088-5712-a628-4aec35e2e05d']
    - order=0; type=`section`; title='1.1 Matter'; stable_key=`structure:580841f2e7853d06011072861248a28c`; parent=`structure:71fff279dcc7bfaaf9a82be891887575`; source_labels=['section']; source_node_ids=['633343bb-ccb6-509d-a206-b0d4426bf683']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body` | `a8bf59c6-5d3f-5ed6-97ad-ea4827da2917` | `included` | `included` |  | structure:580841f2e7853d06011072861248a28c |
| `chapter` | `b3d061c1-c088-5712-a628-4aec35e2e05d` | `included` | `included` |  | structure:71fff279dcc7bfaaf9a82be891887575 |
| `section` | `633343bb-ccb6-509d-a206-b0d4426bf683` | `included` | `included` |  | structure:580841f2e7853d06011072861248a28c |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body` | `a8bf59c6-5d3f-5ed6-97ad-ea4827da2917` | 1 | 2 | — | `paragraph` | `fixture://book-qualification/Q6-F02` page=1 offset=20 length=5 |
| `chapter` | `b3d061c1-c088-5712-a628-4aec35e2e05d` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F02` page=1 offset=0 length=5 |
| `section` | `633343bb-ccb6-509d-a206-b0d4426bf683` | 1 | 1 | — | `heading` | `fixture://book-qualification/Q6-F02` page=1 offset=10 length=5 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `b3d061c1-c088-5712-a628-4aec35e2e05d`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F02` page=1 offset=0 length=5:

```text
Heading level 1
1
1 Foundations
```

- Source node `section` / `633343bb-ccb6-509d-a206-b0d4426bf683`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F02` page=1 offset=10 length=5:

```text
Heading level 2
1.1
1.1 Matter
```

- Source node `body` / `a8bf59c6-5d3f-5ed6-97ad-ea4827da2917`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F02` page=1 offset=20 length=5:

```text
Matter has measurable properties.
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body` | `paragraph` | `paragraph` |
| `chapter` | `heading` | `heading` |
| `section` | `heading` | `heading` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:ea4f9b8546325f1866d7f1d5202fa4f7`; payload type `heading`; source labels=['chapter']; source node IDs=['b3d061c1-c088-5712-a628-4aec35e2e05d'].

```text
Content block: content:ea4f9b8546325f1866d7f1d5202fa4f7
Source nodes: b3d061c1-c088-5712-a628-4aec35e2e05d
Source location: file=fixture://book-qualification/Q6-F02 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Consistent headings without TOC[key=structure:5eb8fcb444755cbea381d6c6fea44109, ref_order=0] > chapter:1 Foundations[key=structure:71fff279dcc7bfaaf9a82be891887575, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
1 Foundations
```

- Stable content reference `content:7b7e871358548e33631b4d296466634e`; payload type `heading`; source labels=['section']; source node IDs=['633343bb-ccb6-509d-a206-b0d4426bf683'].

```text
Content block: content:7b7e871358548e33631b4d296466634e
Source nodes: 633343bb-ccb6-509d-a206-b0d4426bf683
Source location: file=fixture://book-qualification/Q6-F02 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Consistent headings without TOC[key=structure:5eb8fcb444755cbea381d6c6fea44109, ref_order=0] > chapter:1 Foundations[key=structure:71fff279dcc7bfaaf9a82be891887575, ref_order=0] > section:1.1 Matter[key=structure:580841f2e7853d06011072861248a28c, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 2
1.1
1.1 Matter
```

- Stable content reference `content:3dfd51df4aac4d1baaeb1c2d80b3d518`; payload type `paragraph`; source labels=['body']; source node IDs=['a8bf59c6-5d3f-5ed6-97ad-ea4827da2917'].

```text
Content block: content:3dfd51df4aac4d1baaeb1c2d80b3d518
Source nodes: a8bf59c6-5d3f-5ed6-97ad-ea4827da2917
Source location: file=fixture://book-qualification/Q6-F02 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Consistent headings without TOC[key=structure:5eb8fcb444755cbea381d6c6fea44109, ref_order=1] > chapter:1 Foundations[key=structure:71fff279dcc7bfaaf9a82be891887575, ref_order=1] > section:1.1 Matter[key=structure:580841f2e7853d06011072861248a28c, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Matter has measurable properties.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `exact` | `structural_evidence` | `content:3dfd51df4aac4d1baaeb1c2d80b3d518` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `d020786c-2a5b-585e-b944-c06a66d79eb0`:** status=`exact`; method=`structural_evidence`; target=`content:3dfd51df4aac4d1baaeb1c2d80b3d518`; confidence=1.0; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "high",
    "kind": "canonical_source_node_overlap",
    "reference": "a8bf59c6-5d3f-5ed6-97ad-ea4827da2917"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:3dfd51df4aac4d1baaeb1c2d80b3d518` | `content/paragraph` | '' | ['body'] / ['a8bf59c6-5d3f-5ed6-97ad-ea4827da2917'] | (1,) |
| `content:7b7e871358548e33631b4d296466634e` | `content/heading` | '1.1 Matter' | ['section'] / ['633343bb-ccb6-509d-a206-b0d4426bf683'] | (1,) |
| `content:ea4f9b8546325f1866d7f1d5202fa4f7` | `content/heading` | '1 Foundations' | ['chapter'] / ['b3d061c1-c088-5712-a628-4aec35e2e05d'] | (1,) |
| `structure:580841f2e7853d06011072861248a28c` | `structure/section` | '1.1 Matter' | ['section'] / ['633343bb-ccb6-509d-a206-b0d4426bf683'] | (1,) |
| `structure:5eb8fcb444755cbea381d6c6fea44109` | `structure/book` | 'Consistent headings without TOC' | [] / [] | () |
| `structure:71fff279dcc7bfaaf9a82be891887575` | `structure/chapter` | '1 Foundations' | ['chapter'] / ['b3d061c1-c088-5712-a628-4aec35e2e05d'] | (1,) |

**Ordered placements:**

- target=`structure:5eb8fcb444755cbea381d6c6fea44109` parent=`[root]` order=0 depth=0
- target=`structure:71fff279dcc7bfaaf9a82be891887575` parent=`structure:5eb8fcb444755cbea381d6c6fea44109` order=0 depth=1
- target=`content:ea4f9b8546325f1866d7f1d5202fa4f7` parent=`structure:71fff279dcc7bfaaf9a82be891887575` order=0 depth=2
- target=`structure:580841f2e7853d06011072861248a28c` parent=`structure:71fff279dcc7bfaaf9a82be891887575` order=0 depth=2
- target=`content:7b7e871358548e33631b4d296466634e` parent=`structure:580841f2e7853d06011072861248a28c` order=0 depth=3
- target=`content:3dfd51df4aac4d1baaeb1c2d80b3d518` parent=`structure:580841f2e7853d06011072861248a28c` order=1 depth=3

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:71fff279dcc7bfaaf9a82be891887575` target=`structure:5eb8fcb444755cbea381d6c6fea44109` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:ea4f9b8546325f1866d7f1d5202fa4f7` target=`structure:71fff279dcc7bfaaf9a82be891887575` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:580841f2e7853d06011072861248a28c` target=`structure:71fff279dcc7bfaaf9a82be891887575` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:7b7e871358548e33631b4d296466634e` target=`structure:580841f2e7853d06011072861248a28c` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:3dfd51df4aac4d1baaeb1c2d80b3d518` target=`structure:580841f2e7853d06011072861248a28c` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 3,
      "disposition_counts": {
        "included": 3
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 3,
      "source_occurrence_count": 3,
      "structural_node_count": 3
    },
    "entity_key": "source-inventory",
    "id": "5cf44107-ca2d-517d-8d99-49e94b64f020",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Consistent headings without TOC** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F02`
- Fixture source digest: `44bb519364ccaeb4c4543b1dc20d6f14d7e9b689f3291f498060bd0080c3ee7b`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F03 — Inconsistent heading typography without TOC

- Synthetic source identity: `fixture://book-qualification/Q6-F03`
- Canonical source digest: `403e375af81734cc7afc17c09d6c5aea9c4e355496bc572d235bf837ddf6f5a1`
- Fixture source document ID: `88ac9d84-14f5-51aa-92bd-fd7999ffd5c7`
- Automated expected readiness: `blocked`
- Assembled revision readiness: `blocked`
- Case disposition: **blocked uncertainty case; do not promote to READY.**

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

No TOC is present in this fixture; no author outline is supplied.

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Inconsistent heading typography without TOC'
2. parent=`structure:84df34f0e8c21ee8e62f8f58a13d4fa7`; type=`unstructured_content`; order=0; title='Unstructured content'
3. parent=`structure:4732e8e360ecfb987bd245a12a5b6b36`; type=`unstructured_content`; order=0; title='Page 1 presentation'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Inconsistent heading typography without TOC'; stable_key=`structure:84df34f0e8c21ee8e62f8f58a13d4fa7`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`unstructured_content`; title='Unstructured content'; stable_key=`structure:4732e8e360ecfb987bd245a12a5b6b36`; parent=`structure:84df34f0e8c21ee8e62f8f58a13d4fa7`; source_labels=[]; source_node_ids=[]
    - order=0; type=`unstructured_content`; title='Page 1 presentation'; stable_key=`structure:4ecd348e78efa753875bde4a9ba5850f`; parent=`structure:4732e8e360ecfb987bd245a12a5b6b36`; source_labels=[]; source_node_ids=[]
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body` | `c63f5912-d1ba-50d7-ae7e-ac9040a494cc` | `unresolved` | `unresolved` | page grouping is presentation only, not semantic ownership |  |
| `heading_a` | `87390499-ad4c-587c-924e-4fd6b014f812` | `unresolved` | `unresolved` | heading does not establish semantic ownership |  |
| `heading_b` | `4171bbe1-ea86-522a-bff9-8bc2096c10dc` | `unresolved` | `unresolved` | heading does not establish semantic ownership |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body` | `c63f5912-d1ba-50d7-ae7e-ac9040a494cc` | 1 | 2 | — | `paragraph` | `fixture://book-qualification/Q6-F03` page=1 offset=20 length=5 |
| `heading_a` | `87390499-ad4c-587c-924e-4fd6b014f812` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F03` page=1 offset=0 length=5 |
| `heading_b` | `4171bbe1-ea86-522a-bff9-8bc2096c10dc` | 1 | 1 | — | `heading` | `fixture://book-qualification/Q6-F03` page=1 offset=10 length=5 |

#### Canonical source content by source page

**Source page 1:**

- Source node `heading_a` / `87390499-ad4c-587c-924e-4fd6b014f812`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F03` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Foundations
```

- Source node `heading_b` / `4171bbe1-ea86-522a-bff9-8bc2096c10dc`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F03` page=1 offset=10 length=5:

```text
Heading level 1
2
Chapter 2: Matter
```

- Source node `body` / `c63f5912-d1ba-50d7-ae7e-ac9040a494cc`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F03` page=1 offset=20 length=5:

```text
Two headings disagree in relative typography.
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body` | `paragraph` | `paragraph` |
| `heading_a` | `heading` | `heading` |
| `heading_b` | `heading` | `heading` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:26888ae6c5524b7d37390940eb5069a6`; payload type `heading`; source labels=['heading_a']; source node IDs=['87390499-ad4c-587c-924e-4fd6b014f812'].

```text
Content block: content:26888ae6c5524b7d37390940eb5069a6
Source nodes: 87390499-ad4c-587c-924e-4fd6b014f812
Source location: file=fixture://book-qualification/Q6-F03 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Inconsistent heading typography without TOC[key=structure:84df34f0e8c21ee8e62f8f58a13d4fa7, ref_order=0] > unstructured_content:Unstructured content[key=structure:4732e8e360ecfb987bd245a12a5b6b36, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Foundations
```

- Stable content reference `content:926e5b34cd24948ea06caa64fde61d4c`; payload type `heading`; source labels=['heading_b']; source node IDs=['4171bbe1-ea86-522a-bff9-8bc2096c10dc'].

```text
Content block: content:926e5b34cd24948ea06caa64fde61d4c
Source nodes: 4171bbe1-ea86-522a-bff9-8bc2096c10dc
Source location: file=fixture://book-qualification/Q6-F03 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Inconsistent heading typography without TOC[key=structure:84df34f0e8c21ee8e62f8f58a13d4fa7, ref_order=1] > unstructured_content:Unstructured content[key=structure:4732e8e360ecfb987bd245a12a5b6b36, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
2
Chapter 2: Matter
```

- Stable content reference `content:36ab5672516c3735af9e958225f29f16`; payload type `paragraph`; source labels=['body']; source node IDs=['c63f5912-d1ba-50d7-ae7e-ac9040a494cc'].

```text
Content block: content:36ab5672516c3735af9e958225f29f16
Source nodes: c63f5912-d1ba-50d7-ae7e-ac9040a494cc
Source location: file=fixture://book-qualification/Q6-F03 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Inconsistent heading typography without TOC[key=structure:84df34f0e8c21ee8e62f8f58a13d4fa7, ref_order=2] > unstructured_content:Unstructured content[key=structure:4732e8e360ecfb987bd245a12a5b6b36, ref_order=2]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Two headings disagree in relative typography.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `exact` | `structural_evidence` | `content:36ab5672516c3735af9e958225f29f16` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `76884c25-6155-519f-97a1-99b317a25501`:** status=`exact`; method=`structural_evidence`; target=`content:36ab5672516c3735af9e958225f29f16`; confidence=1.0; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "high",
    "kind": "canonical_source_node_overlap",
    "reference": "c63f5912-d1ba-50d7-ae7e-ac9040a494cc"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:26888ae6c5524b7d37390940eb5069a6` | `content/heading` | 'Chapter 1: Foundations' | ['heading_a'] / ['87390499-ad4c-587c-924e-4fd6b014f812'] | (1,) |
| `content:36ab5672516c3735af9e958225f29f16` | `content/paragraph` | '' | ['body'] / ['c63f5912-d1ba-50d7-ae7e-ac9040a494cc'] | (1,) |
| `content:926e5b34cd24948ea06caa64fde61d4c` | `content/heading` | 'Chapter 2: Matter' | ['heading_b'] / ['4171bbe1-ea86-522a-bff9-8bc2096c10dc'] | (1,) |
| `structure:4732e8e360ecfb987bd245a12a5b6b36` | `structure/unstructured_content` | 'Unstructured content' | [] / [] | () |
| `structure:4ecd348e78efa753875bde4a9ba5850f` | `structure/unstructured_content` | 'Page 1 presentation' | [] / [] | (1,) |
| `structure:84df34f0e8c21ee8e62f8f58a13d4fa7` | `structure/book` | 'Inconsistent heading typography without TOC' | [] / [] | () |

**Ordered placements:**

- target=`structure:84df34f0e8c21ee8e62f8f58a13d4fa7` parent=`[root]` order=0 depth=0
- target=`structure:4732e8e360ecfb987bd245a12a5b6b36` parent=`structure:84df34f0e8c21ee8e62f8f58a13d4fa7` order=0 depth=1
- target=`content:26888ae6c5524b7d37390940eb5069a6` parent=`structure:4732e8e360ecfb987bd245a12a5b6b36` order=0 depth=2
- target=`content:926e5b34cd24948ea06caa64fde61d4c` parent=`structure:4732e8e360ecfb987bd245a12a5b6b36` order=1 depth=2
- target=`content:36ab5672516c3735af9e958225f29f16` parent=`structure:4732e8e360ecfb987bd245a12a5b6b36` order=2 depth=2
- target=`structure:4ecd348e78efa753875bde4a9ba5850f` parent=`structure:4732e8e360ecfb987bd245a12a5b6b36` order=0 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:4732e8e360ecfb987bd245a12a5b6b36` target=`structure:84df34f0e8c21ee8e62f8f58a13d4fa7` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:26888ae6c5524b7d37390940eb5069a6` target=`structure:4732e8e360ecfb987bd245a12a5b6b36` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:926e5b34cd24948ea06caa64fde61d4c` target=`structure:4732e8e360ecfb987bd245a12a5b6b36` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:36ab5672516c3735af9e958225f29f16` target=`structure:4732e8e360ecfb987bd245a12a5b6b36` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:4ecd348e78efa753875bde4a9ba5850f` target=`structure:4732e8e360ecfb987bd245a12a5b6b36` source_node_id=`None` label='' diagnostic=—
- issue `STRUCTURAL_CANDIDATE_UNRESOLVED` entity=`candidate:87263f60933a46f61f7a55fc11e0b570`: Candidate is retained as diagnostic evidence, not an authoritative target. details={
  "proposed_type": "chapter",
  "source_node_ids": [
    "87390499-ad4c-587c-924e-4fd6b014f812"
  ]
}
- issue `STRUCTURAL_CANDIDATE_UNRESOLVED` entity=`candidate:d5099a857bf2e49f43bea666d186fe79`: Candidate is retained as diagnostic evidence, not an authoritative target. details={
  "proposed_type": "chapter",
  "source_node_ids": [
    "4171bbe1-ea86-522a-bff9-8bc2096c10dc"
  ]
}

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `blocked`
- Assembled readiness: `blocked`
- Readiness diagnostics:

```text
[
  {
    "code": "SOURCE_DISPOSITION_UNRESOLVED",
    "details": {},
    "entity_key": "87390499-ad4c-587c-924e-4fd6b014f812",
    "id": "8015373d-95d3-50fe-a392-9ea1e7f2e89c",
    "message": "A canonical source node has unresolved disposition.",
    "severity": "error"
  },
  {
    "code": "SOURCE_DISPOSITION_UNRESOLVED",
    "details": {},
    "entity_key": "4171bbe1-ea86-522a-bff9-8bc2096c10dc",
    "id": "934a3783-5272-5662-9178-3e79ddfa1153",
    "message": "A canonical source node has unresolved disposition.",
    "severity": "error"
  },
  {
    "code": "SOURCE_DISPOSITION_UNRESOLVED",
    "details": {},
    "entity_key": "c63f5912-d1ba-50d7-ae7e-ac9040a494cc",
    "id": "c94e84e2-6091-5e89-b4eb-ecb89bc28ac3",
    "message": "A canonical source node has unresolved disposition.",
    "severity": "error"
  },
  {
    "code": "STRUCTURAL_CANDIDATE_UNRESOLVED",
    "details": {
      "decision": "unresolved"
    },
    "entity_key": "candidate:87263f60933a46f61f7a55fc11e0b570",
    "id": "2f5f63b5-6b97-57bc-9633-38a5a807de6a",
    "message": "A structural candidate has no resolved structural disposition.",
    "severity": "error"
  },
  {
    "code": "STRUCTURAL_CANDIDATE_UNRESOLVED",
    "details": {
      "decision": "unresolved"
    },
    "entity_key": "candidate:d5099a857bf2e49f43bea666d186fe79",
    "id": "d1ca9fb9-6583-5319-a6dc-7297ee9aad3b",
    "message": "A structural candidate has no resolved structural disposition.",
    "severity": "error"
  },
  {
    "code": "STRUCTURAL_CANDIDATE_INFERRED",
    "details": {
      "decision": "inferred",
      "resolved_structure_key": "structure:4ecd348e78efa753875bde4a9ba5850f"
    },
    "entity_key": "candidate:e72a72aadb324d1f5f0d044012819c97",
    "id": "166d4868-ae67-5d80-bd31-e9bb2f9b65d4",
    "message": "An evidence-supported inferred structural boundary was materialized.",
    "severity": "warning"
  },
  {
    "code": "UNSTRUCTURED_CONTENT_PRESENT",
    "details": {},
    "entity_key": null,
    "id": "bb5230e0-6154-59eb-bf2e-cf39dd152297",
    "message": "The revision contains content without a resolved structural placement.",
    "severity": "warning"
  }
]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 3,
      "disposition_counts": {
        "unresolved": 3
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 3,
      "source_occurrence_count": 3,
      "structural_node_count": 3
    },
    "entity_key": "source-inventory",
    "id": "c203801c-0758-5368-a85f-636ca3fc30bc",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  },
  {
    "code": "SOURCE_OCCURRENCES_UNRESOLVED",
    "details": {
      "source_node_ids": [
        "4171bbe1-ea86-522a-bff9-8bc2096c10dc",
        "87390499-ad4c-587c-924e-4fd6b014f812",
        "c63f5912-d1ba-50d7-ae7e-ac9040a494cc"
      ]
    },
    "entity_key": "source-inventory",
    "id": "631689a4-dff7-5cb4-a960-2d1207e7b677",
    "message": "Canonical source occurrences are preserved without semantic ownership.",
    "severity": "warning"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Inconsistent heading typography without TOC** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F03`
- Fixture source digest: `403e375af81734cc7afc17c09d6c5aea9c4e355496bc572d235bf837ddf6f5a1`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F04 — Multiple sections on one page

- Synthetic source identity: `fixture://book-qualification/Q6-F04`
- Canonical source digest: `036100e31da7b995208078a62fcb687d918fdbda33ec7c8a3c955628307e9e88`
- Fixture source document ID: `27a568f4-c05c-5ef6-8d9c-05f828901c3e`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `a5cd9256-ad99-5ad2-ab37-2a49129d3752` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Matter'; target_label=`chapter`; target_node_id=`8f68a9be-98e9-53ff-b9a0-962c7573829d`
- TOC order=1; indent=1; page=1; label='1.1 Atoms'; target_label=`section_a`; target_node_id=`69b9343c-e7af-552a-8531-f12589ba83e5`
- TOC order=2; indent=1; page=1; label='1.2 Molecules'; target_label=`section_b`; target_node_id=`a463bd0a-630a-5bbb-9fa8-265c7d98d1f4`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Multiple sections on one page'
2. parent=`structure:f16e1c5d6c30b644c0c302d9654f9864`; type=`chapter`; order=0; title='Chapter 1: Matter'
3. parent=`structure:133e02a185456a9e642fa2c360774d91`; type=`section`; order=0; title='1.1 Atoms'
4. parent=`structure:133e02a185456a9e642fa2c360774d91`; type=`section`; order=1; title='1.2 Molecules'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Multiple sections on one page'; stable_key=`structure:f16e1c5d6c30b644c0c302d9654f9864`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Matter'; stable_key=`structure:133e02a185456a9e642fa2c360774d91`; parent=`structure:f16e1c5d6c30b644c0c302d9654f9864`; source_labels=['chapter']; source_node_ids=['8f68a9be-98e9-53ff-b9a0-962c7573829d']
    - order=0; type=`section`; title='1.1 Atoms'; stable_key=`structure:07614b42abf696d8225130a46590c18b`; parent=`structure:133e02a185456a9e642fa2c360774d91`; source_labels=['section_a']; source_node_ids=['69b9343c-e7af-552a-8531-f12589ba83e5']
    - order=1; type=`section`; title='1.2 Molecules'; stable_key=`structure:c625e284455153d9821a89886fcd48fd`; parent=`structure:133e02a185456a9e642fa2c360774d91`; source_labels=['section_b']; source_node_ids=['a463bd0a-630a-5bbb-9fa8-265c7d98d1f4']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body_a` | `54746ceb-f9df-5521-a8e6-25c37fcb8afb` | `included` | `included` |  | structure:07614b42abf696d8225130a46590c18b |
| `body_b` | `f7befeeb-f447-513c-8e93-2cdeedbaae13` | `included` | `included` |  | structure:c625e284455153d9821a89886fcd48fd |
| `chapter` | `8f68a9be-98e9-53ff-b9a0-962c7573829d` | `included` | `included` |  | structure:133e02a185456a9e642fa2c360774d91 |
| `section_a` | `69b9343c-e7af-552a-8531-f12589ba83e5` | `included` | `included` |  | structure:07614b42abf696d8225130a46590c18b |
| `section_b` | `a463bd0a-630a-5bbb-9fa8-265c7d98d1f4` | `included` | `included` |  | structure:c625e284455153d9821a89886fcd48fd |
| `toc` | `a5cd9256-ad99-5ad2-ab37-2a49129d3752` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body_a` | `54746ceb-f9df-5521-a8e6-25c37fcb8afb` | 1 | 2 | — | `paragraph` | `fixture://book-qualification/Q6-F04` page=1 offset=20 length=5 |
| `body_b` | `f7befeeb-f447-513c-8e93-2cdeedbaae13` | 1 | 4 | — | `paragraph` | `fixture://book-qualification/Q6-F04` page=1 offset=40 length=5 |
| `chapter` | `8f68a9be-98e9-53ff-b9a0-962c7573829d` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F04` page=1 offset=0 length=5 |
| `section_a` | `69b9343c-e7af-552a-8531-f12589ba83e5` | 1 | 1 | — | `heading` | `fixture://book-qualification/Q6-F04` page=1 offset=10 length=5 |
| `section_b` | `a463bd0a-630a-5bbb-9fa8-265c7d98d1f4` | 1 | 3 | — | `heading` | `fixture://book-qualification/Q6-F04` page=1 offset=30 length=5 |
| `toc` | `a5cd9256-ad99-5ad2-ab37-2a49129d3752` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F04` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `8f68a9be-98e9-53ff-b9a0-962c7573829d`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F04` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Matter
```

- Source node `section_a` / `69b9343c-e7af-552a-8531-f12589ba83e5`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F04` page=1 offset=10 length=5:

```text
Heading level 2
1.1
1.1 Atoms
```

- Source node `body_a` / `54746ceb-f9df-5521-a8e6-25c37fcb8afb`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F04` page=1 offset=20 length=5:

```text
Atoms have structure.
```

- Source node `section_b` / `a463bd0a-630a-5bbb-9fa8-265c7d98d1f4`; seq=3; parent=—; location=`fixture://book-qualification/Q6-F04` page=1 offset=30 length=5:

```text
Heading level 2
1.2
1.2 Molecules
```

- Source node `body_b` / `f7befeeb-f447-513c-8e93-2cdeedbaae13`; seq=4; parent=—; location=`fixture://book-qualification/Q6-F04` page=1 offset=40 length=5:

```text
Molecules contain atoms.
```

**Non-page source structures:**

- `toc` / `a5cd9256-ad99-5ad2-ab37-2a49129d3752`; source page=0; location=`fixture://book-qualification/Q6-F04` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Matter", "node_id": "8f68a9be-98e9-53ff-b9a0-962c7573829d", "page_number": 1}, {"indent_level": 1, "label": "1.1 Atoms", "node_id": "69b9343c-e7af-552a-8531-f12589ba83e5", "page_number": 1}, {"indent_level": 1, "label": "1.2 Molecules", "node_id": "a463bd0a-630a-5bbb-9fa8-265c7d98d1f4", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body_a` | `paragraph` | `paragraph` |
| `body_b` | `paragraph` | `paragraph` |
| `chapter` | `heading` | `heading` |
| `section_a` | `heading` | `heading` |
| `section_b` | `heading` | `heading` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:e3fd4feb917fa40700711e7eabd72512`; payload type `heading`; source labels=['chapter']; source node IDs=['8f68a9be-98e9-53ff-b9a0-962c7573829d'].

```text
Content block: content:e3fd4feb917fa40700711e7eabd72512
Source nodes: 8f68a9be-98e9-53ff-b9a0-962c7573829d
Source location: file=fixture://book-qualification/Q6-F04 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Multiple sections on one page[key=structure:f16e1c5d6c30b644c0c302d9654f9864, ref_order=0] > chapter:Chapter 1: Matter[key=structure:133e02a185456a9e642fa2c360774d91, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Matter
```

- Stable content reference `content:c87ea88386d83f3accfc4002e5c67560`; payload type `heading`; source labels=['section_a']; source node IDs=['69b9343c-e7af-552a-8531-f12589ba83e5'].

```text
Content block: content:c87ea88386d83f3accfc4002e5c67560
Source nodes: 69b9343c-e7af-552a-8531-f12589ba83e5
Source location: file=fixture://book-qualification/Q6-F04 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Multiple sections on one page[key=structure:f16e1c5d6c30b644c0c302d9654f9864, ref_order=0] > chapter:Chapter 1: Matter[key=structure:133e02a185456a9e642fa2c360774d91, ref_order=0] > section:1.1 Atoms[key=structure:07614b42abf696d8225130a46590c18b, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 2
1.1
1.1 Atoms
```

- Stable content reference `content:92d5fcb3157185312ade8b014e5488b5`; payload type `paragraph`; source labels=['body_a']; source node IDs=['54746ceb-f9df-5521-a8e6-25c37fcb8afb'].

```text
Content block: content:92d5fcb3157185312ade8b014e5488b5
Source nodes: 54746ceb-f9df-5521-a8e6-25c37fcb8afb
Source location: file=fixture://book-qualification/Q6-F04 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Multiple sections on one page[key=structure:f16e1c5d6c30b644c0c302d9654f9864, ref_order=1] > chapter:Chapter 1: Matter[key=structure:133e02a185456a9e642fa2c360774d91, ref_order=1] > section:1.1 Atoms[key=structure:07614b42abf696d8225130a46590c18b, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Atoms have structure.
```

- Stable content reference `content:e987ac8af7fff51d2874672ede359a74`; payload type `heading`; source labels=['section_b']; source node IDs=['a463bd0a-630a-5bbb-9fa8-265c7d98d1f4'].

```text
Content block: content:e987ac8af7fff51d2874672ede359a74
Source nodes: a463bd0a-630a-5bbb-9fa8-265c7d98d1f4
Source location: file=fixture://book-qualification/Q6-F04 page=1 offset=30 length=5 element_ref=[unspecified]
Structural reference: book:Multiple sections on one page[key=structure:f16e1c5d6c30b644c0c302d9654f9864, ref_order=0] > chapter:Chapter 1: Matter[key=structure:133e02a185456a9e642fa2c360774d91, ref_order=0] > section:1.2 Molecules[key=structure:c625e284455153d9821a89886fcd48fd, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 2
1.2
1.2 Molecules
```

- Stable content reference `content:78e4bced715bc91fc6c949d5f7708305`; payload type `paragraph`; source labels=['body_b']; source node IDs=['f7befeeb-f447-513c-8e93-2cdeedbaae13'].

```text
Content block: content:78e4bced715bc91fc6c949d5f7708305
Source nodes: f7befeeb-f447-513c-8e93-2cdeedbaae13
Source location: file=fixture://book-qualification/Q6-F04 page=1 offset=40 length=5 element_ref=[unspecified]
Structural reference: book:Multiple sections on one page[key=structure:f16e1c5d6c30b644c0c302d9654f9864, ref_order=1] > chapter:Chapter 1: Matter[key=structure:133e02a185456a9e642fa2c360774d91, ref_order=1] > section:1.2 Molecules[key=structure:c625e284455153d9821a89886fcd48fd, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Molecules contain atoms.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `supported` | `structural_evidence` | `content:78e4bced715bc91fc6c949d5f7708305` |
| `unit` | `supported` | `structural_evidence` | `content:92d5fcb3157185312ade8b014e5488b5` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `eabe1e34-019f-57d1-a131-0832fd0c4d1d`:** status=`supported`; method=`structural_evidence`; target=`content:92d5fcb3157185312ade8b014e5488b5`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "54746ceb-f9df-5521-a8e6-25c37fcb8afb"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `eabe1e34-019f-57d1-a131-0832fd0c4d1d`:** status=`supported`; method=`structural_evidence`; target=`content:78e4bced715bc91fc6c949d5f7708305`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "f7befeeb-f447-513c-8e93-2cdeedbaae13"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:78e4bced715bc91fc6c949d5f7708305` | `content/paragraph` | '' | ['body_b'] / ['f7befeeb-f447-513c-8e93-2cdeedbaae13'] | (1,) |
| `content:92d5fcb3157185312ade8b014e5488b5` | `content/paragraph` | '' | ['body_a'] / ['54746ceb-f9df-5521-a8e6-25c37fcb8afb'] | (1,) |
| `content:c87ea88386d83f3accfc4002e5c67560` | `content/heading` | '1.1 Atoms' | ['section_a'] / ['69b9343c-e7af-552a-8531-f12589ba83e5'] | (1,) |
| `content:e3fd4feb917fa40700711e7eabd72512` | `content/heading` | 'Chapter 1: Matter' | ['chapter'] / ['8f68a9be-98e9-53ff-b9a0-962c7573829d'] | (1,) |
| `content:e987ac8af7fff51d2874672ede359a74` | `content/heading` | '1.2 Molecules' | ['section_b'] / ['a463bd0a-630a-5bbb-9fa8-265c7d98d1f4'] | (1,) |
| `structure:07614b42abf696d8225130a46590c18b` | `structure/section` | '1.1 Atoms' | ['section_a'] / ['69b9343c-e7af-552a-8531-f12589ba83e5'] | (1,) |
| `structure:133e02a185456a9e642fa2c360774d91` | `structure/chapter` | 'Chapter 1: Matter' | ['chapter'] / ['8f68a9be-98e9-53ff-b9a0-962c7573829d'] | (1,) |
| `structure:c625e284455153d9821a89886fcd48fd` | `structure/section` | '1.2 Molecules' | ['section_b'] / ['a463bd0a-630a-5bbb-9fa8-265c7d98d1f4'] | (1,) |
| `structure:f16e1c5d6c30b644c0c302d9654f9864` | `structure/book` | 'Multiple sections on one page' | [] / [] | () |

**Ordered placements:**

- target=`structure:f16e1c5d6c30b644c0c302d9654f9864` parent=`[root]` order=0 depth=0
- target=`structure:133e02a185456a9e642fa2c360774d91` parent=`structure:f16e1c5d6c30b644c0c302d9654f9864` order=0 depth=1
- target=`content:e3fd4feb917fa40700711e7eabd72512` parent=`structure:133e02a185456a9e642fa2c360774d91` order=0 depth=2
- target=`structure:07614b42abf696d8225130a46590c18b` parent=`structure:133e02a185456a9e642fa2c360774d91` order=0 depth=2
- target=`content:c87ea88386d83f3accfc4002e5c67560` parent=`structure:07614b42abf696d8225130a46590c18b` order=0 depth=3
- target=`content:92d5fcb3157185312ade8b014e5488b5` parent=`structure:07614b42abf696d8225130a46590c18b` order=1 depth=3
- target=`structure:c625e284455153d9821a89886fcd48fd` parent=`structure:133e02a185456a9e642fa2c360774d91` order=1 depth=2
- target=`content:e987ac8af7fff51d2874672ede359a74` parent=`structure:c625e284455153d9821a89886fcd48fd` order=0 depth=3
- target=`content:78e4bced715bc91fc6c949d5f7708305` parent=`structure:c625e284455153d9821a89886fcd48fd` order=1 depth=3

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:133e02a185456a9e642fa2c360774d91` target=`structure:f16e1c5d6c30b644c0c302d9654f9864` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:e3fd4feb917fa40700711e7eabd72512` target=`structure:133e02a185456a9e642fa2c360774d91` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:07614b42abf696d8225130a46590c18b` target=`structure:133e02a185456a9e642fa2c360774d91` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:c87ea88386d83f3accfc4002e5c67560` target=`structure:07614b42abf696d8225130a46590c18b` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:92d5fcb3157185312ade8b014e5488b5` target=`structure:07614b42abf696d8225130a46590c18b` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:c625e284455153d9821a89886fcd48fd` target=`structure:133e02a185456a9e642fa2c360774d91` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:e987ac8af7fff51d2874672ede359a74` target=`structure:c625e284455153d9821a89886fcd48fd` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:78e4bced715bc91fc6c949d5f7708305` target=`structure:c625e284455153d9821a89886fcd48fd` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 5,
      "disposition_counts": {
        "included": 5,
        "non_content": 1
      },
      "learning_unit_mapping_count": 2,
      "source_disposition_count": 6,
      "source_occurrence_count": 6,
      "structural_node_count": 4
    },
    "entity_key": "source-inventory",
    "id": "e61deb39-0d78-5bbb-a85f-c20a1048d58a",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Multiple sections on one page** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F04`
- Fixture source digest: `036100e31da7b995208078a62fcb687d918fdbda33ec7c8a3c955628307e9e88`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F05 — Cross-page section and paragraph continuation

- Synthetic source identity: `fixture://book-qualification/Q6-F05`
- Canonical source digest: `ecd7036fee5e48fb2a74443b35157343b55e7df74bbeeabe555802c9af047543`
- Fixture source document ID: `1f6f574a-8b7b-5a4e-987a-e3c4d2800fb4`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `1ab57d73-a6c9-52f9-9bdf-20dcd42a30d9` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Matter'; target_label=`chapter`; target_node_id=`7d2501ba-bd31-5be5-8a2d-1d682fce9500`
- TOC order=1; indent=1; page=1; label='1.1 Atoms'; target_label=`section`; target_node_id=`6a04d1b3-0d56-5603-87c8-e86b2fe7781f`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Cross-page section and paragraph continuation'
2. parent=`structure:727c103225185459945af94c8ddee975`; type=`chapter`; order=0; title='Chapter 1: Matter'
3. parent=`structure:c86047521bd6ace47ce5449a65b7b614`; type=`section`; order=0; title='1.1 Atoms'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Cross-page section and paragraph continuation'; stable_key=`structure:727c103225185459945af94c8ddee975`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Matter'; stable_key=`structure:c86047521bd6ace47ce5449a65b7b614`; parent=`structure:727c103225185459945af94c8ddee975`; source_labels=['chapter']; source_node_ids=['7d2501ba-bd31-5be5-8a2d-1d682fce9500']
    - order=0; type=`section`; title='1.1 Atoms'; stable_key=`structure:42f81b5676bf6bd27ed81717e9f46554`; parent=`structure:c86047521bd6ace47ce5449a65b7b614`; source_labels=['section']; source_node_ids=['6a04d1b3-0d56-5603-87c8-e86b2fe7781f']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body_a` | `be59617d-875a-54e4-a3dd-ab7190333b09` | `included` | `included` |  | structure:42f81b5676bf6bd27ed81717e9f46554 |
| `body_b` | `524e99a4-f611-518d-aab7-80be0a7fc01b` | `included` | `included` |  | structure:42f81b5676bf6bd27ed81717e9f46554 |
| `chapter` | `7d2501ba-bd31-5be5-8a2d-1d682fce9500` | `included` | `included` |  | structure:c86047521bd6ace47ce5449a65b7b614 |
| `section` | `6a04d1b3-0d56-5603-87c8-e86b2fe7781f` | `included` | `included` |  | structure:42f81b5676bf6bd27ed81717e9f46554 |
| `toc` | `1ab57d73-a6c9-52f9-9bdf-20dcd42a30d9` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body_a` | `be59617d-875a-54e4-a3dd-ab7190333b09` | 1 | 2 | — | `paragraph` | `fixture://book-qualification/Q6-F05` page=1 offset=20 length=5 |
| `body_b` | `524e99a4-f611-518d-aab7-80be0a7fc01b` | 2 | 0 | `body_a` | `paragraph` | `fixture://book-qualification/Q6-F05` page=2 offset=0 length=5 |
| `chapter` | `7d2501ba-bd31-5be5-8a2d-1d682fce9500` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F05` page=1 offset=0 length=5 |
| `section` | `6a04d1b3-0d56-5603-87c8-e86b2fe7781f` | 1 | 1 | — | `heading` | `fixture://book-qualification/Q6-F05` page=1 offset=10 length=5 |
| `toc` | `1ab57d73-a6c9-52f9-9bdf-20dcd42a30d9` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F05` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `7d2501ba-bd31-5be5-8a2d-1d682fce9500`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F05` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Matter
```

- Source node `section` / `6a04d1b3-0d56-5603-87c8-e86b2fe7781f`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F05` page=1 offset=10 length=5:

```text
Heading level 2
1.1
1.1 Atoms
```

- Source node `body_a` / `be59617d-875a-54e4-a3dd-ab7190333b09`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F05` page=1 offset=20 length=5:

```text
The first part of the explanation.
```

**Source page 2:**

- Source node `body_b` / `524e99a4-f611-518d-aab7-80be0a7fc01b`; seq=0; parent=`body_a`; location=`fixture://book-qualification/Q6-F05` page=2 offset=0 length=5:

```text
The explanation continues on page two.
```

**Non-page source structures:**

- `toc` / `1ab57d73-a6c9-52f9-9bdf-20dcd42a30d9`; source page=0; location=`fixture://book-qualification/Q6-F05` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Matter", "node_id": "7d2501ba-bd31-5be5-8a2d-1d682fce9500", "page_number": 1}, {"indent_level": 1, "label": "1.1 Atoms", "node_id": "6a04d1b3-0d56-5603-87c8-e86b2fe7781f", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body_a` | `paragraph` | `paragraph` |
| `body_b` | `paragraph` | `paragraph` |
| `chapter` | `heading` | `heading` |
| `section` | `heading` | `heading` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:6bb0109c7d810b19e9f06230df4ef733`; payload type `heading`; source labels=['chapter']; source node IDs=['7d2501ba-bd31-5be5-8a2d-1d682fce9500'].

```text
Content block: content:6bb0109c7d810b19e9f06230df4ef733
Source nodes: 7d2501ba-bd31-5be5-8a2d-1d682fce9500
Source location: file=fixture://book-qualification/Q6-F05 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Cross-page section and paragraph continuation[key=structure:727c103225185459945af94c8ddee975, ref_order=0] > chapter:Chapter 1: Matter[key=structure:c86047521bd6ace47ce5449a65b7b614, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Matter
```

- Stable content reference `content:aacf166343d86b7f5cffbce3cd2db0af`; payload type `heading`; source labels=['section']; source node IDs=['6a04d1b3-0d56-5603-87c8-e86b2fe7781f'].

```text
Content block: content:aacf166343d86b7f5cffbce3cd2db0af
Source nodes: 6a04d1b3-0d56-5603-87c8-e86b2fe7781f
Source location: file=fixture://book-qualification/Q6-F05 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Cross-page section and paragraph continuation[key=structure:727c103225185459945af94c8ddee975, ref_order=0] > chapter:Chapter 1: Matter[key=structure:c86047521bd6ace47ce5449a65b7b614, ref_order=0] > section:1.1 Atoms[key=structure:42f81b5676bf6bd27ed81717e9f46554, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 2
1.1
1.1 Atoms
```

- Stable content reference `content:b9887d936b2636ec13997d36064b2d83`; payload type `paragraph`; source labels=['body_a']; source node IDs=['be59617d-875a-54e4-a3dd-ab7190333b09'].

```text
Content block: content:b9887d936b2636ec13997d36064b2d83
Source nodes: be59617d-875a-54e4-a3dd-ab7190333b09
Source location: file=fixture://book-qualification/Q6-F05 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Cross-page section and paragraph continuation[key=structure:727c103225185459945af94c8ddee975, ref_order=1] > chapter:Chapter 1: Matter[key=structure:c86047521bd6ace47ce5449a65b7b614, ref_order=1] > section:1.1 Atoms[key=structure:42f81b5676bf6bd27ed81717e9f46554, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
The first part of the explanation.
```

**Generated output for source page 2:**

- Stable content reference `content:97b1537ae7d29bd2b995b1df226a1f67`; payload type `paragraph`; source labels=['body_b']; source node IDs=['524e99a4-f611-518d-aab7-80be0a7fc01b'].

```text
Content block: content:97b1537ae7d29bd2b995b1df226a1f67
Source nodes: 524e99a4-f611-518d-aab7-80be0a7fc01b
Source location: file=fixture://book-qualification/Q6-F05 page=2 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Cross-page section and paragraph continuation[key=structure:727c103225185459945af94c8ddee975, ref_order=2] > chapter:Chapter 1: Matter[key=structure:c86047521bd6ace47ce5449a65b7b614, ref_order=2] > section:1.1 Atoms[key=structure:42f81b5676bf6bd27ed81717e9f46554, ref_order=2]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
The explanation continues on page two.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `supported` | `structural_evidence` | `content:97b1537ae7d29bd2b995b1df226a1f67` |
| `unit` | `supported` | `structural_evidence` | `content:b9887d936b2636ec13997d36064b2d83` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `e9210c0b-d763-5c1a-9af0-63a4b9afb881`:** status=`supported`; method=`structural_evidence`; target=`content:97b1537ae7d29bd2b995b1df226a1f67`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "524e99a4-f611-518d-aab7-80be0a7fc01b"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `e9210c0b-d763-5c1a-9af0-63a4b9afb881`:** status=`supported`; method=`structural_evidence`; target=`content:b9887d936b2636ec13997d36064b2d83`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "be59617d-875a-54e4-a3dd-ab7190333b09"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:6bb0109c7d810b19e9f06230df4ef733` | `content/heading` | 'Chapter 1: Matter' | ['chapter'] / ['7d2501ba-bd31-5be5-8a2d-1d682fce9500'] | (1,) |
| `content:97b1537ae7d29bd2b995b1df226a1f67` | `content/paragraph` | '' | ['body_b'] / ['524e99a4-f611-518d-aab7-80be0a7fc01b'] | (2,) |
| `content:aacf166343d86b7f5cffbce3cd2db0af` | `content/heading` | '1.1 Atoms' | ['section'] / ['6a04d1b3-0d56-5603-87c8-e86b2fe7781f'] | (1,) |
| `content:b9887d936b2636ec13997d36064b2d83` | `content/paragraph` | '' | ['body_a'] / ['be59617d-875a-54e4-a3dd-ab7190333b09'] | (1,) |
| `structure:42f81b5676bf6bd27ed81717e9f46554` | `structure/section` | '1.1 Atoms' | ['section'] / ['6a04d1b3-0d56-5603-87c8-e86b2fe7781f'] | (1,) |
| `structure:727c103225185459945af94c8ddee975` | `structure/book` | 'Cross-page section and paragraph continuation' | [] / [] | () |
| `structure:c86047521bd6ace47ce5449a65b7b614` | `structure/chapter` | 'Chapter 1: Matter' | ['chapter'] / ['7d2501ba-bd31-5be5-8a2d-1d682fce9500'] | (1,) |

**Ordered placements:**

- target=`structure:727c103225185459945af94c8ddee975` parent=`[root]` order=0 depth=0
- target=`structure:c86047521bd6ace47ce5449a65b7b614` parent=`structure:727c103225185459945af94c8ddee975` order=0 depth=1
- target=`content:6bb0109c7d810b19e9f06230df4ef733` parent=`structure:c86047521bd6ace47ce5449a65b7b614` order=0 depth=2
- target=`structure:42f81b5676bf6bd27ed81717e9f46554` parent=`structure:c86047521bd6ace47ce5449a65b7b614` order=0 depth=2
- target=`content:aacf166343d86b7f5cffbce3cd2db0af` parent=`structure:42f81b5676bf6bd27ed81717e9f46554` order=0 depth=3
- target=`content:b9887d936b2636ec13997d36064b2d83` parent=`structure:42f81b5676bf6bd27ed81717e9f46554` order=1 depth=3
- target=`content:97b1537ae7d29bd2b995b1df226a1f67` parent=`structure:42f81b5676bf6bd27ed81717e9f46554` order=2 depth=3

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:c86047521bd6ace47ce5449a65b7b614` target=`structure:727c103225185459945af94c8ddee975` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:6bb0109c7d810b19e9f06230df4ef733` target=`structure:c86047521bd6ace47ce5449a65b7b614` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:42f81b5676bf6bd27ed81717e9f46554` target=`structure:c86047521bd6ace47ce5449a65b7b614` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:aacf166343d86b7f5cffbce3cd2db0af` target=`structure:42f81b5676bf6bd27ed81717e9f46554` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:b9887d936b2636ec13997d36064b2d83` target=`structure:42f81b5676bf6bd27ed81717e9f46554` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:97b1537ae7d29bd2b995b1df226a1f67` target=`structure:42f81b5676bf6bd27ed81717e9f46554` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 4,
      "disposition_counts": {
        "included": 4,
        "non_content": 1
      },
      "learning_unit_mapping_count": 2,
      "source_disposition_count": 5,
      "source_occurrence_count": 5,
      "structural_node_count": 3
    },
    "entity_key": "source-inventory",
    "id": "6e7def67-778e-5f94-979d-0f9faaf2487f",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Cross-page section and paragraph continuation** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F05`
- Fixture source digest: `ecd7036fee5e48fb2a74443b35157343b55e7df74bbeeabe555802c9af047543`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F06 — Section boundary within one page

- Synthetic source identity: `fixture://book-qualification/Q6-F06`
- Canonical source digest: `d1b05c4c05311bb4dde7c3f5ac5fbdd21c1a3362c002b68ccc934039726ddacc`
- Fixture source document ID: `93a179d6-74f5-5823-8666-d649dc770781`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `50280e84-a061-5d6e-92af-b9d1167106e0` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Matter'; target_label=`chapter`; target_node_id=`f7a5c52a-8734-5213-84eb-e2b299156b5f`
- TOC order=1; indent=1; page=1; label='1.1 Atoms'; target_label=`section_a`; target_node_id=`054c6d1e-e67d-55dd-a1b2-a924a6cc3257`
- TOC order=2; indent=1; page=1; label='1.2 Molecules'; target_label=`section_b`; target_node_id=`7d39e3fa-4e7c-5d90-b995-e16c79d33430`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Section boundary within one page'
2. parent=`structure:ba5d29e716598add68209ae7fa8d2537`; type=`chapter`; order=0; title='Chapter 1: Matter'
3. parent=`structure:88154709f8a176b66dae8b81a3ec2dc8`; type=`section`; order=0; title='1.1 Atoms'
4. parent=`structure:88154709f8a176b66dae8b81a3ec2dc8`; type=`section`; order=1; title='1.2 Molecules'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Section boundary within one page'; stable_key=`structure:ba5d29e716598add68209ae7fa8d2537`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Matter'; stable_key=`structure:88154709f8a176b66dae8b81a3ec2dc8`; parent=`structure:ba5d29e716598add68209ae7fa8d2537`; source_labels=['chapter']; source_node_ids=['f7a5c52a-8734-5213-84eb-e2b299156b5f']
    - order=0; type=`section`; title='1.1 Atoms'; stable_key=`structure:a9c47872214caba75d09ab58addb2232`; parent=`structure:88154709f8a176b66dae8b81a3ec2dc8`; source_labels=['section_a']; source_node_ids=['054c6d1e-e67d-55dd-a1b2-a924a6cc3257']
    - order=1; type=`section`; title='1.2 Molecules'; stable_key=`structure:aa39043f85e1d2a7806d0ef9d2ef4483`; parent=`structure:88154709f8a176b66dae8b81a3ec2dc8`; source_labels=['section_b']; source_node_ids=['7d39e3fa-4e7c-5d90-b995-e16c79d33430']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body_a` | `fa8d8fbd-b2e9-5cb3-a086-1ec554dce58d` | `included` | `included` |  | structure:a9c47872214caba75d09ab58addb2232 |
| `body_b` | `a420ff2a-d5cd-543f-bb61-584d273a6f06` | `included` | `included` |  | structure:aa39043f85e1d2a7806d0ef9d2ef4483 |
| `chapter` | `f7a5c52a-8734-5213-84eb-e2b299156b5f` | `included` | `included` |  | structure:88154709f8a176b66dae8b81a3ec2dc8 |
| `section_a` | `054c6d1e-e67d-55dd-a1b2-a924a6cc3257` | `included` | `included` |  | structure:a9c47872214caba75d09ab58addb2232 |
| `section_b` | `7d39e3fa-4e7c-5d90-b995-e16c79d33430` | `included` | `included` |  | structure:aa39043f85e1d2a7806d0ef9d2ef4483 |
| `toc` | `50280e84-a061-5d6e-92af-b9d1167106e0` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body_a` | `fa8d8fbd-b2e9-5cb3-a086-1ec554dce58d` | 1 | 2 | — | `paragraph` | `fixture://book-qualification/Q6-F06` page=1 offset=20 length=5 |
| `body_b` | `a420ff2a-d5cd-543f-bb61-584d273a6f06` | 1 | 4 | — | `paragraph` | `fixture://book-qualification/Q6-F06` page=1 offset=40 length=5 |
| `chapter` | `f7a5c52a-8734-5213-84eb-e2b299156b5f` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F06` page=1 offset=0 length=5 |
| `section_a` | `054c6d1e-e67d-55dd-a1b2-a924a6cc3257` | 1 | 1 | — | `heading` | `fixture://book-qualification/Q6-F06` page=1 offset=10 length=5 |
| `section_b` | `7d39e3fa-4e7c-5d90-b995-e16c79d33430` | 1 | 3 | — | `heading` | `fixture://book-qualification/Q6-F06` page=1 offset=30 length=5 |
| `toc` | `50280e84-a061-5d6e-92af-b9d1167106e0` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F06` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `f7a5c52a-8734-5213-84eb-e2b299156b5f`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F06` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Matter
```

- Source node `section_a` / `054c6d1e-e67d-55dd-a1b2-a924a6cc3257`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F06` page=1 offset=10 length=5:

```text
Heading level 2
1.1
1.1 Atoms
```

- Source node `body_a` / `fa8d8fbd-b2e9-5cb3-a086-1ec554dce58d`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F06` page=1 offset=20 length=5:

```text
End of the first section.
```

- Source node `section_b` / `7d39e3fa-4e7c-5d90-b995-e16c79d33430`; seq=3; parent=—; location=`fixture://book-qualification/Q6-F06` page=1 offset=30 length=5:

```text
Heading level 2
1.2
1.2 Molecules
```

- Source node `body_b` / `a420ff2a-d5cd-543f-bb61-584d273a6f06`; seq=4; parent=—; location=`fixture://book-qualification/Q6-F06` page=1 offset=40 length=5:

```text
Start of the next section.
```

**Non-page source structures:**

- `toc` / `50280e84-a061-5d6e-92af-b9d1167106e0`; source page=0; location=`fixture://book-qualification/Q6-F06` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Matter", "node_id": "f7a5c52a-8734-5213-84eb-e2b299156b5f", "page_number": 1}, {"indent_level": 1, "label": "1.1 Atoms", "node_id": "054c6d1e-e67d-55dd-a1b2-a924a6cc3257", "page_number": 1}, {"indent_level": 1, "label": "1.2 Molecules", "node_id": "7d39e3fa-4e7c-5d90-b995-e16c79d33430", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body_a` | `paragraph` | `paragraph` |
| `body_b` | `paragraph` | `paragraph` |
| `chapter` | `heading` | `heading` |
| `section_a` | `heading` | `heading` |
| `section_b` | `heading` | `heading` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:67c7bd59e0294e416792ad722fefa115`; payload type `heading`; source labels=['chapter']; source node IDs=['f7a5c52a-8734-5213-84eb-e2b299156b5f'].

```text
Content block: content:67c7bd59e0294e416792ad722fefa115
Source nodes: f7a5c52a-8734-5213-84eb-e2b299156b5f
Source location: file=fixture://book-qualification/Q6-F06 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Section boundary within one page[key=structure:ba5d29e716598add68209ae7fa8d2537, ref_order=0] > chapter:Chapter 1: Matter[key=structure:88154709f8a176b66dae8b81a3ec2dc8, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Matter
```

- Stable content reference `content:356e4b7d5b92b01e36b532cbc807a71d`; payload type `heading`; source labels=['section_a']; source node IDs=['054c6d1e-e67d-55dd-a1b2-a924a6cc3257'].

```text
Content block: content:356e4b7d5b92b01e36b532cbc807a71d
Source nodes: 054c6d1e-e67d-55dd-a1b2-a924a6cc3257
Source location: file=fixture://book-qualification/Q6-F06 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Section boundary within one page[key=structure:ba5d29e716598add68209ae7fa8d2537, ref_order=0] > chapter:Chapter 1: Matter[key=structure:88154709f8a176b66dae8b81a3ec2dc8, ref_order=0] > section:1.1 Atoms[key=structure:a9c47872214caba75d09ab58addb2232, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 2
1.1
1.1 Atoms
```

- Stable content reference `content:a2e2b7cc46b5ca2cc7af84786d530a83`; payload type `paragraph`; source labels=['body_a']; source node IDs=['fa8d8fbd-b2e9-5cb3-a086-1ec554dce58d'].

```text
Content block: content:a2e2b7cc46b5ca2cc7af84786d530a83
Source nodes: fa8d8fbd-b2e9-5cb3-a086-1ec554dce58d
Source location: file=fixture://book-qualification/Q6-F06 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Section boundary within one page[key=structure:ba5d29e716598add68209ae7fa8d2537, ref_order=1] > chapter:Chapter 1: Matter[key=structure:88154709f8a176b66dae8b81a3ec2dc8, ref_order=1] > section:1.1 Atoms[key=structure:a9c47872214caba75d09ab58addb2232, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
End of the first section.
```

- Stable content reference `content:e62d171a4e8da9875cb667b70c9565fc`; payload type `heading`; source labels=['section_b']; source node IDs=['7d39e3fa-4e7c-5d90-b995-e16c79d33430'].

```text
Content block: content:e62d171a4e8da9875cb667b70c9565fc
Source nodes: 7d39e3fa-4e7c-5d90-b995-e16c79d33430
Source location: file=fixture://book-qualification/Q6-F06 page=1 offset=30 length=5 element_ref=[unspecified]
Structural reference: book:Section boundary within one page[key=structure:ba5d29e716598add68209ae7fa8d2537, ref_order=0] > chapter:Chapter 1: Matter[key=structure:88154709f8a176b66dae8b81a3ec2dc8, ref_order=0] > section:1.2 Molecules[key=structure:aa39043f85e1d2a7806d0ef9d2ef4483, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 2
1.2
1.2 Molecules
```

- Stable content reference `content:535ef7b0798021b426885eec587fe47e`; payload type `paragraph`; source labels=['body_b']; source node IDs=['a420ff2a-d5cd-543f-bb61-584d273a6f06'].

```text
Content block: content:535ef7b0798021b426885eec587fe47e
Source nodes: a420ff2a-d5cd-543f-bb61-584d273a6f06
Source location: file=fixture://book-qualification/Q6-F06 page=1 offset=40 length=5 element_ref=[unspecified]
Structural reference: book:Section boundary within one page[key=structure:ba5d29e716598add68209ae7fa8d2537, ref_order=1] > chapter:Chapter 1: Matter[key=structure:88154709f8a176b66dae8b81a3ec2dc8, ref_order=1] > section:1.2 Molecules[key=structure:aa39043f85e1d2a7806d0ef9d2ef4483, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Start of the next section.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `supported` | `structural_evidence` | `content:535ef7b0798021b426885eec587fe47e` |
| `unit` | `supported` | `structural_evidence` | `content:a2e2b7cc46b5ca2cc7af84786d530a83` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `327a03d5-a056-5d73-b70c-cda9d162ff98`:** status=`supported`; method=`structural_evidence`; target=`content:535ef7b0798021b426885eec587fe47e`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "a420ff2a-d5cd-543f-bb61-584d273a6f06"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `327a03d5-a056-5d73-b70c-cda9d162ff98`:** status=`supported`; method=`structural_evidence`; target=`content:a2e2b7cc46b5ca2cc7af84786d530a83`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "fa8d8fbd-b2e9-5cb3-a086-1ec554dce58d"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:356e4b7d5b92b01e36b532cbc807a71d` | `content/heading` | '1.1 Atoms' | ['section_a'] / ['054c6d1e-e67d-55dd-a1b2-a924a6cc3257'] | (1,) |
| `content:535ef7b0798021b426885eec587fe47e` | `content/paragraph` | '' | ['body_b'] / ['a420ff2a-d5cd-543f-bb61-584d273a6f06'] | (1,) |
| `content:67c7bd59e0294e416792ad722fefa115` | `content/heading` | 'Chapter 1: Matter' | ['chapter'] / ['f7a5c52a-8734-5213-84eb-e2b299156b5f'] | (1,) |
| `content:a2e2b7cc46b5ca2cc7af84786d530a83` | `content/paragraph` | '' | ['body_a'] / ['fa8d8fbd-b2e9-5cb3-a086-1ec554dce58d'] | (1,) |
| `content:e62d171a4e8da9875cb667b70c9565fc` | `content/heading` | '1.2 Molecules' | ['section_b'] / ['7d39e3fa-4e7c-5d90-b995-e16c79d33430'] | (1,) |
| `structure:88154709f8a176b66dae8b81a3ec2dc8` | `structure/chapter` | 'Chapter 1: Matter' | ['chapter'] / ['f7a5c52a-8734-5213-84eb-e2b299156b5f'] | (1,) |
| `structure:a9c47872214caba75d09ab58addb2232` | `structure/section` | '1.1 Atoms' | ['section_a'] / ['054c6d1e-e67d-55dd-a1b2-a924a6cc3257'] | (1,) |
| `structure:aa39043f85e1d2a7806d0ef9d2ef4483` | `structure/section` | '1.2 Molecules' | ['section_b'] / ['7d39e3fa-4e7c-5d90-b995-e16c79d33430'] | (1,) |
| `structure:ba5d29e716598add68209ae7fa8d2537` | `structure/book` | 'Section boundary within one page' | [] / [] | () |

**Ordered placements:**

- target=`structure:ba5d29e716598add68209ae7fa8d2537` parent=`[root]` order=0 depth=0
- target=`structure:88154709f8a176b66dae8b81a3ec2dc8` parent=`structure:ba5d29e716598add68209ae7fa8d2537` order=0 depth=1
- target=`content:67c7bd59e0294e416792ad722fefa115` parent=`structure:88154709f8a176b66dae8b81a3ec2dc8` order=0 depth=2
- target=`structure:a9c47872214caba75d09ab58addb2232` parent=`structure:88154709f8a176b66dae8b81a3ec2dc8` order=0 depth=2
- target=`content:356e4b7d5b92b01e36b532cbc807a71d` parent=`structure:a9c47872214caba75d09ab58addb2232` order=0 depth=3
- target=`content:a2e2b7cc46b5ca2cc7af84786d530a83` parent=`structure:a9c47872214caba75d09ab58addb2232` order=1 depth=3
- target=`structure:aa39043f85e1d2a7806d0ef9d2ef4483` parent=`structure:88154709f8a176b66dae8b81a3ec2dc8` order=1 depth=2
- target=`content:e62d171a4e8da9875cb667b70c9565fc` parent=`structure:aa39043f85e1d2a7806d0ef9d2ef4483` order=0 depth=3
- target=`content:535ef7b0798021b426885eec587fe47e` parent=`structure:aa39043f85e1d2a7806d0ef9d2ef4483` order=1 depth=3

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:88154709f8a176b66dae8b81a3ec2dc8` target=`structure:ba5d29e716598add68209ae7fa8d2537` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:67c7bd59e0294e416792ad722fefa115` target=`structure:88154709f8a176b66dae8b81a3ec2dc8` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:a9c47872214caba75d09ab58addb2232` target=`structure:88154709f8a176b66dae8b81a3ec2dc8` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:356e4b7d5b92b01e36b532cbc807a71d` target=`structure:a9c47872214caba75d09ab58addb2232` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:a2e2b7cc46b5ca2cc7af84786d530a83` target=`structure:a9c47872214caba75d09ab58addb2232` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:aa39043f85e1d2a7806d0ef9d2ef4483` target=`structure:88154709f8a176b66dae8b81a3ec2dc8` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:e62d171a4e8da9875cb667b70c9565fc` target=`structure:aa39043f85e1d2a7806d0ef9d2ef4483` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:535ef7b0798021b426885eec587fe47e` target=`structure:aa39043f85e1d2a7806d0ef9d2ef4483` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 5,
      "disposition_counts": {
        "included": 5,
        "non_content": 1
      },
      "learning_unit_mapping_count": 2,
      "source_disposition_count": 6,
      "source_occurrence_count": 6,
      "structural_node_count": 4
    },
    "entity_key": "source-inventory",
    "id": "66fb8417-7f96-5167-9285-991a5c3d9de0",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Section boundary within one page** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F06`
- Fixture source digest: `d1b05c4c05311bb4dde7c3f5ac5fbdd21c1a3362c002b68ccc934039726ddacc`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F07 — One-node learning unit

- Synthetic source identity: `fixture://book-qualification/Q6-F07`
- Canonical source digest: `4d1b1b1f85c2b36580c148e050528d56df514586e0dbfe1198b33836292d7c19`
- Fixture source document ID: `924a1958-d070-56f7-9656-4f1e630a4295`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `1387b37b-1b36-58df-a52e-3df86a7f654a` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: One node'; target_label=`chapter`; target_node_id=`994e579c-0250-5611-990b-50a9ebadca08`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='One-node learning unit'
2. parent=`structure:2df1f3280ee1d7f04c6e4ae45c2462df`; type=`chapter`; order=0; title='Chapter 1: One node'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='One-node learning unit'; stable_key=`structure:2df1f3280ee1d7f04c6e4ae45c2462df`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: One node'; stable_key=`structure:3f8c104f1076b5248349c0c4d768e9e5`; parent=`structure:2df1f3280ee1d7f04c6e4ae45c2462df`; source_labels=['chapter']; source_node_ids=['994e579c-0250-5611-990b-50a9ebadca08']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `chapter` | `994e579c-0250-5611-990b-50a9ebadca08` | `included` | `included` |  | structure:3f8c104f1076b5248349c0c4d768e9e5 |
| `only_node` | `3e3c984f-1c5c-5c92-a5f1-718fd94e545b` | `included` | `included` |  | structure:3f8c104f1076b5248349c0c4d768e9e5 |
| `toc` | `1387b37b-1b36-58df-a52e-3df86a7f654a` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `chapter` | `994e579c-0250-5611-990b-50a9ebadca08` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F07` page=1 offset=0 length=5 |
| `only_node` | `3e3c984f-1c5c-5c92-a5f1-718fd94e545b` | 1 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F07` page=1 offset=10 length=5 |
| `toc` | `1387b37b-1b36-58df-a52e-3df86a7f654a` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F07` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `994e579c-0250-5611-990b-50a9ebadca08`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F07` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: One node
```

- Source node `only_node` / `3e3c984f-1c5c-5c92-a5f1-718fd94e545b`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F07` page=1 offset=10 length=5:

```text
A single source node is a valid unit.
```

**Non-page source structures:**

- `toc` / `1387b37b-1b36-58df-a52e-3df86a7f654a`; source page=0; location=`fixture://book-qualification/Q6-F07` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: One node", "node_id": "994e579c-0250-5611-990b-50a9ebadca08", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `chapter` | `heading` | `heading` |
| `only_node` | `paragraph` | `paragraph` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:064f925f8d6dc643c89b7d9a6e5ab270`; payload type `heading`; source labels=['chapter']; source node IDs=['994e579c-0250-5611-990b-50a9ebadca08'].

```text
Content block: content:064f925f8d6dc643c89b7d9a6e5ab270
Source nodes: 994e579c-0250-5611-990b-50a9ebadca08
Source location: file=fixture://book-qualification/Q6-F07 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:One-node learning unit[key=structure:2df1f3280ee1d7f04c6e4ae45c2462df, ref_order=0] > chapter:Chapter 1: One node[key=structure:3f8c104f1076b5248349c0c4d768e9e5, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: One node
```

- Stable content reference `content:72c271031426446d232540318ba01224`; payload type `paragraph`; source labels=['only_node']; source node IDs=['3e3c984f-1c5c-5c92-a5f1-718fd94e545b'].

```text
Content block: content:72c271031426446d232540318ba01224
Source nodes: 3e3c984f-1c5c-5c92-a5f1-718fd94e545b
Source location: file=fixture://book-qualification/Q6-F07 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:One-node learning unit[key=structure:2df1f3280ee1d7f04c6e4ae45c2462df, ref_order=1] > chapter:Chapter 1: One node[key=structure:3f8c104f1076b5248349c0c4d768e9e5, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
A single source node is a valid unit.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `exact` | `structural_evidence` | `content:72c271031426446d232540318ba01224` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `079b7afa-d90b-54b4-8255-166c2b40065b`:** status=`exact`; method=`structural_evidence`; target=`content:72c271031426446d232540318ba01224`; confidence=1.0; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "high",
    "kind": "canonical_source_node_overlap",
    "reference": "3e3c984f-1c5c-5c92-a5f1-718fd94e545b"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:064f925f8d6dc643c89b7d9a6e5ab270` | `content/heading` | 'Chapter 1: One node' | ['chapter'] / ['994e579c-0250-5611-990b-50a9ebadca08'] | (1,) |
| `content:72c271031426446d232540318ba01224` | `content/paragraph` | '' | ['only_node'] / ['3e3c984f-1c5c-5c92-a5f1-718fd94e545b'] | (1,) |
| `structure:2df1f3280ee1d7f04c6e4ae45c2462df` | `structure/book` | 'One-node learning unit' | [] / [] | () |
| `structure:3f8c104f1076b5248349c0c4d768e9e5` | `structure/chapter` | 'Chapter 1: One node' | ['chapter'] / ['994e579c-0250-5611-990b-50a9ebadca08'] | (1,) |

**Ordered placements:**

- target=`structure:2df1f3280ee1d7f04c6e4ae45c2462df` parent=`[root]` order=0 depth=0
- target=`structure:3f8c104f1076b5248349c0c4d768e9e5` parent=`structure:2df1f3280ee1d7f04c6e4ae45c2462df` order=0 depth=1
- target=`content:064f925f8d6dc643c89b7d9a6e5ab270` parent=`structure:3f8c104f1076b5248349c0c4d768e9e5` order=0 depth=2
- target=`content:72c271031426446d232540318ba01224` parent=`structure:3f8c104f1076b5248349c0c4d768e9e5` order=1 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:3f8c104f1076b5248349c0c4d768e9e5` target=`structure:2df1f3280ee1d7f04c6e4ae45c2462df` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:064f925f8d6dc643c89b7d9a6e5ab270` target=`structure:3f8c104f1076b5248349c0c4d768e9e5` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:72c271031426446d232540318ba01224` target=`structure:3f8c104f1076b5248349c0c4d768e9e5` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 2,
      "disposition_counts": {
        "included": 2,
        "non_content": 1
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 3,
      "source_occurrence_count": 3,
      "structural_node_count": 2
    },
    "entity_key": "source-inventory",
    "id": "b8d156d3-4fc9-5ee4-a5e8-74bd118d0302",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **One-node learning unit** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F07`
- Fixture source digest: `4d1b1b1f85c2b36580c148e050528d56df514586e0dbfe1198b33836292d7c19`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F08 — Exercise-heavy textbook

- Synthetic source identity: `fixture://book-qualification/Q6-F08`
- Canonical source digest: `e9600a4d3a9167dbf3fbe1de528a8033f742a60d6b810e842551af6b63ce6c21`
- Fixture source document ID: `da0b7ed0-a4f3-5aaf-965b-fd8679713b47`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `538ad6a0-c122-5d39-b13e-18fa9724e970` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Practice'; target_label=`chapter`; target_node_id=`20275f25-2190-5fe7-9e04-32a55ecd8bfb`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Exercise-heavy textbook'
2. parent=`structure:cb351c8e2d154da3f91161a218439368`; type=`chapter`; order=0; title='Chapter 1: Practice'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Exercise-heavy textbook'; stable_key=`structure:cb351c8e2d154da3f91161a218439368`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Practice'; stable_key=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d`; parent=`structure:cb351c8e2d154da3f91161a218439368`; source_labels=['chapter']; source_node_ids=['20275f25-2190-5fe7-9e04-32a55ecd8bfb']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `chapter` | `20275f25-2190-5fe7-9e04-32a55ecd8bfb` | `included` | `included` |  | structure:bb7dbb0d00f2a7afa1cd63dfc084268d |
| `exercise_a` | `05f828c2-aa51-5822-86ad-8234ad127025` | `included` | `included` |  | structure:bb7dbb0d00f2a7afa1cd63dfc084268d |
| `exercise_b` | `c609724c-8dec-504a-b358-1a158ccd7ad7` | `included` | `included` |  | structure:bb7dbb0d00f2a7afa1cd63dfc084268d |
| `exercise_c` | `64bb646e-819a-5862-b03a-95e92ba0530a` | `included` | `included` |  | structure:bb7dbb0d00f2a7afa1cd63dfc084268d |
| `toc` | `538ad6a0-c122-5d39-b13e-18fa9724e970` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `chapter` | `20275f25-2190-5fe7-9e04-32a55ecd8bfb` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F08` page=1 offset=0 length=5 |
| `exercise_a` | `05f828c2-aa51-5822-86ad-8234ad127025` | 1 | 1 | — | `exercise` | `fixture://book-qualification/Q6-F08` page=1 offset=10 length=5 |
| `exercise_b` | `c609724c-8dec-504a-b358-1a158ccd7ad7` | 1 | 2 | — | `exercise` | `fixture://book-qualification/Q6-F08` page=1 offset=20 length=5 |
| `exercise_c` | `64bb646e-819a-5862-b03a-95e92ba0530a` | 1 | 3 | — | `exercise` | `fixture://book-qualification/Q6-F08` page=1 offset=30 length=5 |
| `toc` | `538ad6a0-c122-5d39-b13e-18fa9724e970` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F08` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `20275f25-2190-5fe7-9e04-32a55ecd8bfb`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F08` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Practice
```

- Source node `exercise_a` / `05f828c2-aa51-5822-86ad-8234ad127025`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F08` page=1 offset=10 length=5:

```text
Exercise (problem)
Compute 2+2
```

- Source node `exercise_b` / `c609724c-8dec-504a-b358-1a158ccd7ad7`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F08` page=1 offset=20 length=5:

```text
Exercise (short_answer)
Define atom
```

- Source node `exercise_c` / `64bb646e-819a-5862-b03a-95e92ba0530a`; seq=3; parent=—; location=`fixture://book-qualification/Q6-F08` page=1 offset=30 length=5:

```text
Exercise (true_false)
Matter has mass
```

**Non-page source structures:**

- `toc` / `538ad6a0-c122-5d39-b13e-18fa9724e970`; source page=0; location=`fixture://book-qualification/Q6-F08` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Practice", "node_id": "20275f25-2190-5fe7-9e04-32a55ecd8bfb", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `chapter` | `heading` | `heading` |
| `exercise_a` | `exercise` | `exercise` |
| `exercise_b` | `exercise` | `exercise` |
| `exercise_c` | `exercise` | `exercise` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:27f49093d785400896f1489af538c864`; payload type `heading`; source labels=['chapter']; source node IDs=['20275f25-2190-5fe7-9e04-32a55ecd8bfb'].

```text
Content block: content:27f49093d785400896f1489af538c864
Source nodes: 20275f25-2190-5fe7-9e04-32a55ecd8bfb
Source location: file=fixture://book-qualification/Q6-F08 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Exercise-heavy textbook[key=structure:cb351c8e2d154da3f91161a218439368, ref_order=0] > chapter:Chapter 1: Practice[key=structure:bb7dbb0d00f2a7afa1cd63dfc084268d, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Practice
```

- Stable content reference `content:2c53e1ea5370166a799873f41dcdb5ca`; payload type `exercise`; source labels=['exercise_a']; source node IDs=['05f828c2-aa51-5822-86ad-8234ad127025'].

```text
Content block: content:2c53e1ea5370166a799873f41dcdb5ca
Source nodes: 05f828c2-aa51-5822-86ad-8234ad127025
Source location: file=fixture://book-qualification/Q6-F08 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Exercise-heavy textbook[key=structure:cb351c8e2d154da3f91161a218439368, ref_order=1] > chapter:Chapter 1: Practice[key=structure:bb7dbb0d00f2a7afa1cd63dfc084268d, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (exercise):
Exercise (problem)
Compute 2+2
```

- Stable content reference `content:aa96c17eff5b3ae31e0c74c3b9a86716`; payload type `exercise`; source labels=['exercise_b']; source node IDs=['c609724c-8dec-504a-b358-1a158ccd7ad7'].

```text
Content block: content:aa96c17eff5b3ae31e0c74c3b9a86716
Source nodes: c609724c-8dec-504a-b358-1a158ccd7ad7
Source location: file=fixture://book-qualification/Q6-F08 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Exercise-heavy textbook[key=structure:cb351c8e2d154da3f91161a218439368, ref_order=2] > chapter:Chapter 1: Practice[key=structure:bb7dbb0d00f2a7afa1cd63dfc084268d, ref_order=2]
Transformation lineage: canonical_source_preserved
Payload (exercise):
Exercise (short_answer)
Define atom
```

- Stable content reference `content:61ec991e39d934f286dd855c24e64d28`; payload type `exercise`; source labels=['exercise_c']; source node IDs=['64bb646e-819a-5862-b03a-95e92ba0530a'].

```text
Content block: content:61ec991e39d934f286dd855c24e64d28
Source nodes: 64bb646e-819a-5862-b03a-95e92ba0530a
Source location: file=fixture://book-qualification/Q6-F08 page=1 offset=30 length=5 element_ref=[unspecified]
Structural reference: book:Exercise-heavy textbook[key=structure:cb351c8e2d154da3f91161a218439368, ref_order=3] > chapter:Chapter 1: Practice[key=structure:bb7dbb0d00f2a7afa1cd63dfc084268d, ref_order=3]
Transformation lineage: canonical_source_preserved
Payload (exercise):
Exercise (true_false)
Matter has mass
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `supported` | `structural_evidence` | `content:2c53e1ea5370166a799873f41dcdb5ca` |
| `unit` | `supported` | `structural_evidence` | `content:61ec991e39d934f286dd855c24e64d28` |
| `unit` | `supported` | `structural_evidence` | `content:aa96c17eff5b3ae31e0c74c3b9a86716` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `1da8050d-4e03-5918-ab32-bd9214e4034d`:** status=`supported`; method=`structural_evidence`; target=`content:2c53e1ea5370166a799873f41dcdb5ca`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "05f828c2-aa51-5822-86ad-8234ad127025"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `1da8050d-4e03-5918-ab32-bd9214e4034d`:** status=`supported`; method=`structural_evidence`; target=`content:61ec991e39d934f286dd855c24e64d28`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "64bb646e-819a-5862-b03a-95e92ba0530a"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `1da8050d-4e03-5918-ab32-bd9214e4034d`:** status=`supported`; method=`structural_evidence`; target=`content:aa96c17eff5b3ae31e0c74c3b9a86716`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "c609724c-8dec-504a-b358-1a158ccd7ad7"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:27f49093d785400896f1489af538c864` | `content/heading` | 'Chapter 1: Practice' | ['chapter'] / ['20275f25-2190-5fe7-9e04-32a55ecd8bfb'] | (1,) |
| `content:2c53e1ea5370166a799873f41dcdb5ca` | `content/exercise` | '' | ['exercise_a'] / ['05f828c2-aa51-5822-86ad-8234ad127025'] | (1,) |
| `content:61ec991e39d934f286dd855c24e64d28` | `content/exercise` | '' | ['exercise_c'] / ['64bb646e-819a-5862-b03a-95e92ba0530a'] | (1,) |
| `content:aa96c17eff5b3ae31e0c74c3b9a86716` | `content/exercise` | '' | ['exercise_b'] / ['c609724c-8dec-504a-b358-1a158ccd7ad7'] | (1,) |
| `structure:bb7dbb0d00f2a7afa1cd63dfc084268d` | `structure/chapter` | 'Chapter 1: Practice' | ['chapter'] / ['20275f25-2190-5fe7-9e04-32a55ecd8bfb'] | (1,) |
| `structure:cb351c8e2d154da3f91161a218439368` | `structure/book` | 'Exercise-heavy textbook' | [] / [] | () |

**Ordered placements:**

- target=`structure:cb351c8e2d154da3f91161a218439368` parent=`[root]` order=0 depth=0
- target=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` parent=`structure:cb351c8e2d154da3f91161a218439368` order=0 depth=1
- target=`content:27f49093d785400896f1489af538c864` parent=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` order=0 depth=2
- target=`content:2c53e1ea5370166a799873f41dcdb5ca` parent=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` order=1 depth=2
- target=`content:aa96c17eff5b3ae31e0c74c3b9a86716` parent=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` order=2 depth=2
- target=`content:61ec991e39d934f286dd855c24e64d28` parent=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` order=3 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` target=`structure:cb351c8e2d154da3f91161a218439368` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:27f49093d785400896f1489af538c864` target=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:2c53e1ea5370166a799873f41dcdb5ca` target=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:aa96c17eff5b3ae31e0c74c3b9a86716` target=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:61ec991e39d934f286dd855c24e64d28` target=`structure:bb7dbb0d00f2a7afa1cd63dfc084268d` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 4,
      "disposition_counts": {
        "included": 4,
        "non_content": 1
      },
      "learning_unit_mapping_count": 3,
      "source_disposition_count": 5,
      "source_occurrence_count": 5,
      "structural_node_count": 2
    },
    "entity_key": "source-inventory",
    "id": "db84e58c-df60-59e6-b188-9c3effd18ca8",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Exercise-heavy textbook** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F08`
- Fixture source digest: `e9600a4d3a9167dbf3fbe1de528a8033f742a60d6b810e842551af6b63ce6c21`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F09 — Tables equations code and nested lists

- Synthetic source identity: `fixture://book-qualification/Q6-F09`
- Canonical source digest: `e7217535f88cd61aabc319c9286fa56f41c084926673ce7abf09f3afe7daa63e`
- Fixture source document ID: `a53f5a3b-63db-5d5c-b829-a68312f9ae38`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `cb33b9ac-0b5d-57f4-b037-f1047d07a073` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Representations'; target_label=`chapter`; target_node_id=`1f2e35a7-958b-56cc-b3f1-a4f5b991783d`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Tables equations code and nested lists'
2. parent=`structure:c1a17db95bbba1a5c922fb2e2c2d68cf`; type=`chapter`; order=0; title='Chapter 1: Representations'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Tables equations code and nested lists'; stable_key=`structure:c1a17db95bbba1a5c922fb2e2c2d68cf`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Representations'; stable_key=`structure:5ae9832557992f1eaba9cf807285fd9e`; parent=`structure:c1a17db95bbba1a5c922fb2e2c2d68cf`; source_labels=['chapter']; source_node_ids=['1f2e35a7-958b-56cc-b3f1-a4f5b991783d']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `chapter` | `1f2e35a7-958b-56cc-b3f1-a4f5b991783d` | `included` | `included` |  | structure:5ae9832557992f1eaba9cf807285fd9e |
| `code` | `2221490a-7d74-51d2-88ee-301d0a1754c1` | `included` | `included` |  | structure:5ae9832557992f1eaba9cf807285fd9e |
| `equation` | `ca9c57a4-b0d2-5049-9aa0-ffbdccc5af6c` | `included` | `included` |  | structure:5ae9832557992f1eaba9cf807285fd9e |
| `list_child` | `c3e503b1-efee-5198-aef8-c0709fde76bc` | `included` | `included` |  | structure:5ae9832557992f1eaba9cf807285fd9e |
| `list_parent` | `34e0c3ad-2c06-5360-a334-4e42e1508e8a` | `included` | `included` |  | structure:5ae9832557992f1eaba9cf807285fd9e |
| `table` | `a4f79c17-f0c4-5a68-a261-761d113ed69a` | `included` | `included` |  | structure:5ae9832557992f1eaba9cf807285fd9e |
| `toc` | `cb33b9ac-0b5d-57f4-b037-f1047d07a073` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `chapter` | `1f2e35a7-958b-56cc-b3f1-a4f5b991783d` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F09` page=1 offset=0 length=5 |
| `code` | `2221490a-7d74-51d2-88ee-301d0a1754c1` | 1 | 3 | — | `code_block` | `fixture://book-qualification/Q6-F09` page=1 offset=30 length=5 |
| `equation` | `ca9c57a4-b0d2-5049-9aa0-ffbdccc5af6c` | 1 | 2 | — | `equation` | `fixture://book-qualification/Q6-F09` page=1 offset=20 length=5 |
| `list_child` | `c3e503b1-efee-5198-aef8-c0709fde76bc` | 1 | 5 | `list_parent` | `list` | `fixture://book-qualification/Q6-F09` page=1 offset=50 length=5 |
| `list_parent` | `34e0c3ad-2c06-5360-a334-4e42e1508e8a` | 1 | 4 | — | `list` | `fixture://book-qualification/Q6-F09` page=1 offset=40 length=5 |
| `table` | `a4f79c17-f0c4-5a68-a261-761d113ed69a` | 1 | 1 | — | `table` | `fixture://book-qualification/Q6-F09` page=1 offset=10 length=5 |
| `toc` | `cb33b9ac-0b5d-57f4-b037-f1047d07a073` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F09` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `1f2e35a7-958b-56cc-b3f1-a4f5b991783d`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F09` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Representations
```

- Source node `table` / `a4f79c17-f0c4-5a68-a261-761d113ed69a`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F09` page=1 offset=10 length=5:

```text
cell
```

- Source node `equation` / `ca9c57a4-b0d2-5049-9aa0-ffbdccc5af6c`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F09` page=1 offset=20 length=5:

```text
Equation eq1
x^2
<math/>
```

- Source node `code` / `2221490a-7d74-51d2-88ee-301d0a1754c1`; seq=3; parent=—; location=`fixture://book-qualification/Q6-F09` page=1 offset=30 length=5:

```text
python starting line 1
print(1)
```

- Source node `list_parent` / `34e0c3ad-2c06-5360-a334-4e42e1508e8a`; seq=4; parent=—; location=`fixture://book-qualification/Q6-F09` page=1 offset=40 length=5:

```text
List style: bullet
- parent
```

- Source node `list_child` / `c3e503b1-efee-5198-aef8-c0709fde76bc`; seq=5; parent=`list_parent`; location=`fixture://book-qualification/Q6-F09` page=1 offset=50 length=5:

```text
List style: bullet
- nested child
```

**Non-page source structures:**

- `toc` / `cb33b9ac-0b5d-57f4-b037-f1047d07a073`; source page=0; location=`fixture://book-qualification/Q6-F09` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Representations", "node_id": "1f2e35a7-958b-56cc-b3f1-a4f5b991783d", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `chapter` | `heading` | `heading` |
| `code` | `code_block` | `code_block` |
| `equation` | `equation` | `equation` |
| `list_child` | `list` | `list` |
| `list_parent` | `list` | `list` |
| `table` | `table` | `table` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:b353e4cecfad9985b7d351964ec4dca7`; payload type `heading`; source labels=['chapter']; source node IDs=['1f2e35a7-958b-56cc-b3f1-a4f5b991783d'].

```text
Content block: content:b353e4cecfad9985b7d351964ec4dca7
Source nodes: 1f2e35a7-958b-56cc-b3f1-a4f5b991783d
Source location: file=fixture://book-qualification/Q6-F09 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Tables equations code and nested lists[key=structure:c1a17db95bbba1a5c922fb2e2c2d68cf, ref_order=0] > chapter:Chapter 1: Representations[key=structure:5ae9832557992f1eaba9cf807285fd9e, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Representations
```

- Stable content reference `content:7a89f0dbf928810b85e722f440268109`; payload type `table`; source labels=['table']; source node IDs=['a4f79c17-f0c4-5a68-a261-761d113ed69a'].

```text
Content block: content:7a89f0dbf928810b85e722f440268109
Source nodes: a4f79c17-f0c4-5a68-a261-761d113ed69a
Source location: file=fixture://book-qualification/Q6-F09 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Tables equations code and nested lists[key=structure:c1a17db95bbba1a5c922fb2e2c2d68cf, ref_order=1] > chapter:Chapter 1: Representations[key=structure:5ae9832557992f1eaba9cf807285fd9e, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (table):
cell
```

- Stable content reference `content:547a47b8077c6b4b7121e0627051d10e`; payload type `equation`; source labels=['equation']; source node IDs=['ca9c57a4-b0d2-5049-9aa0-ffbdccc5af6c'].

```text
Content block: content:547a47b8077c6b4b7121e0627051d10e
Source nodes: ca9c57a4-b0d2-5049-9aa0-ffbdccc5af6c
Source location: file=fixture://book-qualification/Q6-F09 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Tables equations code and nested lists[key=structure:c1a17db95bbba1a5c922fb2e2c2d68cf, ref_order=2] > chapter:Chapter 1: Representations[key=structure:5ae9832557992f1eaba9cf807285fd9e, ref_order=2]
Transformation lineage: canonical_source_preserved
Payload (equation):
Equation eq1
x^2
<math/>
```

- Stable content reference `content:d7879a1bf00994a8c446f68cc14b7219`; payload type `code_block`; source labels=['code']; source node IDs=['2221490a-7d74-51d2-88ee-301d0a1754c1'].

```text
Content block: content:d7879a1bf00994a8c446f68cc14b7219
Source nodes: 2221490a-7d74-51d2-88ee-301d0a1754c1
Source location: file=fixture://book-qualification/Q6-F09 page=1 offset=30 length=5 element_ref=[unspecified]
Structural reference: book:Tables equations code and nested lists[key=structure:c1a17db95bbba1a5c922fb2e2c2d68cf, ref_order=3] > chapter:Chapter 1: Representations[key=structure:5ae9832557992f1eaba9cf807285fd9e, ref_order=3]
Transformation lineage: canonical_source_preserved
Payload (code_block):
python starting line 1
print(1)
```

- Stable content reference `content:fb897d61d04899c14404528b9deaaf98`; payload type `list`; source labels=['list_parent']; source node IDs=['34e0c3ad-2c06-5360-a334-4e42e1508e8a'].

```text
Content block: content:fb897d61d04899c14404528b9deaaf98
Source nodes: 34e0c3ad-2c06-5360-a334-4e42e1508e8a
Source location: file=fixture://book-qualification/Q6-F09 page=1 offset=40 length=5 element_ref=[unspecified]
Structural reference: book:Tables equations code and nested lists[key=structure:c1a17db95bbba1a5c922fb2e2c2d68cf, ref_order=4] > chapter:Chapter 1: Representations[key=structure:5ae9832557992f1eaba9cf807285fd9e, ref_order=4]
Transformation lineage: canonical_source_preserved
Payload (list):
List style: bullet
- parent
```

- Stable content reference `content:e4eee7b909b769a13abe9e002d654e16`; payload type `list`; source labels=['list_child']; source node IDs=['c3e503b1-efee-5198-aef8-c0709fde76bc'].

```text
Content block: content:e4eee7b909b769a13abe9e002d654e16
Source nodes: c3e503b1-efee-5198-aef8-c0709fde76bc
Source location: file=fixture://book-qualification/Q6-F09 page=1 offset=50 length=5 element_ref=[unspecified]
Structural reference: book:Tables equations code and nested lists[key=structure:c1a17db95bbba1a5c922fb2e2c2d68cf, ref_order=5] > chapter:Chapter 1: Representations[key=structure:5ae9832557992f1eaba9cf807285fd9e, ref_order=5]
Transformation lineage: canonical_source_preserved
Payload (list):
List style: bullet
- nested child
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `supported` | `structural_evidence` | `content:547a47b8077c6b4b7121e0627051d10e` |
| `unit` | `supported` | `structural_evidence` | `content:7a89f0dbf928810b85e722f440268109` |
| `unit` | `supported` | `structural_evidence` | `content:d7879a1bf00994a8c446f68cc14b7219` |
| `unit` | `supported` | `structural_evidence` | `content:e4eee7b909b769a13abe9e002d654e16` |
| `unit` | `supported` | `structural_evidence` | `content:fb897d61d04899c14404528b9deaaf98` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `eb024ad0-3ff3-52ea-b922-ba82608612a4`:** status=`supported`; method=`structural_evidence`; target=`content:d7879a1bf00994a8c446f68cc14b7219`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "2221490a-7d74-51d2-88ee-301d0a1754c1"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `eb024ad0-3ff3-52ea-b922-ba82608612a4`:** status=`supported`; method=`structural_evidence`; target=`content:fb897d61d04899c14404528b9deaaf98`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "34e0c3ad-2c06-5360-a334-4e42e1508e8a"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `eb024ad0-3ff3-52ea-b922-ba82608612a4`:** status=`supported`; method=`structural_evidence`; target=`content:7a89f0dbf928810b85e722f440268109`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "a4f79c17-f0c4-5a68-a261-761d113ed69a"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `eb024ad0-3ff3-52ea-b922-ba82608612a4`:** status=`supported`; method=`structural_evidence`; target=`content:e4eee7b909b769a13abe9e002d654e16`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "c3e503b1-efee-5198-aef8-c0709fde76bc"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `eb024ad0-3ff3-52ea-b922-ba82608612a4`:** status=`supported`; method=`structural_evidence`; target=`content:547a47b8077c6b4b7121e0627051d10e`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "ca9c57a4-b0d2-5049-9aa0-ffbdccc5af6c"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:547a47b8077c6b4b7121e0627051d10e` | `content/equation` | '' | ['equation'] / ['ca9c57a4-b0d2-5049-9aa0-ffbdccc5af6c'] | (1,) |
| `content:7a89f0dbf928810b85e722f440268109` | `content/table` | '' | ['table'] / ['a4f79c17-f0c4-5a68-a261-761d113ed69a'] | (1,) |
| `content:b353e4cecfad9985b7d351964ec4dca7` | `content/heading` | 'Chapter 1: Representations' | ['chapter'] / ['1f2e35a7-958b-56cc-b3f1-a4f5b991783d'] | (1,) |
| `content:d7879a1bf00994a8c446f68cc14b7219` | `content/code_block` | '' | ['code'] / ['2221490a-7d74-51d2-88ee-301d0a1754c1'] | (1,) |
| `content:e4eee7b909b769a13abe9e002d654e16` | `content/list` | '' | ['list_child'] / ['c3e503b1-efee-5198-aef8-c0709fde76bc'] | (1,) |
| `content:fb897d61d04899c14404528b9deaaf98` | `content/list` | '' | ['list_parent'] / ['34e0c3ad-2c06-5360-a334-4e42e1508e8a'] | (1,) |
| `structure:5ae9832557992f1eaba9cf807285fd9e` | `structure/chapter` | 'Chapter 1: Representations' | ['chapter'] / ['1f2e35a7-958b-56cc-b3f1-a4f5b991783d'] | (1,) |
| `structure:c1a17db95bbba1a5c922fb2e2c2d68cf` | `structure/book` | 'Tables equations code and nested lists' | [] / [] | () |

**Ordered placements:**

- target=`structure:c1a17db95bbba1a5c922fb2e2c2d68cf` parent=`[root]` order=0 depth=0
- target=`structure:5ae9832557992f1eaba9cf807285fd9e` parent=`structure:c1a17db95bbba1a5c922fb2e2c2d68cf` order=0 depth=1
- target=`content:b353e4cecfad9985b7d351964ec4dca7` parent=`structure:5ae9832557992f1eaba9cf807285fd9e` order=0 depth=2
- target=`content:7a89f0dbf928810b85e722f440268109` parent=`structure:5ae9832557992f1eaba9cf807285fd9e` order=1 depth=2
- target=`content:547a47b8077c6b4b7121e0627051d10e` parent=`structure:5ae9832557992f1eaba9cf807285fd9e` order=2 depth=2
- target=`content:d7879a1bf00994a8c446f68cc14b7219` parent=`structure:5ae9832557992f1eaba9cf807285fd9e` order=3 depth=2
- target=`content:fb897d61d04899c14404528b9deaaf98` parent=`structure:5ae9832557992f1eaba9cf807285fd9e` order=4 depth=2
- target=`content:e4eee7b909b769a13abe9e002d654e16` parent=`structure:5ae9832557992f1eaba9cf807285fd9e` order=5 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:5ae9832557992f1eaba9cf807285fd9e` target=`structure:c1a17db95bbba1a5c922fb2e2c2d68cf` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:b353e4cecfad9985b7d351964ec4dca7` target=`structure:5ae9832557992f1eaba9cf807285fd9e` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:7a89f0dbf928810b85e722f440268109` target=`structure:5ae9832557992f1eaba9cf807285fd9e` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:547a47b8077c6b4b7121e0627051d10e` target=`structure:5ae9832557992f1eaba9cf807285fd9e` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:d7879a1bf00994a8c446f68cc14b7219` target=`structure:5ae9832557992f1eaba9cf807285fd9e` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:fb897d61d04899c14404528b9deaaf98` target=`structure:5ae9832557992f1eaba9cf807285fd9e` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:e4eee7b909b769a13abe9e002d654e16` target=`structure:5ae9832557992f1eaba9cf807285fd9e` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 6,
      "disposition_counts": {
        "included": 6,
        "non_content": 1
      },
      "learning_unit_mapping_count": 5,
      "source_disposition_count": 7,
      "source_occurrence_count": 7,
      "structural_node_count": 2
    },
    "entity_key": "source-inventory",
    "id": "5c650db0-36de-5597-b405-9cdc2dd9a868",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Tables equations code and nested lists** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F09`
- Fixture source digest: `e7217535f88cd61aabc319c9286fa56f41c084926673ce7abf09f3afe7daa63e`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F10 — Image-heavy book with shared assets

- Synthetic source identity: `fixture://book-qualification/Q6-F10`
- Canonical source digest: `37a2053b677ce1a768b37d408c40c33520f6b49c3bc6be934b075ab2a18f9e5c`
- Fixture source document ID: `1518f230-74e5-5aa3-9b3a-3f54f5dbe0e1`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `7e4462ca-2f05-52ea-964b-d80cc6be0d1c` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Images'; target_label=`chapter`; target_node_id=`818d093d-1db0-594a-9d7f-58d1d9036198`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Image-heavy book with shared assets'
2. parent=`structure:98e40c155111e4709752d5606aeb4ec0`; type=`chapter`; order=0; title='Chapter 1: Images'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Image-heavy book with shared assets'; stable_key=`structure:98e40c155111e4709752d5606aeb4ec0`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Images'; stable_key=`structure:096a64bea2ebf8f87c225bab64224aec`; parent=`structure:98e40c155111e4709752d5606aeb4ec0`; source_labels=['chapter']; source_node_ids=['818d093d-1db0-594a-9d7f-58d1d9036198']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `chapter` | `818d093d-1db0-594a-9d7f-58d1d9036198` | `included` | `included` |  | structure:096a64bea2ebf8f87c225bab64224aec |
| `figure_a` | `0f46d6da-cddc-525d-b5fe-50a32708ea62` | `included` | `included` |  | structure:096a64bea2ebf8f87c225bab64224aec |
| `figure_b` | `766ab5f3-1c74-5df6-b7a1-58956d68e7f1` | `included` | `included` |  | structure:096a64bea2ebf8f87c225bab64224aec |
| `figure_c` | `99f9ec12-a0de-5502-8571-1d732d9ed2e2` | `included` | `included` |  | structure:096a64bea2ebf8f87c225bab64224aec |
| `toc` | `7e4462ca-2f05-52ea-964b-d80cc6be0d1c` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `chapter` | `818d093d-1db0-594a-9d7f-58d1d9036198` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F10` page=1 offset=0 length=5 |
| `figure_a` | `0f46d6da-cddc-525d-b5fe-50a32708ea62` | 1 | 1 | — | `figure` | `fixture://book-qualification/Q6-F10` page=1 offset=10 length=5 |
| `figure_b` | `766ab5f3-1c74-5df6-b7a1-58956d68e7f1` | 1 | 2 | — | `figure` | `fixture://book-qualification/Q6-F10` page=1 offset=20 length=5 |
| `figure_c` | `99f9ec12-a0de-5502-8571-1d732d9ed2e2` | 2 | 0 | — | `figure` | `fixture://book-qualification/Q6-F10` page=2 offset=0 length=5 |
| `toc` | `7e4462ca-2f05-52ea-964b-d80cc6be0d1c` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F10` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `818d093d-1db0-594a-9d7f-58d1d9036198`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F10` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Images
```

- Source node `figure_a` / `0f46d6da-cddc-525d-b5fe-50a32708ea62`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F10` page=1 offset=10 length=5:

```text
Synthetic source figure
Alt text: First occurrence
Inline caption: [not supplied]
Separate caption node: [not supplied]
Synthetic image bytes present: True
Original image artifact: unavailable
```

- Source node `figure_b` / `766ab5f3-1c74-5df6-b7a1-58956d68e7f1`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F10` page=1 offset=20 length=5:

```text
Synthetic source figure
Alt text: Repeated occurrence
Inline caption: [not supplied]
Separate caption node: [not supplied]
Synthetic image bytes present: True
Original image artifact: unavailable
```

**Source page 2:**

- Source node `figure_c` / `99f9ec12-a0de-5502-8571-1d732d9ed2e2`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F10` page=2 offset=0 length=5:

```text
Synthetic source figure
Alt text: Third occurrence
Inline caption: [not supplied]
Separate caption node: [not supplied]
Synthetic image bytes present: True
Original image artifact: unavailable
```

**Non-page source structures:**

- `toc` / `7e4462ca-2f05-52ea-964b-d80cc6be0d1c`; source page=0; location=`fixture://book-qualification/Q6-F10` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Images", "node_id": "818d093d-1db0-594a-9d7f-58d1d9036198", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `chapter` | `heading` | `heading` |
| `figure_a` | `figure` | `figure` |
| `figure_b` | `figure` | `figure` |
| `figure_c` | `figure` | `figure` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:320a05858caed85d1953f51688cd4b9f`; payload type `heading`; source labels=['chapter']; source node IDs=['818d093d-1db0-594a-9d7f-58d1d9036198'].

```text
Content block: content:320a05858caed85d1953f51688cd4b9f
Source nodes: 818d093d-1db0-594a-9d7f-58d1d9036198
Source location: file=fixture://book-qualification/Q6-F10 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Image-heavy book with shared assets[key=structure:98e40c155111e4709752d5606aeb4ec0, ref_order=0] > chapter:Chapter 1: Images[key=structure:096a64bea2ebf8f87c225bab64224aec, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Images
```

- Stable content reference `content:aa03ac9d38a3150939b85a214962389e`; payload type `figure`; source labels=['figure_a']; source node IDs=['0f46d6da-cddc-525d-b5fe-50a32708ea62'].

```text
Content block: content:aa03ac9d38a3150939b85a214962389e
Source nodes: 0f46d6da-cddc-525d-b5fe-50a32708ea62
Source location: file=fixture://book-qualification/Q6-F10 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Image-heavy book with shared assets[key=structure:98e40c155111e4709752d5606aeb4ec0, ref_order=1] > chapter:Chapter 1: Images[key=structure:096a64bea2ebf8f87c225bab64224aec, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (figure):
Figure: First occurrence
Asset reference: sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7 (source node 0f46d6da-cddc-525d-b5fe-50a32708ea62)
Asset status: available
```

- Stable content reference `content:a037b4cb528577ce21d1fd0babc6bc59`; payload type `figure`; source labels=['figure_b']; source node IDs=['766ab5f3-1c74-5df6-b7a1-58956d68e7f1'].

```text
Content block: content:a037b4cb528577ce21d1fd0babc6bc59
Source nodes: 766ab5f3-1c74-5df6-b7a1-58956d68e7f1
Source location: file=fixture://book-qualification/Q6-F10 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Image-heavy book with shared assets[key=structure:98e40c155111e4709752d5606aeb4ec0, ref_order=2] > chapter:Chapter 1: Images[key=structure:096a64bea2ebf8f87c225bab64224aec, ref_order=2]
Transformation lineage: canonical_source_preserved
Payload (figure):
Figure: Repeated occurrence
Asset reference: sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7 (source node 766ab5f3-1c74-5df6-b7a1-58956d68e7f1)
Asset status: available
```

**Generated output for source page 2:**

- Stable content reference `content:e4b4d937637b233eab29d60d20286f03`; payload type `figure`; source labels=['figure_c']; source node IDs=['99f9ec12-a0de-5502-8571-1d732d9ed2e2'].

```text
Content block: content:e4b4d937637b233eab29d60d20286f03
Source nodes: 99f9ec12-a0de-5502-8571-1d732d9ed2e2
Source location: file=fixture://book-qualification/Q6-F10 page=2 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Image-heavy book with shared assets[key=structure:98e40c155111e4709752d5606aeb4ec0, ref_order=3] > chapter:Chapter 1: Images[key=structure:096a64bea2ebf8f87c225bab64224aec, ref_order=3]
Transformation lineage: canonical_source_preserved
Payload (figure):
Figure: Third occurrence
Asset reference: sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7 (source node 99f9ec12-a0de-5502-8571-1d732d9ed2e2)
Asset status: available
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `supported` | `structural_evidence` | `content:a037b4cb528577ce21d1fd0babc6bc59` |
| `unit` | `supported` | `structural_evidence` | `content:aa03ac9d38a3150939b85a214962389e` |
| `unit` | `supported` | `structural_evidence` | `content:e4b4d937637b233eab29d60d20286f03` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `2006a017-f470-53b1-a27c-c21ae25818a1`:** status=`supported`; method=`structural_evidence`; target=`content:aa03ac9d38a3150939b85a214962389e`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "0f46d6da-cddc-525d-b5fe-50a32708ea62"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `2006a017-f470-53b1-a27c-c21ae25818a1`:** status=`supported`; method=`structural_evidence`; target=`content:a037b4cb528577ce21d1fd0babc6bc59`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "766ab5f3-1c74-5df6-b7a1-58956d68e7f1"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit` / `2006a017-f470-53b1-a27c-c21ae25818a1`:** status=`supported`; method=`structural_evidence`; target=`content:e4b4d937637b233eab29d60d20286f03`; confidence=0.75; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "99f9ec12-a0de-5502-8571-1d732d9ed2e2"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:320a05858caed85d1953f51688cd4b9f` | `content/heading` | 'Chapter 1: Images' | ['chapter'] / ['818d093d-1db0-594a-9d7f-58d1d9036198'] | (1,) |
| `content:a037b4cb528577ce21d1fd0babc6bc59` | `content/figure` | '' | ['figure_b'] / ['766ab5f3-1c74-5df6-b7a1-58956d68e7f1'] | (1,) |
| `content:aa03ac9d38a3150939b85a214962389e` | `content/figure` | '' | ['figure_a'] / ['0f46d6da-cddc-525d-b5fe-50a32708ea62'] | (1,) |
| `content:e4b4d937637b233eab29d60d20286f03` | `content/figure` | '' | ['figure_c'] / ['99f9ec12-a0de-5502-8571-1d732d9ed2e2'] | (2,) |
| `structure:096a64bea2ebf8f87c225bab64224aec` | `structure/chapter` | 'Chapter 1: Images' | ['chapter'] / ['818d093d-1db0-594a-9d7f-58d1d9036198'] | (1,) |
| `structure:98e40c155111e4709752d5606aeb4ec0` | `structure/book` | 'Image-heavy book with shared assets' | [] / [] | () |

**Ordered placements:**

- target=`structure:98e40c155111e4709752d5606aeb4ec0` parent=`[root]` order=0 depth=0
- target=`structure:096a64bea2ebf8f87c225bab64224aec` parent=`structure:98e40c155111e4709752d5606aeb4ec0` order=0 depth=1
- target=`content:320a05858caed85d1953f51688cd4b9f` parent=`structure:096a64bea2ebf8f87c225bab64224aec` order=0 depth=2
- target=`content:aa03ac9d38a3150939b85a214962389e` parent=`structure:096a64bea2ebf8f87c225bab64224aec` order=1 depth=2
- target=`content:a037b4cb528577ce21d1fd0babc6bc59` parent=`structure:096a64bea2ebf8f87c225bab64224aec` order=2 depth=2
- target=`content:e4b4d937637b233eab29d60d20286f03` parent=`structure:096a64bea2ebf8f87c225bab64224aec` order=3 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:096a64bea2ebf8f87c225bab64224aec` target=`structure:98e40c155111e4709752d5606aeb4ec0` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:320a05858caed85d1953f51688cd4b9f` target=`structure:096a64bea2ebf8f87c225bab64224aec` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:aa03ac9d38a3150939b85a214962389e` target=`structure:096a64bea2ebf8f87c225bab64224aec` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:a037b4cb528577ce21d1fd0babc6bc59` target=`structure:096a64bea2ebf8f87c225bab64224aec` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:e4b4d937637b233eab29d60d20286f03` target=`structure:096a64bea2ebf8f87c225bab64224aec` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[
  [
    "figure_a",
    "sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
    "4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
    "available"
  ],
  [
    "figure_b",
    "sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
    "4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
    "available"
  ],
  [
    "figure_c",
    "sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
    "4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
    "available"
  ]
]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| `figure_a` | `0f46d6da-cddc-525d-b5fe-50a32708ea62` | `sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7` | `4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7` | `3ec5ef2c-1eb6-5e44-b253-9b5407053fb0` | **available** | 'First occurrence' | '' |
| `figure_b` | `766ab5f3-1c74-5df6-b7a1-58956d68e7f1` | `sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7` | `4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7` | `3ec5ef2c-1eb6-5e44-b253-9b5407053fb0` | **available** | 'Repeated occurrence' | '' |
| `figure_c` | `99f9ec12-a0de-5502-8571-1d732d9ed2e2` | `sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7` | `4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7` | `3ec5ef2c-1eb6-5e44-b253-9b5407053fb0` | **available** | 'Third occurrence' | '' |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 4,
      "disposition_counts": {
        "included": 4,
        "non_content": 1
      },
      "learning_unit_mapping_count": 3,
      "source_disposition_count": 5,
      "source_occurrence_count": 5,
      "structural_node_count": 2
    },
    "entity_key": "source-inventory",
    "id": "4babf777-35cf-575d-8c48-771c43551567",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Image-heavy book with shared assets** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F10`
- Fixture source digest: `37a2053b677ce1a768b37d408c40c33520f6b49c3bc6be934b075ab2a18f9e5c`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F11 — Appendix glossary index and references

- Synthetic source identity: `fixture://book-qualification/Q6-F11`
- Canonical source digest: `052f6bec5cda0ad64342854d4c61ea54dc6445569b15df7e8e6ddd57c2a8c3e2`
- Fixture source document ID: `e707d6cc-5292-5b98-8858-aa4fee096b80`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `c3511311-8ae2-5514-8e24-31217e4abdc4` (source page 0):
- TOC order=0; indent=0; page=1; label='Preface'; target_label=`preface`; target_node_id=`9ef20a7a-c0cd-59f3-b57d-f782c777ff2b`
- TOC order=1; indent=0; page=2; label='Appendix A'; target_label=`appendix`; target_node_id=`7b956c76-f4d3-5b3c-b73f-a267d880db10`
- TOC order=2; indent=0; page=3; label='Glossary'; target_label=`glossary`; target_node_id=`ea78df29-46b4-5310-a25d-05541b819fae`
- TOC order=3; indent=0; page=4; label='Index'; target_label=`index`; target_node_id=`1e88fd79-3cde-57a3-8fd2-4b07d1f4c073`
- TOC order=4; indent=0; page=5; label='References'; target_label=`references`; target_node_id=`6d915ccc-965c-5173-bcb8-231053705864`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Appendix glossary index and references'
2. parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; type=`front_matter`; order=0; title='Preface'
3. parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; type=`appendix`; order=1; title='Appendix A'
4. parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; type=`back_matter`; order=2; title='Glossary'
5. parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; type=`back_matter`; order=3; title='Index'
6. parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; type=`back_matter`; order=4; title='References'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Appendix glossary index and references'; stable_key=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`front_matter`; title='Preface'; stable_key=`structure:30a4f088bcf49a4a58c387af6dc575aa`; parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; source_labels=['preface']; source_node_ids=['9ef20a7a-c0cd-59f3-b57d-f782c777ff2b']
  - order=1; type=`appendix`; title='Appendix A'; stable_key=`structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c`; parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; source_labels=['appendix']; source_node_ids=['7b956c76-f4d3-5b3c-b73f-a267d880db10']
  - order=2; type=`back_matter`; title='Glossary'; stable_key=`structure:8d927adfc198c600ba7c35dea1f9ae44`; parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; source_labels=['glossary']; source_node_ids=['ea78df29-46b4-5310-a25d-05541b819fae']
  - order=3; type=`back_matter`; title='Index'; stable_key=`structure:3fd5d7a4cafffd57e166c5045e6eab3f`; parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; source_labels=['index']; source_node_ids=['1e88fd79-3cde-57a3-8fd2-4b07d1f4c073']
  - order=4; type=`back_matter`; title='References'; stable_key=`structure:a4d89f60844a99e8ce7609399a23ba4e`; parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3`; source_labels=['references']; source_node_ids=['6d915ccc-965c-5173-bcb8-231053705864']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `appendix` | `7b956c76-f4d3-5b3c-b73f-a267d880db10` | `included` | `included` |  | structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c |
| `appendix_body` | `2462b8e7-0efe-57e2-bb44-a9b8b1b9de4b` | `included` | `included` |  | structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c |
| `glossary` | `ea78df29-46b4-5310-a25d-05541b819fae` | `included` | `included` |  | structure:8d927adfc198c600ba7c35dea1f9ae44 |
| `glossary_body` | `e3cd12cb-dadb-562f-a300-52e0129f9c6e` | `included` | `included` |  | structure:8d927adfc198c600ba7c35dea1f9ae44 |
| `index` | `1e88fd79-3cde-57a3-8fd2-4b07d1f4c073` | `included` | `included` |  | structure:3fd5d7a4cafffd57e166c5045e6eab3f |
| `index_body` | `1a4cdc6a-ebfd-570d-8f30-0e8360f254f0` | `included` | `included` |  | structure:3fd5d7a4cafffd57e166c5045e6eab3f |
| `preface` | `9ef20a7a-c0cd-59f3-b57d-f782c777ff2b` | `included` | `included` |  | structure:30a4f088bcf49a4a58c387af6dc575aa |
| `preface_body` | `9163d300-3e1b-5e1c-b6e3-e723fd2407e8` | `included` | `included` |  | structure:30a4f088bcf49a4a58c387af6dc575aa |
| `references` | `6d915ccc-965c-5173-bcb8-231053705864` | `included` | `included` |  | structure:a4d89f60844a99e8ce7609399a23ba4e |
| `references_body` | `a35c06e9-7aa2-5265-9ad4-4a073e415c77` | `included` | `included` |  | structure:a4d89f60844a99e8ce7609399a23ba4e |
| `toc` | `c3511311-8ae2-5514-8e24-31217e4abdc4` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `appendix` | `7b956c76-f4d3-5b3c-b73f-a267d880db10` | 2 | 0 | — | `heading` | `fixture://book-qualification/Q6-F11` page=2 offset=0 length=5 |
| `appendix_body` | `2462b8e7-0efe-57e2-bb44-a9b8b1b9de4b` | 2 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F11` page=2 offset=10 length=5 |
| `glossary` | `ea78df29-46b4-5310-a25d-05541b819fae` | 3 | 0 | — | `heading` | `fixture://book-qualification/Q6-F11` page=3 offset=0 length=5 |
| `glossary_body` | `e3cd12cb-dadb-562f-a300-52e0129f9c6e` | 3 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F11` page=3 offset=10 length=5 |
| `index` | `1e88fd79-3cde-57a3-8fd2-4b07d1f4c073` | 4 | 0 | — | `heading` | `fixture://book-qualification/Q6-F11` page=4 offset=0 length=5 |
| `index_body` | `1a4cdc6a-ebfd-570d-8f30-0e8360f254f0` | 4 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F11` page=4 offset=10 length=5 |
| `preface` | `9ef20a7a-c0cd-59f3-b57d-f782c777ff2b` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F11` page=1 offset=0 length=5 |
| `preface_body` | `9163d300-3e1b-5e1c-b6e3-e723fd2407e8` | 1 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F11` page=1 offset=10 length=5 |
| `references` | `6d915ccc-965c-5173-bcb8-231053705864` | 5 | 0 | — | `heading` | `fixture://book-qualification/Q6-F11` page=5 offset=0 length=5 |
| `references_body` | `a35c06e9-7aa2-5265-9ad4-4a073e415c77` | 5 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F11` page=5 offset=10 length=5 |
| `toc` | `c3511311-8ae2-5514-8e24-31217e4abdc4` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F11` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `preface` / `9ef20a7a-c0cd-59f3-b57d-f782c777ff2b`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F11` page=1 offset=0 length=5:

```text
Heading level 1
Preface
```

- Source node `preface_body` / `9163d300-3e1b-5e1c-b6e3-e723fd2407e8`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F11` page=1 offset=10 length=5:

```text
An opening note.
```

**Source page 2:**

- Source node `appendix` / `7b956c76-f4d3-5b3c-b73f-a267d880db10`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F11` page=2 offset=0 length=5:

```text
Heading level 1
Appendix A
```

- Source node `appendix_body` / `2462b8e7-0efe-57e2-bb44-a9b8b1b9de4b`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F11` page=2 offset=10 length=5:

```text
Answers are provided here.
```

**Source page 3:**

- Source node `glossary` / `ea78df29-46b4-5310-a25d-05541b819fae`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F11` page=3 offset=0 length=5:

```text
Heading level 1
Glossary
```

- Source node `glossary_body` / `e3cd12cb-dadb-562f-a300-52e0129f9c6e`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F11` page=3 offset=10 length=5:

```text
Atom: a unit of matter.
```

**Source page 4:**

- Source node `index` / `1e88fd79-3cde-57a3-8fd2-4b07d1f4c073`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F11` page=4 offset=0 length=5:

```text
Heading level 1
Index
```

- Source node `index_body` / `1a4cdc6a-ebfd-570d-8f30-0e8360f254f0`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F11` page=4 offset=10 length=5:

```text
A: atom.
```

**Source page 5:**

- Source node `references` / `6d915ccc-965c-5173-bcb8-231053705864`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F11` page=5 offset=0 length=5:

```text
Heading level 1
References
```

- Source node `references_body` / `a35c06e9-7aa2-5265-9ad4-4a073e415c77`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F11` page=5 offset=10 length=5:

```text
Source reference.
```

**Non-page source structures:**

- `toc` / `c3511311-8ae2-5514-8e24-31217e4abdc4`; source page=0; location=`fixture://book-qualification/Q6-F11` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Preface", "node_id": "9ef20a7a-c0cd-59f3-b57d-f782c777ff2b", "page_number": 1}, {"indent_level": 0, "label": "Appendix A", "node_id": "7b956c76-f4d3-5b3c-b73f-a267d880db10", "page_number": 2}, {"indent_level": 0, "label": "Glossary", "node_id": "ea78df29-46b4-5310-a25d-05541b819fae", "page_number": 3}, {"indent_level": 0, "label": "Index", "node_id": "1e88fd79-3cde-57a3-8fd2-4b07d1f4c073", "page_number": 4}, {"indent_level": 0, "label": "References", "node_id": "6d915ccc-965c-5173-bcb8-231053705864", "page_number": 5}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `appendix` | `heading` | `heading` |
| `appendix_body` | `paragraph` | `paragraph` |
| `glossary` | `heading` | `heading` |
| `glossary_body` | `paragraph` | `paragraph` |
| `index` | `heading` | `heading` |
| `index_body` | `paragraph` | `paragraph` |
| `preface` | `heading` | `heading` |
| `preface_body` | `paragraph` | `paragraph` |
| `references` | `heading` | `heading` |
| `references_body` | `paragraph` | `paragraph` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:d174ce7a04e3da38d4f18be4092e2caa`; payload type `heading`; source labels=['preface']; source node IDs=['9ef20a7a-c0cd-59f3-b57d-f782c777ff2b'].

```text
Content block: content:d174ce7a04e3da38d4f18be4092e2caa
Source nodes: 9ef20a7a-c0cd-59f3-b57d-f782c777ff2b
Source location: file=fixture://book-qualification/Q6-F11 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=0] > front_matter:Preface[key=structure:30a4f088bcf49a4a58c387af6dc575aa, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
Preface
```

- Stable content reference `content:131f3efced0232f645333cf2ac06fd51`; payload type `paragraph`; source labels=['preface_body']; source node IDs=['9163d300-3e1b-5e1c-b6e3-e723fd2407e8'].

```text
Content block: content:131f3efced0232f645333cf2ac06fd51
Source nodes: 9163d300-3e1b-5e1c-b6e3-e723fd2407e8
Source location: file=fixture://book-qualification/Q6-F11 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=1] > front_matter:Preface[key=structure:30a4f088bcf49a4a58c387af6dc575aa, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
An opening note.
```

**Generated output for source page 2:**

- Stable content reference `content:8c6a5b06bfed57a4d152521650d3f77a`; payload type `heading`; source labels=['appendix']; source node IDs=['7b956c76-f4d3-5b3c-b73f-a267d880db10'].

```text
Content block: content:8c6a5b06bfed57a4d152521650d3f77a
Source nodes: 7b956c76-f4d3-5b3c-b73f-a267d880db10
Source location: file=fixture://book-qualification/Q6-F11 page=2 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=0] > appendix:Appendix A[key=structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
Appendix A
```

- Stable content reference `content:af4dc24134390811f73e088cb3b27b9b`; payload type `paragraph`; source labels=['appendix_body']; source node IDs=['2462b8e7-0efe-57e2-bb44-a9b8b1b9de4b'].

```text
Content block: content:af4dc24134390811f73e088cb3b27b9b
Source nodes: 2462b8e7-0efe-57e2-bb44-a9b8b1b9de4b
Source location: file=fixture://book-qualification/Q6-F11 page=2 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=1] > appendix:Appendix A[key=structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Answers are provided here.
```

**Generated output for source page 3:**

- Stable content reference `content:94e8ba08c8150d4ce53d88bcbd5bdbae`; payload type `heading`; source labels=['glossary']; source node IDs=['ea78df29-46b4-5310-a25d-05541b819fae'].

```text
Content block: content:94e8ba08c8150d4ce53d88bcbd5bdbae
Source nodes: ea78df29-46b4-5310-a25d-05541b819fae
Source location: file=fixture://book-qualification/Q6-F11 page=3 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=0] > back_matter:Glossary[key=structure:8d927adfc198c600ba7c35dea1f9ae44, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
Glossary
```

- Stable content reference `content:1cead8cdef5089bdfec530bee07007be`; payload type `paragraph`; source labels=['glossary_body']; source node IDs=['e3cd12cb-dadb-562f-a300-52e0129f9c6e'].

```text
Content block: content:1cead8cdef5089bdfec530bee07007be
Source nodes: e3cd12cb-dadb-562f-a300-52e0129f9c6e
Source location: file=fixture://book-qualification/Q6-F11 page=3 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=1] > back_matter:Glossary[key=structure:8d927adfc198c600ba7c35dea1f9ae44, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Atom: a unit of matter.
```

**Generated output for source page 4:**

- Stable content reference `content:fb8f9a3e54b90be08f221dd05f271dfa`; payload type `heading`; source labels=['index']; source node IDs=['1e88fd79-3cde-57a3-8fd2-4b07d1f4c073'].

```text
Content block: content:fb8f9a3e54b90be08f221dd05f271dfa
Source nodes: 1e88fd79-3cde-57a3-8fd2-4b07d1f4c073
Source location: file=fixture://book-qualification/Q6-F11 page=4 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=0] > back_matter:Index[key=structure:3fd5d7a4cafffd57e166c5045e6eab3f, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
Index
```

- Stable content reference `content:6af0cc251775ab00e6c92d525c168584`; payload type `paragraph`; source labels=['index_body']; source node IDs=['1a4cdc6a-ebfd-570d-8f30-0e8360f254f0'].

```text
Content block: content:6af0cc251775ab00e6c92d525c168584
Source nodes: 1a4cdc6a-ebfd-570d-8f30-0e8360f254f0
Source location: file=fixture://book-qualification/Q6-F11 page=4 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=1] > back_matter:Index[key=structure:3fd5d7a4cafffd57e166c5045e6eab3f, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
A: atom.
```

**Generated output for source page 5:**

- Stable content reference `content:3c036fb17c9c31910935eb23e9e120d9`; payload type `heading`; source labels=['references']; source node IDs=['6d915ccc-965c-5173-bcb8-231053705864'].

```text
Content block: content:3c036fb17c9c31910935eb23e9e120d9
Source nodes: 6d915ccc-965c-5173-bcb8-231053705864
Source location: file=fixture://book-qualification/Q6-F11 page=5 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=0] > back_matter:References[key=structure:a4d89f60844a99e8ce7609399a23ba4e, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
References
```

- Stable content reference `content:ad1f3d410662bfc93a09b54b8ea8bfec`; payload type `paragraph`; source labels=['references_body']; source node IDs=['a35c06e9-7aa2-5265-9ad4-4a073e415c77'].

```text
Content block: content:ad1f3d410662bfc93a09b54b8ea8bfec
Source nodes: a35c06e9-7aa2-5265-9ad4-4a073e415c77
Source location: file=fixture://book-qualification/Q6-F11 page=5 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Appendix glossary index and references[key=structure:5cb46d4dc62d2b86ab820d8f624a12b3, ref_order=1] > back_matter:References[key=structure:a4d89f60844a99e8ce7609399a23ba4e, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Source reference.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `exact` | `structural_evidence` | `content:af4dc24134390811f73e088cb3b27b9b` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `7a77fba2-a66b-5c2e-ad63-66781d491978`:** status=`exact`; method=`structural_evidence`; target=`content:af4dc24134390811f73e088cb3b27b9b`; confidence=1.0; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "high",
    "kind": "canonical_source_node_overlap",
    "reference": "2462b8e7-0efe-57e2-bb44-a9b8b1b9de4b"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:131f3efced0232f645333cf2ac06fd51` | `content/paragraph` | '' | ['preface_body'] / ['9163d300-3e1b-5e1c-b6e3-e723fd2407e8'] | (1,) |
| `content:1cead8cdef5089bdfec530bee07007be` | `content/paragraph` | '' | ['glossary_body'] / ['e3cd12cb-dadb-562f-a300-52e0129f9c6e'] | (3,) |
| `content:3c036fb17c9c31910935eb23e9e120d9` | `content/heading` | 'References' | ['references'] / ['6d915ccc-965c-5173-bcb8-231053705864'] | (5,) |
| `content:6af0cc251775ab00e6c92d525c168584` | `content/paragraph` | '' | ['index_body'] / ['1a4cdc6a-ebfd-570d-8f30-0e8360f254f0'] | (4,) |
| `content:8c6a5b06bfed57a4d152521650d3f77a` | `content/heading` | 'Appendix A' | ['appendix'] / ['7b956c76-f4d3-5b3c-b73f-a267d880db10'] | (2,) |
| `content:94e8ba08c8150d4ce53d88bcbd5bdbae` | `content/heading` | 'Glossary' | ['glossary'] / ['ea78df29-46b4-5310-a25d-05541b819fae'] | (3,) |
| `content:ad1f3d410662bfc93a09b54b8ea8bfec` | `content/paragraph` | '' | ['references_body'] / ['a35c06e9-7aa2-5265-9ad4-4a073e415c77'] | (5,) |
| `content:af4dc24134390811f73e088cb3b27b9b` | `content/paragraph` | '' | ['appendix_body'] / ['2462b8e7-0efe-57e2-bb44-a9b8b1b9de4b'] | (2,) |
| `content:d174ce7a04e3da38d4f18be4092e2caa` | `content/heading` | 'Preface' | ['preface'] / ['9ef20a7a-c0cd-59f3-b57d-f782c777ff2b'] | (1,) |
| `content:fb8f9a3e54b90be08f221dd05f271dfa` | `content/heading` | 'Index' | ['index'] / ['1e88fd79-3cde-57a3-8fd2-4b07d1f4c073'] | (4,) |
| `structure:30a4f088bcf49a4a58c387af6dc575aa` | `structure/front_matter` | 'Preface' | ['preface'] / ['9ef20a7a-c0cd-59f3-b57d-f782c777ff2b'] | (1,) |
| `structure:3fd5d7a4cafffd57e166c5045e6eab3f` | `structure/back_matter` | 'Index' | ['index'] / ['1e88fd79-3cde-57a3-8fd2-4b07d1f4c073'] | (4,) |
| `structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c` | `structure/appendix` | 'Appendix A' | ['appendix'] / ['7b956c76-f4d3-5b3c-b73f-a267d880db10'] | (2,) |
| `structure:5cb46d4dc62d2b86ab820d8f624a12b3` | `structure/book` | 'Appendix glossary index and references' | [] / [] | () |
| `structure:8d927adfc198c600ba7c35dea1f9ae44` | `structure/back_matter` | 'Glossary' | ['glossary'] / ['ea78df29-46b4-5310-a25d-05541b819fae'] | (3,) |
| `structure:a4d89f60844a99e8ce7609399a23ba4e` | `structure/back_matter` | 'References' | ['references'] / ['6d915ccc-965c-5173-bcb8-231053705864'] | (5,) |

**Ordered placements:**

- target=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` parent=`[root]` order=0 depth=0
- target=`structure:30a4f088bcf49a4a58c387af6dc575aa` parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` order=0 depth=1
- target=`content:d174ce7a04e3da38d4f18be4092e2caa` parent=`structure:30a4f088bcf49a4a58c387af6dc575aa` order=0 depth=2
- target=`content:131f3efced0232f645333cf2ac06fd51` parent=`structure:30a4f088bcf49a4a58c387af6dc575aa` order=1 depth=2
- target=`structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c` parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` order=1 depth=1
- target=`content:8c6a5b06bfed57a4d152521650d3f77a` parent=`structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c` order=0 depth=2
- target=`content:af4dc24134390811f73e088cb3b27b9b` parent=`structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c` order=1 depth=2
- target=`structure:8d927adfc198c600ba7c35dea1f9ae44` parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` order=2 depth=1
- target=`content:94e8ba08c8150d4ce53d88bcbd5bdbae` parent=`structure:8d927adfc198c600ba7c35dea1f9ae44` order=0 depth=2
- target=`content:1cead8cdef5089bdfec530bee07007be` parent=`structure:8d927adfc198c600ba7c35dea1f9ae44` order=1 depth=2
- target=`structure:3fd5d7a4cafffd57e166c5045e6eab3f` parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` order=3 depth=1
- target=`content:fb8f9a3e54b90be08f221dd05f271dfa` parent=`structure:3fd5d7a4cafffd57e166c5045e6eab3f` order=0 depth=2
- target=`content:6af0cc251775ab00e6c92d525c168584` parent=`structure:3fd5d7a4cafffd57e166c5045e6eab3f` order=1 depth=2
- target=`structure:a4d89f60844a99e8ce7609399a23ba4e` parent=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` order=4 depth=1
- target=`content:3c036fb17c9c31910935eb23e9e120d9` parent=`structure:a4d89f60844a99e8ce7609399a23ba4e` order=0 depth=2
- target=`content:ad1f3d410662bfc93a09b54b8ea8bfec` parent=`structure:a4d89f60844a99e8ce7609399a23ba4e` order=1 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:30a4f088bcf49a4a58c387af6dc575aa` target=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:d174ce7a04e3da38d4f18be4092e2caa` target=`structure:30a4f088bcf49a4a58c387af6dc575aa` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:131f3efced0232f645333cf2ac06fd51` target=`structure:30a4f088bcf49a4a58c387af6dc575aa` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c` target=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:8c6a5b06bfed57a4d152521650d3f77a` target=`structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:af4dc24134390811f73e088cb3b27b9b` target=`structure:5ba2df85b5f5ccbc9d7852f50bc3fd3c` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:8d927adfc198c600ba7c35dea1f9ae44` target=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:94e8ba08c8150d4ce53d88bcbd5bdbae` target=`structure:8d927adfc198c600ba7c35dea1f9ae44` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:1cead8cdef5089bdfec530bee07007be` target=`structure:8d927adfc198c600ba7c35dea1f9ae44` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:3fd5d7a4cafffd57e166c5045e6eab3f` target=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:fb8f9a3e54b90be08f221dd05f271dfa` target=`structure:3fd5d7a4cafffd57e166c5045e6eab3f` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:6af0cc251775ab00e6c92d525c168584` target=`structure:3fd5d7a4cafffd57e166c5045e6eab3f` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:a4d89f60844a99e8ce7609399a23ba4e` target=`structure:5cb46d4dc62d2b86ab820d8f624a12b3` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:3c036fb17c9c31910935eb23e9e120d9` target=`structure:a4d89f60844a99e8ce7609399a23ba4e` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:ad1f3d410662bfc93a09b54b8ea8bfec` target=`structure:a4d89f60844a99e8ce7609399a23ba4e` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 10,
      "disposition_counts": {
        "included": 10,
        "non_content": 1
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 11,
      "source_occurrence_count": 11,
      "structural_node_count": 6
    },
    "entity_key": "source-inventory",
    "id": "d0263f42-a517-5d10-add9-d546cb0b36f4",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Appendix glossary index and references** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F11`
- Fixture source digest: `052f6bec5cda0ad64342854d4c61ea54dc6445569b15df7e8e6ddd57c2a8c3e2`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F12 — Publisher headers and footers

- Synthetic source identity: `fixture://book-qualification/Q6-F12`
- Canonical source digest: `4809e5075b9def70d27afe539ea406ff67a4d17f2bd1e063668d6e9fb41c04bf`
- Fixture source document ID: `b69cb90a-c78b-5251-aa3b-8cb7cf66ba85`
- Automated expected readiness: `ready`
- Assembled revision readiness: `ready`
- Case disposition: human review is pending; this packet does not set readiness.

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `17c26382-40b2-546f-8521-769664cbab8a` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Body'; target_label=`chapter`; target_node_id=`cd0288c6-fca3-59d4-9890-af0dc5752c4e`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Publisher headers and footers'
2. parent=`structure:d6b13c9370a5aa78d41f79d3daca6a82`; type=`chapter`; order=0; title='Chapter 1: Body'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Publisher headers and footers'; stable_key=`structure:d6b13c9370a5aa78d41f79d3daca6a82`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Body'; stable_key=`structure:e95e65c7d6aa6ca3786684378ccaad16`; parent=`structure:d6b13c9370a5aa78d41f79d3daca6a82`; source_labels=['chapter']; source_node_ids=['cd0288c6-fca3-59d4-9890-af0dc5752c4e']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body` | `ae1fcb63-2d02-5998-b813-01432422371a` | `included` | `included` |  | structure:e95e65c7d6aa6ca3786684378ccaad16 |
| `chapter` | `cd0288c6-fca3-59d4-9890-af0dc5752c4e` | `included` | `included` |  | structure:e95e65c7d6aa6ca3786684378ccaad16 |
| `footer_a` | `5f8983af-bc1b-572f-ba9b-c4f2dc4ff438` | `non_content` | `non_content` | canonical page_footer marker is non-content |  |
| `footer_b` | `c5d8c2e1-e8f0-5547-aec6-da2c17c28a7a` | `non_content` | `non_content` | canonical page_footer marker is non-content |  |
| `header_a` | `2aac3d2b-2062-57e0-9115-bcfeb848dbe3` | `non_content` | `non_content` | canonical page_header marker is non-content |  |
| `header_b` | `c292e3e2-6416-52dc-aec9-56ff3568e2d3` | `non_content` | `non_content` | canonical page_header marker is non-content |  |
| `page_break` | `6079fd33-99a0-5a8d-937c-f90066295e7a` | `non_content` | `non_content` | canonical page_break marker is non-content |  |
| `toc` | `17c26382-40b2-546f-8521-769664cbab8a` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body` | `ae1fcb63-2d02-5998-b813-01432422371a` | 1 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F12` page=1 offset=10 length=5 |
| `chapter` | `cd0288c6-fca3-59d4-9890-af0dc5752c4e` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F12` page=1 offset=0 length=5 |
| `footer_a` | `5f8983af-bc1b-572f-ba9b-c4f2dc4ff438` | 1 | 3 | — | `page_footer` | `fixture://book-qualification/Q6-F12` page=1 offset=30 length=5 |
| `footer_b` | `c5d8c2e1-e8f0-5547-aec6-da2c17c28a7a` | 2 | 1 | — | `page_footer` | `fixture://book-qualification/Q6-F12` page=2 offset=10 length=5 |
| `header_a` | `2aac3d2b-2062-57e0-9115-bcfeb848dbe3` | 1 | 2 | — | `page_header` | `fixture://book-qualification/Q6-F12` page=1 offset=20 length=5 |
| `header_b` | `c292e3e2-6416-52dc-aec9-56ff3568e2d3` | 2 | 0 | — | `page_header` | `fixture://book-qualification/Q6-F12` page=2 offset=0 length=5 |
| `page_break` | `6079fd33-99a0-5a8d-937c-f90066295e7a` | 2 | 2 | — | `page_break` | `fixture://book-qualification/Q6-F12` page=2 offset=20 length=5 |
| `toc` | `17c26382-40b2-546f-8521-769664cbab8a` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F12` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `cd0288c6-fca3-59d4-9890-af0dc5752c4e`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F12` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Body
```

- Source node `body` / `ae1fcb63-2d02-5998-b813-01432422371a`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F12` page=1 offset=10 length=5:

```text
Body text.
```

- Source node `header_a` / `2aac3d2b-2062-57e0-9115-bcfeb848dbe3`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F12` page=1 offset=20 length=5:

```text
{"metadata": {}, "text": {"language": "", "runs": [{"link_target": "", "metadata": {}, "style": {"baseline_shift": 0.0, "font": {"background_color": "", "color": "", "is_bold": false, "is_italic": false, "is_strikethrough": false, "is_underline": false, "name": "", "size": 0.0}, "language": ""}, "text": "Running header"}]}, "type": "page_header"}
```

- Source node `footer_a` / `5f8983af-bc1b-572f-ba9b-c4f2dc4ff438`; seq=3; parent=—; location=`fixture://book-qualification/Q6-F12` page=1 offset=30 length=5:

```text
{"metadata": {}, "page_number": 0, "text": {"language": "", "runs": [{"link_target": "", "metadata": {}, "style": {"baseline_shift": 0.0, "font": {"background_color": "", "color": "", "is_bold": false, "is_italic": false, "is_strikethrough": false, "is_underline": false, "name": "", "size": 0.0}, "language": ""}, "text": "Page 1"}]}, "type": "page_footer"}
```

**Source page 2:**

- Source node `header_b` / `c292e3e2-6416-52dc-aec9-56ff3568e2d3`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F12` page=2 offset=0 length=5:

```text
{"metadata": {}, "text": {"language": "", "runs": [{"link_target": "", "metadata": {}, "style": {"baseline_shift": 0.0, "font": {"background_color": "", "color": "", "is_bold": false, "is_italic": false, "is_strikethrough": false, "is_underline": false, "name": "", "size": 0.0}, "language": ""}, "text": "Running header"}]}, "type": "page_header"}
```

- Source node `footer_b` / `c5d8c2e1-e8f0-5547-aec6-da2c17c28a7a`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F12` page=2 offset=10 length=5:

```text
{"metadata": {}, "page_number": 0, "text": {"language": "", "runs": [{"link_target": "", "metadata": {}, "style": {"baseline_shift": 0.0, "font": {"background_color": "", "color": "", "is_bold": false, "is_italic": false, "is_strikethrough": false, "is_underline": false, "name": "", "size": 0.0}, "language": ""}, "text": "Page 2"}]}, "type": "page_footer"}
```

- Source node `page_break` / `6079fd33-99a0-5a8d-937c-f90066295e7a`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F12` page=2 offset=20 length=5:

```text
{"metadata": {}, "page_number": 2, "type": "page_break"}
```

**Non-page source structures:**

- `toc` / `17c26382-40b2-546f-8521-769664cbab8a`; source page=0; location=`fixture://book-qualification/Q6-F12` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Body", "node_id": "cd0288c6-fca3-59d4-9890-af0dc5752c4e", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body` | `paragraph` | `paragraph` |
| `chapter` | `heading` | `heading` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:fe925814d5d706fbfc0d1af8b8f58f21`; payload type `heading`; source labels=['chapter']; source node IDs=['cd0288c6-fca3-59d4-9890-af0dc5752c4e'].

```text
Content block: content:fe925814d5d706fbfc0d1af8b8f58f21
Source nodes: cd0288c6-fca3-59d4-9890-af0dc5752c4e
Source location: file=fixture://book-qualification/Q6-F12 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Publisher headers and footers[key=structure:d6b13c9370a5aa78d41f79d3daca6a82, ref_order=0] > chapter:Chapter 1: Body[key=structure:e95e65c7d6aa6ca3786684378ccaad16, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Body
```

- Stable content reference `content:38f0687a4130f0de2864a9e612624bb8`; payload type `paragraph`; source labels=['body']; source node IDs=['ae1fcb63-2d02-5998-b813-01432422371a'].

```text
Content block: content:38f0687a4130f0de2864a9e612624bb8
Source nodes: ae1fcb63-2d02-5998-b813-01432422371a
Source location: file=fixture://book-qualification/Q6-F12 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Publisher headers and footers[key=structure:d6b13c9370a5aa78d41f79d3daca6a82, ref_order=1] > chapter:Chapter 1: Body[key=structure:e95e65c7d6aa6ca3786684378ccaad16, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Body text.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `exact` | `structural_evidence` | `content:38f0687a4130f0de2864a9e612624bb8` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `ec979411-b572-50ac-b315-6c6b0783b23a`:** status=`exact`; method=`structural_evidence`; target=`content:38f0687a4130f0de2864a9e612624bb8`; confidence=1.0; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "high",
    "kind": "canonical_source_node_overlap",
    "reference": "ae1fcb63-2d02-5998-b813-01432422371a"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:38f0687a4130f0de2864a9e612624bb8` | `content/paragraph` | '' | ['body'] / ['ae1fcb63-2d02-5998-b813-01432422371a'] | (1,) |
| `content:fe925814d5d706fbfc0d1af8b8f58f21` | `content/heading` | 'Chapter 1: Body' | ['chapter'] / ['cd0288c6-fca3-59d4-9890-af0dc5752c4e'] | (1,) |
| `structure:d6b13c9370a5aa78d41f79d3daca6a82` | `structure/book` | 'Publisher headers and footers' | [] / [] | () |
| `structure:e95e65c7d6aa6ca3786684378ccaad16` | `structure/chapter` | 'Chapter 1: Body' | ['chapter'] / ['cd0288c6-fca3-59d4-9890-af0dc5752c4e'] | (1,) |

**Ordered placements:**

- target=`structure:d6b13c9370a5aa78d41f79d3daca6a82` parent=`[root]` order=0 depth=0
- target=`structure:e95e65c7d6aa6ca3786684378ccaad16` parent=`structure:d6b13c9370a5aa78d41f79d3daca6a82` order=0 depth=1
- target=`content:fe925814d5d706fbfc0d1af8b8f58f21` parent=`structure:e95e65c7d6aa6ca3786684378ccaad16` order=0 depth=2
- target=`content:38f0687a4130f0de2864a9e612624bb8` parent=`structure:e95e65c7d6aa6ca3786684378ccaad16` order=1 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:e95e65c7d6aa6ca3786684378ccaad16` target=`structure:d6b13c9370a5aa78d41f79d3daca6a82` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:fe925814d5d706fbfc0d1af8b8f58f21` target=`structure:e95e65c7d6aa6ca3786684378ccaad16` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:38f0687a4130f0de2864a9e612624bb8` target=`structure:e95e65c7d6aa6ca3786684378ccaad16` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `ready`
- Assembled readiness: `ready`
- Readiness diagnostics:

```text
[]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 2,
      "disposition_counts": {
        "included": 2,
        "non_content": 6
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 8,
      "source_occurrence_count": 8,
      "structural_node_count": 2
    },
    "entity_key": "source-inventory",
    "id": "dd51bb1e-b3b8-56da-8425-90efa6b6a0ce",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Publisher headers and footers** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F12`
- Fixture source digest: `4809e5075b9def70d27afe539ea406ff67a4d17f2bd1e063668d6e9fb41c04bf`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F13 — Corrupt and missing images

- Synthetic source identity: `fixture://book-qualification/Q6-F13`
- Canonical source digest: `be8b53610bce92355d8bcda25236ef9ec19263dd5da7b0a78403bae0fd02824b`
- Fixture source document ID: `355129d7-8783-5876-82cf-a08d64a15f95`
- Automated expected readiness: `blocked`
- Assembled revision readiness: `blocked`
- Case disposition: **blocked uncertainty case; do not promote to READY.**

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

Synthetic TOC node `ee191cbb-c44c-57e7-9b56-af52bab48d68` (source page 0):
- TOC order=0; indent=0; page=1; label='Chapter 1: Assets'; target_label=`chapter`; target_node_id=`3b377328-3d5e-5383-a5bf-76960c9b12d3`

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Corrupt and missing images'
2. parent=`structure:4a4e2431d54b4ab71d682a257b6a103c`; type=`chapter`; order=0; title='Chapter 1: Assets'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Corrupt and missing images'; stable_key=`structure:4a4e2431d54b4ab71d682a257b6a103c`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`chapter`; title='Chapter 1: Assets'; stable_key=`structure:ce6a934082d0773c4f6b697e83a6f15f`; parent=`structure:4a4e2431d54b4ab71d682a257b6a103c`; source_labels=['chapter']; source_node_ids=['3b377328-3d5e-5383-a5bf-76960c9b12d3']
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `body` | `09fab8c9-8769-5cdf-9759-660035d47863` | `included` | `included` |  | structure:ce6a934082d0773c4f6b697e83a6f15f |
| `chapter` | `3b377328-3d5e-5383-a5bf-76960c9b12d3` | `included` | `included` |  | structure:ce6a934082d0773c4f6b697e83a6f15f |
| `corrupt` | `ef0d74cf-1778-5747-ac5e-860467b31dcc` | `included` | `included` |  | structure:ce6a934082d0773c4f6b697e83a6f15f |
| `missing` | `69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c` | `included` | `included` |  | structure:ce6a934082d0773c4f6b697e83a6f15f |
| `toc` | `ee191cbb-c44c-57e7-9b56-af52bab48d68` | `non_content` | `non_content` | table of contents retained as structural evidence only |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `body` | `09fab8c9-8769-5cdf-9759-660035d47863` | 1 | 3 | — | `paragraph` | `fixture://book-qualification/Q6-F13` page=1 offset=30 length=5 |
| `chapter` | `3b377328-3d5e-5383-a5bf-76960c9b12d3` | 1 | 0 | — | `heading` | `fixture://book-qualification/Q6-F13` page=1 offset=0 length=5 |
| `corrupt` | `ef0d74cf-1778-5747-ac5e-860467b31dcc` | 1 | 2 | — | `figure` | `fixture://book-qualification/Q6-F13` page=1 offset=20 length=5 |
| `missing` | `69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c` | 1 | 1 | — | `figure` | `fixture://book-qualification/Q6-F13` page=1 offset=10 length=5 |
| `toc` | `ee191cbb-c44c-57e7-9b56-af52bab48d68` | 0 | -1 | — | `table_of_contents` | `fixture://book-qualification/Q6-F13` page=0 offset=0 length=0 |

#### Canonical source content by source page

**Source page 1:**

- Source node `chapter` / `3b377328-3d5e-5383-a5bf-76960c9b12d3`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F13` page=1 offset=0 length=5:

```text
Heading level 1
1
Chapter 1: Assets
```

- Source node `missing` / `69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F13` page=1 offset=10 length=5:

```text
Synthetic source figure
Alt text: Missing image
Inline caption: [not supplied]
Separate caption node: [not supplied]
Synthetic image bytes present: False
Original image artifact: unavailable
```

- Source node `corrupt` / `ef0d74cf-1778-5747-ac5e-860467b31dcc`; seq=2; parent=—; location=`fixture://book-qualification/Q6-F13` page=1 offset=20 length=5:

```text
Synthetic source figure
Alt text: [not supplied]
Inline caption: [not supplied]
Separate caption node: [not supplied]
Synthetic image bytes present: True
Original image artifact: unavailable
```

- Source node `body` / `09fab8c9-8769-5cdf-9759-660035d47863`; seq=3; parent=—; location=`fixture://book-qualification/Q6-F13` page=1 offset=30 length=5:

```text
Asset status must remain explicit.
```

**Non-page source structures:**

- `toc` / `ee191cbb-c44c-57e7-9b56-af52bab48d68`; source page=0; location=`fixture://book-qualification/Q6-F13` page=0:

```text
{"entries": [{"indent_level": 0, "label": "Chapter 1: Assets", "node_id": "3b377328-3d5e-5383-a5bf-76960c9b12d3", "page_number": 1}], "metadata": {}, "toc_type": "auto", "type": "table_of_contents"}
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `body` | `paragraph` | `paragraph` |
| `chapter` | `heading` | `heading` |
| `corrupt` | `figure` | `figure` |
| `missing` | `figure` | `figure` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:b811a7248b1550dc30492478339107f9`; payload type `heading`; source labels=['chapter']; source node IDs=['3b377328-3d5e-5383-a5bf-76960c9b12d3'].

```text
Content block: content:b811a7248b1550dc30492478339107f9
Source nodes: 3b377328-3d5e-5383-a5bf-76960c9b12d3
Source location: file=fixture://book-qualification/Q6-F13 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Corrupt and missing images[key=structure:4a4e2431d54b4ab71d682a257b6a103c, ref_order=0] > chapter:Chapter 1: Assets[key=structure:ce6a934082d0773c4f6b697e83a6f15f, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (heading):
Heading level 1
1
Chapter 1: Assets
```

- Stable content reference `content:d7c5ea4992578783f7ef2d0bea54cfa9`; payload type `figure`; source labels=['missing']; source node IDs=['69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c'].

```text
Content block: content:d7c5ea4992578783f7ef2d0bea54cfa9
Source nodes: 69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c
Source location: file=fixture://book-qualification/Q6-F13 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Corrupt and missing images[key=structure:4a4e2431d54b4ab71d682a257b6a103c, ref_order=1] > chapter:Chapter 1: Assets[key=structure:ce6a934082d0773c4f6b697e83a6f15f, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (figure):
Figure: Missing image
Asset reference: source-node:69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c (source node 69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c)
Asset status: missing
```

- Stable content reference `content:8d84424fda3e6c3f538015eb3b4f50f2`; payload type `figure`; source labels=['corrupt']; source node IDs=['ef0d74cf-1778-5747-ac5e-860467b31dcc'].

```text
Content block: content:8d84424fda3e6c3f538015eb3b4f50f2
Source nodes: ef0d74cf-1778-5747-ac5e-860467b31dcc
Source location: file=fixture://book-qualification/Q6-F13 page=1 offset=20 length=5 element_ref=[unspecified]
Structural reference: book:Corrupt and missing images[key=structure:4a4e2431d54b4ab71d682a257b6a103c, ref_order=2] > chapter:Chapter 1: Assets[key=structure:ce6a934082d0773c4f6b697e83a6f15f, ref_order=2]
Transformation lineage: canonical_source_preserved
Payload (figure):
Figure
Asset reference: sha256:f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae (source node ef0d74cf-1778-5747-ac5e-860467b31dcc)
Asset status: corrupt
```

- Stable content reference `content:72093be06eefd8e1fba31e02ba08bede`; payload type `paragraph`; source labels=['body']; source node IDs=['09fab8c9-8769-5cdf-9759-660035d47863'].

```text
Content block: content:72093be06eefd8e1fba31e02ba08bede
Source nodes: 09fab8c9-8769-5cdf-9759-660035d47863
Source location: file=fixture://book-qualification/Q6-F13 page=1 offset=30 length=5 element_ref=[unspecified]
Structural reference: book:Corrupt and missing images[key=structure:4a4e2431d54b4ab71d682a257b6a103c, ref_order=3] > chapter:Chapter 1: Assets[key=structure:ce6a934082d0773c4f6b697e83a6f15f, ref_order=3]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Asset status must remain explicit.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `exact` | `structural_evidence` | `content:72093be06eefd8e1fba31e02ba08bede` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `4a4ff2af-691f-531e-b4cc-4065812ab3c8`:** status=`exact`; method=`structural_evidence`; target=`content:72093be06eefd8e1fba31e02ba08bede`; confidence=1.0; readiness_eligible=True.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "high",
    "kind": "canonical_source_node_overlap",
    "reference": "09fab8c9-8769-5cdf-9759-660035d47863"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:72093be06eefd8e1fba31e02ba08bede` | `content/paragraph` | '' | ['body'] / ['09fab8c9-8769-5cdf-9759-660035d47863'] | (1,) |
| `content:8d84424fda3e6c3f538015eb3b4f50f2` | `content/figure` | '' | ['corrupt'] / ['ef0d74cf-1778-5747-ac5e-860467b31dcc'] | (1,) |
| `content:b811a7248b1550dc30492478339107f9` | `content/heading` | 'Chapter 1: Assets' | ['chapter'] / ['3b377328-3d5e-5383-a5bf-76960c9b12d3'] | (1,) |
| `content:d7c5ea4992578783f7ef2d0bea54cfa9` | `content/figure` | '' | ['missing'] / ['69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c'] | (1,) |
| `structure:4a4e2431d54b4ab71d682a257b6a103c` | `structure/book` | 'Corrupt and missing images' | [] / [] | () |
| `structure:ce6a934082d0773c4f6b697e83a6f15f` | `structure/chapter` | 'Chapter 1: Assets' | ['chapter'] / ['3b377328-3d5e-5383-a5bf-76960c9b12d3'] | (1,) |

**Ordered placements:**

- target=`structure:4a4e2431d54b4ab71d682a257b6a103c` parent=`[root]` order=0 depth=0
- target=`structure:ce6a934082d0773c4f6b697e83a6f15f` parent=`structure:4a4e2431d54b4ab71d682a257b6a103c` order=0 depth=1
- target=`content:b811a7248b1550dc30492478339107f9` parent=`structure:ce6a934082d0773c4f6b697e83a6f15f` order=0 depth=2
- target=`content:d7c5ea4992578783f7ef2d0bea54cfa9` parent=`structure:ce6a934082d0773c4f6b697e83a6f15f` order=1 depth=2
- target=`content:8d84424fda3e6c3f538015eb3b4f50f2` parent=`structure:ce6a934082d0773c4f6b697e83a6f15f` order=2 depth=2
- target=`content:72093be06eefd8e1fba31e02ba08bede` parent=`structure:ce6a934082d0773c4f6b697e83a6f15f` order=3 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:ce6a934082d0773c4f6b697e83a6f15f` target=`structure:4a4e2431d54b4ab71d682a257b6a103c` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:b811a7248b1550dc30492478339107f9` target=`structure:ce6a934082d0773c4f6b697e83a6f15f` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:d7c5ea4992578783f7ef2d0bea54cfa9` target=`structure:ce6a934082d0773c4f6b697e83a6f15f` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:8d84424fda3e6c3f538015eb3b4f50f2` target=`structure:ce6a934082d0773c4f6b697e83a6f15f` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:72093be06eefd8e1fba31e02ba08bede` target=`structure:ce6a934082d0773c4f6b697e83a6f15f` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[
  [
    "corrupt",
    "sha256:f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae",
    "f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae",
    "corrupt"
  ],
  [
    "missing",
    "source-node:69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c",
    null,
    "missing"
  ]
]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| `missing` | `69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c` | `source-node:69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c` | `unavailable` | `60e6a905-62fc-57da-a8fb-7428ade65593` | **missing** | 'Missing image' | '' |
| `corrupt` | `ef0d74cf-1778-5747-ac5e-860467b31dcc` | `sha256:f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae` | `f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae` | `60e6a905-62fc-57da-a8fb-7428ade65593` | **corrupt** | '' | '' |

#### Readiness and validation diagnostics

- Expected readiness oracle: `blocked`
- Assembled readiness: `blocked`
- Readiness diagnostics:

```text
[
  {
    "code": "REQUIRED_ASSET_MISSING",
    "details": {
      "asset_id": "source-node:69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c"
    },
    "entity_key": "content:d7c5ea4992578783f7ef2d0bea54cfa9",
    "id": "db75bbff-da49-558d-8a04-7ce5b6868986",
    "message": "A required content asset is missing and blocks publication.",
    "severity": "error"
  },
  {
    "code": "REQUIRED_ASSET_CORRUPT",
    "details": {
      "asset_id": "sha256:f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae"
    },
    "entity_key": "content:8d84424fda3e6c3f538015eb3b4f50f2",
    "id": "e71e87e7-576a-55cc-8861-0ad1c18e9dde",
    "message": "A required content asset is corrupt and blocks publication.",
    "severity": "error"
  }
]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 4,
      "disposition_counts": {
        "included": 4,
        "non_content": 1
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 5,
      "source_occurrence_count": 5,
      "structural_node_count": 2
    },
    "entity_key": "source-inventory",
    "id": "2f74fbe8-811f-56bd-a0f7-9ebdefd75a11",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Corrupt and missing images** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F13`
- Fixture source digest: `be8b53610bce92355d8bcda25236ef9ec19263dd5da7b0a78403bae0fd02824b`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F14 — Ambiguous learning-unit overlap

- Synthetic source identity: `fixture://book-qualification/Q6-F14`
- Canonical source digest: `431b7d91f6e7c2b54c1a7463ffa04e98fd4d9f2f69cebeab834b270294a877b5`
- Fixture source document ID: `a72837dc-27f9-5fef-b98d-b1f00e2827d1`
- Automated expected readiness: `blocked`
- Assembled revision readiness: `blocked`
- Case disposition: **blocked uncertainty case; do not promote to READY.**

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

No TOC is present in this fixture; no author outline is supplied.

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Ambiguous learning-unit overlap'
2. parent=`structure:5c9544727efc83d9ed777d4d05754eb0`; type=`unstructured_content`; order=0; title='Unstructured content'
3. parent=`structure:195cc4dc4cc14f1f733cac15aea18328`; type=`unstructured_content`; order=0; title='Page 1 presentation'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Ambiguous learning-unit overlap'; stable_key=`structure:5c9544727efc83d9ed777d4d05754eb0`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`unstructured_content`; title='Unstructured content'; stable_key=`structure:195cc4dc4cc14f1f733cac15aea18328`; parent=`structure:5c9544727efc83d9ed777d4d05754eb0`; source_labels=[]; source_node_ids=[]
    - order=0; type=`unstructured_content`; title='Page 1 presentation'; stable_key=`structure:f74589eea2d1e2fb2c262221d79adb94`; parent=`structure:195cc4dc4cc14f1f733cac15aea18328`; source_labels=[]; source_node_ids=[]
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `other` | `8196d90f-71d0-569a-a323-9be092cc5202` | `unresolved` | `unresolved` | page grouping is presentation only, not semantic ownership |  |
| `shared` | `43575d69-f0ab-54a7-b9ac-096b0cc2cb9f` | `unresolved` | `unresolved` | page grouping is presentation only, not semantic ownership |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `other` | `8196d90f-71d0-569a-a323-9be092cc5202` | 1 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F14` page=1 offset=10 length=5 |
| `shared` | `43575d69-f0ab-54a7-b9ac-096b0cc2cb9f` | 1 | 0 | — | `paragraph` | `fixture://book-qualification/Q6-F14` page=1 offset=0 length=5 |

#### Canonical source content by source page

**Source page 1:**

- Source node `shared` / `43575d69-f0ab-54a7-b9ac-096b0cc2cb9f`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F14` page=1 offset=0 length=5:

```text
Two learning units claim this source.
```

- Source node `other` / `8196d90f-71d0-569a-a323-9be092cc5202`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F14` page=1 offset=10 length=5:

```text
Another source node.
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `other` | `paragraph` | `paragraph` |
| `shared` | `paragraph` | `paragraph` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:c490c81b054d463d7a2d21dc2cb46374`; payload type `paragraph`; source labels=['shared']; source node IDs=['43575d69-f0ab-54a7-b9ac-096b0cc2cb9f'].

```text
Content block: content:c490c81b054d463d7a2d21dc2cb46374
Source nodes: 43575d69-f0ab-54a7-b9ac-096b0cc2cb9f
Source location: file=fixture://book-qualification/Q6-F14 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Ambiguous learning-unit overlap[key=structure:5c9544727efc83d9ed777d4d05754eb0, ref_order=0] > unstructured_content:Unstructured content[key=structure:195cc4dc4cc14f1f733cac15aea18328, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Two learning units claim this source.
```

- Stable content reference `content:517ea1fd369d90288fad3a8fc0effd6f`; payload type `paragraph`; source labels=['other']; source node IDs=['8196d90f-71d0-569a-a323-9be092cc5202'].

```text
Content block: content:517ea1fd369d90288fad3a8fc0effd6f
Source nodes: 8196d90f-71d0-569a-a323-9be092cc5202
Source location: file=fixture://book-qualification/Q6-F14 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Ambiguous learning-unit overlap[key=structure:5c9544727efc83d9ed777d4d05754eb0, ref_order=1] > unstructured_content:Unstructured content[key=structure:195cc4dc4cc14f1f733cac15aea18328, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Another source node.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit_a` | `ambiguous` | `structural_evidence` | `content:c490c81b054d463d7a2d21dc2cb46374` |
| `unit_b` | `ambiguous` | `structural_evidence` | `content:c490c81b054d463d7a2d21dc2cb46374` |

**Generated mappings and source evidence:**

**LearningUnit `unit_b` / `82212912-24e8-59aa-8beb-9dc42e0d0661`:** status=`ambiguous`; method=`structural_evidence`; target=`content:c490c81b054d463d7a2d21dc2cb46374`; confidence=0.75; readiness_eligible=False.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "43575d69-f0ab-54a7-b9ac-096b0cc2cb9f"
  }
]
```

Mapping findings:

```text
[]
```

**LearningUnit `unit_a` / `d90f7d74-4f2b-5437-bace-f7678723d3c4`:** status=`ambiguous`; method=`structural_evidence`; target=`content:c490c81b054d463d7a2d21dc2cb46374`; confidence=0.75; readiness_eligible=False.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 0
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "43575d69-f0ab-54a7-b9ac-096b0cc2cb9f"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:517ea1fd369d90288fad3a8fc0effd6f` | `content/paragraph` | '' | ['other'] / ['8196d90f-71d0-569a-a323-9be092cc5202'] | (1,) |
| `content:c490c81b054d463d7a2d21dc2cb46374` | `content/paragraph` | '' | ['shared'] / ['43575d69-f0ab-54a7-b9ac-096b0cc2cb9f'] | (1,) |
| `structure:195cc4dc4cc14f1f733cac15aea18328` | `structure/unstructured_content` | 'Unstructured content' | [] / [] | () |
| `structure:5c9544727efc83d9ed777d4d05754eb0` | `structure/book` | 'Ambiguous learning-unit overlap' | [] / [] | () |
| `structure:f74589eea2d1e2fb2c262221d79adb94` | `structure/unstructured_content` | 'Page 1 presentation' | [] / [] | (1,) |

**Ordered placements:**

- target=`structure:5c9544727efc83d9ed777d4d05754eb0` parent=`[root]` order=0 depth=0
- target=`structure:195cc4dc4cc14f1f733cac15aea18328` parent=`structure:5c9544727efc83d9ed777d4d05754eb0` order=0 depth=1
- target=`content:c490c81b054d463d7a2d21dc2cb46374` parent=`structure:195cc4dc4cc14f1f733cac15aea18328` order=0 depth=2
- target=`content:517ea1fd369d90288fad3a8fc0effd6f` parent=`structure:195cc4dc4cc14f1f733cac15aea18328` order=1 depth=2
- target=`structure:f74589eea2d1e2fb2c262221d79adb94` parent=`structure:195cc4dc4cc14f1f733cac15aea18328` order=0 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:195cc4dc4cc14f1f733cac15aea18328` target=`structure:5c9544727efc83d9ed777d4d05754eb0` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:c490c81b054d463d7a2d21dc2cb46374` target=`structure:195cc4dc4cc14f1f733cac15aea18328` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:517ea1fd369d90288fad3a8fc0effd6f` target=`structure:195cc4dc4cc14f1f733cac15aea18328` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:f74589eea2d1e2fb2c262221d79adb94` target=`structure:195cc4dc4cc14f1f733cac15aea18328` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `blocked`
- Assembled readiness: `blocked`
- Readiness diagnostics:

```text
[
  {
    "code": "SOURCE_DISPOSITION_UNRESOLVED",
    "details": {},
    "entity_key": "43575d69-f0ab-54a7-b9ac-096b0cc2cb9f",
    "id": "f8f94f9e-c77c-56fa-8263-35d9eebf8008",
    "message": "A canonical source node has unresolved disposition.",
    "severity": "error"
  },
  {
    "code": "SOURCE_DISPOSITION_UNRESOLVED",
    "details": {},
    "entity_key": "8196d90f-71d0-569a-a323-9be092cc5202",
    "id": "20bd8141-8498-55d6-91d2-444c4f5cd3ff",
    "message": "A canonical source node has unresolved disposition.",
    "severity": "error"
  },
  {
    "code": "STRUCTURAL_CANDIDATE_INFERRED",
    "details": {
      "decision": "inferred",
      "resolved_structure_key": "structure:f74589eea2d1e2fb2c262221d79adb94"
    },
    "entity_key": "candidate:7d5b199ed4b9d9d1f307569e27c93f27",
    "id": "62215e3a-4a31-5b99-89f0-cdb5d5c18ac9",
    "message": "An evidence-supported inferred structural boundary was materialized.",
    "severity": "warning"
  },
  {
    "code": "UNSTRUCTURED_CONTENT_PRESENT",
    "details": {},
    "entity_key": null,
    "id": "2cbe2aa3-5586-5d16-b10d-d3d697df7075",
    "message": "The revision contains content without a resolved structural placement.",
    "severity": "warning"
  },
  {
    "code": "LEARNING_UNIT_MAPPING_INELIGIBLE",
    "details": {
      "method": "structural_evidence",
      "status": "ambiguous"
    },
    "entity_key": "82212912-24e8-59aa-8beb-9dc42e0d0661",
    "id": "8f539061-4461-55ea-b06c-fbad55294b56",
    "message": "A LearningUnit mapping lacks supported status or evidence.",
    "severity": "error"
  },
  {
    "code": "LEARNING_UNIT_MAPPING_AMBIGUOUS",
    "details": {},
    "entity_key": "82212912-24e8-59aa-8beb-9dc42e0d0661",
    "id": "425eaba7-6e9b-554f-9a8f-883d7f49f5c4",
    "message": "An ambiguous LearningUnit mapping prevents readiness.",
    "severity": "error"
  },
  {
    "code": "LEARNING_UNIT_MAPPING_INELIGIBLE",
    "details": {
      "method": "structural_evidence",
      "status": "ambiguous"
    },
    "entity_key": "d90f7d74-4f2b-5437-bace-f7678723d3c4",
    "id": "286cf35b-3df3-59b0-864e-9e4da02948f4",
    "message": "A LearningUnit mapping lacks supported status or evidence.",
    "severity": "error"
  },
  {
    "code": "LEARNING_UNIT_MAPPING_AMBIGUOUS",
    "details": {},
    "entity_key": "d90f7d74-4f2b-5437-bace-f7678723d3c4",
    "id": "bd250496-5739-543a-bbbd-18dc7eaa7de1",
    "message": "An ambiguous LearningUnit mapping prevents readiness.",
    "severity": "error"
  },
  {
    "code": "ELIGIBLE_LEARNING_UNIT_MAPPING_MISSING",
    "details": {},
    "entity_key": "82212912-24e8-59aa-8beb-9dc42e0d0661",
    "id": "2644f225-dbd9-517f-b6c0-bdde7cce917e",
    "message": "An eligible LearningUnit lacks an evidence-supported exact or supported mapping.",
    "severity": "error"
  },
  {
    "code": "ELIGIBLE_LEARNING_UNIT_MAPPING_MISSING",
    "details": {},
    "entity_key": "d90f7d74-4f2b-5437-bace-f7678723d3c4",
    "id": "15586fcc-d454-59e5-ba3f-d1a607e8caf5",
    "message": "An eligible LearningUnit lacks an evidence-supported exact or supported mapping.",
    "severity": "error"
  }
]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 2,
      "disposition_counts": {
        "unresolved": 2
      },
      "learning_unit_mapping_count": 2,
      "source_disposition_count": 2,
      "source_occurrence_count": 2,
      "structural_node_count": 3
    },
    "entity_key": "source-inventory",
    "id": "bd824376-e689-53f0-b3d4-8dace78e3009",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  },
  {
    "code": "SOURCE_OCCURRENCES_UNRESOLVED",
    "details": {
      "source_node_ids": [
        "43575d69-f0ab-54a7-b9ac-096b0cc2cb9f",
        "8196d90f-71d0-569a-a323-9be092cc5202"
      ]
    },
    "entity_key": "source-inventory",
    "id": "e63b4e2f-a2dc-5792-9312-2d44cea416b2",
    "message": "Canonical source occurrences are preserved without semantic ownership.",
    "severity": "warning"
  },
  {
    "code": "LEARNING_UNIT_MAPPINGS_NON_AUTHORITATIVE",
    "details": {
      "mapping_ids": [
        "19656125-5e4f-5b54-9a2c-dd3ae0804b46",
        "e967c8f8-982d-5878-895b-a05fbe56c6de"
      ]
    },
    "entity_key": "learning-unit-mappings",
    "id": "780abf17-4101-58be-b2c1-cfd614f9711a",
    "message": "Some LearningUnit mappings remain non-authoritative and are not promoted.",
    "severity": "warning"
  },
  {
    "code": "LEARNING_UNIT_SOURCE_COVERAGE_UNRESOLVED",
    "details": {
      "uncovered_known_source_node_ids_by_unit": {
        "82212912-24e8-59aa-8beb-9dc42e0d0661": [
          "43575d69-f0ab-54a7-b9ac-096b0cc2cb9f"
        ],
        "d90f7d74-4f2b-5437-bace-f7678723d3c4": [
          "43575d69-f0ab-54a7-b9ac-096b0cc2cb9f"
        ]
      }
    },
    "entity_key": "learning-unit-mappings",
    "id": "1a7e5f35-2ec1-540f-8d76-fa6fd2a04b2c",
    "message": "Known LearningUnit source references are not all covered by valid mappings.",
    "severity": "warning"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Ambiguous learning-unit overlap** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F14`
- Fixture source digest: `431b7d91f6e7c2b54c1a7463ffa04e98fd4d9f2f69cebeab834b270294a877b5`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

### Q6-F15 — Partially unresolved source-node ownership

- Synthetic source identity: `fixture://book-qualification/Q6-F15`
- Canonical source digest: `60c57da726e334650650261e640a0d2ec6805de685f93baf710eba24f9b4252e`
- Fixture source document ID: `bf146130-2cdf-5d58-8479-c30cd873cdf0`
- Automated expected readiness: `blocked`
- Assembled revision readiness: `blocked`
- Case disposition: **blocked uncertainty case; do not promote to READY.**

#### Source and outline availability

- Original source artifact: UNAVAILABLE: no original PDF or external source artifact is included.
- Author-provided expected outline: UNAVAILABLE: no independently authored expected outline was supplied. The automated fixture hierarchy oracle below is not an author outline.
- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.
- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.

#### Source TOC evidence (if present; synthetic input only)

No TOC is present in this fixture; no author outline is supplied.

#### Expected automated hierarchy versus generated Book hierarchy

Expected hierarchy below is the fixed test oracle, not a human-authored outline.

**Expected hierarchy oracle:**

```text
1. parent=`[book root]`; type=`book`; order=0; title='Partially unresolved source-node ownership'
2. parent=`structure:4083f55a4c98706d1d2aaf4145af455e`; type=`unstructured_content`; order=0; title='Unstructured content'
3. parent=`structure:a365b8ce0abec0cc2dbc516a3927be61`; type=`unstructured_content`; order=0; title='Page 1 presentation'
```

**Generated Book hierarchy/order:**

```text
- order=0; type=`book`; title='Partially unresolved source-node ownership'; stable_key=`structure:4083f55a4c98706d1d2aaf4145af455e`; parent=`[book root]`; source_labels=[]; source_node_ids=[]
  - order=0; type=`unstructured_content`; title='Unstructured content'; stable_key=`structure:a365b8ce0abec0cc2dbc516a3927be61`; parent=`structure:4083f55a4c98706d1d2aaf4145af455e`; source_labels=[]; source_node_ids=[]
    - order=0; type=`unstructured_content`; title='Page 1 presentation'; stable_key=`structure:5fe48027d5b938f7570056c97a56222e`; parent=`structure:a365b8ce0abec0cc2dbc516a3927be61`; source_labels=[]; source_node_ids=[]
```

#### Expected dispositions versus assembled dispositions

| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |
|---|---|---|---|---|---|
| `known` | `03e8df44-23b5-50ad-85bc-fdd533f4c87a` | `unresolved` | `unresolved` | page grouping is presentation only, not semantic ownership |  |
| `other` | `47a26330-82bf-55da-ab02-0ef708469d0c` | `unresolved` | `unresolved` | page grouping is presentation only, not semantic ownership |  |

#### Expected source inventory

| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |
|---|---|---:|---:|---|---|---|
| `known` | `03e8df44-23b5-50ad-85bc-fdd533f4c87a` | 1 | 0 | — | `paragraph` | `fixture://book-qualification/Q6-F15` page=1 offset=0 length=5 |
| `other` | `47a26330-82bf-55da-ab02-0ef708469d0c` | 1 | 1 | — | `paragraph` | `fixture://book-qualification/Q6-F15` page=1 offset=10 length=5 |

#### Canonical source content by source page

**Source page 1:**

- Source node `known` / `03e8df44-23b5-50ad-85bc-fdd533f4c87a`; seq=0; parent=—; location=`fixture://book-qualification/Q6-F15` page=1 offset=0 length=5:

```text
Known source node.
```

- Source node `other` / `47a26330-82bf-55da-ab02-0ef708469d0c`; seq=1; parent=—; location=`fixture://book-qualification/Q6-F15` page=1 offset=10 length=5:

```text
Other source.
```

#### Expected content types versus generated content types

These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.

| Source label | Expected type | Generated type |
|---|---|---|
| `known` | `paragraph` | `paragraph` |
| `other` | `paragraph` | `paragraph` |

#### Generated Book content by source page

**Generated output for source page 1:**

- Stable content reference `content:7f38e69dedefda882f4f201102d90814`; payload type `paragraph`; source labels=['known']; source node IDs=['03e8df44-23b5-50ad-85bc-fdd533f4c87a'].

```text
Content block: content:7f38e69dedefda882f4f201102d90814
Source nodes: 03e8df44-23b5-50ad-85bc-fdd533f4c87a
Source location: file=fixture://book-qualification/Q6-F15 page=1 offset=0 length=5 element_ref=[unspecified]
Structural reference: book:Partially unresolved source-node ownership[key=structure:4083f55a4c98706d1d2aaf4145af455e, ref_order=0] > unstructured_content:Unstructured content[key=structure:a365b8ce0abec0cc2dbc516a3927be61, ref_order=0]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Known source node.
```

- Stable content reference `content:dcbb94f025ed15aac0eed63a3a41c945`; payload type `paragraph`; source labels=['other']; source node IDs=['47a26330-82bf-55da-ab02-0ef708469d0c'].

```text
Content block: content:dcbb94f025ed15aac0eed63a3a41c945
Source nodes: 47a26330-82bf-55da-ab02-0ef708469d0c
Source location: file=fixture://book-qualification/Q6-F15 page=1 offset=10 length=5 element_ref=[unspecified]
Structural reference: book:Partially unresolved source-node ownership[key=structure:4083f55a4c98706d1d2aaf4145af455e, ref_order=1] > unstructured_content:Unstructured content[key=structure:a365b8ce0abec0cc2dbc516a3927be61, ref_order=1]
Transformation lineage: canonical_source_preserved
Payload (paragraph):
Other source.
```

#### LearningUnit mappings and evidence

**Automated expected mapping oracle (not human-authored evidence):**

| LearningUnit | Expected status | Expected method | Expected target |
|---|---|---|---|
| `unit` | `inferred` | `structural_evidence` | `content:7f38e69dedefda882f4f201102d90814` |

**Generated mappings and source evidence:**

**LearningUnit `unit` / `833863c8-e4ca-51a2-83de-b0db4f0cdbf1`:** status=`inferred`; method=`structural_evidence`; target=`content:7f38e69dedefda882f4f201102d90814`; confidence=0.5; readiness_eligible=False.

Evidence:

```text
[
  {
    "details": {
      "target_kind": "content",
      "unresolved_source_node_count": 1
    },
    "grade": "medium",
    "kind": "canonical_source_node_overlap",
    "reference": "03e8df44-23b5-50ad-85bc-fdd533f4c87a"
  }
]
```

Mapping findings:

```text
[]
```


#### Navigation projection

| Target key | Kind/type | Title | Source labels/IDs | Pages |
|---|---|---|---|---|
| `content:7f38e69dedefda882f4f201102d90814` | `content/paragraph` | '' | ['known'] / ['03e8df44-23b5-50ad-85bc-fdd533f4c87a'] | (1,) |
| `content:dcbb94f025ed15aac0eed63a3a41c945` | `content/paragraph` | '' | ['other'] / ['47a26330-82bf-55da-ab02-0ef708469d0c'] | (1,) |
| `structure:4083f55a4c98706d1d2aaf4145af455e` | `structure/book` | 'Partially unresolved source-node ownership' | [] / [] | () |
| `structure:5fe48027d5b938f7570056c97a56222e` | `structure/unstructured_content` | 'Page 1 presentation' | [] / [] | (1,) |
| `structure:a365b8ce0abec0cc2dbc516a3927be61` | `structure/unstructured_content` | 'Unstructured content' | [] / [] | () |

**Ordered placements:**

- target=`structure:4083f55a4c98706d1d2aaf4145af455e` parent=`[root]` order=0 depth=0
- target=`structure:a365b8ce0abec0cc2dbc516a3927be61` parent=`structure:4083f55a4c98706d1d2aaf4145af455e` order=0 depth=1
- target=`content:7f38e69dedefda882f4f201102d90814` parent=`structure:a365b8ce0abec0cc2dbc516a3927be61` order=0 depth=2
- target=`content:dcbb94f025ed15aac0eed63a3a41c945` parent=`structure:a365b8ce0abec0cc2dbc516a3927be61` order=1 depth=2
- target=`structure:5fe48027d5b938f7570056c97a56222e` parent=`structure:a365b8ce0abec0cc2dbc516a3927be61` order=0 depth=2

**Navigation links and issues:**

- link origin=generated kind=parent status=resolved source=`structure:a365b8ce0abec0cc2dbc516a3927be61` target=`structure:4083f55a4c98706d1d2aaf4145af455e` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:7f38e69dedefda882f4f201102d90814` target=`structure:a365b8ce0abec0cc2dbc516a3927be61` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`content:dcbb94f025ed15aac0eed63a3a41c945` target=`structure:a365b8ce0abec0cc2dbc516a3927be61` source_node_id=`None` label='' diagnostic=—
- link origin=generated kind=parent status=resolved source=`structure:5fe48027d5b938f7570056c97a56222e` target=`structure:a365b8ce0abec0cc2dbc516a3927be61` source_node_id=`None` label='' diagnostic=—

#### Assets and degraded indicators

Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.

**Automated expected asset oracle (not independent source evidence):**

```text
[]
```

**Generated asset references and indicators:**

| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |
|---|---|---|---|---|---|---|---|
| — | — | no figure assets | — | — | — | — | — |

#### Readiness and validation diagnostics

- Expected readiness oracle: `blocked`
- Assembled readiness: `blocked`
- Readiness diagnostics:

```text
[
  {
    "code": "SOURCE_DISPOSITION_UNRESOLVED",
    "details": {},
    "entity_key": "03e8df44-23b5-50ad-85bc-fdd533f4c87a",
    "id": "6dbe0ee3-c34e-5b53-b546-eb3952fe149f",
    "message": "A canonical source node has unresolved disposition.",
    "severity": "error"
  },
  {
    "code": "SOURCE_DISPOSITION_UNRESOLVED",
    "details": {},
    "entity_key": "47a26330-82bf-55da-ab02-0ef708469d0c",
    "id": "0c94751f-cf3a-5f12-9554-9d55e283f9f1",
    "message": "A canonical source node has unresolved disposition.",
    "severity": "error"
  },
  {
    "code": "STRUCTURAL_CANDIDATE_INFERRED",
    "details": {
      "decision": "inferred",
      "resolved_structure_key": "structure:5fe48027d5b938f7570056c97a56222e"
    },
    "entity_key": "candidate:f5396f25fc4219780006fad50b192762",
    "id": "1cf0d487-edcd-5dd4-90eb-1b26b3409d44",
    "message": "An evidence-supported inferred structural boundary was materialized.",
    "severity": "warning"
  },
  {
    "code": "UNSTRUCTURED_CONTENT_PRESENT",
    "details": {},
    "entity_key": null,
    "id": "732297df-03d7-5d3f-849f-20c06d81f466",
    "message": "The revision contains content without a resolved structural placement.",
    "severity": "warning"
  },
  {
    "code": "LEARNING_UNIT_MAPPING_INELIGIBLE",
    "details": {
      "method": "structural_evidence",
      "status": "inferred"
    },
    "entity_key": "833863c8-e4ca-51a2-83de-b0db4f0cdbf1",
    "id": "ae7303e2-8b84-5012-8cd7-78a732de5226",
    "message": "A LearningUnit mapping lacks supported status or evidence.",
    "severity": "error"
  },
  {
    "code": "ELIGIBLE_LEARNING_UNIT_MAPPING_MISSING",
    "details": {},
    "entity_key": "833863c8-e4ca-51a2-83de-b0db4f0cdbf1",
    "id": "99a57299-0519-5564-b1bf-f9aa086fb88b",
    "message": "An eligible LearningUnit lacks an evidence-supported exact or supported mapping.",
    "severity": "error"
  }
]
```

- Revision validation diagnostics:

```text
[
  {
    "code": "SOURCE_RECONCILIATION_COMPLETE",
    "details": {
      "content_block_count": 2,
      "disposition_counts": {
        "unresolved": 2
      },
      "learning_unit_mapping_count": 1,
      "source_disposition_count": 2,
      "source_occurrence_count": 2,
      "structural_node_count": 3
    },
    "entity_key": "source-inventory",
    "id": "28d2baa6-4bea-5853-bab3-6408804280c7",
    "message": "Every canonical source occurrence has one reconciled disposition.",
    "severity": "info"
  },
  {
    "code": "SOURCE_OCCURRENCES_UNRESOLVED",
    "details": {
      "source_node_ids": [
        "03e8df44-23b5-50ad-85bc-fdd533f4c87a",
        "47a26330-82bf-55da-ab02-0ef708469d0c"
      ]
    },
    "entity_key": "source-inventory",
    "id": "a3b37c75-cc0e-5aaa-a7e5-3bb7dda6f2b9",
    "message": "Canonical source occurrences are preserved without semantic ownership.",
    "severity": "warning"
  },
  {
    "code": "LEARNING_UNIT_MAPPINGS_NON_AUTHORITATIVE",
    "details": {
      "mapping_ids": [
        "3b40e592-ccd6-5ab1-85bf-301153e93e08"
      ]
    },
    "entity_key": "learning-unit-mappings",
    "id": "de7177ed-f4c7-536a-9001-7d54681f8d04",
    "message": "Some LearningUnit mappings remain non-authoritative and are not promoted.",
    "severity": "warning"
  },
  {
    "code": "LEARNING_UNIT_SOURCE_COVERAGE_UNRESOLVED",
    "details": {
      "uncovered_known_source_node_ids_by_unit": {
        "833863c8-e4ca-51a2-83de-b0db4f0cdbf1": [
          "03e8df44-23b5-50ad-85bc-fdd533f4c87a"
        ]
      }
    },
    "entity_key": "learning-unit-mappings",
    "id": "4e6bd23e-35b3-5f82-8d4e-a4455eae99cd",
    "message": "Known LearningUnit source references are not all covered by valid mappings.",
    "severity": "warning"
  },
  {
    "code": "LEARNING_UNIT_SOURCE_REFERENCES_UNRESOLVED",
    "details": {
      "source_node_ids": [
        "288ee733-b258-50c6-a840-c59363138520"
      ]
    },
    "entity_key": "learning-unit-mappings",
    "id": "79a9bf4d-1a15-5000-bdc3-a53e3f05802a",
    "message": "LearningUnit source references outside the canonical inventory remain unresolved.",
    "severity": "warning"
  }
]
```

#### Review questions for this fixture

Assess whether the generated result for **Partially unresolved source-node ownership** is educationally coherent and navigable given the source representation above. Compare each page-level output to its source-node evidence; distinguish oracle agreement from author/source fidelity. Describe a learner-goal walkthrough: how would a learner move through the structure, locate this content, and connect examples/exercises to the material? Explain confusion, continuity, or pedagogical impact in prose rather than checking automated assertions. The intended learner level/curriculum is not supplied; state any context you assume or mark appropriateness `unable to assess`. For blocked cases, assess whether the uncertainty and limitation are communicated accurately and whether blocked status is preserved.

#### Durable human-review record (blank until a reviewer completes it)

- Fixture ID: `Q6-F15`
- Fixture source digest: `60c57da726e334650650261e640a0d2ec6805de685f93baf710eba24f9b4252e`
- Reviewer name and educational designation: (record here)
- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)
- Review date (ISO 8601): (record here)
- Source artifact actually examined or `unavailable`: (record here)
- Human-authored expected-outline reference or `unavailable`: (record here)
- Narrative learner walkthrough and rationale (not only a checklist): (record here)
- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)
- Source references for each observation (page, source label/UUID, location): (record here)
- Educational impact and severity: (record here)
- Degraded/ambiguous behavior communication assessment: (record here)
- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)
- Owner disposition for blocking findings/disagreements: (record separately; do not infer)
- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`

## B6 gate rule

B6 remains BLOCKED until an owner-designated human reviewer completes representative content review and every blocking finding is resolved or explicitly dispositioned by the owner. An `unable to assess` verdict is valid review evidence but does not pass B6. Do not mark B6 PASS based solely on packet generation, fixture oracles, rendering, or synthetic content.
