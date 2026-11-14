"""Pipeline2 backfill reconciler — reruns degraded stages when capable.

Runs on the pagewise poll cycle: for each known capability (currently LLM
for concepts), probe; when reachable, rerun every unit stuck in ``degraded``
for that stage, flip to ``complete``, and bump the unit content version so
book-attach/study-plan refresh picks up the new content.
"""

from __future__ import annotations

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

_LOG = logging.getLogger(__name__)


async def reconcile_degraded_concepts(session_factory: async_sessionmaker) -> int:
    """Backfill concept stages degraded on LLM outage. Returns units fixed."""
    from learning_platform.infrastructure.persistence.models.document_units import (
        STAGE_COMPLETE,
        STAGE_CONCEPTS,
        STAGE_DEGRADED,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.pipeline.pagewise.concepts import _llm_available, extract_unit_concepts

    if not await _llm_available():
        return 0
    fixed = 0
    async with session_factory() as session:
        statuses = UnitStageStatusRepository(session)
        owed = await statuses.find_degraded(STAGE_CONCEPTS, limit=100)
        unit_ids = [row.unit_id for row in owed]
    for unit_id in unit_ids:
        async with session_factory() as session:
            unit_repo = DocumentUnitRepository(session)
            statuses = UnitStageStatusRepository(session)
            unit = await unit_repo.find_by_id(unit_id)
            if unit is None:
                continue
            current = await statuses.find_by_unit(unit_id)
            by_stage = {s.stage: s.status for s in current}
            if by_stage.get(STAGE_CONCEPTS) != STAGE_DEGRADED:
                continue
            outcome = await extract_unit_concepts(session, unit, force_llm=True)
            if outcome == STAGE_COMPLETE:
                await unit_repo.bump_version(unit, partial=False)
                await session.commit()
                fixed += 1
                _LOG.info("backfill: unit %s concepts complete", unit_id)
    return fixed


async def unit_needs_refresh(session: object, unit_id: UUID) -> bool:
    """True when a unit has newer content than its book attachment."""
    from learning_platform.infrastructure.persistence.models.document_units import (
        STAGE_BOOK_ATTACH,
        STAGE_COMPLETE,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        UnitStageStatusRepository,
    )

    statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
    by_stage = {s.stage: s.status for s in await statuses.find_by_unit(unit_id)}
    return by_stage.get(STAGE_BOOK_ATTACH) == STAGE_COMPLETE
