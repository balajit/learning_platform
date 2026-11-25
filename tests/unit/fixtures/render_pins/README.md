# Render pins: pipeline output snapshots for regression re-runs

One JSON per fixture PDF (`<name>.json`, produced by
`pdfs/scripts/extract_page.py`). Each records node kinds/counts,
equation latex (single tree renderer), orphan counts, harness statuses,
and the native-line homing map for one deterministic pipeline run.

## Contract (read before touching)

These are BEHAVIOR PINS, not ground truth. They lock what the
pipeline currently emits so re-runs fail loudly on unintended change.
They assert nothing about print correctness — that job belongs to the
hand transcription in `expected_a2_*.json` (typed by a human reading
the PDF, never generated from code output).

- A pin mismatch means the code changed behavior: investigate, then
  either fix the code or — with a reviewed, documented reason —
  regenerate the pin. Never hand-edit a pin to match new output.
- Regeneration: re-run `extract_page.py` over
  `tests/unit/fixtures/pdfs/` with the same relative-path prefixes,
  then review the full diff the way battery deltas are reviewed
  (kinds first, then latex ship-diff, then orphans). Unexplained
  deltas block the change.
- Determinism is a precondition: the same tree must reproduce a pin
  byte-for-byte (verified: two consecutive runs diff empty). A
  flickering pin is a pipeline bug, not a test problem.
