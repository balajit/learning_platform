"""Deterministic canonical-source fixtures for Phase 6 Book qualification."""

from __future__ import annotations

import json
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from uuid import UUID, uuid5

import pytest
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.capabilities.reviewer_render.service import ReviewerRenderService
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
from learning_platform.services.book_navigation_projection import project_book_navigation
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


_REVIEW_PACKET_PATH = (
    Path(__file__).resolve().parents[2]
    / "docs/chatgpt/validation/human-review/book-qualification-review-packet-20261202.md"
)
_HUMAN_REVIEW_UNAVAILABLE_CASES = frozenset({"Q6-F03", "Q6-F13", "Q6-F14", "Q6-F15"})
_REVIEW_FIRST_PASS_GROUPS = (
    ("Structure and continuity", ("Q6-F01", "Q6-F02", "Q6-F05")),
    ("Pedagogical content and assets", ("Q6-F08", "Q6-F09", "Q6-F10")),
    ("Blocked uncertainty cases", tuple(sorted(_HUMAN_REVIEW_UNAVAILABLE_CASES))),
)
_REVIEW_CONDITIONAL_FOLLOW_UPS = (
    ("Q6-F04", "multiple sections on one page"),
    ("Q6-F06", "a section boundary within one page"),
    ("Q6-F07", "a one-node LearningUnit"),
    ("Q6-F11", "appendices, glossary, index, and references"),
    ("Q6-F12", "publisher headers and footers"),
)
_REVIEW_FOCUS_BY_FIXTURE = {
    "Q6-F01": "Compare explicit TOC order and targets with the assembled chapter/section path and page content.",
    "Q6-F02": "Assess whether consistent headings without a TOC support a coherent inferred hierarchy and findable learning path.",
    "Q6-F03": "Assess whether inconsistent heading evidence is represented as uncertainty and remains blocked rather than being presented as settled structure.",
    "Q6-F04": "Check ordering and navigation where multiple sections begin on the same page.",
    "Q6-F05": "Trace the section and paragraph continuation across source pages; assess continuity and page-to-output references.",
    "Q6-F06": "Check that a page ending one section and starting another preserves the boundary and reading order.",
    "Q6-F07": "Assess whether the single-node unit has enough explicit structural context and whether the resulting destination is findable.",
    "Q6-F08": "Assess whether exercises remain associated with the relevant instructional content and are usable in the learner path.",
    "Q6-F09": "Inspect preservation and navigation of tables, equations, code, and nested lists without treating type agreement as pedagogical correctness.",
    "Q6-F10": "Inspect shared-asset references, captions/alt text, status indicators, and how figures fit into the learner path.",
    "Q6-F11": "Assess whether appendix, glossary, index, and reference material remains discoverable and distinguishable from lesson content.",
    "Q6-F12": "Check whether publisher headers/footers are communicated and do not disrupt content continuity or navigation.",
    "Q6-F13": "Check that missing/corrupt asset evidence is visible, accurately described, and does not erase the blocked state.",
    "Q6-F14": "Assess whether overlapping LearningUnit mappings expose ambiguity, evidence, and impact without implying a unique justified target.",
    "Q6-F15": "Assess whether unresolved source-node ownership is traceable, understandable, and kept ineligible for readiness.",
}


def _review_fence(text: str) -> str:
    fence = "````" if "```" in text else "```"
    return f"{fence}text\n{text}\n{fence}"


def _source_artifact_availability(
    *, source_artifact: str | None, expected_author_outline: str | None
) -> str:
    source_status = (
        f"Available: `{source_artifact}`"
        if source_artifact
        else "UNAVAILABLE: no original PDF or external source artifact is included."
    )
    outline_status = (
        f"Available: `{expected_author_outline}`"
        if expected_author_outline
        else (
            "UNAVAILABLE: no independently authored expected outline was supplied. "
            "The automated fixture hierarchy oracle below is not an author outline."
        )
    )
    return f"- Original source artifact: {source_status}\n- Author-provided expected outline: {outline_status}"


def _json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, default=str)


def _format_source_payload(payload: object) -> str:
    if isinstance(payload, Figure):
        return "\n".join(
            [
                "Synthetic source figure",
                f"Alt text: {payload.alt_text or '[not supplied]'}",
                f"Inline caption: {payload.caption_text or '[not supplied]'}",
                f"Separate caption node: {payload.caption_node_id or '[not supplied]'}",
                f"Synthetic image bytes present: {payload.image_base64 is not None}",
                "Original image artifact: unavailable",
            ]
        )
    return ReviewerRenderService._format_payload(payload)


