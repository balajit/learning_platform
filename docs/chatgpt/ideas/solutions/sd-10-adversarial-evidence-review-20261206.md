# SD-10 — Adversarial Evidence Review

> **Review date:** 2026-12-06  
> **Branch:** `chore/canonical-document-docs-baseline`  
> **Scope:** PyMuPDF-native table discovery and source-supported boundaries across the seven selected PDF fixtures.  
> **Disposition:** Evidence review complete at the structured-observation level; SD-10 solution rules completed and amended. Source-specific visual adjudication and production implementation qualification remain separate. Production implementation remains unauthorized.

## 1. Executive assessment

The v2 exploration demonstrates that PyMuPDF 1.28.2 `Page.find_tables()` is useful as a candidate generator, but its default result is not a reliable inventory of the tables on these pages. It produces both false positives and false negatives, and alternate strategies can merge distinct tables or create page-wide pseudo-tables.

The provisional source inventory is:

- **Eight conventional tables:** four on `a2_p09.pdf`, three on `a2_p19.pdf`, and one on `t_quantities.pdf`.
- **One structured table-like chart:** the periodic-table chart on `t_periodic.pdf`. It is one logical chart represented by two spatially separated grid components.
- **No semantic tables:** `e_equations.pdf`, `bigler_p314.pdf`, and `chem_p12.pdf`. These pages nevertheless produce table candidates under some configurations.

The default `find_tables()` attempt:
- finds all four tables on `a2_p09.pdf`;
- finds only Table LL on `a2_p19.pdf`, missing Tables JJ and KK;
- finds two grid components of the periodic-table chart;
- finds no candidate for Table C on `t_quantities.pdf`;
- returns false-positive 1×2 candidates for the framed `Big Ideas / Details` page panels on `e_equations.pdf` and `bigler_p314.pdf`.

The strongest counterexample to treating default results as a completeness census is Table C: the source page contains a ruled, five-column table, yet the default attempt returns zero candidates. A targeted mixed strategy (`vertical_strategy="text", horizontal_strategy="lines"`) returns a 42×5 candidate.

The strongest counterexample to treating a successful alternate attempt as proof is the `text` strategy: it returns one large candidate on every page, including prose, equations, figures, and page furniture. Other mixed strategies merge adjacent tables or combine unrelated table regions.

**Conclusion:** SD-10's central direction is sound—use native PyMuPDF capabilities first and preserve every attempt—but its evidence-adjudication and boundary-support rules need to be made operational. A candidate bbox alone cannot establish semantic table membership or a source-supported outer boundary.

## 2. Evidence examined and limitations

### 2.1 Repository artifacts

The review used the following committed material on the named branch:

- `docs/chatgpt/ideas/solutions/sd-01` through `sd-09` for the preceding design constraints.
- `docs/chatgpt/ideas/solutions/sd-10-table-detection-and-boundary-reconstruction.md`.
- `docs/chatgpt/testdata/README.md` and `source_descriptions.en.md`.
- Seven `docs/chatgpt/testdata/*.pdf.pymupdf` source-observation bundles.
- Seven `artifacts/pymupdf-table-exploration-v2/*.pymupdf-tables.json` exploration results.

The source PDF SHA-256 values recorded in the observation bundles are:

| PDF | Source SHA-256 |
|---|---|
| `e_equations.pdf` | `780f457a53fc6fad960002f33cd1cf4742cbfa6ec8ffdbdfcdaaf86ad84409a7` |
| `a2_p09.pdf` | `2cf64007efb498af9ffb6d99022a352ff8c0edd9b435d079bbd8d45f95d54a11` |
| `a2_p19.pdf` | `c4f232dd0c780a468e431a67594547e3408ef1cc5e8147158d605a6d791dcea4` |
| `bigler_p314.pdf` | `7ecf2699a73d859799af1feb4e1cfbe43bcfc18227a59d131726367f11f85e43` |
| `chem_p12.pdf` | `24700179f5a8697015399ca20d06fb38f97ee5395c89abdb64d4b52cf08da0d1` |
| `t_periodic.pdf` | `dfd48fcd06cf7488669cf64a7c7016834ceb11191e7190b7e9a8b607410b066d` |
| `t_quantities.pdf` | `e42e4a0d4dc8a13a471225c92d148725b666de2a6e81d6bfc6d7b127d56f8767` |

All observation bundles report PyMuPDF/MuPDF 1.28.2. The source bundles contain page geometry, text/RAWDICT observations, drawing observations, and image-placement metadata. The table-exploration artifacts also report PyMuPDF/MuPDF 1.28.2.

