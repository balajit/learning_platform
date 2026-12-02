"""Focused tests for preserving canonical forms and inline source evidence."""

from __future__ import annotations

from uuid import UUID, uuid4

from learning_platform.models.document import (
    CanonicalDocument,
    DocumentNode,
    FormAreaBlock,
    SourceLocation,
    StyledText,
    TextItem,
    TextRun,
)
from learning_platform.stages.book_assembler.assembler import BookAssembler


def test_form_parent_and_text_children_keep_canonical_relationship_and_content() -> None:
    form = DocumentNode(
        id=uuid4(),
        page=1,
        seq=0,
        content=FormAreaBlock(display_hint="word_bank", metadata={"form_kind": "terms"}),
    )
    first = DocumentNode(
        id=uuid4(),
        parent_id=form.id,
        page=1,
        seq=1,
        content=TextItem(text=StyledText(runs=[TextRun(text="alpha", link_target="urn:alpha")])),
    )
    second = DocumentNode(
        id=uuid4(),
        parent_id=form.id,
        page=1,
        seq=2,
        content=TextItem(text=StyledText(runs=[TextRun(text="beta")])),
    )
    form.children = [first, second]
    document = CanonicalDocument(
        id=UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc"),
        source="forms.pdf",
        nodes=[form, first, second],
    )

    revision = BookAssembler().assemble([], document)

    blocks = {block.source_node_ids[0]: block for block in revision.content_blocks}
    mapped_form = blocks[form.id].payload
    mapped_first = blocks[first.id].payload
    assert mapped_form.display_hint == "word_bank"
    assert mapped_form.metadata["form_kind"] == "terms"
    assert blocks[form.id].metadata["canonical_child_node_ids"] == [str(first.id), str(second.id)]
    assert mapped_first.text.runs[0].text == "alpha"
    assert mapped_first.text.runs[0].link_target == "urn:alpha"
    assert blocks[first.id].source_locations[0].location == SourceLocation()


def test_nodes_without_parent_links_still_remain_individually_lineaged() -> None:
    item = DocumentNode(
        page=2,
        seq=0,
        content=TextItem(text=StyledText(runs=[TextRun(text="choice")])),
    )
    revision = BookAssembler().assemble(
        [],
        CanonicalDocument(
            id=UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd"),
            source="form.pdf",
            nodes=[item],
        ),
    )

    block = revision.content_blocks[0]
    assert block.source_node_ids == [item.id]
    assert block.payload.text.plain_text == "choice"
    assert block.source_locations[0].source_node_id == item.id
