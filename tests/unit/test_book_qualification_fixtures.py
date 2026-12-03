"""Deterministic canonical-source fixtures for Phase 6 Book qualification."""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from uuid import UUID, uuid5

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentProcessingRunUnitRow,
    LearningUnitIdentityRow,
)
from learning_platform.infrastructure.persistence.repositories.book import BookRepository
from learning_platform.infrastructure.persistence.repositories.document import DocumentRepository
from learning_platform.infrastructure.persistence.repositories.processing_run import (
    ProcessingRunRepository,
)
from learning_platform.models.book import (
    AssemblyStatus,
    BookFigureContent,
    BookSourceProvenance,
    BookStructureNode,
)
from learning_platform.models.document import (
    BlockStyle,
    BoundingBox,
    CanonicalDocument,
    CanTableCell,
    CodeBlock,
    DocumentNode,
    Equation,
    Exercise,
    ExerciseType,
    Figure,
    FontInfo,
    Heading,
    HeadingLevel,
    ListBlock,
    ListItem,
    PageBreak,
    PageFooter,
    PageHeader,
    Paragraph,
    SourceLocation,
    StyledText,
    TableBlock,
    TableOfContents,
    TableOfContentsEntry,
    TableRow,
    TextRun,
)
from learning_platform.models.learning_unit import LearningUnit, UnitType
from learning_platform.models.source_snapshot import canonical_source_snapshot_digest_for_document
from learning_platform.services.book_revision_readiness import validate_book_revision_readiness
from learning_platform.stages.book_assembler.assembler import BookAssembler

_FIXTURE_NAMESPACE = UUID("d7832a90-46bc-5ae3-960b-ea95b136b33f")


@dataclass(frozen=True)
class _NodeSpec:
    label: str
    content: object
    page: int
    sequence: int
    parent_label: str | None = None
    style: BlockStyle | None = None
    bbox: BoundingBox | None = None


@dataclass(frozen=True)
class _UnitSpec:
    label: str
    source_labels: tuple[str, ...]
    unit_type: UnitType = UnitType.LESSON


@dataclass(frozen=True)
class _FixtureInput:
    fixture_id: str
    title: str
    node_specs: tuple[_NodeSpec, ...]
    toc_labels: tuple[tuple[str, int], ...] = ()
    unit_specs: tuple[_UnitSpec, ...] = ()
    verified_asset_labels: tuple[str, ...] = ()


@dataclass(frozen=True)
class BookQualificationFixture:
    fixture_id: str
    source_identity: str
    source_digest: str
    document: CanonicalDocument
    node_labels: dict[str, UUID]
    units: tuple[LearningUnit, ...]
    verified_asset_node_ids: frozenset[UUID]


def _id(fixture_id: str, label: str) -> UUID:
    return uuid5(_FIXTURE_NAMESPACE, f"{fixture_id}:{label}")


def _styled(value: str) -> StyledText:
    return StyledText(runs=[TextRun(text=value)])


def _heading(
    label: str,
    text: str,
    level: HeadingLevel,
    *,
    page: int = 1,
    sequence: int = 0,
    number: str = "",
    size: float = 16,
    bold: bool = True,
) -> _NodeSpec:
    return _NodeSpec(
        label=label,
        content=Heading(level=level, number=number, text=_styled(text)),
        page=page,
        sequence=sequence,
        style=BlockStyle(font=FontInfo(size=size, is_bold=bold)),
        bbox=BoundingBox(
            y=36 + sequence * 24, width=420, height=20, page_width=612, page_height=792
        ),
    )


def _paragraph(label: str, text: str, *, page: int = 1, sequence: int = 0) -> _NodeSpec:
    return _NodeSpec(
        label=label,
        content=Paragraph(text=_styled(text)),
        page=page,
        sequence=sequence,
    )


def _png_bytes() -> bytes:
    buffer = BytesIO()
    Image.new("RGB", (2, 2), (25, 50, 75)).save(buffer, format="PNG")
    return buffer.getvalue()


