"""Shared page-row → PageContext bridge (all content types preserved)."""

from __future__ import annotations

from copy import deepcopy


def flatten_nodes(nodes: list[dict]) -> list[dict]:
    """Flatten nested node trees to a top-level list (children emptied).

    Deep-parser output nests bridge children inside canonical nodes; any
    content hidden in ``children`` escapes per-page passes (enrichment,
    polish, dedup) yet still reaches the assembler via tree walks.  Pagewise
    stages operate on flat per-page lists, so persist flattened nodes.
    ``parent_id`` is retained, so ``rebuild_index()`` can restore the tree
    whenever pipeline1 code needs it.

    Idempotent by node id: adapter output lists every node top-level *and*
    relinked under its parent (``rebuild_index`` restores links without
    dropping the flat entries), so a naive walk emits nested nodes twice
    (figure children thrice).  Already-emitted ids are skipped, keeping the
    first (top-level, reading-order) occurrence.
    """
    flat: list[dict] = []
    seen: set[object] = set()

    def _walk(node: dict) -> None:
        if not isinstance(node, dict):
            return
        node_id = node.get("id")
        children = node.get("children") or []
        node["children"] = []
        if node_id is not None:
            if node_id in seen:
                return
            seen.add(node_id)
        flat.append(node)
        for child in children:
            _walk(child)

    for node in nodes:
        _walk(node)
    return flat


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
        entries = [
            deepcopy(entry)
            for entry in prow.nodes_json or []
            if isinstance(entry, dict) and "content" in entry
        ]
        for entry in flatten_nodes(entries):
            try:
                nodes.append(DocumentNode.model_validate(entry))
            except Exception:  # noqa: BLE001 — skip corrupt node dicts
                continue
        by_page.setdefault(prow.page_no, []).extend(nodes)
    return [PageContext(page_number=pno, nodes=nodes) for pno, nodes in sorted(by_page.items())]
