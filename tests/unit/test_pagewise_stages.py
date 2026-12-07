"""Deep-capture, concepts-degrade, and book-attach tests (real PDF + fakes)."""

from __future__ import annotations

import shutil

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


@pytest.fixture
def albert_pdf(tmp_path) -> str:
    try:
        return shutil.copy("tests/unit/fixtures/pdfs/albert_50p.pdf", tmp_path / "albert.pdf")
    except FileNotFoundError:
        pytest.skip("tests/unit/fixtures/pdfs/albert_50p.pdf fixture not present")
    raise AssertionError("unreachable")


def test_pages_from_rows_preserves_all_content_types() -> None:
    from types import SimpleNamespace

    from learning_platform.models.document import (
        DocumentNode,
        Heading,
        HeadingLevel,
        Paragraph,
        StyledText,
        TextRun,
    )
    from learning_platform.pipeline.pagewise.nodes import pages_from_rows

    def para(text: str) -> dict:
        return DocumentNode(
            content=Paragraph(text=StyledText(runs=[TextRun(text=text)])),
            page=1,
        ).model_dump(mode="json")

    def head(text: str) -> dict:
        return DocumentNode(
            content=Heading(
                text=StyledText(runs=[TextRun(text=text)]), level=HeadingLevel.SECTION
            ),
            page=1,
        ).model_dump(mode="json")

    rows = [
        SimpleNamespace(page_no=1, nodes_json=[para("body"), head("Title"), {"junk": 1}]),
        SimpleNamespace(page_no=2, nodes_json=[para("more")]),
    ]
    pages = pages_from_rows(rows)
    assert [p.page_number for p in pages] == [1, 2]
    types = [type(n.content).__name__ for n in pages[0].nodes]
    assert types == ["Paragraph", "Heading"]


def test_pages_from_rows_flattens_duplicate_nested_nodes_once() -> None:
    from types import SimpleNamespace

    from learning_platform.models.document import (
        DocumentNode,
        Heading,
        HeadingLevel,
        Paragraph,
        StyledText,
        TextRun,
    )
    from learning_platform.pipeline.pagewise.nodes import pages_from_rows

    child = DocumentNode(
        content=Paragraph(text=StyledText(runs=[TextRun(text="nested text")]))
    ).model_dump(mode="json")
    parent = DocumentNode(
        content=Heading(
            text=StyledText(runs=[TextRun(text="Parent")]),
            level=HeadingLevel.SECTION,
        ),
        children=[DocumentNode.model_validate(child)],
    ).model_dump(mode="json")

    pages = pages_from_rows([SimpleNamespace(page_no=1, nodes_json=[parent, child])])

    assert [type(node.content).__name__ for node in pages[0].nodes] == [
        "Heading",
        "Paragraph",
    ]
    assert len({node.id for node in pages[0].nodes}) == 2
    assert all(not node.children for node in pages[0].nodes)


def test_run_batch_maps_pages_and_skips_unknown(tmp_path) -> None:
    import pymupdf

    from learning_platform.models.document import (
        CanonicalDocument,
        DocumentEnvelope,
        DocumentMetadata,
        DocumentNode,
        Paragraph,
        StyledText,
        TextRun,
    )
    from learning_platform.pipeline.pagewise.deep_capture import _run_batch

    src = pymupdf.open()
    for _ in range(3):
        src.new_page()
    pdf = str(tmp_path / "src.pdf")
    src.save(pdf)
    src.close()

    def _node(text, page):
        return DocumentNode(
            content=Paragraph(text=StyledText(runs=[TextRun(text=text)])),
            page=page,
        )

    class FakeParser:
        def parse(self, source: str):
            return DocumentEnvelope(
                documents=[
                    CanonicalDocument(
                        source=source,
                        title="b",
                        metadata=DocumentMetadata(title="b"),
                        nodes=[
                            _node("p1a", 1),
                            _node("p1b", 1),
                            _node("p3a", 3),
                            _node("nopage", 0),
                            _node("far", 99),
                        ],
                    )
                ]
            )

    out = _run_batch(FakeParser(), pdf, [10, 20, 30])
    texts = [[n["content"]["text"]["runs"][0]["text"] for n in page_nodes] for page_nodes in out]
    assert texts[0] == ["p1a", "p1b"]
    assert texts[1] == []
    assert texts[2] == ["p3a"]
    assert all(n["page"] in (10, 20, 30) for page_nodes in out for n in page_nodes)


