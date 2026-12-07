# PyMuPDF Source-to-Document Reconstruction: Problem Definitions

## Purpose

Identify the independent problems for which we must investigate and develop evidence-based reconstruction algorithms.

The investigation must use the original PDF and PyMuPDF observations as its source of evidence. The existing learning platform pipeline must not be used to define expected behavior or influence the reconstruction.

## Problem Groups

| Group | Included problem definitions | Purpose |
|---|---|---|
| Text Reconstruction | PD-02–PD-04 | Establish text reading order, grouping/continuity, and text geometry/baseline relationships. |
| Mathematical and Scientific Notation Reconstruction | PD-05–PD-09 | Establish mathematical/scientific content, notation relationships, expression structure, inline integration, and display-equation layout. |
| Table Reconstruction | PD-10–PD-12 | Establish table-region candidates and boundaries, row/column/cell topology, and source-backed cell content. |

## Problem Definitions

### PD-00 — Page-Level Source Information and Observation Context

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-00 |
| Problem name | Page-Level Source Information and Observation Context |
| Problem statement | Establish and preserve the source identity, page identity, page-level properties, geometry, coordinate systems, transformations, and observation context required to interpret and reconstruct content on a PDF page. Determine whether the captured page information is sufficient, internally consistent, reproducible, and traceable to the original PDF. |
| Scope | Document/source identity and capture provenance needed to identify observations; page identity and labels; page boxes and dimensions; rotation and coordinate transformations; coordinate-space definitions; page-level state and resources that affect interpretation; page-associated observations and capture errors; rendering context needed to compare source content with visible page appearance; completeness and consistency of the page observation envelope. |
| Out of scope | Reconstructing text reading order, semantic content, mathematical structures, tables, figures, or page layout from page content; those are addressed by PD-01 onward. PD-00 establishes the page context in which those observations are interpreted. |
| Dependencies | Original PDF and PyMuPDF source observations. Relationships to PD-01 through PD-22 are foundational. |
| Status | Not investigated |

#### Problem definition

Establish and preserve the source identity, page identity, page-level properties, geometry, coordinate systems, transformations, and observation context required to interpret and reconstruct content on a PDF page.

Determine whether the captured page information is sufficient, internally consistent, reproducible, and traceable to the original PDF.

### PD-01 — Character Extraction and Identity

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-01 |
| Problem name | Character Extraction and Identity |
| Problem statement | Establish the characters represented in the PDF, including Unicode values, glyph information where available, character boundaries, and any discrepancies between extracted characters and their visual representation. |
| Scope | Character identity, Unicode values, glyph information where available, character boundaries, and discrepancies between extracted and visually represented characters. |
| Out of scope | Semantic interpretation of character sequences or relationships not established by character extraction evidence. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Establish the characters represented in the PDF, including Unicode values, glyph information where available, character boundaries, and any discrepancies between extracted characters and their visual representation.

### PD-02 — Text Ordering and Reading Sequence

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-02 |
| Problem name | Text Ordering and Reading Sequence |
| Group | Text Reconstruction (PD-02–PD-04) |
| Problem statement | Determine the actual ordering of characters, spans, lines, and text blocks. Establish when native extraction order corresponds to human reading order and identify cases where it does not. |
| Scope | Ordering of characters, spans, lines, and text blocks; comparison of native extraction order with human reading order. |
| Out of scope | Assuming native extraction order always corresponds to human reading order. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Determine the actual ordering of characters, spans, lines, and text blocks. Establish when native extraction order corresponds to human reading order and identify cases where it does not.

### PD-03 — Text Grouping and Continuity

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-03 |
| Problem name | Text Grouping and Continuity |
| Group | Text Reconstruction (PD-02–PD-04) |
| Problem statement | Determine how individual characters and spans form words, sentences, paragraphs, and other continuous text regions without introducing unsupported spaces, boundaries, or relationships. |
| Scope | Grouping characters and spans into words, sentences, paragraphs, and other continuous text regions. |
| Out of scope | Introducing unsupported spaces, boundaries, or relationships. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Determine how individual characters and spans form words, sentences, paragraphs, and other continuous text regions without introducing unsupported spaces, boundaries, or relationships.

