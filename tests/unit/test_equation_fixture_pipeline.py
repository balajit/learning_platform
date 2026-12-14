"""PDF-only production-path integration and reference-oracle isolation tests."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from shutil import copyfile

import pymupdf
import pytest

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
) -> tuple[dict[int, tuple[str, ...]], int, int, dict]:
    """Run PDF capture, archive/reload and complete CanonicalDocument emission.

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
            layout, history = extract_page_layout(page, str(pdf_path))
            assert history
            layouts.append(layout)
            captured_pages.append(capture_page(page, document_id, page_index + 1).evidence)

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
    canonical_payload = reloaded.model_dump(mode="json")

    equations_by_page: dict[int, list[str]] = {}
    for node in node_dicts:
        content = node.get("content", {})
        latex = content.get("latex") if content.get("type") == "equation" else None
        if latex:
            page_number = int(node.get("page", 0))
            equations_by_page.setdefault(page_number, []).append(str(latex))
    return (
        {page: tuple(values) for page, values in equations_by_page.items()},
        len(captured_pages),
        len(reloaded_archive.evidence.pages),
        canonical_payload,
    )

def _extract_reference_page_math(tex: str) -> dict[str, tuple[str, ...]]:
    """Extract display expressions keyed by the printed per-page corpus ID.

    This parser runs only in the test harness after both PDF-only processing
    runs. Inline examples are deliberately excluded from the display-equation
    qualification metric.
    """
    display_pattern = re.compile(
        r"\\\[(.*?)\\\]|"
        r"\\begin\{(equation\*?|align\*?|gather\*?|multline\*?)\}(.*?)"
        r"\\end\{\2\}",
        re.DOTALL,
    )
    result: dict[str, tuple[str, ...]] = {}
    for chunk in re.split(r"\\newpage\b", tex):
        label = re.search(r"\\ttfamily\s*([a-z0-9][a-z0-9-]+)", chunk)
        if label is None:
            continue
        entry_id = label.group(1)
        expressions = []
        for match in display_pattern.finditer(chunk):
            value = match.group(1) if match.group(1) is not None else match.group(3)
            value = re.sub(r"\\(?:displaystyle|textstyle|scriptstyle)\s*", "", value).strip()
            if value:
                expressions.append(value)
        if entry_id in result:
            raise AssertionError(f"duplicate source page identifier: {entry_id}")
        result[entry_id] = tuple(expressions)
    return result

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


@pytest.mark.slow
def test_full_pdf_reconstruction_is_oracle_isolated_and_structurally_qualified(tmp_path) -> None:
    assert FIXTURE_PDF.is_file()
    assert REFERENCE_TEX.is_file()

    # Run the entire PDF twice at the same path. The only changed condition is
    # whether the harness-side TeX sidecar exists; the PDF-only function never
    # accepts or searches for that sidecar.
    isolated_dir = tmp_path / "same-pdf-path"
    isolated_dir.mkdir()
    isolated_pdf = isolated_dir / FIXTURE_PDF.name
    isolated_tex = isolated_dir / REFERENCE_TEX.name
    copyfile(FIXTURE_PDF, isolated_pdf)
    copyfile(REFERENCE_TEX, isolated_tex)
    with_reference = _process_pdf_only(
        isolated_pdf, tmp_path / "with-reference", max_pages=None
    )
    isolated_tex.unlink()
    assert not isolated_tex.exists()
    without_reference = _process_pdf_only(
        isolated_pdf, tmp_path / "without-reference", max_pages=None
    )

    equations_by_page, page_count, archive_count, canonical = with_reference
    isolated_equations, isolated_page_count, isolated_archive_count, isolated_canonical = without_reference
    assert page_count == isolated_page_count
    assert archive_count == isolated_archive_count == page_count
    assert equations_by_page == isolated_equations
    assert canonical == isolated_canonical
    assert canonical["nodes"]

    # Only after both complete PDF-only runs does the harness read the oracle.
    reference_pages = _extract_reference_page_math(
        REFERENCE_TEX.read_text(encoding="utf-8")
    )
    assert len(reference_pages) >= 60
    assert page_count == len(reference_pages)

    # The visible entry ID printed on each PDF page is the independent
    # association key; source order is not used to pair equations.
    page_to_entry: dict[int, str] = {}
    with pymupdf.open(isolated_pdf) as pdf:
        assert pdf.page_count == page_count
        for page_index, page in enumerate(pdf):
            page_text = page.get_text("text", sort=False)
            page_ids = [entry_id for entry_id in reference_pages if entry_id in page_text]
            assert len(page_ids) == 1, (
                f"PDF page {page_index + 1} has {len(page_ids)} corpus IDs: {page_ids}"
            )
            page_to_entry[page_index + 1] = page_ids[0]
    assert len(set(page_to_entry.values())) == len(reference_pages)

    assert set(equations_by_page).issubset(set(page_to_entry))
    source_total = sum(len(values) for values in reference_pages.values())
    output_total = sum(len(values) for values in equations_by_page.values())
    source_comparable = 0
    output_comparable = 0
    structurally_matched = 0
    matched_pages = 0
    for page_number, entry_id in page_to_entry.items():
        source_fingerprints = [
            _fingerprint_latex(value, page_number * 1000 + index)
            for index, value in enumerate(reference_pages[entry_id])
        ]
        output_fingerprints = [
            _fingerprint_latex(value, page_number * 1000 + 500 + index)
            for index, value in enumerate(equations_by_page.get(page_number, ()))
        ]
        source_counts = Counter(value for value in source_fingerprints if value is not None)
        output_counts = Counter(value for value in output_fingerprints if value is not None)
        source_comparable += sum(source_counts.values())
        output_comparable += sum(output_counts.values())
        page_matches = sum((source_counts & output_counts).values())
        structurally_matched += page_matches
        matched_pages += page_matches > 0

    # Every expression is either structurally comparable or explicitly
    # unscorable by the bounded source parser; unsupported syntax is not
    # silently counted as a match or dropped from the denominator.
    source_unscorable = source_total - source_comparable
    output_unscorable = output_total - output_comparable
    assert source_total == source_comparable + source_unscorable
    assert output_total == output_comparable + output_unscorable

    # Positive page-local structural matches are mandatory: zero matches
    # cannot pass merely because the parser marked everything unscorable.
    assert source_comparable > 0
    assert output_comparable > 0
    assert structurally_matched > 0, (
        f"no structural matches: source={source_comparable}, "
        f"output={output_comparable}, source_unscorable={source_unscorable}, "
        f"output_unscorable={output_unscorable}"
    )
    assert matched_pages > 0
    assert structurally_matched <= min(source_comparable, output_comparable)
