# G03 implementation sketch, worked tests, and adversarial closure

This file is subordinate to [01-bounded-geometry-contract.md](01-bounded-geometry-contract.md). It makes the numerical operations executable in the existing `notation_evidence.py` and `notation_relationships.py` modules. Snippets are implementation sketches; no application code was changed or tests executed in this design task.

## 1. Repository-aligned numerical helpers

Keep these private helpers in `notation_relationships.py`; keep the Pydantic evidence record and RAWDICT derivation in `notation_evidence.py`. No NumPy dependency is required for a 2×2 solve.

```python
from __future__ import annotations

import math
import sys
from collections.abc import Sequence

Point = tuple[float, float]
Quad = tuple[Point, Point, Point, Point]  # ul, ur, ll, lr
Interval = tuple[float, float]


def _quad_basis_metrics(quad: Quad) -> tuple[Point, Point, float, float, float] | None:
    """Return u, v, det, condition number after numerical-only validation."""
    if not all(math.isfinite(c) for point in quad for c in point):
        return None
    ul, ur, ll, lr = quad
    u = (ur[0] - ul[0], ur[1] - ul[1])
    v = (ll[0] - ul[0], ll[1] - ul[1])
    det = u[0] * v[1] - v[0] * u[1]
    if not math.isfinite(det) or det == 0.0:
        return None

    # Eigenvalues of A.T @ A, computed without a numerical library.
    trace = u[0] ** 2 + u[1] ** 2 + v[0] ** 2 + v[1] ** 2
    discriminant = max(0.0, trace * trace - 4.0 * det * det)
    lambda_max = (trace + math.sqrt(discriminant)) / 2.0
    if not math.isfinite(lambda_max) or lambda_max <= 0.0:
        return None
    sigma_max = math.sqrt(lambda_max)
    # det(A) = sigma_max * sigma_min; avoids subtractive cancellation.
    sigma_min = abs(det) / sigma_max
    if not math.isfinite(sigma_min) or sigma_min <= 0.0:
        return None
    condition = sigma_max / sigma_min

    eps = sys.float_info.epsilon
    gamma_64 = (64.0 * eps) / (1.0 - 64.0 * eps)
    relative_inverse_error = condition * gamma_64
    if not math.isfinite(relative_inverse_error) or relative_inverse_error >= 1.0:
        return None

    predicted_lr = (ur[0] + ll[0] - ul[0], ur[1] + ll[1] - ul[1])
    residual = math.hypot(lr[0] - predicted_lr[0], lr[1] - predicted_lr[1])
    coordinate_scale = max(
        1.0, *(abs(value) for point in quad for value in point),
        math.hypot(*u), math.hypot(*v),
    )
    residual_bound = gamma_64 * coordinate_scale
    if not math.isfinite(residual) or residual > residual_bound:
        return None
    return u, v, det, condition


def _quad_local_point(point: Point, quad: Quad) -> Point | None:
    """Solve A z = point-ul; no orthogonality assumption."""
    metrics = _quad_basis_metrics(quad)
    if metrics is None:
        return None
    u, v, det, _condition, relative_error = metrics
    dx, dy = point[0] - quad[0][0], point[1] - quad[0][1]
    z0 = (dx * v[1] - v[0] * dy) / det
    z1 = (u[0] * dy - dx * u[1]) / det
    if not (math.isfinite(z0) and math.isfinite(z1)):
        return None
    return z0, z1


def _divide_intervals(numerator: Interval, denominator: Interval) -> Interval | None:
    """Conservative interval quotient; denominator must be strictly positive."""
    dl, du = numerator
    sl, su = denominator
    if not all(math.isfinite(x) for x in (dl, du, sl, su)):
        return None
    if dl > du or sl <= 0.0 or sl > su:
        return None
    quotients = (dl / sl, dl / su, du / sl, du / su)
    return min(quotients), max(quotients)
```

The residual check above is deliberately numerical-only. It does not assert that a provider's recovered quad is the original PDF text matrix. In production, persist the computed determinant, condition number, numeric-error interval and failure reason in `GlyphGeometryEvidence`; do not silently discard invalid raw corners.

### Common row-frame basis