def test_run_batch_places_nested_children_on_own_page(tmp_path) -> None:
    import pymupdf

    from learning_platform.models.document import (
        CanonicalDocument,
        DocumentEnvelope,
        DocumentMetadata,
        DocumentNode,
        Paragraph,
        StyledText,
        TextRun,
    )
    from learning_platform.pipeline.pagewise.deep_capture import _run_batch

    src = pymupdf.open()
    for _ in range(2):
        src.new_page()
    pdf = str(tmp_path / "src.pdf")
    src.save(pdf)
    src.close()

    def _para(text):
        return Paragraph(text=StyledText(runs=[TextRun(text=text)]))

    child = DocumentNode(content=_para("child-on-2"), page=2)
    parent = DocumentNode(content=_para("parent-on-1"), page=1, children=[child])

    class FakeParser:
        def parse(self, source: str):
            return DocumentEnvelope(
                documents=[
                    CanonicalDocument(
                        source=source,
                        title="b",
                        metadata=DocumentMetadata(title="b"),
                        nodes=[parent],
                    )
                ]
            )

    out = _run_batch(FakeParser(), pdf, [10, 20])
    texts = [[n["content"]["text"]["runs"][0]["text"] for n in page_nodes] for page_nodes in out]
    assert texts[0] == ["parent-on-1"]
    assert texts[1] == ["child-on-2"]
    assert all(n["children"] == [] for page_nodes in out for n in page_nodes)


def test_plan_batches_groups_by_need() -> None:
    from types import SimpleNamespace

    from learning_platform.pipeline.pagewise.deep_capture import plan_batches

    pages = [
        SimpleNamespace(
            page_no=1,
            needs_ocr=False,
            likely_table=False,
            likely_formula=False,
            image_count=0,
            has_vector_drawings=False,
        ),
        SimpleNamespace(
            page_no=2,
            needs_ocr=False,
            likely_table=True,
            likely_formula=False,
            image_count=0,
            has_vector_drawings=False,
        ),
        SimpleNamespace(
            page_no=3,
            needs_ocr=False,
            likely_table=True,
            likely_formula=False,
            image_count=0,
            has_vector_drawings=False,
        ),
        SimpleNamespace(
            page_no=4,
            needs_ocr=False,
            likely_table=False,
            likely_formula=False,
            image_count=5,
            has_vector_drawings=False,
        ),
    ]
    batches = plan_batches(pages, max_batch=5)
    assert [[p.page_no for p in b] for b in batches] == [[2, 3], [4]]


async def test_deep_capture_with_fake_parser(session_factory, albert_pdf) -> None:
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
    )
    from learning_platform.models.document import (
        CanonicalDocument,
        DocumentEnvelope,
        DocumentMetadata,
        DocumentNode,
        Paragraph,
        StyledText,
        TextRun,
    )
    from learning_platform.pipeline.pagewise import (
        deep_capture_unit,
        prescan_and_plan,
        scan_unit_pages,
    )

    class FakeParser:
        def parse(self, source: str) -> DocumentEnvelope:
            import pymupdf

            doc = pymupdf.open(source)
            n = len(doc)
            doc.close()
            nodes = [
                DocumentNode(
                    content=Paragraph(text=StyledText(runs=[TextRun(text=f"deep p{i}")])),
                    page=i,
                )
                for i in range(1, n + 1)
            ]
            return DocumentEnvelope(
                documents=[
                    CanonicalDocument(
                        source=source,
                        title="fake",
                        metadata=DocumentMetadata(title="fake"),
                        nodes=nodes,
                    )
                ]
            )

    async with session_factory() as session:
        proc = DocumentProcessRow(source="a.pdf", abs_path=str(albert_pdf), status="processing")
        session.add(proc)
        await session.flush()
        units = await prescan_and_plan(session, proc.id, str(albert_pdf))
        await session.commit()
        first = sorted(units, key=lambda u: u.seq)[0]
        await scan_unit_pages(session, proc.id, first, str(albert_pdf))
        await session.commit()

        done = await deep_capture_unit(
            session, proc.id, first, str(albert_pdf), parser=FakeParser()
        )
        await session.commit()
        assert done >= 0  # pure-text batches skip Docling; image/table pages capture
        rows = await DocumentPageRepository(session).find_by_unit(first.id)
        full = [r for r in rows if r.depth == "full"]
        assert len(full) == done


