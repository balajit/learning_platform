"""CaptionAssociationPass — associate orphan captions with their figures/equations.

Heuristic: a ``Paragraph`` whose text starts with "Figure N:", "Fig. N:",
"Table N:", or "Equation N:" immediately following a ``Figure`` or
``Equation`` node is treated as that element's caption.  The caption text
is moved into the element's caption field and the paragraph is removed.
"""

from __future__ import annotations

import re

from learning_platform.models.document import (
    DocumentNode,
    Equation,
    Figure,
    TableBlock,
)

from learning_platform.stages.normalizer.passes import _helpers

_CAPTION_PATTERN = re.compile(
    r"^(?:Figure|Fig\.?|Table|Equation|Eq\.?)\s*\d+",
    re.IGNORECASE,
)


def _absorb_caption(target: DocumentNode, caption_text: str) -> DocumentNode | None:
    """Return *target* with *caption_text* attached, or ``None``.

    Only captioned content (``Figure``, ``Equation``, ``TableBlock``) can
    absorb; anything else leaves the paragraph as body text.
    """
    content = target.content
    if isinstance(content, Figure):
        new_figure_content = Figure(
            caption_text=caption_text,
            image_uri=content.image_uri,
            alt_text=content.alt_text,
            caption_node_id=content.caption_node_id,
            width=content.width,
            height=content.height,
            format=content.format,
            mimetype=content.mimetype,
            storage_key=content.storage_key,
            size_bytes=content.size_bytes,
            image_base64=content.image_base64,
            metadata=content.metadata,
        )
        return target.model_copy(update={"content": new_figure_content})
    if isinstance(content, Equation):
        new_equation_content = Equation(
            latex=content.latex,
            mathml=content.mathml,
            label=content.label,
            is_block=content.is_block,
            metadata={**content.metadata, "caption": caption_text},
        )
        return target.model_copy(update={"content": new_equation_content})
    if isinstance(content, TableBlock):
        new_table_content = TableBlock(
            rows=content.rows,
            headers=content.headers,
            caption=caption_text,
            column_count=content.column_count,
            row_count=content.row_count,
            metadata=content.metadata,
        )
        return target.model_copy(update={"content": new_table_content})
    return None


class CaptionAssociationPass:
    """Attach caption paragraphs to the preceding figure, equation, or table."""

    def __call__(self, nodes: list[DocumentNode]) -> list[DocumentNode]:
        if not nodes:
            return nodes

        result: list[DocumentNode] = []
        prev_element: DocumentNode | None = None

        for node in nodes:
            is_caption = _helpers.is_paragraph(node) and _CAPTION_PATTERN.match(
                _helpers.plain_text(node)
            )

            if is_caption and prev_element is not None:
                updated = _absorb_caption(prev_element, _helpers.plain_text(node))
                if updated is not None:
                    prev_element = updated
                    result[-1] = prev_element
                    continue

            if _helpers.is_heading(node) or (
                isinstance(node.content, (Figure, Equation, TableBlock))
            ):
                prev_element = node
            else:
                prev_element = None

            result.append(node)

        return result