For eligible quads in one exact owner/region/frame cohort, sign-align each `u_i` to `d` and `v_i` to `n`, then take componentwise medians. Glyph widths/heights legitimately vary, so frame-consistency residuals compare *unit-vector directions*, not raw edge lengths. Let `u_hat_i=u_i/||u_i||`, `v_hat_i=v_i/||v_i||`, and corresponding median-basis unit vectors `u_hat,v_hat`. The direction residuals are `abs(cross(u_hat_i,u_hat)` and `abs(cross(v_hat_i,v_hat))`; sign alignment requires positive dot products. A frame is numerically coherent only if each residual is within the combined propagated numerical-error bound for that quad and the median basis. For a solved local point z, retain the conservative coordinate error bound `relative_inverse_error * ||z||₂` as the absolute interval radius; this is a numerical bound only and does not include provider/correspondence error. This intentionally fails closed instead of inventing an empirical angle tolerance. Persist median/MAD as diagnostics; they do not widen the numeric-only acceptance bound.

If that strict condition fails, mark the common quad frame ambiguous and use the permitted direction-only candidate fallback; do not cherry-pick an inlier subset. If a later independently qualified profile defines a geometric dispersion tolerance, that is a versioned empirical policy change, not a hidden constant in this helper.

## 2. Worked test vectors

```python
def test_nonorthogonal_quad_uses_matrix_inverse() -> None:
    quad = ((10.0, 20.0), (18.0, 24.0), (8.0, 26.0), (16.0, 30.0))
    result = _quad_local_point((13.0, 18.0), quad)\n    assert result is not None\n    local, absolute_error_bound = result\n    assert local == (0.25, -0.5)\n    assert 0.0 < absolute_error_bound < 1e-12

    # A dot-product shortcut is observably wrong for this nonorthogonal basis.
    delta = (3.0, -2.0)
    u, v = (8.0, 4.0), (-2.0, 6.0)
    dot_shortcut = (
        (delta[0] * u[0] + delta[1] * u[1]) / (u[0] ** 2 + u[1] ** 2),
        (delta[0] * v[0] + delta[1] * v[1]) / (v[0] ** 2 + v[1] ** 2),
    )
    assert dot_shortcut == (0.2, -0.45)
    assert dot_shortcut != (0.25, -0.5)


def test_interval_division_uses_all_four_endpoints() -> None:
    result = _divide_intervals((-3.2, -2.8), (5.5, 6.5))
    assert result is not None
    assert math.isclose(result[0], -0.5818181818181818)
    assert math.isclose(result[1], -0.4307692307692308)


def test_zero_or_unknown_scale_is_unavailable() -> None:
    assert _divide_intervals((-1.0, 1.0), (0.0, 2.0)) is None
```

The 45° AABB counterexample is a regression fixture: create a (10\times4) rectangle rotated 45°. Its exact quad normal extent is 4; projecting the four corners of its approximately (9.90\times9.90) AABB gives approximately 14. Direction-only fallback must contain the exact interval and be labelled conservative; it must not report 4 as if it were measured exactly.

For row clique tests, compare the production sweep to a brute-force small-input oracle that enumerates all maximal cliques of positive interval overlap. For intervals `(0,10),(8,18),(16,26)`, expected memberships are `{a,b}` and `{b,c}`; `{a,b,c}` is not a clique. Add exact-touch `(0,10),(10,20)` as a negative case. This oracle is test-only; production must use the bounded sweep.

## 3. Adversarial findings and corrections

### A. A nearest-neighbor edge is not a semantic candidate boundary

**Finding:** the existing nearest-projection and nearest-diagonal searches stop after the first eligible neighbor. If the nearest glyph is unrelated, a farther valid script base or operand can be omitted.

**Correction:** retain those functions for adjacency evidence only. The resolver must enumerate all compatible same-owner parse roots/lexical suffixes under its existing family budgets. For every resolver-emitted pair, it may call a pure pair-measurement helper directly against the immutable `PageSpatialMap`; a neutral graph edge is useful provenance, not a prerequisite for preserving that semantic alternative. This respects the graph-before-tokenization dependency and avoids graph mutation.

### B. A page-wide all-pairs graph is not an acceptable fix

**Finding:** `n(n-1)/2` comparisons exhaust the existing one-million comparison budget at 1,415 observations. Dense pages fail closed before semantic work.

