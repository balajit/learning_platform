# Vendored single-page fixtures + hand transcription ground truth

Source PDFs (licensed course material, internal use only — do not
redistribute): A2_Physics Reference Tables (20 pp), 04d_Equations of
Motion, 01a/01d/02a study-skills pages.

The `ap_p0072.pdf`, `ap_p0075.pdf`, and `ap_p0087.pdf` fixtures are one-page
extracts from the replacement source
`~/Downloads/college-physics-ap-courses-2e.pdf`. Their source pages are 85,
88, and 102 respectively. The existing `ap_p0069.pdf` remains the original
fixture. The replacement edition preserves the same kinematics topics but
stores several equations as vector artwork rather than text-layer glyphs, so
page-sweep assertions use verified prose regions for the replacement pages.

Source-captured geometry snapshots are retained only when their source PDF is
available in this fixture set. Geometry snapshots without a processable local
source PDF are not kept as independent fixture inputs; synthetic geometry
coverage remains in the dedicated generated-fixture tests.

## Transcription convention (KaTeX, locked)

- Sci notation: `6.67 \times 10^{-11}` (always `\times`, never juxtaposed)
- Print slashes stay inline (`MeV/c^{2}`, `J/(mol·K)`); print-stacked
  units are `\frac` (Table B `m/s^{2}`, `N·m^{2}/kg^{2}` stack with no
  vinculum — zoom-verified). Spacing is print-faithful: native word
  and grouping spaces kept (`6.022140 76`, `9.806 65`, `(80) 10`).
  Test norm collapses 2+-space line boundaries, folds U+2212 to `-`,
  and treats `\times`/`\cdot`/spacing around them as KaTeX-equivalent.
- Scripts `^{}``_{}`; relations `\equiv \approx \leq \geq`; `\Delta \Sigma \sqrt{} \vec{} \hbar \int`
- Greek/°/− stay unicode (`ε μ σ ° −`); `∞` for unbounded; `—`/`-` as printed
- `[drawing]` placeholders for symbol artwork (Table O); figure/poster
  pages transcribed as kind-noted entries, never data tables
- Mechanical extraction: print typos are transcribed, never fixed
  (Table B σ numerator prints `R^{4}` — zoom + font encoding agree)

## Status (transcription phase)

All 20 A2 pages transcribed by reading the PDF text layer
(`expected_a2_pNN.json`, 85 entries). Entries carrying
"VERIFY AT ZOOM" notes need pixel-level confirmation in testing phase:
p02 Rydberg/σ stacked numerators; p04 Table D reconstruction; p06
entropy inequality; p08 Euler digits; p11 none; p15 Li + Z104–118
weights; p17 sci-notation/rounding/trapezoid blocks; p18 90° tan glyph;
p19 none. p14/p20 pin zero native tables. Extractor block splits
(title-block/header-only fragments) are noted per file — the
transcription is the human truth of each visual table.
