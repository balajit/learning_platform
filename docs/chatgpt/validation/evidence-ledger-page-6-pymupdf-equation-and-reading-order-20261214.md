# Page 6 — qualified PyMuPDF equation and reading-order evidence ledger

**Artifact type:** Evidence ledger (source observations and qualified relationships)  
**Source PDF:** `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`  
**Source page:** 6  
**Branch:** `feat/dev_canonical_model_impl_p4`  
**Exploration artifact:** [AP_Physics_1_Review2.full.pymupdf-document.pages-6.json](../../../artifacts/pymupdf-document-exploration-v1/AP_Physics_1_Review2.full.pymupdf-document.pages-6.json)  
**Rendered page:** [page-0006.png](../../../artifacts/pymupdf-document-exploration-v1/AP_Physics_1_Review2.pages/page-0006.png)

Coordinates are PyMuPDF page coordinates in points, with origin at the top-left. Block numbers refer to `dict.blocks[].number` and corresponding text-block identities. The ledger records observations and justified groupings; it is not a specification for a generalized reconstruction engine.

## 1. Scope and method

This page contains two definition-style fraction expressions, four kinematic equations, explanatory bullets, a Free Fall section, and an embedded graphical table/image. The evidence considered here includes:

- Rendered page image.
- PyMuPDF text blocks and dictionary blocks/spans.
- Span text, font, size, and bounding boxes.
- Drawing observations for fraction bars.
- Sorted and unsorted block/word outputs.
- Text trace, bounding-box log, image occurrence, and table-finder results.

Confidence labels qualify the stated relationship, not the general reliability of PyMuPDF.

| Classification | Meaning |
|---|---|
| Reliable | Independent visual, geometric, and/or textual evidence converges on the relationship. |
| Probable | Evidence favors the relationship, but a plausible competing interpretation remains. |
| Ambiguous | Available observations do not establish the relationship. |
| Not established | The current extraction does not expose the claimed structure. |

## 2. Fraction expressions

### F1 — Average velocity

`v = Δx / Δt` (rendered as a vertical fraction)

| Role | Observation | Bounding box `(x0,y0,x1,y1)` |
|---|---|---|
| Label and equation prefix `Average Velocity … v =` | Block 3 | `(72.02,118.88,325.64,139.61)` |
| Numerator `Δx` | Block 4 | `(328.94,123.11,338.83,131.51)` |
| Denominator `Δt` | Block 5 | `(329.66,127.61,341.73,144.47)` |
| Fraction bar | Drawing `seqno=75` | `(328.94,132.77,339.02,133.49)` |

**Grouping: reliable.** The label/prefix, vertically separated numerator and denominator, and horizontal bar align geometrically and match the rendered fraction. Block 5's bounding box includes trailing whitespace; that whitespace is not part of the denominator.

### F2 — Acceleration

`a = Δv / Δt` (rendered as a vertical fraction)

| Role | Observation | Bounding box |
|---|---|---|
| Label and equation prefix `Acceleration … a =` | Block 7 | `(72.02,148.79,325.88,163.85)` |
| Numerator `Δv` | Block 8 | `(329.18,147.35,339.26,155.75)` |
| Denominator `Δt` | Block 9 | `(329.90,151.85,342.21,168.71)` |
| Fraction bar | Drawing `seqno=92` | `(329.18,157.01,339.26,157.73)` |

**Grouping: reliable.** The same independent geometric and visual evidence exists as for F1. The superscript `2` in the unit “meters/second2” belongs to the label, not the equation.

## 3. Four kinematic equations

The equations appear as nested bullets in two columns. Their visual grouping is clear, but provider block boundaries fragment some expressions.

### K1 — First equation

`v_f = v_i + at`

- Nested marker `o`: Block 11, line 0, x≈108.05.
- Base variables and operators: Block 11, line 0.
- Subscripts `f` and `i` are separate smaller Cambria Math spans in that line.

**Grouping: reliable.** The complete expression is on one line of Block 11. Span segmentation is typographic, not semantic.

### K2 — Second equation

`v_f² = v_i² + 2aΔx`

