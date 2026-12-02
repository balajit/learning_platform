"""Tests for targeted stage reprocessing (subset runs + step requests)."""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.base import Base
from learning_platform.models.document import CanonicalDocument
from learning_platform.pipeline.definition import DocState, PipelineDefinition, StageSpec
from learning_platform.pipeline.document_loop import DocumentLoop, LoopRunContext
from learning_platform.pipeline.errors import MissingStageInputError
from learning_platform.pipeline.event_bus import SimpleEventBus
from learning_platform.services.pipeline_run import PipelineRunRecorder


def _spec(name: str, inputs: tuple[str, ...] = (), output: str = "") -> StageSpec:
    async def _unused(*args: Any) -> Any:  # pragma: no cover
        raise AssertionError("should not run")

    return StageSpec(name=name, run=_unused, inputs=inputs, output=output or name)


def _definition() -> PipelineDefinition:
    return PipelineDefinition(
        stages=(
            _spec("normalizer", (), "document"),
            _spec("page_grouping", ("document",), "pages"),
            _spec("enricher", ("pages",), "pages"),
            _spec("unit_builder", ("pages",), "units"),
            _spec("concept_extractor", ("pages", "units"), "concepts"),
            _spec("graph_builder", ("units", "concepts"), "graph"),
            _spec("sequence_builder", ("graph",), "study_plan"),
        )
    )


def _row(**kwargs: Any) -> SimpleNamespace:
    base = {"id": uuid.uuid4(), "target_stages": None, "cascade_downstream": None}
    base.update(kwargs)
    return SimpleNamespace(**base)


# ── Definition selection ──────────────────────────────────────────────────


def test_select_preserves_definition_order() -> None:
    sub = _definition().select("sequence_builder", "normalizer")
    assert sub.names() == ("normalizer", "sequence_builder")


def test_select_unknown_stage() -> None:
    with pytest.raises(ValueError, match="Unknown stage"):
        _definition().select("nope")


def test_select_duplicate_names_rejected() -> None:
    spec = _spec("a")
    with pytest.raises(ValueError, match="Duplicate"):
        PipelineDefinition(stages=(spec, spec))


# ── Target resolution ─────────────────────────────────────────────────────


def test_resolve_full_definition_without_targets() -> None:
    recorder = PipelineRunRecorder()
    full = _definition()
    assert recorder.resolve_target_definition(_row(), full) is full


def test_resolve_subset_without_cascade() -> None:
    recorder = PipelineRunRecorder()
    effective = recorder.resolve_target_definition(
        _row(target_stages=["graph_builder"], cascade_downstream=False), _definition()
    )
    assert effective.names() == ("graph_builder",)


def test_resolve_cascade_extends_to_end() -> None:
    recorder = PipelineRunRecorder()
    effective = recorder.resolve_target_definition(
        _row(target_stages=["concept_extractor"], cascade_downstream=True), _definition()
    )
    assert effective.names() == ("concept_extractor", "graph_builder", "sequence_builder")


def test_resolve_unknown_target_stage() -> None:
    recorder = PipelineRunRecorder()
    with pytest.raises(ValueError, match="Unknown stage"):
        recorder.resolve_target_definition(_row(target_stages=["nope"]), _definition())


# ── Subset execution with stubs ───────────────────────────────────────────


def _stub_loop(calls: list[str]) -> DocumentLoop:
    def _fn(name: str) -> Any:
        def _run(*args: Any) -> Any:
            calls.append(name)
            if name == "concept_extractor":
                from learning_platform.models.concept import ConceptMap

                return ConceptMap(concepts=[])
            if name == "graph_builder":
                from learning_platform.models.knowledge_graph import KnowledgeGraph

                return KnowledgeGraph(nodes=[], edges=[])
            if name == "sequence_builder":
                from learning_platform.models.sequence import StudyPlan

                return StudyPlan(title="p", lessons=[])
            return args[0] if args else None

        return _run

    definition = PipelineDefinition(
        stages=tuple(
            StageSpec(
                name=name,
                run=_fn(name),
                inputs=inputs,
                output=output,
                post=(lambda s: setattr(s, "annotations", [1])) if name == "enricher" else None,
            )
            for name, inputs, output in [
                ("normalizer", (), "document"),
                ("page_grouping", ("document",), "pages"),
                ("enricher", ("pages",), "pages"),
                ("unit_builder", ("pages",), "units"),
                ("concept_extractor", ("pages", "units"), "concepts"),
                ("graph_builder", ("units", "concepts"), "graph"),
                ("sequence_builder", ("graph",), "study_plan"),
            ]
        )
    )
    return DocumentLoop(
        normalizer=object(),
        enricher=object(),
        unit_builder=object(),
        concept_extractor=object(),
        graph_builder=object(),
        sequence_builder=object(),
        event_bus=SimpleEventBus(),
        definition=definition,
    )


