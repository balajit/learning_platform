# P4 Inferred-Grid Optimization Equivalence — 2026-11-29

## Method

The optimized `gap_mids_filtered()` implementation was compared with a direct reference implementation preserving the previous nested row/box semantics. Both implementations ran against the same deterministic input: 250 rows and 2,000 boxes.

## Result

- Output equivalence: `True`.
- Reference median across four recorded runs: `0.110547s`.
- Optimized median across four recorded runs: `0.031863s`.
- Reference samples: `0.110774s`, `0.110606s`, `0.110488s`, `0.110463s`.
- Optimized samples: `0.031907s`, `0.031776s`, `0.031819s`, `0.032522s`.
- Approximate median reduction: `71.2%`.

The optimized implementation uses sorted box-center indexes and binary-search slicing before checking actual interval overlaps. Consensus, containment, colspan, and subdivision semantics are unchanged.

## Regression coverage

`tests/unit/test_inferred_grid.py::test_gap_filter_optimized_output_matches_reference` locks the semantic equivalence for a deterministic representative case. The existing inferred-grid suite and the P4 table suite remain green.
