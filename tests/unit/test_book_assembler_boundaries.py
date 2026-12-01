"""Phase 3 tests for reliable LearningUnit-driven BookAssembler boundaries."""

from __future__ import annotations

from uuid import uuid4

from learning_platform.models.document import (
    CanonicalDocument,
    DocumentNode,
    Heading,
    HeadingLevel,
    StyledText,
    TextRun,
)
from learning_platform.models.document import (
    TextItem as CanonicalTextItem,
)
from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.stages.book_assembler.assembler import BookAssembler


def _text_node(text: str, page: int, seq: int) -> DocumentNode:
    return DocumentNode(
        id=uuid4(),
        page=page,
        seq=seq,
        content=CanonicalTextItem(text=StyledText(runs=[TextRun(text=text)])),
    )


def _heading_node(text: str, page: int, seq: int) -> DocumentNode:
    return DocumentNode(
        id=uuid4(),
        page=page,
        seq=seq,
        content=Heading(level=HeadingLevel.SECTION, text=StyledText(runs=[TextRun(text=text)])),
    )


def _document(nodes: list[DocumentNode]) -> CanonicalDocument:
    return CanonicalDocument(source="phase3.pdf", title="Phase 3", nodes=nodes)


def test_reliable_units_split_one_source_page_and_override_heading_structure() -> None:
    heading = _heading_node("Lesson Unit Two", page=1, seq=0)
    first_a = _text_node("first a", page=1, seq=1)
    first_b = _text_node("first b", page=1, seq=2)
    second_a = _text_node("second a", page=1, seq=3)
    second_b = _text_node("second b", page=1, seq=4)
    document = _document([heading, first_a, first_b, second_a, second_b])
    first_unit = LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="First unit",
        source_node_ids=[heading.id, first_a.id, first_b.id],
    )
    second_unit = LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="Second unit",
        source_node_ids=[second_a.id, second_b.id],
    )

    book = BookAssembler().assemble([first_unit, second_unit], document)

    lessons = [lesson for chapter in book.chapters for lesson in chapter.lessons]
    assert [lesson.unit_id for lesson in lessons] == [first_unit.id, second_unit.id]
    assert [page.page_number for lesson in lessons for page in lesson.pages] == [1, 1]
    assert [lesson.metadata["mapping_method"] for lesson in lessons] == [
        "unit_boundary",
        "unit_boundary",
    ]
    assert lessons[0].title == "First unit"
    assert lessons[1].title == "Second unit"
    assert any(
        item["code"] == "UNIT_TITLE_CONFLICT" and item["unit_id"] == str(first_unit.id)
        for item in book.metadata["mapping_diagnostics"]
    )


def test_reliable_units_preserve_cross_page_order_and_numbers() -> None:
    nodes = [_text_node(f"node-{index}", page=index, seq=0) for index in range(1, 5)]
    unit = LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="Cross-page unit",
        source_node_ids=[node.id for node in nodes],
    )

    book = BookAssembler().assemble([unit], _document(nodes))
    lesson = book.chapters[0].lessons[0]

    assert lesson.unit_id == unit.id
    assert [page.page_number for page in lesson.pages] == [1, 2, 3, 4]
    assert [page.order for page in lesson.pages] == [0, 1, 2, 3]


def test_incoherent_or_ambiguous_units_fall_back_with_diagnostics() -> None:
    first = _text_node("first", page=1, seq=0)
    second = _text_node("second", page=1, seq=1)
    third = _text_node("third", page=1, seq=2)
    document = _document([first, second, third])
    shared = [first.id, second.id]
    unit_a = LearningUnit(id=uuid4(), unit_type=UnitType.LESSON, title="A", source_node_ids=shared)
    unit_b = LearningUnit(id=uuid4(), unit_type=UnitType.LESSON, title="B", source_node_ids=shared)
    unresolved = LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="Unresolved",
        source_node_ids=[uuid4()],
    )

    book = BookAssembler().assemble([unit_a, unit_b, unresolved], document)
    codes = {item["code"] for item in book.metadata["mapping_diagnostics"]}

    assert "AMBIGUOUS_UNIT_BOUNDARY" in codes
    assert "UNRESOLVED_UNIT_BOUNDARY" in codes
    assert all(
        lesson.metadata["mapping_method"] in {"order_fallback", "unresolved"}
        for chapter in book.chapters
        for lesson in chapter.lessons
    )


def test_incidental_single_node_overlap_is_diagnostic_not_a_confident_match() -> None:
    first = _text_node("first", page=1, seq=0)
    second = _text_node("second", page=1, seq=1)
    unit = LearningUnit(
        id=uuid4(),
        unit_type=UnitType.LESSON,
        title="Incidental",
        source_node_ids=[first.id],
    )

    book = BookAssembler().assemble([unit], _document([first, second]))

    assert any(
        item["code"] == "LOW_COVERAGE_UNIT_MAPPING"
        for item in book.metadata["mapping_diagnostics"]
    )


def test_no_reliable_units_use_deterministic_order_fallback_and_null_mapping() -> None:
    nodes = [_text_node(f"node-{index}", page=index, seq=0) for index in range(1, 11)]
    first = LearningUnit(id=uuid4(), unit_type=UnitType.LESSON, title="First")
    second = LearningUnit(id=uuid4(), unit_type=UnitType.LESSON, title="Second")

    book = BookAssembler().assemble([first, second], _document(nodes))
    lessons = [lesson for chapter in book.chapters for lesson in chapter.lessons]

    assert len(lessons) == 2
    assert [lesson.unit_id for lesson in lessons] == [first.id, second.id]
    assert [lesson.metadata["mapping_method"] for lesson in lessons] == [
        "order_fallback",
        "order_fallback",
    ]
    assert any(
        item["code"] == "ORDER_BASED_FALLBACK" for item in book.metadata["mapping_diagnostics"]
    )


def test_no_units_leave_unmatched_book_lessons_with_null_mapping() -> None:
    nodes = [_text_node("content", page=1, seq=0)]

    book = BookAssembler().assemble([], _document(nodes))
    lesson = book.chapters[0].lessons[0]

    assert lesson.unit_id is None
    assert lesson.metadata["mapping_method"] == "unresolved"
