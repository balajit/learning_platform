"""Tests for the FastAPI API layer — health, documents, and courses endpoints."""

from __future__ import annotations

import io
from collections.abc import AsyncGenerator
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from learning_platform.api.app import create_app
from learning_platform.api.auth import get_current_user
from learning_platform.api.deps import get_session
from learning_platform.authentication.dependencies import resolve_current_principal
from learning_platform.authentication.principal import AuthenticatedPrincipal
from learning_platform.cache import pipeline_cache
from learning_platform.config import Settings
from learning_platform.models.annotation import (
    Annotation,
    DefinitionAnnotation,
    ObjectiveAnnotation,
)
from learning_platform.models.concept import (
    Concept,
    ConceptCategory,
    ConceptMap,
    ConceptRelationship,
    RelationType,
)
from learning_platform.models.document import (
    CanonicalDocument,
    DocumentNode,
    Heading,
    HeadingLevel,
    StyledText,
    TextRun,
)
from learning_platform.models.knowledge_graph import (
    EdgeType,
    GraphEdge,
    GraphNode,
    KnowledgeGraph,
    NodeType,
)
from learning_platform.models.learning_unit import Difficulty, LearningUnit, UnitType
from learning_platform.models.sequence import (
    Checkpoint,
    CheckpointType,
    Lesson,
    LessonType,
    Milestone,
    StudyPlan,
)
from learning_platform.pipeline.orchestrator import PipelineResult

# ── Fixtures ────────────────────────────────────────────────────────────────


@pytest.fixture()
def settings() -> Settings:
    """Minimal settings for test app."""
    return Settings(
        environment="test",
        database_url="sqlite+aiosqlite:///:memory:",
        debug=True,
        s3_access_key="minioadmin",
        s3_secret_key="minioadmin",
    )


@pytest.fixture()
def app(settings: Settings):
    """Create the FastAPI app with routes wired and auth bypassed."""
    application = create_app(settings)
    application.dependency_overrides[get_current_user] = lambda: {
        "id": 1,
        "email": "test@test.com",
    }
    return application


@pytest.fixture()
def _clear_cache() -> None:
    """Clear the in-memory pipeline cache before and after each test."""
    pipeline_cache.clear()
    yield
    pipeline_cache.clear()


# ── Shared domain fixtures ─────────────────────────────────────────────────


def _make_root_node(doc_id: UUID) -> DocumentNode:
    """Create a minimal root DocumentNode."""
    return DocumentNode(
        id=doc_id,
        content=Heading(
            text=StyledText(runs=[TextRun(text="Test Document")]),
            level=HeadingLevel.CHAPTER,
        ),
        level=1,
    )


def _make_document(doc_id: UUID) -> CanonicalDocument:
    """Create a minimal CanonicalDocument."""
    root = _make_root_node(doc_id)
    doc = CanonicalDocument(
        source="/uploads/test.pdf",
        title="Test Document",
        nodes=[root],
    )
    doc.rebuild_index()
    return doc


def _make_unit(doc_id: UUID) -> LearningUnit:
    """Create a minimal LearningUnit."""
    return LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="Test Lesson",
        description="A test lesson",
        difficulty=Difficulty.BASIC,
        estimated_study_time_minutes=15,
        learning_objectives=["Understand testing"],
    )


def _make_concept(_doc_id: UUID) -> Concept:
    """Create a minimal Concept."""
    return Concept(
        id=uuid4(),
        name="Testing",
        category=ConceptCategory.CONCEPT,
        importance=0.8,
        mention_count=5,
    )


def _make_concept_map(_doc_id: UUID) -> ConceptMap:
    """Create a minimal ConceptMap with one concept and one relationship."""
    c1 = _make_concept(_doc_id)
    c2 = Concept(
        id=uuid4(),
        name="Quality Assurance",
        category=ConceptCategory.CONCEPT,
        importance=0.6,
        mention_count=3,
    )
    rel = ConceptRelationship(
        source_id=c1.id,
        target_id=c2.id,
        relation_type=RelationType.RELATES_TO,
    )
    return ConceptMap(concepts=[c1, c2], relationships=[rel])


def _make_graph(_doc_id: UUID, unit: LearningUnit, concept_map: ConceptMap) -> KnowledgeGraph:
    """Create a minimal KnowledgeGraph."""
    unit_node = GraphNode(
        id=uuid4(),
        node_type=NodeType.UNIT,
        label=unit.title,
        unit_id=unit.id,
    )
    concept_node = GraphNode(
        id=uuid4(),
        node_type=NodeType.CONCEPT,
        label=concept_map.concepts[0].name,
        concept_id=concept_map.concepts[0].id,
    )
    edge = GraphEdge(
        source_id=unit_node.id,
        target_id=concept_node.id,
        edge_type=EdgeType.REFERENCES,
    )
    return KnowledgeGraph(nodes=[unit_node, concept_node], edges=[edge])


