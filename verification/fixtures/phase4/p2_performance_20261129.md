# P2 Performance and Memory Evidence — 2026-11-29

## Method

The production stage chain was run for one warm-up followed by three recorded runs per fixture. Timing used `perf_counter`; peak resident memory used macOS `resource.getrusage(RUSAGE_SELF).ru_maxrss`. OCR model initialization was included when first encountered in the process.

## Median stage time in seconds

| Fixture | Capture | Segment | Detect | Resolve | Verify | Emit | Canonical nodes |
|---|---:|---:|---:|---:|---:|---:|---:|
| `e_equations.pdf` | 0.156952 | 0.147232 | 0.573034 | 0.102628 | 0.124512 | 0.001750 | 31 |
| `source_table_01.pdf` | 0.269047 | 0.287713 | 0.163106 | 0.370276 | 0.066163 | 0.002387 | 10 |
| `AP_Physics_1_Review2.pdf` page 1 | 0.003578 | 0.002410 | 0.001499 | 0.001512 | 0.003249 | 0.000116 | 3 |

Observed process peak RSS was `883900416` bytes during the OCR-enabled run. This is a process-level peak and includes the loaded OCR/Torch runtime; it is not presented as an isolated pipeline-stage allocation.

## Gate decision

Per-stage timing and process-level memory evidence is recorded. No crash, resource-limit bypass, or unbounded-growth signal was observed in the representative runs. A future benchmark may isolate OCR model memory, but that is not required to reproduce this P2 measurement.
