# HCDM Gate Implementation Contract for Luna

## Role
Act as principal engineer implementing an isolated HCDM scaffold. Be conservative, adversarial, and evidence-driven. Do not change production behavior without explicit owner approval.

## Global rules
- Generic canonical model and generic pipeline; format-specific adapters.
- Re-read current HEAD, source code, tests, and relevant docs before every gate.
- Keep prototype code under `docs/chatgpt/samplecode` until approved migration.
- Do not duplicate PDF capture, table ownership, source references, or certification.
- No legacy fallback branches unless the owner explicitly authorizes them.
- Never infer row roles from occupancy, row index, page position, or appearance alone.
- `pre_row` is not a generic two-tier-header rule.
- Native PDF processing is OCR-free; OCR is separately gated.
- Distinguish unsupported, unavailable, absent, failed, empty, and unresolved.
- Never convert unresolved source atoms into ordinary flow.
- No commit/push unless explicitly authorized by the owner.

## Required workflow per gate
1. Pin current HEAD and working-tree state.
2. Read design, source ownership, review findings, and validation evidence.
3. Produce exact file-level plan and invariants.
4. Implement only the authorized gate.
5. Add positive, negative, mutation, ambiguity, and failure tests.
6. Run focused then broader required tests.
7. Record commands, environment, counts, failures, artifact hashes, and residual risks.
8. Update `docs/chatgpt/ideas/ledger.md` and `docs/learning_platform_Arch_Eng_Recommendations.md`.
9. Write a gate validation report with VERIFIED / VERIFIED WITH EXCEPTION / BLOCKED / NOT RUN.
10. Stop if exit criteria fail; request owner decision before the next gate.

## Initial assignment: Gate 0 review only
Adversarially review this scaffold for type holes, identity collisions, nondeterminism, serialization, tree-sharing/cycles, mutability leaks, adapter contract ambiguity, and certification semantics. Produce a bounded Gate 0 implementation plan. Do not start Gate 1 until Gate 0 is accepted.

## Required outputs
- `docs/chatgpt/reviews/hcdm-gate-N-review.md`
- `docs/chatgpt/designs/hcdm-gate-N-design.md` when design changes are needed
- code/tests under `docs/chatgpt/samplecode/hcdm/`
- `docs/chatgpt/validation/hcdm-gate-N-validation.md`
- ledger disposition and recommendation updates
- exact residual risks and owner decisions
