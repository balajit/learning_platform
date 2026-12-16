# M1-A Primary Source-Atom Adjudication

**Status:** Primary source-atom dispositions are adjudicated for all seven pinned fixtures. The original diagnostic and capture archives remain unchanged.

## Scope and artifact model

M1-A establishes one primary disposition for every inventoried source atom: assignment to one declared outcome, `ambiguous`, or `excluded`. The compact mapping CSV is the repository artifact. It is a run-length overlay on a SHA-256-pinned diagnostic and uses zero-based inclusive atom-index ranges within each fixture's `source_atom_accounting.atoms` array. This avoids copying the diagnostic's large P2 identity and provenance payload into Git.

The validator deterministically expands the overlay into the full atom-level CSV. The expanded CSV preserves `observation_id`, kind, P2 identity key, source address, evidence location, nested path, coordinate space, bounds, captured text, disposition, outcome, and reason. The original diagnostic remains the source of those identity and evidence fields.

This work does **not** claim cell-level topology, row-span reconstruction, equation transcription, chemistry-notation transcription, full periodic-element inventory, or semantic interpretation. Those remain separate downstream qualifications.

## Evidence baseline

- Source ledger: version 2.0.
- Diagnostic: `source-atom-ledger.diagnostic.json.gz`.
- Capture archive: `archives.zip`, containing capture-1 and capture-2 for every fixture.
- Source PDFs: seven pinned `archives/admitted/.../*.source` entries.
- Captured coordinate frame: `mupdf-top-left-y-down-unrotated` where present.
- Repository base: `feat/dev_canonical_model_impl_p4` at `48cd657cd5ecd50aa61e28be2667e3cad7207e0f`.

The compact map summary pins both compressed and uncompressed diagnostic SHA-256 values. A different diagnostic cannot silently change atom positions or ownership.

## Global accounting

| Primary disposition | Atoms | Meaning |
|---|---:|---|
| `assigned_to_outcome` | 22,631 | Assigned to one declared fixture outcome |
| `ambiguous` | 97 | Retained without a primary owner because the evidence does not support a unique owner |
| `excluded` | 600 | Retained in accounting but outside the declared content-owner outcomes |
| `unresolved` | 0 | No atom left without a disposition |
| **Total** | **23,328** | **23,328 unique observation IDs** |

`ambiguous` is not an error and `excluded` is not deletion. Both retain their source identity and exact evidence locator through the pinned diagnostic. Neither carries a primary `outcome_id`.

## Fixture adjudication

| Fixture | Total | Assigned | Ambiguous | Excluded | Primary outcomes |
|---|---:|---:|---:|---:|---|
| `e_equations.pdf` | 1,956 | 1,939 | 16 | 1 | `page_text` 1,656; `equation_content` 124; `figure_content` 159 |
| `chem_p12.pdf` | 9,011 | 9,005 | 0 | 6 | `reviewed_regions` 8,991; `region_3_image` 14 |
| `t_quantities.pdf` | 2,329 | 2,115 | 0 | 214 | `table_c` 2,115 |
| `bigler_p314.pdf` | 1,898 | 1,890 | 0 | 8 | `instructional_content` 1,883; `graphic_content` 7 |
| `t_periodic.pdf` | 2,569 | 2,371 | 81 | 117 | `main_periodic_grid` 1,853; `lanthanide_series` 276; `actinide_series` 242 |
| `a2_p09.pdf` | 2,444 | 2,309 | 0 | 135 | `table_m` 804; `table_n` 333; `table_o` 471; `table_p` 701 |
| `a2_p19.pdf` | 3,121 | 3,002 | 0 | 119 | `table_jj` 1,903; `table_kk` 365; `table_ll` 734 |

### Important fixture-specific decisions

