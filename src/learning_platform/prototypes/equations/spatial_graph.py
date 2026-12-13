"""Page-wide spatial evidence map and deterministic global relation resolver.

The module is deliberately experimental. LOS and geometric edges are candidate
evidence only; the resolver selects a structure only when global constraints
leave one maximum compatible interpretation.
"""
from __future__ import annotations

from collections import defaultdict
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


def build_page_spatial_map(
    page: PageObservation,
    glyphs: tuple[GlyphBox, ...],
    relations: tuple[LayoutRelation, ...],
) -> PageSpatialMap:
    """Index all captured page observations and generate LOS/non-LOS candidates."""
    nodes: list[SpatialObservationNode] = []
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
            )
        )
        glyphs_by_line[(glyph.block_index, glyph.line_index)].append(index)
        glyphs_by_block[glyph.block_index].append(index)

    drawing_node_ids: dict[int, str] = {}
    for drawing in page.drawings:
        if drawing.bbox is None:
            continue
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
        if block.image is None or block.image.bbox is None:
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

    edges: list[SpatialCandidateEdge] = []
    edge_counter = 0
    for line_key, indices in sorted(glyphs_by_line.items()):
        ordered = sorted(indices, key=lambda i: (glyphs[i].bbox[0], glyphs[i].bbox[1], i))
        for position, source_index in enumerate(ordered):
            source = glyphs[source_index]
            # Bounded forward look keeps candidate generation practical on dense pages.
            for target_index in ordered[position + 1 : position + 9]:
                target = glyphs[target_index]
                if target.bbox[0] < source.bbox[2]:
                    continue
                corridor_top = max(source.bbox[1], target.bbox[1])
                corridor_bottom = min(source.bbox[3], target.bbox[3])
                blockers = [
                    index
                    for index in ordered[position + 1 : ordered.index(target_index)]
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

    regions: list[RegionHypothesis] = []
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
            target = edge.target_node_id.rsplit(":g", 1)
            if relation_key is not None and len(target) == 2:
                try:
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
            # Script relations list their base both as anchor and as the
            # explicit "base" operand. That is one component, not a conflict.
            if roles[index] == "base":
                continue
            return {}
        roles[index] = "anchor"
    return roles


def _conflicts(left: LayoutRelation, right: LayoutRelation) -> bool:
    left_roles, right_roles = _component_roles(left), _component_roles(right)
    if not left_roles or not right_roles:
        return True
    left_components, right_components = set(left_roles), set(right_roles)
    shared = left_components & right_components
    if not shared:
        return False
    # A strict containment relationship is compatible and represents nesting.
    if left_components < right_components or right_components < left_components:
        return False
    if left_components == right_components:
        return left.relation != right.relation or left_roles != right_roles
    # Partial component overlap cannot be represented by a single ownership tree.
    return True


def _maximum_compatible_sets(
    indices: tuple[int, ...],
    conflicts: dict[int, set[int]],
    *,
    result_limit: int = 64,
) -> tuple[tuple[tuple[int, ...], ...], bool]:
    """Return every maximum independent set, bounded and deterministic."""
    best_size = -1
    results: list[tuple[int, ...]] = []
    overflow = False

    def visit(position: int, chosen: list[int]) -> None:
        nonlocal best_size, results, overflow
        if len(chosen) + len(indices) - position < best_size:
            return
        if position == len(indices):
            candidate = tuple(chosen)
            if len(candidate) > best_size:
                best_size, results, overflow = len(candidate), [candidate], False
            elif len(candidate) == best_size:
                if candidate not in results:
                    if len(results) >= result_limit:
                        overflow = True
                    else:
                        results.append(candidate)
            return
        current = indices[position]
        if not any(current in conflicts[item] for item in chosen):
            chosen.append(current)
            visit(position + 1, chosen)
            chosen.pop()
        visit(position + 1, chosen)

    visit(0, [])
    return tuple(sorted(results)), overflow


def resolve_layout_graph(relations: tuple[LayoutRelation, ...]) -> GraphResolution:
    """Resolve all relation candidates under global component-ownership constraints.

    A unique maximum compatible set is selected. Tied parses are retained as
    alternatives and none of their conflicting candidates is silently chosen.
    """
    valid: list[int] = []
    unresolved: set[int] = set()
    diagnostics: list[str] = []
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
        else:
            valid.append(index)

    conflict_graph: dict[int, set[int]] = {index: set() for index in valid}
    for offset, left_index in enumerate(valid):
        for right_index in valid[offset + 1 :]:
            if _conflicts(relations[left_index], relations[right_index]):
                conflict_graph[left_index].add(right_index)
                conflict_graph[right_index].add(left_index)

    # Connected components of the conflict graph can be resolved independently.
    unseen = set(valid)
    selected: set[int] = set()
    alternatives: list[GraphAlternative] = []
    while unseen:
        seed = min(unseen)
        stack = [seed]
        component: set[int] = set()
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
            diagnostics.append(
                f"conflict-component-{ordered[0]}:candidate-limit-exceeded-abstained"
            )
            continue
        maximum_sets, overflow = _maximum_compatible_sets(ordered, conflict_graph)
        if len(maximum_sets) == 1 and not overflow:
            selected.update(maximum_sets[0])
        else:
            unresolved.update(ordered)
            if overflow:
                diagnostics.append(
                    f"conflict-component-{ordered[0]}:alternative-limit-exceeded-abstained"
                )
            for alternative_index, candidate_set in enumerate(maximum_sets):
                alternatives.append(
                    GraphAlternative(
                        alternative_id=f"alternative-{ordered[0]}-{alternative_index}",
                        relation_indices=candidate_set,
                        reason="multiple-maximum-compatible-global-parses",
                    )
                )

    slt: list[SymbolLayoutNode] = []
    component_sets = {
        index: set(_component_roles(relations[index]))
        for index in selected
    }
    parent_for: dict[int, int] = {}
    for child_index, child_components in component_sets.items():
        possible_parents = [
            parent_index
            for parent_index, parent_components in component_sets.items()
            if child_index != parent_index and child_components < parent_components
        ]
        if possible_parents:
            parent_for[child_index] = min(
                possible_parents, key=lambda index: (len(component_sets[index]), index)
            )
    children: dict[int, list[int]] = defaultdict(list)
    for child_index, parent_index in parent_for.items():
        children[parent_index].append(child_index)
    for index in sorted(selected):
        relation = relations[index]
        slt.append(
            SymbolLayoutNode(
                node_id=f"slt-relation-{index}",
                relation=relation.relation,
                component_glyph_indices=tuple(sorted(component_sets[index])),
                operand_groups=relation.operand_groups,
                child_node_ids=tuple(
                    f"slt-relation-{child}" for child in sorted(children[index])
                ),
            )
        )
    roots = tuple(
        f"slt-relation-{index}" for index in sorted(selected) if index not in parent_for
    )
    return GraphResolution(
        selected_relation_indices=tuple(sorted(selected)),
        alternatives=tuple(alternatives),
        unresolved_relation_indices=tuple(sorted(unresolved)),
        slt_nodes=tuple(slt),
        slt_root_node_ids=roots,
        diagnostics=tuple(diagnostics),
    )
