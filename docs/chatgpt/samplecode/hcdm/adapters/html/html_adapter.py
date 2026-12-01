"""Minimal HTML text adapter example; does not preserve full DOM structure."""
from html.parser import HTMLParser
from ..base import BaseAdapter
from ...core.evidence import EvidenceBundle,SourceEvidence,SourceLocator,EvidenceStatus
from ...core.model import CanonicalDocument,CanonicalMetadata,CanonicalNode,NodeKind
class _Collector(HTMLParser):
    def __init__(self): super().__init__(); self.items=[]; self.current=None
    def handle_starttag(self,tag,attrs):
        if tag in {"p","h1","h2","h3","li","title"}: self.current=[tag,""]; self.items.append(self.current)
    def handle_data(self,data):
        if self.current is not None: self.current[1]+=data
    def handle_endtag(self,tag):
        if self.current is not None and tag==self.current[0]: self.current=None
class HtmlAdapter(BaseAdapter):
    format_name="html"
    def supports(self,source): return isinstance(source,str) and ("<html" in source.lower() or "<!doctype html" in source.lower())
    def capture(self,source,*,extraction_id,config):
        parser=_Collector(); parser.feed(source)
        bundle=EvidenceBundle("html","inline-html",extraction_id,expected_facets={"selected_elements":EvidenceStatus.OBSERVED})
        for i,(tag,text) in enumerate(parser.items):
            bundle.evidence.append(SourceEvidence(f"{extraction_id}:element:{i}",SourceLocator("inline-html","dom",f"{tag}:{i}"),"html_element",EvidenceStatus.OBSERVED,raw_text=text.strip(),payload={"tag":tag}))
        return bundle
    def interpret(self,evidence,*,config):
        root=CanonicalNode(NodeKind.DOCUMENT); doc=CanonicalDocument(root,CanonicalMetadata(format_hint="html"),source_format="html",extraction_id=evidence.extraction_id)
        for item in evidence.evidence:
            tag=item.payload["tag"]
            if tag=="title": continue
            kind=NodeKind.HEADING if tag.startswith("h") else NodeKind.LIST_ITEM if tag=="li" else NodeKind.PARAGRAPH
            root.add(CanonicalNode(kind,text=item.raw_text,source_evidence_ids=[item.evidence_id],attributes={"html_tag":tag}))
        return doc,[]
