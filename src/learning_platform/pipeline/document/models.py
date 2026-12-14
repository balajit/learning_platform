"""Document pipeline unified layout model.

Page → Column → Block → Line → Span. Ordering is structural (list order),
never a stored field. No ``dict[str, Any]`` metadata bags: labels, captions,
provenance and findings are typed. Spans carry source refs so every node
can point at the ink it came from.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field

from learning_platform.pipeline.document.profile import DEGENERATE_MED_H_PT


class BlockKind(StrEnum):
    PROSE = "prose"
    BULLET_LIST = "bullet-list"
    EQUATION_SET = "equation-set"
    FIGURE = "figure"
    TABLE = "table"
    MATRIXED_GROUP = "matrixed-group"
    LINED_FIELD_GROUP = "lined-field-group"
    CAPTION = "caption"
    HEADING = "heading"


class Detector(StrEnum):
    PYMUPDF = "pymupdf"
    OCR = "ocr"
    TABLE_PROVIDER = "table-provider"
    FIGURE = "figure"
    MATH = "math"
    SYNTHETIC = "synthetic"


class SpanProvenance(BaseModel):
    block_index: int = 0
    line_index: int = 0
    span_index: int = 0
    source_reference: str | None = None
    detector: Detector = Detector.PYMUPDF
    confidence: float = 1.0
    transformation_ids: list[str] = Field(default_factory=list)


class TransformationRecord(BaseModel):
    transformation_id: str
    source_reference: str | None = None
    transformation_type: str
    original_value: str
    resulting_value: str
    reason: str
    algorithm: str
    algorithm_version: str
    confidence: float | None = None


class Span(BaseModel):
    text: str = ""
    raw_text: str = ""
    normalized_text: str = ""
    display_text: str = ""
    mapping_status: Literal[
        "direct_unicode",
        "known_font_mapping",
        "heuristic_recovery",
        "ocr_derived",
        "unresolved",
    ] = "direct_unicode"
    transformations: list[TransformationRecord] = Field(default_factory=list)
    transformation_limitation: str | None = None
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    size: float = 0.0
    is_bold: bool = False
    is_italic: bool = False
    # Display-only decoration from vector rules (never branches layout logic).
    is_underline: bool = False
    is_strikethrough: bool = False
    baseline_shift: float = 0.0  # +above baseline (super), -below (sub), points
    font: str = ""  # native font name: drives PUA remap + bullet legitimacy
    color: str = ""  # display-only hex (#RRGGBB); never branches layout logic
    provenance: SpanProvenance = Field(default_factory=SpanProvenance)
    script_role: Literal["none", "sub", "super", "arrow"] = "none"  # Pass-0 row-relative mark
    cancelled: bool = (
        False  # struck through by a diagonal cancellation stroke (pairs with its twin)
    )
    script_dy: float = 0.0  # displacement in row-dominant units (ratio, never points)
    script_r: float = 1.0  # size relative to the row dominant (ratio, never points)
    origin_y: float = 0.0  # native text origin-y (baseline anchor for Pass 0)
    grid_row: int = -1  # grid cell row of the parent line (stamped at segment)
    grid_col: int = -1  # grid cell column of the parent line (stamped at segment)
    is_marker: bool = False  # leading list-marker glyph: never math ink
    # Native word atoms in span order: [text, x0, y0, x1, y1] per word.
    # Empty = unmatched (mock pages, extraction skew) → span-box fallback.
    # Token subdivision packs inside these boxes and never crosses one.
    word_boxes: list = Field(default_factory=list)
    # Character-level capture observations with immutable source identity.
    character_boxes: list[dict[str, object]] = Field(default_factory=list)
    # Native word index into the segment line's word list (-1 unknown).
    # Assigned only when the span's x-range sits strictly inside exactly
    # one native word (same-word grouping is extractor ground truth, so
    # script attachment consults it before geometry). Survivable through
    # model_copy like every other field.
    word_id: int = -1
    furniture_role: Literal["none", "header", "footer", "rail"] = (
        "none"  # Pass-0 furniture mark (like script_role)
    )


class Line(BaseModel):
    spans: list[Span] = Field(default_factory=list)
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    bullet: Literal["none", "bullet", "sub"] = "none"
    is_display_math: bool = False
    has_math: bool = False  # line carries math ink (span-level truth):
    # script/vector/symbol-ink spans survive even when the line reads
    # as prose (the v⃗ in "the vector v needs…"). has_math never
    # promotes a line; is_display_math alone decides display routing.
    symbol_ink: bool = False  # font-private/symbol glyphs were cleaned here
    reading_index: int = -1  # seat in the global band sort; frozen at segment
    stream_index: int = -1  # native yield position (PyMuPDF dict order)
    # Stable native line identity, when captured before segmentation.
    source_reference: str | None = None
    grid_col: int = -1  # pure-bbox grid column cell; assigned at segment
    grid_row: int = -1  # pure-bbox grid row cell; assigned at segment
    furniture_role: Literal["none", "header", "footer", "rail"] = (
        "none"  # Pass-0 furniture mark (grid+profile, like script_role)
    )
    bars: list[tuple[float, float, float, float]] = Field(
        default_factory=list
    )  # drawn vincula bound to this line (segment; grid-safe division evidence)
    keep_cluster: int = -1  # keep-together cluster id (math ink only, segment)
    math_track: bool = False  # pre-merge segregation: line carries math ink, prose stages skip it
    reorder_reason: Literal[
        "none", "wrap_merge", "equation_row", "column_assign", "native_scramble", "grid_fallback"
    ] = "none"
    # One cached, additive math reconstruction result for this line. Emitters
    # read this result for both LaTeX and metadata so the two cannot diverge.
    math_reconstruction: dict = Field(default_factory=dict)
    math_depth_limit: int | None = None

    @property
    def text(self) -> str:
        return "".join(s.text for s in self.spans)

    @property
    def dominant_font(self) -> str:
        """Font of the longest span (the line's voice for marker legitimacy)."""
        best, best_len = "", -1
        for s in self.spans:
            if len(s.text) > best_len:
                best, best_len = s.font, len(s.text)
        return best


class MatrixedGroup(BaseModel):
    """MatrixedGroup: text x-bands at y grid rows via grid_col (no re).

    Native TABLE is re lattice (p3 Hooke 2×8 via vector rules). MatrixedGroup
    is synthetic: x-bands snapped at col_snap ±12 and rows are grid_row bands.
    Generic geometry, no hard-coded strings.
    """

    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    # Column geometry: x-bands of text columns, snapped to col_snap.
    # Each entry is an [x0, x1] interval in page points.
    x_bands: list[tuple[float, float]] = Field(default_factory=list)
    # Row geometry: distinct grid_row ids spanned (e.g. [0, 1]).
    grid_rows: list[int] = Field(default_factory=list)
    # Row y intervals paired with grid_rows (optional, page points).
    row_bands: list[tuple[float, float]] = Field(default_factory=list)
    # Ink ledger (table_builder audit): per-phase accounting reports
    # {"formation": {...}, "split": {...}, "rebuild": {...}}. Additive
    # only — never read by layout logic, only by tests and the UI.
    audit: dict = Field(default_factory=dict)
    # Row-major cell text aligned to (grid_rows × x_bands), empty string for blanks.
    cells: list[list[str]] = Field(default_factory=list)

    @property
    def n_rows(self) -> int:
        return len(self.grid_rows) if self.grid_rows else len(self.cells)

    @property
    def n_cols(self) -> int:
        if self.x_bands:
            return len(self.x_bands)
        if self.cells and self.cells[0]:
            return len(self.cells[0])
        return 0

    # Inferred-grid rebuild (rows-only tables with no column ink): when a
    # matrixed group has ruled rows but zero interior verticals, its
    # x_bands/cells are replaced by data-consensus slots (columns-first,
    # never space-split). Provenance for the UI grid contract.
    inferred: bool = False
    # Colspan records as (row_idx, col_idx, width_in_slots): the spanning
    # box's text lives in cells[row][col], fillers stay "".
    cell_spans: list[tuple[int, int, int]] = Field(default_factory=list)
    # Rowspan records as (top_row_idx, col_idx, height_in_subrows): the
    # spanning cell's text lives in cells[top][col] pooled across the
    # spanned sub-rows; fillers stay "". Partial rule levels split only
    # the slots they cover (lines-only scope); uncovered columns always
    # span — never an ink vote.
    row_spans: list[tuple[int, int, int]] = Field(default_factory=list)
    # Vertical cell-split items keyed by explicit box number
    # (grid_row, band, sub_index): ordered sub-cell Line lists from
    # _split_cell. Absent key = pooled cell (never partial items).
    # Grid dims, stamps, and bands stay byte-identical; the store only
    # records which existing lines belong to which sub-cell, in place.
    cell_items: dict = Field(default_factory=dict)
    # Per-cell geometric bars as {(sub-row, slot): [(x0, y, x1)]}:
    # stitched runs strictly inside the sub-row band, overlapping the
    # slot. Cut-level rules belong to no cell (row dividers, never
    # vincula). Lets admission see bars the pre-rebuild binder missed
    # when halves sat in different coarse rows — same ink, no stamps.
    cell_bars: dict = Field(default_factory=dict)
    # Observed rule segments in the used range as (x0, y, x1, weight) in
    # page points (stitched runs incl. paired border ticks, with their
    # own print weight; trimmed chrome excluded): the UI draws exactly
    # these, never inferred interiors.
    rule_segments: list[tuple[float, float, float, float]] = Field(default_factory=list)
    # Outer frame ink observed around the group (for the UI grid contract:
    # faithful rendering draws observed rules, never inferred ones).
    outer_frame: bool = False


# Alias for task contract: LinedFieldGroup maps text-x bands with no re lattice.
LinedFieldGroup = MatrixedGroup


class RowonlyMatrixedGroup(BaseModel):
    """RowonlyMatrixedGroup: text rows at y grid bands with no columns.

    Single-column sibling of MatrixedGroup: row-banded text (TOC entries,
    quantity columns, stacked labels) where x never subdivides into stable
    bands. No ruled lattice is required — row structure alone, verified by
    stub geometry, is the evidence. One text per row, top-to-bottom.
    """

    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    # Row geometry: distinct grid_row ids spanned (e.g. [4, 5, 6]).
    grid_rows: list[int] = Field(default_factory=list)
    # Row y intervals paired with grid_rows (page points).
    row_bands: list[tuple[float, float]] = Field(default_factory=list)
    # One text per row, top-to-bottom order. Never invent or drop rows.
    rows: list[str] = Field(default_factory=list)
    # Ink ledger (table_builder audit): {"formation": {...}}. Additive
    # only — never read by layout logic, only by tests and the UI.
    audit: dict = Field(default_factory=dict)

    @property
    def n_rows(self) -> int:
        return len(self.grid_rows) if self.grid_rows else len(self.rows)


class FigureLabel(BaseModel):
    text: str = ""
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    overlap: float = 0.0  # fraction of label area inside figure art


class Block(BaseModel):
    kind: BlockKind = BlockKind.PROSE
    lines: list[Line] = Field(default_factory=list)
    bbox: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    grid_col: int = -1  # pure-bbox grid column of the block's lines
    grid_row0: int = -1  # first grid row spanned
    grid_row1: int = -1  # last grid row spanned
    # Page furniture (header/footer/rail chrome) is never lesson content,
    # but it is never dropped either: resolve moves it here and emit only
    # reads body blocks. "body" flows to the book; anything else is
    # stashed in the canonical layout, invisible outside it.
    section: str = "body"
    labels: list[FigureLabel] = Field(default_factory=list)  # figure blocks only
    caption: str = ""
    role_confidence: float = 1.0
    unresolved: bool = False  # True when detectors conflicted and both kept
    table_rows: int = 0  # TABLE blocks only: grid rows from the rule lattice
    table_cols: int = 0  # TABLE blocks only: grid cols from the rule lattice
    table_cells: list[list[str]] = Field(default_factory=list)  # row-major cleaned cell text
    table_cell_lines: list = Field(default_factory=list)  # fenced per-cell Lines
    table_cell_spans: list[tuple[int, int, int]] = Field(
        default_factory=list
    )  # (row, col, width): full-width rows span, never split
    table_cell_rowspans: list[tuple[int, int, int]] = Field(
        default_factory=list
    )  # (row, col, height): tall unruled cells span down, never split
    table_continuation_origins: list[tuple[int, int]] = Field(default_factory=list)
    table_topology: Any = None  # validated shared topology, when available
    # Ink ledger (table_builder audit): per-phase accounting reports,
    # e.g. {"fold": {...}}. Additive only — never read by layout
    # logic, only by tests and the UI.
    table_audit: dict = Field(default_factory=dict)
    # Lattice sub-cells: {(row, col, sub): {"box": [...], "lines": [...]}}.
    # Written by the column-inference subdivision when a cell holds
    # unseparated lanes; emit keeps the parent grid (ragged unions are
    # a later stage), the viewer renders these. Additive only.
    table_subcells: dict = Field(default_factory=dict)
    # Art provenance (FIGURE blocks only): image-backed art vs connected
    # vector strokes. The emit tick-drop fires only on solitary strokes
    # (art_strokes < 2 without art_image) — connected artwork and raster
    # images are never ticks, wherever they sit on the grid.
    art_strokes: int = 0
    art_image: bool = False
    # Layout envelope (phase 1): zone membership for band/region
    # grouping. Empty = unset.
    zone_id: str = ""
    # MATRIXED_GROUP / LINED_FIELD_GROUP blocks only: synthetic homework fields with no re lattice.
    # Columns are text x-bands (snapped at col_snap ±12) and rows are grid_row bands.
    matrixed_group: MatrixedGroup | None = None
    lined_group: LinedFieldGroup | None = None
    # Row-only synthetic tables (single x-band row stacks): payload when a
    # row-banded group is detected; the node emits as a 1-column table.
    rowonly_group: RowonlyMatrixedGroup | None = None


class Column(BaseModel):
    x0: float = 0.0
    x1: float = 0.0
    blocks: list[Block] = Field(default_factory=list)


class RegionFinding(BaseModel):
    check: str = ""
    severity: Literal["info", "degraded", "fail"] = "info"
    evidence: str = ""
    action: Literal["none", "repaired", "flagged"] = "none"
    block_index: int = -1
    # Area-scoped loop routing: machine-readable violation kind
    # (internal-order | boundary-fusion | boundary-swallow | …) plus the
    # implicated emitted node ids. Both default empty; older findings
    # without them behave exactly as before.
    subkind: str = ""
    node_ids: list[str] = Field(default_factory=list)


class PageCensus(BaseModel):
    """First-class page census, written once at segment end.

    Counts are stored, not recomputed per check: every later stage and
    the PNG overlay verify against this instead of recounting the tree.
    """

    n_columns: int = 0
    lines_per_column: list[int] = Field(default_factory=list)
    blocks_per_column: list[int] = Field(default_factory=list)
    n_text_lines: int = 0
    n_blocks: int = 0
    n_figures: int = 0
    n_tables: int = 0
    n_bullets: int = 0
    n_symbol_lines: int = 0
    n_reordered: int = 0  # lines where stream_index != reading_index
    reorder_reasons: dict[str, int] = Field(default_factory=dict)
    n_tables_verified: int = 0  # lattice regions passing the ink check
    table_checks: list[dict] = Field(default_factory=list)
    band_roles: list[str] = Field(default_factory=list)  # rail/body/table/figure/unexplained
    column_bands: list[tuple[float, float]] = Field(default_factory=list)


class TableCandidateObservation(BaseModel):
    """Evidence for an accepted, rejected, or proposed table candidate."""

    strategy: str
    status: Literal["accepted", "rejected", "proposed", "error"]
    reason: str = ""
    bbox: tuple[float, float, float, float] | None = None
    rows: int = 0
    columns: int = 0
    geometry_status: Literal["provider", "unavailable"] = "unavailable"
    evidence: list[str] = Field(default_factory=list)
    confidence: float | None = None
    cells: list[list[str]] = Field(default_factory=list)
    diagnostics: list[str] = Field(default_factory=list)
    candidate_id: str = ""
    source_methods: list[str] = Field(default_factory=list)
    boundary_evidence: list[dict] = Field(default_factory=list)
    observation_owner_id: str = ""


class PageLayout(BaseModel):
    page_no: int = 0
    width: float = 0.0
    height: float = 0.0
    # Geometry provenance is separate from the numeric dimensions. A fallback
    # scale must not look like measured source geometry to downstream stages.
    geometry_status: Literal["captured", "provider", "unavailable"] = "unavailable"
    geometry_source: str = ""
    geometry_coordinate_system: str = ""
    calibration_observations: list[dict[str, object]] = Field(default_factory=list)
    columns: list[Column] = Field(default_factory=list)
    findings: list[RegionFinding] = Field(default_factory=list)
    census: PageCensus | None = None
    table_candidate_observations: list[TableCandidateObservation] = Field(default_factory=list)
    table_regions: list[dict] = Field(default_factory=list)
    table_candidate_evidence: list[dict] = Field(default_factory=list)
    table_candidate_reconciliation: list[dict] = Field(default_factory=list)
    table_reconstruction_limits: dict[str, int] = Field(default_factory=dict)
    # Authoritative native line identities captured before segmentation. These
    # are evidence inventory keys, not inferred layout IDs.
    source_line_inventory: list[str] = Field(default_factory=list)
    grid_col_bands: list[tuple[float, float]] = Field(default_factory=list)
    grid_n_rows: int = 0
    grid_med_h: float = DEGENERATE_MED_H_PT
    # Per-page calibration (preprocessing owns the numbers; 0/""/False =
    # unset → legacy formula). Recorded for audit; stages read these.
    profile_break_gap: float = 0.0
    profile_wrap_gap: float = 0.0
    profile_method: str = ""
    profile_sparse: bool = False
    # Document-level units (runner-measured across the unit's pages;
    # empty = unset → per-page behavior unchanged). For degenerate/sparse
    # pages whose own ink can't calibrate anything.
    doc_units: dict = Field(default_factory=dict)
    math_depth_limit: int | None = None
    # Size-class split from the page's own largest relative size gap
    # (0.0 = unset → legacy ratios). Body vs small script classes.
    profile_body_size: float = 0.0
    profile_small_size: float = 0.0
    profile_size_method: str = ""
    # Indent/col-snap steps from the page's own marker columns
    # (0.0 = unset → legacy 15.0/12.0).
    profile_indent_step: float = 0.0
    profile_col_snap: float = 0.0
    profile_indent_method: str = ""
    # Stashed page furniture (header/footer/rail blocks, section-tagged).
    # Persisted with the canonical layout, never emitted to the book:
    # chrome is kept, but it is not lesson content and ships nowhere.
    chrome: list[Block] = Field(default_factory=list)
    # Tree-miss ledger (per-page, filled by emit): (bbox, head-text) for
    # every equation line the tree could not assemble. Raw-text fallback
    # keeps the page rendering; this list keeps the miss visible.
    tree_misses: list = Field(default_factory=list)
    ocr_region_outcomes: list[dict] = Field(default_factory=list)
    resource_failures: list[dict] = Field(default_factory=list)

    def blocks_in_order(self) -> list[Block]:
        return [b for c in self.columns for b in c.blocks]

    @property
    def verdict(self) -> str:
        if any(f.severity == "fail" for f in self.findings):
            return "fail"
        if any(f.severity == "degraded" for f in self.findings):
            return "degraded"
        return "pass"