| Role | Observation | Evidence |
|---|---|---|
| Nested marker `o` and base `v_f` | Block 11, line 1 | x≈108.05 |
| Superscript `2`, then `= v_i` | Block 12 | `(133.25,243.37,164.71,259.45)` |
| Superscript `2` and `+ 2aΔx` | Block 13 | `(161.59,243.61,213.05,257.71)` |

**Grouping: reliable.** One equation spans three block identities. The second nested marker on Block 11, line 1 establishes a new list item. The smaller superscript spans sit above their corresponding base variables.

### K3 — Third equation

`Δx = v_i t + ½at²`

| Role | Observation | Evidence |
|---|---|---|
| Nested marker `o` and prefix `Δx = v_i t +` | Block 14 | x≈369.26 |
| Fraction numerator `1` | Block 15 | `(447.29,227.77,452.31,236.17)` |
| Fraction denominator `2`, followed by `at²` | Block 16 | `(447.29,230.41,474.98,249.13)` |
| Fraction bar | Drawing `seqno=138` | `(447.29,237.43,452.35,238.15)` |

**Grouping: reliable.** Numerator and denominator share x alignment; the bar lies between them. `at²` continues the same right-hand term. The exponent `2` is a smaller span in Block 16.

### K4 — Fourth equation

`Δx = ½(v_i + v_f)t`

| Role | Observation | Evidence |
|---|---|---|
| Nested marker `o` and prefix `Δx =` | Block 17 | x≈369.26 |
| Fraction numerator `1` | Block 18 | `(417.05,248.41,422.07,256.81)` |
| Fraction denominator `2` and `(v_i+v_f)t` | Block 19, line 0 | Begins x≈417.05 |
| Fraction bar | Drawing `seqno=150` | `(417.05,258.07,422.09,258.79)` |

**Grouping: reliable.** Block 19 is mixed-content: line 0 completes K4, line 1 starts the new main bullet “Free Fall”, and line 2 starts its nested explanatory bullet. The overall block is not one semantic object.

## 4. Equation-to-list and explanatory-text relationships

| Content | Relationship | Confidence | Evidence |
|---|---|---|---|
| F1 | Child of main bullet “Average Velocity (meters/second)” | Reliable | Block 3 contains bullet and `v =`; Blocks 4–5 and drawing 75 complete it |
| F2 | Child of main bullet “Acceleration (meters/second2)” | Reliable | Block 7 contains bullet and `a =`; Blocks 8–9 and drawing 92 complete it |
| K1 | First nested equation under explanatory bullet about defining given information and units | Reliable | Block 10 line 2 says “these equations”; K1 marker at x≈108 |
| K2 | Second nested equation under the same explanatory bullet | Reliable | Second marker in Block 11 line 1; continuation in Blocks 12–13 |
| K3 | Third nested equation under the same explanatory bullet | Reliable | Marker and prefix in Block 14 |
| K4 | Fourth nested equation under the same explanatory bullet | Reliable | Marker and prefix in Block 17; continuation in Block 19 |
| Free Fall | New main bullet, not part of K4 | Reliable | Block 19 line 1 has main-bullet marker at x≈72 |
| “When an object has only gravity…” | Nested explanatory bullet under Free Fall | Reliable | Block 19 line 2 has nested marker at x≈108 |
| Remaining Free Fall statements | Nested bullets under Free Fall | Reliable | Blocks 20–21 continue at x≈108 |
| Velocity/acceleration speeding-up statement | New main bullet, separate from Free Fall | Reliable | Block 21 line 1 has main-bullet marker at x≈72 |

### Explanatory parent

Block 10 contains two main bullets:

1. “Problems in Algebra based physics will have constant acceleration, or should be broken into a series of constant acceleration parts.”
2. “The important thing about these equations is defining your given information correctly, and units help quite a bit in this regard.”

The four equations are associated with the **second** bullet. “These equations” is the strongest textual cue; nested indentation and proximity reinforce it. The first bullet is related context, not the direct parent.

### Mixed-content boundary in Block 21

Block 21 starts with continuation text for the final Free Fall nested bullet (“way up will be the speed…”). It then begins a new main bullet about velocity and acceleration. Treating Block 21 as one paragraph or list item would merge different hierarchy levels.

## 5. PyMuPDF output comparison

