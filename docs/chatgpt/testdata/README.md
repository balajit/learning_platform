# PDF source test data

This folder contains the seven selected one-page PDF source fixtures and their independent English descriptions.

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
