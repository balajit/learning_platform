"""Minimal PyMuPDF evidence adapter example; NOT the production PDF integration."""
from pathlib import Path
import hashlib
from ..base import BaseAdapter
from ...core.evidence import EvidenceBundle,SourceEvidence,SourceLocator,EvidenceStatus
from ...core.model import CanonicalDocument,CanonicalMetadata,CanonicalNode,NodeKind
class PyMuPDFAdapter(BaseAdapter):
    format_name="pdf"
    def supports(self,source): return isinstance(source,(str,Path)) and str(source).lower().endswith(".pdf")
    def capture(self,source,*,extraction_id,config):
        try: import fitz
        except ImportError as exc: raise RuntimeError("PyMuPDF required for PDF adapter") from exc
        path=Path(source); digest=hashlib.sha256(path.read_bytes()).hexdigest(); pdf=fitz.open(path)
        bundle=EvidenceBundle("pdf",digest,extraction_id,expected_facets={"metadata":EvidenceStatus.OBSERVED,"pages":EvidenceStatus.OBSERVED},effective_config={"adapter":"pymupdf","provider_version":getattr(fitz,"VersionBind",None)})
        try:
            bundle.evidence.append(SourceEvidence(f"{extraction_id}:metadata",SourceLocator(digest,"document","metadata"),"pdf_metadata",EvidenceStatus.OBSERVED,payload={"metadata":pdf.metadata or {},"toc":pdf.get_toc()}))
            for i,page in enumerate(pdf):
                bundle.evidence.append(SourceEvidence(f"{extraction_id}:page:{i+1}",SourceLocator(digest,f"page:{i+1}","rawdict",i+1,"pymupdf-page-points"),"pdf_rawdict",EvidenceStatus.OBSERVED,payload={"rawdict":page.get_text("rawdict"),"page_rect":tuple(page.rect)}))
        finally: pdf.close()
        return bundle
    def interpret(self,evidence,*,config):
        root=CanonicalNode(NodeKind.DOCUMENT); doc=CanonicalDocument(root,CanonicalMetadata(format_hint="pdf"),source_format="pdf",extraction_id=evidence.extraction_id)
        for item in evidence.evidence:
            if item.evidence_kind!="pdf_rawdict": continue
            page=root.add(CanonicalNode(NodeKind.SECTION,attributes={"page_number":item.locator.page_number},source_evidence_ids=[item.evidence_id]))
            for bi,block in enumerate(item.payload["rawdict"].get("blocks",[])):
                if block.get("type")!=0: continue
                for li,line in enumerate(block.get("lines",[])):
                    text="".join(s.get("text","") for s in line.get("spans",[]))
                    if text: page.add(CanonicalNode(NodeKind.PARAGRAPH,text=text,source_evidence_ids=[item.evidence_id],attributes={"native_block":bi,"native_line":li}))
        return doc,[]