- **`e_equations.pdf`:** Three frame components of the Big Ideas / Details panel remain ambiguous. The panel is not promoted to a table. Thirteen image-resource records are also ambiguous because the same low-level image asset is reused by occurrences in both page-title and equation content. The individual occurrences retain their own page-based owners. `image_occurrence:14` belongs to `equation_content`; its captured bounds place it in the displayed acceleration derivation, not the header.
- **`chem_p12.pdf`:** Seven Figure 1-13 image occurrences and seven corresponding resource records are assigned to `region_3_image`. The self-check address image remains page content. The full-width bottom navigation/footer image and its two resource records are excluded as page furniture; three unreferenced resources are also excluded. No image contents are used to infer chemistry notation.
- **`t_quantities.pdf`:** All primary table-content atoms are assigned to `table_c`. The five logical columns and shared-unit/merged-cell relationships remain a separate topology task.
- **`bigler_p314.pdf`:** Instructional content and reviewed graphic evidence have separate primary owners. `negative_table_control` is a negative table expectation, not an atom owner; no atom is assigned to it.
- **`t_periodic.pdf`:** Thirty-one captured atomic-number characters `89` through `102` at the detached actinide-series edge are assigned to `actinide_series`. Eighty-one separator drawing components spanning detached series remain ambiguous rather than crossing owner boundaries. Main grid, lanthanide, and actinide primary atom sets and aggregate bounds are disjoint.
- **`a2_p09.pdf`:** Tables M, N, O, and P have separate primary owners. Table N remains the reviewed 14×3 topology; Table O remains four logical columns. No atom crosses N/O ownership.
- **`a2_p19.pdf`:** Tables JJ, KK, and LL have separate primary owners. No atom crosses the three table boundaries.

## Validation and expansion

Run the standalone validator with the compact map, summary, diagnostic, and original archive:

```bash
python scripts/validate_m1a_source_atom_adjudication.py \
  --mapping docs/chatgpt/testdata/p4_m1a_source_atom_adjudication_compact.csv \
  --summary docs/chatgpt/testdata/p4_m1a_source_atom_adjudication_summary.json \
  --diagnostic artifacts/m1a-qualification-run/source-atom-ledger.diagnostic.json \
  --archives /path/to/archives.zip \
  --output-csv /tmp/p4_m1a_source_atom_adjudication.csv
```

The validator checks:

1. The compact map's pinned diagnostic SHA-256 and fixture order.
2. Contiguous, complete run coverage of every atom in every fixture.
3. One unique observation ID and exactly one disposition per source atom.
4. Declared outcome IDs; ambiguous and excluded atoms have no primary owner.
5. Exact preservation of all diagnostic identity and provenance fields in the expanded CSV.
6. All 23,328 nested atom locators resolve in both captures and return equal values.
7. Seven source-PDF hashes and 14 capture-evidence hashes match the diagnostic and archive.
8. Image-resource ownership agrees with all exact-hash image occurrences; shared resources are not forced into one owner.
9. N/O, JJ/KK/LL, and main-grid/lanthanide/actinide owner envelopes do not overlap in positive area.
10. The worksheet-panel, shared-image-resource, periodic-boundary, and actinide edge-atom decisions remain intact.
11. The expanded CSV SHA-256 and size match the summary.

The validator was executed against the attached diagnostic and archive. It reported **passed**: 23,328 exact locator checks, 14 capture hash checks, and seven source hash checks. This is artifact validation, not a pytest or CI run.

## Remaining downstream qualifications

- `e_equations.pdf`: equation transcription/count and equation-fragment reconstruction.
- `chem_p12.pdf`: chemistry-notation transcription from supported captured observations.
- `t_quantities.pdf`: five-column Table C cell topology, row spans, shared-unit relationships, and empty slots.
- `bigler_p314.pdf`: negative-table-control regression coverage.
- `t_periodic.pdf`: full element inventory, component-local orientation/topology, and table/chart/figure family.
- `a2_p09.pdf`: Table O exact row grouping and vector-symbol-to-cell membership.
- `a2_p19.pdf`: exact cell topology and atom-to-cell membership for JJ, KK, and LL.

M1-A primary ownership is not a claim that downstream table, equation, chemistry, or chart semantics are complete. Those boundaries remain explicit so later phases can consume the source atoms without silently redefining primary ownership.
