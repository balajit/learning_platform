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
from learning_platform.prototypes.equations.spatial_graph import (
    build_page_spatial_map,
    resolve_layout_graph,
)


def _overlaps_x(glyph: GlyphBox, left: float, right: float) -> bool:
    return glyph.bbox[2] >= left and glyph.bbox[0] <= right


def _line_groups(glyphs: list[GlyphBox]) -> dict[tuple[int, int], list[int]]:
    groups: dict[tuple[int, int], list[int]] = defaultdict(list)
    for index, glyph in enumerate(glyphs):
        groups[(glyph.block_index, glyph.line_index)].append(index)
    return dict(groups)


class GeometryReconstructor:
    """Extract glyph geometry, visual groups and tentative structural relations."""

    def reconstruct(self, entry_id: str, page: PageObservation) -> GeometryReconstruction:
        glyphs: list[GlyphBox] = []
        for block in page.blocks:
            for line in block.lines:
                for span in line.spans:
                    for character in span.characters:
                        if character.bbox is not None:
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
                if _overlaps_x(glyph, x0, x1) and glyph.bbox[3] <= bar_y
            ]
            lower = [
                i for i, glyph in enumerate(glyphs)
                if _overlaps_x(glyph, x0, x1) and glyph.bbox[1] >= bar_y
            ]
            numerator_options = _nearest_aligned_groups(upper, glyphs, bar_y, above=True)
            denominator_options = _nearest_aligned_groups(lower, glyphs, bar_y, above=False)
            targets = tuple(sorted({i for group in numerator_options + denominator_options for i in group}))
            candidates.append(GeometricRelationCandidate(
                relation="fraction_bar", source_glyph_indices=(),
                target_glyph_indices=targets,
                evidence=(f"pdf-drawing-index:{drawing.index}",
                          f"drawing-bbox:{drawing.bbox}",
                          "horizontal-rule-separates-upper-and-lower-glyph-groups"),
                confidence=0.55 if numerator_options and denominator_options else 0.25,
            ))
            if numerator_options and denominator_options:
                for numerator_option_index, numerator in enumerate(numerator_options):
                    for denominator_option_index, denominator in enumerate(denominator_options):
                        relations.append(LayoutRelation(
                            relation="fraction", anchor_glyph_indices=(),
                            operand_groups=(("numerator", tuple(numerator)),
                                            ("denominator", tuple(denominator))),
                            bbox=(x0, min(glyphs[i].bbox[1] for i in numerator),
                                  x1, max(glyphs[i].bbox[3] for i in denominator)),
                            evidence=(f"drawing-index:{drawing.index}",
                                      "numerator-and-denominator-selected-by-bar-relative-position",
                                      "operand-groups-restricted-to-rule-horizontal-extent",
                                      f"numerator-row-option:{numerator_option_index}",
                                      f"denominator-row-option:{denominator_option_index}"),
                            confidence=0.55,
                            candidate_group_id=f"fraction-bar:{drawing.index}",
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
            ordered = sorted(indices, key=lambda i: (glyphs[i].bbox[0], glyphs[i].bbox[1]))
            for position, script_index in enumerate(ordered):
                script = glyphs[script_index]
                if script.font_size is None or script.font_size >= reference_size * 0.92:
                    continue
                if script.origin is None:
                    continue
                delta = script.origin[1] - baseline
                relation_type = "superscript" if delta < 0 else "subscript" if delta > 0 else None
                if relation_type is None:
                    continue
                preceding = [
                    i for i in ordered[:position]
                    if glyphs[i].bbox[2] <= script.bbox[0] + reference_size * 0.15
                    and script.bbox[0] - glyphs[i].bbox[2] <= reference_size * 1.5
                    and glyphs[i].font_size is not None
                    and glyphs[i].font_size >= reference_size * 0.92
                ]
                if not preceding:
                    continue
                base_index = max(preceding, key=lambda i: glyphs[i].bbox[2])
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
                    bbox=(glyphs[base_index].bbox[0], min(glyphs[base_index].bbox[1], script.bbox[1]),
                          script.bbox[2], max(glyphs[base_index].bbox[3], script.bbox[3])),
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
            same_line = line_groups.get((radical.block_index, radical.line_index), [])
            right_side = [
                i for i in same_line
                if glyphs[i].bbox[0] >= radical.bbox[2] - 0.1
                and glyphs[i].bbox[1] <= radical.bbox[3]
            ]
            if right_side:
                radicand = _radical_operand_group(radical, right_side, glyphs)
                if radicand:
                    relations.append(LayoutRelation(
                        relation="radical", anchor_glyph_indices=(index,),
                        operand_groups=(("radicand", tuple(radicand)),),
                        bbox=(radical.bbox[0], min(glyphs[i].bbox[1] for i in radicand),
                              max(glyphs[i].bbox[2] for i in radicand),
                              max(radical.bbox[3], max(glyphs[i].bbox[3] for i in radicand))),
                        evidence=("visible-radical-glyph", "right-adjacent-glyph-region",
                                  "radicand-region-limited-to-same-extraction-line"),
                        confidence=0.4,
                    ))

        glyph_tuple = tuple(glyphs)
        relation_tuple = tuple(relations)
        spatial_map = build_page_spatial_map(page, glyph_tuple, relation_tuple)
        graph_resolution = resolve_layout_graph(relation_tuple, spatial_map=spatial_map)
        return GeometryReconstruction(
            entry_id=entry_id, page_index=page.page_index,
            glyphs=glyph_tuple, candidates=tuple(candidates),
            relations=relation_tuple,
            spatial_map=spatial_map,
            graph_resolution=graph_resolution,
            diagnostics=(
                "Layout relations are hypotheses based on alignment, enclosure, relative scale and adjacency.",
                "Operand groups are provisional and must be evaluated against the paired source tree.",
                "PDF text extraction line segmentation may split a visual expression into multiple spans or lines.",
            ),
        )


def _nearest_aligned_groups(
    candidates: list[int], glyphs: list[GlyphBox], bar_y: float, *,
    above: bool, tie_tolerance: float = 0.75,
) -> list[list[int]]:
    """Return every equally-near provider row instead of silently choosing one."""
    if not candidates:
        return []
    rows: dict[tuple[int, int], list[int]] = defaultdict(list)
    for index in candidates:
        glyph = glyphs[index]
        rows[(glyph.block_index, glyph.line_index)].append(index)

    def distance(row: list[int]) -> float:
        if above:
            return bar_y - max(glyphs[i].bbox[3] for i in row)
        return min(glyphs[i].bbox[1] for i in row) - bar_y

    ordered = sorted(rows.values(), key=lambda row: (distance(row), min(glyphs[i].bbox[0] for i in row)))
    nearest = distance(ordered[0])
    return [
        sorted(row, key=lambda i: glyphs[i].bbox[0])
        for row in ordered if abs(distance(row) - nearest) <= tie_tolerance
    ]


def _radical_operand_group(
    radical: GlyphBox, candidates: list[int], glyphs: list[GlyphBox]
) -> list[int]:
    ordered = sorted(candidates, key=lambda i: glyphs[i].bbox[0])
    selected: list[int] = []
    previous_right = radical.bbox[2]
    scale = max(radical.bbox[2] - radical.bbox[0], 1.0)
    for index in ordered:
        glyph = glyphs[index]
        if selected and glyph.bbox[0] - previous_right > scale * 1.8:
            break
        if glyph.value in {"+", "−", "-", "=", ","} and selected:
            break
        selected.append(index)
        previous_right = glyph.bbox[2]
    return selected
