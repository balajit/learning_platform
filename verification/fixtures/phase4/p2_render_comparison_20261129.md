# P2 Independent Render Comparison — 2026-11-29

## Inputs

- Source: `tests/unit/fixtures/pdfs/AP_Physics_1_Review2.pdf`, page 1 of 18.
- Independent canonical renderer: `ReviewerRenderService`.
- Source rasterizer: PyMuPDF at 144 DPI.
- Canonical output: `verification/fixtures/phase4/p2_render_outputs_20261129/canonical_page_01.pdf` and `.png`.
- Source output: `verification/fixtures/phase4/p2_render_outputs_20261129/source_page_01.pdf` and `.png`.
- Manifest: `verification/fixtures/phase4/p2_render_outputs_20261129/manifest.json`.

## Result

- Source page dimensions: `612 × 792 pt`.
- Canonical page dimensions: `612 × 792 pt`.
- Canonical items rendered: `3`.
- Source PNG SHA-256: `98c76cc4ce84f50d7251a25b79f8de8f669dee8721fd07564e72d95fc43487ab`.
- Canonical PNG SHA-256: `4104e6d0994e222936a8aa7191fbe125b079b5e0a594a6d63b6b28159fe1da7b`.

The independent artifact exists and is reproducibly hashed. The canonical reviewer renderer is a text-flow projection rather than a source-coordinate renderer, so pixel identity is not expected. The material discrepancy is classified as `renderer_projection_difference`, not hidden as a semantic pass. Native source geometry and canonical source references remain covered by the P0/P1 evidence.

## Gate decision

Independent visual evidence is produced with an explicit renderer limitation and retained artifacts. Visual fidelity is not claimed as pixel-equivalent; owner acceptance is required for this bounded residual limitation before readiness can change.
