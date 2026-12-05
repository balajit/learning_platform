"""DOCX adapter seam. WordprocessingML-specific interpretation belongs here."""
from pathlib import Path
from ..base import BaseAdapter
from ...core.evidence import EvidenceBundle, SourceEvidence, SourceLocator, EvidenceStatus
from ...core.model import CanonicalDocument, CanonicalMetadata, CanonicalNode, NodeKind


class PythonDocxAdapter(BaseAdapter):
    format_name = "docx"

    def supports(self, source):
        return isinstance(source, (str, Path)) and str(source).lower().endswith(".docx")

    def capture(self, source, *, extraction_id, config):
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("python-docx is required for DOCX adapter") from exc
        path = Path(source)
        doc = Document(path)
        bundle = EvidenceBundle(
            source_format="docx", document_key=str(path.resolve()),
            extraction_id=extraction_id,
            expected_facets={"paragraphs": EvidenceStatus.OBSERVED,
                             "tables": EvidenceStatus.OBSERVED,
                             "headers_footers": EvidenceStatus.UNAVAILABLE},
        )
        # Preserve paragraph style and table cell boundaries as adapter evidence.
        for i, paragraph in enumerate(doc.paragraphs):
            bundle.evidence.append(SourceEvidence(
                f"{extraction_id}:paragraph:{i}",
                SourceLocator(str(path), "body", f"paragraph:{i}"),
                "docx_paragraph", EvidenceStatus.OBSERVED,
                raw_text=paragraph.text,
                payload={"style": paragraph.style.name if paragraph.style else None},
            ))
        for ti, table in enumerate(doc.tables):
            bundle.evidence.append(SourceEvidence(
                f"{extraction_id}:table:{ti}",
                SourceLocator(str(path), "body", f"table:{ti}"),
                "docx_table", EvidenceStatus.OBSERVED,
                payload={"rows": [[cell.text for cell in row.cells] for row in table.rows]},
            ))
        return bundle

    def interpret(self, evidence, *, config):
        root = CanonicalNode(NodeKind.DOCUMENT)
        doc = CanonicalDocument(root, CanonicalMetadata(format_hint="docx"),
                                source_format="docx", extraction_id=evidence.extraction_id)
        for item in evidence.evidence:
            if item.evidence_kind == "docx_paragraph":
                kind = NodeKind.HEADING if (item.payload.get("style") or "").startswith("Heading") else NodeKind.PARAGRAPH
                root.add(CanonicalNode(kind, text=item.raw_text,
                                       source_evidence_ids=[item.evidence_id],
                                       attributes={"style": item.payload.get("style")}))
            elif item.evidence_kind == "docx_table":
                table = root.add(CanonicalNode(NodeKind.TABLE, source_evidence_ids=[item.evidence_id]))
                for row_data in item.payload["rows"]:
                    row = table.add(CanonicalNode(NodeKind.TABLE_ROW))
                    for value in row_data:
                        row.add(CanonicalNode(NodeKind.TABLE_CELL, children=[
                            CanonicalNode(NodeKind.PARAGRAPH, text=value)
                        ]))
        return doc, []