Each exploration JSON records 57 attempts: 49 succeeded and eight were skipped because required explicit inputs were not supplied. The attempts include default and alias strategies, vertical/horizontal strategy combinations, explicit-default tolerance probes, captured-path reuse, layout union, and refinement. The 49 successful calls are **not 49 independent confirmations**: several are aliases, use the same source observations, explicitly restate default tolerance values, or derive from another candidate.

### 2.2 Important qualification

The test-data README explicitly says the English descriptions are a first transcription baseline, not a fully adjudicated golden oracle, and that the original PDFs are authoritative when visual details are uncertain. The periodic-table description also has a material organization discrepancy noted below.

This review inspected the committed structured observation bundles and their source geometry. It did **not** render the seven original PDFs for direct visual inspection. Consequently, conclusions based on explicit drawing/text geometry are stronger than conclusions that require visual interpretation of an unruled edge, a chart's full visual grouping, or an image's semantic contents. Those unresolved cases remain identified rather than silently promoted to facts.

No production pipeline source was inspected or used to establish expected behavior. No tests were run. No production code or test files were changed.

## 3. Source inventory and per-document findings

### 3.1 `e_equations.pdf`

**Source inventory:** no semantic table identified. The page contains equations and explanatory prose inside a two-column `Big Ideas / Details` page-layout panel.

**Default candidate:** one candidate, 1 row × 2 columns, bbox approximately `(52.56, 70.08) – (524.86, 702.70)`. The first cell is empty; the second contains the Details content.

**Source boundary evidence:** the page panel has a top horizontal rule at approximately y=69.84–70.80, a vertical divider at x=139.10–140.06 from y≈70.92 to 701.98, and a bottom horizontal rule at y≈701.98–702.94. The heading identifies the two regions as Big Ideas and Details.

**Adjudication:** the candidate boundary closely matches a real framed page panel, but the panel has no repeated row structure or tabular data relationships. It is a **false positive for semantic table extraction**, not a fabricated geometric boundary. This distinction matters: a candidate can have a source-supported rectangle and still not be a table.

The `text` strategy returns a page-spanning 74×8 candidate. The `vertical_text_horizontal_lines` strategy returns a 4×8 candidate over the Details content. Neither establishes a table.

### 3.2 `a2_p09.pdf`

**Source inventory:** four genuine tables: Table M (Electricity & Magnetism Formulas & Equations), Table N (Resistor Color Code), Table O (Symbols Used in Electrical Circuit Diagrams), and Table P (Resistivities at 20°C).

**Default candidates:** four candidates, corresponding to the four source tables:

| Source table | Default bbox (x0, y0, x1, y1) | Native rows × columns |
|---|---|---:|
| Table M | (73.25, 61.58, 522.28, 321.98) | 3 × 3 |
| Table N | (73.25, 328.73, 208.68, 554.55) | 4 × 3 |
| Table O | (221.99, 328.73, 522.28, 576.30) | 3 × 4 |
| Table P | (83.00, 582.76, 522.28, 736.71) | 4 × 3 |

The table titles are above their principal content grids: Table M's title is around y=65–76; Tables N and O are titled around y=332–357; Table P is titled around y=587–598. Caption/title association must remain distinct from the data-grid boundary (PD-16).

**Source evidence:** drawing observations show repeated aligned rules and cell/grid segments for these tables. Table O also has 15 image placements fully inside its default candidate; Table M has 15 fully contained image placements and one additional placement overlapping its candidate. Those placements are material source content, not optional decoration.

**Strategy disagreement:**
- The default attempt finds all four tables separately.
- `vertical_lines_horizontal_text` returns three candidates and merges Tables N and O into one region.
- `vertical_text_horizontal_lines` returns one broad candidate spanning the four-table area.
- The `text` strategy returns a 75×11 page-wide candidate.
- Layout union returns the same four candidate regions as the default attempt.
- Refinement preserves the Table N outer bbox but changes its reported grid from 4×3 (8 cells) to 14×6 (40 cells). This is a topology change, not independent confirmation of the outer boundary; PD-11 owns its adjudication.

**Adjudication:** all four default candidates correspond to genuine source tables. The alternate merged candidates are over-merged and must not replace the separate default candidates. Image placements must be included in boundary/content-coverage checks, especially for Table O's circuit symbols.

### 3.3 `a2_p19.pdf`