### PD-04 — Text Geometry and Baseline Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-04 |
| Problem name | Text Geometry and Baseline Reconstruction |
| Group | Text Reconstruction (PD-02–PD-04) |
| Problem statement | Establish the spatial relationships between characters, including bounding boxes, origins, baselines, line alignment, vertical displacement, and relative positioning. |
| Scope | Character geometry, bounding boxes, origins, baselines, line alignment, vertical displacement, and relative positioning. |
| Out of scope | Semantic conclusions based solely on geometric position. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Establish the spatial relationships between characters, including bounding boxes, origins, baselines, line alignment, vertical displacement, and relative positioning.

### PD-05 — Mathematical and Scientific Content Recognition

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-05 |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Problem name | Mathematical and Scientific Content Recognition |
| Problem statement | Determine how mathematical and scientific notation—including mathematical expressions, physics equations, chemical formulae and chemical reactions—can be distinguished from ordinary prose using available source evidence, while preserving the relationship between notation regions and surrounding text. |
| Scope | Evidence-based identification and boundary determination for configured mathematical/scientific notation families, including mathematical expressions, quantities and units, physics equations, chemical formulae and chemical reactions; preservation of their source components and relationship to surrounding text. |
| Out of scope | Natural-language interpretation, scientific meaning, reaction mechanisms, physical/chemical validity, or mathematical correctness not established by explicit configured notation rules and source evidence. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Determine how mathematical and scientific notation—including mathematical expressions, physics equations, chemical formulae and chemical reactions—can be distinguished from ordinary prose using available source evidence, while preserving the relationship between notation regions and surrounding text.

### PD-06 — Subscript and Superscript Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-06 |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Problem name | Subscript and Superscript Reconstruction |
| Problem statement | Determine whether character position, baseline displacement, font size, font properties, and surrounding characters provide sufficient evidence to establish subscript and superscript relationships. |
| Scope | Use of character position, baseline displacement, font size, font properties, and surrounding characters to establish subscript and superscript relationships. |
| Out of scope | Treating positional or typographic indicators as conclusive where they do not establish the relationship. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Determine whether character position, baseline displacement, font size, font properties, and surrounding characters provide sufficient evidence to establish subscript and superscript relationships.

### PD-07 — Mathematical Expression Structure

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-07 |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Problem name | Mathematical Expression Structure |
| Problem statement | Investigate the reconstruction of mathematical structures, including fractions, radicals, exponents, indices, summations, integrals, matrices, operators, delimiters, and multi-line expressions. Establish which structures can be reconstructed from character and geometric observations, and which require additional evidence. |
| Scope | Reconstruction of the listed mathematical structures from character and geometric observations, and identification of structures requiring additional evidence. |
| Out of scope | Claiming structures that cannot be established from the available character and geometric observations. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Investigate the reconstruction of mathematical structures, including fractions, radicals, exponents, indices, summations, integrals, matrices, operators, delimiters, and multi-line expressions.

Establish which structures can be reconstructed from character and geometric observations, and which require additional evidence.

### PD-08 — Inline Mathematics and Prose Interleaving

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-08 |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Problem name | Inline Mathematics and Prose Interleaving |
| Problem statement | Reconstruct sentences containing mathematical expressions while preserving prose order, mathematical structure, character relationships, and the position of expressions within the sentence. |
| Scope | Sentences containing inline mathematical expressions, preserving prose order, mathematical structure, character relationships, and expression position. |
| Out of scope | Separating or flattening inline mathematics in a way that loses its relationship to surrounding prose. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Reconstruct sentences containing mathematical expressions while preserving prose order, mathematical structure, character relationships, and the position of expressions within the sentence.

