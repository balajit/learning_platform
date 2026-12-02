from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from learning_platform.models.book import BookRevision, BookSourceLocation


class ReviewerRenderError(RuntimeError):
    """Raised when reviewer rendering operations fail."""


@dataclass(frozen=True)
class RenderedPageArtifacts:
    pdf_bytes: bytes
    png_bytes: bytes
    text_summary: str
    item_count: int
    truncated: bool


@dataclass(frozen=True)
class ReviewerStructureContext:
    stable_key: str
    node_type: str
    title: str
    reference_order: int
    shared_content_evidence: str | None


@dataclass(frozen=True)
class ReviewerContentSlice:
    content_block_key: str
    payload: Any
    source_node_ids: tuple[UUID, ...]
    source_locations: tuple[BookSourceLocation, ...]
    transformation_lineage: tuple[str, ...]
    structure_references: tuple[tuple[ReviewerStructureContext, ...], ...]


@dataclass(frozen=True)
class ReviewerPageProjection:
    """Revision content projected onto one physical source page."""

    page_number: int
    slices: tuple[ReviewerContentSlice, ...]

    def source_context(self) -> dict[str, Any]:
        """Return JSON-ready provenance retained alongside the review result."""
        return {
            "page_number": self.page_number,
            "content_slices": [
                {
                    "content_block_key": content_slice.content_block_key,
                    "source_node_ids": [str(node_id) for node_id in content_slice.source_node_ids],
                    "source_locations": [
                        source_location.model_dump(mode="json")
                        for source_location in content_slice.source_locations
                    ],
                    "transformation_lineage": list(content_slice.transformation_lineage),
                    "structure_references": [
                        [
                            {
                                "stable_key": item.stable_key,
                                "node_type": item.node_type,
                                "title": item.title,
                                "reference_order": item.reference_order,
                                "shared_content_evidence": item.shared_content_evidence,
                            }
                            for item in reference
                        ]
                        for reference in content_slice.structure_references
                    ],
                }
                for content_slice in self.slices
            ],
        }