**Source inventory:** three genuine tables: Table JJ (Some Exact and Approximate Conversions), Table KK (Greek Alphabet), and Table LL (Decimal Equivalents).

**Default candidate:** one candidate, Table LL, bbox approximately `(414.89, 395.10, 527.42, 782.60)`, 10×2. Tables JJ and KK are missed by the default attempt.

**Table JJ evidence and conflict:**
- Its heading is at approximately x=73.58–311.19, y=71.78–82.82.
- Repeated horizontal rule segments extend approximately x=69.4–400.3 at y=90.5, 195.1, 310.1, 494.7, 540.3, 602.7, 649.8, and 758.8.
- The final “Speed of light” content extends approximately x=80.8–353.1, y=766.4–781.2.
- The `vertical_text_horizontal_lines` attempt returns a left candidate bbox of approximately `(73.58, 90.62, 330.19, 782.60)`, 8×5. It does not cover the full observed horizontal-rule extent or the rightmost part of the final text.

The observations establish a table region and show that the alternate candidate is incomplete. They do not establish one closed rectangular outer boundary: the last content extends below the last listed horizontal rule, and the left candidate's right edge is inside the observed rule/text extents. The exact lower/right outer edge remains **insufficiently established** without visual adjudication.

**Table KK evidence and conflict:**
- The two-line heading occupies approximately x=420.19–497.48, y=65.04–89.54.
- The observed Greek-letter rows extend approximately x=435.67–507.93, y=93.95–393.90.
- No separate native candidate matches this upper-right table.
- The `vertical_text_horizontal_lines` attempt returns a right candidate bbox approximately `(421.75, 90.62, 501.90, 782.60)`, 9×3, which combines the Greek Alphabet region with Table LL below it.

The heading and vertical separation support two distinct source tables. The mixed candidate is over-merged. The precise outer edge of the unruled Table KK region remains a text/layout boundary rather than a fully closed source-drawn rectangle.

**Table LL:** the default candidate is consistent with the lower-right table. The alternate right-column candidate's extension from y≈90.62 through y≈782.60 is not a valid Table KK/LL boundary because it combines both tables.

**Other strategy behavior:** `text` returns a 97×9 page-wide candidate. `vertical_lines_horizontal_text` returns a 63×2 candidate confined to part of the lower-right region. Refinement changes Table LL from 10×2 (11 cells) to 23×3 (45 cells) without changing its outer bbox; that is a PD-11 topology question.

**Adjudication:** Table JJ and Table KK are genuine missed tables; the mixed-strategy left candidate is partial and the right candidate is over-merged. Table LL is a genuine default true positive.

### 3.4 `bigler_p314.pdf`

**Source inventory:** no semantic table identified. The page is a Newton's Second Law lesson page with equations, sample problems, and a two-column `Big Ideas / Details` panel.

**Default candidate:** one 1×2 candidate, bbox approximately `(52.56, 70.08, 524.86, 699.34)`. The left cell is empty and the right cell contains the lesson content.

**Source boundary evidence:** the page-layout panel has a top rule around y=69.84–70.80, a vertical divider around x=139.10–140.06 from y≈70.92 to 699.00, and a bottom rule around y=699.20–700.16.

**Adjudication:** like `e_equations.pdf`, the candidate follows a genuine framed page panel but not a semantic table. It is a false positive for table extraction. The `text` strategy returns a 66×7 page-wide candidate; `vertical_text_horizontal_lines` returns a 2×7 candidate over the Details content. Neither establishes a table.

### 3.5 `chem_p12.pdf`

**Source inventory:** no semantic table identified. The page contains two-column prose, Figure 1-13 and a two-column assessment section with questions 11–16.

**Default candidate:** zero.

**Alternate false positive:** `vertical_text_horizontal_lines` returns a 3×10 candidate with bbox approximately `(72.00, 344.14, 578.25, 729.07)`. This region overlaps figure labels/captions and the two-column assessment content. The `text` strategy returns a 68×10 page-wide candidate.

**Adjudication:** the mixed candidate is a false positive caused by aligned content in a page region that is not a table. The source's question numbering and two-column reading order do not establish row/column data relationships.

### 3.6 `t_periodic.pdf`

**Source inventory:** one logical structured periodic-table chart (Figure CC), represented by two spatially separated grid components: the main element grid and the detached lanthanide/actinide block.

**Default candidates:**
- Main grid: bbox approximately `(136.29, 75.90, 401.68, 673.26)`, 18×7.
- Detached series grid: bbox approximately `(419.86, 142.19, 494.24, 606.88)`, 14×2.

