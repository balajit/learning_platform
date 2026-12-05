"""PyMuPDF adapter seam. Native PDF semantics stay here, never in core."""
from __future__ import annotations
import hashlib
from pathlib import Path
from ...core.evidence import (
    EvidenceBundle, SourceEvidence, SourceLocator, EvidenceStatus
)
from ...core.model import CanonicalDocument, CanonicalMetadata, CanonicalNode, NodeKind
from ...core.relationships import CanonicalRelationship
from ..base import BaseAdapter


class PyMuPDFAdapter(BaseAdapter):
    format_name = "pdf"

    def supports(self, source: object) -> bool:
        return isinstance(source, (str, Path)) and str(source).lower().endswith(".pdf")

    def capture(self, source: object, *, extraction_id: str,
                config: dict) -> EvidenceBundle:
        try:
            import fitz  # optional dependency; lazy import
        except ImportError as exc:
            raise RuntimeError("PyMuPDF is required for PDF adapter") from exc

        path = Path(source)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        doc = fitz.open(path)
        bundle = EvidenceBundle(
            source_format=self.format_name,
            document_key=digest,
            extraction_id=extraction_id,
            expected_facets={
                "metadata": EvidenceStatus.OBSERVED,
                "toc": EvidenceStatus.OBSERVED,
                "pages": EvidenceStatus.OBSERVED,
                "embedded_files": EvidenceStatus.UNAVAILABLE,
                "annotations": EvidenceStatus.UNAVAILABLE,
            },
            effective_config={"adapter": "pymupdf", "provider_version": getattr(fitz, "VersionBind", None)},
        )
        try:
            meta = doc.metadata or {}
            bundle.evidence.append(SourceEvidence(
                evidence_id=f"{extraction_id}:document:metadata",
                locator=SourceLocator(digest, "document", "metadata"),
                evidence_kind="document_metadata", status=EvidenceStatus.OBSERVED,
                payload={"metadata": meta, "toc": doc.get_toc()},
            ))
            for page_index in range(len(doc)):
                page = doc.load_page(page_index)
                page_no = page_index + 1
                # Keep rawdict as native evidence. Interpretation is a separate
                # adapter operation and must not mutate this snapshot.
                raw = page.get_text("rawdict")
                bundle.evidence.append(SourceEvidence(
                    evidence_id=f"{extraction_id}:page:{page_no}:rawdict",
                    locator=SourceLocator(digest, f"page:{page_no}", "rawdict", page_no,
                                          "pymupdf-page-points"),
                    evidence_kind="pdf_native_text_rawdict",
                    status=EvidenceStatus.OBSERVED,
                    payload={"rawdict": raw, "page_rect": tuple(page.rect)},
                ))
        finally:
            doc.close()
        return bundle

    def interpret(self, evidence, *, config: dict):
        root = CanonicalNode(NodeKind.DOCUMENT)
        document = CanonicalDocument(
            root=root,
            metadata=CanonicalMetadata(format_hint="pdf"),
            source_format="pdf",
            extraction_id=evidence.extraction_id,
        )
        for item in evidence.evidence:
            if item.evidence_kind == "pdf_native_text_rawdict":
                page_node = root.add(CanonicalNode(
                    NodeKind.SECTION,
                    attributes={"page_number": item.locator.page_number},
                    source_evidence_ids=[item.evidence_id],
                ))
                rawdict = item.payload["rawdict"]
                for block_index, block in enumerate(rawdict.get("blocks", [])):
                    if block.get("type") != 0:
                        continue
                    for line_index, line in enumerate(block.get("lines", [])):
                        text = "".join(
                            span.get("text", "")
                            for span in line.get("spans", [])
                        )
                        if text:
                            page_node.add(CanonicalNode(
                                NodeKind.PARAGRAPH,
                                children=[CanonicalNode(NodeKind.TEXT_RUN, text=text)],
                                source_evidence_ids=[item.evidence_id],
                                attributes={"native_block": block_index, "native_line": line_index},
                            ))
        return document, []
