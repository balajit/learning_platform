"""Format-neutral recursive canonical document model (prototype)."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4

class NodeKind(str, Enum):
    DOCUMENT="document"; SECTION="section"; HEADING="heading"; PARAGRAPH="paragraph"
    TEXT_RUN="text_run"; LIST="list"; LIST_ITEM="list_item"; TABLE="table"
    TABLE_ROW="table_row"; TABLE_CELL="table_cell"; FIGURE="figure"; IMAGE="image"
    CAPTION="caption"; EQUATION="equation"; FOOTNOTE="footnote"; PAGE_BREAK="page_break"
    UNKNOWN="unknown"

@dataclass(frozen=True)
class CanonicalMetadata:
    title: str|None=None
    language: str|None=None
    creator: str|None=None
    created: str|None=None
    modified: str|None=None
    format_hint: str|None=None
    custom: dict[str,Any]=field(default_factory=dict)

@dataclass
class CanonicalNode:
    kind: NodeKind
    children: list["CanonicalNode"]=field(default_factory=list)
    text: str|None=None
    attributes: dict[str,Any]=field(default_factory=dict)
    node_id: str=field(default_factory=lambda:str(uuid4()))
    source_evidence_ids: list[str]=field(default_factory=list)
    def add(self, child:"CanonicalNode")->"CanonicalNode":
        self.children.append(child); return child
    def walk(self):
        yield self
        for child in self.children: yield from child.walk()

@dataclass
class CanonicalDocument:
    root: CanonicalNode
    metadata: CanonicalMetadata=field(default_factory=CanonicalMetadata)
    schema_version: str="hcdm/0.1"
    source_format: str="unknown"
    extraction_id: str=""
    def validate_tree(self)->list[str]:
        errors=[]; seen_ids=set(); seen_objects=set()
        def visit(node, ancestors):
            oid=id(node)
            if oid in ancestors:
                errors.append(f"containment cycle at node {node.node_id}"); return
            if oid in seen_objects:
                errors.append(f"shared node object in containment tree: {node.node_id}")
            seen_objects.add(oid)
            if node.node_id in seen_ids: errors.append(f"duplicate node_id {node.node_id}")
            seen_ids.add(node.node_id)
            for child in node.children: visit(child, ancestors|{oid})
        visit(self.root,set())
        if self.root.kind is not NodeKind.DOCUMENT: errors.append("root node must have kind=document")
        return errors
