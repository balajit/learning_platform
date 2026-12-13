"""Build a research PDF from the curated LaTeX corpus using pdfLaTeX."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pymupdf

from learning_platform.prototypes.equations.models import EquationCorpus, PdfBuildResult


_LATEX_PREAMBLE = r"""\documentclass[10pt]{article}
\usepackage[margin=0.72in]{geometry}
\usepackage[T1]{fontenc}
\usepackage{lmodern}
\usepackage{amsmath,amssymb,mathtools,bm,esint}
\usepackage[version=4]{mhchem}
\usepackage{siunitx}
\usepackage{microtype}
\usepackage{enumitem}
\setlength{\parindent}{0pt}
\setlength{\parskip}{5pt}
\allowdisplaybreaks
\pagestyle{plain}
\begin{document}
"""


def render_corpus_tex(corpus: EquationCorpus) -> str:
    """Create a deterministic TeX document with one corpus entry per page."""
    chunks = [
        _LATEX_PREAMBLE,
        r"\begin{center}{\LARGE\bfseries " + corpus.title + r"}\end{center}",
        r"\small " + corpus.description,
        r"\medskip\hrule\medskip",
    ]
    for index, entry in enumerate(corpus.entries):
        title = f"{entry.domain.replace('_', ' ').title()} — {entry.topic}: {entry.subtopic}"
        chunks.extend(
            [
                r"\vspace*{0.4em}",
                r"{\Large\bfseries " + title + r"}\par",
                r"{\small\ttfamily " + entry.entry_id + r"}\par",
                r"\small " + (entry.description or entry.subtopic),
                r"\vspace{1.0em}",
            ]
        )
        if entry.presentation == "inline":
            chunks.append(r"\noindent Example in context: $" + entry.latex + r"$.\par")
        else:
            chunks.append(r"\[\displaystyle " + entry.latex + r"\]")
        chunks.append(r"\vfill")
        chunks.append(r"{\footnotesize Difficulty: " + entry.difficulty + r"}\par")
        if entry.source_references:
            refs = "; ".join(ref.name for ref in entry.source_references)
            chunks.append(r"{\footnotesize Reference: " + refs + r"}\par")
        if index != len(corpus.entries) - 1:
            chunks.append(r"\newpage")
    chunks.append(r"\end{document}")
    return "\n".join(chunks) + "\n"


def build_pdf(
    corpus: EquationCorpus,
    output_pdf: Path,
    *,
    keep_tex: bool = True,
) -> PdfBuildResult:
    """Compile curated TeX without shell escape; never accept arbitrary uploads."""
    executable = shutil.which("pdflatex")
    if executable is None:
        raise RuntimeError(
            "pdflatex was not found; install a TeX distribution with amsmath, mhchem and siunitx"
        )
    output_pdf.parent.mkdir(parents=True, exist_ok=True)
    tex_path = output_pdf.with_suffix(".tex")
    tex_path.write_text(render_corpus_tex(corpus), encoding="utf-8")
    command = [
        executable,
        "-no-shell-escape",
        "-halt-on-error",
        "-interaction=nonstopmode",
        "-file-line-error",
        f"-output-directory={output_pdf.parent}",
        tex_path.name,
    ]
    result = subprocess.run(
        command,
        cwd=output_pdf.parent,
        check=False,
        capture_output=True,
        text=True,
        timeout=180,
    )
    generated_pdf = output_pdf.parent / tex_path.with_suffix(".pdf").name
    if result.returncode != 0 or not generated_pdf.exists():
        tail = "\n".join((result.stdout + "\n" + result.stderr).splitlines()[-40:])
        raise RuntimeError(f"pdfLaTeX failed ({result.returncode}):\n{tail}")
    if generated_pdf != output_pdf:
        generated_pdf.replace(output_pdf)
    log_path = output_pdf.parent / tex_path.with_suffix(".log").name
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    warnings = tuple(
        line.strip()
        for line in log_text.splitlines()
        if "Warning" in line or "Overfull" in line or "Underfull" in line
    )
    with pymupdf.open(output_pdf) as document:
        page_count = len(document)
    if not keep_tex:
        tex_path.unlink(missing_ok=True)
    return PdfBuildResult(
        compiler="pdflatex",
        status="compiled",
        source_tex_path=str(tex_path),
        output_pdf_path=str(output_pdf),
        log_path=str(log_path),
        return_code=result.returncode,
        page_count=page_count,
        warnings=warnings,
    )