def _review_fixture_revision(
    fixture: BookQualificationFixture,
) -> tuple[BookRevision, object]:
    run_id = _id(fixture.fixture_id, "review-packet-run")
    snapshot_id = _id(fixture.fixture_id, "review-packet-snapshot")
    provenance = BookSourceProvenance(
        source_document_id=fixture.document.id,
        processing_run_id=run_id,
        source_snapshot_id=snapshot_id,
        source_snapshot_digest=fixture.source_digest,
        source_type=None,
        source_archive_id=None,
    )
    revision = BookAssembler().assemble(
        list(fixture.units),
        fixture.document,
        source_snapshot_id=snapshot_id,
        source_provenance=provenance,
        processing_run_id=run_id,
        verified_asset_source_node_ids=set(fixture.verified_asset_node_ids),
    )
    assessment = validate_book_revision_readiness(
        revision,
        processing_run_id=run_id,
        study_plan_version_id=_id(fixture.fixture_id, "review-packet-plan"),
        study_plan_unit_ids=[unit.id for unit in fixture.units],
        eligible_learning_unit_ids=revision.manifest.eligible_learning_unit_ids,
        assembly_status=AssemblyStatus.ASSEMBLED,
    )
    return revision, assessment


def _render_expected_hierarchy(fixture_id: str) -> str:
    hierarchy = _FIXTURE_ORACLES[fixture_id]["hierarchy"]
    return "\n".join(
        f"{index}. parent=`{parent or '[book root]'}`; type=`{node_type}`; "
        f"order={order}; title={title!r}"
        for index, (parent, node_type, title, order) in enumerate(hierarchy, start=1)
    )


def _render_generated_hierarchy(root: BookStructureNode, label_by_id: dict[UUID, str]) -> str:
    rows: list[str] = []

    def visit(node: BookStructureNode, parent_key: str | None, depth: int) -> None:
        source_labels = [
            label_by_id.get(source_id, f"unlisted:{source_id}")
            for source_id in node.source_node_ids
        ]
        rows.append(
            f"{'  ' * depth}- order={node.order}; type=`{node.type.value}`; "
            f"title={node.title!r}; stable_key=`{node.stable_key}`; "
            f"parent=`{parent_key or '[book root]'}`; source_labels={source_labels!r}; "
            f"source_node_ids={[str(value) for value in node.source_node_ids]!r}"
        )
        for child in node.children:
            visit(child, node.stable_key, depth + 1)

    visit(root, None, 0)
    return "\n".join(rows)


def _render_review_record(fixture: BookQualificationFixture) -> str:
    return "\n".join(
        [
            "#### Durable human-review record (blank until a reviewer completes it)",
            "",
            f"- Fixture ID: `{fixture.fixture_id}`",
            f"- Fixture source digest: `{fixture.source_digest}`",
            "- Reviewer name and educational designation: (record here)",
            "- Subject expertise and intended learner-level/curriculum context: (record here or `not supplied`)",
            "- Review date (ISO 8601): (record here)",
            "- Source artifact actually examined or `unavailable`: (record here)",
            "- Human-authored expected-outline reference or `unavailable`: (record here)",
            "- Narrative learner walkthrough and rationale (not only a checklist): (record here)",
            "- Expected-versus-observed mismatches (quote expected and observed behavior): (record here)",
            "- Source references for each observation (page, source label/UUID, location): (record here)",
            "- Educational impact and severity: (record here)",
            "- Degraded/ambiguous behavior communication assessment: (record here)",
            "- Reviewer disagreement or unresolved interpretation log: (append; do not overwrite)",
            "- Owner disposition for blocking findings/disagreements: (record separately; do not infer)",
            "- Verdict (select exactly one after review): `acceptable` / `needs remediation` / `unable to assess`",
            "",
        ]
    )


