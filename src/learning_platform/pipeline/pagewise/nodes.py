"""Shared page-row → PageContext bridge (all content types preserved)."""

from __future__ import annotations


def pages_from_rows(rows: list) -> list:
    """Rebuild PageContexts from stored page rows.

    Every stored node validates as a DocumentNode regardless of content
    type (heading, table, figure, equation, list, paragraph, text_item,
    ...).  Filtering to paragraphs here silently drops chapters' figures,
    tables and headings downstream — that information loss is exactly
    what this module guards against.
    """
    from learning_platform.models.document import DocumentNode
    from learning_platform.models.page_context import PageContext

    by_page: dict[int, list] = {}
    for prow in sorted(rows, key=lambda r: r.page_no):
        nodes = []
        for entry in prow.nodes_json or []:
            if not isinstance(entry, dict) or "content" not in entry:
                continue
            try:
                nodes.append(DocumentNode.model_validate(entry))
            except Exception:  # noqa: BLE001 — skip corrupt node dicts
                continue
        by_page.setdefault(prow.page_no, []).extend(nodes)
    return [
        PageContext(page_number=pno, nodes=nodes) for pno, nodes in sorted(by_page.items())
    ]
