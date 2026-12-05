# Gate 1 — HTML and DOCX adapters

Implement HTML and DOCX first to exercise explicit logical structure before PDF layout inference.

HTML: DOM parent/child structure, headings, lists, tables, links, captions, footnotes, reading order.
DOCX: paragraphs/styles, numbering, nested tables, merged cells, sections, headers/footers, footnotes/endnotes,
relationships, images, drawing anchors, and text runs.

Do not flatten tables to strings or lose source part/paragraph/run/cell identity.
Record unsupported/unavailable facets explicitly. Build source-backed fixtures for every supported feature.
The current scaffold is intentionally minimal and is not qualified for these advanced features yet.
