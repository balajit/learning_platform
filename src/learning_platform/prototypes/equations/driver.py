"""Orchestrate corpus parsing, PDF construction and PDF evidence capture."""

from __future__ import annotations

import json
from pathlib import Path

from learning_platform.prototypes.equations.corpus import load_corpus
from learning_platform.prototypes.equations.latex_parser import SympyLatexParser
from learning_platform.prototypes.equations.models import (
    EquationExperimentReport,
    EquationPageCase,
)
from learning_platform.prototypes.equations.latex_structure import LatexStructureParser
from learning_platform.prototypes.equations.layout_reconstructor import GeometryReconstructor
from learning_platform.prototypes.equations.pdf_builder import build_pdf
from learning_platform.prototypes.equations.pdf_reader import PyMuPDFEquationReader
from learning_platform.prototypes.equations.reconstruction_compare import compare_structures
from learning_platform.prototypes.equations.reconstruction_models import (
    EquationReconstructionCase,
    EquationReconstructionReport,
)


def run_prototype(
    *,
    corpus_path: Path,
    output_dir: Path,
    input_pdf: Path | None = None,
    build_corpus_pdf: bool = True,
) -> EquationExperimentReport:
    """Run the full experiment and persist its typed observations as JSON."""
    corpus = load_corpus(corpus_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    symbolic_parser = SympyLatexParser()
    symbolic_results = tuple(symbolic_parser.parse(entry) for entry in corpus.entries)
    (output_dir / "latex_symbolic_results.json").write_text(
        json.dumps(
            [result.model_dump(mode="json") for result in symbolic_results],
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    pdf_build = build_pdf(corpus, output_dir / "equation-corpus.pdf") if build_corpus_pdf else None
    generated_pdf = Path(pdf_build.output_pdf_path) if pdf_build else None
    pdf_to_read = input_pdf or generated_pdf
    if pdf_to_read is None:
        raise ValueError("provide input_pdf or enable build_corpus_pdf")

    observation = PyMuPDFEquationReader().read(pdf_to_read)
    page_cases: tuple[EquationPageCase, ...] = ()
    if input_pdf is None and generated_pdf is not None:
        if len(observation.pages) != len(corpus.entries):
            raise ValueError(
                "generated PDF page count does not match the one-entry-per-page corpus layout"
            )
        page_cases = tuple(
            EquationPageCase(
                entry_id=entry.entry_id,
                page_index=page.page_index,
                source_latex=entry.latex,
                presentation=entry.presentation,
                symbolic_parse_status=parse_result.status,
                observed_text=page.text_unsorted,
                sorted_text=page.text_sorted,
                span_stream_text=page.span_stream_text,
                character_stream_text=page.character_stream_text,
                character_count=page.character_count,
                drawing_count=len(page.drawings),
                image_count=len(page.image_xrefs),
            )
            for entry, page, parse_result in zip(
                corpus.entries, observation.pages, symbolic_results, strict=True
            )
        )

    reconstruction_parser = LatexStructureParser()
    geometry_reconstructor = GeometryReconstructor()
    reconstruction_cases = tuple(
        EquationReconstructionCase(entry_id=entry.entry_id, source_tree=source_tree,
            geometry=geometry, comparison=compare_structures(entry.entry_id, source_tree.root, geometry))
        for entry, page in zip(corpus.entries, observation.pages, strict=False)
        for source_tree in (reconstruction_parser.parse(entry),)
        for geometry in (geometry_reconstructor.reconstruct(entry.entry_id, page),)
    ) if input_pdf is None and generated_pdf is not None else ()
    if reconstruction_cases:
        reconstruction_report = EquationReconstructionReport(
            parser_version=reconstruction_parser.version, case_count=len(reconstruction_cases),
            cases=reconstruction_cases,
            limitations=("The source parser is a research syntax-tree parser, not a complete TeX engine.",
                "Operand attachment is experimental and currently limited to fraction rules, single-glyph scripts and visible radical signs; delimiters, matrices, accents and complete chemical notation are not yet reconstructed.",
                "Source operand tokens are visible-character projections for the supported LaTeX subset; unsupported commands and environments remain unscorable.",
                "The geometry report separately records reader-reported, geometry-input and preserved character-observation counts; ownership dispositions include every preserved observation, including those without geometry. Image-only, vector-outline or otherwise unobserved page content remains outside the accounting population.",
                "Observed containment is inferred only from strict glyph-membership inclusion; this does not establish semantic equivalence or universal source-to-glyph alignment.",
                "Per-relation precision and recall are strict exact-relationship metrics; visible-character token precision and recall are reported separately.",
                "Strict per-relation metrics remain undefined for a relation type containing any unscorable expected relationship; evaluate reported metrics on held-out expressions."))
        (output_dir / "reconstruction_report.json").write_text(
            reconstruction_report.model_dump_json(indent=2), encoding="utf-8")
    report = EquationExperimentReport(
        corpus_title=corpus.title,
        corpus_schema_version=corpus.schema_version,
        corpus_entry_count=len(corpus.entries),
        symbolic_parser_results=symbolic_results,
        pdf_build=pdf_build,
        page_cases=page_cases,
        pdf_observation=observation,
        notes=(
            "LaTeX source is known construction truth for this synthetic corpus; it is not inferred from the PDF.",
            "SymPy Lark parsing is an experimental symbolic parser and does not cover all LaTeX or domain notation.",
            "pdfLaTeX acceptance establishes TeX compilation, not mathematical correctness or recoverability from PDF.",
            "PyMuPDF observations are retained; the separate reconstruction report records geometric candidates without claiming semantic attachment correctness.",
            "Generated one-entry-per-page cases retain the source LaTeX beside the observed PDF text and glyph geometry for comparison.",
        ),
    )
    (output_dir / "experiment_report.json").write_text(
        report.model_dump_json(indent=2), encoding="utf-8"
    )
    return report