def _make_study_plan(_doc_id: UUID, unit: LearningUnit) -> StudyPlan:
    """Create a minimal StudyPlan."""
    milestone_id = uuid4()
    lesson = Lesson(
        id=uuid4(),
        unit_id=unit.id,
        order=0,
        title="Lesson 1",
        lesson_type=LessonType.CORE,
        difficulty="basic",
        estimated_minutes=15,
        milestone_id=milestone_id,
        learning_objectives=["Understand testing", "Apply testing"],
        prerequisites=[uuid4(), uuid4()],
    )
    milestone = Milestone(
        id=milestone_id,
        order=0,
        title="Milestone 1",
        lesson_ids=[lesson.id],
        estimated_minutes=15,
    )
    checkpoint = Checkpoint(
        id=uuid4(),
        milestone_id=milestone_id,
        order=1,
        title="Checkpoint 1",
        checkpoint_type=CheckpointType.SELF_TEST,
        estimated_minutes=10,
        lesson_ids=[lesson.id],
    )
    return StudyPlan(
        title="Test Study Plan",
        description="A test study plan",
        lessons=[lesson],
        milestones=[milestone],
        checkpoints=[checkpoint],
        total_estimated_minutes=25,
        total_lessons=1,
    )


def _make_annotations(_doc_id: UUID) -> list[Annotation]:
    """Create a minimal list of annotations."""
    node_id = uuid4()
    return [
        DefinitionAnnotation(
            node_id=node_id,
            term="Testing",
            definition_text="The act of testing software.",
        ),
        ObjectiveAnnotation(
            node_id=node_id,
            objective_text="Learn to test",
        ),
    ]


def _make_pipeline_result(doc_id: UUID) -> PipelineResult:
    """Build a complete PipelineResult for test use."""
    doc = _make_document(doc_id)
    unit = _make_unit(doc_id)
    concept_map = _make_concept_map(doc_id)
    annotations = _make_annotations(doc_id)
    graph = _make_graph(doc_id, unit, concept_map)
    plan = _make_study_plan(doc_id, unit)
    return PipelineResult(
        document=doc,
        annotations=annotations,
        units=[unit],
        concepts=concept_map,
        graph=graph,
        study_plan=plan,
    )


async def _mock_get_session() -> AsyncGenerator[AsyncMock, None]:
    """Mock get_session dependency that yields a mock session."""
    session = AsyncMock()
    session.get = AsyncMock(return_value=SimpleNamespace(owner_sub="1"))
    yield session


# ══════════════════════════════════════════════════════════════════════════════
# Health endpoint
# ══════════════════════════════════════════════════════════════════════════════


class TestHealthEndpoint:
    """GET /health"""

    @pytest.mark.asyncio
    async def test_health_ok(self, app) -> None:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/health")

        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"


# ══════════════════════════════════════════════════════════════════════════════
# Document Upload
# ══════════════════════════════════════════════════════════════════════════════


class TestDocumentUpload:
    """POST /api/documents/upload"""

    @pytest.mark.asyncio
    async def test_upload_returns_201(self, app, tmp_path: Path) -> None:
        app.dependency_overrides[get_session] = _mock_get_session
        upload_base = tmp_path / "uploads"

        with patch("learning_platform.api.routes.documents.Path") as mock_path:
            original_path = Path

            def _path_factory(p: str | Path) -> Path:
                if isinstance(p, original_path):
                    return p
                if p == "uploads":
                    return upload_base
                return original_path(p)

            mock_path.side_effect = _path_factory

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.post(
                    "/api/documents/upload",
                    files={"file": ("test.pdf", io.BytesIO(b"%PDF-1.4 fake"), "application/pdf")},
                    data={
                        "course_name": "Test Course",
                        "course_id": "123e4567-e89b-12d3-a456-426614174000",
                    },
                )

        assert resp.status_code == 201
        data = resp.json()
        UUID(data["doc_id"])
        assert data["filename"] == "test.pdf"

    @pytest.mark.asyncio
    async def test_upload_empty_content_type_succeeds(self, app, tmp_path: Path) -> None:
        """Upload with a generic content type still works as long as filename is set."""
        app.dependency_overrides[get_session] = _mock_get_session
        upload_base = tmp_path / "uploads"

        with patch("learning_platform.api.routes.documents.Path") as mock_path:
            original_path = Path

            def _path_factory(p: str | Path) -> Path:
                if isinstance(p, original_path):
                    return p
                if p == "uploads":
                    return upload_base
                return original_path(p)

            mock_path.side_effect = _path_factory

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.post(
                    "/api/documents/upload",
                    files={
                        "file": (
                            "data.bin",
                            io.BytesIO(b"\x00\x01\x02"),
                            "application/octet-stream",
                        )
                    },
                    data={
                        "course_name": "Test Course",
                        "course_id": "123e4567-e89b-12d3-a456-426614174000",
                    },
                )

        assert resp.status_code == 201
        assert resp.json()["filename"] == "data.bin"

    @pytest.mark.asyncio
    async def test_upload_rejects_path_traversal_filename(self, app, tmp_path: Path) -> None:
        app.dependency_overrides[get_session] = _mock_get_session
        upload_base = tmp_path / "uploads"

        with patch("learning_platform.api.routes.documents.Path") as mock_path:
            original_path = Path

            def _path_factory(p: str | Path) -> Path:
                if isinstance(p, original_path):
                    return p
                if p == "uploads":
                    return upload_base
                return original_path(p)

            mock_path.side_effect = _path_factory

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.post(
                    "/api/documents/upload",
                    files={
                        "file": (
                            "../../etc/passwd",
                            io.BytesIO(b"x"),
                            "application/octet-stream",
                        )
                    },
                    data={
                        "course_name": "Test Course",
                        "course_id": "123e4567-e89b-12d3-a456-426614174000",
                    },
                )

        assert resp.status_code == 400


