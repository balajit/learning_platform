"""Page-wide spatial evidence map and deterministic global relation resolver.

The module is deliberately experimental. LOS and geometric edges are candidate
evidence only; the resolver selects a structure only when global constraints
leave one maximum compatible interpretation.
"""
from __future__ import annotations

from collections import defaultdict
from math import exp
from typing import Iterable

from learning_platform.prototypes.equations.models import PageObservation
from learning_platform.prototypes.equations.reconstruction_models import (
    GraphAlternative,
    GraphResolution,
    LayoutRelation,
    PageSpatialMap,
    RegionHypothesis,
    SpatialCandidateEdge,
    SpatialObservationNode,
    SymbolLayoutNode,
    TraceGlyphCorrespondence,
)
from learning_platform.prototypes.equations.reconstruction_models import GlyphBox


def _union_bbox(
    boxes: Iterable[tuple[float, float, float, float]],
) -> tuple[float, float, float, float]:
    values = tuple(boxes)
    return (
        min(box[0] for box in values),
        min(box[1] for box in values),
        max(box[2] for box in values),
        max(box[3] for box in values),
    )


def _x_overlap(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> bool:
    return left[0] <= right[2] and right[0] <= left[2]


def _y_overlap(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> bool:
    return left[1] <= right[3] and right[1] <= left[3]


def _bbox_iou(
    left: tuple[float, float, float, float],
    right: tuple[float, float, float, float],
) -> float:
    x0, y0 = max(left[0], right[0]), max(left[1], right[1])
    x1, y1 = min(left[2], right[2]), min(left[3], right[3])
    intersection = max(0.0, x1 - x0) * max(0.0, y1 - y0)
    left_area = max(0.0, left[2] - left[0]) * max(0.0, left[3] - left[1])
    right_area = max(0.0, right[2] - right[0]) * max(0.0, right[3] - right[1])
    union = left_area + right_area - intersection
    return intersection / union if union else 0.0


def _point_distance(
    left: tuple[float, float] | None,
    right: tuple[float, float] | None,
) -> float | None:
    if left is None or right is None:
        return None
    return ((left[0] - right[0]) ** 2 + (left[1] - right[1]) ** 2) ** 0.5


def _trace_glyph_correspondences(
    nodes: list[SpatialObservationNode],
) -> tuple[TraceGlyphCorrespondence, ...]:
    """Link trace characters to RAWDICT glyphs without merging either channel.

    Matching requires equal decoded characters plus close page geometry. Font
    metadata is supporting evidence only: glyph IDs are font-local and are not
    assumed to be comparable to RAWDICT character identities. Ties and
    many-to-one collisions remain explicitly ambiguous.
    """
    glyphs = [
        node for node in nodes
        if node.kind == "glyph" and node.bbox is not None
    ]
    traces = [
        node for node in nodes
        if node.kind == "text_trace" and node.trace_character_index is not None
    ]
    scored: dict[str, list[tuple[float, str, tuple[str, ...]]]] = {}
    reverse: dict[str, list[tuple[float, str]]] = defaultdict(list)

    for trace in traces:
        candidates: list[tuple[float, str, tuple[str, ...]]] = []
        if trace.bbox is not None:
            trace_center = (
                (trace.bbox[0] + trace.bbox[2]) / 2,
                (trace.bbox[1] + trace.bbox[3]) / 2,
            )
            for glyph in glyphs:
                if glyph.value != trace.value or glyph.bbox is None:
                    continue
                iou = _bbox_iou(trace.bbox, glyph.bbox)
                glyph_center = (
                    (glyph.bbox[0] + glyph.bbox[2]) / 2,
                    (glyph.bbox[1] + glyph.bbox[3]) / 2,
                )
                center_distance = _point_distance(trace_center, glyph_center) or 0.0
                origin_distance = _point_distance(trace.origin, glyph.origin)
                if iou < 0.20 and center_distance > 2.5 and (
                    origin_distance is None or origin_distance > 2.5
                ):
                    continue
                evidence = ["decoded-character-equality"]
                if iou >= 0.20:
                    evidence.append(f"bbox-iou:{iou:.4f}")
                if center_distance <= 2.5:
                    evidence.append(f"bbox-center-distance:{center_distance:.4f}")
                if origin_distance is not None and origin_distance <= 2.5:
                    evidence.append(f"origin-distance:{origin_distance:.4f}")
                if trace.font and glyph.font:
                    evidence.append(
                        "font-match" if trace.font == glyph.font else "font-differs"
                    )
                if trace.font_size is not None and glyph.font_size is not None:
                    evidence.append(
                        f"font-size-delta:{abs(trace.font_size - glyph.font_size):.4f}"
                    )
                score = (
                    0.55 * iou
                    + 0.25 * exp(-center_distance / 2.5)
                    + 0.15 * (
                        exp(-(origin_distance or 0.0) / 2.5)
                        if origin_distance is not None else 0.0
                    )
                    + 0.05 * (
                        1.0 if trace.font and trace.font == glyph.font else 0.0
                    )
                )
                candidates.append((score, glyph.node_id, tuple(evidence)))
        candidates.sort(key=lambda item: (-item[0], item[1]))
        scored[trace.node_id] = candidates
        for score, glyph_id, _ in candidates:
            reverse[glyph_id].append((score, trace.node_id))

    results: list[TraceGlyphCorrespondence] = []
    for trace in traces:
        candidates = scored[trace.node_id]
        candidate_ids = tuple(item[1] for item in candidates)
        if not candidates:
            results.append(TraceGlyphCorrespondence(
                trace_node_id=trace.node_id, status="unmatched",
                evidence=("no-same-character-rawdict-glyph-with-compatible-geometry",),
            ))
            continue
        best_score, best_glyph_id, best_evidence = candidates[0]
        trace_tie = len(candidates) > 1 and best_score - candidates[1][0] < 0.03
        reverse_candidates = sorted(reverse[best_glyph_id], reverse=True)
        reverse_tie = (
            len(reverse_candidates) > 1
            and reverse_candidates[0][0] - reverse_candidates[1][0] < 0.03
        )
        reverse_not_best = reverse_candidates[0][1] != trace.node_id
        if trace_tie or reverse_tie or reverse_not_best:
            results.append(TraceGlyphCorrespondence(
                trace_node_id=trace.node_id, status="ambiguous",
                candidate_glyph_node_ids=candidate_ids, score=best_score,
                evidence=(
                    *best_evidence,
                    "multiple-geometrically-plausible-correspondences",
                    *(("rawdict-glyph-has-competing-trace-observations",) if reverse_tie or reverse_not_best else ()),
                ),
            ))
        else:
            results.append(TraceGlyphCorrespondence(
                trace_node_id=trace.node_id, status="matched",
                matched_glyph_node_id=best_glyph_id,
                candidate_glyph_node_ids=(best_glyph_id,), score=best_score,
                evidence=best_evidence,
            ))
    return tuple(results)


def build_page_spatial_map(
    page: PageObservation,
    glyphs: tuple[GlyphBox, ...],
    relations: tuple[LayoutRelation, ...],
) -> PageSpatialMap:
    """Index all captured page observations and generate LOS/non-LOS candidates."""
    nodes: list[SpatialObservationNode] = []
    trace_regions: list[RegionHypothesis] = []
    glyph_node_ids: list[str] = []
    glyphs_by_line: dict[tuple[int, int], list[int]] = defaultdict(list)
    glyphs_by_block: dict[int, list[int]] = defaultdict(list)

    for index, glyph in enumerate(glyphs):
        node_id = f"p{page.page_index}:g{index}"
        glyph_node_ids.append(node_id)
        nodes.append(
            SpatialObservationNode(
                node_id=node_id,
                kind="glyph",
                page_index=page.page_index,
                bbox=glyph.bbox,
                value=glyph.value,
                source_index=index,
                block_index=glyph.block_index,
                line_index=glyph.line_index,
                span_index=glyph.span_index,
                character_index=glyph.character_index,
                font=glyph.font,
                font_size=glyph.font_size,
                origin=glyph.origin,
            )
        )
        glyphs_by_line[(glyph.block_index, glyph.line_index)].append(index)
        glyphs_by_block[glyph.block_index].append(index)

    drawing_node_ids: dict[int, str] = {}
    for drawing in page.drawings:
        node_id = f"p{page.page_index}:d{drawing.index}"
        drawing_node_ids[drawing.index] = node_id
        nodes.append(
            SpatialObservationNode(
                node_id=node_id,
                kind="drawing",
                page_index=page.page_index,
                bbox=drawing.bbox,
                source_index=drawing.index,
                value=drawing.drawing_type or "drawing",
            )
        )

    for block in page.blocks:
        if block.image is None:
            continue
        nodes.append(
            SpatialObservationNode(
                node_id=f"p{page.page_index}:i{block.index}",
                kind="image",
                page_index=page.page_index,
                bbox=block.image.bbox,
                source_index=block.index,
                block_index=block.index,
                value="image",
            )
        )

    # Text traces are independent PDF observations, not aliases for RAWDICT glyphs.
    for trace in page.text_traces:
        trace_node_ids: list[str] = []
        trace_boxes: list[tuple[float, float, float, float]] = []
        if trace.characters:
            for trace_character_index, character in enumerate(trace.characters):
                trace_node_id = f"p{page.page_index}:t{trace.index}:c{trace_character_index}"
                trace_node_ids.append(trace_node_id)
                if character.bbox is not None:
                    trace_boxes.append(character.bbox)
                nodes.append(SpatialObservationNode(
                    node_id=trace_node_id,
                    kind="text_trace", page_index=page.page_index,
                    bbox=character.bbox, value=character.value,
                    source_index=trace.index, trace_character_index=trace_character_index,
                    glyph_id=character.glyph_id, font=trace.font, font_size=trace.size,
                    trace_text=trace.text, trace_character_count=trace.character_count,
                    origin=character.origin, sequence_number=trace.sequence_number,
                    writing_mode=trace.writing_mode,
                    bidi_level=trace.bidi_level, direction=trace.direction,
                ))
        elif trace.text:
            trace_node_id = f"p{page.page_index}:t{trace.index}"
            trace_node_ids.append(trace_node_id)
            nodes.append(SpatialObservationNode(
                node_id=trace_node_id, kind="text_trace",
                page_index=page.page_index, value=trace.text, source_index=trace.index,
                font=trace.font, font_size=trace.size, trace_text=trace.text,
                trace_character_count=trace.character_count,
                sequence_number=trace.sequence_number, writing_mode=trace.writing_mode,
                bidi_level=trace.bidi_level, direction=trace.direction,
            ))
        if trace_boxes:
            trace_regions.append(RegionHypothesis(
                region_id=f"p{page.page_index}:region:text-trace:{trace.index}",
                kind="text_trace", bbox=_union_bbox(trace_boxes),
                node_ids=tuple(trace_node_ids),
                evidence=("single-pymupdf-text-trace-observation",),
            ))

    # Preserve RAWDICT characters lacking geometry in the source inventory.
    for block in page.blocks:
        for line in block.lines:
            for span in line.spans:
                for character in span.characters:
                    if character.bbox is not None:
                        continue
                    nodes.append(SpatialObservationNode(
                        node_id=(f"p{page.page_index}:graw:{block.index}:"
                                 f"{line.index}:{span.index}:{character.index}"),
                        kind="glyph", page_index=page.page_index, value=character.value,
                        source_index=character.index, block_index=block.index,
                        line_index=line.index, span_index=span.index,
                        character_index=character.index, font=span.font,
                        font_size=span.size, origin=character.origin,
                    ))

    edges: list[SpatialCandidateEdge] = []
    edge_counter = 0
    for line_key, indices in sorted(glyphs_by_line.items()):
        ordered = sorted(indices, key=lambda i: (glyphs[i].bbox[0], glyphs[i].bbox[1], i))
        for position, source_index in enumerate(ordered):
            source = glyphs[source_index]
            # Bounded forward look keeps candidate generation practical on dense pages.
            for target_position, target_index in enumerate(ordered[position + 1 : position + 9], start=position + 1):
                target = glyphs[target_index]
                if target.bbox[0] < source.bbox[2]:
                    continue
                corridor_top = max(source.bbox[1], target.bbox[1])
                corridor_bottom = min(source.bbox[3], target.bbox[3])
                blockers = [
                    index
                    for index in ordered[position + 1 : target_position]
                    if glyphs[index].bbox[0] < target.bbox[0]
                    and glyphs[index].bbox[2] > source.bbox[2]
                    and glyphs[index].bbox[1] < corridor_bottom
                    and glyphs[index].bbox[3] > corridor_top
                ]
                channel = "non_los" if blockers else "los"
                relation = "horizontal_continuation" if blockers else "line_of_sight"
                edges.append(
                    SpatialCandidateEdge(
                        edge_id=f"p{page.page_index}:e{edge_counter}",
                        source_node_id=glyph_node_ids[source_index],
                        target_node_id=glyph_node_ids[target_index],
                        relation=relation,
                        channel=channel,
                        evidence=(
                            f"provider-line:{line_key[0]}:{line_key[1]}",
                            "ordered-by-page-x-coordinate",
                            *(f"occluded-by:{glyph_node_ids[index]}" for index in blockers),
                        ),
                        measurements={
                            "horizontal_gap": target.bbox[0] - source.bbox[2],
                            "vertical_overlap": max(0.0, corridor_bottom - corridor_top),
                        },
                    )
                )
                edge_counter += 1

    # Cross-line above/below candidates use page geometry, not provider block
    # ordering. The initial search is scoped to a provider block to avoid
    # inventing relationships between unrelated page columns.
    for block_index, indices in sorted(glyphs_by_block.items()):
        for source_index in indices:
            source = glyphs[source_index]
            for target_index in indices:
                if source_index == target_index:
                    continue
                target = glyphs[target_index]
                if source.line_index == target.line_index or not _x_overlap(
                    source.bbox, target.bbox
                ):
                    continue
                if source.bbox[3] <= target.bbox[1]:
                    first, second = source_index, target_index
                else:
                    continue
                edges.append(
                    SpatialCandidateEdge(
                        edge_id=f"p{page.page_index}:e{edge_counter}",
                        source_node_id=glyph_node_ids[first],
                        target_node_id=glyph_node_ids[second],
                        relation="above_below",
                        channel="geometry",
                        evidence=(
                            f"provider-block:{block_index}",
                            "x-projection-overlap",
                            "strict-vertical-order",
                        ),
                        measurements={
                            "vertical_gap": glyphs[second].bbox[1] - glyphs[first].bbox[3],
                        },
                    )
                )
                edge_counter += 1

    # Structural candidates connect source-backed symbols and drawing primitives
    # to the glyphs proposed as their operands. These remain proposals.
    for relation_index, relation in enumerate(relations):
        target_indices = sorted(
            {
                glyph_index
                for _, group in relation.operand_groups
                for glyph_index in group
                if 0 <= glyph_index < len(glyph_node_ids)
            }
        )
        source_ids = [
            glyph_node_ids[index]
            for index in relation.anchor_glyph_indices
            if 0 <= index < len(glyph_node_ids)
        ]
        for evidence in relation.evidence:
            if evidence.startswith("drawing-index:"):
                try:
                    drawing_index = int(evidence.split(":", 1)[1])
                except ValueError:
                    continue
                if drawing_index in drawing_node_ids:
                    source_ids.append(drawing_node_ids[drawing_index])
        if not source_ids and target_indices:
            source_ids = [glyph_node_ids[target_indices[0]]]
        for source_id in source_ids:
            for target_index in target_indices:
                target_id = glyph_node_ids[target_index]
                if source_id == target_id:
                    continue
                edges.append(
                    SpatialCandidateEdge(
                        edge_id=f"p{page.page_index}:e{edge_counter}",
                        source_node_id=source_id,
                        target_node_id=target_id,
                        relation="structural_candidate",
                        channel="geometry",
                        evidence=(
                            f"layout-relation-index:{relation_index}",
                            relation.relation,
                            *relation.evidence,
                        ),
                    )
                )
                edge_counter += 1

    regions: list[RegionHypothesis] = list(trace_regions)
    if nodes:
        regions.append(
            RegionHypothesis(
                region_id=f"p{page.page_index}:region:page",
                kind="page",
                bbox=(0.0, 0.0, page.width, page.height),
                node_ids=tuple(node.node_id for node in nodes),
                evidence=("complete-page-observation-inventory",),
            )
        )
    for block_index, indices in sorted(glyphs_by_block.items()):
        if not indices:
            continue
        regions.append(
            RegionHypothesis(
                region_id=f"p{page.page_index}:region:block:{block_index}",
                kind="block",
                bbox=_union_bbox(glyphs[index].bbox for index in indices),
                node_ids=tuple(glyph_node_ids[index] for index in indices),
                evidence=("provider-block-membership-is-a-region-hypothesis-only",),
            )
        )
    for (block_index, line_index), indices in sorted(glyphs_by_line.items()):
        if not indices:
            continue
        regions.append(
            RegionHypothesis(
                region_id=f"p{page.page_index}:region:line:{block_index}:{line_index}",
                kind="line",
                bbox=_union_bbox(glyphs[index].bbox for index in indices),
                node_ids=tuple(glyph_node_ids[index] for index in indices),
                evidence=("provider-line-membership-is-a-region-hypothesis-only",),
            )
        )

    # Connected components are derived from the candidate graph and can overlap
    # provider regions. No source observation is moved or consumed.
    parent = list(range(len(glyphs)))

    def find(value: int) -> int:
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    def union(left: int, right: int) -> None:
        root_left, root_right = find(left), find(right)
        if root_left != root_right:
            parent[max(root_left, root_right)] = min(root_left, root_right)

    structural_targets: dict[str, set[int]] = defaultdict(set)
    for edge in edges:
        if edge.relation in {"line_of_sight", "horizontal_continuation"}:
            left = edge.source_node_id.rsplit(":g", 1)
            right = edge.target_node_id.rsplit(":g", 1)
            if len(left) == 2 and len(right) == 2:
                try:
                    union(int(left[1]), int(right[1]))
                except (IndexError, ValueError):
                    pass
        elif edge.relation == "structural_candidate":
            relation_key = next(
                (item for item in edge.evidence if item.startswith("layout-relation-index:")),
                None,
            )
            source = edge.source_node_id.rsplit(":g", 1)
            target = edge.target_node_id.rsplit(":g", 1)
            if relation_key is not None:
                try:
                    if len(source) == 2:
                        structural_targets[relation_key].add(int(source[1]))
                    if len(target) == 2:
                        structural_targets[relation_key].add(int(target[1]))
                except ValueError:
                    pass
    for indices in structural_targets.values():
        ordered_targets = sorted(indices)
        for target_index in ordered_targets[1:]:
            union(ordered_targets[0], target_index)
    components: dict[int, list[int]] = defaultdict(list)
    for index in range(len(glyphs)):
        components[find(index)].append(index)
    for component_index, indices in enumerate(
        sorted(components.values(), key=lambda values: min(values))
    ):
        if len(indices) < 2:
            continue
        regions.append(
            RegionHypothesis(
                region_id=f"p{page.page_index}:region:component:{component_index}",
                kind="connected_component",
                bbox=_union_bbox(glyphs[index].bbox for index in indices),
                node_ids=tuple(glyph_node_ids[index] for index in indices),
                evidence=("connected-by-page-wide-candidate-edges",),
            )
        )

    return PageSpatialMap(
        page_index=page.page_index,
        coordinate_system="pymupdf-top-left-y-down-points",
        nodes=tuple(nodes),
        regions=tuple(regions),
        candidate_edges=tuple(edges),
        trace_glyph_correspondences=_trace_glyph_correspondences(nodes),
    )


def _component_roles(relation: LayoutRelation) -> dict[int, str]:
    roles: dict[int, str] = {}
    for role, indices in relation.operand_groups:
        for index in indices:
            if index in roles:
                return {}
            roles[index] = role
    for index in relation.anchor_glyph_indices:
        if index in roles:
            if roles[index] == "base":
                continue
            return {}
        roles[index] = "anchor"
    return roles


def _can_nest(parent: LayoutRelation, child: LayoutRelation) -> bool:
    """A child is nested only when all components belong to one parent operand."""
    parent_roles, child_roles = _component_roles(parent), _component_roles(child)
    if not parent_roles or not child_roles:
        return False
    child_components, parent_components = set(child_roles), set(parent_roles)
    if not child_components < parent_components:
        return False
    return any(child_components.issubset(set(indices)) for _, indices in parent.operand_groups)


def _conflicts(left: LayoutRelation, right: LayoutRelation) -> bool:
    left_roles, right_roles = _component_roles(left), _component_roles(right)
    if not left_roles or not right_roles:
        return True
    if left.candidate_group_id and left.candidate_group_id == right.candidate_group_id:
        return True
    left_components, right_components = set(left_roles), set(right_roles)
    if not (left_components & right_components):
        return False
    if left_components < right_components:
        return not _can_nest(right, left)
    if right_components < left_components:
        return not _can_nest(left, right)
    if left_components == right_components:
        return left.relation != right.relation or left_roles != right_roles
    return True


def _relation_signature(relation: LayoutRelation) -> tuple[object, ...]:
    return relation.relation, tuple(sorted(_component_roles(relation).items()))


def _maximum_weight_compatible_sets(
    indices: tuple[int, ...],
    conflicts: dict[int, set[int]],
    weights: dict[int, float],
    *,
    result_limit: int = 64,
) -> tuple[tuple[tuple[int, ...], ...], bool]:
    """Return maximum-confidence compatible sets, bounded and deterministic."""
    best_score = float("-inf")
    results: list[tuple[int, ...]] = []
    overflow = False
    tolerance = 1e-9
    suffix_weight = [0.0] * (len(indices) + 1)
    for position in range(len(indices) - 1, -1, -1):
        suffix_weight[position] = suffix_weight[position + 1] + max(0.0, weights[indices[position]])

    def visit(position: int, chosen: list[int], score: float) -> None:
        nonlocal best_score, results, overflow
        if score + suffix_weight[position] < best_score - tolerance:
            return
        if position == len(indices):
            candidate = tuple(chosen)
            if score > best_score + tolerance:
                best_score, results, overflow = score, [candidate], False
            elif abs(score - best_score) <= tolerance and candidate not in results:
                if len(results) >= result_limit:
                    overflow = True
                else:
                    results.append(candidate)
            return
        current = indices[position]
        if not any(current in conflicts[item] for item in chosen):
            chosen.append(current)
            visit(position + 1, chosen, score + weights[current])
            chosen.pop()
        visit(position + 1, chosen, score)

    visit(0, [], 0.0)
    return tuple(sorted(results)), overflow


def _relation_graph_connected(
    relation_index: int, relation: LayoutRelation, spatial_map: PageSpatialMap
) -> bool:
    required = {f"p{spatial_map.page_index}:g{index}" for index in set(_component_roles(relation))}
    if len(required) <= 1:
        return True
    adjacency: dict[str, set[str]] = defaultdict(set)
    marker = f"layout-relation-index:{relation_index}"
    for edge in spatial_map.candidate_edges:
        if edge.relation == "structural_candidate" and marker in edge.evidence:
            adjacency[edge.source_node_id].add(edge.target_node_id)
            adjacency[edge.target_node_id].add(edge.source_node_id)
    if not required.issubset(adjacency):
        return False
    reached: set[str] = set()
    stack = [min(required)]
    while stack:
        current = stack.pop()
        if current in reached:
            continue
        reached.add(current)
        stack.extend(adjacency[current] - reached)
    return required.issubset(reached)


def resolve_layout_graph(
    relations: tuple[LayoutRelation, ...],
    spatial_map: PageSpatialMap | None = None,
) -> GraphResolution:
    """Resolve by confidence under page-wide component ownership constraints."""
    valid: list[int] = []
    unresolved: set[int] = set()
    diagnostics: list[str] = []
    duplicate_groups: list[tuple[int, ...]] = []
    for index, relation in enumerate(relations):
        roles = _component_roles(relation)
        required = {
            "fraction": {"numerator", "denominator"},
            "radical": {"radicand"},
            "superscript": {"base", "script"},
            "subscript": {"base", "script"},
        }[relation.relation]
        if not roles or not required.issubset({role for role, _ in relation.operand_groups}):
            unresolved.add(index)
            diagnostics.append(f"relation-{index}:missing-or-duplicated-component-ownership")
        elif any(not group for role, group in relation.operand_groups if role in required):
            unresolved.add(index)
            diagnostics.append(f"relation-{index}:empty-required-operand")
        elif spatial_map is not None and not _relation_graph_connected(index, relation, spatial_map):
            unresolved.add(index)
            diagnostics.append(f"relation-{index}:spatial-graph-ownership-disconnected")
        else:
            valid.append(index)

    signatures: dict[tuple[object, ...], list[int]] = defaultdict(list)
    for index in valid:
        signatures[_relation_signature(relations[index])].append(index)
    canonical: list[int] = []
    for indices in signatures.values():
        ordered = sorted(indices)
        representative = max(ordered, key=lambda item: (relations[item].confidence, -item))
        canonical.append(representative)
        if len(ordered) > 1:
            duplicate_groups.append(tuple(ordered))
            diagnostics.append(f"duplicate-relations-{','.join(map(str, ordered))}:collapsed-to-{representative}")
    valid = sorted(canonical)

    conflict_graph: dict[int, set[int]] = {index: set() for index in valid}
    for offset, left_index in enumerate(valid):
        for right_index in valid[offset + 1:]:
            if _conflicts(relations[left_index], relations[right_index]):
                conflict_graph[left_index].add(right_index)
                conflict_graph[right_index].add(left_index)

    unseen, selected = set(valid), set()
    ambiguous_components: list[tuple[tuple[int, ...], ...]] = []
    incomplete_ambiguity = False
    while unseen:
        seed = min(unseen)
        stack, component = [seed], set()
        while stack:
            current = stack.pop()
            if current in component:
                continue
            component.add(current)
            unseen.discard(current)
            stack.extend(conflict_graph[current] - component)
        if len(component) == 1 and not conflict_graph[seed]:
            selected.add(seed)
            continue
        ordered = tuple(sorted(component))
        if len(ordered) > 16:
            unresolved.update(ordered)
            diagnostics.append(f"conflict-component-{ordered[0]}:candidate-limit-exceeded-abstained")
            incomplete_ambiguity = True
            continue
        weights = {index: relations[index].confidence for index in ordered}
        maximum_sets, overflow = _maximum_weight_compatible_sets(ordered, conflict_graph, weights)
        if len(maximum_sets) == 1 and not overflow:
            selected.update(maximum_sets[0])
        else:
            unresolved.update(ordered)
            if overflow:
                diagnostics.append(f"conflict-component-{ordered[0]}:alternative-limit-exceeded-abstained")
                incomplete_ambiguity = True
            else:
                ambiguous_components.append(maximum_sets)

    alternatives: list[GraphAlternative] = []
    alternatives_complete = not incomplete_ambiguity
    if ambiguous_components and not incomplete_ambiguity:
        total = 1
        for component_sets in ambiguous_components:
            total *= len(component_sets)
        if total > 64:
            alternatives_complete = False
            diagnostics.append("global-alternative-limit-exceeded-abstained")
        else:
            from itertools import product
            for alternative_index, choices in enumerate(product(*ambiguous_components)):
                parse = set(selected)
                for choice in choices:
                    parse.update(choice)
                alternatives.append(GraphAlternative(
                    alternative_id=f"global-alternative-{alternative_index}",
                    relation_indices=tuple(sorted(parse)),
                    reason="complete-page-parse-across-independent-conflict-components",
                ))

    component_sets = {index: set(_component_roles(relations[index])) for index in selected}
    parent_for: dict[int, int] = {}
    for child_index in component_sets:
        parents = [
            parent_index for parent_index in component_sets
            if child_index != parent_index and _can_nest(relations[parent_index], relations[child_index])
        ]
        if parents:
            parent_for[child_index] = min(parents, key=lambda index: (len(component_sets[index]), index))
    children: dict[int, list[int]] = defaultdict(list)
    for child_index, parent_index in parent_for.items():
        children[parent_index].append(child_index)
    slt = [
        SymbolLayoutNode(
            node_id=f"slt-relation-{index}",
            relation=relations[index].relation,
            component_glyph_indices=tuple(sorted(component_sets[index])),
            operand_groups=relations[index].operand_groups,
            child_node_ids=tuple(f"slt-relation-{child}" for child in sorted(children[index])),
        )
        for index in sorted(selected)
    ]
    roots = tuple(f"slt-relation-{index}" for index in sorted(selected) if index not in parent_for)
    return GraphResolution(
        selected_relation_indices=tuple(sorted(selected)),
        alternatives=tuple(alternatives),
        unresolved_relation_indices=tuple(sorted(unresolved)),
        slt_nodes=tuple(slt),
        slt_root_node_ids=roots,
        diagnostics=tuple(diagnostics),
        duplicate_relation_groups=tuple(sorted(duplicate_groups)),
        alternatives_complete=alternatives_complete,
    )