**Correction:** use the bounded interval sweep for the declared neutral pair universe; charge comparison and edge budgets before work/allocation. Family-level resolver enumeration is separately bounded by the existing 256-per-script, 100,000-per-page base-candidate and joint-structure budgets. On any limit, retain an explicit incomplete/frontier outcome or fail closed according to the owning existing stage contract; never silently return a complete-looking truncated graph.

### C. Row-frame basis and script-base basis are not interchangeable

**Finding:** using the largest-font glyph as the row-frame reference makes row orientation/scale depend on a typography heuristic and can fail with mixed glyph sizes or contaminated large operators.

**Correction:** row frame uses all eligible ordinary-text quads in one exact owner/region scope and robust componentwise basis medians; script pair frame uses the exact base glyph or grammar-selected unique anchor. The largest exact-font-size cohort identifies the descriptive ordinary-text scale population only. It is not a basis selector or semantic role selector.

### D. Do not conflate the five uncertainty sources

**Finding:** the current producer sets uncertainty unavailable. Treating the affine inverse's floating-point error as a provider bbox bound would manufacture confidence.

**Correction:** retain separate numeric, provider, correspondence, baseline and empirical-coverage fields. The numeric inverse bound is deterministic; provider/correspondence/baseline remain unavailable until separately evidenced. Therefore a point estimate may exist while its bounded measurement interval does not.

### E. The fallback precedence must be explicit

**Finding:** early §5.2 text permits fallback to another cohort; later §5.7 and §5.5.3 require exact owner-line cohorts and forbid page-wide/other-line pooling.

**Correction:** later reconciliation governs. No page or other-line fallback. Unknown raw font names map to default policy but remain separate cohort keys. Missing font size or nonpositive projected extent means normalized scale unavailable.

### F. Do not overstate affine capability

**Finding:** a recovered quad is not a captured PDF CTM. Shear, anisotropic scale, nested Form XObject transforms, derotation and reflection cannot be assumed preserved.

**Correction:** report transform-class test outcomes. Translation/rotation/uniform scale are mandatory. Shear/anisotropic support is conditional on provider-quad preservation and passing tests. Reflection and unproven classes abstain. If the product requirement is *full original text-matrix/CTM invariance*, the current v6-only scope cannot satisfy it; that requires an owner-approved capture-scope reopening and is outside this G03 increment.

### G. Resolve vertical-writing ambiguity without guessing

**Finding:** the source text allows vertical writing in the row-frame design but the G03 fallback clause excludes unsupported vertical writing.

**Correction:** quad-backed `wmode=1` is a supported target only with explicit vertical-writing fixtures and a numerically usable common basis. Direction-only `wmode=1` remains unavailable until those fixtures pass. No horizontal fallback is silently applied to vertical text.

## 4. Test ownership and acceptance matrix

| Contract | Existing test module | Required assertion |
|---|---|---|
| RAWDICT quad binding, runtime guard, budget frontier, evidence digest | `test_notation_evidence.py` | exact source locator and no P1/P2 identity change |
| Quad basis, nonorthogonal solve, condition/error, direction fallback | `test_notation_relationships.py` | known-coordinate inverse and explicit abstentions |
| Common basis, row interval sweep, writing modes, owner/region isolation | `test_notation_relationships.py` | brute-force oracle equivalence on small fixtures |
| Generic pair sweep and nearest-neighbor counterexample | `test_notation_relationships.py` | bounded deterministic output; farther semantic alternative survives |
| Script scale and M1-B non-promotion | `test_notation_relationships.py` plus existing resolver tests | scale cohorts isolated; geometry-only attachment unresolved |

Required metamorphic fixtures: translation, rotation, uniform scale; common shear/anisotropic transform only when recovered quads demonstrably preserve it; reflection must abstain. Shuffle observation input order and require identical frame IDs, memberships, graph IDs and evidence digests.

## 5. Acceptance decision

G03 is design-complete **only for the bounded contract** in the parent file: derive v6-backed quads, produce numerically bounded local measurements where possible, retain conservative direction-only candidates, generalize row hypotheses, measure owner-scoped neutral pairs under explicit budgets, and abstain where evidence is insufficient.

Not part of closure: application implementation, runtime fixture qualification, provider error-model qualification, arbitrary original-CTM invariance, reflection support, M1-B script attachment qualification, or semantic threshold promotion. Those remain explicit implementation/qualification gates. No application source or immutable generated baseline is changed by these design commits.


