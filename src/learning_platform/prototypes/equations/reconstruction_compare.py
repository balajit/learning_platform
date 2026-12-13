"""Compare source-derived structure with PDF geometry candidates."""
from __future__ import annotations
from collections import Counter
from typing import Iterator, Literal
from learning_platform.prototypes.equations.reconstruction_models import GeometryReconstruction, ReconstructionComparison, SourceExpressionNode, StructuralFeatureCount

def _walk(node: SourceExpressionNode) -> Iterator[SourceExpressionNode]:
    yield node
    for child in node.children:
        yield from _walk(child)

def compare_structures(entry_id: str, source_root: SourceExpressionNode, geometry: GeometryReconstruction) -> ReconstructionComparison:
    nodes = tuple(_walk(source_root))
    source = Counter()
    source["fraction_bar"] = sum(n.kind == "fraction" for n in nodes)
    source["radical_sign"] = sum(n.kind == "radical" for n in nodes)
    source["superscript"] = sum(n.kind == "script" and "^" in n.value for n in nodes)
    source["subscript"] = sum(n.kind == "script" and "_" in n.value for n in nodes)
    source["matrix_region"] = sum(n.kind == "environment" and any(x in n.value for x in ("matrix", "array", "cases", "aligned")) for n in nodes)
    observed = Counter(c.relation for c in geometry.candidates)
    src = tuple(StructuralFeatureCount(feature=k, count=v) for k, v in sorted(source.items()) if v)
    obs = tuple(StructuralFeatureCount(feature=k, count=v) for k, v in sorted(observed.items()) if v)
    matched, missing, extra = [], [], []
    for feature, expected in source.items():
        actual = observed.get(feature, 0)
        if actual > 0:
            matched.append(feature)
        elif expected > 0:
            missing.append(f"{feature}:{expected}")
    for feature, actual in observed.items():
        if actual > 0 and source.get(feature, 0) == 0:
            extra.append(feature))
    comparable = any(source.values())
    status: Literal["presence_match", "partial_presence", "presence_mismatch", "not_comparable"] = "not_comparable" if not comparable else "presence_match" if not missing and not extra else "partial_presence" if matched else "presence_mismatch"
    return ReconstructionComparison(entry_id=entry_id, source_features=src, observed_candidates=obs,
        matched_features=tuple(matched), missing_features=tuple(missing), extra_candidates=tuple(extra),
        status=status, notes=("Status checks feature presence only; counts are diagnostic and not structural equivalence.",
        "One geometric candidate can correspond to multiple source glyphs; counts are not compared one-to-one.",
        "Matrix regions are source-known but not yet inferred from PDF geometry."))