def _render_review_fixture(item: _FixtureInput) -> str:
    fixture = _build_fixture(item)
    revision, assessment = _review_fixture_revision(fixture)
    expected = _FIXTURE_ORACLES[fixture.fixture_id]
    renderer = ReviewerRenderService()
    page_projections = renderer.project_revision_pages(revision)
    label_by_id = {node_id: label for label, node_id in fixture.node_labels.items()}
    node_by_id = {node.id: node for node in fixture.document.nodes}
    source_nodes_by_page: dict[int, list[DocumentNode]] = {}
    for node in fixture.document.nodes:
        if node.page > 0:
            source_nodes_by_page.setdefault(node.page, []).append(node)
    for nodes in source_nodes_by_page.values():
        nodes.sort(key=lambda node: (node.seq, str(node.id)))

    rows = [
        f"### {fixture.fixture_id} — {item.title}",
        "",
        f"- Synthetic source identity: `{fixture.source_identity}`",
        f"- Canonical source digest: `{fixture.source_digest}`",
        f"- Fixture source document ID: `{fixture.document.id}`",
        f"- Automated expected readiness: `{expected['readiness']}`",
        f"- Assembled revision readiness: `{assessment.readiness.learning_readiness.value}`",
        (
            "- Case disposition: **blocked uncertainty case; do not promote to READY.**"
            if fixture.fixture_id in _HUMAN_REVIEW_UNAVAILABLE_CASES
            else "- Case disposition: human review is pending; this packet does not set readiness."
        ),
        "",
        "#### Source and outline availability",
        "",
        _source_artifact_availability(source_artifact=None, expected_author_outline=None),
        "- Available source representation: synthetic `CanonicalDocument` nodes listed below; this is not an original artifact.",
        "- Source-faithfulness limitation: a reviewer may assess the synthetic representation, but it cannot establish fidelity to an unavailable original source.",
        "",
        "#### Source TOC evidence (if present; synthetic input only)",
        "",
    ]

    toc_nodes = [
        node for node in fixture.document.nodes if isinstance(node.content, TableOfContents)
    ]
    if not toc_nodes:
        rows.append("No TOC is present in this fixture; no author outline is supplied.")
    else:
        for toc_node in toc_nodes:
            rows.append(f"Synthetic TOC node `{toc_node.id}` (source page {toc_node.page}):")
            for order, entry in enumerate(toc_node.content.entries):
                target_label = label_by_id.get(entry.node_id, "unmatched")
                rows.append(
                    f"- TOC order={order}; indent={entry.indent_level}; page={entry.page_number}; "
                    f"label={entry.label!r}; target_label=`{target_label}`; "
                    f"target_node_id=`{entry.node_id}`"
                )

    rows.extend(
        [
            "",
            "#### Expected automated hierarchy versus generated Book hierarchy",
            "",
            "Expected hierarchy below is the fixed test oracle, not a human-authored outline.",
            "",
            "**Expected hierarchy oracle:**",
            "",
            _review_fence(_render_expected_hierarchy(fixture.fixture_id)),
            "",
            "**Generated Book hierarchy/order:**",
            "",
            _review_fence(_render_generated_hierarchy(revision.root, label_by_id)),
            "",
            "#### Expected dispositions versus assembled dispositions",
            "",
            "| Source label | Source node ID | Expected disposition | Assembled disposition | Reason | Owning structure keys |",
            "|---|---|---|---|---|---|",
        ]
    )
    expected_dispositions = dict(expected["dispositions"])
    actual_dispositions = {item.source_node_id: item for item in revision.source_dispositions}
    for label, source_id in sorted(fixture.node_labels.items()):
        actual = actual_dispositions.get(source_id)
        rows.append(
            f"| `{label}` | `{source_id}` | `{expected_dispositions.get(label, 'missing oracle')}` | "
            f"`{actual.disposition.value if actual else 'missing'}` | "
            f"{(actual.reason or '') if actual else ''} | "
            f"{', '.join(actual.owning_structure_keys) if actual else ''} |"
        )

    rows.extend(
        [
            "",
            "#### Expected source inventory",
            "",
            "| Source label | Source node ID | Page | Sequence | Parent source node | Content type | Source location |",
            "|---|---|---:|---:|---|---|---|",
        ]
    )
    for label, source_id in sorted(fixture.node_labels.items()):
        node = node_by_id.get(source_id)
        if node is None:
            rows.append(
                f"| `{label}` | `{source_id}` | unavailable | unavailable | unavailable | "
                "unlisted LearningUnit source reference | unavailable |"
            )
            continue
        parent_label = label_by_id.get(node.parent_id, "") if node.parent_id else ""
        location = node.source
        rows.append(
            f"| `{label}` | `{node.id}` | {node.page} | {node.seq} | "
            f"{f'`{parent_label}`' if parent_label else '—'} | `{node.content.type}` | "
            f"`{location.file}` page={location.page} offset={location.offset} length={location.length} |"
        )

    rows.extend(["", "#### Canonical source content by source page", ""])
    for page_number, nodes in sorted(source_nodes_by_page.items()):
        rows.extend([f"**Source page {page_number}:**", ""])
        for node in nodes:
            label = label_by_id.get(node.id, "unlabelled")
            parent_label = label_by_id.get(node.parent_id, "") if node.parent_id else ""
            rows.extend(
                [
                    f"- Source node `{label}` / `{node.id}`; seq={node.seq}; "
                    f"parent={f'`{parent_label}`' if parent_label else '—'}; "
                    f"location=`{node.source.file}` page={node.source.page} "
                    f"offset={node.source.offset} length={node.source.length}:",
                    "",
                    _review_fence(_format_source_payload(node.content)),
                    "",
                ]
            )
    non_page_nodes = [node for node in fixture.document.nodes if node.page <= 0]
    if non_page_nodes:
        rows.extend(["**Non-page source structures:**", ""])
        for node in non_page_nodes:
            label = label_by_id.get(node.id, "unlabelled")
            rows.extend(
                [
                    f"- `{label}` / `{node.id}`; source page={node.page}; "
                    f"location=`{node.source.file}` page={node.source.page}:",
                    "",
                    _review_fence(_format_source_payload(node.content)),
                    "",
                ]
            )

    actual_content_types = sorted(
        (label_by_id[source_id], block.payload.type)
        for block in revision.content_blocks
        for source_id in block.source_node_ids
        if source_id in label_by_id
    )
    expected_content_types = dict(expected["content_types"])
    actual_content_type_by_label = dict(actual_content_types)
    rows.extend(
        [
            "#### Expected content types versus generated content types",
            "",
            "These types compare the synthetic fixture oracle with the assembled revision; they are not independent source-fidelity judgments.",
            "",
            "| Source label | Expected type | Generated type |",
            "|---|---|---|",
        ]
    )
    for label in sorted(set(expected_content_types) | set(actual_content_type_by_label)):
        rows.append(
            f"| `{label}` | `{expected_content_types.get(label, 'not expected')}` | "
            f"`{actual_content_type_by_label.get(label, 'not generated')}` |"
        )

    rows.extend(["", "#### Generated Book content by source page", ""])
    if not page_projections:
        rows.append("No generated content slices have a positive source-page location.")
    for page_number, projection in sorted(page_projections.items()):
        rows.extend([f"**Generated output for source page {page_number}:**", ""])
        for content_slice in projection.slices:
            source_labels = [
                label_by_id.get(source_id, f"unlisted:{source_id}")
                for source_id in content_slice.source_node_ids
            ]
            rows.extend(
                [
                    f"- Stable content reference `{content_slice.content_block_key}`; "
                    f"payload type `{content_slice.payload.type}`; "
                    f"source labels={source_labels!r}; "
                    f"source node IDs={[str(value) for value in content_slice.source_node_ids]!r}.",
                    "",
                    _review_fence(ReviewerRenderService._format_content_slice(content_slice)),
                    "",
                ]
            )

    rows.extend(
        [
            "#### LearningUnit mappings and evidence",
            "",
            "**Automated expected mapping oracle (not human-authored evidence):**",
            "",
            "| LearningUnit | Expected status | Expected method | Expected target |",
            "|---|---|---|---|",
        ]
    )
    for unit_label, status, method, target in expected["mappings"]:
        rows.append(f"| `{unit_label}` | `{status}` | `{method}` | `{target}` |")
    if not expected["mappings"]:
        rows.append("| — | no mapping oracle | — | — |")
    rows.extend(["", "**Generated mappings and source evidence:**", ""])
    unit_by_id = {unit.id: unit for unit in fixture.units}
    for mapping in revision.learning_unit_mappings:
        unit = unit_by_id.get(mapping.learning_unit_id)
        unit_label = unit.title if unit is not None else f"unlisted:{mapping.learning_unit_id}"
        target = mapping.structural_node_key or mapping.content_block_key or "[missing target]"
        evidence = _json_text([item.model_dump(mode="json") for item in mapping.evidence])
        findings = _json_text([item.model_dump(mode="json") for item in mapping.findings])
        rows.extend(
            [
                f"**LearningUnit `{unit_label}` / `{mapping.learning_unit_id}`:** "
                f"status=`{mapping.status.value}`; method=`{mapping.method.value}`; "
                f"target=`{target}`; confidence={mapping.confidence!r}; "
                f"readiness_eligible={mapping.eligible_for_learning_readiness}.",
                "",
                "Evidence:",
                "",
                _review_fence(evidence),
                "",
                "Mapping findings:",
                "",
                _review_fence(findings),
                "",
            ]
        )
    if not revision.learning_unit_mappings:
        rows.append("No LearningUnit mappings are generated for this fixture.")

    navigation = project_book_navigation(revision)
    rows.extend(
        [
            "",
            "#### Navigation projection",
            "",
            "| Target key | Kind/type | Title | Source labels/IDs | Pages |",
            "|---|---|---|---|---|",
        ]
    )
    for target in navigation.targets:
        target_labels = [
            label_by_id.get(source_id, f"unlisted:{source_id}")
            for source_id in target.source_node_ids
        ]
        rows.append(
            f"| `{target.stable_key}` | `{target.kind.value}/{target.semantic_type}` | "
            f"{target.title!r} | {target_labels!r} / "
            f"{[str(value) for value in target.source_node_ids]!r} | {target.page_numbers!r} |"
        )
    rows.extend(["", "**Ordered placements:**", ""])
    for placement in navigation.placements:
        rows.append(
            f"- target=`{placement.target_key}` parent=`{placement.parent_key or '[root]'}` "
            f"order={placement.order} depth={placement.depth}"
        )
    rows.extend(["", "**Navigation links and issues:**", ""])
    if not navigation.links and not navigation.issues:
        rows.append("No links or navigation issues are emitted for this fixture.")
    for link in navigation.links:
        rows.append(
            f"- link origin={link.origin.value} kind={link.kind.value} status={link.status.value} "
            f"source=`{link.source_key}` target=`{link.target_key or '[unresolved]'}` "
            f"source_node_id=`{link.source_target_node_id}` label={link.label!r} "
            f"diagnostic={link.diagnostic_code or '—'}"
        )
    for issue in navigation.issues:
        rows.append(
            f"- issue `{issue.code}` entity=`{issue.entity_key}`: {issue.message} "
            f"details={_json_text(issue.details)}"
        )

    asset_rows = [
        block for block in revision.content_blocks if isinstance(block.payload, BookFigureContent)
    ]
    rows.extend(
        [
            "",
            "#### Assets and degraded indicators",
            "",
            "Original source-image bytes are not part of BookFigureContent; inspect only evidence actually available in this synthetic fixture.",
            "",
            "**Automated expected asset oracle (not independent source evidence):**",
            "",
            _review_fence(_json_text(expected["assets"])),
            "",
            "**Generated asset references and indicators:**",
            "",
            "| Source label | Source node ID | Asset ID | SHA-256 | Snapshot ID | Status | Alt text | Caption |",
            "|---|---|---|---|---|---|---|---|",
        ]
    )
    for block in asset_rows:
        payload = block.payload
        asset = payload.asset
        source_label = label_by_id.get(asset.source_node_id, f"unlisted:{asset.source_node_id}")
        rows.append(
            f"| `{source_label}` | `{asset.source_node_id}` | `{asset.asset_id}` | "
            f"`{asset.content_sha256 or 'unavailable'}` | `{asset.source_snapshot_id or 'unavailable'}` | "
            f"**{asset.status.value}** | {payload.alt_text!r} | {payload.caption!r} |"
        )
    if not asset_rows:
        rows.append("| — | — | no figure assets | — | — | — | — | — |")
    rows.extend(
        [
            "",
            "#### Readiness and validation diagnostics",
            "",
            f"- Expected readiness oracle: `{expected['readiness']}`",
            f"- Assembled readiness: `{assessment.readiness.learning_readiness.value}`",
            "- Readiness diagnostics:",
            "",
            _review_fence(
                _json_text(
                    [item.model_dump(mode="json") for item in assessment.readiness.diagnostics]
                )
            ),
            "",
            "- Revision validation diagnostics:",
            "",
            _review_fence(
                _json_text(
                    [
                        item.model_dump(mode="json")
                        for item in revision.validation_report.diagnostics
                    ]
                )
            ),
            "",
            "#### Fixture-specific review focus",
            "",
            f"{_REVIEW_FOCUS_BY_FIXTURE[item.fixture_id]}",
            "",
            "Use the reviewer quick-start and review dimensions above for the learner-goal walkthrough, evidence references, impact, and verdict. Treat automated oracles as comparison aids, not independent source truth.",
            "",
            _render_review_record(fixture),
        ]
    )
    return "\n".join(rows)


