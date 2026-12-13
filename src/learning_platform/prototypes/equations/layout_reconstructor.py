"""Experimental geometric candidate extraction from PDF character observations."""
from __future__ import annotations
from statistics import median
from learning_platform.prototypes.equations.models import PageObservation
from learning_platform.prototypes.equations.reconstruction_models import GeometricRelationCandidate, GeometryReconstruction, GlyphBox

class GeometryReconstructor:
    """Extract glyph geometry and explicit spatial relation candidates.

    Candidates are evidence hypotheses, not asserted semantic structure.
    Thresholds are experiment parameters to measure against paired source.
    """
    def reconstruct(self, entry_id: str, page: PageObservation) -> GeometryReconstruction:
        glyphs: list[GlyphBox] = []
        for block in page.blocks:
            for line in block.lines:
                for span in line.spans:
                    for character in span.characters:
                        if character.bbox is not None:
                            glyphs.append(GlyphBox(value=character.value, bbox=character.bbox,
                                origin=character.origin, font=span.font, font_size=span.size,
                                block_index=block.index, line_index=line.index,
                                span_index=span.index, character_index=character.index))
        candidates: list[GeometricRelationCandidate] = []
        for drawing in page.drawings:
            if drawing.bbox is None:
                continue
            x0, y0, x1, y1 = drawing.bbox
            width, height = x1 - x0, y1 - y0
            if width > 0 and height >= 0 and height / width <= 0.035:
                targets = tuple(i for i, glyph in enumerate(glyphs)
                    if glyph.bbox[2] >= x0 and glyph.bbox[0] <= x1
                    and (glyph.bbox[3] <= y0 or glyph.bbox[1] >= y1))
                candidates.append(GeometricRelationCandidate(relation="fraction_bar",
                    source_glyph_indices=(), target_glyph_indices=targets,
                    evidence=(f"pdf-drawing-index:{drawing.index}", f"drawing-bbox:{drawing.bbox}",
                              "thin-horizontal-painted-primitive"), confidence=0.5))
        groups: dict[tuple[int, int], list[tuple[int, GlyphBox]]] = {}
        for index, glyph in enumerate(glyphs):
            groups.setdefault((glyph.block_index, glyph.line_index), []).append((index, glyph))
        for key, members in groups.items():
            sizes = [g.font_size for _, g in members if g.font_size and g.font_size > 0]
            if not sizes:
                continue
            base_size = median(sizes)
            origins = [g.origin[1] for _, g in members if g.origin is not None and g.font_size == base_size]
            if not origins:
                continue
            baseline = median(origins)
            for index, glyph in members:
                if glyph.origin is None or glyph.font_size is None or glyph.font_size >= base_size:
                    continue
                delta = glyph.origin[1] - baseline
                if delta < -base_size * 0.12:
                    relation = "superscript"
                elif delta > base_size * 0.12:
                    relation = "subscript"
                else:
                    continue
                candidates.append(GeometricRelationCandidate(relation=relation,
                    source_glyph_indices=(index,), evidence=(f"line-group:{key}",
                    f"origin-y-delta:{delta:.4f}", f"font-size:{glyph.font_size}",
                    f"reference-font-size:{base_size}"), confidence=0.5))
        for index, glyph in enumerate(glyphs):
            if glyph.value in {"√", "∛", "∜"}:
                candidates.append(GeometricRelationCandidate(relation="radical_sign",
                    source_glyph_indices=(index,), evidence=("observed-radical-glyph", f"glyph:{glyph.value}"),
                    confidence=0.9))
        return GeometryReconstruction(entry_id=entry_id, page_index=page.page_index,
            glyphs=tuple(glyphs), candidates=tuple(candidates),
            diagnostics=("Candidates are spatial evidence, not validated mathematical attachments.",
                         "Vector rules may appear as drawings or font glyphs depending on the PDF producer."))