def test_subset_runs_only_requested_stages() -> None:
    calls: list[str] = []
    loop = _stub_loop(calls)
    state = DocState(
        document=SimpleNamespace(source="t"),
        pages=[SimpleNamespace(annotations=[])],
        units=[SimpleNamespace()],
        annotations=[],
        concepts=None,
        graph=None,
    )
    import asyncio

    out = asyncio.run(
        loop.run_stages_async(
            loop.definition.select("concept_extractor"),
            state,
            LoopRunContext(pipeline_id=uuid.uuid4()),
        )
    )
    assert calls == ["concept_extractor"]
    assert out.concepts is not None


def test_subset_missing_input_names_producer() -> None:
    calls: list[str] = []
    loop = _stub_loop(calls)
    state = DocState(document=SimpleNamespace(source="t"))
    import asyncio

    with pytest.raises(MissingStageInputError, match="graph_builder.*units.*unit_builder"):
        asyncio.run(
            loop.run_stages_async(
                loop.definition.select("graph_builder"),
                state,
                LoopRunContext(pipeline_id=uuid.uuid4()),
            )
        )
    assert calls == []


# ── SQLite-backed: request + persist paths ────────────────────────────────


@pytest.fixture
async def engine():
    eng = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


@pytest.fixture
async def session(engine):
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as sess:
        yield sess


async def test_create_entry_round_trips_target_stages(session: AsyncSession) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    repo = DocumentProcessRepository(session)
    row = await repo.create_entry(
        source="a.pdf",
        abs_path="/tmp/a.pdf",
        run_mode="reprocess",
        target_stages=["concept_extractor"],
        cascade_downstream=False,
    )
    assert row.target_stages == ["concept_extractor"]
    assert row.cascade_downstream is False