def build_phase6_human_review_packet() -> str:
    """Render a source-aware packet without conflating AI and human review."""
    sections = [
        "# Phase 6 Book Qualification — Human Review Packet",
        "",
        "**Packet status:** GPT review of reviewer-guide routing and focus coverage performed; educational human review is deferred to platform testing. **B6 full-platform-behavior gate: PASS under owner-revised criteria (validation §9.22).** This status does not establish educational suitability or source fidelity.",
        "**Fixture baseline:** committed Phase 6 corpus at `b4683dd`; reviewer-guide update committed as `e93a2ab` (parent `64affe4`).",
        "**Purpose:** Give a designated educational reviewer a traceable source-to-generated-Book comparison. This packet does not certify source fidelity, educational usability, or readiness.",
        "",
        "## AI reviewer-guide assessment — performed",
        "",
        "Per owner confirmation recorded 2026-12-03, GPT reviewed the reviewer-guide quick-start and fixture-focus coverage:",
        "",
        "- The quick-start groups fixtures by review purpose; its first-pass route covers structure/continuity, pedagogical content/assets, and all four blocked uncertainty cases.",
        "- Conditional follow-ups cover the remaining fixture archetypes.",
        "- All 15 fixtures have distinct, concise review focuses.",
        "- Detailed evidence and source/page/node references remain intact, and fixture-level human review records remain blank.",
        "",
        "This AI assessment is limited to reviewer-guide routing and coverage. It is not a designated educational human review of source fidelity or pedagogy, does not complete the fixture-level review records, and does not satisfy the revised B6 platform-behavior gate.",
        "",
        "**Owner disposition recorded 2026-12-03:** Defer the designated educational human review to platform testing. This is a separate future activity, not an acceptance criterion under the revised B6 gate; no human review has occurred and the fixture-level review records remain blank.",
        "",
        "## Critical evidence limitation",
        "",
        "All Q6-F01–F15 inputs are synthetic `CanonicalDocument` fixtures assembled in `tests/unit/test_book_qualification_fixtures.py`. The repository does not include original PDFs/source artifacts, independently authored expected outlines, or a specified intended learner level/curriculum for these fixtures. The fixture hierarchy oracle is automated test data, not independent human-authored evidence. Reviewers may assess the synthetic content and whether degraded states are communicated, but must use `unable to assess` where source comparison or pedagogical context is insufficient. Synthetic fixtures alone cannot establish source fidelity or close B6.",
        "",
        "## Reviewer quick-start",
        "",
        "Use this route to prioritize an initial representative pass, not as a checklist that proves B6. The owner-designated reviewer should adjust or expand the sample for the approved source material, learner context, and any findings. All 15 detailed fixture records remain available below.",
        "",
        "| Suggested first-pass group | Fixtures |",
        "|---|---|",
    ]
    fixture_by_id = {item.fixture_id: item for item in _fixture_inputs()}
    for group, fixture_ids in _REVIEW_FIRST_PASS_GROUPS:
        fixture_labels = "; ".join(
            f"`{fixture_id}` — {fixture_by_id[fixture_id].title}" for fixture_id in fixture_ids
        )
        sections.append(f"| {group} | {fixture_labels} |")
    follow_up_labels = "; ".join(
        f"`{fixture_id}` — {focus}" for fixture_id, focus in _REVIEW_CONDITIONAL_FOLLOW_UPS
    )
    sections.extend(
        [
            f"| Conditional follow-up when relevant | {follow_up_labels} |",
            "",
            "### Review workflow",
            "",
            "1. Confirm the reviewer designation, subject expertise, intended learner/curriculum context, and which original source or authored outline is actually available. Do not treat synthetic fixture content or automated oracles as author evidence.",
            "2. For each selected fixture, compare source-node/page/location evidence with generated structure and content; inspect navigation, LearningUnit mapping evidence, assets, readiness, and diagnostics. Use the fixture-specific focus at the start of its record as a prompt, not as a substitute for judgment.",
            "3. Write a learner-goal walkthrough and rationale in the durable record. Cite mismatches by source page, source label/UUID, and generated stable key; state educational impact, severity, assumptions, and disagreements. Preserve disagreements for owner disposition rather than editing the oracle.",
            "4. Complete records only for work actually reviewed; leave unselected records blank. Use `unable to assess` where source or curriculum evidence is insufficient. An initial sample, oracle agreement, or packet completion alone does not establish B6; the final full-platform-behavior gate result is recorded in validation §9.22. Human review is deferred and is not part of the revised B6 gate.",
            "",
            "## Review dimensions",
            "",
            "For representative content, assess (1) structure/order against source evidence and any separately supplied author outline, (2) learner navigation and findability, (3) LearningUnit mapping targets and evidence, (4) content-type and asset fidelity, (5) educational coherence and suitability for the stated learner level, and (6) whether ambiguous, unresolved, missing, or corrupt cases are visibly and correctly degraded. Include a narrative learner-goal walkthrough and rationale, not just a checklist of automated assertions. Record mismatches with source page, source-node label/UUID, generated stable key, and educational impact. Do not silently rewrite automated oracles; preserve disagreements for owner disposition.",
            "",
            "## Reading the packet",
            "",
            "Each fixture separates the automated expected hierarchy oracle from the generated Book hierarchy, then shows source nodes and generated content grouped by source page. Navigation targets/placements, source-node mappings, evidence, assets, readiness diagnostics, and blank durable review-record fields follow. `Source label` is a fixture-local alias for the exact UUID; `fixture://...` identifies the synthetic input, not a retrievable original file.",
            "",
            "## Fixture index",
            "",
            "| Fixture | Archetype | Expected readiness | Human-review scope | Source/author outline |",
            "|---|---|---|---|---|",
        ]
    )
    for item in _fixture_inputs():
        fixture_id = item.fixture_id
        expected_readiness = _FIXTURE_ORACLES[fixture_id]["readiness"].upper()
        review_scope = (
            "Assess uncertainty/degraded-state communication; do not promote to READY"
            if fixture_id in _HUMAN_REVIEW_UNAVAILABLE_CASES
            else "Assess generated content/navigation; source fidelity unavailable"
        )
        sections.append(
            f"| `{fixture_id}` | {item.title} | **{expected_readiness}** | "
            f"{review_scope} | Unavailable |"
        )
    sections.extend(["", "## Fixture review records", ""])
    sections.extend(_render_review_fixture(item) for item in _fixture_inputs())
    sections.extend(
        [
            "## B6 gate rule",
            "",
            "The current B6 status is PASS as recorded in validation §9.22. The gate passes only when all required Phase 6 platform test layers are executed against one exact candidate revision and pass, with failures resolved and skips, exclusions, and residuals explicitly reconciled or owner-accepted as defined in validation §9.21. This gate does not certify educational suitability or source fidelity. The deferred human review is a separate future activity, not a B6 acceptance criterion.",
            "",
        ]
    )
    return "\n".join(sections)