def _fixture_inputs() -> tuple[_FixtureInput, ...]:
    image = _png_bytes()
    return (
        _FixtureInput(
            "Q6-F01",
            "Simple explicit TOC",
            (
                _heading("chapter", "Chapter 1: Foundations", HeadingLevel.CHAPTER, number="1"),
                _heading("section", "1.1 Matter", HeadingLevel.SECTION, sequence=1, number="1.1"),
                _paragraph("body", "Matter has measurable properties.", sequence=2),
            ),
            toc_labels=(("chapter", 0), ("section", 1)),
            unit_specs=(_UnitSpec("unit", ("body",)),),
        ),
        _FixtureInput(
            "Q6-F02",
            "Consistent headings without TOC",
            (
                _heading("chapter", "1 Foundations", HeadingLevel.CHAPTER, number="1"),
                _heading("section", "1.1 Matter", HeadingLevel.SECTION, sequence=1, number="1.1"),
                _paragraph("body", "Matter has measurable properties.", sequence=2),
            ),
            unit_specs=(_UnitSpec("unit", ("body",)),),
        ),
        _FixtureInput(
            "Q6-F03",
            "Inconsistent heading typography without TOC",
            (
                _heading(
                    "heading_a",
                    "Chapter 1: Foundations",
                    HeadingLevel.CHAPTER,
                    number="1",
                    size=22,
                ),
                _heading(
                    "heading_b",
                    "Chapter 2: Matter",
                    HeadingLevel.CHAPTER,
                    sequence=1,
                    number="2",
                    size=10,
                    bold=False,
                ),
                _paragraph("body", "Two headings disagree in relative typography.", sequence=2),
            ),
            unit_specs=(_UnitSpec("unit", ("body",)),),
        ),
        _FixtureInput(
            "Q6-F04",
            "Multiple sections on one page",
            (
                _heading("chapter", "Chapter 1: Matter", HeadingLevel.CHAPTER, number="1"),
                _heading("section_a", "1.1 Atoms", HeadingLevel.SECTION, sequence=1, number="1.1"),
                _paragraph("body_a", "Atoms have structure.", sequence=2),
                _heading(
                    "section_b", "1.2 Molecules", HeadingLevel.SECTION, sequence=3, number="1.2"
                ),
                _paragraph("body_b", "Molecules contain atoms.", sequence=4),
            ),
            toc_labels=(("chapter", 0), ("section_a", 1), ("section_b", 1)),
            unit_specs=(_UnitSpec("unit", ("body_a", "body_b")),),
        ),
        _FixtureInput(
            "Q6-F05",
            "Cross-page section and paragraph continuation",
            (
                _heading("chapter", "Chapter 1: Matter", HeadingLevel.CHAPTER, number="1"),
                _heading("section", "1.1 Atoms", HeadingLevel.SECTION, sequence=1, number="1.1"),
                _paragraph("body_a", "The first part of the explanation.", sequence=2),
                _NodeSpec(
                    "body_b",
                    Paragraph(text=_styled("The explanation continues on page two.")),
                    2,
                    0,
                    parent_label="body_a",
                ),
            ),
            toc_labels=(("chapter", 0), ("section", 1)),
            unit_specs=(_UnitSpec("unit", ("body_a", "body_b")),),
        ),
        _FixtureInput(
            "Q6-F06",
            "Section boundary within one page",
            (
                _heading("chapter", "Chapter 1: Matter", HeadingLevel.CHAPTER, number="1"),
                _heading("section_a", "1.1 Atoms", HeadingLevel.SECTION, sequence=1, number="1.1"),
                _paragraph("body_a", "End of the first section.", sequence=2),
                _heading(
                    "section_b", "1.2 Molecules", HeadingLevel.SECTION, sequence=3, number="1.2"
                ),
                _paragraph("body_b", "Start of the next section.", sequence=4),
            ),
            toc_labels=(("chapter", 0), ("section_a", 1), ("section_b", 1)),
            unit_specs=(_UnitSpec("unit", ("body_a", "body_b")),),
        ),
        _FixtureInput(
            "Q6-F07",
            "One-node learning unit",
            (
                _heading("chapter", "Chapter 1: One node", HeadingLevel.CHAPTER, number="1"),
                _paragraph("only_node", "A single source node is a valid unit.", sequence=1),
            ),
            toc_labels=(("chapter", 0),),
            unit_specs=(_UnitSpec("unit", ("only_node",), UnitType.TOPIC),),
        ),
        _FixtureInput(
            "Q6-F08",
            "Exercise-heavy textbook",
            (
                _heading("chapter", "Chapter 1: Practice", HeadingLevel.CHAPTER, number="1"),
                _NodeSpec(
                    "exercise_a",
                    Exercise(exercise_type=ExerciseType.PROBLEM, question=_styled("Compute 2+2")),
                    1,
                    1,
                ),
                _NodeSpec(
                    "exercise_b",
                    Exercise(
                        exercise_type=ExerciseType.SHORT_ANSWER, question=_styled("Define atom")
                    ),
                    1,
                    2,
                ),
                _NodeSpec(
                    "exercise_c",
                    Exercise(
                        exercise_type=ExerciseType.TRUE_FALSE, question=_styled("Matter has mass")
                    ),
                    1,
                    3,
                ),
            ),
            toc_labels=(("chapter", 0),),
            unit_specs=(_UnitSpec("unit", ("exercise_a", "exercise_b", "exercise_c")),),
        ),
        _FixtureInput(
            "Q6-F09",
            "Tables equations code and nested lists",
            (
                _heading(
                    "chapter", "Chapter 1: Representations", HeadingLevel.CHAPTER, number="1"
                ),
                _NodeSpec(
                    "table",
                    TableBlock(
                        rows=[TableRow(cells=[CanTableCell(content=[TextRun(text="cell")])])]
                    ),
                    1,
                    1,
                ),
                _NodeSpec("equation", Equation(latex="x^2", mathml="<math/>", label="eq1"), 1, 2),
                _NodeSpec("code", CodeBlock(code="print(1)", language="python"), 1, 3),
                _NodeSpec(
                    "list_parent", ListBlock(items=[ListItem(text=_styled("parent"))]), 1, 4
                ),
                _NodeSpec(
                    "list_child",
                    ListBlock(items=[ListItem(text=_styled("nested child"))]),
                    1,
                    5,
                    parent_label="list_parent",
                ),
            ),
            toc_labels=(("chapter", 0),),
            unit_specs=(
                _UnitSpec("unit", ("table", "equation", "code", "list_parent", "list_child")),
            ),
        ),
        _FixtureInput(
            "Q6-F10",
            "Image-heavy book with shared assets",
            (
                _heading("chapter", "Chapter 1: Images", HeadingLevel.CHAPTER, number="1"),
                _NodeSpec(
                    "figure_a", Figure(alt_text="First occurrence", image_base64=image), 1, 1
                ),
                _NodeSpec(
                    "figure_b", Figure(alt_text="Repeated occurrence", image_base64=image), 1, 2
                ),
                _NodeSpec(
                    "figure_c", Figure(alt_text="Third occurrence", image_base64=image), 2, 0
                ),
            ),
            toc_labels=(("chapter", 0),),
            unit_specs=(_UnitSpec("unit", ("figure_a", "figure_b", "figure_c")),),
            verified_asset_labels=("figure_a", "figure_b", "figure_c"),
        ),
        _FixtureInput(
            "Q6-F11",
            "Appendix glossary index and references",
            (
                _heading("preface", "Preface", HeadingLevel.CHAPTER, page=1),
                _paragraph("preface_body", "An opening note.", page=1, sequence=1),
                _heading("appendix", "Appendix A", HeadingLevel.CHAPTER, page=2),
                _paragraph("appendix_body", "Answers are provided here.", page=2, sequence=1),
                _heading("glossary", "Glossary", HeadingLevel.CHAPTER, page=3),
                _paragraph("glossary_body", "Atom: a unit of matter.", page=3, sequence=1),
                _heading("index", "Index", HeadingLevel.CHAPTER, page=4),
                _paragraph("index_body", "A: atom.", page=4, sequence=1),
                _heading("references", "References", HeadingLevel.CHAPTER, page=5),
                _paragraph("references_body", "Source reference.", page=5, sequence=1),
            ),
            toc_labels=(
                ("preface", 0),
                ("appendix", 0),
                ("glossary", 0),
                ("index", 0),
                ("references", 0),
            ),
            unit_specs=(_UnitSpec("unit", ("appendix_body",)),),
        ),
        _FixtureInput(
            "Q6-F12",
            "Publisher headers and footers",
            (
                _heading("chapter", "Chapter 1: Body", HeadingLevel.CHAPTER, number="1"),
                _NodeSpec("body", Paragraph(text=_styled("Body text.")), 1, 1),
                _NodeSpec("header_a", PageHeader(text=_styled("Running header")), 1, 2),
                _NodeSpec("footer_a", PageFooter(text=_styled("Page 1")), 1, 3),
                _NodeSpec("header_b", PageHeader(text=_styled("Running header")), 2, 0),
                _NodeSpec("footer_b", PageFooter(text=_styled("Page 2")), 2, 1),
                _NodeSpec("page_break", PageBreak(page_number=2), 2, 2),
            ),
            toc_labels=(("chapter", 0),),
            unit_specs=(_UnitSpec("unit", ("body",)),),
        ),
        _FixtureInput(
            "Q6-F13",
            "Corrupt and missing images",
            (
                _heading("chapter", "Chapter 1: Assets", HeadingLevel.CHAPTER, number="1"),
                _NodeSpec("missing", Figure(alt_text="Missing image"), 1, 1),
                _NodeSpec("corrupt", Figure(image_base64=b"not-an-image"), 1, 2),
                _paragraph("body", "Asset status must remain explicit.", sequence=3),
            ),
            toc_labels=(("chapter", 0),),
            unit_specs=(_UnitSpec("unit", ("body",)),),
        ),
        _FixtureInput(
            "Q6-F14",
            "Ambiguous learning-unit overlap",
            (
                _paragraph("shared", "Two learning units claim this source."),
                _paragraph("other", "Another source node.", sequence=1),
            ),
            unit_specs=(
                _UnitSpec("unit_a", ("shared",)),
                _UnitSpec("unit_b", ("shared",)),
            ),
        ),
        _FixtureInput(
            "Q6-F15",
            "Partially unresolved source-node ownership",
            (
                _paragraph("known", "Known source node."),
                _paragraph("other", "Other source.", sequence=1),
            ),
            unit_specs=(_UnitSpec("unit", ("known", "foreign")),),
        ),
    )


