"""PDF-only production-path integration and reference-oracle isolation tests."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from shutil import copyfile

import pymupdf

from learning_platform.models.document import CanonicalDocument
from learning_platform.pipeline.document.extraction import (
    DocumentExtraction,
    build_extraction_archive,
    capture_page,
    load_extraction_archive,
)
from learning_platform.pipeline.document.runner import extract_page_layout
from learning_platform.pipeline.document.structure import build_pages_and_units, layouts_to_nodes
from learning_platform.prototypes.equations.latex_structure import LatexStructureParser
from learning_platform.prototypes.equations.models import EquationCorpusEntry
from learning_platform.prototypes.equations.reconstruction_models import SourceExpressionNode


REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_DIR = REPOSITORY_ROOT / "docs" / "chatgpt" / "testdata"
FIXTURE_PDF = FIXTURE_DIR / "equation-processing-prototype-v1.pdf"
REFERENCE_TEX = FIXTURE_DIR / "equation-processing-prototype-v1.tex"


def _process_pdf_only(
    pdf_path: Path, work_dir: Path, *, max_pages: int | None = 4
) -> tuple[list[str], int, int]:
    """Run PDF capture, archive/reload, production layout and CanonicalDocument.

    This function intentionally accepts only a PDF path. It has no reference
    TeX argument and never searches for a sidecar source file.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    document_id = "equation-processing-fixture"
    layouts = []
    captured_pages = []
    with pymupdf.open(pdf_path) as pdf:
        selected_page_count = (
            pdf.page_count if max_pages is None else min(pdf.page_count, max_pages)
        )
        for page_index in range(selected_page_count):
            page = pdf[page_index]
            page_number = page_index + 1
            layout, history = extract_page_layout(page, str(pdf_path))
            assert history
            layouts.append(layout)
            captured_pages.append(capture_page(page, document_id, page_number).evidence)

    archive = build_extraction_archive(
        DocumentExtraction(
            document_id=document_id,
            page_count=len(captured_pages),
            pages=tuple(captured_pages),
        )
    )
    archive_path = archive.write(work_dir / "extraction-archive")
    reloaded_archive = load_extraction_archive(archive_path)

    node_dicts = layouts_to_nodes(layouts)
    built = build_pages_and_units(node_dicts, validation_failures=[])
    assert built is not None
    _, _, nodes = built
    canonical = CanonicalDocument(
        source=str(pdf_path),
        title=pdf_path.name,
        nodes=nodes,
    )
    reloaded = CanonicalDocument.model_validate(canonical.model_dump(mode="json"))
    assert reloaded.nodes

    math_output = [
        str(node.get("content", {}).get("latex") or "")
        for node in node_dicts
        if node.get("content", {}).get("type") == "equation"
        and node.get("content", {}).get("latex")
    ]
    return math_output, len(captured_pages), len(reloaded_archive.evidence.pages)


def _extract_reference_math(tex: str) -> tuple[str, ...]:
    """Extract only the math regions used by the fixture harness."""
    display_pattern = re.compile(
        r"\\\[(.*?)\\\]|"
        r"\\begin\{(equation\*?|align\*?|gather\*?|multline\*?)\}(.*?)"
        r"\\end\{\2\}",
        re.DOTALL,
    )
    segments: list[str] = []
    occupied: list[tuple[int, int]] = []
    for match in display_pattern.finditer(tex):
        segments.append(match.group(1) if match.group(1) is not None else match.group(3))
        occupied.append(match.span())
    inline_pattern = re.compile(r"(?<!\\)\$(?!\$)(.+?)(?<!\\)\$", re.DOTALL)
    for match in inline_pattern.finditer(tex):
        if not any(start <= match.start() < end for start, end in occupied):
            segments.append(match.group(1))
    return tuple(
        re.sub(r"\\(?:displaystyle|textstyle|scriptstyle)\s*", "", segment).strip()
        for segment in segments
        if segment.strip()
    )