def test_phase6_human_review_packet_matches_generated_fixture_evidence() -> None:
    assert _REVIEW_PACKET_PATH.is_file()
    assert _REVIEW_PACKET_PATH.read_text(encoding="utf-8") == build_phase6_human_review_packet()


def test_phase6_human_review_packet_provenance_names_committed_guide_revision() -> None:
    metadata = build_phase6_human_review_packet().split(
        "## Critical evidence limitation", maxsplit=1
    )[0]

    assert "reviewer-guide update committed as `e93a2ab` (parent `64affe4`)" in metadata
    assert "uncommitted working tree" not in metadata


def test_phase6_packet_records_ai_guide_assessment_without_claiming_human_review() -> None:
    packet = build_phase6_human_review_packet()
    assessment = packet.split("## AI reviewer-guide assessment — performed", maxsplit=1)[1].split(
        "## Critical evidence limitation", maxsplit=1
    )[0]

    assert "GPT reviewed the reviewer-guide quick-start and fixture-focus coverage" in assessment
    assert "all four blocked uncertainty cases" in assessment
    assert "Conditional follow-ups cover the remaining fixture archetypes" in assessment
    assert "All 15 fixtures have distinct, concise review focuses" in assessment
    assert "fixture-level human review records remain blank" in assessment
    assert "not a designated educational human review" in assessment
    assert "does not satisfy the revised B6 platform-behavior gate" in assessment
    assert "Owner disposition recorded 2026-12-03" in packet
    assert "Defer the designated educational human review to platform testing" in packet
    assert (
        "This is a separate future activity, not an acceptance criterion under the revised B6 gate; no human review has occurred"
        in packet
    )
    assert "not an acceptance criterion under the revised B6 gate" in packet


