# PDF Extraction Constants and Overfitting Audit

## Scope

This audit records the 30 assumptions identified in `docs/review_112826_const_issues.md` before table-topology remediation. It is an investigation artifact, not a claim that all heuristics have already been replaced. The current branch remains `NOT READY` for broad source-fidelity claims.

## Dispositions

- `adaptive`: replace the constant-led decision with local page, region, document, provider, or source-evidence features.
- `bounded_fallback`: retain a bounded default only when required evidence is unavailable, and expose that fallback in diagnostics.
- `defer`: do not change behavior until representative source evidence or provider capability exists; preserve the limitation explicitly.
- `retain`: keep because the value is a physical/provider safety bound rather than a document-semantic assumption.

The audit found no reviewed semantic constant that is safe to retain as a universal classification rule. Physical tolerances may remain only as bounded fallbacks or provider limits.

## Provider Constraint

The installed PyMuPDF 1.28.2 table API supports `lines`, `lines_strict`, `text`, and `explicit` strategies. `lines_strict` remains the authoritative compatibility strategy because text-derived edges can over-segment ordinary prose. Phase 0.1 therefore adds text/alignment detection only as a `proposed` candidate strategy; it does not admit those candidates into topology or canonical table ownership. This preserves current behavior while making borderless-table evidence visible for Phase 1 reconciliation.

## Audit Table