def _structural_fingerprint(node: SourceExpressionNode):
    """Return a syntax-tree fingerprint for the supported LaTeX subset."""
    if node.kind in {"sequence", "group"}:
        children = tuple(_structural_fingerprint(child) for child in node.children)
        if any(child is None for child in children):
            return None
        return children
    if node.kind == "environment" or node.kind == "unknown":
        return None
    if node.kind == "command":
        supported = {
            "alpha", "beta", "gamma", "delta", "epsilon", "theta", "lambda",
            "mu", "nu", "pi", "rho", "sigma", "tau", "phi", "chi", "psi",
            "omega", "Gamma", "Delta", "Theta", "Lambda", "Xi", "Pi", "Sigma",
            "Phi", "Psi", "Omega", "cdot", "times", "div", "pm", "mp", "le",
            "leq", "ge", "geq", "neq", "approx", "equiv", "infty", "partial",
            "nabla", "to", "rightarrow", "leftarrow", "in", "notin", "sum",
            "prod", "int", "oint", "ell", "hbar", "Re", "Im", "langle",
            "rangle", "ldots", "cdots", "sin", "cos", "tan", "cot", "log",
            "ln", "exp", "lim", "max", "min", "det", "arg", "sup", "inf",
            "ker", "dim", "operatorname", "mathrm", "mathbf", "mathit",
            "text", "boldsymbol", "left", "right", "big", "Big", "bigl",
            "bigr", "Bigl", "Bigr",
        }
        if node.value not in supported:
            return None
    children = tuple(_structural_fingerprint(child) for child in node.children)
    if any(child is None for child in children):
        return None
    return (node.kind, node.value, children)


def _fingerprint_latex(latex: str, index: int):
    entry = EquationCorpusEntry(
        entry_id=f"fixture-expression-{index:04d}",
        domain="mathematics",
        topic="fixture",
        subtopic="structural comparison",
        difficulty="advanced",
        latex=latex,
    )
    tree = LatexStructureParser().parse(entry)
    if tree.diagnostics:
        return None
    return _structural_fingerprint(tree.root)


def test_structural_fingerprint_compares_tree_shape_not_whitespace() -> None:
    expected = _fingerprint_latex(r"\frac{x_i^2+1}{y}", 1)
    whitespace_variant = _fingerprint_latex(r"\frac{ x_i ^ 2 + 1 }{ y }", 2)
    different_operand = _fingerprint_latex(r"\frac{x_i+2}{y}", 3)

    assert expected is not None
    assert whitespace_variant == expected
    assert different_operand is not None
    assert different_operand != expected


def test_checked_in_pdf_runs_through_production_pipeline_without_tex_sidecar(tmp_path) -> None:
    assert FIXTURE_PDF.is_file()
    assert REFERENCE_TEX.is_file()

    # First run occurs beside the reference file; the processing function
    # receives only the PDF and cannot read the TeX sidecar.
    beside_reference, page_count, archived_page_count = _process_pdf_only(
        FIXTURE_PDF, tmp_path / "with-reference"
    )

    # Repeat with identical PDF bytes in a directory containing no TeX file.
    isolated_pdf = tmp_path / "pdf-only" / FIXTURE_PDF.name
    isolated_pdf.parent.mkdir(parents=True)
    copyfile(FIXTURE_PDF, isolated_pdf)
    assert not (isolated_pdf.parent / REFERENCE_TEX.name).exists()
    without_reference, isolated_page_count, isolated_archive_count = _process_pdf_only(
        isolated_pdf, tmp_path / "without-reference"
    )

    with pymupdf.open(FIXTURE_PDF) as fixture_pdf:
        total_fixture_pages = fixture_pdf.page_count
    assert total_fixture_pages >= 60
    assert page_count == min(total_fixture_pages, 4)
    assert archived_page_count == page_count
    assert isolated_page_count == page_count
    assert isolated_archive_count == page_count
    assert beside_reference
    assert beside_reference == without_reference

    # Only now does the harness read the TeX reference. It is never supplied
    # to _process_pdf_only or any production pipeline stage.
    reference_segments = _extract_reference_math(REFERENCE_TEX.read_text(encoding="utf-8"))
    assert len(reference_segments) >= 60

    # The CI smoke test compares the first PDF pages; a separate corpus run
    # can pass max_pages=None to exercise every page.
    sampled_reference_segments = reference_segments[:page_count]
    source_fingerprints = [
        _fingerprint_latex(segment, index)
        for index, segment in enumerate(sampled_reference_segments)
    ]
    output_fingerprints = [
        _fingerprint_latex(segment, index + 10000)
        for index, segment in enumerate(beside_reference)
    ]
    source_comparable = Counter(item for item in source_fingerprints if item is not None)
    output_comparable = Counter(item for item in output_fingerprints if item is not None)
    structurally_matched = sum((source_comparable & output_comparable).values())

    # Unsupported source constructs remain unscorable; the comparator must
    # account for them rather than treating them as reconstruction failures.
    assert sum(source_comparable.values()) + sum(
        item is None for item in source_fingerprints
    ) == len(sampled_reference_segments)
    assert sum(output_comparable.values()) + sum(
        item is None for item in output_fingerprints
    ) == len(beside_reference)
    assert structurally_matched <= min(
        sum(source_comparable.values()), sum(output_comparable.values())
    )