def test_phase6_packet_b6_gate_requires_full_platform_behavior_only() -> None:
    packet = build_phase6_human_review_packet()
    gate = packet.split("## B6 gate rule", maxsplit=1)[1]

    assert "The current B6 status is PASS as recorded in validation §9.22" in gate
    assert "all required Phase 6 platform test layers" in gate
    assert "one exact candidate revision" in gate
    assert "does not certify educational suitability or source fidelity" in gate
    assert "not a B6 acceptance criterion" in gate


def test_phase6_human_review_packet_index_lists_all_fixtures_and_blocked_cases() -> None:
    packet = build_phase6_human_review_packet()
    index = packet.split("## Fixture index", maxsplit=1)[1].split(
        "## Fixture review records", maxsplit=1
    )[0]
    for item in _fixture_inputs():
        assert f"`{item.fixture_id}`" in index
    for fixture_id in _HUMAN_REVIEW_UNAVAILABLE_CASES:
        assert "do not promote to READY" in index
        assert f"`{fixture_id}`" in index


def test_phase6_human_review_quick_start_prioritizes_cases_without_claiming_b6() -> None:
    packet = build_phase6_human_review_packet()
    quick_start = packet.split("## Reviewer quick-start", maxsplit=1)[1].split(
        "## Review dimensions", maxsplit=1
    )[0]

    assert "initial representative pass, not as a checklist that proves B6" in quick_start
    assert "leave unselected records blank" in quick_start
    assert (
        "the final full-platform-behavior gate result is recorded in validation §9.22"
        in quick_start
    )
    for _group, fixture_ids in _REVIEW_FIRST_PASS_GROUPS:
        for fixture_id in fixture_ids:
            assert f"`{fixture_id}`" in quick_start
    for fixture_id, _focus in _REVIEW_CONDITIONAL_FOLLOW_UPS:
        assert f"`{fixture_id}`" in quick_start
    for fixture_id, focus in _REVIEW_FOCUS_BY_FIXTURE.items():
        assert f"### {fixture_id}" in packet
        assert focus in packet
    assert packet.count("#### Fixture-specific review focus") == len(_REVIEW_FOCUS_BY_FIXTURE)
    assert "Describe a learner-goal walkthrough:" not in packet


