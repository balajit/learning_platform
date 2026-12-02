"""Figure image render/persist/hydrate tests."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest.fixture
async def session_factory():
    from learning_platform.infrastructure.persistence.models import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _pdf_with_rect(path: str) -> str:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.draw_rect(pymupdf.Rect(50, 50, 250, 250))
    page.insert_text((60, 300), "hello", fontsize=11)
    doc.save(path)
    doc.close()
    return path


async def test_render_figure_png(tmp_path) -> None:
    import pymupdf

    from learning_platform.pipeline.pagewise.images import render_figure_png

    pdf = _pdf_with_rect(str(tmp_path / "fig.pdf"))
    doc = pymupdf.open(pdf)
    try:
        data = render_figure_png(doc[0], (50.0, 50.0, 250.0, 250.0), dpi=72)
    finally:
        doc.close()
    assert data is not None and data[:8] == b"\x89PNG\r\n\x1a\n"


async def test_persist_and_hydrate_roundtrip(session_factory, tmp_path) -> None:
    from types import SimpleNamespace

    from learning_platform.models.document import CanonicalDocument, DocumentNode
    from learning_platform.pipeline.pagewise.images import (
        hydrate_figures,
        persist_figure_images,
    )

    pdf = _pdf_with_rect(str(tmp_path / "fig.pdf"))
    node = DocumentNode.model_validate(
        {
            "content": {"type": "figure"},
            "page": 1,
            "bbox": {"x": 50.0, "y": 50.0, "width": 200.0, "height": 200.0},
        }
    )
    row = SimpleNamespace(
        page_no=1,
        nodes_json=[node.model_dump(mode="json")],
    )
    async with session_factory() as session:
        from learning_platform.infrastructure.persistence.repositories.document import (
            DocumentRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        process = await DocumentProcessRepository(session).create_entry(source=pdf, abs_path=pdf)
        doc_id = process.document_id
        processing_run_id = process.processing_run_id
        assert doc_id is not None and processing_run_id is not None
        document = CanonicalDocument(source=pdf, title="fig.pdf", nodes=[node]).model_copy(
            update={"id": doc_id}
        )
        snapshot = await DocumentRepository(session).stage_source_snapshot(
            doc_id, processing_run_id, document
        )
        n = await persist_figure_images(
            session,
            doc_id,
            pdf,
            [row],
            processing_run_id=processing_run_id,
            source_snapshot_id=snapshot.id,
        )
        assert n == 1
        await session.commit()

    async with session_factory() as session:
        from learning_platform.infrastructure.persistence.repositories.document_image import (
            DocumentImageRepository,
        )

        image_map = await DocumentImageRepository(session).find_all_for_run(
            doc_id, processing_run_id
        )
        assert len(image_map) == 1

        nodes = [
            DocumentNode.model_validate(e)
            for e in row.nodes_json  # type: ignore[union-attr]
        ]
        assert nodes[0].content.image_base64 is None
        hydrated = await hydrate_figures(
            session, doc_id, nodes, processing_run_id=processing_run_id
        )
        assert hydrated == 1
        assert nodes[0].content.image_base64 is not None