The source drawing observations support the main grid's 18 horizontal bands and seven vertical columns, and a separate 14×2 grid to its right. The title is around x=72–263.9, y=57.9–75.1. Group labels lie to the left of the main grid; period numbers lie below it; the lanthanide/actinide labels lie below the detached block. The combined chart/label extent is approximately x=72–494.4, y=57.9–684.8, which is larger than either native grid bbox.

**Material source-description conflict:** `source_descriptions.en.md` describes seven horizontal periods and eighteen vertical groups, and says the detached series are rows below the main body. The captured PDF geometry instead places group labels down the left, period numbers along the bottom, 18 horizontal grid bands by seven columns in the main grid, and the two-column series block to the right. The description must not be used as a golden geometry oracle. The PDF's actual layout needs visual confirmation before the description is corrected.

**Strategy disagreement:**
- The default attempt returns two grid components.
- `vertical_lines_horizontal_text` merges them into one 81×10 candidate.
- `vertical_text_horizontal_lines` returns two candidates with different bounds; one begins at the figure-title y-coordinate and both have narrower horizontal extents than the drawn grids.
- The `text` strategy returns an 88×22 page-wide candidate.
- Refinement changes the main grid from 18×7 to 19×14 and the detached block from 14×2 to 20×4 without changing the default outer bboxes.

**Adjudication:** the default two-region result is the best-supported grid decomposition in the examined attempts. The two regions should remain linked as one logical chart rather than forced into one large rectangle. Title, axis/group labels and detached-series labels are associated content, not proof that the data-grid bbox should be expanded to include unrelated whitespace. The source-description mismatch and exact visual grouping remain open pending page rendering.

### 3.7 `t_quantities.pdf`

**Source inventory:** one genuine five-column table, Table C. Quantities, Variables and Units.

**Default candidate:** zero.

**Targeted native candidate:** `vertical_strategy="text", horizontal_strategy="lines"` returns one 42×5 candidate, bbox approximately `(82.22, 76.81, 494.90, 767.22)`.

**Independent source boundary evidence:** the page drawing observations contain repeated horizontal rules and outer side-border rectangles. The outer grid extent is approximately x=75.86–519.70, y=76.30–768.12. The Table C title is around x=82.2–511.2, y=65–103.4 and is a caption/title association above the data-grid boundary. The candidate's x bounds are inside the observed outer grid edges (by about 6 points on the left and 25 points on the right); the candidate is therefore a genuine detection but its bbox is not the source-supported outer grid boundary.

There are 16 image placements within the candidate, including vector-symbol observations used in variable cells. These must be considered when checking the table's spatial coverage.

The `text` strategy returns a 91×5 candidate spanning page header/footer and is a false positive. The default zero result is a false negative for this source table.

**Adjudication:** the mixed text/lines candidate is a genuine Table C candidate. The source drawing edges support a wider outer grid boundary than its native bbox. The caption remains separate from the grid boundary.

## 4. Cross-document strategy comparison

| Strategy / attempt family | Observed behavior | Evidentiary interpretation |
|---|---|---|
| Default `find_tables()` | Finds all four `a2_p09` tables, Table LL, and both periodic-chart grid components; returns false 1×2 panels on `e_equations` and `bigler_p314`; misses Table JJ, Table KK, and Table C. | Necessary baseline, not a completeness census. |
| `strategy="text"` | Returns one large candidate on all seven pages, generally spanning page content and furniture. | Demonstrated false-positive mode; alignment alone is insufficient. |
| `vertical_text_horizontal_lines` | Finds Table C; partially detects Table JJ; merges Table KK with LL; merges all four `a2_p09` tables; produces non-table candidates on `e_equations`, `bigler_p314`, and `chem_p12`. | Useful only when source evidence justifies this dimension-specific attempt; never accept its output by count or grid regularity. |
| `vertical_lines_horizontal_text` | Merges Tables N/O on `a2_p09`; merges periodic-chart components; returns only a partial lower-right region on `a2_p19`. | Can over-merge distinct source structures. |
| `union=True` | Returns the same candidate regions as the default attempt on all seven fixtures. | No additional candidate evidence in this corpus; not an independent confirmation. |
| `refine=True` | Materially changes row/column/cell counts on Tables N, LL and the periodic chart while retaining their outer bboxes. | Topology refinement belongs to PD-11 and cannot validate the boundary by itself. |
| Captured `paths` reuse | Repeats the line-based result using the same captured drawing observations. | Reuse optimization/provenance, not an independent evidence source. |
| Explicit-default tolerance probes | Restate scalar/axis tolerance defaults and generally reproduce the same results. | Parameter identity probes, not independent confirmations or tolerance tuning. |