def test_phase6_human_review_packet_records_missing_source_and_outline_without_fabrication() -> (
    None
):
    limitation = _source_artifact_availability(source_artifact=None, expected_author_outline=None)
    assert "UNAVAILABLE" in limitation
    assert "no original PDF" in limitation
    assert "no independently authored expected outline" in limitation
    assert "automated fixture hierarchy oracle" in limitation


def test_phase6_human_review_packet_preserves_expected_and_observed_outputs_with_traceability() -> (
    None
):
    item = next(value for value in _fixture_inputs() if value.fixture_id == "Q6-F05")
    fixture = _build_fixture(item)
    revision, _assessment = _review_fixture_revision(fixture)
    packet_section = _render_review_fixture(item)
    assert "Expected hierarchy oracle" in packet_section
    assert "Expected content types versus generated content types" in packet_section
    assert "Generated Book hierarchy/order" in packet_section
    assert "Canonical source content by source page" in packet_section
    assert "Generated Book content by source page" in packet_section
    assert "Automated expected mapping oracle" in packet_section
    assert "page=2 offset=0 length=5" in packet_section
    assert str(fixture.node_labels["body_b"]) in packet_section
    assert any(block.stable_key in packet_section for block in revision.content_blocks)
    assert "Structural reference:" in packet_section


