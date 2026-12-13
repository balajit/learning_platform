"""Run the isolated LaTeX/PDF equation-processing research prototype."""

from __future__ import annotations

import argparse
from pathlib import Path

from learning_platform.prototypes.equations.driver import run_prototype


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS = ROOT / "tests/unit/fixtures/equations/reconstruction_corpus_v1.json.gz"
DEFAULT_OUTPUT = ROOT / "artifacts/equation-processing-prototype-v1"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--input-pdf", type=Path, default=None)
    parser.add_argument(
        "--skip-pdf-build",
        action="store_true",
        help="read --input-pdf instead of compiling the curated corpus",
    )
    args = parser.parse_args()

    report = run_prototype(
        corpus_path=args.corpus,
        output_dir=args.output_dir,
        input_pdf=args.input_pdf,
        build_corpus_pdf=not args.skip_pdf_build,
    )
    pages = report.pdf_observation.pages
    print(f"corpus_entries={report.corpus_entry_count}")
    print(f"pdf={report.pdf_observation.source_path}")
    print(f"pdf_pages={report.pdf_observation.page_count}")
    print(f"pdf_sha256={report.pdf_observation.source_sha256}")
    print(f"symbolic_parser_parsed={sum(item.status == 'parsed' for item in report.symbolic_parser_results)}")
    print(f"symbolic_parser_ambiguous={sum(item.status == 'ambiguous' for item in report.symbolic_parser_results)}")
    print(f"symbolic_parser_unsupported={sum(item.status == 'unsupported' for item in report.symbolic_parser_results)}")
    print(f"symbolic_parser_failed={sum(item.status == 'failed' for item in report.symbolic_parser_results)}")
    print(f"mapped_pdf_cases={len(report.page_cases)}")
    print(f"pdf_compile_status={report.pdf_build.status if report.pdf_build else 'not-built'}")
    print(f"observed_characters={sum(page.character_count for page in pages)}")
    print(f"observed_drawings={sum(len(page.drawings) for page in pages)}")
    reconstruction_path = args.output_dir / "reconstruction_report.json"
    if reconstruction_path.is_file():
        reconstruction = __import__("json").loads(
            reconstruction_path.read_text(encoding="utf-8")
        )
        cases = reconstruction.get("cases", [])
        print(f"page_spatial_maps={sum(bool(case.get('geometry', {}).get('spatial_map')) for case in cases)}")
        print(
            "globally_selected_relations="
            f"{sum(len(case.get('geometry', {}).get('graph_resolution', {}).get('selected_relation_indices', [])) for case in cases)}"
        )
        print(
            "unresolved_graph_relations="
            f"{sum(len(case.get('geometry', {}).get('graph_resolution', {}).get('unresolved_relation_indices', [])) for case in cases)}"
        )
    print(f"report={args.output_dir / 'experiment_report.json'}")


if __name__ == "__main__":
    main()