async def test_request_validation_rejects_bad_stages(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    import learning_platform.service as service_mod
    from learning_platform.service import LearningPlatformService

    calls: list[str] = []
    loop = _stub_loop(calls)
    monkeypatch.setattr(
        service_mod,
        "get_pipeline_orchestrator",
        lambda: SimpleNamespace(_loop=loop),
    )
    svc = LearningPlatformService()
    with pytest.raises(ValueError, match="At least one stage"):
        await svc.request_stage_reprocess(session=session, abs_path="/tmp/a.pdf", stages=[])
    with pytest.raises(ValueError, match="Unknown stage"):
        await svc.request_stage_reprocess(session=session, abs_path="/tmp/a.pdf", stages=["nope"])


async def test_request_stage_reprocess_creates_entry(
    session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    import learning_platform.service as service_mod
    from learning_platform.service import LearningPlatformService

    calls: list[str] = []
    loop = _stub_loop(calls)
    monkeypatch.setattr(
        service_mod,
        "get_pipeline_orchestrator",
        lambda: SimpleNamespace(_loop=loop),
    )
    svc = LearningPlatformService()
    proc_id = await svc.request_stage_reprocess(
        session=session,
        abs_path="/tmp/a.pdf",
        stages=["graph_builder"],
        cascade=True,
    )
    assert isinstance(proc_id, UUID)


async def test_subset_rerun_replaces_only_requested_tables(
    session: AsyncSession,
) -> None:
    """End-to-end: seed DB artifacts, re-run one stage, verify table replacement."""
    from learning_platform.infrastructure.persistence.repositories.concept import (
        ConceptRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document import (
        DocumentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.knowledge_graph import (
        KnowledgeGraphRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.learning_unit import (
        LearningUnitRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.sequence import (
        StudyPlanRepository,
    )
    from learning_platform.models.concept import Concept, ConceptCategory, ConceptMap
    from learning_platform.models.document import (
        CanonicalDocument,
        DocumentMetadata,
        DocumentNode,
        Paragraph,
        StyledText,
        TextRun,
    )
    from learning_platform.models.knowledge_graph import KnowledgeGraph
    from learning_platform.models.learning_unit import Difficulty, LearningUnit, UnitType
    from learning_platform.models.sequence import StudyPlan

    doc_id = uuid.uuid4()

    def _doc() -> CanonicalDocument:
        return CanonicalDocument(
            source="/tmp/e2e.pdf",
            title="E2E",
            metadata=DocumentMetadata(title="E2E", author="T"),
            nodes=[
                DocumentNode(
                    id=uuid.uuid4(),
                    content=Paragraph(text=StyledText(runs=[TextRun(text="hello")])),
                )
            ],
        )

    def _units() -> list[LearningUnit]:
        return [
            LearningUnit(
                id=uuid.uuid4(),
                unit_type=UnitType.LESSON,
                title="L1",
                learning_objectives=[],
                difficulty=Difficulty.BASIC,
                estimated_study_time_minutes=5,
            )
        ]

    # Seed a published, complete run as a document-pipeline persistence would.
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )

    document_repo = DocumentRepository(session)
    baseline_document = _doc()
    await document_repo.save_document(baseline_document, doc_id=doc_id)
    run_repo = ProcessingRunRepository(session)
    baseline_run = await run_repo.create_run(doc_id)
    await run_repo.transition_run(baseline_run.id, "running")
    snapshot = await document_repo.stage_source_snapshot(
        doc_id, baseline_run.id, baseline_document
    )
    await run_repo.select_artifact(baseline_run.id, snapshot.id)
    await LearningUnitRepository(session).save_all_units(
        _units(), doc_id, baseline_run.id
    )
    await ConceptRepository(session).save_concept_map(
        ConceptMap(
            concepts=[
                Concept(
                    id=uuid.uuid4(),
                    name="old-concept",
                    category=ConceptCategory.CONCEPT,
                    importance=0.5,
                    mention_count=1,
                )
            ]
        ),
        doc_id,
        processing_run_id=baseline_run.id,
    )
    await KnowledgeGraphRepository(session).save_graph(
        KnowledgeGraph(nodes=[], edges=[]),
        doc_id,
        processing_run_id=baseline_run.id,
    )
    await StudyPlanRepository(session).save_plan(
        StudyPlan(
            title="P",
            description="d",
            lessons=[],
            milestones=[],
            checkpoints=[],
            total_estimated_minutes=0,
            total_lessons=0,
        ),
        doc_id,
        processing_run_id=baseline_run.id,
    )
    await run_repo.transition_run(baseline_run.id, "completed")
    assert await run_repo.publish_run(doc_id, baseline_run.id)

    # Reprocess request: concept_extractor only, no cascade.
    proc_repo = DocumentProcessRepository(session)
    row = await proc_repo.create_entry(
        source="e2e.pdf",
        abs_path="/tmp/e2e.pdf",
        run_mode="reprocess",
        target_stages=["concept_extractor"],
        cascade_downstream=False,
    )

    calls: list[str] = []
    base_loop = _stub_loop(calls)

    def _extract(pages: Any, units: Any) -> ConceptMap:
        calls.append("concept_extractor")
        return ConceptMap(
            concepts=[
                Concept(
                    id=uuid.uuid4(),
                    name="new-concept",
                    category=ConceptCategory.CONCEPT,
                    importance=0.9,
                    mention_count=3,
                )
            ]
        )

    def _page_group(document: Any) -> list[Any]:
        from types import SimpleNamespace

        calls.append("page_grouping")
        return [SimpleNamespace(annotations=[])]

    from learning_platform.pipeline.definition import PipelineDefinition, StageSpec

    e2e_definition = PipelineDefinition(
        stages=tuple(
            StageSpec(name=spec.name, run=_extract, inputs=spec.inputs, output=spec.output)
            if spec.name == "concept_extractor"
            else (
                StageSpec(name=spec.name, run=_page_group, inputs=spec.inputs, output=spec.output)
                if spec.name == "page_grouping"
                else spec
            )
            for spec in base_loop.definition.stages
        )
    )
    loop = DocumentLoop(
        normalizer=object(),
        enricher=object(),
        unit_builder=object(),
        concept_extractor=object(),
        graph_builder=object(),
        sequence_builder=object(),
        event_bus=SimpleEventBus(),
        definition=e2e_definition,
    )

    recorder = PipelineRunRecorder()
    state, ran = await recorder.run_requested_stages(
        session=session,
        row=row,
        loop=loop,
        file_path="/tmp/e2e.pdf",
        doc_id=doc_id,
        pipeline_id=uuid.uuid4(),
    )
    assert ran == ["page_grouping", "concept_extractor"]
    assert calls == ["page_grouping", "concept_extractor"]

    from learning_platform.services.document_persister import DocumentPersister

    await DocumentPersister().persist_stage_tables(
        session,
        state,
        doc_id,
        ["concept_extractor"],
        processing_run_id=row.processing_run_id,
    )
    concepts = await ConceptRepository(session).find_by_run(doc_id, row.processing_run_id)
    assert [c.name for c in concepts.concepts] == ["new-concept"]
    # Untouched tables keep their rows.
    assert len(await LearningUnitRepository(session).find_by_document(doc_id)) == 1
    assert await KnowledgeGraphRepository(session).find_by_document(doc_id) is not None