### H. Correct the runtime and budget references against the actual source

**Finding:** the first draft referred to a nonexistent `pymupdf_runtime()` helper and `archive.runtime` property, and assumed an existing vertical-slice adapter. The reviewed source exposes runtime as `archive.manifest.runtime`; the capture worker reads `pymupdf.VersionBind` (falling back to `__version__`) and `pymupdf.VersionFitz`. `build_page_spatial_map(archive, source_index, page_number)` currently has no quad budget parameter. `build_notation_candidate_set` already defaults `max_tokens=50_000`.

**Correction:** use the exact runtime attributes and `archive.manifest.runtime` comparison in §3.2. Define one shared 50,000 token/derivation constant in `notation_evidence.py`, import it into `notation_candidates.py`, add a required keyword-only `max_glyph_quad_derivations` parameter to `build_page_spatial_map`, and pass the same constant at the real orchestration call sites. This is a required source-aligned correction, not an optional naming preference.


### I. The graph stage cannot label “ordinary text”

**Finding:** the first frame description required “ordinary-text” quads, but `build_notation_relationship_graph` runs before candidate tokenization and grammar resolution. No semantic ordinary/script classification exists at that stage. Using the largest-font cohort as a proxy would reintroduce the exact baseline contamination problem and make frame orientation depend on typography.

**Correction:** construct the row basis from all valid text-character quads in the exact owner/region/coordinate/writing-mode scope. Sign-aligned edge directions establish orientation; componentwise-median edge lengths establish only a coordinate gauge. Positive rescaling of the normal coordinate cannot change interval-overlap membership. Font-size cohorts remain confined to descriptive local-scale statistics. If the mixed population yields direction residuals outside numerical bounds or competing modes, mark the frame ambiguous; do not filter characters by an unproven semantic role. The parent contract now records the exact frame-origin and frame-ID digest inputs.


### J. The current PageSpatialMap has no ID/digest contract

**Finding:** the reviewed `PageSpatialMap` model contains archive/index/page identity and observations, but no `spatial_map_id`, digest field or digest method. Saying “include quads in the PageSpatialMap digest” assumes a contract that does not exist in the pinned code.

**Correction:** add a pure `page_spatial_map_id(spatial_map)` helper in `notation_evidence.py`. Hash canonical JSON of the complete JSON-mode model dump plus an explicit `GLYPH_GEOMETRY_DERIVATION_VERSION`. The model dump naturally binds runtime versions, all per-character statuses/quads and the budget frontier. Use this computed digest for downstream `spatial_map_id` binding; do not add a duplicate evidence model or alter P2 identity. The parent contract now specifies this exact addition.


## 6. Bounded interval-sweep reference implementation

The production implementation reuses the existing active-set/heap structure in `_row_hypotheses_for_group`; it changes the interval axis from page-y to writing-frame normal. This small pure helper makes the maximal-clique rule explicit and is also suitable as a test oracle for deterministic fixtures:

```python
import heapq
from collections.abc import Sequence


def _maximal_positive_overlap_cliques(
    intervals: Sequence[tuple[str, float, float]],
) -> tuple[tuple[str, ...], ...]:
    ordered = sorted(intervals, key=lambda item: (item[1], item[2], item[0]))
    active: dict[str, tuple[float, float]] = {}
    end_heap: list[tuple[float, str]] = []
    result: list[tuple[str, ...]] = []
    index = 0
    while index < len(ordered):
        start = ordered[index][1]
        while end_heap and end_heap[0][0] <= start:
            _end, observation_id = heapq.heappop(end_heap)
            active.pop(observation_id, None)
        while index < len(ordered) and ordered[index][1] == start:
            observation_id, lower, upper = ordered[index]
            if upper > lower:
                active[observation_id] = (lower, upper)
                heapq.heappush(end_heap, (upper, observation_id))
            index += 1
        next_start = ordered[index][1] if index < len(ordered) else None
        if end_heap and (next_start is None or next_start >= end_heap[0][0]):
            if len(active) >= 2:
                result.append(tuple(sorted(active)))
    return tuple(result)


def _interval_gap_overlap(first: tuple[float, float], second: tuple[float, float]) -> tuple[float, float]:
    overlap = min(first[1], second[1]) - max(first[0], second[0])
    return max(0.0, overlap), max(0.0, -overlap)

def _bounded_cross_line_pairs(
    items: Sequence[tuple[str, str, float, float]],
    *,
    comparison_budget: int,
):
    """Yield each cross-line along-overlap pair once; caller emits both directions."""
    ordered = sorted(items, key=lambda item: (item[2], item[3], item[0]))
    active: list[tuple[str, str, float, float]] = []
    comparisons = 0
    for current in ordered:
        observation_id, line_id, along_min, along_max = current
        active = [item for item in active if item[3] >= along_min]
        for other in active:
            if other[1] == line_id:
                continue
            comparisons += 1
            if comparisons > comparison_budget:
                raise ValueError("geometry comparison limit exceeded; no complete pair set")
            yield other[0], observation_id
        active.append(current)
```

