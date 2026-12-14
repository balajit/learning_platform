from __future__ import annotations

from learning_platform.prototypes.equations.latex_parser import SympyLatexParser
from learning_platform.prototypes.equations.models import EquationCorpusEntry


def _entry(entry_id: str, latex: str) -> EquationCorpusEntry:
    return EquationCorpusEntry(
        entry_id=entry_id,
        domain="mathematics",
        topic="parser-alternatives",
        subtopic="M0",
        difficulty="intermediate",
        latex=latex,
        presentation="display",
        parser_mode="symbolic",
    )


def test_sympy_lark_parses_supported_algebraic_latex_subset() -> None:
    parser = SympyLatexParser()
    for entry_id, latex in (
        ("fraction", r"\\frac{x+2}{3}=5"),
        ("radical", r"\\sqrt{x+1}"),
        ("script", r"x^2+3x+2=0"),
    ):
        result = parser.parse(_entry(entry_id, latex))
        assert result.status == "parsed", (entry_id, result.diagnostics)


def test_sympy_lark_does_not_cover_matrix_and_chemistry_domain_markup() -> None:
    parser = SympyLatexParser()
    matrix = parser.parse(_entry(
        "matrix",
        r"\\begin{matrix}1&2\\\\3&4\\end{matrix}",
    ))
    chemistry = parser.parse(_entry(
        "chemistry",
        r"\\ce{H2 + O2 -> H2O}",
    ))
    assert matrix.status == "failed"
    assert chemistry.status == "failed"


def test_sympy_lark_slash_chain_requires_an_explicit_convention_profile() -> None:
    result = SympyLatexParser().parse(_entry("slash-chain", "x/y/z"))
    assert result.status == "parsed"
    # The evaluated backend groups this as x/(y*z), not the project decision's
    # conventional left-to-right (x/y)/z interpretation. Never adopt backend
    # defaults as the project's mathematical convention.
    assert result.expression == "x/(y*z)"
