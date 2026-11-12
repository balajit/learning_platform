"""Regression tests for concept dedup, scoring, and relationship guards."""

from __future__ import annotations

import uuid

from learning_platform.models.concept import (
    Concept,
    ConceptCategory,
)
from learning_platform.models.document import CanonicalDocument, DocumentMetadata
from learning_platform.stages.concept_extractor.extractor import ConceptExtractor


def _concept(name: str, category: ConceptCategory, nodes: int, mentions: int = 0) -> Concept:
    return Concept(
        name=name,
        category=category,
        source_node_ids=[uuid.uuid4() for _ in range(nodes)],
        mention_count=mentions,
    )


def test_dedup_keeps_cross_category_concepts() -> None:
    merged = ConceptExtractor._deduplicate(
        [
            _concept("Derivative", ConceptCategory.SKILL, 1, mentions=2),
            _concept("derivative", ConceptCategory.VOCABULARY, 1, mentions=3),
            _concept("Derivative", ConceptCategory.SKILL, 1, mentions=1),
        ]
    )
    by_cat = {c.category: c for c in merged}
    assert len(merged) == 2
    assert by_cat[ConceptCategory.SKILL].mention_count == 3
    assert by_cat[ConceptCategory.VOCABULARY].mention_count == 3


def test_score_importance_nonzero_for_evidence() -> None:
    concepts = [
        _concept("A", ConceptCategory.CONCEPT, 2, mentions=3),
        _concept("B", ConceptCategory.CONCEPT, 1, mentions=1),
    ]
    ConceptExtractor._score_importance(concepts)
    by_name = {c.name: c for c in concepts}
    assert by_name["A"].importance > 0
    assert by_name["A"].importance >= by_name["B"].importance
    assert all(0.0 <= c.importance <= 1.0 for c in concepts)


def test_cooccurrence_requires_two_shared_nodes() -> None:
    from learning_platform.models.document import CanonicalDocument

    shared_one = uuid.uuid4()
    a = _concept("Alpha", ConceptCategory.CONCEPT, 0)
    a.source_node_ids = [shared_one, uuid.uuid4()]
    b = _concept("Beta", ConceptCategory.CONCEPT, 0)
    b.source_node_ids = [shared_one, uuid.uuid4()]

    doc = CanonicalDocument(
        source="t", title="t", metadata=DocumentMetadata(title="t"), nodes=[]
    )
    rels = ConceptExtractor._detect_relationships([a, b], doc)
    assert rels == []

    common = [shared_one, uuid.uuid4()]
    a.source_node_ids = list(common)
    b.source_node_ids = list(common)
    rels = ConceptExtractor._detect_relationships([a, b], doc)
    assert len(rels) == 1
    assert rels[0].relation_type.value == "relates_to"
