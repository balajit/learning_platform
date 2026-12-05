# PyMuPDF-to-Document Reconstruction: Algorithm Problem Definitions

This document identifies the algorithmic problems to investigate in the independent source-to-document reconstruction exercise. These are problem definitions, not proposed algorithms or approved implementation designs.

The investigation must use the original PDFs and captured PyMuPDF observations as its evidence. The existing learning-platform pipeline and its output are excluded from establishing expected behavior.

## Problem Definitions

### PD-01 — Character Identity and Source Fidelity

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-01 |
| Problem name | Character Identity and Source Fidelity |
| Problem statement | Represent the characters reported by the source while preserving Unicode values, glyph-related information, character boundaries, and source association. |
| Scope | Character-level identity and source fidelity. |
| Out of scope | Semantic interpretation of character sequences. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Given PyMuPDF character-level observations, determine how to represent the characters actually reported by the source while preserving their Unicode values, glyph-related information where available, original character boundaries, and source association. Identify cases where the reported character information is missing, ambiguous, substituted, or insufficient to establish the visible character.

### PD-02 — Character Ordering and Reading Sequence

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-02 |
| Problem name | Character Ordering and Reading Sequence |
| Problem statement | Establish native extraction order and determine when source geometry supports a human-readable sequence. |
| Scope | Character ordering and reading sequence. |
| Out of scope | Assuming native extraction order is always visual reading order. |
| Dependencies | PD-01; PD-05; PD-11. |
| Status | Not investigated |

#### Problem definition

Determine what character ordering is explicitly provided by PyMuPDF and what ordering, if any, can be established as the human-readable sequence from source geometry and other observations. Distinguish native extraction order from visually supported reading order. Identify cases where the evidence does not establish a unique order.

### PD-03 — Character, Word, Span, Line, and Block Grouping

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-03 |
| Problem name | Character, Word, Span, Line, and Block Grouping |
| Problem statement | Establish which text groupings are directly reported and which can be reconstructed while preserving source boundaries. |
| Scope | Text grouping from character through block level. |
| Out of scope | Inventing or silently changing content or grouping. |
| Dependencies | PD-01; PD-02; PD-05; PD-11. |
| Status | Not investigated |

#### Problem definition

Determine how individual characters relate to words, spans, lines, and blocks, and which groupings are directly reported versus reconstructed. Establish how grouping can preserve source boundaries and spatial relationships without silently inserting, deleting, or reordering content.

### PD-04 — Whitespace and Text Boundary Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-04 |
| Problem name | Whitespace and Text Boundary Reconstruction |
| Problem statement | Distinguish explicit whitespace from boundaries inferred from visual gaps and identify when geometry is inconclusive. |
| Scope | Whitespace and text-boundary evidence. |
| Out of scope | Treating inferred gaps as source characters or certain word boundaries. |
| Dependencies | PD-01; PD-03; PD-05. |
| Status | Not investigated |

#### Problem definition

Determine where whitespace and other text boundaries are explicitly present in the extracted observations and where visual gaps may indicate boundaries that are not represented as characters. Distinguish source whitespace from any reconstructed boundary, and identify cases where geometry cannot reliably distinguish a word gap from other spacing.

### PD-05 — Coordinate Systems and Geometric Relationships

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-05 |
| Problem name | Coordinate Systems and Geometric Relationships |
| Problem statement | Establish consistent interpretation of page geometry, transformations, origins, and bounding boxes. |
| Scope | Coordinate systems and geometric relationships. |
| Out of scope | Discarding original coordinates or assuming coordinate spaces are interchangeable. |
| Dependencies | None identified; foundational input to geometry-dependent problems. |
| Status | Not investigated |

#### Problem definition

Determine how page geometry, crop boxes, rotation, transformation matrices, character origins, and bounding boxes relate to one another. Establish how positions can be compared consistently while preserving the original reported coordinates and transformations. Identify cases where coordinate evidence is incomplete or inconsistent.

### PD-06 — Baseline and Relative Text Position

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-06 |
| Problem name | Baseline and Relative Text Position |
| Problem statement | Establish baselines and relative vertical positions from available origins, boxes, font metrics, and traces. |
| Scope | Baseline and relative text positioning. |
| Out of scope | Assigning semantic meaning from vertical position alone. |
| Dependencies | PD-05; PD-11. |
| Status | Not investigated |

#### Problem definition

Determine how baselines and relative vertical positions can be established from character and span origins, bounding boxes, font metrics, and text traces where available. Identify the evidence and limitations involved in comparing characters across spans, lines, and fonts.

### PD-07 — Superscript and Subscript Identification and Association

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-07 |
| Problem name | Superscript and Subscript Identification and Association |
| Problem statement | Determine whether relative positioning supports superscript/subscript classification and association with a base. |
| Scope | Superscript/subscript positioning and association. |
| Out of scope | Assuming every raised or lowered character is mathematical notation. |
| Dependencies | PD-01; PD-05; PD-06; PD-12. |
| Status | Not investigated |

#### Problem definition

Determine whether a character or character sequence is positioned as a superscript or subscript relative to surrounding text, and whether the evidence supports associating it with a particular base character or expression. Distinguish positional evidence from semantic meaning. Account for alternative explanations such as footnote markers, annotations, and ordinary text at a different vertical position.

### PD-08 — Inline Mathematics and Prose Relationship

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-08 |
| Problem name | Inline Mathematics and Prose Relationship |
| Problem statement | Determine how mathematical-looking content embedded in running text relates spatially and structurally to surrounding prose. |
| Scope | Mixed prose and inline mathematical content. |
| Out of scope | Semantic interpretation not justified by source observations. |
| Dependencies | PD-02; PD-03; PD-05; PD-07; PD-09; PD-12. |
| Status | Not investigated |

