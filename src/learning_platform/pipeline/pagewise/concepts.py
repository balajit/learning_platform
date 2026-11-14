"""Pipeline2 per-unit concepts with degrade-and-backfill semantics.

LLM is a *capability*, not a gate: when the gateway is unreachable the unit
still gets rule/annotation-based concepts and the stage is marked ``degraded``
(``error_code='llm_unavailable'``) so downstream stages proceed.  When the
gateway recovers, :mod:`backfill` reruns this stage with the LLM strategy
and the unit's content version bumps.
"""

from __future__ import annotations

import logging
from uuid import UUID

_LOG = logging.getLogger(__name__)


def _non_llm_strategies() -> list:
    from learning_platform.stages.concept_extractor.annotation_strategy import (
        AnnotationStrategy,
    )
    from learning_platform.stages.concept_extractor.text_strategy import (
        RuleBasedConceptExtractor,
    )

    strategies: list = [AnnotationStrategy(), RuleBasedConceptExtractor()]
    try:
        from learning_platform.stages.concept_extractor.spacy_strategy import (
            SpacyConceptStrategy,
        )

        strategies.append(SpacyConceptStrategy())
    except Exception:  # noqa: BLE001 — spaCy model optional
        _LOG.debug("SpacyConceptStrategy unavailable; skipping")
    return strategies


async def _llm_available() -> bool:
    try:
        from learning_platform.agents.llm.adapter import LLMFactory
        from learning_platform.config import get_settings

        return bool(await LLMFactory.probe_available(get_settings()))
    except Exception:  # noqa: BLE001 — probe failure means unavailable
        return False


async def extract_unit_concepts(
    session: object,
    unit: object,
    *,
    force_llm: bool = False,
) -> str:
    """Extract concepts for one unit. Returns the stage outcome.

    Always runs non-LLM strategies; adds the LLM strategy when the gateway
    probes reachable (or ``force_llm``).  ``complete`` when LLM refined,
    ``degraded`` otherwise.  ConceptMap JSON persists on the unit row.
    """
    from learning_platform.infrastructure.persistence.models.document_units import (
        STAGE_COMPLETE,
        STAGE_CONCEPTS,
        STAGE_DEGRADED,
        STAGE_FAILED,
        STAGE_PROCESSING,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )

    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
    unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
    unit_id: UUID = unit.id  # type: ignore[union-attr]
    await statuses.set_status(unit_id, STAGE_CONCEPTS, STAGE_PROCESSING)
    try:
        from learning_platform.stages.concept_extractor.extractor import ConceptExtractor

        rows = await DocumentPageRepository(session).find_by_unit(unit_id)  # type: ignore[arg-type]
        pages = _pages_from_rows(rows)
        llm_ok = force_llm or await _llm_available()
        strategies = _non_llm_strategies()
        if llm_ok:
            from learning_platform.stages.concept_extractor.llm_strategy import (
                LlmConceptStrategy,
            )

            strategies.append(LlmConceptStrategy())
        concept_map = ConceptExtractor(strategies=strategies).extract_pages(pages, [])
        row = await unit_repo.find_by_id(unit_id)
        row = await session.merge(row)  # type: ignore[union-attr]
        row.concepts_json = concept_map.model_dump(mode="json")
        await session.flush()  # type: ignore[union-attr]
        outcome = STAGE_COMPLETE if llm_ok else STAGE_DEGRADED
        await statuses.set_status(
            unit_id,
            STAGE_CONCEPTS,
            outcome,
            error_code=None if llm_ok else "llm_unavailable",
            error_message=None if llm_ok else "LLM gateway unreachable; rule-based concepts only",
        )
        await session.commit()  # type: ignore[union-attr]
        _LOG.info(
            "concepts: unit %s %s (%d concepts)",
            unit_id,
            outcome,
            len(concept_map.concepts),
        )
        return outcome
    except Exception as exc:  # noqa: BLE001 — per-unit failure, siblings continue
        _LOG.exception("concepts failed for unit %s", unit_id)
        await statuses.set_status(
            unit_id, STAGE_CONCEPTS, STAGE_FAILED, error_message=str(exc)
        )
        await session.commit()  # type: ignore[union-attr]
        return STAGE_FAILED


def _pages_from_rows(rows: list) -> list:
    """Rebuild PageContexts from enriched page rows (canonical node dicts)."""
    from learning_platform.models.document import DocumentNode
    from learning_platform.models.page_context import PageContext

    by_page: dict[int, list] = {}
    for prow in sorted(rows, key=lambda r: r.page_no):
        nodes = []
        for entry in prow.nodes_json or []:
            if isinstance(entry, dict) and entry.get("content", {}).get("type") == "paragraph":
                try:
                    nodes.append(DocumentNode.model_validate(entry))
                except Exception:  # noqa: BLE001 — skip corrupt node dicts
                    continue
        by_page.setdefault(prow.page_no, []).extend(nodes)
    return [
        PageContext(page_number=pno, nodes=nodes) for pno, nodes in sorted(by_page.items())
    ]