def test_phase6_human_review_record_template_has_all_required_fields() -> None:
    fixture = _build_fixture(
        next(value for value in _fixture_inputs() if value.fixture_id == "Q6-F01")
    )
    record = _render_review_record(fixture)
    for required in (
        "Reviewer name and educational designation",
        "Subject expertise and intended learner-level/curriculum context",
        "Review date (ISO 8601)",
        "Narrative learner walkthrough and rationale",
        "Fixture ID",
        "Fixture source digest",
        "Expected-versus-observed mismatches",
        "Source references for each observation",
        "Educational impact and severity",
        "Reviewer disagreement or unresolved interpretation log",
        "`acceptable` / `needs remediation` / `unable to assess`",
    ):
        assert required in record


@pytest.mark.parametrize("fixture_id", sorted(_HUMAN_REVIEW_UNAVAILABLE_CASES))
def test_phase6_human_review_packet_keeps_uncertainty_cases_blocked(fixture_id: str) -> None:
    item = next(value for value in _fixture_inputs() if value.fixture_id == fixture_id)
    fixture = _build_fixture(item)
    _revision, assessment = _review_fixture_revision(fixture)
    packet_section = _render_review_fixture(item)
    assert _FIXTURE_ORACLES[fixture_id]["readiness"] == "blocked"
    assert assessment.readiness.learning_readiness.value == "blocked"
    assert "blocked uncertainty case; do not promote to READY" in packet_section


def test_phase6_human_review_packet_surfaces_asset_and_mapping_uncertainty() -> None:
    fixture_by_id = {item.fixture_id: item for item in _fixture_inputs()}
    image_heavy = _render_review_fixture(fixture_by_id["Q6-F10"])
    corrupt_assets = _render_review_fixture(fixture_by_id["Q6-F13"])
    ambiguous_mapping = _render_review_fixture(fixture_by_id["Q6-F14"])
    unresolved_ownership = _render_review_fixture(fixture_by_id["Q6-F15"])

    assert "Asset status: available" in image_heavy
    assert "Automated expected asset oracle" in image_heavy
    assert "Asset status: missing" in corrupt_assets
    assert "Asset status: corrupt" in corrupt_assets
    assert "Automated expected mapping oracle" in ambiguous_mapping
    assert "status=`ambiguous`" in ambiguous_mapping
    assert "readiness_eligible=False" in ambiguous_mapping
    assert "`unresolved`" in unresolved_ownership
    assert "status=`inferred`" in unresolved_ownership
    assert "readiness_eligible=False" in unresolved_ownership