### PD-09 — Display Mathematics and Equation Layout

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-09 |
| Group | Mathematical and Scientific Notation Reconstruction (PD-05–PD-09) |
| Problem name | Display Mathematics and Equation Layout |
| Problem statement | Reconstruct equations presented separately from prose, including multi-line equations, alignment, continuation, grouping, and relationships between equation components. |
| Scope | Display equations, including multi-line layout, alignment, continuation, grouping, and component relationships. |
| Out of scope | Treating display equations as ordinary prose or losing their layout relationships. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Reconstruct equations presented separately from prose, including multi-line equations, alignment, continuation, grouping, and relationships between equation components.

### PD-10 — Table Detection and Boundary Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-10 |
| Problem name | Table Detection and Boundary Reconstruction |
| Problem statement | Determine whether a page region represents a table and establish its boundaries, position, extent, and relationship to surrounding content. Investigate both tables with visible ruling lines and tables whose structure is indicated primarily through text alignment and spacing. |
| Scope | Detection and boundary reconstruction for ruled tables and tables indicated primarily through text alignment and spacing; position, extent, and relationship to surrounding content. |
| Out of scope | Assuming ruling lines are required for a table or inferring table structure without sufficient evidence. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Determine whether a page region represents a table and establish its boundaries, position, extent, and relationship to surrounding content.

Investigate both tables with visible ruling lines and tables whose structure is indicated primarily through text alignment and spacing.

### PD-11 — Table Topology Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-11 |
| Problem name | Table Topology Reconstruction |
| Problem statement | Determine the table's structural organization: - Rows and columns.
- Cell boundaries and cell geometry.
- Row and column spans.
- Merged cells.
- Header rows and columns.
- Nested or irregular structures.
- Missing, empty, or visually implied cells. The reconstruction must preserve the actual table topology rather than infer a regular grid where one does not exist. |
| Scope | Rows, columns, cell geometry and boundaries, spans, merged cells, headers, nested or irregular structures, and missing, empty, or visually implied cells. |
| Out of scope | Imposing a regular grid where the source does not establish one. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Determine the table's structural organization:

- Rows and columns.
- Cell boundaries and cell geometry.
- Row and column spans.
- Merged cells.
- Header rows and columns.
- Nested or irregular structures.
- Missing, empty, or visually implied cells.

The reconstruction must preserve the actual table topology rather than infer a regular grid where one does not exist.

### PD-12 — Table Cell Content Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-12 |
| Problem name | Table Cell Content Reconstruction |
| Problem statement | Reconstruct the content of individual cells, including prose, mathematical expressions, symbols, lists, and other embedded structures. Preserve the relationship between each cell and its content, including reading order and internal layout. |
| Scope | Cell content including prose, mathematics, symbols, lists, and embedded structures, with cell ownership, reading order, and internal layout. |
| Out of scope | Reconstructing table topology itself except where needed to identify cell ownership; topology is addressed by PD-11. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Reconstruct the content of individual cells, including prose, mathematical expressions, symbols, lists, and other embedded structures.

Preserve the relationship between each cell and its content, including reading order and internal layout.

### PD-13 — Image and Figure Region Identification

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-13 |
| Problem name | Image and Figure Region Identification |
| Problem statement | Identify image and figure regions and establish their page locations, bounding boxes, dimensions, and relationships to the surrounding page content. Distinguish embedded raster images from vector drawings and other graphical content. |
| Scope | Identification and geometry of image and figure regions; distinction between embedded raster images, vector drawings, and other graphical content. |
| Out of scope | Reconstructing the internal semantic composition of figures; addressed separately by PD-15 and PD-17. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Identify image and figure regions and establish their page locations, bounding boxes, dimensions, and relationships to the surrounding page content.

Distinguish embedded raster images from vector drawings and other graphical content.

