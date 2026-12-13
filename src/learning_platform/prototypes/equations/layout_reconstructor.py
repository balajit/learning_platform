"""Build two-dimensional glyph groups and operand-ownership hypotheses.

The experiment uses visual grouping cues analogous to human reading: shared
alignment, enclosure, relative scale, adjacency, and spatial separation. These
are still hypotheses; the paired LaTeX source is the evaluation oracle.
"""
from __future__ import annotations

from collections import defaultdict
from statistics import median

from learning_platform.prototypes.equations.models import PageObservation
from learning_platform.prototypes.equations.reconstruction_models import (
    GeometricRelationCandidate,
    GeometryReconstruction,
    GlyphBox,
    LayoutRelation,
)


def _bbox(glyph: GlyphBox) -> tuple[float, float, float, float]:
    if glyph.bbox is None:
        raise ValueError("geometric operation requires a positioned glyph")
    return glyph.bbox


def _overlaps_x(glyph: GlyphBox, left: float, right: float) -> bool:
    return glyph.bbox is not None and glyph.bbox[2] >= left and glyph.bbox[0] <= right


def _line_groups(glyphs: list[GlyphBox]) -> dict[tuple[int, int], list[int]]:
    groups: dict[tuple[int, int], list[int]] = defaultdict(list)
    for index, glyph in enumerate(glyphs):
        groups[(glyph.block_index, glyph.line_index)].append(index)
    return dict(groups)


class GeometryReconstructor:
    """Extract glyph geometry, visual groups and tentative structural relations."""

    def reconstruct(self, entry_id: str, page: PageObservation) -> GeometryReconstruction:
        glyphs: list[GlyphBox] = []
        input_character_observation_count = sum(
            len(span.characters)
            for block in page.blocks
            for line in block.lines
            for span in line.spans
        )
        for block in page.blocks:
            for line in block.lines:
                for span in line.spans:
                    for character in span.characters:
                        # Preserve every PyMuPDF character observation, including those
                        # for which no usable bounding box was returned.
                        glyphs.append(GlyphBox(
                            value=character.value, bbox=character.bbox,
                            origin=character.origin, font=span.font,
                            font_size=span.size, block_index=block.index,
                            line_index=line.index, span_index=span.index,
                            character_index=character.index,
                        ))

        candidates: list[GeometricRelationCandidate] = []
        relations: list[LayoutRelation] = []
        line_groups = _line_groups(glyphs)

        # A horizontal rule partitions the page into upper/lower visual groups.
        for drawing in page.drawings:
            if drawing.bbox is None:
                continue
            x0, y0, x1, y1 = drawing.bbox
            width, height = x1 - x0, y1 - y0
            if width <= 0 or height < 0 or height / width > 0.035:
                continue
            bar_y = (y0 + y1) / 2
            upper = [
                i for i, glyph in enumerate(glyphs)
                if _overlaps_x(glyph, x0, x1) and glyph.bbox is not None and glyph.bbox[3] <= bar_y
            ]
            lower = [
                i for i, glyph in enumerate(glyphs)
                if _overlaps_x(glyph, x0, x1) and glyph.bbox is not None and glyph.bbox[1] >= bar_y
            ]
            numerator = _nearest_aligned_group(upper, glyphs, bar_y, above=True)
            denominator = _nearest_aligned_group(lower, glyphs, bar_y, above=False)
            targets = tuple(sorted(set(numerator + denominator)))
            candidates.append(GeometricRelationCandidate(
                relation="fraction_bar", source_glyph_indices=(),
                target_glyph_indices=targets,
                evidence=(f"pdf-drawing-index:{drawing.index}",
                          f"drawing-bbox:{drawing.bbox}",
                          "horizontal-rule-separates-upper-and-lower-glyph-groups"),
                confidence=0.55 if numerator and denominator else 0.25,
            ))
            if numerator and denominator:
                relations.append(LayoutRelation(
                    relation="fraction", anchor_glyph_indices=(),
                    operand_groups=(("numerator", tuple(numerator)),
                                    ("denominator", tuple(denominator))),
                    bbox=(x0, min(_bbox(glyphs[i])[1] for i in numerator),
                          x1, max(_bbox(glyphs[i])[3] for i in denominator)),
                    evidence=(f"drawing-index:{drawing.index}",
                              "numerator-and-denominator-selected-by-bar-relative-position",
                              "operand-groups-restricted-to-rule-horizontal-extent"),
                    confidence=0.55,
                ))

        # Scripts are small, vertically displaced groups adjacent to a base.
        for key, indices in line_groups.items():
            sizes = [glyphs[i].font_size for i in indices
                     if glyphs[i].font_size is not None and glyphs[i].font_size > 0]
            if not sizes:
                continue
            reference_size = max(sizes)
            baseline_values = [
                glyphs[i].origin[1] for i in indices
                if glyphs[i].origin is not None
                and glyphs[i].font_size is not None
                and glyphs[i].font_size >= reference_size * 0.92
            ]
            if not baseline_values:
                continue
            baseline = median(baseline_values)
            positioned_indices = [i for i in indices if glyphs[i].bbox is not None]
            ordered = sorted(positioned_indices, key=lambda i: (_bbox(glyphs[i])[0], _bbox(glyphs[i])[1]))
            for position, script_index in enumerate(ordered):
                script = glyphs[script_index]
                if script.font_size is None or script.font_size >= reference_size * 0.92:
                    continue
                if script.bbox is None or script.origin is None:
                    continue
                delta = script.origin[1] - baseline
                relation_type = "superscript" if delta < 0 else "subscript" if delta > 0 else None
                if relation_type is None:
                    continue
                preceding = [
                    i for i in ordered[:position]
                    if glyphs[i].bbox is not None and script.bbox is not None
                    and _bbox(glyphs[i])[2] <= _bbox(script)[0] + reference_size * 0.15
                    and _bbox(script)[0] - _bbox(glyphs[i])[2] <= reference_size * 1.5
                    and glyphs[i].font_size is not None
                    and glyphs[i].font_size >= reference_size * 0.92
                ]
                if not preceding:
                    continue
                base_index = max(preceding, key=lambda i: _bbox(glyphs[i])[2])
                candidates.append(GeometricRelationCandidate(
                    relation=relation_type, source_glyph_indices=(script_index,),
                    target_glyph_indices=(base_index, script_index),
                    evidence=(f"line-group:{key}", f"origin-y-delta:{delta:.4f}",
                              f"relative-font-size:{script.font_size / reference_size:.3f}",
                              "nearest-preceding-base-by-horizontal-adjacency"),
                    confidence=0.45,
                ))
                relations.append(LayoutRelation(
                    relation=relation_type, anchor_glyph_indices=(base_index,),
                    operand_groups=(("base", (base_index,)), ("script", (script_index,))),
                    bbox=(_bbox(glyphs[base_index])[0], min(_bbox(glyphs[base_index])[1], _bbox(script)[1]),
                          _bbox(script)[2], max(_bbox(glyphs[base_index])[3], _bbox(script)[3])),
                    evidence=("smaller-glyph-relative-to-line-scale",
                              "vertical-displacement-from-main-baseline",
                              "nearest-preceding-base-by-horizontal-adjacency"),
                    confidence=0.45,
                ))

        # A visible radical sign anchors a radicand region to its right.
        for index, radical in enumerate(glyphs):
            if radical.value not in {"√", "∛", "∜"}:
                continue
            candidates.append(GeometricRelationCandidate(
                relation="radical_sign", source_glyph_indices=(index,),
                evidence=("observed-radical-glyph", f"glyph:{radical.value}"),
                confidence=0.9,
            ))
            if radical.bbox is None:
                continue
            same_line = line_groups.get((radical.block_index, radical.line_index), [])
            right_side = [
                i for i in same_line
                if glyphs[i].bbox is not None
                and glyphs[i].bbox[0] >= radical.bbox[2] - 0.1
                and glyphs[i].bbox[1] <= radical.bbox[3]
            ]
            if right_side:
                radicand = _radical_operand_group(radical, right_side, glyphs)
                if radicand:
                    relations.append(LayoutRelation(
                        relation="radical", anchor_glyph_indices=(index,),
                        operand_groups=(("radicand", tuple(radicand)),),
                        bbox=(radical.bbox[0], min(_bbox(glyphs[i])[1] for i in radicand),
                              max(_bbox(glyphs[i])[2] for i in radicand),
                              max(radical.bbox[3], max(_bbox(glyphs[i])[3] for i in radicand))),
                        evidence=("visible-radical-glyph", "right-adjacent-glyph-region",
                                  "radicand-region-limited-to-same-extraction-line"),
                        confidence=0.4,
                    ))

        return GeometryReconstruction(
            entry_id=entry_id, page_index=page.page_index,
            glyphs=tuple(glyphs), candidates=tuple(candidates),
            relations=tuple(relations),
            reader_character_observation_count=page.character_count,
            input_character_observation_count=input_character_observation_count,
            preserved_character_observation_count=len(glyphs),
            observation_accounting_complete=(
                page.character_count == input_character_observation_count == len(glyphs)
            ),
            diagnostics=(
                "Layout relations are hypotheses based on alignment, enclosure, relative scale and adjacency.",
                "Operand groups are provisional and must be evaluated against the paired source tree.",
                "PDF text extraction line segmentation may split a visual expression into multiple spans or lines.",
                "All extracted character observations are retained; observations without bounding boxes remain unpositioned and are excluded from geometric grouping.",
            ),
        )


