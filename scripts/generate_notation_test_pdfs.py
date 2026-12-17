"""Generate deterministic, controlled PDF scenarios from a JSON suite.

The suite describes only PDF construction. Expected semantic results belong in a
separate test-oracle file and are never read by this generator or embedded in a
PDF. Coordinates are PDF points in the unrotated page coordinate space; text
positions use baselines.

Usage:
    python scripts/generate_notation_test_pdfs.py \
        --input tests/fixtures/notation_pdf_generator/controlled_suite.json \
        --output-dir /tmp/notation-pdfs
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import tempfile
from pathlib import Path
from typing import Annotated, Literal, TypeAlias

import pymupdf
from pydantic import BaseModel, ConfigDict, Field, model_validator

GENERATOR_VERSION = "1.1.0"
_FIXED_PDF_DATE = "D:20000101000000Z"
_CASE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


class SpecModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class RGB(SpecModel):
    red: float = Field(ge=0, le=1)
    green: float = Field(ge=0, le=1)
    blue: float = Field(ge=0, le=1)

    def as_tuple(self) -> tuple[float, float, float]:
        return (self.red, self.green, self.blue)


class MorphSpec(SpecModel):
    """Optional affine transform around a fixed page-space point.

    Matrix values follow PyMuPDF's Matrix(a, b, c, d, e, f) convention.
    """

    fixpoint: tuple[float, float]
    matrix: tuple[float, float, float, float, float, float]

    @model_validator(mode="after")
    def validate_matrix(self) -> MorphSpec:
        a, b, c, d, _e, _f = self.matrix
        if abs(a * d - b * c) < 1e-9:
            raise ValueError("morph matrix must have a non-zero linear determinant")
        return self


class MetadataSpec(SpecModel):
    title: str = ""
    author: str = ""
    subject: str = ""
    keywords: str = ""


class TextSpec(SpecModel):
    kind: Literal["text"]
    element_id: str = Field(min_length=1)
    text: str
    x: float
    y: float
    font: str = "helv"
    fontfile: str | None = None
    fontsize: float = Field(default=11, gt=0, le=512)
    color: RGB = RGB(red=0, green=0, blue=0)
    rotate: Literal[0, 90, 180, 270] = 0
    render_mode: int = Field(default=0, ge=0, le=7)
    overlay: bool = True
    stroke_opacity: float = Field(default=1, ge=0, le=1)
    fill_opacity: float = Field(default=1, ge=0, le=1)
    morph: MorphSpec | None = None


class TextBoxSpec(SpecModel):
    kind: Literal["textbox"]
    element_id: str = Field(min_length=1)
    text: str
    rect: tuple[float, float, float, float]
    font: str = "helv"
    fontfile: str | None = None
    fontsize: float = Field(default=11, gt=0, le=512)
    lineheight: float | None = Field(default=None, gt=0)
    color: RGB = RGB(red=0, green=0, blue=0)
    align: Literal["left", "center", "right", "justify"] = "left"
    rotate: Literal[0, 90, 180, 270] = 0
    render_mode: int = Field(default=0, ge=0, le=7)
    overlay: bool = True
    stroke_opacity: float = Field(default=1, ge=0, le=1)
    fill_opacity: float = Field(default=1, ge=0, le=1)
    morph: MorphSpec | None = None

    @model_validator(mode="after")
    def validate_rect(self) -> TextBoxSpec:
        x0, y0, x1, y1 = self.rect
        if x1 <= x0 or y1 <= y0:
            raise ValueError("textbox rect must have positive width and height")
        return self


class GlyphPlacement(SpecModel):
    text: str = Field(min_length=1)
    x: float
    y: float
    fontsize: float | None = Field(default=None, gt=0, le=512)
    font: str | None = None
    color: RGB | None = None
    rotate: Literal[0, 90, 180, 270] | None = None


class GlyphRunSpec(SpecModel):
    kind: Literal["glyphs"]
    element_id: str = Field(min_length=1)
    glyphs: list[GlyphPlacement] = Field(min_length=1)
    font: str = "helv"
    fontfile: str | None = None
    fontsize: float = Field(default=11, gt=0, le=512)
    color: RGB = RGB(red=0, green=0, blue=0)
    rotate: Literal[0, 90, 180, 270] = 0
    render_mode: int = Field(default=0, ge=0, le=7)
    overlay: bool = True
    stroke_opacity: float = Field(default=1, ge=0, le=1)
    fill_opacity: float = Field(default=1, ge=0, le=1)
    morph: MorphSpec | None = None


class InlineTextRun(SpecModel):
    """One inline run in a single HTML text line; shift is in PDF points."""

    text: str = Field(min_length=1)
    baseline_shift: float = 0
    fontsize: float | None = Field(default=None, gt=0, le=512)


class InlineTextSpec(SpecModel):
    """Constrained inline text for controlled same-provider-line geometry tests."""

    kind: Literal["inline_text"]
    element_id: str = Field(min_length=1)
    rect: tuple[float, float, float, float]
    runs: list[InlineTextRun] = Field(min_length=1)
    fontsize: float = Field(default=11, gt=0, le=512)
    overlay: bool = True

    @model_validator(mode="after")
    def validate_rect(self) -> InlineTextSpec:
        x0, y0, x1, y1 = self.rect
        if x1 <= x0 or y1 <= y0:
            raise ValueError("inline text rect must have positive width and height")
        return self


class LineSpec(SpecModel):
    kind: Literal["line"]
    element_id: str = Field(min_length=1)
    p1: tuple[float, float]
    p2: tuple[float, float]
    color: RGB = RGB(red=0, green=0, blue=0)
    width: float = Field(default=1, gt=0, le=100)
    dashes: str | None = None
    line_cap: Literal[0, 1, 2] = 0
    line_join: Literal[0, 1, 2] = 0
    overlay: bool = True
    stroke_opacity: float = Field(default=1, ge=0, le=1)
    morph: MorphSpec | None = None


class RectSpec(SpecModel):
    kind: Literal["rect"]
    element_id: str = Field(min_length=1)
    rect: tuple[float, float, float, float]
    color: RGB | None = RGB(red=0, green=0, blue=0)
    fill: RGB | None = None
    width: float = Field(default=1, gt=0, le=100)
    radius: float | None = Field(default=None, ge=0)
    overlay: bool = True
    stroke_opacity: float = Field(default=1, ge=0, le=1)
    fill_opacity: float = Field(default=1, ge=0, le=1)
    morph: MorphSpec | None = None

    @model_validator(mode="after")
    def validate_rect(self) -> RectSpec:
        x0, y0, x1, y1 = self.rect
        if x1 <= x0 or y1 <= y0:
            raise ValueError("rect must have positive width and height")
        return self


class CircleSpec(SpecModel):
    kind: Literal["circle"]
    element_id: str = Field(min_length=1)
    center: tuple[float, float]
    radius: float = Field(gt=0)
    color: RGB | None = RGB(red=0, green=0, blue=0)
    fill: RGB | None = None
    width: float = Field(default=1, gt=0, le=100)
    overlay: bool = True
    stroke_opacity: float = Field(default=1, ge=0, le=1)
    fill_opacity: float = Field(default=1, ge=0, le=1)
    morph: MorphSpec | None = None


class PolylineSpec(SpecModel):
    kind: Literal["polyline"]
    element_id: str = Field(min_length=1)
    points: list[tuple[float, float]] = Field(min_length=2)
    color: RGB = RGB(red=0, green=0, blue=0)
    fill: RGB | None = None
    width: float = Field(default=1, gt=0, le=100)
    close_path: bool = False
    overlay: bool = True
    stroke_opacity: float = Field(default=1, ge=0, le=1)
    fill_opacity: float = Field(default=1, ge=0, le=1)
    morph: MorphSpec | None = None


class PdfPageSpec(SpecModel):
    """Import one vector/text-preserving page from a PDF resource."""

    kind: Literal["pdf_page"]
    element_id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    page_index: int = Field(default=0, ge=0)
    rect: tuple[float, float, float, float]
    crop_to_content: bool = False
    crop_margin: float = Field(default=12, ge=0, le=100)

    @model_validator(mode="after")
    def validate_rect(self) -> PdfPageSpec:
        x0, y0, x1, y1 = self.rect
        if x1 <= x0 or y1 <= y0:
            raise ValueError("PDF page destination rect must have positive width and height")
        return self


class ImageSpec(SpecModel):
    kind: Literal["image"]
    element_id: str = Field(min_length=1)
    path: str = Field(min_length=1)
    rect: tuple[float, float, float, float]
    keep_proportion: bool = True
    rotate: Literal[0, 90, 180, 270] = 0
    overlay: bool = True

    @model_validator(mode="after")
    def validate_rect(self) -> ImageSpec:
        x0, y0, x1, y1 = self.rect
        if x1 <= x0 or y1 <= y0:
            raise ValueError("image rect must have positive width and height")
        return self


class ClipSpec(SpecModel):
    """A polygon clip scope around a sequence of child elements.

    Coordinates use the generator's unrotated, top-left page coordinate space.
    The scope is represented as PDF graphics-state operators, not as an image
    mask or a post-render crop.
    """

    kind: Literal["clip"]
    element_id: str = Field(min_length=1)
    path: list[tuple[float, float]] = Field(min_length=3)
    children: list["ElementSpec"] = Field(min_length=1)
    fill_rule: Literal["nonzero", "evenodd"] = "nonzero"

    @model_validator(mode="after")
    def validate_path(self) -> ClipSpec:
        if len(set(self.path)) < 3:
            raise ValueError("clip path must contain at least three distinct points")
        return self


class TransparencyGroupSpec(SpecModel):
    """A nested PDF transparency-group Form XObject."""

    kind: Literal["transparency_group"]
    element_id: str = Field(min_length=1)
    children: list["ElementSpec"] = Field(min_length=1)
    isolated: bool = True
    knockout: bool = False
    overlay: bool = True


ElementSpec: TypeAlias = Annotated[
    TextSpec | TextBoxSpec | GlyphRunSpec | InlineTextSpec | LineSpec | RectSpec | CircleSpec | PolylineSpec | ImageSpec | PdfPageSpec | ClipSpec | TransparencyGroupSpec,
    Field(discriminator="kind"),
]

ClipSpec.model_rebuild()
TransparencyGroupSpec.model_rebuild()


class PageSpec(SpecModel):
    width: float = Field(default=612, gt=0, le=14400)
    height: float = Field(default=792, gt=0, le=14400)
    rotation: Literal[0, 90, 180, 270] = 0
    background: RGB | None = None
    cropbox: tuple[float, float, float, float] | None = None
    elements: list[ElementSpec] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_element_ids(self) -> PageSpec:
        if self.cropbox is not None:
            x0, y0, x1, y1 = self.cropbox
            if x0 < 0 or y0 < 0 or x1 > self.width or y1 > self.height or x1 <= x0 or y1 <= y0:
                raise ValueError("cropbox must be a positive rectangle inside the media box")
        element_ids: list[str] = []
        pending = list(self.elements)
        while pending:
            element = pending.pop()
            element_ids.append(element.element_id)
            if isinstance(element, (ClipSpec, TransparencyGroupSpec)):
                pending.extend(element.children)
        if len(element_ids) != len(set(element_ids)):
            raise ValueError("element_id values must be unique within a page, including nested elements")
        return self


class CaseSpec(SpecModel):
    case_id: str = Field(min_length=1, max_length=80)
    description: str = ""
    metadata: MetadataSpec = MetadataSpec()
    pages: list[PageSpec] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_case_id(self) -> CaseSpec:
        if not _CASE_ID_RE.fullmatch(self.case_id):
            raise ValueError("case_id may contain only letters, digits, dot, underscore and hyphen")
        return self


class PdfSuite(SpecModel):
    schema_version: Literal["1.0", "1.1", "1.2"]
    suite_id: str = Field(min_length=1, max_length=100)
    cases: list[CaseSpec] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_unique_case_ids(self) -> PdfSuite:
        ids = [case.case_id for case in self.cases]
        if len(ids) != len(set(ids)):
            raise ValueError("case_id values must be unique within a suite")
        if self.schema_version == "1.0":
            pending = [
                element
                for case in self.cases
                for page in case.pages
                for element in page.elements
            ]
            while pending:
                element = pending.pop()
                if isinstance(element, (ClipSpec, TransparencyGroupSpec)):
                    raise ValueError(
                        "clip and transparency_group elements require schema_version 1.1"
                    )
        return self


class RenderedElement(SpecModel):
    element_id: str
    kind: str
    status: Literal["rendered", "textbox_overflow"]
    remaining_height: float | None = None
    children: list["RenderedElement"] = Field(default_factory=list)


RenderedElement.model_rebuild()


class PageGenerationRecord(SpecModel):
    page_number: int
    rotation: int
    elements: list[RenderedElement]


class CaseGenerationRecord(SpecModel):
    case_id: str
    pdf_path: str
    pdf_sha256: str
    byte_size: int
    page_count: int
    font_names: list[str]
    font_files: list[dict[str, str]]
    pages: list[PageGenerationRecord]


class GenerationManifest(SpecModel):
    manifest_version: Literal["1.0"] = "1.0"
    generator_version: str = GENERATOR_VERSION
    suite_id: str
    input_sha256: str
    python_version: str
    pymupdf_version: str
    mupdf_version: str
    cases: list[CaseGenerationRecord]


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _json_without_non_finite(raw: str) -> object:
    def reject(value: str) -> None:
        raise ValueError(f"non-standard JSON numeric constant is not allowed: {value}")

    return json.loads(raw, parse_constant=reject)


def _resource_path(base_directory: Path, value: str) -> Path:
    candidate = (base_directory / value).resolve()
    base = base_directory.resolve()
    if not candidate.is_relative_to(base):
        raise ValueError(f"resource path must remain inside suite directory: {value}")
    if not candidate.is_file():
        raise FileNotFoundError(f"resource file does not exist: {value}")
    return candidate


def _font_kwargs(font: str, fontfile: str | None, base: Path) -> dict[str, str]:
    kwargs = {"fontname": font}
    if fontfile is not None:
        kwargs["fontfile"] = str(_resource_path(base, fontfile))
    return kwargs


def _morph(value: MorphSpec | None) -> tuple[pymupdf.Point, pymupdf.Matrix] | None:
    if value is None:
        return None
    return (pymupdf.Point(value.fixpoint), pymupdf.Matrix(*value.matrix))


def _add_content_stream(document: pymupdf.Document, content: bytes) -> int:
    xref = document.get_new_xref()
    document.update_object(xref, "<< >>")
    document.update_stream(xref, content)
    return xref


def _wrap_content_range(
    page: pymupdf.Page,
    *,
    start: int,
    end: int,
    prefix: bytes,
    suffix: bytes,
) -> None:
    contents = page.get_contents()
    if end <= start:
        return
    if start < 0 or end > len(contents):
        raise ValueError("generated content-stream range is invalid")
    document = page.parent
    prefix_xref = _add_content_stream(document, prefix)
    suffix_xref = _add_content_stream(document, suffix)
    wrapped = [
        *contents[:start],
        prefix_xref,
        *contents[start:end],
        suffix_xref,
        *contents[end:],
    ]
    document.xref_set_key(
        page.xref,
        "Contents",
        "[" + " ".join(f"{xref} 0 R" for xref in wrapped) + "]",
    )


def _draw_clip(
    page: pymupdf.Page,
    element: ClipSpec,
    base_directory: Path,
) -> RenderedElement:
    start = len(page.get_contents())
    rendered_children = [
        _draw_element(page, child, base_directory)
        for child in element.children
    ]
    end = len(page.get_contents())
    if end > start:
        operators: list[str] = []
        for index, (x, y) in enumerate(element.path):
            pdf_y = page.rect.height - y
            operators.append(
                f"{x:.6f} {pdf_y:.6f} {'m' if index == 0 else 'l'}"
            )
        operators.append("h")
        operators.append("W*" if element.fill_rule == "evenodd" else "W")
        operators.append("n")
        _wrap_content_range(
            page,
            start=start,
            end=end,
            prefix=("q\n" + "\n".join(operators) + "\n").encode("ascii"),
            suffix=b"Q\n",
        )
    return RenderedElement(
        element_id=element.element_id,
        kind=element.kind,
        status="rendered",
        children=rendered_children,
    )


def _draw_transparency_group(
    page: pymupdf.Page,
    element: TransparencyGroupSpec,
    base_directory: Path,
) -> RenderedElement:
    source_document = pymupdf.open()
    try:
        source_page = source_document.new_page(
            width=page.rect.width,
            height=page.rect.height,
        )
        rendered_children = [
            _draw_element(source_page, child, base_directory)
            for child in element.children
        ]
        form_xref = page.show_pdf_page(
            page.rect,
            source_document,
            0,
            overlay=element.overlay,
        )
        isolated = "true" if element.isolated else "false"
        knockout = "true" if element.knockout else "false"
        page.parent.xref_set_key(
            form_xref,
            "Group",
            f"<< /S /Transparency /CS /DeviceRGB /I {isolated} /K {knockout} >>",
        )
    finally:
        source_document.close()
    return RenderedElement(
        element_id=element.element_id,
        kind=element.kind,
        status="rendered",
        children=rendered_children,
    )


def _draw_element(
    page: pymupdf.Page,
    element: ElementSpec,
    base_directory: Path,
) -> RenderedElement:
    if isinstance(element, ClipSpec):
        return _draw_clip(page, element, base_directory)

    if isinstance(element, TransparencyGroupSpec):
        return _draw_transparency_group(page, element, base_directory)

    if isinstance(element, TextSpec):
        page.insert_text(
            (element.x, element.y), element.text,
            fontsize=element.fontsize,
            color=element.color.as_tuple(),
            rotate=element.rotate,
            render_mode=element.render_mode,
            overlay=element.overlay,
            stroke_opacity=element.stroke_opacity,
            fill_opacity=element.fill_opacity,
            morph=_morph(element.morph),
            **_font_kwargs(element.font, element.fontfile, base_directory),
        )
        return RenderedElement(element_id=element.element_id, kind=element.kind, status="rendered")

    if isinstance(element, TextBoxSpec):
        align = {"left": 0, "center": 1, "right": 2, "justify": 3}[element.align]
        remaining = page.insert_textbox(
            pymupdf.Rect(element.rect), element.text,
            fontsize=element.fontsize,
            lineheight=element.lineheight,
            color=element.color.as_tuple(),
            align=align,
            rotate=element.rotate,
            render_mode=element.render_mode,
            overlay=element.overlay,
            stroke_opacity=element.stroke_opacity,
            fill_opacity=element.fill_opacity,
            morph=_morph(element.morph),
            **_font_kwargs(element.font, element.fontfile, base_directory),
        )
        status: Literal["rendered", "textbox_overflow"] = (
            "textbox_overflow" if remaining < 0 else "rendered"
        )
        return RenderedElement(
            element_id=element.element_id,
            kind=element.kind,
            status=status,
            remaining_height=round(float(remaining), 4),
        )

    if isinstance(element, GlyphRunSpec):
        for glyph in element.glyphs:
            page.insert_text(
                (glyph.x, glyph.y), glyph.text,
                fontsize=glyph.fontsize or element.fontsize,
                color=(glyph.color or element.color).as_tuple(),
                rotate=glyph.rotate if glyph.rotate is not None else element.rotate,
                render_mode=element.render_mode,
                overlay=element.overlay,
                stroke_opacity=element.stroke_opacity,
                fill_opacity=element.fill_opacity,
                morph=_morph(element.morph),
                **_font_kwargs(glyph.font or element.font, element.fontfile, base_directory),
            )
        return RenderedElement(element_id=element.element_id, kind=element.kind, status="rendered")

    if isinstance(element, InlineTextSpec):
        import html

        runs = []
        for run in element.runs:
            styles = []
            if run.fontsize is not None:
                styles.append(f"font-size:{run.fontsize:g}pt")
            if run.baseline_shift:
                styles.append(f"vertical-align:{run.baseline_shift:g}pt")
            style = f' style="{";".join(styles)}"' if styles else ""
            runs.append(f"<span{style}>{html.escape(run.text)}</span>")
        markup = (
            f'<p style="font-size:{element.fontsize:g}pt; margin:0; padding:0">'
            + "".join(runs)
            + "</p>"
        )
        page.insert_htmlbox(
            pymupdf.Rect(element.rect), markup, overlay=element.overlay
        )
        return RenderedElement(
            element_id=element.element_id, kind=element.kind, status="rendered"
        )

    if isinstance(element, LineSpec):
        page.draw_line(
            element.p1, element.p2,
            color=element.color.as_tuple(), width=element.width,
            dashes=element.dashes, lineCap=element.line_cap, lineJoin=element.line_join,
            overlay=element.overlay, stroke_opacity=element.stroke_opacity,
            morph=_morph(element.morph),
        )
        return RenderedElement(element_id=element.element_id, kind=element.kind, status="rendered")

    if isinstance(element, RectSpec):
        kwargs: dict[str, object] = {
            "color": element.color.as_tuple() if element.color else None,
            "fill": element.fill.as_tuple() if element.fill else None,
            "width": element.width,
            "overlay": element.overlay,
            "stroke_opacity": element.stroke_opacity,
            "fill_opacity": element.fill_opacity,
            "morph": _morph(element.morph),
        }
        if element.radius is not None:
            kwargs["radius"] = element.radius
        page.draw_rect(pymupdf.Rect(element.rect), **kwargs)
        return RenderedElement(element_id=element.element_id, kind=element.kind, status="rendered")

    if isinstance(element, CircleSpec):
        page.draw_circle(
            element.center, element.radius,
            color=element.color.as_tuple() if element.color else None,
            fill=element.fill.as_tuple() if element.fill else None,
            width=element.width, overlay=element.overlay,
            stroke_opacity=element.stroke_opacity, fill_opacity=element.fill_opacity,
            morph=_morph(element.morph),
        )
        return RenderedElement(element_id=element.element_id, kind=element.kind, status="rendered")

    if isinstance(element, PolylineSpec):
        page.draw_polyline(
            element.points,
            color=element.color.as_tuple(),
            fill=element.fill.as_tuple() if element.fill else None,
            width=element.width,
            closePath=element.close_path,
            overlay=element.overlay,
            stroke_opacity=element.stroke_opacity,
            fill_opacity=element.fill_opacity,
            morph=_morph(element.morph),
        )
        return RenderedElement(element_id=element.element_id, kind=element.kind, status="rendered")

    if isinstance(element, PdfPageSpec):
        source_path = _resource_path(base_directory, element.path)
        with pymupdf.open(source_path) as source_document:
            if element.page_index >= source_document.page_count:
                raise ValueError(
                    f"PDF page index {element.page_index} is outside "
                    f"{element.path} (page_count={source_document.page_count})"
                )
            source_page = source_document.load_page(element.page_index)
            if element.crop_to_content:
                content_rects = [
                    pymupdf.Rect(block[:4])
                    for block in source_page.get_text("blocks")
                    if len(block) >= 5 and str(block[4]).strip()
                ]
                content_rects.extend(
                    pymupdf.Rect(drawing["rect"])
                    for drawing in source_page.get_drawings()
                    if not pymupdf.Rect(drawing["rect"]).is_empty
                )
                if not content_rects:
                    raise ValueError(
                        f"cannot crop {element.path} page {element.page_index}: "
                        "no text or vector drawing content was found"
                    )
                content_bounds = content_rects[0]
                for content_rect in content_rects[1:]:
                    content_bounds |= content_rect
                content_bounds = pymupdf.Rect(
                    content_bounds.x0 - element.crop_margin,
                    content_bounds.y0 - element.crop_margin,
                    content_bounds.x1 + element.crop_margin,
                    content_bounds.y1 + element.crop_margin,
                )
                content_bounds &= source_page.rect
                if content_bounds.is_empty or not content_bounds.is_valid:
                    raise ValueError(
                        f"computed content crop is invalid for {element.path} "
                        f"page {element.page_index}"
                    )
                source_page.set_cropbox(content_bounds)
            page.show_pdf_page(
                pymupdf.Rect(element.rect),
                source_document,
                element.page_index,
                keep_proportion=True,
                overlay=True,
            )
        return RenderedElement(
            element_id=element.element_id, kind=element.kind, status="rendered"
        )

    if isinstance(element, ImageSpec):
        image_path = _resource_path(base_directory, element.path)
        page.insert_image(
            pymupdf.Rect(element.rect), filename=str(image_path),
            keep_proportion=element.keep_proportion,
            rotate=element.rotate,
            overlay=element.overlay,
        )
        return RenderedElement(element_id=element.element_id, kind=element.kind, status="rendered")

    raise TypeError(f"unsupported element model: {type(element).__name__}")


def _walk_elements(elements: list[ElementSpec]) -> list[ElementSpec]:
    ordered: list[ElementSpec] = []
    pending = list(reversed(elements))
    while pending:
        element = pending.pop()
        ordered.append(element)
        if isinstance(element, (ClipSpec, TransparencyGroupSpec)):
            pending.extend(reversed(element.children))
    return ordered


def _font_names(case: CaseSpec) -> list[str]:
    names: set[str] = set()
    for page in case.pages:
        for element in _walk_elements(page.elements):
            if isinstance(element, InlineTextSpec):
                names.add("helv")
            if isinstance(element, (TextSpec, TextBoxSpec, GlyphRunSpec)):
                names.add(element.font)
                if isinstance(element, GlyphRunSpec):
                    names.update(glyph.font for glyph in element.glyphs if glyph.font)
    return sorted(names)


def _font_file_records(case: CaseSpec, base_directory: Path) -> list[dict[str, str]]:
    paths: set[str] = set()
    for page in case.pages:
        for element in _walk_elements(page.elements):
            if isinstance(element, (TextSpec, TextBoxSpec, GlyphRunSpec)) and element.fontfile:
                paths.add(element.fontfile)
    return [
        {"path": name, "sha256": _sha256_file(_resource_path(base_directory, name))}
        for name in sorted(paths)
    ]


def _render_case(
    case: CaseSpec,
    *,
    base_directory: Path,
    output_path: Path,
) -> list[PageGenerationRecord]:
    page_records: list[PageGenerationRecord] = []
    document = pymupdf.open()
    try:
        document.set_metadata({
            "title": case.metadata.title or case.case_id,
            "author": case.metadata.author,
            "subject": case.metadata.subject,
            "keywords": case.metadata.keywords,
            "creator": f"learning-platform-notation-pdf-generator/{GENERATOR_VERSION}",
            "producer": f"PyMuPDF/{pymupdf.VersionBind}",
            "creationDate": _FIXED_PDF_DATE,
            "modDate": _FIXED_PDF_DATE,
            "trapped": "False",
        })
        for page_number, page_spec in enumerate(case.pages, start=1):
            page = document.new_page(width=page_spec.width, height=page_spec.height)
            if page_spec.background is not None:
                page.draw_rect(
                    page.rect, color=None, fill=page_spec.background.as_tuple(),
                    overlay=False,
                )
            rendered = [
                _draw_element(page, element, base_directory)
                for element in page_spec.elements
            ]
            if page_spec.cropbox is not None:
                page.set_cropbox(pymupdf.Rect(page_spec.cropbox))
            if page_spec.rotation:
                page.set_rotation(page_spec.rotation)
            page_records.append(PageGenerationRecord(
                page_number=page_number,
                rotation=page_spec.rotation,
                elements=rendered,
            ))
        document.save(
            str(output_path), garbage=4, clean=1, deflate=1, no_new_id=1,
        )
    finally:
        document.close()
    return page_records


def generate_suite(
    input_path: str | Path,
    output_directory: str | Path,
    *,
    overwrite: bool = False,
) -> GenerationManifest:
    """Validate a JSON suite, generate its PDFs, and write a non-oracle manifest.

    All PDFs are rendered in a private staging directory first. The completed
    suite and manifest are then published as one rollback-capable file set; a
    failed render leaves existing outputs untouched.
    """
    source_path = Path(input_path).resolve()
    output_dir = Path(output_directory).resolve()
    if not source_path.is_file():
        raise FileNotFoundError(source_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    raw = source_path.read_bytes()
    parsed = _json_without_non_finite(raw.decode("utf-8"))
    suite = PdfSuite.model_validate(parsed)
    output_paths = [output_dir / f"{case.case_id}.pdf" for case in suite.cases]
    manifest_path = output_dir / "generation_manifest.json"
    existing = [
        path for path in [*output_paths, manifest_path]
        if path.exists() or path.is_symlink()
    ]
    if existing and not overwrite:
        raise FileExistsError(
            "refusing to overwrite existing generated artifact(s): "
            + ", ".join(str(path) for path in existing)
        )

    with tempfile.TemporaryDirectory(prefix=".notation-suite-", dir=output_dir) as staging_name:
        staging = Path(staging_name)
        staged_paths = [staging / path.name for path in output_paths]
        records: list[CaseGenerationRecord] = []
        base_directory = source_path.parent

        for case, staged_path, output_path in zip(
            suite.cases, staged_paths, output_paths, strict=True,
        ):
            page_records = _render_case(
                case, base_directory=base_directory, output_path=staged_path,
            )
            records.append(CaseGenerationRecord(
                case_id=case.case_id,
                pdf_path=output_path.name,
                pdf_sha256=_sha256_file(staged_path),
                byte_size=staged_path.stat().st_size,
                page_count=len(case.pages),
                font_names=_font_names(case),
                font_files=_font_file_records(case, base_directory),
                pages=page_records,
            ))

        manifest = GenerationManifest(
            suite_id=suite.suite_id,
            input_sha256=hashlib.sha256(raw).hexdigest(),
            python_version=platform.python_version(),
            pymupdf_version=str(pymupdf.VersionBind),
            mupdf_version=str(pymupdf.VersionFitz),
            cases=records,
        )
        staged_manifest = staging / manifest_path.name
        staged_manifest.write_text(
            json.dumps(
                manifest.model_dump(mode="json"),
                ensure_ascii=False,
                sort_keys=True,
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )

        backup_directory = staging / "backups"
        backup_directory.mkdir()
        backups: dict[Path, Path] = {}
        published: list[Path] = []
        publish_items = [*zip(staged_paths, output_paths, strict=True), (staged_manifest, manifest_path)]
        try:
            for staged_path, target_path in publish_items:
                if target_path.exists() or target_path.is_symlink():
                    if not overwrite:
                        raise FileExistsError(target_path)
                    backup_path = backup_directory / target_path.name
                    os.replace(target_path, backup_path)
                    backups[target_path] = backup_path
                os.replace(staged_path, target_path)
                published.append(target_path)
        except BaseException:
            for target_path in reversed(published):
                target_path.unlink(missing_ok=True)
            for target_path, backup_path in backups.items():
                if backup_path.exists():
                    os.replace(backup_path, target_path)
            raise

    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="JSON suite definition")
    parser.add_argument("--output-dir", type=Path, required=True, help="directory for generated PDFs")
    parser.add_argument("--overwrite", action="store_true", help="replace existing PDFs and manifest")
    parser.add_argument(
        "--schema-output", type=Path,
        help="write the JSON Schema generated from the Pydantic input contract",
    )
    args = parser.parse_args(argv)
    if args.schema_output is not None:
        args.schema_output.parent.mkdir(parents=True, exist_ok=True)
        args.schema_output.write_text(
            json.dumps(PdfSuite.model_json_schema(), ensure_ascii=False, sort_keys=True, indent=2)
            + "\n",
            encoding="utf-8",
        )
    manifest = generate_suite(args.input, args.output_dir, overwrite=args.overwrite)
    print(f"generated_cases={len(manifest.cases)} output_dir={args.output_dir}")
    for case in manifest.cases:
        print(f"{case.case_id}: pages={case.page_count} sha256={case.pdf_sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