### PD-14 — Image Content and Source Representation

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-14 |
| Problem name | Image Content and Source Representation |
| Problem statement | Establish what image information PyMuPDF actually exposes, including image references, dimensions, placement, masks, transformations, and available image metadata. Determine what additional source access or visual examination is required when image payloads or their visual content are not available in the captured observations. |
| Scope | PyMuPDF-exposed image references, dimensions, placement, masks, transformations, metadata, and identification of additional access or visual examination needs. |
| Out of scope | Claiming visual image content from metadata or references when the image payload or visual evidence is unavailable. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Establish what image information PyMuPDF actually exposes, including image references, dimensions, placement, masks, transformations, and available image metadata.

Determine what additional source access or visual examination is required when image payloads or their visual content are not available in the captured observations.

### PD-15 — Figure Composition and Internal Structure

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-15 |
| Problem name | Figure Composition and Internal Structure |
| Problem statement | Investigate figures containing multiple components, such as diagrams, labels, arrows, shapes, embedded text, subfigures, and annotations. Determine how their individual components and spatial relationships can be reconstructed without assuming that a figure is a single indivisible image. |
| Scope | Multi-component figure composition and spatial relationships among diagrams, labels, arrows, shapes, embedded text, subfigures, and annotations. |
| Out of scope | Treating every figure as a single indivisible image or asserting component semantics without evidence. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Investigate figures containing multiple components, such as diagrams, labels, arrows, shapes, embedded text, subfigures, and annotations.

Determine how their individual components and spatial relationships can be reconstructed without assuming that a figure is a single indivisible image.

### PD-16 — Captions, Labels, and Figure Relationships

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-16 |
| Problem name | Captions, Labels, and Figure Relationships |
| Problem statement | Establish relationships between figures, captions, labels, references in surrounding prose, and other page elements. Determine when proximity, alignment, numbering, or textual references provide sufficient evidence to associate these elements. |
| Scope | Evidence-based association of figures with captions, labels, surrounding prose references, and other page elements. |
| Out of scope | Associating elements solely by proximity where the evidence is insufficient. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Establish relationships between figures, captions, labels, references in surrounding prose, and other page elements.

Determine when proximity, alignment, numbering, or textual references provide sufficient evidence to associate these elements.

### PD-17 — Vector Graphics and Drawing Reconstruction

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-17 |
| Problem name | Vector Graphics and Drawing Reconstruction |
| Problem statement | Investigate the use of drawing observations to reconstruct lines, curves, rectangles, paths, borders, connectors, and other graphical structures. Determine how these observations contribute to tables, diagrams, mathematical notation, and general page layout. |
| Scope | Reconstruction of vector drawing primitives and their contribution to tables, diagrams, mathematical notation, and page layout. |
| Out of scope | Assuming a drawing primitive's semantic purpose without supporting contextual evidence. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Investigate the use of drawing observations to reconstruct lines, curves, rectangles, paths, borders, connectors, and other graphical structures.

Determine how these observations contribute to tables, diagrams, mathematical notation, and general page layout.

### PD-18 — Page Layout and Spatial Organization

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-18 |
| Problem name | Page Layout and Spatial Organization |
| Problem statement | Reconstruct the spatial organization of a page, including regions, columns, margins, headers, footers, sidebars, and content alignment. Establish how page geometry and text/graphic positioning contribute to reading order and content grouping. |
| Scope | Page regions, columns, margins, headers, footers, sidebars, content alignment, and spatial contribution to reading order and grouping. |
| Out of scope | Cross-page continuity or semantic relationships beyond page-level spatial organization; addressed by PD-19 where applicable. |
| Dependencies | To be identified during investigation. |
| Status | Not investigated |

#### Problem definition

Reconstruct the spatial organization of a page, including regions, columns, margins, headers, footers, sidebars, and content alignment.

Establish how page geometry and text/graphic positioning contribute to reading order and content grouping.

