"""HTML adapter seam. DOM parsing and HTML semantics stay in this adapter."""
from html.parser import HTMLParser
from ..base import BaseAdapter
from ...core.evidence import EvidenceBundle, SourceEvidence, SourceLocator, EvidenceStatus
from ...core.model import CanonicalDocument, CanonicalMetadata, CanonicalNode, NodeKind


class _Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = []
        self.stack = []
    def handle_starttag(self, tag, attrs):
        self.stack.append(tag)
        if tag in {"p", "h1", "h2", "h3", "li", "title"}:
            self.items.append([tag, ""])
    def handle_data(self, data):
        if self.items:
            self.items[-1][1] += data
    def handle_endtag(self, tag):
        if self.stack:
            self.stack.pop()


class HtmlAdapter(BaseAdapter):
    format_name = "html"

    def supports(self, source):
        return isinstance(source, str) and ("<html" in source.lower() or "<!doctype html" in source.lower())

    def capture(self, source, *, extraction_id, config):
        parser = _Collector()
        parser.feed(source)
        bundle = EvidenceBundle(
            source_format="html", document_key="inline-html",
            extraction_id=extraction_id,
            expected_facets={"dom": EvidenceStatus.OBSERVED},
        )
        for i, (tag, text) in enumerate(parser.items):
            bundle.evidence.append(SourceEvidence(
                f"{extraction_id}:dom:{i}",
                SourceLocator("inline-html", "dom", f"{tag}:{i}"),
                "html_element", EvidenceStatus.OBSERVED, raw_text=text.strip(),
                payload={"tag": tag},
            ))
        return bundle

    def interpret(self, evidence, *, config):
        root = CanonicalNode(NodeKind.DOCUMENT)
        doc = CanonicalDocument(root, CanonicalMetadata(format_hint="html"),
                                source_format="html", extraction_id=evidence.extraction_id)
        for item in evidence.evidence:
            tag = item.payload["tag"]
            if tag == "title":
                continue
            kind = (NodeKind.HEADING if tag.startswith("h") else
                    NodeKind.LIST_ITEM if tag == "li" else NodeKind.PARAGRAPH)
            root.add(CanonicalNode(kind, text=item.raw_text,
                                   source_evidence_ids=[item.evidence_id],
                                   attributes={"html_tag": tag}))
        return doc, []