_FIXTURE_ORACLES = {
    "Q6-F01": {
        "source_digest": "3ba01dc7fa74ed8e08fd822e5b54a4915f58afb32b92aeb8484e1307c1325a90",
        "source_nodes": ("body", "chapter", "section", "toc"),
        "dispositions": (
            ("body", "included"),
            ("chapter", "included"),
            ("section", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Simple explicit TOC", 0),
            ("structure:d972f3ce88f674f5a52c2eec1bf037dc", "chapter", "Chapter 1: Foundations", 0),
            ("structure:06ca71ff37af7bdcbcc60e42503cbe96", "section", "1.1 Matter", 0),
        ),
        "content_types": (("body", "paragraph"), ("chapter", "heading"), ("section", "heading")),
        "mappings": (
            ("unit", "exact", "structural_evidence", "content:b8764e66a874c37f20c4baa28407213e"),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F02": {
        "source_digest": "44bb519364ccaeb4c4543b1dc20d6f14d7e9b689f3291f498060bd0080c3ee7b",
        "source_nodes": ("body", "chapter", "section"),
        "dispositions": (("body", "included"), ("chapter", "included"), ("section", "included")),
        "hierarchy": (
            ("", "book", "Consistent headings without TOC", 0),
            ("structure:5eb8fcb444755cbea381d6c6fea44109", "chapter", "1 Foundations", 0),
            ("structure:71fff279dcc7bfaaf9a82be891887575", "section", "1.1 Matter", 0),
        ),
        "content_types": (("body", "paragraph"), ("chapter", "heading"), ("section", "heading")),
        "mappings": (
            ("unit", "exact", "structural_evidence", "content:3dfd51df4aac4d1baaeb1c2d80b3d518"),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F03": {
        "source_digest": "403e375af81734cc7afc17c09d6c5aea9c4e355496bc572d235bf837ddf6f5a1",
        "source_nodes": ("body", "heading_a", "heading_b"),
        "dispositions": (
            ("body", "unresolved"),
            ("heading_a", "unresolved"),
            ("heading_b", "unresolved"),
        ),
        "hierarchy": (
            ("", "book", "Inconsistent heading typography without TOC", 0),
            (
                "structure:84df34f0e8c21ee8e62f8f58a13d4fa7",
                "unstructured_content",
                "Unstructured content",
                0,
            ),
            (
                "structure:4732e8e360ecfb987bd245a12a5b6b36",
                "unstructured_content",
                "Page 1 presentation",
                0,
            ),
        ),
        "content_types": (
            ("body", "paragraph"),
            ("heading_a", "heading"),
            ("heading_b", "heading"),
        ),
        "mappings": (
            ("unit", "exact", "structural_evidence", "content:36ab5672516c3735af9e958225f29f16"),
        ),
        "assets": (),
        "readiness": "blocked",
    },
    "Q6-F04": {
        "source_digest": "036100e31da7b995208078a62fcb687d918fdbda33ec7c8a3c955628307e9e88",
        "source_nodes": ("body_a", "body_b", "chapter", "section_a", "section_b", "toc"),
        "dispositions": (
            ("body_a", "included"),
            ("body_b", "included"),
            ("chapter", "included"),
            ("section_a", "included"),
            ("section_b", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Multiple sections on one page", 0),
            ("structure:f16e1c5d6c30b644c0c302d9654f9864", "chapter", "Chapter 1: Matter", 0),
            ("structure:133e02a185456a9e642fa2c360774d91", "section", "1.1 Atoms", 0),
            ("structure:133e02a185456a9e642fa2c360774d91", "section", "1.2 Molecules", 1),
        ),
        "content_types": (
            ("body_a", "paragraph"),
            ("body_b", "paragraph"),
            ("chapter", "heading"),
            ("section_a", "heading"),
            ("section_b", "heading"),
        ),
        "mappings": (
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:78e4bced715bc91fc6c949d5f7708305",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:92d5fcb3157185312ade8b014e5488b5",
            ),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F05": {
        "source_digest": "ecd7036fee5e48fb2a74443b35157343b55e7df74bbeeabe555802c9af047543",
        "source_nodes": ("body_a", "body_b", "chapter", "section", "toc"),
        "dispositions": (
            ("body_a", "included"),
            ("body_b", "included"),
            ("chapter", "included"),
            ("section", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Cross-page section and paragraph continuation", 0),
            ("structure:727c103225185459945af94c8ddee975", "chapter", "Chapter 1: Matter", 0),
            ("structure:c86047521bd6ace47ce5449a65b7b614", "section", "1.1 Atoms", 0),
        ),
        "content_types": (
            ("body_a", "paragraph"),
            ("body_b", "paragraph"),
            ("chapter", "heading"),
            ("section", "heading"),
        ),
        "mappings": (
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:97b1537ae7d29bd2b995b1df226a1f67",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:b9887d936b2636ec13997d36064b2d83",
            ),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F06": {
        "source_digest": "d1b05c4c05311bb4dde7c3f5ac5fbdd21c1a3362c002b68ccc934039726ddacc",
        "source_nodes": ("body_a", "body_b", "chapter", "section_a", "section_b", "toc"),
        "dispositions": (
            ("body_a", "included"),
            ("body_b", "included"),
            ("chapter", "included"),
            ("section_a", "included"),
            ("section_b", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Section boundary within one page", 0),
            ("structure:ba5d29e716598add68209ae7fa8d2537", "chapter", "Chapter 1: Matter", 0),
            ("structure:88154709f8a176b66dae8b81a3ec2dc8", "section", "1.1 Atoms", 0),
            ("structure:88154709f8a176b66dae8b81a3ec2dc8", "section", "1.2 Molecules", 1),
        ),
        "content_types": (
            ("body_a", "paragraph"),
            ("body_b", "paragraph"),
            ("chapter", "heading"),
            ("section_a", "heading"),
            ("section_b", "heading"),
        ),
        "mappings": (
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:535ef7b0798021b426885eec587fe47e",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:a2e2b7cc46b5ca2cc7af84786d530a83",
            ),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F07": {
        "source_digest": "4d1b1b1f85c2b36580c148e050528d56df514586e0dbfe1198b33836292d7c19",
        "source_nodes": ("chapter", "only_node", "toc"),
        "dispositions": (
            ("chapter", "included"),
            ("only_node", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "One-node learning unit", 0),
            ("structure:2df1f3280ee1d7f04c6e4ae45c2462df", "chapter", "Chapter 1: One node", 0),
        ),
        "content_types": (("chapter", "heading"), ("only_node", "paragraph")),
        "mappings": (
            ("unit", "exact", "structural_evidence", "content:72c271031426446d232540318ba01224"),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F08": {
        "source_digest": "e9600a4d3a9167dbf3fbe1de528a8033f742a60d6b810e842551af6b63ce6c21",
        "source_nodes": ("chapter", "exercise_a", "exercise_b", "exercise_c", "toc"),
        "dispositions": (
            ("chapter", "included"),
            ("exercise_a", "included"),
            ("exercise_b", "included"),
            ("exercise_c", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Exercise-heavy textbook", 0),
            ("structure:cb351c8e2d154da3f91161a218439368", "chapter", "Chapter 1: Practice", 0),
        ),
        "content_types": (
            ("chapter", "heading"),
            ("exercise_a", "exercise"),
            ("exercise_b", "exercise"),
            ("exercise_c", "exercise"),
        ),
        "mappings": (
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:2c53e1ea5370166a799873f41dcdb5ca",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:61ec991e39d934f286dd855c24e64d28",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:aa96c17eff5b3ae31e0c74c3b9a86716",
            ),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F09": {
        "source_digest": "e7217535f88cd61aabc319c9286fa56f41c084926673ce7abf09f3afe7daa63e",
        "source_nodes": (
            "chapter",
            "code",
            "equation",
            "list_child",
            "list_parent",
            "table",
            "toc",
        ),
        "dispositions": (
            ("chapter", "included"),
            ("code", "included"),
            ("equation", "included"),
            ("list_child", "included"),
            ("list_parent", "included"),
            ("table", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Tables equations code and nested lists", 0),
            (
                "structure:c1a17db95bbba1a5c922fb2e2c2d68cf",
                "chapter",
                "Chapter 1: Representations",
                0,
            ),
        ),
        "content_types": (
            ("chapter", "heading"),
            ("code", "code_block"),
            ("equation", "equation"),
            ("list_child", "list"),
            ("list_parent", "list"),
            ("table", "table"),
        ),
        "mappings": (
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:547a47b8077c6b4b7121e0627051d10e",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:7a89f0dbf928810b85e722f440268109",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:d7879a1bf00994a8c446f68cc14b7219",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:e4eee7b909b769a13abe9e002d654e16",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:fb897d61d04899c14404528b9deaaf98",
            ),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F10": {
        "source_digest": "37a2053b677ce1a768b37d408c40c33520f6b49c3bc6be934b075ab2a18f9e5c",
        "source_nodes": ("chapter", "figure_a", "figure_b", "figure_c", "toc"),
        "dispositions": (
            ("chapter", "included"),
            ("figure_a", "included"),
            ("figure_b", "included"),
            ("figure_c", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Image-heavy book with shared assets", 0),
            ("structure:98e40c155111e4709752d5606aeb4ec0", "chapter", "Chapter 1: Images", 0),
        ),
        "content_types": (
            ("chapter", "heading"),
            ("figure_a", "figure"),
            ("figure_b", "figure"),
            ("figure_c", "figure"),
        ),
        "mappings": (
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:a037b4cb528577ce21d1fd0babc6bc59",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:aa03ac9d38a3150939b85a214962389e",
            ),
            (
                "unit",
                "supported",
                "structural_evidence",
                "content:e4b4d937637b233eab29d60d20286f03",
            ),
        ),
        "assets": (
            (
                "figure_a",
                "sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
                "4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
                "available",
            ),
            (
                "figure_b",
                "sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
                "4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
                "available",
            ),
            (
                "figure_c",
                "sha256:4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
                "4c83f38f168697526260c243ff5809af9880b5a300815575ede01d0c2356b3d7",
                "available",
            ),
        ),
        "readiness": "ready",
    },
    "Q6-F11": {
        "source_digest": "052f6bec5cda0ad64342854d4c61ea54dc6445569b15df7e8e6ddd57c2a8c3e2",
        "source_nodes": (
            "appendix",
            "appendix_body",
            "glossary",
            "glossary_body",
            "index",
            "index_body",
            "preface",
            "preface_body",
            "references",
            "references_body",
            "toc",
        ),
        "dispositions": (
            ("appendix", "included"),
            ("appendix_body", "included"),
            ("glossary", "included"),
            ("glossary_body", "included"),
            ("index", "included"),
            ("index_body", "included"),
            ("preface", "included"),
            ("preface_body", "included"),
            ("references", "included"),
            ("references_body", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Appendix glossary index and references", 0),
            ("structure:5cb46d4dc62d2b86ab820d8f624a12b3", "front_matter", "Preface", 0),
            ("structure:5cb46d4dc62d2b86ab820d8f624a12b3", "appendix", "Appendix A", 1),
            ("structure:5cb46d4dc62d2b86ab820d8f624a12b3", "back_matter", "Glossary", 2),
            ("structure:5cb46d4dc62d2b86ab820d8f624a12b3", "back_matter", "Index", 3),
            ("structure:5cb46d4dc62d2b86ab820d8f624a12b3", "back_matter", "References", 4),
        ),
        "content_types": (
            ("appendix", "heading"),
            ("appendix_body", "paragraph"),
            ("glossary", "heading"),
            ("glossary_body", "paragraph"),
            ("index", "heading"),
            ("index_body", "paragraph"),
            ("preface", "heading"),
            ("preface_body", "paragraph"),
            ("references", "heading"),
            ("references_body", "paragraph"),
        ),
        "mappings": (
            ("unit", "exact", "structural_evidence", "content:af4dc24134390811f73e088cb3b27b9b"),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F12": {
        "source_digest": "4809e5075b9def70d27afe539ea406ff67a4d17f2bd1e063668d6e9fb41c04bf",
        "source_nodes": (
            "body",
            "chapter",
            "footer_a",
            "footer_b",
            "header_a",
            "header_b",
            "page_break",
            "toc",
        ),
        "dispositions": (
            ("body", "included"),
            ("chapter", "included"),
            ("footer_a", "non_content"),
            ("footer_b", "non_content"),
            ("header_a", "non_content"),
            ("header_b", "non_content"),
            ("page_break", "non_content"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Publisher headers and footers", 0),
            ("structure:d6b13c9370a5aa78d41f79d3daca6a82", "chapter", "Chapter 1: Body", 0),
        ),
        "content_types": (("body", "paragraph"), ("chapter", "heading")),
        "mappings": (
            ("unit", "exact", "structural_evidence", "content:38f0687a4130f0de2864a9e612624bb8"),
        ),
        "assets": (),
        "readiness": "ready",
    },
    "Q6-F13": {
        "source_digest": "be8b53610bce92355d8bcda25236ef9ec19263dd5da7b0a78403bae0fd02824b",
        "source_nodes": ("body", "chapter", "corrupt", "missing", "toc"),
        "dispositions": (
            ("body", "included"),
            ("chapter", "included"),
            ("corrupt", "included"),
            ("missing", "included"),
            ("toc", "non_content"),
        ),
        "hierarchy": (
            ("", "book", "Corrupt and missing images", 0),
            ("structure:4a4e2431d54b4ab71d682a257b6a103c", "chapter", "Chapter 1: Assets", 0),
        ),
        "content_types": (
            ("body", "paragraph"),
            ("chapter", "heading"),
            ("corrupt", "figure"),
            ("missing", "figure"),
        ),
        "mappings": (
            ("unit", "exact", "structural_evidence", "content:72093be06eefd8e1fba31e02ba08bede"),
        ),
        "assets": (
            (
                "corrupt",
                "sha256:f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae",
                "f2e2c6db1745cc40df646dc40c385487c36e4ceb3f1d5c8d6ad1f7620af1ebae",
                "corrupt",
            ),
            ("missing", "source-node:69ab8ed6-ead0-55be-8ea8-9eb8d1b1c21c", None, "missing"),
        ),
        "readiness": "blocked",
    },
    "Q6-F14": {
        "source_digest": "431b7d91f6e7c2b54c1a7463ffa04e98fd4d9f2f69cebeab834b270294a877b5",
        "source_nodes": ("other", "shared"),
        "dispositions": (("other", "unresolved"), ("shared", "unresolved")),
        "hierarchy": (
            ("", "book", "Ambiguous learning-unit overlap", 0),
            (
                "structure:5c9544727efc83d9ed777d4d05754eb0",
                "unstructured_content",
                "Unstructured content",
                0,
            ),
            (
                "structure:195cc4dc4cc14f1f733cac15aea18328",
                "unstructured_content",
                "Page 1 presentation",
                0,
            ),
        ),
        "content_types": (("other", "paragraph"), ("shared", "paragraph")),
        "mappings": (
            (
                "unit_a",
                "ambiguous",
                "structural_evidence",
                "content:c490c81b054d463d7a2d21dc2cb46374",
            ),
            (
                "unit_b",
                "ambiguous",
                "structural_evidence",
                "content:c490c81b054d463d7a2d21dc2cb46374",
            ),
        ),
        "assets": (),
        "readiness": "blocked",
    },
    "Q6-F15": {
        "source_digest": "60c57da726e334650650261e640a0d2ec6805de685f93baf710eba24f9b4252e",
        "source_nodes": ("known", "other"),
        "dispositions": (("known", "unresolved"), ("other", "unresolved")),
        "hierarchy": (
            ("", "book", "Partially unresolved source-node ownership", 0),
            (
                "structure:4083f55a4c98706d1d2aaf4145af455e",
                "unstructured_content",
                "Unstructured content",
                0,
            ),
            (
                "structure:a365b8ce0abec0cc2dbc516a3927be61",
                "unstructured_content",
                "Page 1 presentation",
                0,
            ),
        ),
        "content_types": (("known", "paragraph"), ("other", "paragraph")),
        "mappings": (
            (
                "unit",
                "inferred",
                "structural_evidence",
                "content:7f38e69dedefda882f4f201102d90814",
            ),
        ),
        "assets": (),
        "readiness": "blocked",
    },
}

_FIXTURE_RELATIONSHIP_ORACLES: dict[str, tuple[tuple[str, str, str, str], ...]] = {
    "Q6-F05": (("body_a", "nested", "body_b", "resolved"),),
    "Q6-F09": (("list_parent", "nested", "list_child", "resolved"),),
}


def _build_fixture(item: _FixtureInput) -> BookQualificationFixture:
    source_identity = f"fixture://book-qualification/{item.fixture_id}"
    document_id = _id(item.fixture_id, "document")
    labels: dict[str, UUID] = {}
    nodes: list[DocumentNode] = []
    nodes_by_label: dict[str, DocumentNode] = {}
    for spec in item.node_specs:
        node = DocumentNode(
            id=_id(item.fixture_id, spec.label),
            page=spec.page,
            seq=spec.sequence,
            source=SourceLocation(
                file=source_identity,
                page=spec.page,
                offset=spec.sequence * 10,
                length=5,
            ),
            content=spec.content,
        )
        if spec.style is not None:
            node.style = spec.style
        if spec.bbox is not None:
            node.bbox = spec.bbox
        nodes.append(node)
        nodes_by_label[spec.label] = node
        labels[spec.label] = node.id

    for spec in item.node_specs:
        if spec.parent_label is not None:
            child = nodes_by_label[spec.label]
            parent = nodes_by_label[spec.parent_label]
            child.parent_id = parent.id
            parent.children.append(child)

    if item.toc_labels:
        toc_node = DocumentNode(
            id=_id(item.fixture_id, "toc"),
            page=0,
            seq=-1,
            source=SourceLocation(file=source_identity, page=0, offset=0, length=0),
            content=TableOfContents(
                entries=[
                    TableOfContentsEntry(
                        label=(
                            nodes_by_label[label].content.text.plain_text
                            if isinstance(nodes_by_label[label].content, Heading)
                            else label
                        ),
                        page_number=nodes_by_label[label].page,
                        node_id=nodes_by_label[label].id,
                        indent_level=indent,
                    )
                    for label, indent in item.toc_labels
                ]
            ),
        )
        nodes.insert(0, toc_node)
        labels["toc"] = toc_node.id

    document = CanonicalDocument(
        id=document_id,
        source=source_identity,
        title=item.title,
        nodes=nodes,
    )

    def make_unit(unit_spec: _UnitSpec) -> LearningUnit:
        source_node_ids = [
            labels[label] for label in unit_spec.source_labels if label != "foreign"
        ]
        if "foreign" in unit_spec.source_labels:
            source_node_ids.append(_id(item.fixture_id, "foreign-source"))
        return LearningUnit(
            id=_id(item.fixture_id, unit_spec.label),
            unit_type=unit_spec.unit_type,
            title=unit_spec.label,
            source_node_ids=source_node_ids,
        )

    units = tuple(make_unit(unit_spec) for unit_spec in item.unit_specs)
    return BookQualificationFixture(
        fixture_id=item.fixture_id,
        source_identity=source_identity,
        source_digest=canonical_source_snapshot_digest_for_document(document, source_type=None),
        document=document,
        node_labels=labels,
        units=units,
        verified_asset_node_ids=frozenset(labels[label] for label in item.verified_asset_labels),
    )


def _hierarchy_summary(root: BookStructureNode) -> list[tuple[str, str, str, int]]:
    summary: list[tuple[str, str, str, int]] = []

    def visit(node: BookStructureNode, parent_key: str) -> None:
        summary.append((parent_key, node.type.value, node.title, node.order))
        for child in node.children:
            visit(child, node.stable_key)

    visit(root, "")
    return summary


@pytest.mark.parametrize("fixture_input", _fixture_inputs(), ids=lambda item: item.fixture_id)
def test_phase6_book_qualification_fixture_outputs_are_deterministic(fixture_input) -> None:
    """Compare source identity and all required semantic outputs to fixed oracles."""
    fixture = _build_fixture(fixture_input)
    run_id = _id(fixture.fixture_id, "run")
    snapshot_id = _id(fixture.fixture_id, "snapshot")
    provenance = BookSourceProvenance(
        source_document_id=fixture.document.id,
        processing_run_id=run_id,
        source_snapshot_id=snapshot_id,
        source_snapshot_digest=fixture.source_digest,
        source_type=None,
        source_archive_id=None,
    )

    def assemble():
        return BookAssembler().assemble(
            list(fixture.units),
            fixture.document,
            source_snapshot_id=snapshot_id,
            source_provenance=provenance,
            processing_run_id=run_id,
            verified_asset_source_node_ids=set(fixture.verified_asset_node_ids),
        )

    revision = assemble()
    replay = assemble()
    assert replay.canonical_semantic_output_digest() == (
        revision.canonical_semantic_output_digest()
    )
    plan_id = _id(fixture.fixture_id, "study-plan")
    assessment = validate_book_revision_readiness(
        revision,
        processing_run_id=run_id,
        study_plan_version_id=plan_id,
        study_plan_unit_ids=[unit.id for unit in fixture.units],
        eligible_learning_unit_ids=revision.manifest.eligible_learning_unit_ids,
        assembly_status=AssemblyStatus.ASSEMBLED,
    )
    label_by_id = {node_id: label for label, node_id in fixture.node_labels.items()}
    dispositions = sorted(
        (label_by_id[item.source_node_id], item.disposition.value)
        for item in revision.source_dispositions
    )
    content_types = sorted(
        (label_by_id[source_id], block.payload.type)
        for block in revision.content_blocks
        for source_id in block.source_node_ids
        if source_id in label_by_id
    )
    asset_statuses = sorted(
        [
            (
                label_by_id[block.payload.asset.source_node_id],
                block.payload.asset.asset_id,
                block.payload.asset.content_sha256,
                block.payload.asset.status.value,
            )
            for block in revision.content_blocks
            if isinstance(block.payload, BookFigureContent)
        ]
    )
    mapping_summaries = sorted(
        (
            next(unit.title for unit in fixture.units if unit.id == mapping.learning_unit_id),
            mapping.status.value,
            mapping.method.value,
            mapping.structural_node_key or mapping.content_block_key or "",
        )
        for mapping in revision.learning_unit_mappings
    )
    relationships = sorted(
        (
            label_by_id[relationship.source_node_id],
            relationship.relation.value,
            label_by_id.get(relationship.target_source_node_id, "foreign"),
            relationship.status.value,
        )
        for block in revision.content_blocks
        for relationship in block.relationships
    )
    expected = _FIXTURE_ORACLES[fixture.fixture_id]
    actual = {
        "source_digest": fixture.source_digest,
        "source_nodes": tuple(sorted(fixture.node_labels)),
        "dispositions": tuple(dispositions),
        "hierarchy": tuple(_hierarchy_summary(revision.root)),
        "content_types": tuple(content_types),
        "mappings": tuple(mapping_summaries),
        "assets": tuple(asset_statuses),
        "readiness": assessment.readiness.learning_readiness.value,
    }
    assert fixture.source_identity == f"fixture://book-qualification/{fixture.fixture_id}"
    assert fixture.node_labels == {
        label: _id(fixture.fixture_id, label) for label in fixture.node_labels
    }
    assert len(dispositions) == len(fixture.document.nodes)
    assert actual == expected
    assert tuple(relationships) == _FIXTURE_RELATIONSHIP_ORACLES.get(fixture.fixture_id, ())


@pytest.mark.asyncio
@pytest.mark.parametrize("fixture_input", _fixture_inputs(), ids=lambda item: item.fixture_id)
async def test_phase6_fixture_round_trips_normalized_persistence(fixture_input) -> None:
    """Persist and hydrate every fixture through the normalized revision repository."""
    fixture = _build_fixture(fixture_input)
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

        async with factory() as session:
            session.add(
                CanonicalDocumentRow(
                    id=fixture.document.id,
                    source=fixture.document.source,
                    title=fixture.document.title,
                    metadata_json=fixture.document.metadata.model_dump(mode="json"),
                    nodes_json=DocumentRepository._serialize_nodes(fixture.document.nodes),
                )
            )
            session.add_all(
                [
                    LearningUnitIdentityRow(id=unit.id, document_id=fixture.document.id)
                    for unit in fixture.units
                ]
            )
            await session.flush()
            processing_run = await ProcessingRunRepository(session).create_run(fixture.document.id)
            session.add_all(
                [
                    LearningUnitRow(
                        id=unit.id,
                        document_id=fixture.document.id,
                        identity_id=unit.id,
                        processing_run_id=processing_run.id,
                        unit_type=unit.unit_type.value,
                        source_node_ids_json=[str(node_id) for node_id in unit.source_node_ids],
                    )
                    for unit in fixture.units
                ]
            )
            await session.flush()
            session.add_all(
                [
                    DocumentProcessingRunUnitRow(
                        document_id=fixture.document.id,
                        processing_run_id=processing_run.id,
                        identity_id=unit.id,
                        learning_unit_version_id=unit.id,
                    )
                    for unit in fixture.units
                ]
            )
            await session.flush()
            snapshot = await DocumentRepository(session).stage_source_snapshot(
                fixture.document.id,
                processing_run.id,
                fixture.document,
                source_archive_id=None,
            )
            provenance = BookSourceProvenance(
                source_document_id=fixture.document.id,
                processing_run_id=processing_run.id,
                source_snapshot_id=snapshot.id,
                source_snapshot_digest=snapshot.source_digest,
                source_type=snapshot.source_type,
                source_archive_id=snapshot.source_archive_id,
            )
            revision = BookAssembler().assemble(
                list(fixture.units),
                fixture.document,
                source_snapshot_id=snapshot.id,
                source_provenance=provenance,
                processing_run_id=processing_run.id,
                verified_asset_source_node_ids=set(fixture.verified_asset_node_ids),
            )
            saved = await BookRepository(session).save_revision(revision)
            await session.commit()

        async with factory() as session:
            hydrated = await BookRepository(session).find_revision_by_id(saved.id)
            assert hydrated is not None
            expected_dump = revision.model_copy(update={"is_current": False}).model_dump(
                mode="json"
            )
            actual_dump = hydrated.model_dump(mode="json")
            for collection, key in (
                ("content_blocks", "stable_key"),
                ("structural_candidates", "candidate_key"),
                ("learning_unit_mappings", "id"),
            ):
                expected_dump[collection] = sorted(
                    expected_dump[collection], key=lambda item: item[key]
                )
                actual_dump[collection] = sorted(
                    actual_dump[collection], key=lambda item: item[key]
                )
            assert actual_dump == expected_dump
            assert hydrated.canonical_semantic_output_digest() == (
                revision.canonical_semantic_output_digest()
            )
    finally:
        await engine.dispose()