### PD-19 — Cross-Region and Cross-Page Relationships

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-19 |
| Problem name | Cross-Region and Cross-Page Relationships |
| Problem statement | Determine relationships between content distributed across regions or pages, including continued paragraphs, tables, figures, equations, headings, and references. Establish when continuity is supported by source evidence and when it remains uncertain. |
| Scope | Relationships and continuity across page regions and pages for paragraphs, tables, figures, equations, headings, and references. |
| Out of scope | Assuming continuity solely from adjacency or position without source evidence. |
| Dependencies | To be identified during investigation. |
| Status | Solution design complete; source-case qualification and student-navigation behavioral validation remain open |

#### Problem definition

Determine relationships between content distributed across regions or pages, including continued paragraphs, tables, figures, equations, headings, and references.

Establish when continuity is supported by source evidence and when it remains uncertain.

### PD-20 — Structural Ambiguity and Confidence

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-20 |
| Problem name | Structural Ambiguity and Confidence |
| Problem statement | Identify cases where the available observations support multiple plausible interpretations. Distinguish directly observed facts, reliably reconstructed relationships, tentative interpretations, and unresolved relationships. Do not convert uncertainty into invented structure. |
| Scope | Classification and preservation of directly observed facts, reliably reconstructed relationships, tentative interpretations, and unresolved relationships. |
| Out of scope | Converting uncertainty into asserted or invented structure. |
| Dependencies | To be identified during investigation. |
| Status | Solution design complete; empirical calibration and source-case qualification remain open |

#### Problem definition

Identify cases where the available observations support multiple plausible interpretations.

Distinguish directly observed facts, reliably reconstructed relationships, tentative interpretations, and unresolved relationships. Do not convert uncertainty into invented structure.

### PD-21 — Source Fidelity and Provenance

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-21 |
| Problem name | Source Fidelity and Provenance |
| Problem statement | Ensure every reconstructed element and relationship can be traced back to its original source observations and page location. Preserve original character information, geometry, ordering, and source addresses even when the reconstructed representation groups or organizes the content differently. |
| Scope | Traceability of reconstructed elements and relationships to source observations and page locations, preserving original character information, geometry, ordering, and source addresses. |
| Out of scope | Losing or replacing original source evidence when constructing grouped representations. |
| Dependencies | To be identified during investigation. |
| Status | Solution design complete; source-corpus qualification and empirical validation remain open |

#### Problem definition

Ensure every reconstructed element and relationship can be traced back to its original source observations and page location.

Preserve original character information, geometry, ordering, and source addresses even when the reconstructed representation groups or organizes the content differently.

### PD-22 — Completeness and Information Loss

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-22 |
| Problem name | Completeness and Information Loss |
| Problem statement | Determine whether the reconstructed representation preserves all relevant source information and identify information that cannot be represented, recovered, or established from the available observations. Make information loss and unsupported reconstruction explicit. |
| Scope | Assessment of preserved source information and explicit identification of information that cannot be represented, recovered, or established. |
| Out of scope | Concealing information loss or presenting unsupported reconstruction as complete. |
| Dependencies | To be identified during investigation. |
| Status | Solution design complete; real-PDF behavioral qualification remains open |

#### Problem definition

Determine whether the reconstructed representation preserves all relevant source information and identify information that cannot be represented, recovered, or established from the available observations.

Make information loss and unsupported reconstruction explicit.