The exploration records 57 attempts per page, not 57 independent strategies. The design's bounded-attempt rule should be enforced by requiring a source-observation reason for each alternate family and by identifying attempts as baseline, alternate, or derived. Do not treat aliases, path reuse, union, refinement, or explicit-default probes as independent votes.

## 5. Adversarial findings

### F-01 — Native candidates are not a source-table inventory

**Severity: High.** Default detection returns false positives and misses three genuine conventional tables. A separate source inventory must be established from the original page evidence before candidate recall or false-positive status can be assessed.

### F-02 — `BOUNDARY_SUPPORTED` has no operational per-edge rule

**Severity: High.** SD-10 says independent observations must support a candidate boundary but does not define what evidence supports each edge, how a borderless edge is represented, or when to abstain. Table C and Table JJ demonstrate why this matters.

### F-03 — Image placements are not explicitly included in candidate-boundary adjudication

**Severity: High.** SD-10 preserves image observations but §3.4 compares candidates with text and drawing observations. Table O and Table C contain image placements within table regions. A text/drawing-only comparison can incorrectly report incomplete coverage or miss source content.

### F-04 — One logical chart may have multiple disjoint grid regions

**Severity: Medium.** The periodic-table chart is one logical source structure with two separated grids and external labels. Forcing it into one rectangular candidate would absorb unrelated whitespace; treating the two grids as unrelated tables would lose the chart relationship. SD-10 needs a region-set representation linked to one logical source structure.

### F-05 — Alternate strategies can over-merge and create false positives

**Severity: High.** Tables N/O and KK/LL are merged by mixed strategies; prose/figure/assessment layouts produce table candidates. Strategy selection and candidate adjudication must be driven by independent source evidence, not output regularity or candidate count.

### F-06 — The recorded attempt matrix overstates the amount of independent evidence

**Severity: Medium.** The artifacts contain 57 attempts per page, including aliases, a full strategy matrix, explicit-default probes, path reuse, union, and refinement. The results are useful diagnostic evidence, but repeated or derived attempts cannot be counted as independent confirmations.

### F-07 — Source descriptions are not a golden geometry oracle

**Severity: High for the affected fixture.** The periodic-table description conflicts with the text and drawing geometry in the captured source observations. The README already qualifies the descriptions as not fully adjudicated. Use the original PDF as authority and preserve this discrepancy until visual adjudication.

### F-08 — Boundary and topology evidence are being mixed

**Severity: Medium.** Refinement materially changes row/column/cell topology without changing the candidate outer bbox. SD-10 must not use a more regular or more detailed refined grid as proof that a boundary is correct. PD-11 owns topology.

### F-09 — Caption/title and data-grid boundaries need separate treatment

**Severity: Medium.** Tables M/N/O/P and Table C have titles above their principal data grids. A candidate may include or exclude a title without being wrong about the data-grid boundary. Caption/title association belongs to PD-16 and must not silently expand the table grid.

## 6. Required SD-10 design amendments

The following amendments are incorporated into SD-10:

1. Establish a source-table inventory independently of native candidates. Record each genuine table/chart, each non-table region likely to trigger detection, and every missed/partial/over-merged candidate.
2. Treat semantic source adjudication and geometric boundary support as separate decisions. A geometrically accurate panel can still be a false positive for table extraction.
3. Evaluate each candidate edge against source observations. Record the edge evidence type and source coordinates. A native bbox alone is never independent support.
4. Include image-placement bounds in the independent spatial comparison. Image content interpretation remains separate where the image payload is not available or cannot be adjudicated.
5. Represent a logical table/chart as one or more spatial region components where the source structure is discontiguous. Do not fill the intervening whitespace with an invented rectangle.
6. Keep captions/titles, axes/group labels and explanatory labels associated with a table/chart without automatically making them part of the data-grid bbox.
7. Classify attempts as baseline, alternate, or derived. A derived attempt (paths reuse, union, refinement, or virtual geometry) is not an independent source observation.
8. Require a source-observation reason for each alternate strategy. Do not execute a broad parameter matrix merely to find the most regular result.
9. Preserve unresolved edges and candidate disagreements. If source observations do not uniquely establish an edge, use `INSUFFICIENT_EVIDENCE`; targeted page rendering is required before promoting a disputed boundary.
10. Keep all row/column/cell topology changes in PD-11. SD-10 may preserve them as diagnostic output but cannot use them to close a boundary finding.