async def test_concepts_degraded_without_llm(session_factory, albert_pdf) -> None:
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        UnitStageStatusRepository,
    )
    from learning_platform.pipeline.pagewise import (
        enrich_unit,
        extract_unit_concepts,
        prescan_and_plan,
        scan_unit_pages,
    )

    async with session_factory() as session:
        proc = DocumentProcessRow(source="a.pdf", abs_path=str(albert_pdf), status="processing")
        session.add(proc)
        await session.flush()
        units = await prescan_and_plan(session, proc.id, str(albert_pdf))
        await session.commit()
        first = sorted(units, key=lambda u: u.seq)[0]
        await scan_unit_pages(session, proc.id, first, str(albert_pdf))
        await enrich_unit(session, proc.id, first)
        outcome = await extract_unit_concepts(session, first)
        await session.commit()
        # No LLM gateway in test env -> degraded with rule-based concepts.
        assert outcome == "degraded"
        statuses = {
            s.stage: s for s in await UnitStageStatusRepository(session).find_by_unit(first.id)
        }
        assert statuses["concepts"].status == "degraded"
        assert statuses["concepts"].error_code == "llm_unavailable"


async def test_attach_completed_units(session_factory, albert_pdf) -> None:
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.pipeline.pagewise import (
        attach_completed_units,
        enrich_unit,
        prescan_and_plan,
        scan_unit_pages,
    )

    async with session_factory() as session:
        proc = await DocumentProcessRepository(session).create_entry(
            source=str(albert_pdf), abs_path=str(albert_pdf)
        )
        units = await prescan_and_plan(session, proc.id, str(albert_pdf))
        await session.commit()
        first = sorted(units, key=lambda u: u.seq)[0]
        await scan_unit_pages(session, proc.id, first, str(albert_pdf))
        await enrich_unit(session, proc.id, first)
        # Promote to full so attach picks it up.
        from learning_platform.infrastructure.persistence.models.document_units import (
            UNIT_FULL,
        )
        from learning_platform.infrastructure.persistence.repositories.document_units import (
            DocumentUnitRepository,
        )

        await DocumentUnitRepository(session).mark_status(first, UNIT_FULL)
        await session.commit()

        n = await attach_completed_units(session, proc.id, proc.document_id)
        await session.commit()
        assert n == 1
        assert proc.document_id is not None
        from learning_platform.infrastructure.persistence.repositories.document import (
            DocumentRepository,
        )
        from learning_platform.infrastructure.persistence.repositories.processing_run import (
            ProcessingRunRepository,
        )

        pointer = await ProcessingRunRepository(session).find_current_pointer(proc.document_id)
        assert pointer is not None
        snapshot = await DocumentRepository(session).find_source_snapshot_by_run(
            proc.document_id, pointer.processing_run_id
        )
        assert snapshot is not None and snapshot.source_archive_id
        from learning_platform.pipeline.document.extraction import load_extraction_archive
        from learning_platform.pipeline.document.structure import _archive_path

        archive = load_extraction_archive(
            _archive_path(str(albert_pdf), snapshot.source_archive_id)
        )
        assert archive.archive_id == snapshot.source_archive_id


def test_flatten_nodes_empties_children() -> None:
    from learning_platform.pipeline.pagewise.nodes import flatten_nodes

    nodes = [
        {
            "id": "a",
            "content": {"type": "paragraph", "text": {"runs": [{"text": "hi"}]}},
            "children": [
                {
                    "id": "b",
                    "content": {"type": "text_item", "text": {"runs": [{"text": "x"}]}},
                    "children": [],
                },
            ],
        }
    ]
    flat = flatten_nodes(nodes)
    assert [n["id"] for n in flat] == ["a", "b"]
    assert all(n["children"] == [] for n in flat)


def test_flatten_nodes_skips_already_emitted_ids() -> None:
    from learning_platform.pipeline.pagewise.nodes import flatten_nodes

    # Adapter output lists every node top-level AND relinked under its
    # parent (rebuild_index restores links without dropping flat entries).
    kid = {
        "id": "b",
        "content": {"type": "text_item", "text": {"runs": [{"text": "x"}]}},
        "children": [],
    }
    nodes = [
        {
            "id": "a",
            "content": {"type": "paragraph", "text": {"runs": [{"text": "hi"}]}},
            "children": [dict(kid)],
        },
        dict(kid),
    ]
    flat = flatten_nodes(nodes)
    assert [n["id"] for n in flat] == ["a", "b"]
