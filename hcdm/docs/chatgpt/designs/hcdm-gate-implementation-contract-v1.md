# HCDM Gate Implementation Contract for Luna

## Role

Act as principal engineer implementing a new isolated HCDM scaffold. Be conservative, adversarial,
and evidence-driven. Do not change production behavior without explicit owner approval.

## Global rules

- Follow the governing architecture: generic canonical model and pipeline; format-specific adapters.
- Inspect repository conventions and actual current HEAD before coding.
- Do not assume branch, commit, dependency, test command, or package layout from stale docs.
- Keep all prototype code under `docs/chatgpt/samplecode` until an owner-approved migration.
- Do not duplicate current PDF capture, table ownership, source references, or certification models.
- Do not add legacy fallback branches. Owner has explicitly stated legacy inferred-grid behavior
  is not required during development.
- Never infer row roles from occupancy, row index, page position, or visual appearance alone.
- Do not treat `pre_row` as two-tier-header support.
- Do not claim OCR is part of native PDF processing.
- Record unsupported/unavailable/failed/empty distinctly.
- Do not silently convert unresolved source atoms into ordinary flow.
- No commit/push unless separately authorized.

## Required workflow per gate

1. Re-read the architecture and relevant source/design/review/validation docs.
2. Pin current HEAD and working-tree state.
3. Produce a file-level implementation plan.
4. Implement only the authorized gate.
5. Add tests for positive, negative, mutation, ambiguity, and failure paths.
6. Run focused tests, then required broader tests.
7. Record exact commands, environment, counts, node IDs for failures, and artifact hashes.
8. Update `docs/chatgpt/ideas/ledger.md` and recommendation ledger where applicable.
9. Write a gate validation report with VERIFIED / VERIFIED WITH EXCEPTION / BLOCKED / NOT RUN.
10. Stop and request owner decision before next gate if exit criteria are not met.

## Gate-specific first task

Start with Gate 0 only. Review the scaffold critically before implementation. Identify missing contracts,
type holes, determinism issues, serialization issues, identity collisions, tree-sharing/cycle defects,
and certification semantics. Then propose a bounded Gate 0 implementation plan. Do not start Gate 1
until Gate 0 is accepted.

## Required output

- `docs/chatgpt/reviews/hcdm-gate-N-review.md`
- `docs/chatgpt/designs/hcdm-gate-N-design.md` if design changes are needed
- code and tests under `docs/chatgpt/samplecode/hcdm/`
- `docs/chatgpt/validation/hcdm-gate-N-validation.md`
- ledger disposition update
- exact residual risks and explicit owner decisions required