## 7. Recommended evidence and acceptance protocol

For each page and candidate, record:

- source PDF identity/hash, page number, page coordinate context, PyMuPDF/MuPDF version;
- independently adjudicated source-table inventory and any known non-table layout regions;
- exact native attempt name, arguments, status and result;
- candidate bbox and cell geometry as native algorithm output;
- source-drawing edge/segment evidence;
- source text extents and aligned spatial structure;
- image-placement extents that intersect or lie within the candidate;
- title/caption/axis-label associations separately from the data-grid boundary;
- candidate disposition: genuine, false positive, partial, over-merged, or unresolved;
- per-edge support and final boundary disposition;
- unresolved conflicts and the next observation needed to resolve them.

A boundary is `BOUNDARY_SUPPORTED` only when all four edges (or all edges of a region set) have recorded support from independent source observations. For a ruled edge, record the source drawing geometry. For a borderless edge, record the repeated text/image alignment, stable row/column structure and whitespace separation that support the edge. If two plausible edges remain, do not choose one by arbitrary tolerance or candidate preference.

Use `Page.get_pixmap()` for targeted visual adjudication when structured observations cannot resolve a material boundary question. The rendered page is evidence for review, not a replacement for the original text/drawing/image observations.

### Acceptance criteria for the seven-document evidence activity

- Every source table/chart is inventoried independently of `find_tables()`.
- Every native candidate is classified as genuine, false positive, partial, over-merged, or unresolved.
- Every missed source table is recorded.
- Every selected boundary has edge-level source support; otherwise it remains unresolved.
- Strategy disagreements are retained with exact configurations.
- Image placements are considered in table-region coverage.
- Logical chart relationships and discontiguous regions are preserved.
- No topology refinement result is used to prove an SD-10 boundary.
- No production pipeline behavior is inferred from this source-only activity.

## 8. Decisions and unresolved evidence

**Decided in this review:**
- The default native result is a baseline, not a completeness census.
- `a2_p09` contains four genuine tables; `a2_p19` contains three; `t_quantities` contains Table C; `t_periodic` contains one structured chart with two grid components.
- `e_equations`, `bigler_p314`, and `chem_p12` do not contain semantic tables in the reviewed source description/observation evidence; their detected candidates are false positives.
- The default attempt misses Tables JJ and KK and Table C.
- The periodic-table source description conflicts with the recorded source geometry.

**Still unresolved:**
- Exact visual closure of Table JJ's lower/right boundary.
- Exact unruled outer boundary of Table KK.
- Direct visual confirmation of the periodic-table's full chart grouping and transcription against the original page. The orientation-handling design is now resolved from structured evidence: the page is portrait with rotation 0, while chart-area text directions are approximately (0, -1); a component-local frame is required to reconcile page-space geometry with conventional period/group semantics. This is a design conclusion, not visual qualification.
- Any image-content question that cannot be answered from placement metadata alone.
- Final boundary precision after direct rendering of the original PDFs.

These unresolved items do not block the design amendment. They do block claiming that every source boundary has been visually adjudicated.

## 9. Work boundary and verification statement

- Inspected: SD-01–SD-10, the seven source-observation bundles, the seven v2 table-exploration JSON artifacts, the test-data README/descriptions, and the relevant idea/recommendation ledgers.
- Not inspected: `src/learning_platform/pipeline/document` or any other production pipeline implementation for expected behavior.
- Changed: documentation only—this review, SD-10 design amendments, and the `docs/chatgpt/ideas/ledger.md` tracking entries. The SD-10 design now specifies local oriented frames and region-set ownership.
- Tests: none run.
- Runtime: no PyMuPDF extraction or rendering was executed in this review; committed observation JSON was inspected.
- Remaining verification: render the seven original PDFs and adjudicate the unresolved visual boundaries; later implementation validation must be separately authorized and use independently established expectations.

**Disposition:** SD-10 solutioning is complete for source inventory, per-edge boundary evidence, image placements, orientation-aware local frames, discontiguous logical-region sets, strategy provenance, and abstention. The periodic-chart orientation rule is resolved at the design level; visual review is still required to qualify the fixture and correct its human-readable source description. Table JJ/KK disputed outer edges also remain source-visual adjudication work. Implementation remains unauthorized.
