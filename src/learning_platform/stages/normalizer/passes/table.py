"""TableNormalizationPass — ensure consistent table structure.

Rules:
- Every table must have at least a header row (``is_header=True``).
- ``column_count`` and ``row_count`` are recomputed from actual data.
- Empty cells are filled with empty ``TextRun`` instances.
"""

from __future__ import annotations

from learning_platform.models.document import (
    CanTableCell,
    DocumentNode,
    TableBlock,
    TableRow,
    TextRun,
)


class TableNormalizationPass:
    """Normalize table structure and fill missing metadata."""

    def __call__(self, nodes: list[DocumentNode]) -> list[DocumentNode]:
        result: list[DocumentNode] = []

        for node in nodes:
            if not isinstance(node.content, TableBlock):
                result.append(node)
                continue

            content = node.content
            rows = self._normalize_rows(content.rows)
            headers = self._extract_headers(rows, explicit=content.headers or None)
            col_count = max((len(r.cells) for r in rows), default=0)
            row_count = len(rows)

            new_content = TableBlock(
                rows=rows,
                headers=headers,
                caption=content.caption,
                column_count=col_count,
                row_count=row_count,
                metadata=content.metadata,
            )
            result.append(node.model_copy(update={"content": new_content}))

        return result

    def _normalize_rows(self, rows: list[TableRow]) -> list[TableRow]:
        """Ensure every row has at least one cell.

        Header flags are trusted as emitted by the parser — promoting the
        first data row to a header corrupts headerless tables downstream,
        so no fabrication happens here.
        """
        normalized: list[TableRow] = []
        for row in rows:
            cells = row.cells or [CanTableCell(content=[TextRun(text="")])]
            normalized.append(
                TableRow(cells=cells, is_header=row.is_header, metadata=row.metadata)
            )
        return normalized

    @staticmethod
    def _extract_headers(rows: list[TableRow], explicit: list[str] | None = None) -> list[str]:
        """Return explicit headers, else the first row iff marked as header."""
        if explicit:
            return list(explicit)
        if rows and rows[0].is_header:
            return ["".join(run.text for run in cell.content) for cell in rows[0].cells]
        return []
