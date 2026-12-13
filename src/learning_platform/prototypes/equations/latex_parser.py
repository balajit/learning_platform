"""Experimental LaTeX-to-symbolic parsing through SymPy's Lark backend.

SymPy's LaTeX parser is intentionally treated as one experimental parser, not
as a canonical representation. It does not cover all TeX or domain notation.
Ambiguous, unsupported and failed parses remain distinct outcomes.
"""

from __future__ import annotations

from time import perf_counter
from typing import Any

from learning_platform.prototypes.equations.models import (
    EquationCorpusEntry,
    LatexParseResult,
)


class SympyLatexParser:
    """Parse the symbolic subset supported by SymPy's Lark LaTeX backend."""

    backend = "sympy-lark"

    def parse(self, entry: EquationCorpusEntry) -> LatexParseResult:
        started = perf_counter()
        if entry.parser_mode == "syntax_only":
            return LatexParseResult(
                entry_id=entry.entry_id,
                backend=self.backend,
                status="unsupported",
                source_latex=entry.latex,
                diagnostics=("entry-declared-syntax-only-domain-notation",),
                elapsed_ms=(perf_counter() - started) * 1000,
            )

        try:
            from sympy.parsing.latex import parse_latex

            parsed: Any = parse_latex(entry.latex, backend="lark")
            if getattr(parsed, "data", None) == "_ambig":
                alternatives = tuple(str(child) for child in parsed.children)
                status = "ambiguous"
                expression = None
                diagnostics = ("sympy-lark-returned-ambiguous-parse-tree",)
            else:
                alternatives = ()
                status = "parsed"
                expression = str(parsed)
                diagnostics = ()
        except ImportError as exc:
            status = "unsupported"
            expression = None
            alternatives = ()
            diagnostics = (f"parser-dependency-unavailable:{type(exc).__name__}",)
        except Exception as exc:  # parser errors are recorded per expression
            status = "failed"
            expression = None
            alternatives = ()
            diagnostics = (f"{type(exc).__name__}:{str(exc).splitlines()[0][:240]}",)

        return LatexParseResult(
            entry_id=entry.entry_id,
            backend=self.backend,
            status=status,
            source_latex=entry.latex,
            expression=expression,
            alternatives=alternatives,
            diagnostics=diagnostics,
            elapsed_ms=(perf_counter() - started) * 1000,
        )