### PD-23 — Font Resource and Glyph Characterization

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-23 |
| Problem name | Font Resource and Glyph Characterization |
| Problem statement | Establish what font information and glyph-related evidence the PDF and PyMuPDF expose, how font resources are identified and used, and what can reliably be determined about font programs, character mappings, glyphs, metrics, and rendering characteristics. Determine the completeness and limitations of this evidence for downstream document reconstruction. |
| Scope | Font resource identification and identity, including resource references and subset identity; font types and font program characteristics; embedded font programs and their availability; encodings, CMaps, character codes, CIDs and Unicode mappings; glyph IDs, glyph names and font-specific character maps; font and glyph metrics and typographic properties; Type 3 fonts and glyphs defined through graphics operations; font resource reuse and relationships between document, page and text observations; differences between font evidence, extracted character values and rendered appearance; missing, incomplete, conflicting or unavailable font information. |
| Out of scope | Reconstructing character identity or semantic meaning solely from font metadata; reconstructing text geometry, mathematical structures, figures or page layout; treating font names, glyph IDs or typographic conventions as conclusive semantic evidence. Those responsibilities remain with the relevant reconstruction problems, which consume PD-23 evidence. |
| Dependencies | PD-00 for source, document and page context; original PDF font dictionaries, resources, encodings, CMaps, font programs and PyMuPDF observations where available. PD-01 and other content reconstruction problems consume PD-23 evidence. |
| Status | Solution design complete; PyMuPDF/source-case qualification and student-presentation validation remain open |

#### Problem definition

Establish what font information and glyph-related evidence the PDF and PyMuPDF expose, how font resources are identified and used, and what can reliably be determined about font programs, character mappings, glyphs, metrics, and rendering characteristics.

Determine the completeness and limitations of this evidence for downstream document reconstruction.

## Investigation Boundary

For every problem definition:

1. Identify the relevant PyMuPDF observations.
2. Establish what those observations directly demonstrate.
3. Determine what can be reliably reconstructed from them.
4. Identify alternative interpretations and unresolved cases.
5. Determine what additional evidence, if any, is required.
6. Develop and validate an algorithm only after the evidence and problem boundaries are understood.

**The objective is not to make the parser produce a plausible document. It is to establish how faithfully a parser can reconstruct the source document from the evidence actually available.**


### PD-24 — Student-Facing Presentation Fidelity and Safe Degradation

#### 1. Problem identification and scope

| Field | Purpose / Value |
|---|---|
| Problem ID | PD-24 |
| Problem name | Student-Facing Presentation Fidelity and Safe Degradation |
| Problem statement | Determine how reconstructed PDF content is presented to a student without changing, obscuring, or silently omitting the material supplied by the student. Establish how structured reading, source-page viewing, source navigation, responsive presentation, and explicit fallback work together when reconstruction is incomplete or uncertain. |
| Scope | Student-facing presentation of reconstructed source material; relationship between structured reading and original page appearance; source-page and region navigation; preservation of supported content, order, layout relationships, tables, equations, figures and captions; responsive reflow that does not change source facts; explicit presentation of incomplete or unsupported regions; separation of source-derived content from future generated learning aids. |
| Out of scope | PDF extraction algorithms and confidence calibration (PD-00–PD-23); generating or authoring pedagogical content; changing or correcting the student's source material; a general-purpose document authoring, collaboration, or annotation system; pixel-identical rendering across devices. |
| Dependencies | PD-00–PD-23 for source observations and reconstructed content; Canonical Document Contract v1 for canonical structure and source evidence; student-facing product requirements for concrete interaction and accessibility acceptance criteria. |
| Status | Solution design complete; student-interface implementation and representative-PDF behavioral qualification remain open |

#### Problem definition

Determine how reconstructed PDF content is presented to a student without changing, obscuring, or silently omitting the material supplied by the student.

Establish how structured reading, source-page viewing, source navigation, responsive presentation, and explicit fallback work together when reconstruction is incomplete or uncertain.

The supplied document remains authoritative. Structured reading is a presentation of reconstructed source content, not a replacement source. When a region cannot be presented reliably in structured form, the student must still be able to study it in the original page view. Future summaries, explanations, flashcards, questions, or other learning aids must remain distinct from source-derived material and must not be inserted into or represented as original document content.

**Solution design:** [SD-24 — Student-Facing, Source-Faithful Document Presentation](solutions/SD-24-student-facing-source-faithful-presentation-20261207.md).
