# TDR-10 Scaling and Peak-Memory Qualification — 2026-11-29

The deterministic scaling command measured wall time with `perf_counter()` and peak Python allocation with `tracemalloc` against the existing `infer_slots()` implementation. The machine-readable measurements are in `tdr_scaling_manifest.json`; the prior reference-vs-optimized output-equivalence benchmark remains unchanged and is linked from the manifest.

| Case | Rows × columns | Source boxes | Wall time | Peak Python allocation | Result |
|---|---:|---:|---:|---:|---|
| small | 20 × 3 | 60 | 0.00232833 s | 34,968 B | accepted; 60 assignments |
| medium | 100 × 6 | 600 | 0.07353442 s | 254,182 B | accepted; 600 assignments |
| large-bounded-refusal | 250 × 8 | 2,000 | 0.00297408 s | 279,220 B | deterministic `max_pairwise_comparisons` refusal at 3,498,250 estimated comparisons |
| sparse | 40 × 4 | 80 | 0.00359579 s | 76,456 B | accepted at 50% occupancy |
| dense-overlap | 100 × 6 | 600 | 0.068817 s | 289,808 B | accepted with 25% overlap density |
| fusion-3-observations | 4 × 3 | 12 | 0.00030679 s | 4,631 B | accepted deterministic three-observation fusion |

The matrix varies row/column count, source-box count, occupancy, overlap, candidate/observation count, and tables-per-page metadata. The large case deliberately refuses before pairwise work exceeds the configured bound, so it is not represented as a successful timing qualification. Candidate discovery separately records the PyMuPDF limitation that provider APIs may materialize their result list before the application-controlled retention boundary. No absolute timing threshold was added to ordinary unit tests.
