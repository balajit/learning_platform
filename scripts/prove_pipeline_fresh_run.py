"""Fresh proof run: path identity -> pipeline -> attach -> verify rows.

Usage: DATABASE_URL=... .venv/bin/python scripts/prove_pipeline_fresh_run.py <abs_pdf_path>
Asserts: run completes, exactly 1 book attached, units complete, served
rows carry layout roles/item_levels/layout_row and no raw PUA.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid

sys.path.insert(0, "src")


async def main(abs_path: str) -> dict:
    from sqlalchemy.ext.asyncio import create_async_engine

    from learning_platform.infrastructure.persistence.session import (
        create_session_factory,
    )
    from learning_platform.infrastructure.persistence.repositories.book import (
        BookRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
    )
    from learning_platform.core.source_identity import document_id_for_path
    from learning_platform.pipeline.document.runner import run_pipeline
    from learning_platform.pipeline.document.markers import PUA_RE

    from pathlib import Path

    db_url = os.environ.get("DATABASE_URL", "")
    assert db_url, "DATABASE_URL env required"
    engine = create_async_engine(db_url)
    # Fresh file DBs (sqlite proof runs) need schema; the shared Postgres
    # already has it — create_all is a no-op there.
    from learning_platform.infrastructure.persistence.models.base import Base

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = create_session_factory(engine)
    resolved = str(Path(abs_path).resolve())
    async with factory() as session:
        repo = DocumentProcessRepository(session)
        row = await repo.create_entry(
            source=Path(resolved).name, abs_path=resolved, source_type="file"
        )
        await session.commit()
        pid = row.id
    print("process:", pid, flush=True)

    summary = await run_pipeline(uuid.UUID(str(pid)), resolved, factory)
    print("summary:", summary, flush=True)
    assert summary.get("attached") == 1, summary
    assert summary.get("units_total", 0) >= 1, summary
    assert summary.get("units_failed", 1) == 0, summary
    assert summary.get("units_complete") == summary.get("units_total"), summary

    doc_id = document_id_for_path(resolved)
    async with factory() as session:
        book = await BookRepository(session).find_by_document(doc_id)
        assert book is not None, "no book attached for fresh doc"
        units = await DocumentUnitRepository(session).find_by_process(
            uuid.UUID(str(pid))
        )
        assert units, "no units recorded"
        items: list = []
        for ch in book.chapters:
            for les in ch.lessons:
                for pg in les.pages:
                    items.extend(pg.items)
        assert items, "no book items served"

    kinds: set[str] = set()
    saw_levels = False
    saw_rows = False
    pua_hits: list[str] = []
    n_items = 0
    for it in items:
        if not hasattr(it, "type"):
            continue
        n_items += 1
        md = getattr(it, "metadata", {}) or {}
        if md.get("v3_kind"):
            kinds.add(str(md["v3_kind"]))
        if getattr(it, "type", "") == "list" and md.get("item_levels"):
            saw_levels = True
        if md.get("layout_row"):
            saw_rows = True
        blob = json.dumps(
            {"content": getattr(it, "content", ""), "items": getattr(it, "items", []),
             "metadata": md},
            default=str,
        )
        if PUA_RE.search(blob):
            pua_hits.append(str(getattr(it, "id", "?"))[:8])
    print(
        "items=%d v3_kinds=%s item_levels=%s layout_rows=%s pua_hits=%d"
        % (n_items, sorted(kinds), saw_levels, saw_rows, len(pua_hits)),
        flush=True,
    )
    assert kinds, "no v3_kind on served rows"
    assert not pua_hits, pua_hits[:5]
    assert saw_levels, "no item_levels on served list items"
    assert saw_rows, "no layout_row on served rows"
    return summary


if __name__ == "__main__":
    result = asyncio.run(main(sys.argv[1]))
    print("PROOF-RUN OK:", result, flush=True)