| # | Area | Constant/default | Direct consumers | Disposition | Required evidence/test |
| ---: | --- | --- | --- | --- | --- |
| 1 | table detection | `horizontal_strategy="lines_strict"`, `vertical_strategy="lines_strict"` | `tables.py`, `detect.py`, `segment.py` | adaptive | Ruled, partially ruled, borderless, whitespace, and shaded synthetic tables; preserve competing candidates. |
| 2 | table/frame classification | `TABLE_FRAME_MAX_ROWS = 3` | `profile.py`, `tables.py` | adaptive | Full-page three-row data tables versus layout frames; row count cannot veto independently. |
| 3 | table/frame classification | `TABLE_FRAME_SPAN_FRAC = 0.5` | `profile.py`, `tables.py` | adaptive | Full-page tables, forms, nested frames, and arbitrary page coverage. |
| 4 | table/frame classification | `TABLE_PROSE_STUB_FRAC = 0.5`, `TABLE_STUB_MAX_LEN = 30` | `profile.py`, `tables.py` | adaptive | Long cell prose, descriptive tables, and short frame labels with geometry/structure evidence. |
| 5 | table validation | `TABLE_GRID_MIN_COVER`, `TABLE_COVERAGE_MIN_FRAC`, `TABLE_CELL_COVER_FRAC`, `TABLE_LINE_COVER_FRAC` | `profile.py`, `tables.py`, `detect.py`, verification | adaptive | Evidence-weighted validation combining topology, alignment, rules, text placement, and coverage. |
| 6 | table geometry | `TABLE_PAD_RATIO`, `TABLE_BORDER_MARGIN_RATIO` | `profile.py`, `tables.py`, `resolve.py` | adaptive | Local stroke width, cell dimensions, boundary precision, and small/boundary-adjacent tables. |
| 7 | page geometry | `page.rect.width/height` inline use | `tables.py`, `detect.py`, `segment.py` | adaptive | MediaBox/CropBox/rotation/transformation fixtures and one normalized coordinate contract. |
| 8 | empty-page geometry | `DEGENERATE_PAGE_W_PT = 612`, `DEGENERATE_PAGE_H_PT = 792` | `profile.py`, `detect.py`, `segment.py`, `resolve.py` | adaptive | Actual metadata where available; otherwise explicit geometry-unavailable state, never invented scale. |
| 9 | furniture zones | `FURNITURE_HEAD_TOP_RATIO`, `FURNITURE_TITLE_TOP_RATIO`, `FURNITURE_FOOT_TOP_RATIO` | `profile.py`, `segment.py` | adaptive | Repeated headers/footers across mixed page sizes and templates. |
| 10 | furniture/rail x positions | `FURNITURE_*_X_RATIO`, `FURNITURE_RAIL_X_RATIO` | `profile.py`, `segment.py` | adaptive | Right rails, sidebars, asymmetric and centered layouts. |
| 11 | census roles | `CENSUS_RAIL_X0/X1_RATIO`, `CENSUS_BODY_X_RATIO` | `profile.py`, `segment.py`, census | adaptive | Local spatial clustering and reading order for left/right/multiple rails. |
| 12 | furniture labels/body | `FURNITURE_LABEL_MAX_CHARS`, `FURNITURE_BODY_W_RATIO` | `profile.py`, `segment.py` | adaptive | Long labels, narrow bodies, and multi-column templates. |
| 13 | plot detection | `PLOT_MIN_SIDE_X/Y_RATIO` | `profile.py`, `resolve.py` | adaptive | Small/embedded charts with axes, ticks, labels, legends, and marks. |
| 14 | figure panels | `FIGURE_PANEL_MIN_AREA_FRAC` | `profile.py`, `detect.py`, figure classification | adaptive | Small diagrams, narrow figures, and multi-panel structures. |
| 15 | artwork | `ART_MIN_W/H_RATIO`, `ART_MIN_AREA_RATIO`, `ART_MAX_SPAN_RATIO` | `profile.py`, `detect.py`, `segment.py` | adaptive | Small, narrow, full-page, raster, vector, and text-associated artwork. |
| 16 | gap calibration | `PROFILE_MIN_GAPS`, `calibrate_gaps()` split/index/ratio/caps | `profile.py`, segmentation/rejoin callers | adaptive | Region/column-local clustering with sample-size confidence and explicit uncalibrated state. |
| 17 | font calibration | `round(size, 1)`, `best_gap < 0.08` | `profile.py`, `scripts.py`, script detection | adaptive | Source precision, multiple typographic classes, baselines, fonts, and context. |
| 18 | marker merging | `MARKER_MERGE_X_MIN_PT`, `MARKER_MERGE_X_MAX_PT` | `profile.py`, `markers.py`, `segment.py` | bounded_fallback | Host font size, glyph advance, word spacing, and bbox first; absolute points only when host ruler is unavailable. |
| 19 | math track | `MATH_TRACK_CHARS`, `MATH_TRACK_ATOM_MAX_LEN` | `profile.py`, `markers.py`, `segment.py` | adaptive | Unicode math categories, font encoding, baseline shifts, spatial relationships, and domain notation. |
| 20 | equation grouping | `FORMULA_LINE_MAX_LEN`, `EQUATION_BAND_MIN_LINES`, `EQUATION_ROW_W/X_RATIO` | `profile.py`, `detect.py`, `resolve.py` | adaptive | Single-line, long, inline, centered, aligned, and multi-line equations. |
| 21 | stacked math | `STACKED_SUFFIX_LEN`, `STACKED_TIGHT_LEN_MAX`, `STACKED_ALPHA_LEN_MAX`, `SLASH_HALF_MAX_LEN` | `profile.py`, `detect.py`, math assembly | adaptive | Long expressions, nested scripts, and arbitrary fraction operands. |
| 22 | math layout | `FULL_WIDTH_FRACTION`, `INSET_BAND_RATIO`, `MATH_BAND_OVERLAP_RATIO`, `MATH_ROW_BAND_RATIO` | `profile.py`, `detect.py`, `resolve.py` | adaptive | Arbitrary equation widths, alignment anchors, columns, and neighboring content. |
| 23 | OCR | `OCR_RENDER_SCALE`, `OCR_MIN_SCORE_FRAC` | `profile.py`, `ocr_provider.py`, `detect.py` | adaptive | Source resolution, glyph size, language/model identity, and retained low-confidence evidence. |
| 24 | art/panel geometry | `VERTICAL_RUN_ASPECT_RATIO`, `ART_OUTLIER_RATIO`, `ART_REGION_OVERLAP_RATIO`, `FIGURE_OVERLAP_FRAC` | `profile.py`, `detect.py` | adaptive | Connected components, image/vector content, text association, and unusual proportions. |
| 25 | matrixed groups | `MATRIXED_FURNITURE_TOP_ROWS`, `MATRIXED_OVERLAP_RATIO` | `profile.py`, `segment.py`, `table_builder.py` | adaptive | Multi-row headers and irregular forms with repeated structure and alignment. |
| 26 | row grouping | `GRID_ROW_BREAK_COUNT`, `GRID_ROW_BREAK_RATIO`, `GRID_ROW_VGAP_MIN_RATIO`, `GRID_ROW_ADJACENT_VGAP_MAX_RATIO` | `profile.py`, `table_builder.py`, `resolve.py` | adaptive | Local baselines, ruling, content alignment, variable row heights, and nested rows. |
| 27 | row/column geometry | `GRID_COL_GAP_RATIO`, `GRID_ROW_GUTTER_RATIO`, `GRID_ROW_ADJACENT_*_RATIO` | `profile.py`, `table_builder.py`, `resolve.py` | adaptive | Per-page and per-region whitespace/column clustering across page sizes and orientations. |
| 28 | cross-page furniture | `FURNITURE_REPEAT_X_RATIO` | `profile.py`, document furniture matching | adaptive | Per-page normalized coordinates, repeated text, templates, rotation, and mixed dimensions. |
| 29 | degenerate calibration | `DEGENERATE_MED_H_PT`, `DEGENERATE_MED_SIZE_PT` | `profile.py`, `scripts.py`, `detect.py` | bounded_fallback | Document-level measured units first; otherwise mark calibration unavailable rather than inventing typography. |
| 30 | semantic profile ratios | `REJOIN_MARGIN_TOP_RATIO`, `LABEL_TOP_ZONE_RATIO`, `CHROME_FOOT_RATIO`, `CHECK_DRIFT_MAX_FRAC`, `CHECK_SPLIT_GAP_FRAC`, and similar A4/Letter/Cornell-derived values | `profile.py`, `segment.py`, `resolve.py`, verification | adaptive/defer | Separate physical normalization from semantic classification; defer changes requiring missing corpus evidence. |

