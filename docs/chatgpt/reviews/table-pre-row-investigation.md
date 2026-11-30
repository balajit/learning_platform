# `pre_row` Investigation Findings

## Producer

`table_builder._matrixed_groups()` can inspect an adjacent preceding grid row while forming a candidate. If the preceding row passes the explicit candidate evidence checks, the group records `classification.header_inferred` and removes the preceding row from the stored `grid_rows` while retaining its line stamps for the formation result.

## Consumer

`emit._typed_table_rows()` maps a line whose row ID is immediately before the first stored `grid_rows` value to canonical row zero. That mapping is now enabled only when the matrixed group’s classification audit explicitly records `header_inferred`.

## Established invariant

The mapping is not a general semantic rule that the first two source rows are a two-tier header. It is a narrow row-coordinate bridge for a group whose formation explicitly recorded a preceding-row merge. A bare adjacent integer is not sufficient evidence. If group row IDs and line row IDs disagree without formation evidence, the line is not silently mapped into row zero.

## Evidence status

The a2_p16 source-backed regression proves the corrected ordinary header/data behavior and no longer relies on `pre_row`. The repository does not contain a source-backed fixture that independently establishes a legitimate two-tier header. The regression test therefore verifies that an unannotated synthetic adjacent row is *not* merged; it does not claim two-tier-header capability.

## Decision

Retain the mapping as an explicitly formation-qualified compatibility mechanism rather than remove it speculatively. The underlying coordinate mismatch is corrected at segment/rebuild boundaries. A future source-backed two-tier-header fixture may expand this contract only with independent evidence and exact row ownership assertions.