# ══════════════════════════════════════════════════════════════════════════════
# Document Process
# ══════════════════════════════════════════════════════════════════════════════


def _test_settings_with_uploads(tmp_path: Path) -> Settings:
    """Settings pointing uploads at tmp_path."""
    return Settings(
        environment="test",
        database_url="sqlite+aiosqlite:///:memory:",
        debug=True,
        s3_access_key="minioadmin",
        s3_secret_key="minioadmin",
        upload_path=str(tmp_path / "uploads"),
    )


async def _sqlite_factory(tmp_path: Path | None = None):
    """Create an in-memory sqlite session factory with LP tables."""
    from sqlalchemy.ext.asyncio import (
        AsyncSession,
        async_sessionmaker,
        create_async_engine,
    )

    from learning_platform.infrastructure.persistence.models import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False), engine


def _enqueue_test_app(tmp_path: Path):
    """App whose uploads and DB session both live under tmp_path."""
    application = create_app(_test_settings_with_uploads(tmp_path))
    application.dependency_overrides[get_current_user] = lambda: {
        "id": 1,
        "email": "test@test.com",
    }
    return application


class TestDocumentProcess:
    """POST /api/documents/{doc_id}/process — single-pipeline enqueue (202)."""

    @pytest.mark.asyncio
    async def test_process_enqueues_pipeline(self, tmp_path: Path) -> None:
        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        (upload_dir / "test.pdf").write_bytes(b"fake")

        application = _enqueue_test_app(tmp_path)
        factory, engine = await _sqlite_factory()
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                resp = await client.post(f"/api/documents/{doc_id}/process")

            assert resp.status_code == 202
            data = resp.json()
            assert data["doc_id"] == str(doc_id)
            assert data["run_mode"] == "default"
            assert UUID(data["process_id"])

            async with factory() as session:
                from learning_platform.infrastructure.persistence.repositories.document_process import (
                    DocumentProcessRepository,
                )

                repo = DocumentProcessRepository(session)
                row = await repo.find_active_by_abs_path(str((upload_dir / "test.pdf").resolve()))
                assert row is not None
                assert row.run_mode == "default"
                assert row.status == "pending"
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_agents_only_without_book_returns_404(self, tmp_path: Path) -> None:
        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        (upload_dir / "test.pdf").write_bytes(b"fake")

        application = _enqueue_test_app(tmp_path)
        factory, engine = await _sqlite_factory()
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                resp = await client.post(
                    f"/api/documents/{doc_id}/process", params={"agents_only": "true"}
                )

            assert resp.status_code == 404
            assert "no book" in resp.json()["detail"].lower()
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_agents_only_enqueues_exact_current_revision(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from learning_platform.core.source_identity import document_id_for_path
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.book import BookRepository
        from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
            BookReadinessAssessmentRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        source_path = upload_dir / "test.pdf"
        source_path.write_bytes(b"fake")
        canonical_document_id = document_id_for_path(str(source_path.resolve()))
        processing_run_id = uuid4()
        revision_id = uuid4()
        plan_version_id = uuid4()
        assessment_id = uuid4()
        process_id = uuid4()
        agent_process_id = uuid4()

        revision_lookup = AsyncMock(return_value=SimpleNamespace(id=revision_id))
        assessment_lookup = AsyncMock(
            return_value=SimpleNamespace(
                id=assessment_id,
                processing_run_id=processing_run_id,
                book_revision_id=revision_id,
                study_plan_version_id=plan_version_id,
                authorization_eligible=True,
                readiness=SimpleNamespace(
                    learning_readiness=SimpleNamespace(value="ready")
                ),
            )
        )
        active_lookup = AsyncMock(return_value=None)
        latest_lookup = AsyncMock(return_value=SimpleNamespace(id=process_id))
        enqueue = AsyncMock(return_value=SimpleNamespace(id=agent_process_id))
        monkeypatch.setattr(BookRepository, "find_current_revision_by_document", revision_lookup)
        monkeypatch.setattr(
            BookReadinessAssessmentRepository,
            "find_current_for_document",
            assessment_lookup,
        )
        monkeypatch.setattr(
            BookReadinessAssessmentRepository,
            "find_current_run_artifact",
            AsyncMock(
                return_value=SimpleNamespace(
                    processing_run_id=processing_run_id,
                    book_revision_id=revision_id,
                    study_plan_version_id=plan_version_id,
                )
            ),
        )
        monkeypatch.setattr(DocumentProcessRepository, "find_active_by_abs_path", active_lookup)
        monkeypatch.setattr(DocumentProcessRepository, "find_latest_by_abs_path", latest_lookup)
        monkeypatch.setattr(AgentProcessRepository, "create_entry", enqueue)

        application = _enqueue_test_app(tmp_path)
        factory, engine = await _sqlite_factory()
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                response = await client.post(
                    f"/api/documents/{doc_id}/process", params={"agents_only": "true"}
                )

            assert response.status_code == 202
            assert response.json()["agent_process_id"] == str(agent_process_id)
            revision_lookup.assert_awaited_once_with(canonical_document_id)
            enqueue.assert_awaited_once_with(
                canonical_document_id,
                processing_run_id=processing_run_id,
                book_revision_id=revision_id,
                study_plan_version_id=plan_version_id,
                readiness_assessment_id=assessment_id,
                document_process_id=process_id,
            )
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_agents_only_rejects_non_ready_current_revision(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from learning_platform.infrastructure.persistence.repositories.agent_process import (
            AgentProcessRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.book import BookRepository
        from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
            BookReadinessAssessmentRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        (upload_dir / "test.pdf").write_bytes(b"fake")
        revision_id = uuid4()
        plan_version_id = uuid4()
        assessment_id = uuid4()
        processing_run_id = uuid4()

        monkeypatch.setattr(
            BookRepository,
            "find_current_revision_by_document",
            AsyncMock(return_value=SimpleNamespace(id=revision_id)),
        )
        monkeypatch.setattr(
            BookReadinessAssessmentRepository,
            "find_current_for_document",
            AsyncMock(
                return_value=SimpleNamespace(
                    id=assessment_id,
                    processing_run_id=processing_run_id,
                    book_revision_id=revision_id,
                    study_plan_version_id=plan_version_id,
                    authorization_eligible=False,
                    readiness=SimpleNamespace(
                        learning_readiness=SimpleNamespace(value="blocked")
                    ),
                )
            ),
        )
        monkeypatch.setattr(
            BookReadinessAssessmentRepository,
            "find_current_run_artifact",
            AsyncMock(
                return_value=SimpleNamespace(
                    processing_run_id=processing_run_id,
                    book_revision_id=revision_id,
                    study_plan_version_id=plan_version_id,
                )
            ),
        )
        monkeypatch.setattr(
            DocumentProcessRepository, "find_active_by_abs_path", AsyncMock(return_value=None)
        )
        monkeypatch.setattr(
            DocumentProcessRepository, "find_latest_by_abs_path", AsyncMock(return_value=None)
        )
        enqueue = AsyncMock()
        monkeypatch.setattr(AgentProcessRepository, "create_entry", enqueue)

        application = _enqueue_test_app(tmp_path)
        factory, engine = await _sqlite_factory()
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                response = await client.post(
                    f"/api/documents/{doc_id}/process", params={"agents_only": "true"}
                )

            assert response.status_code == 409
            assert "READY StudyPlan assessment" in response.json()["detail"]
            enqueue.assert_not_awaited()
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_process_conflict_when_active(self, tmp_path: Path) -> None:
        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        (upload_dir / "test.pdf").write_bytes(b"fake")

        application = _enqueue_test_app(tmp_path)
        factory, engine = await _sqlite_factory()
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            abs_path = str((upload_dir / "test.pdf").resolve())
            async with factory() as session:
                from learning_platform.infrastructure.persistence.repositories.document_process import (
                    DocumentProcessRepository,
                )

                await DocumentProcessRepository(session).create_entry("test.pdf", abs_path)
                await session.commit()

            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                resp = await client.post(f"/api/documents/{doc_id}/process")

            assert resp.status_code == 409
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_process_missing_document_returns_404(self, app, tmp_path: Path) -> None:
        doc_id = uuid4()
        nonexistent = tmp_path / "nonexistent"

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen

        with patch("learning_platform.api.routes.documents.Path") as mock_path_cls:
            original_path = Path

            def _path_factory(p: str | Path) -> Path:
                if isinstance(p, original_path):
                    return p
                if p == "uploads":
                    return nonexistent
                return original_path(p)

            mock_path_cls.side_effect = _path_factory

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.post(f"/api/documents/{doc_id}/process")

        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    @pytest.mark.asyncio
    async def test_process_forbidden_when_upload_owner_mismatch(self, app, tmp_path: Path) -> None:
        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        (upload_dir / "test.pdf").write_bytes(b"fake")
        (upload_dir / ".owner_sub").write_text("another-user", encoding="utf-8")

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen

        with patch("learning_platform.api.routes.documents.Path") as mock_path_cls:
            original_path = Path

            def _path_factory(p: str | Path) -> Path:
                if isinstance(p, original_path):
                    return p
                if p == "uploads":
                    return tmp_path / "uploads"
                return original_path(p)

            mock_path_cls.side_effect = _path_factory

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.post(f"/api/documents/{doc_id}/process")

        assert resp.status_code == 403


# ══════════════════════════════════════════════════════════════════════════════
# Document Tree
# ══════════════════════════════════════════════════════════════════════════════


class TestDocumentTree:
    """GET /api/documents/{doc_id}/tree"""

    @pytest.mark.asyncio
    async def test_tree_from_cache(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/tree")

        assert resp.status_code == 200
        data = resp.json()
        assert data["doc_id"] == str(doc_id)
        assert data["title"] == "Test Document"
        assert data["total_nodes"] >= 1
        assert data["root"] is not None

    @pytest.mark.asyncio
    async def test_tree_not_found_returns_404(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()

        mock_repo = AsyncMock()
        mock_repo.find_by_id = AsyncMock(return_value=None)

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen

        with patch(
            "learning_platform.api.routes.documents.DocumentRepository",
            return_value=mock_repo,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/api/documents/{doc_id}/tree")

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_tree_forbidden_when_owner_mismatch(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()

        mock_repo = AsyncMock()
        mock_repo.find_by_id = AsyncMock(return_value=SimpleNamespace(owner_sub="1"))

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen
        app.dependency_overrides[get_current_user] = lambda: {
            "id": 2,
            "email": "other@test.com",
        }

        with patch(
            "learning_platform.api.routes.documents.DocumentRepository",
            return_value=mock_repo,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/api/documents/{doc_id}/tree")

        assert resp.status_code == 403


# ══════════════════════════════════════════════════════════════════════════════
# Document Enrich
# ══════════════════════════════════════════════════════════════════════════════


class TestDocumentEnrich:
    """POST /api/documents/{doc_id}/enrich"""

    @pytest.mark.asyncio
    async def test_enrich_returns_cached_when_available(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.post(f"/api/documents/{doc_id}/enrich")

        assert resp.status_code == 200
        assert resp.json()["message"] == "Document already processed (cached result)"

    @pytest.mark.asyncio
    async def test_enrich_enqueues_pipeline_when_not_cached(self, tmp_path: Path) -> None:
        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        (upload_dir / "test.pdf").write_bytes(b"fake")

        application = _enqueue_test_app(tmp_path)
        factory, engine = await _sqlite_factory()
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                resp = await client.post(f"/api/documents/{doc_id}/enrich")

            assert resp.status_code == 202
            data = resp.json()
            assert data["doc_id"] == str(doc_id)
            assert data["run_mode"] == "default"
            assert UUID(data["process_id"])
        finally:
            await engine.dispose()

    @pytest.mark.asyncio
    async def test_enrich_forbidden_when_owner_mismatch(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()

        mock_repo = AsyncMock()
        mock_repo.find_by_id = AsyncMock(return_value=SimpleNamespace(owner_sub="owner-123"))

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen
        app.dependency_overrides[get_current_user] = lambda: {
            "id": 1,
            "email": "other@test.com",
        }

        with patch(
            "learning_platform.api.routes.documents.DocumentRepository",
            return_value=mock_repo,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.post(f"/api/documents/{doc_id}/enrich")

        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_enrich_enqueue_conflict_when_active(self, tmp_path: Path) -> None:
        doc_id = uuid4()
        upload_dir = tmp_path / "uploads" / str(doc_id)
        upload_dir.mkdir(parents=True)
        (upload_dir / ".owner_sub").write_text("1", encoding="utf-8")
        (upload_dir / "test.pdf").write_bytes(b"fake")

        application = _enqueue_test_app(tmp_path)
        factory, engine = await _sqlite_factory()
        try:

            async def _session_gen():
                async with factory() as session:
                    yield session

            application.dependency_overrides[get_session] = _session_gen
            abs_path = str((upload_dir / "test.pdf").resolve())
            async with factory() as session:
                from learning_platform.infrastructure.persistence.repositories.document_process import (
                    DocumentProcessRepository,
                )

                await DocumentProcessRepository(session).create_entry("test.pdf", abs_path)
                await session.commit()

            async with AsyncClient(
                transport=ASGITransport(app=application), base_url="http://test"
            ) as client:
                resp = await client.post(f"/api/documents/{doc_id}/enrich")

            assert resp.status_code == 409
        finally:
            await engine.dispose()


# ══════════════════════════════════════════════════════════════════════════════
# Learning Units
# ══════════════════════════════════════════════════════════════════════════════


class TestLearningUnits:
    """GET /api/documents/{doc_id}/units"""

    @pytest.mark.asyncio
    async def test_units_from_cache(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/units")

        assert resp.status_code == 200
        data = resp.json()
        assert data["doc_id"] == str(doc_id)
        assert data["count"] == 1
        assert data["units"][0]["title"] == "Test Lesson"
        assert data["units"][0]["unit_type"] == "lesson"
        assert data["units"][0]["difficulty"] == "basic"

    @pytest.mark.asyncio
    async def test_units_not_found_returns_404(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()

        mock_repo = AsyncMock()
        mock_repo.find_by_document = AsyncMock(return_value=[])
        mock_document_repo = AsyncMock()
        mock_document_repo.find_by_id = AsyncMock(return_value=None)

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen

        with (
            patch(
                "learning_platform.api.routes.documents.DocumentRepository",
                return_value=mock_document_repo,
            ),
            patch(
                "learning_platform.api.routes.documents.LearningUnitRepository",
                return_value=mock_repo,
            ),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/api/documents/{doc_id}/units")

        assert resp.status_code == 404


# ══════════════════════════════════════════════════════════════════════════════
# Concept Graph
# ══════════════════════════════════════════════════════════════════════════════


class TestConceptGraph:
    """GET /api/documents/{doc_id}/concepts"""

    @pytest.mark.asyncio
    async def test_concepts_from_cache(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/concepts")

        assert resp.status_code == 200
        data = resp.json()
        assert data["doc_id"] == str(doc_id)
        assert data["total_concepts"] == 2
        assert data["total_relationships"] == 1
        names = {c["name"] for c in data["concepts"]}
        assert "Testing" in names
        assert "Quality Assurance" in names

    @pytest.mark.asyncio
    async def test_concepts_not_found_returns_404(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()

        mock_repo = AsyncMock()
        mock_repo.find_by_document = AsyncMock(return_value=ConceptMap())
        mock_document_repo = AsyncMock()
        mock_document_repo.find_by_id = AsyncMock(return_value=None)

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen

        with (
            patch(
                "learning_platform.api.routes.documents.DocumentRepository",
                return_value=mock_document_repo,
            ),
            patch(
                "learning_platform.api.routes.documents.ConceptRepository",
                return_value=mock_repo,
            ),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/api/documents/{doc_id}/concepts")

        assert resp.status_code == 404


# ══════════════════════════════════════════════════════════════════════════════
# Study Plan
# ══════════════════════════════════════════════════════════════════════════════


class TestStudyPlan:
    """GET /api/documents/{doc_id}/study-plan"""

    @pytest.mark.asyncio
    async def test_study_plan_from_cache(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/study-plan")

        assert resp.status_code == 200
        data = resp.json()
        assert data["doc_id"] == str(doc_id)
        assert data["title"] == "Test Study Plan"
        assert data["total_lessons"] == 1
        assert data["total_estimated_minutes"] == 25
        assert len(data["lessons"]) == 1
        assert len(data["milestones"]) == 1
        assert len(data["checkpoints"]) == 1
        assert data["lessons"][0]["lesson_type"] == "core"
        assert data["lessons"][0]["difficulty"] == "basic"
        assert data["lessons"][0]["learning_objectives"] == [
            "Understand testing",
            "Apply testing",
        ]
        assert data["lessons"][0]["prerequisites"] == [
            str(value) for value in result.study_plan.lessons[0].prerequisites
        ]
        assert data["milestones"][0]["lesson_count"] == 1
        assert data["checkpoints"][0]["checkpoint_type"] == "self_test"

    @pytest.mark.asyncio
    async def test_study_plan_empty_metadata_serializes_as_empty_arrays(
        self, app, _clear_cache: None
    ) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        result.study_plan.lessons[0].learning_objectives = []
        result.study_plan.lessons[0].prerequisites = []
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/study-plan")

        assert resp.status_code == 200
        assert resp.json()["lessons"][0]["learning_objectives"] == []
        assert resp.json()["lessons"][0]["prerequisites"] == []

    @pytest.mark.asyncio
    async def test_study_plan_openapi_includes_additive_metadata_fields(self, app) -> None:
        schema = app.openapi()["components"]["schemas"]["LessonResponse"]

        assert schema["properties"]["learning_objectives"]["type"] == "array"
        assert schema["properties"]["prerequisites"]["type"] == "array"
        assert "title" in schema["properties"]
        assert "unit_id" in schema["properties"]

    @pytest.mark.asyncio
    async def test_study_plan_cached_lessons_are_ordered_deterministically(
        self, app, _clear_cache: None
    ) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        first = result.study_plan.lessons[0].model_copy(update={"order": 2, "title": "Second"})
        second = result.study_plan.lessons[0].model_copy(update={"order": 1, "title": "First"})
        result.study_plan.lessons = [first, second]
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/study-plan")

        assert resp.status_code == 200
        assert [lesson["title"] for lesson in resp.json()["lessons"]] == [
            "First",
            "Second",
        ]

    @pytest.mark.asyncio
    async def test_cached_missing_plan_returns_404(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()
        pipeline_cache.set(str(doc_id), SimpleNamespace(study_plan=None))

        app.dependency_overrides[get_session] = _mock_get_session
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/study-plan")

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_study_plan_not_found_returns_404(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()

        mock_repo = AsyncMock()
        mock_repo.find_by_document = AsyncMock(return_value=None)
        mock_document_repo = AsyncMock()
        mock_document_repo.find_by_id = AsyncMock(return_value=None)

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            yield AsyncMock()

        app.dependency_overrides[get_session] = _mock_session_gen

        with (
            patch(
                "learning_platform.api.routes.documents.DocumentRepository",
                return_value=mock_document_repo,
            ),
            patch(
                "learning_platform.api.routes.documents.StudyPlanRepository",
                return_value=mock_repo,
            ),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/api/documents/{doc_id}/study-plan")

        assert resp.status_code == 404


# ══════════════════════════════════════════════════════════════════════════════
# JSON Export
# ══════════════════════════════════════════════════════════════════════════════


class TestJsonExport:
    """GET /api/documents/{doc_id}/export/json"""

    @pytest.mark.asyncio
    async def test_export_json_from_cache(self, app, _clear_cache: None, tmp_path: Path) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        pipeline_cache.set(str(doc_id), result)

        app.dependency_overrides[get_session] = _mock_get_session

        real_export_dir = tmp_path / "exports" / str(doc_id)
        real_export_dir.mkdir(parents=True)

        with patch("learning_platform.api.routes.documents.Path") as mock_path_cls:
            mock_path_cls.side_effect = lambda p: real_export_dir if not isinstance(p, Path) else p
            mock_path_cls.return_value = real_export_dir

            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/api/documents/{doc_id}/export/json")

        assert resp.status_code == 200
        data = resp.json()
        assert data["doc_id"] == str(doc_id)
        assert data["source"] == "/uploads/test.pdf"
        assert data["title"] == "Test Document"
        assert data["units_count"] == 1
        assert data["concepts_count"] == 2
        assert data["graph_nodes"] == 2
        assert data["lessons"] == 1
        assert len(data["files"]) == 6

    @pytest.mark.asyncio
    async def test_export_json_not_found_returns_404(self, app, _clear_cache: None) -> None:
        doc_id = uuid4()

        app.dependency_overrides[get_session] = _mock_get_session

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get(f"/api/documents/{doc_id}/export/json")

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_export_json_forbidden_when_owner_mismatch(
        self, app, _clear_cache: None
    ) -> None:
        doc_id = uuid4()
        result = _make_pipeline_result(doc_id)
        pipeline_cache.set(str(doc_id), result)

        mock_repo = AsyncMock()
        mock_repo.find_by_id = AsyncMock(return_value=SimpleNamespace(owner_sub="owner-1"))

        app.dependency_overrides[get_session] = _mock_get_session
        app.dependency_overrides[get_current_user] = lambda: {
            "id": 999,
            "email": "other@test.com",
        }

        with patch(
            "learning_platform.api.routes.documents.DocumentRepository",
            return_value=mock_repo,
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app), base_url="http://test"
            ) as client:
                resp = await client.get(f"/api/documents/{doc_id}/export/json")

        assert resp.status_code == 403


# ══════════════════════════════════════════════════════════════════════════════
# Courses
# ══════════════════════════════════════════════════════════════════════════════


class TestCoursesEndpoint:
    """GET /api/courses/"""

    @pytest.mark.asyncio
    async def test_list_courses_empty(self, app) -> None:
        organization_id = uuid4()
        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            mock_session = AsyncMock()
            mock_result = MagicMock()
            mock_result.mappings.return_value.all.return_value = []
            mock_session.execute = AsyncMock(return_value=mock_result)
            yield mock_session

        app.dependency_overrides[get_session] = _mock_session_gen
        app.dependency_overrides[resolve_current_principal] = lambda: AuthenticatedPrincipal(
            issuer="test-issuer", subject="test-subject"
        )

        with patch(
            "learning_platform.api.routes.courses.CourseService.list_courses",
            new=AsyncMock(return_value=[]),
        ):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.get(f"/api/courses/organizations/{organization_id}")

        assert resp.status_code == 200
        data = resp.json()
        assert data["courses"] == []
        assert data["count"] == 0

    @pytest.mark.asyncio
    async def test_list_courses_with_data(self, app) -> None:
        organization_id = uuid4()
        course = SimpleNamespace(
            id=uuid4(),
            title="Python 101",
            description="Learn Python",
            number_of_credits=0,
            difficulty="beginner",
            subject=None,
            level=None,
            organization_id=organization_id,
        )

        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            mock_session = AsyncMock()
            yield mock_session

        app.dependency_overrides[get_session] = _mock_session_gen
        app.dependency_overrides[resolve_current_principal] = lambda: AuthenticatedPrincipal(
            issuer="test-issuer", subject="test-subject"
        )

        with patch(
            "learning_platform.api.routes.courses.CourseService.list_courses",
            new=AsyncMock(return_value=[course]),
        ):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.get(f"/api/courses/organizations/{organization_id}")

        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 1
        assert data["courses"][0]["title"] == "Python 101"
        assert data["courses"][0]["description"] == "Learn Python"

    @pytest.mark.asyncio
    async def test_list_courses_db_error_returns_500(self, app) -> None:
        organization_id = uuid4()
        async def _mock_session_gen() -> AsyncGenerator[AsyncMock, None]:
            mock_session = AsyncMock()
            mock_session.execute = AsyncMock(side_effect=RuntimeError("DB down"))
            yield mock_session

        app.dependency_overrides[get_session] = _mock_session_gen
        app.dependency_overrides[resolve_current_principal] = lambda: AuthenticatedPrincipal(
            issuer="test-issuer", subject="test-subject"
        )

        with patch(
            "learning_platform.api.routes.courses.CourseService.list_courses",
            new=AsyncMock(side_effect=SQLAlchemyError("DB down")),
        ):
            async with AsyncClient(
                transport=ASGITransport(app=app, raise_app_exceptions=False),
                base_url="http://test",
            ) as client:
                resp = await client.get(f"/api/courses/organizations/{organization_id}")

        assert resp.status_code == 503
        data = resp.json()
        assert data["detail"] == "Course service is unavailable"


@pytest.mark.asyncio
async def test_legacy_document_authorization_denies_missing_upload_marker(tmp_path: Path) -> None:
    from fastapi import HTTPException

    from learning_platform.api.routes.documents_common import authorize_upload_owner

    upload_dir = tmp_path / "unowned-upload"
    upload_dir.mkdir()
    (upload_dir / "source.pdf").write_bytes(b"test")
    with pytest.raises(HTTPException) as exc:
        authorize_upload_owner(upload_dir, {"sub": "caller"})
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_legacy_document_authorization_denies_missing_persisted_owner() -> None:
    from fastapi import HTTPException

    from learning_platform.api.routes.documents_common import (
        authorize_persisted_document_owner,
    )

    repository = AsyncMock()
    repository.find_by_id = AsyncMock(return_value=SimpleNamespace(owner_sub=None))
    with patch(
        "learning_platform.api.routes.documents_common.get_document_repository_class",
        return_value=lambda session: repository,
    ), pytest.raises(HTTPException) as exc:
        await authorize_persisted_document_owner(
            AsyncMock(), uuid4(), {"sub": "caller"}
        )
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_legacy_document_authorization_denies_missing_persisted_row() -> None:
    from fastapi import HTTPException

    from learning_platform.api.routes.documents_common import (
        authorize_persisted_document_owner,
    )

    repository = AsyncMock()
    repository.find_by_id = AsyncMock(return_value=None)
    with patch(
        "learning_platform.api.routes.documents_common.get_document_repository_class",
        return_value=lambda session: repository,
    ), pytest.raises(HTTPException) as exc:
        await authorize_persisted_document_owner(
            AsyncMock(), uuid4(), {"sub": "caller"}
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_uploaded_document_can_be_authorized_before_persistence(tmp_path: Path) -> None:
    from learning_platform.api.routes.documents_common import (
        authorize_persisted_document_owner,
        authorize_upload_owner,
    )

    repository = AsyncMock()
    repository.find_by_id = AsyncMock(return_value=None)
    upload_dir = tmp_path / "pending-upload"
    upload_dir.mkdir()
    (upload_dir / ".owner_sub").write_text("caller", encoding="utf-8")
    with patch(
        "learning_platform.api.routes.documents_common.get_document_repository_class",
        return_value=lambda session: repository,
    ):
        persisted = await authorize_persisted_document_owner(
            AsyncMock(), uuid4(), {"sub": "caller"}, allow_missing=True
        )
    assert persisted is False
    authorize_upload_owner(upload_dir, {"sub": "caller"})
