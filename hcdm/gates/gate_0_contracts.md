# Gate 0 — Generic contracts and ownership

**Goal:** prove the generic model is genuinely format-independent.

Required:
- Stable IDs, evidence locators, evidence status, transformations, relationships.
- Recursive containment with cycle/duplicate-ID validation.
- Relationships separate from containment.
- Exactly one terminal disposition for every authoritative source atom.
- No missing, duplicate, or foreign evidence assignment.
- Exclusion requires a named policy; represented requires a canonical target.
- Effective configuration and adapter version recorded.

Exit: unit tests pass; no format-library import in `core/`; schemas reviewed.
