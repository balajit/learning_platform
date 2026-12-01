"""Minimal python-docx adapter example; not complete OOXML fidelity."""
from pathlib import Path
from ..base import BaseAdapter
from ...core.evidence import EvidenceBundle,SourceEvidence,SourceLocator,EvidenceStatus
from ...core.model import CanonicalDocument,CanonicalMetadata,CanonicalNode,NodeKind
class PythonDocxAdapter(BaseAdapter):
    format_name="docx"
    def supports(self,source): return isinstance(source,(str,Path)) and str(source).lower().endswith(".docx")
    def capture(self,source,*,extraction_id,config):
        try: from docx import Document
        except ImportError as exc: raise RuntimeError("python-docx required for DOCX adapter") from exc
        path=Path(source); doc=Document(path)
        bundle=EvidenceBundle("docx",str(path.resolve()),extraction_id,expected_facets={"paragraphs":EvidenceStatus.OBSERVED,"tables":EvidenceStatus.OBSERVED,"headers_footers":EvidenceStatus.UNAVAILABLE})
        for i,p in enumerate(doc.paragraphs):
            bundle.evidence.append(SourceEvidence(f"{extraction_id}:p:{i}",SourceLocator(str(path),"body",f"paragraph:{i}"),"docx_paragraph",EvidenceStatus.OBSERVED,raw_text=p.text,payload={"style":p.style.name if p.style else None}))
        for i,t in enumerate(doc.tables):
            bundle.evidence.append(SourceEvidence(f"{extraction_id}:t:{i}",SourceLocator(str(path),"body",f"table:{i}"),"docx_table",EvidenceStatus.OBSERVED,payload={"rows":[[c.text for c in r.cells] for r in t.rows]}))
        return bundle
    def interpret(self,evidence,*,config):
        root=CanonicalNode(NodeKind.DOCUMENT); doc=CanonicalDocument(root,CanonicalMetadata(format_hint="docx"),source_format="docx",extraction_id=evidence.extraction_id)
        for item in evidence.evidence:
            if item.evidence_kind=="docx_paragraph":
                style=item.payload.get("style") or ""; kind=NodeKind.HEADING if style.startswith("Heading") else NodeKind.PARAGRAPH
                root.add(CanonicalNode(kind,text=item.raw_text,source_evidence_ids=[item.evidence_id],attributes={"style":style}))
            elif item.evidence_kind=="docx_table":
                table=root.add(CanonicalNode(NodeKind.TABLE,source_evidence_ids=[item.evidence_id]))
                for values in item.payload["rows"]:
                    row=table.add(CanonicalNode(NodeKind.TABLE_ROW))
                    for value in values: row.add(CanonicalNode(NodeKind.TABLE_CELL,children=[CanonicalNode(NodeKind.PARAGRAPH,text=value)]))
        return doc,[]
