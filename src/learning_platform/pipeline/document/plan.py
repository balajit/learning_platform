"""In-memory study-plan builder for the single document pipeline.

Builds a ``StudyPlan`` from page layouts without writing any rows: layouts
→ nodes → units → teachable units → concepts (local strategies only, LLM
off) → knowledge graph → sequenced plan. Unit ids are stabilized from the
document id (see ``units.stabilize_unit_ids``), so rebuilds produce
identical ``plan_lesson_id`` values and enrollment stays idempotent
across cache expiry and reprocessing.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from uuid import UUID

from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.pipeline.document.units import (
    stabilize_unit_ids,
    teachable_units,
)

if TYPE_CHECKING:
    from learning_platform.models.sequence import StudyPlan
    from learning_platform.pipeline.document.models import PageLayout

_LOGGER = logging.getLogger(__name__)


def _extract_concepts(
    document: object, units: list[LearningUnit]
) -> object:
    """Run local-only concept extraction (annotation + rule-based + spaCy).

    The LLM strategy is never enabled here. If spaCy (model or package)
    is unavailable, extraction degrades to annotation + rule-based rather
    than failing the plan. ``fail_fast=False`` keeps one bad strategy
    from failing the stage.
    """
    from learning_platform.stages.concept_extractor.annotation_strategy import (
        AnnotationStrategy,
    )
    from learning_platform.stages.concept_extractor.extractor import ConceptExtractor
    from learning_platform.stages.concept_extractor.text_strategy import (
        RuleBasedConceptExtractor,
    )

    strategies: list[object] = [AnnotationStrategy(), RuleBasedConceptExtractor()]
    try:
        from learning_platform.stages.concept_extractor.spacy_strategy import (
            SpacyConceptStrategy,
        )

        strategies.append(SpacyConceptStrategy())
    except Exception:  # noqa: BLE001 — spaCy/model missing; rule-based carries on
        _LOGGER.warning("spaCy unavailable; concept extraction without NLP")
    extractor = ConceptExtractor(strategies=strategies, fail_fast=False)  # type: ignore[arg-type]
    return extractor.extract(document, [], units)  # type: ignore[arg-type]


def build_plan(
    layouts: list[PageLayout],
    *,
    doc_id: UUID,
    title: str,
    concepts: object | None = None,
) -> StudyPlan:
    """Build a sequenced study plan from page layouts (no reads, no writes).

    Raises ``ValueError`` when no layouts or no teachable units are given.
    Pass ``concepts`` to skip extraction (tests, callers with a map).
    """
    from learning_platform.models.document import CanonicalDocument
    from learning_platform.pipeline.document.structure import (
        build_pages_and_units,
        layouts_to_nodes,
    )
    from learning_platform.stages.graph_builder.graph import NetworkxGraphBuilder
    from learning_platform.stages.sequence_builder.sequencer import (
        TopologicalSequenceBuilder,
    )

    if not layouts:
        raise ValueError("Cannot build a study plan with no page layouts")

    built = build_pages_and_units(layouts_to_nodes(layouts))
    if built is None:
        raise ValueError("Cannot build a study plan with no content nodes")
    _, units, nodes = built
    # Stabilize BEFORE the teachable copy: copies preserve ids, so every
    # unit — including modules taught as lessons — carries the same id in
    # the book, the plan, and reprocessing runs.
    stabilize_unit_ids(units, doc_id)
    teachable = teachable_units(units)
    if not [u for u in teachable if u.unit_type in (UnitType.LESSON, UnitType.TOPIC)]:
        raise ValueError(
            "No teachable units (lesson/topic) found; cannot build a study plan"
        )

    document = CanonicalDocument(source=title, title=title, nodes=nodes)
    concept_map = concepts if concepts is not None else _extract_concepts(document, teachable)
    graph = NetworkxGraphBuilder().build(teachable, concept_map)  # type: ignore[arg-type]
    plan = TopologicalSequenceBuilder().build(graph)
    plan.title = title
    _LOGGER.info(
        "Built in-memory study plan for doc %s: %d lessons, %d milestones",
        doc_id,
        plan.total_lessons,
        len(plan.milestones),
    )
    return plan
