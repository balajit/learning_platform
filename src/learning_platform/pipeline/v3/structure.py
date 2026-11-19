"""Pipeline 3 Stages 5–6 — structure + attach (spec §4).

STRUCTURE reuses the unit builder and book assembler on v3-emitted nodes:
blocks become nodes carrying ``metadata.block_group`` (the UI grouping
contract), so downstream code and the frontend work unchanged. The v3 value
is all upstream (segment → resolve + verify); structure/attach are thin
adapters. Live id-refs instead of copies remain a follow-up.

ATTACH assembles the book under the NAMESPACED document id — Pipeline 2
books are never touched (namespace gate, spec §2).
"""

from __future__ import annotations

import logging
from types import SimpleNamespace
from uuid import UUID

from learning_platform.pipeline.v3.emit import emit_nodes
from learning_platform.pipeline.v3.models import PageLayout

_LOG = logging.getLogger(__name__)


def layouts_to_nodes(layouts: list[PageLayout]) -> list[dict]:
    """Emit canonical node dicts for all page layouts, in page order."""
    out: list[dict] = []
    for layout in sorted(layouts, key=lambda l: l.page_no):
        out.extend(emit_nodes(layout))
    return out


async def _agents_requested(session: object, process_id: UUID) -> bool:
    """Whether the process row opts into the agent pipeline (default off)."""
    try:
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        row = await DocumentProcessRepository(session).find_by_id(process_id)  # type: ignore[arg-type]
        return bool(row is not None and getattr(row, "run_agents", False))
    except Exception:  # noqa: BLE001 — any lookup failure means no agents
        return False


async def attach_book(
    session: object,
    process_id: UUID,
    document_id: UUID,
    layouts: list[PageLayout],
    abs_path: str,
) -> int:
    """Assemble + persist the Pipeline 3 book. Returns 1 on success, 0 otherwise."""
    from learning_platform.models.document import CanonicalDocument, DocumentNode
    from learning_platform.models.page_context import PageContext
    from learning_platform.pipeline.pagewise.images import persist_figure_images
    from learning_platform.stages.book_assembler.assembler import BookAssembler
    from learning_platform.stages.unit_builder.builder import LearningUnitBuilder
    from learning_platform.infrastructure.persistence.repositories.book import BookRepository
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
    )

    node_dicts = layouts_to_nodes(layouts)
    nodes: list[DocumentNode] = []
    for entry in node_dicts:
        try:
            nodes.append(DocumentNode.model_validate(entry))
        except Exception:  # noqa: BLE001 — skip corrupt emits, never fail attach
            _LOG.debug("dropping unvalidatable v3 node", exc_info=True)
    if not nodes:
        return 0

    by_page: dict[int, list[DocumentNode]] = {}
    for n in nodes:
        by_page.setdefault(int(n.page or 0), []).append(n)
    pages = [PageContext(page_number=p, nodes=ns) for p, ns in sorted(by_page.items())]
    units = LearningUnitBuilder().build_pages(pages)

    # Figure images: render straight from the source PDF by bbox (the same
    # path Pipeline 2 uses). Page rows hold layout envelopes, so hydrate via
    # lightweight row stand-ins carrying the emitted nodes.
    try:
        await persist_figure_images(session, document_id, abs_path,
                                    [SimpleNamespace(nodes_json=node_dicts)])
    except Exception:  # noqa: BLE001 — figures enhance, never block attach
        _LOG.exception("pipeline3 figure persist failed; attaching without images")

    # Hydrate image bytes onto the assembled nodes so book ImageItems carry
    # inline base64 (the UI renders item.data; same as Pipeline 2).
    try:
        from learning_platform.pipeline.pagewise.images import hydrate_figures

        await hydrate_figures(session, document_id, nodes)
    except Exception:  # noqa: BLE001 — figures enhance, never block attach
        _LOG.exception("pipeline3 figure hydrate failed; attaching without images")

    document = CanonicalDocument(
        source=f"pipeline3:{process_id}", title=f"pipeline3:{process_id}", nodes=nodes,
    )
    # The book row FK-references lp_documents: persist the canonical
    # document first (upsert — reruns replace). Without this, save_book
    # dies on fk_lp_books_document and attach silently yields 0.
    from learning_platform.infrastructure.persistence.repositories.document import (
        DocumentRepository,
    )

    await DocumentRepository(session).save_document(document, doc_id=document_id)
    book = BookAssembler().assemble(units, document)
    book.document_id = document_id
    await BookRepository(session).save_book(book)  # type: ignore[arg-type]
    await session.commit()  # type: ignore[union-attr]

    # Agent outputs (flashcards, quiz/practice questions, keywords,
    # summaries) run only when the process row opts in (run_agents=True,
    # off by default). The agent poller loop stays up to serve opted-in rows.
    if await _agents_requested(session, process_id):
        try:
            from learning_platform.infrastructure.persistence.repositories.agent_process import (
                AgentProcessRepository,
            )

            await AgentProcessRepository(session).create_entry(document_id, process_id)  # type: ignore[arg-type]
            await session.commit()  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001 — agent enrichment never blocks attach
            _LOG.exception("pipeline agent enqueue failed for process %s", process_id)

    # Mark v3 units complete-ish: stages already recorded per-page; attach
    # itself is recorded by the caller.
    _ = (DocumentPageRepository, DocumentUnitRepository)
    return 1
