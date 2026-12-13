# PDF source test data

This folder contains eight selected PDF source fixtures (seven page-content samples plus one document-contents/outline sample) and their independent English descriptions.

- `00_Contents.pdf` — document table of contents / PDF outline
- `a2_p09.pdf`
- `e_equations.pdf`
- `chem_p12.pdf`
- `a2_p19.pdf`
- `t_periodic.pdf`
- `t_quantities.pdf`
- `bigler_p314.pdf`
- [English source descriptions](source_descriptions.en.md)

## Purpose

The English descriptions are a source-derived human-readable reference, independent of CanonicalDocument and independent of current pipeline output. They describe the page as a careful reader would read it aloud.

Mathematical expressions are spoken in English, including operators, subscripts, superscripts, fractions, vector notation, units, and the relationships between equations and explanatory prose. Tables retain associations between headings, rows, columns, and values. Figures and captions are described with their explanatory relationships.

## Qualification status

The descriptions are a first transcription baseline, not yet a fully adjudicated golden oracle. In particular, the periodic-table description summarizes the chart organization and period sequence but does not transcribe every element's atomic mass and group coordinate. The circuit-symbol shapes in Table O require the original PDF image. Any apparent source inconsistencies are flagged rather than silently corrected.

Before using these descriptions as strict behavioral test expectations, review them against the corresponding PDF page images and complete the explicitly identified transcription gaps. Do not derive expected text from CanonicalDocument output.

## Footnote candidate coverage

The current source corpus contains superscript/exponent and unit notation, but the independent English descriptions do not identify an adjudicated positive footnote page. In particular, t_quantities.pdf contains superscripted powers/units and is used as a real-PDF false-positive guard; a2_p19.pdf also contains superscripted unit text. These are not positive footnote examples.

The Stage 3 specialist tests therefore use controlled, generated PDFs for a uniquely labelled page-local footnote, a superscript exponent with a coincidentally matching note label, multiple same-label markers, and a marker/note body split across pages with an explicit Endnotes section. Those tests qualify bounded behavior, not the general prevalence or recall of footnote layouts. A real-PDF positive footnote page must be independently adjudicated before making that broader claim.

## Source-fidelity integration fixture

`tests/integration/document/test_pdf_source_fidelity.py` maps each of the eight original PDFs directly from its checked-in bytes and checks source identity, page geometry, document metadata, text block/line/span content and styling, word tuples, rawdict character records, embedded image blocks and fingerprints, table candidate row/column/cell geometry and extracted cell values, text-paint traces, paint-operation order, image resources/placements, links, annotations, widgets, drawings, and CanonicalDocument JSON round-tripping. These are per-object source-to-canonical assertions, not count-only inventory checks. The test writes a machine-readable JSON fidelity report into pytest's temporary directory for each fixture.

The `00_Contents.pdf` case additionally checks that the PDF outline remains a `TableOfContents` node, that title/page/hierarchy order is preserved, and that extended PyMuPDF destination metadata is retained. Displayed PDF page destinations are not interpreted as physical page indices or linked to content nodes unless a later adjudication step establishes that relationship.

These tests qualify mapping and serialization only. They do not claim that an immutable source-archive/persistence service has been implemented; the original fixture files remain the byte-for-byte source artifacts in this repository.