| Output | Count | Interpretation |
|---|---:|---|
| `get_text("blocks")` / `text_blocks_unsorted` | 23 | Text-oriented blocks in extraction order |
| `text_blocks_sorted` | 23 | Same observations reordered spatially |
| `dict.blocks` | 24 | Includes the additional image block |
| `words_unsorted` | 235 | Word-level observations |
| `words_sorted` | 235 | Spatially reordered words |
| `text_trace` | 202 | Lower-level text drawing observations |
| `bbox_log` | 212 | Text and path drawing operations |
| `drawings_basic` | 9 | Includes the fraction bars |
| `images_occurrences` | 1 | Embedded graph/table image |

### Sorting does not reconstruct reading order

`text_blocks_sorted` places fragments before their equation prefixes:

- K3 numerator (Block 15) precedes prefix (Block 14).
- K2 trailing fragment (Block 13) precedes the block containing the start (Block 11).
- K4 numerator (Block 18) precedes prefix (Block 17).

Spatial sorting is therefore not semantic grouping or mathematical reading order. `text_blocks_unsorted` retains a useful extraction sequence but does not establish semantic relationships either.

`dict.blocks` has 24 entries because it includes the image block; the text-oriented block output has 23. The image is not a set of ordinary text cells.

### Embedded graph/table image

- Image block number: 23.
- Image xref: 54.
- Bounding box: `(74.25,415.55,542.19,712.25)`.
- Dimensions: `694 × 440`.
- Table finder: zero tables.

**Interpretation:** the graph/table is present as one embedded image. The current evidence does not establish cell-level structure. Preserve it as an image region; do not invent table cells.

## 6. Confidence and unresolved points

| Relationship | Confidence | Reason |
|---|---|---|
| F1 components form one velocity fraction | Reliable | Geometry, bar drawing, label, visual agreement |
| F2 components form one acceleration fraction | Reliable | Same independent evidence |
| K1 is one equation in Block 11 line 0 | Reliable | Complete expression and marker |
| K2 spans Blocks 11–13 | Reliable | Marker, baseline, superscripts, continuation align |
| K3 spans Blocks 14–16 plus drawing 138 | Reliable | Prefix, fraction components, bar, exponent align |
| K4 spans Blocks 17–19 plus drawing 150 | Reliable | Prefix, fraction components, visual alignment |
| Four equations belong to the “these equations” bullet | Reliable | Explicit textual reference and nested indentation |
| Free Fall starts a new main bullet inside Block 19 | Reliable | New main-bullet marker and indentation |
| Free Fall explanation continues into Block 21 | Reliable | Continuation text and nested indentation |
| Final velocity/acceleration statement is a separate main bullet | Reliable | New main-bullet marker in Block 21 |
| Embedded graph/table has extractable cell structure | Not established | Image occurrence exists; table finder found no table |

The four equation reconstructions do not need to be classified as ambiguous: their component relationships are supported by geometry and the rendered page. The semantic parent is also well supported: the second explanatory bullet explicitly refers to “these equations.” The preceding constant-acceleration bullet is contextual, not the direct parent.

## 7. Reconstruction requirements implied by this evidence

1. Preserve provider observation IDs and original bounding boxes.
2. Permit one semantic equation to reference multiple text blocks and drawing observations.
3. Represent fraction numerator, denominator, and bar as distinct structural roles.
4. Represent subscript and superscript relationships independently of block boundaries.
5. Model list hierarchy and semantic parentage separately from reading order.
6. Allow a provider block to contain multiple semantic objects or list items.
7. Do not treat spatially sorted blocks as a semantic reading sequence.
8. Preserve the embedded table as an image region unless another extraction stage establishes its internal structure.
9. Keep confidence and unresolved relationships explicit rather than forcing a grouping.

## 8. Scope and next validation

This ledger qualifies the two fractions, four kinematic equations, their list markers, explanatory parent, and relevant provider-output differences on page 6. It does not claim that a general-purpose reconstruction algorithm has been designed or validated.

The next validation should apply the smallest mechanism derived from these cases to pages 7–9 and record both successful reconstructions and cases where the evidence is insufficient. No implementation change is authorized or implied by this evidence ledger.