## Priority Order

### P0.1-A: Geometry contract and fabricated-scale removal

Address items 7, 8, 28, and 29 first. All downstream decisions depend on a documented normalized coordinate system and explicit unavailable geometry. Existing `PageGeometry` evidence should be the source of truth; `page.rect` may be a provider projection, not an independent semantic coordinate system.

### P0.1-B: Table candidate and frame classification

Address items 1 through 6, 25 through 27. The output must be a set of source-backed candidates with evidence and confidence, not a single ruled-table decision. This work precedes authoritative topology construction.

### P0.1-C: Furniture, figure, and art classification

Address items 9 through 15 and 24. Repeated content, local clusters, vector/image evidence, and neighboring relationships must outrank fixed page positions and minimum dimensions.

### P0.1-D: Calibration and math admission

Address items 16 through 23 and 30. Preserve long/uncommon math and make calibration uncertainty explicit before Phase 3 math provenance work.

## Current Code Findings

- `profile.py` already centralizes many values, but centralization does not remove semantic assumptions. Several comments explicitly preserve A4, Letter, Cornell, or individual-book measurements.
- `tables.py` still uses strict horizontal and vertical strategies as its primary table provider path.
- `detect.py` uses degenerate Letter dimensions when layout dimensions are absent and uses fixed stacked/math/figure gates.
- `segment.py` uses degenerate page dimensions for column and math-track decisions.
- `ocr_provider.py` applies one fixed confidence threshold after one fixed render scale.
- Existing geometry evidence is richer than several consumers currently use; Phase 0.1 should connect those consumers before adding new heuristics.

## Phase 0.1 Verification

The initial audit does not claim that any of the 30 issues is fixed. It establishes the implementation order and the required evidence. The first code changes should add:

1. A normalized geometry/calibration result with explicit `available`, `fallback`, and `unresolved` states.
2. Candidate evidence records for table/frame classification.
3. Focused adversarial fixtures for the highest-risk table and geometry assumptions.
4. Diagnostics identifying when a bounded fallback was used.

The full suite remains a phase checkpoint rather than a per-edit command. The faster feedback loop uses the focused commands recorded in `test_ledger.md`.

## Open Blockers

- The repository does not yet contain a complete source corpus for all 30 generalization claims.
- The historical 18-page comparison PDF is unavailable.
- OCR model availability remains environment-dependent.
- Removing fixed thresholds may expose existing table/figure/math failures, so behavior changes must be introduced with focused source-grounded tests.