def _nearest_aligned_group(
    candidates: list[int], glyphs: list[GlyphBox], bar_y: float, *, above: bool
) -> list[int]:
    if not candidates:
        return []
    rows: dict[tuple[int, int], list[int]] = defaultdict(list)
    for index in candidates:
        glyph = glyphs[index]
        if glyph.bbox is not None:
            rows[(glyph.block_index, glyph.line_index)].append(index)

    def distance(row: list[int]) -> float:
        positioned = [glyphs[i].bbox for i in row if glyphs[i].bbox is not None]
        if above:
            return bar_y - max(bbox[3] for bbox in positioned if bbox is not None)
        return min(bbox[1] for bbox in positioned if bbox is not None) - bar_y

    selected = min(rows.values(), key=distance)
    return sorted(selected, key=lambda i: _bbox(glyphs[i])[0])


def _radical_operand_group(
    radical: GlyphBox, candidates: list[int], glyphs: list[GlyphBox]
) -> list[int]:
    assert radical.bbox is not None
    positioned = [i for i in candidates if glyphs[i].bbox is not None]
    ordered = sorted(positioned, key=lambda i: _bbox(glyphs[i])[0])
    selected: list[int] = []
    previous_right = radical.bbox[2]
    scale = max(radical.bbox[2] - radical.bbox[0], 1.0)
    for index in ordered:
        glyph = glyphs[index]
        if selected and _bbox(glyph)[0] - previous_right > scale * 1.8:
            break
        if glyph.value in {"+", "−", "-", "=", ","} and selected:
            break
        selected.append(index)
        previous_right = _bbox(glyph)[2]
    return selected