The first helper is the row-clique sweep, not a page-y-specific algorithm. The second helper enumerates every cross-line pair whose along intervals overlap/contact in the declared frame; it is bounded by the existing comparison budget. The caller adds the exact owner/region/frame key before invoking it and emits both directed `owner_scoped_geometry_pair` records with distinct ordered IDs. Existing cross-line projection and adjacency records remain unchanged. Same-line nonadjacent semantic pairs are measured on demand by the resolver when its exhaustive family enumeration emits them; they are not inferred from a nearest-neighbor edge.

The production pair sweep is not an all-pairs page scan: its work is proportional to the active overlap set, and dense pathological pages fail closed at the explicit budget. It does not claim arbitrary distant-pair completeness. Semantic completeness is carried by the resolver's family-specific candidate enumeration and its own frontier/budget reports.

Add direct assertions:

```python
def test_row_sweep_preserves_competing_cliques() -> None:
    assert _maximal_positive_overlap_cliques((
        ("a", 0.0, 10.0), ("b", 8.0, 18.0), ("c", 16.0, 26.0),
    )) == (("a", "b"), ("b", "c"))


def test_cross_line_sweep_does_not_stop_at_first_neighbor() -> None:
    pairs = tuple(_bounded_cross_line_pairs((
        ("base", "line-1", 0.0, 10.0),
        ("near", "line-2", 1.0, 4.0),
        ("far", "line-2", 8.0, 12.0),
    ), comparison_budget=10))
    assert pairs == (("base", "near"), ("base", "far"))
```


## 7. Spatial-map identity helper

The map ID is a computed identity, not a new field or model. Add this helper beside `build_page_spatial_map`:

```python
def page_spatial_map_id(spatial_map: PageSpatialMap) -> str:
    payload = {
        "producer": "page_spatial_map",
        "glyph_geometry_derivation_version": GLYPH_GEOMETRY_DERIVATION_VERSION,
        "page_spatial_map": spatial_map.model_dump(mode="json"),
    }
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
```

Test that changing one character's quad/status/frontier changes the map ID, identical archive/runtime/input yields the same ID, and the sealed archive and source-index digests remain unchanged. The derivation-version constant is part of the payload so algorithm changes cannot silently reuse an earlier map identity.


### K. Largest-font scale can be contaminated by a large operator

**Finding:** the exact owner-line maximum-font cohort is the approved descriptive scale population, but it can contain only a large operator or one correlated glyph run. The graph stage has no semantic operator classification and must not infer one from size/shape.

**Correction:** retain the specified maximum-font cohort and its source IDs; do not invent an operator filter or fallback to another line/page. A singleton/one-run cohort has unavailable dispersion/effective independent sample support. Its median may be retained as descriptive evidence, but no normalized value from a potentially contaminated cohort can qualify a threshold or affect script attachment. The parent contract and acceptance cases now make this fail-closed behavior explicit.


### L. Per-character statuses alone do not identify the derivation frontier

**Finding:** marking later characters `not_attempted_budget` is not enough to reconstruct why/where the map stopped, distinguish a complete empty facet from a runtime mismatch, or bind the exact configured cap into the page-map identity. The current `PageSpatialMap` has no derived-geometry coverage fields.

**Correction:** add the bounded coverage fields directly to `PageSpatialMap`: facet status, attempted count, configured limit, first unattempted source locator, frontier digest, bounded reason and explicit archive/current runtime versions. Enforce status invariants in its existing Pydantic validator. The digest helper includes these fields. This preserves one evidence model and leaves P1/P2 facet coverage untouched. The parent contract now defines the exact states and invariants.
