"""A loss-aware recursive parser for a useful LaTeX mathematical syntax subset.

This is a source-oracle parser for the synthetic corpus. Unknown commands and
unhandled syntax are retained as nodes rather than silently discarded.
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import cast
from learning_platform.prototypes.equations.reconstruction_models import ExpressionKind, SourceExpressionNode, SourceExpressionTree
from learning_platform.prototypes.equations.models import EquationCorpusEntry

@dataclass
class _Node:
    kind: str
    value: str
    start: int
    end: int
    children: list["_Node"] = field(default_factory=list)

class LatexStructureParser:
    """Parse grouping, scripts, fractions, roots, commands and environments."""
    version = "latex-structure-v1"

    def __init__(self) -> None:
        self.source = ""
        self.position = 0
        self.diagnostics: list[str] = []

    def parse(self, entry: EquationCorpusEntry) -> SourceExpressionTree:
        self.source = entry.latex
        self.position = 0
        self.diagnostics: list[str] = []
        nodes = self._sequence(stop_at_brace=False)
        root = _Node("sequence", "", 0, len(self.source), nodes)
        return SourceExpressionTree(entry_id=entry.entry_id, source_latex=entry.latex,
            parser_version=self.version, root=self._freeze(root, "0"),
            diagnostics=tuple(self.diagnostics))

    def _sequence(self, *, stop_at_brace: bool) -> list[_Node]:
        nodes: list[_Node] = []
        while self.position < len(self.source):
            char = self.source[self.position]
            if char == "}" and stop_at_brace:
                break
            if char.isspace():
                self.position += 1
                continue
            if char in "_^":
                marker_start = self.position
                marker = char
                self.position += 1
                argument = self._argument()
                if not nodes:
                    nodes.append(_Node("unknown", marker, marker_start, argument.end, [argument]))
                    self.diagnostics.append(f"orphan-script-marker-at:{marker_start}")
                    continue
                base = nodes.pop()
                if base.kind == "script":
                    base.children.append(argument)
                    base.value += marker
                    base.end = argument.end
                else:
                    base = _Node("script", marker, base.start, argument.end, [base, argument])
                nodes.append(base)
                continue
            nodes.append(self._atom())
        return nodes

    def _atom(self) -> _Node:
        start = self.position
        char = self.source[self.position]
        if char == "{":
            self.position += 1
            children = self._sequence(stop_at_brace=True)
            if self.position < len(self.source) and self.source[self.position] == "}":
                self.position += 1
            else:
                self.diagnostics.append(f"unclosed-group-at:{start}")
            return _Node("group", "", start, self.position, children)
        if char == "\\":
            return self._command()
        if char.isdigit():
            while self.position < len(self.source) and (self.source[self.position].isdigit() or self.source[self.position] in ".,"):
                self.position += 1
            return _Node("number", self.source[start:self.position], start, self.position)
        self.position += 1
        kind = "operator" if char in "+-=<>|,:;()[]/" else "symbol"
        return _Node(kind, char, start, self.position)

    def _command(self) -> _Node:
        start = self.position
        self.position += 1
        if self.position >= len(self.source):
            return _Node("unknown", "\\", start, self.position)
        if self.source[self.position].isalpha():
            while self.position < len(self.source) and self.source[self.position].isalpha():
                self.position += 1
            command = self.source[start + 1:self.position]
        else:
            command = self.source[self.position]
            self.position += 1
        if command in {"frac", "dfrac", "tfrac", "binom"}:
            numerator, denominator = self._argument(), self._argument()
            return _Node("fraction", command, start, denominator.end, [numerator, denominator])
        if command == "sqrt":
            children: list[_Node] = []
            if self.position < len(self.source) and self.source[self.position] == "[":
                self.position += 1
                index_start = self.position
                while self.position < len(self.source) and self.source[self.position] != "]":
                    self.position += 1
                index_text = self.source[index_start:self.position]
                if self.position < len(self.source):
                    self.position += 1
                children.append(_Node("text", index_text, index_start, self.position))
            radicand = self._argument()
            children.append(radicand)
            return _Node("radical", command, start, radicand.end, children)
        if command == "begin":
            environment = self._argument()
            name = self._plain(environment)
            end_marker = r"\end{" + name + "}"
            body_start = self.position
            end = self.source.find(end_marker, body_start)
            if end < 0:
                self.diagnostics.append(f"unclosed-environment:{name}")
                body = self.source[body_start:]
                self.position = len(self.source)
            else:
                body = self.source[body_start:end]
                self.position = end + len(end_marker)
            return _Node("environment", name, start, self.position, [_Node("text", body, body_start, body_start + len(body))])
        if command in {"left", "right", "big", "Big", "bigl", "bigr", "Bigl", "Bigr"}:
            delimiter = self._argument()
            return _Node("command", command, start, delimiter.end, [delimiter])
        if command in {"operatorname", "mathrm", "mathbf", "mathit", "text", "boldsymbol"}:
            argument = self._argument()
            return _Node("command", command, start, argument.end, [argument])
        return _Node("command", command, start, self.position)

    def _argument(self) -> _Node:
        while self.position < len(self.source) and self.source[self.position].isspace():
            self.position += 1
        if self.position >= len(self.source):
            self.diagnostics.append("missing-command-or-script-argument")
            return _Node("unknown", "", self.position, self.position)
        if self.source[self.position] == "{":
            return self._atom()
        if self.source[self.position] == "\\":
            return self._command()
        return self._atom()

    @staticmethod
    def _plain(node: _Node) -> str:
        if node.children:
            return "".join(LatexStructureParser._plain(child) for child in node.children)
        return node.value

    def _freeze(self, node: _Node, path: str) -> SourceExpressionNode:
        return SourceExpressionNode(node_id=path, kind=cast(ExpressionKind, node.kind), value=node.value,
            children=tuple(self._freeze(child, f"{path}.{index}") for index, child in enumerate(node.children)),
            source_start=node.start, source_end=node.end)