class ReviewerRenderService:
    """Render canonical and actual pages into comparable artifacts."""

    def __init__(
        self,
        *,
        max_text_chars: int = 12000,
        reviewer_generated_root: str | Path = "agentic_ops_managed_docs/reviewer_generated",
    ) -> None:
        self._max_text_chars = max(1000, int(max_text_chars))
        self._reviewer_generated_root = Path(reviewer_generated_root).expanduser().resolve()

    def project_revision_pages(self, revision: BookRevision) -> dict[int, ReviewerPageProjection]:
        """Group revision content slices by physical source page without losing references."""
        references_by_key: dict[str, list[tuple[ReviewerStructureContext, ...]]] = {}

        def visit_structure(node: Any, ancestors: tuple[tuple[str, str, str], ...]) -> None:
            path = (*ancestors, (node.stable_key, node.type.value, node.title))
            for reference in node.content_references:
                context = tuple(
                    ReviewerStructureContext(
                        stable_key=stable_key,
                        node_type=node_type,
                        title=title,
                        reference_order=reference.order,
                        shared_content_evidence=reference.shared_content_evidence,
                    )
                    for stable_key, node_type, title in path
                )
                references_by_key.setdefault(reference.content_block_key, []).append(context)
            for child in node.children:
                visit_structure(child, path)

        visit_structure(revision.root, ())
        pages: dict[int, list[ReviewerContentSlice]] = {}
        for block in revision.content_blocks:
            locations_by_page: dict[int, list[BookSourceLocation]] = {}
            for source_location in block.source_locations:
                page_number = int(source_location.location.page)
                if page_number > 0:
                    locations_by_page.setdefault(page_number, []).append(source_location)

            for page_number, source_locations in locations_by_page.items():
                pages.setdefault(page_number, []).append(
                    ReviewerContentSlice(
                        content_block_key=block.stable_key,
                        payload=block.payload,
                        source_node_ids=tuple(block.source_node_ids),
                        source_locations=tuple(source_locations),
                        transformation_lineage=tuple(block.transformation_lineage),
                        structure_references=tuple(references_by_key.get(block.stable_key, [])),
                    )
                )

        return {
            page_number: ReviewerPageProjection(page_number=page_number, slices=tuple(slices))
            for page_number, slices in sorted(pages.items())
        }

    def render_book_page(self, book_page: ReviewerPageProjection) -> RenderedPageArtifacts:
        try:
            import pymupdf
        except Exception as exc:
            raise ReviewerRenderError("PyMuPDF dependency is required for page rendering") from exc

        text_summary = self._build_book_page_text_summary(book_page)

        doc = pymupdf.open()
        try:
            page = doc.new_page(width=612, height=792)
            page.insert_textbox(
                pymupdf.Rect(56.0, 56.0, 556.0, 760.0),
                text_summary,
                fontsize=11,
                lineheight=1.25,
                fontname="helv",
            )

            pdf_bytes = doc.tobytes(garbage=4, deflate=True)
        except Exception as exc:
            raise ReviewerRenderError(f"Failed rendering canonical source page: {exc}") from exc
        finally:
            doc.close()

        png_bytes = self.pdf_bytes_to_png_bytes(pdf_bytes)
        truncated = len(text_summary) >= self._max_text_chars
        return RenderedPageArtifacts(
            pdf_bytes=pdf_bytes,
            png_bytes=png_bytes,
            text_summary=text_summary,
            item_count=len(book_page.slices),
            truncated=truncated,
        )

    def load_pdf_bytes_from_path(self, path: str) -> bytes:
        try:
            return Path(path).read_bytes()
        except Exception as exc:
            raise ReviewerRenderError(f"Failed to read PDF bytes from path: {path}") from exc

    def pdf_bytes_to_png_bytes(self, pdf_bytes: bytes) -> bytes:
        try:
            import pymupdf
        except Exception as exc:
            raise ReviewerRenderError(
                "PyMuPDF dependency is required for PDF rasterization"
            ) from exc

        try:
            doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:
            raise ReviewerRenderError(
                f"Failed to open PDF bytes for rasterization: {exc}"
            ) from exc

        try:
            if len(doc) == 0:
                raise ReviewerRenderError("PDF has no pages")
            pix = doc[0].get_pixmap(alpha=False, dpi=144)
            return pix.tobytes("png")
        except ReviewerRenderError:
            raise
        except Exception as exc:
            raise ReviewerRenderError(f"Failed to convert PDF page to PNG: {exc}") from exc
        finally:
            doc.close()

    def persist_generated_pdf(
        self,
        *,
        pdf_bytes: bytes,
        document_name: str,
        page_id: str,
    ) -> str:
        safe_document_name = self._sanitize_path_component(document_name)
        safe_page_id = self._sanitize_path_component(page_id)
        if not safe_page_id:
            safe_page_id = "page"

        target_dir = self._reviewer_generated_root / safe_document_name
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / f"{safe_page_id}.pdf"
        target_path.write_bytes(pdf_bytes)
        return str(target_path)

    @staticmethod
    def to_base64(payload: bytes) -> str:
        return base64.b64encode(payload).decode("ascii")

    def _build_book_page_text_summary(self, book_page: ReviewerPageProjection) -> str:
        chunks: list[str] = []
        char_count = 0
        for content_slice in book_page.slices:
            formatted = self._format_content_slice(content_slice)
            if not formatted:
                continue
            remaining = self._max_text_chars - char_count
            if remaining <= 0:
                break
            chunks.append(formatted[:remaining])
            char_count += min(len(formatted), remaining)

        combined = "\n\n".join(chunks).strip()
        if not combined:
            return f"[No revision content available for source page {book_page.page_number}]"
        return combined[: self._max_text_chars]

    @classmethod
    def _format_content_slice(cls, content_slice: ReviewerContentSlice) -> str:
        payload = content_slice.payload
        content = cls._format_payload(payload)
        context_lines = [f"Content block: {content_slice.content_block_key}"]
        context_lines.append(
            "Source nodes: " + ", ".join(str(node_id) for node_id in content_slice.source_node_ids)
        )
        for location in content_slice.source_locations:
            source = location.location
            context_lines.append(
                "Source location: "
                f"file={source.file or '[unspecified]'} page={source.page} "
                f"offset={source.offset} length={source.length} "
                f"element_ref={source.element_ref or '[unspecified]'}"
            )
        for reference in content_slice.structure_references:
            path = " > ".join(
                f"{item.node_type}:{item.title or item.stable_key}"
                f"[key={item.stable_key}, ref_order={item.reference_order}]"
                for item in reference
            )
            context_lines.append(f"Structural reference: {path}")
            evidence = reference[-1].shared_content_evidence if reference else None
            if evidence:
                context_lines.append(f"Shared-content evidence: {evidence}")
        if content_slice.transformation_lineage:
            context_lines.append(
                "Transformation lineage: " + " -> ".join(content_slice.transformation_lineage)
            )
        context = "\n".join(context_lines)
        return f"{context}\nPayload ({getattr(payload, 'type', 'unknown')}):\n{content}".strip()

    @classmethod
    def _format_payload(cls, payload: Any) -> str:
        kind = str(getattr(payload, "type", "unknown"))
        if kind in {
            "paragraph",
            "text_item",
            "heading",
            "note",
            "callout",
            "exercise",
            "question",
            "link",
        }:
            text = cls._styled_text(getattr(payload, "text", None))
            if kind == "exercise":
                text = cls._styled_text(getattr(payload, "question", None))
            if not text:
                text = cls._format_positioned_lines(getattr(payload, "lines", []))
            pieces = [text]
            if kind == "heading" and getattr(payload, "number", ""):
                pieces.insert(0, str(payload.number))
            if kind == "heading":
                pieces.insert(0, f"Heading level {getattr(payload, 'level', '')}")
            if kind == "callout" and getattr(payload, "title", ""):
                pieces.insert(0, str(payload.title))
            if kind == "callout":
                pieces.insert(0, f"Callout ({getattr(payload, 'callout_type', 'example')})")
            if kind == "note":
                pieces.insert(0, f"Note ({getattr(payload, 'note_type', 'info')})")
            if kind == "exercise":
                pieces.insert(0, f"Exercise ({getattr(payload, 'exercise_type', 'unknown')})")
                pieces.extend(cls._format_answer_option(option) for option in payload.options)
                pieces.extend(value for value in (payload.solution, payload.explanation) if value)
            if kind == "question":
                pieces.insert(0, f"Question ({getattr(payload, 'question_type', 'unknown')})")
                pieces.extend(cls._format_question_option(option) for option in payload.options)
                pieces.extend(
                    f"Blank {blank.blank_id}: {blank.placeholder} Answer: {blank.answer}"
                    for blank in payload.blanks
                )
                pieces.extend(
                    " ".join(
                        value
                        for value in (
                            cls._styled_text(statement.text),
                            f"Expected answer: {statement.expected_answer}"
                            if statement.expected_answer is not None
                            else "",
                        )
                        if value
                    )
                    for statement in payload.statements
                )
                pieces.extend(value for value in (payload.solution, payload.explanation) if value)
            if kind == "link":
                pieces.append(f"Link type: {payload.link_type}")
                link_target = (
                    getattr(payload, "url", "")
                    or getattr(payload, "target_id", None)
                    or getattr(payload, "page_number", 0)
                )
                if link_target:
                    pieces.append(f"Link target: {link_target}")
                if getattr(payload, "outline_level", 0):
                    pieces.append(f"Outline level: {payload.outline_level}")
            return "\n".join(piece for piece in pieces if piece).strip()

        if kind == "definition":
            return f"{payload.term}: {payload.definition}".strip()
        if kind == "reference":
            return "\n".join(
                value
                for value in (
                    " ".join(
                        value
                        for value in (payload.label, payload.text, f"[{payload.ref_type}]")
                        if value
                    ),
                    f"Target source node: {payload.target_id}" if payload.target_id else "",
                )
                if value
            )
        if kind == "worked_example":
            return "\n".join(
                value
                for value in (
                    payload.title,
                    payload.problem,
                    payload.solution,
                    payload.explanation,
                )
                if value
            )
        if kind == "figure":
            asset = payload.asset
            return "\n".join(
                value
                for value in (
                    f"Figure: {payload.alt_text}" if payload.alt_text else "Figure",
                    payload.caption,
                    f"Asset reference: {asset.asset_id} (source node {asset.source_node_id})",
                    f"Asset status: {asset.status.value}",
                )
                if value
            )
        if kind == "table":
            return cls._format_table(payload)
        if kind == "equation":
            return "\n".join(
                value
                for value in (
                    f"Equation {payload.label}" if payload.label else "",
                    payload.latex,
                    payload.mathml,
                )
                if value
            )
        if kind == "code_block":
            header = " ".join(
                value
                for value in (
                    payload.language,
                    payload.filename,
                    f"starting line {payload.line_start}",
                )
                if value
            )
            return "\n".join(value for value in (header, payload.code) if value)
        if kind == "list":
            entries = [f"List style: {payload.style}"]
            for item in payload.items:
                item_text = cls._styled_text(item.text)
                if not item_text:
                    item_text = cls._format_positioned_lines(item.lines)
                marker = "[x]" if item.checked else "[ ]" if item.checked is not None else "-"
                entries.append(f"{marker} {item_text}")
            return "\n".join(entries)
        if kind == "form_area":
            return "\n".join(
                value
                for value in (
                    f"Form area ({payload.display_hint})" if payload.display_hint else "Form area",
                    cls._safe_json(payload.metadata),
                )
                if value
            )
        if kind == "unknown":
            return f"Unknown content type: {payload.original_type}\n{cls._safe_json(payload.original_payload)}"
        return cls._safe_json(payload)

    @classmethod
    def _format_answer_option(cls, option: Any) -> str:
        label = getattr(option, "label", "")
        text = cls._styled_text(getattr(option, "text", None))
        details = []
        if getattr(option, "is_correct", None) is not None:
            details.append(f"correct={option.is_correct}")
        if getattr(option, "explanation", ""):
            details.append(f"explanation={option.explanation}")
        return " ".join(
            value
            for value in (
                f"- {label}" if label else "-",
                text,
                f"({' ; '.join(details)})" if details else "",
            )
            if value
        )

    @classmethod
    def _format_question_option(cls, option: Any) -> str:
        label = getattr(option, "label", "")
        text = cls._styled_text(getattr(option, "text", None))
        details = []
        if getattr(option, "is_correct", None) is not None:
            details.append(f"correct={option.is_correct}")
        if getattr(option, "explanation", ""):
            details.append(f"explanation={option.explanation}")
        return " ".join(
            value
            for value in (
                f"- {label}" if label else "-",
                text,
                f"({' ; '.join(details)})" if details else "",
            )
            if value
        )

    @classmethod
    def _format_positioned_lines(cls, lines: Any) -> str:
        if not isinstance(lines, list):
            return ""
        return "\n".join(
            text for line in lines if (text := cls._styled_text(getattr(line, "runs", [])))
        )

    @classmethod
    def _format_table(cls, table: Any) -> str:
        lines: list[str] = []
        if table.caption:
            lines.append(table.caption)
        if table.headers:
            lines.append(" | ".join(str(value) for value in table.headers))
        for row in table.rows:
            cells = []
            for cell in row.cells:
                cell_text = "".join(cls._styled_text(run) for run in cell.content)
                if cell.header:
                    cell_text = f"[Header] {cell_text}"
                if cell.row_span > 1 or cell.col_span > 1:
                    cell_text += f" [span {cell.row_span}x{cell.col_span}]"
                cells.append(cell_text)
            row_label = "[Header row] " if row.is_header else ""
            lines.append(row_label + " | ".join(cells))
        if not lines:
            lines.extend(cls._safe_json(table.metadata).splitlines())
        return "\n".join(lines)

    @staticmethod
    def _styled_text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value.strip()
        plain_text = getattr(value, "plain_text", None)
        if isinstance(plain_text, str):
            return plain_text.strip()
        if isinstance(value, list):
            return "".join(ReviewerRenderService._styled_text(item) for item in value)
        text = getattr(value, "text", None)
        if isinstance(text, str):
            return text.strip()
        if isinstance(value, dict):
            text_value = value.get("text")
            if isinstance(text_value, str):
                return text_value.strip()
            runs = value.get("runs")
            if isinstance(runs, list):
                return "".join(ReviewerRenderService._styled_text(run) for run in runs)
        return ""

    @staticmethod
    def _safe_json(value: Any) -> str:
        if hasattr(value, "model_dump"):
            value = value.model_dump(mode="json")
        try:
            serialized = json.dumps(value, ensure_ascii=True, sort_keys=True, default=str)
        except (TypeError, ValueError):
            return "[Content could not be represented as text]"
        return serialized

    @staticmethod
    def _sanitize_path_component(value: str) -> str:
        raw = value.strip()
        if not raw:
            return "unknown"
        safe = raw.replace("/", "_").replace("\\", "_")
        safe = safe.replace("\x00", "")
        safe = safe.strip(".")
        return safe or "unknown"


__all__ = ["ReviewerRenderService", "ReviewerRenderError", "RenderedPageArtifacts"]