#### Problem definition

Determine how mathematical-looking content embedded in running text can be distinguished spatially and structurally from surrounding prose, and how its original position and relationship to the sentence can be preserved. Establish how to represent mixed prose and mathematics without splitting, flattening, or reordering their content.

### PD-09 — Mathematical Layout Structure Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-09 |
| Problem name | Mathematical Layout Structure Reconstruction |
| Problem statement | Determine which mathematical structures can be reconstructed from text, geometry, font, and drawing observations. |
| Scope | Mathematical layout structures represented in the corpus. |
| Out of scope | Claiming mathematical semantics where layout evidence is insufficient. |
| Dependencies | PD-05; PD-06; PD-07; PD-10; PD-11; PD-12. |
| Status | Not investigated |

#### Problem definition

Determine which mathematical structures can be reconstructed from character positions, font properties, spans, lines, and drawing observations. The investigation includes, where represented in the corpus:

- Fractions and numerator/denominator relationships.
- Radicals and the relationship between the radical symbol and its contents.
- Superscripts, subscripts, and exponent/base relationships.
- Multi-character operators and mathematical symbols.
- Aligned, stacked, or multi-line expressions.

For each structure, distinguish directly observed facts, evidence-supported relationships, and unresolved interpretations.

### PD-10 — Drawing and Non-Text Observation Association

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-10 |
| Problem name | Drawing and Non-Text Observation Association |
| Problem statement | Determine when drawings and other non-text observations provide evidence about nearby text or mathematical layout. |
| Scope | Association of non-text observations with text or layout regions. |
| Out of scope | Assuming proximity alone proves semantic association. |
| Dependencies | PD-05; PD-11; PD-12. |
| Status | Not investigated |

#### Problem definition

Determine when drawings, lines, shapes, image observations, or other non-text elements provide evidence about nearby text or mathematical layout. Establish whether an observed graphic can be associated with a particular expression or region, and identify cases where proximity alone is insufficient to establish that relationship.

### PD-11 — Cross-Observation Reconciliation and Ambiguity

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-11 |
| Problem name | Cross-Observation Reconciliation and Ambiguity |
| Problem statement | Compare overlapping PyMuPDF observations without duplicating content or silently resolving disagreements. |
| Scope | Reconciliation of overlapping observations and conflicts. |
| Out of scope | Treating alternate extraction views as independent content or silently choosing a conflicting view. |
| Dependencies | PD-01; PD-02; PD-03; PD-05; PD-10. |
| Status | Not investigated |

#### Problem definition

Determine how to compare overlapping PyMuPDF observations—such as rawdict, dict, words, blocks, text traces, fonts, drawings, and bounding-box logs—without treating duplicate representations as independent content or silently choosing one when they disagree. Preserve the origin of each observation and explicitly identify conflicts, omissions, and uncertainty.

### PD-12 — Evidence-Bounded Reconstruction and Uncertainty

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-12 |
| Problem name | Evidence-Bounded Reconstruction and Uncertainty |
| Problem statement | Classify conclusions by evidentiary strength and preserve alternative interpretations and missing evidence. |
| Scope | Evidence classification and uncertainty handling across reconstruction. |
| Out of scope | Presenting heuristic conclusions as facts directly reported by PyMuPDF. |
| Dependencies | Applies across all problem definitions. |
| Status | Not investigated |

#### Problem definition

Determine how a reconstructed relationship can be classified as directly observed, supported by available evidence, ambiguous, or undetermined. Establish how alternative interpretations and missing evidence remain visible rather than being converted into asserted structure. No algorithm may present a heuristic conclusion as a fact reported by PyMuPDF.

### PD-13 — Source-to-Reconstruction Traceability

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-13 |
| Problem name | Source-to-Reconstruction Traceability |
| Problem statement | Preserve traceable links from reconstructed content and relationships to original observations and source locations. |
| Scope | Source provenance and traceability. |
| Out of scope | Losing source addresses or geometry during grouping and reconstruction. |
| Dependencies | PD-01; PD-03; PD-05; PD-11. |
| Status | Not investigated |

#### Problem definition

Determine how every reconstructed character, grouping, and relationship can retain a traceable association to its original PyMuPDF observation and source location. Preserve original source addresses and geometry even when a later representation groups or relates multiple observations.

### PD-14 — Reconstruction Fidelity and Completeness Assessment

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-14 |
| Problem name | Reconstruction Fidelity and Completeness Assessment |
| Problem statement | Assess preservation of source content, order, spatial relationships, and prose/math relationships against independent expectations. |
| Scope | Fidelity and completeness assessment. |
| Out of scope | Using counts or metrics alone as proof of correctness; using existing pipeline output as the oracle. |
| Dependencies | PD-01 through PD-13. |
| Status | Not investigated |

#### Problem definition

Determine how to assess whether a reconstructed representation preserves the source's content, ordering, spatial relationships, and mathematical/prose relationships. The assessment must use independently established expectations from the original PDF and PyMuPDF evidence; counts, presence checks, or metrics alone are not sufficient to establish correctness.

## Investigation Boundary

These problem definitions identify questions that require investigation. They do not assert that every problem can be solved from PyMuPDF observations alone. Each investigation must establish:

1. What PyMuPDF directly reports.
2. What relationships can be reconstructed from that evidence.
3. What remains ambiguous or undetermined.
4. What source information or additional observation would be needed to resolve the ambiguity.

The initial investigation starts with `e_equations.pdf` and then applies the same analysis to the remaining six corpus PDFs. No existing pipeline output is to be used as the expected result or as evidence for these definitions.
