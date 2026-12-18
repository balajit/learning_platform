"""M3 source-backed chemistry formula and reaction profile tests."""

from __future__ import annotations

from learning_platform.pipeline.document.chemistry_profile import (
    parse_formula,
    parse_reaction,
    validate_reaction,
)
from learning_platform.pipeline.document.markers import is_display_math_line
from learning_platform.pipeline.document.math_helper import symbol_registry, tokenize


def test_case_sensitive_elements_and_nested_formula_counts() -> None:
    cobalt = parse_formula("Co")
    carbon_monoxide = parse_formula("CO")
    hydroxide = parse_formula("Ca(OH)2")

    assert cobalt.elements == (("Co", 1),)
    assert carbon_monoxide.elements == (("C", 1), ("O", 1))
    assert hydroxide.elements == (("Ca", 1), ("H", 2), ("O", 2))


def test_formula_preserves_coefficient_charge_phase_isotope_and_hydrate() -> None:
    formula = parse_formula("2^13CuSO4·5H2O(aq)")

    assert formula.status == "parsed"
    assert formula.coefficient == 2
    assert formula.isotope == "13"
    assert formula.phase == "aq"
    assert formula.hydrates == ("^13CuSO4", "5H2O")
    assert formula.elements == (("Cu", 1), ("H", 10), ("O", 9), ("S", 1))


def test_spaced_native_formula_glyphs_preserve_source_and_parse() -> None:
    methane = parse_formula("2 CH 4 (g)")
    oxalate = parse_formula("C 2 O 4 2- (aq)")
    fluoride = parse_formula("2 F − (aq)")
    phosphate = parse_formula("Ca 3 (PO 4 ) 2 (s)")

    assert methane.status == "parsed"
    assert methane.source == "2 CH 4 (g)"
    assert methane.coefficient == 2
    assert methane.elements == (("C", 1), ("H", 4))
    assert methane.phase == "g"

    assert oxalate.status == "parsed"
    assert oxalate.source == "C 2 O 4 2- (aq)"
    assert oxalate.elements == (("C", 2), ("O", 4))
    assert oxalate.charge == -2
    assert oxalate.phase == "aq"

    assert fluoride.status == "parsed"
    assert fluoride.source == "2 F − (aq)"
    assert fluoride.coefficient == 2
    assert fluoride.elements == (("F", 1),)
    assert fluoride.charge == -1
    assert fluoride.phase == "aq"

    assert phosphate.status == "parsed"
    assert phosphate.elements == (("Ca", 3), ("O", 8), ("P", 2))
    assert phosphate.phase == "s"


def test_whitespace_between_element_symbols_is_not_silently_joined() -> None:
    formula = parse_formula("C O")

    assert formula.status == "unresolved"
    assert formula.source == "C O"


def test_spaced_native_reaction_examples_parse_and_validate() -> None:
    examples = (
        "2 CH 4 (g) ⇌ C 2 H 2 (g) + 3 H 2 (g)",
        "CaF 2 (s) ⇌ Ca 2+ (aq) + 2 F - (aq)",
        "N 2 + 3H 2 ⇌ 2NH 3",
        "AgCl(s) ⇌ Ag + (aq) + Cl - (aq)",
        "2 HF(aq) + C 2 O 4 2- (aq) ⇌ 2 F - (aq) + H 2 C 2 O 4 (aq)",
    )
    for source in examples:
        reaction = parse_reaction(source)
        validation = validate_reaction(reaction)
        assert reaction.status == "parsed", (source, reaction.diagnostics)
        assert validation.status == "valid", (source, validation.diagnostics)


def test_reaction_arrows_are_shared_with_math_admission_and_tokenization() -> None:
    reaction = parse_reaction("2H2 + O2 ⇌ 2H2O")
    spans = [{"text": "2H2 + O2 ⇌ 2H2O", "bbox": (0, 0, 100, 10), "size": 10}]

    assert reaction.status == "parsed"
    assert reaction.arrow == "⇌"
    assert len(reaction.reactants) == 2
    assert len(reaction.products) == 1
    assert is_display_math_line(tokenize(spans)) is True
    assert "⇌" in symbol_registry()


def test_reaction_conditions_and_catalysts_remain_source_backed_annotations() -> None:
    reaction = parse_reaction("H2 + O2 ->[heat][cat:Pt] H2O")

    assert reaction.status == "parsed"
    assert reaction.conditions == ("heat",)
    assert reaction.catalysts == ("Pt",)
    assert reaction.source == "H2 + O2 ->[heat][cat:Pt] H2O"


def test_unbalanced_reaction_is_reported_without_auto_balancing() -> None:
    reaction = parse_reaction("H2 + O2 → H2O")
    validation = validate_reaction(reaction)

    assert reaction.source == "H2 + O2 → H2O"
    assert validation.status == "invalid"
    assert validation.atom_balance is False
    assert "atom-imbalance" in validation.diagnostics
    assert reaction.reactants[0].formula.coefficient == 1


def test_ambiguous_or_cross_source_reaction_remains_unresolved() -> None:
    missing_arrow = parse_reaction("H2 + O2")
    malformed = parse_reaction("Na(Cl → NaCl")
    cross_source = parse_reaction("H2 → H2", source_references=("cell/a", "cell/b"))

    assert missing_arrow.status == "unresolved"
    assert "missing-reaction-arrow" in missing_arrow.diagnostics
    assert malformed.status == "unresolved"
    assert any(item.startswith("unresolved-participant:") for item in malformed.diagnostics)
    assert cross_source.status == "unresolved"
    assert "ambiguous-cross-source-ownership" in cross_source.diagnostics


def test_incomplete_reactions_never_validate_as_balanced() -> None:
    for source in ("→", "H2 →", "→ H2", "H2 + → O2", "H2 → + O2", "H2 → O2 → H2O"):
        reaction = parse_reaction(source)
        validation = validate_reaction(reaction)
        assert reaction.status == "unresolved"
        assert validation.status == "indeterminate"


def test_invalid_elements_and_zero_coefficients_are_unresolved() -> None:
    for source in ("Xx2", "Ca(Xx)2", "0H2O", "0H2O·H2O", "1000001H2O"):
        formula = parse_formula(source)
        assert formula.status == "unresolved"


def test_empty_groups_and_hydrate_components_are_rejected() -> None:
    for source in (
        "()",
        "[]",
        "(())",
        "([ ])",
        "2()",
        "H2O·0NaCl",
        "H2O.0NaCl",
        "·H2O",
        "H2O·",
        "H2O··NaCl",
    ):
        formula = parse_formula(source)
        assert formula.status == "unresolved", source
        assert formula.diagnostics


def test_formula_multiplier_bounds_and_valid_neighbors() -> None:
    assert parse_formula("H2O·5H2O").status == "parsed"
    assert parse_formula("H2O·1000000NaCl").status == "parsed"
    for source in ("H2O·1000001NaCl", "H2O·0NaCl", "2()"):
        assert parse_formula(source).status == "unresolved"


def test_empty_reaction_participants_cannot_validate() -> None:
    reaction = parse_reaction("() → ()")
    validation = validate_reaction(reaction)

    assert reaction.status == "unresolved"
    assert validation.status == "indeterminate"
    assert any(item.startswith("unresolved-participant:") for item in reaction.diagnostics)


def test_ascii_and_unicode_ionic_notation_is_deterministic() -> None:
    cases = {
        "Na+": (1, (("Na", 1),)),
        "Fe3+": (3, (("Fe", 1),)),
        "NH4+": (1, (("H", 4), ("N", 1))),
        "SO₄²⁻": (-2, (("O", 4), ("S", 1))),
        "NH₄⁺": (1, (("H", 4), ("N", 1))),
        "Fe³⁺": (3, (("Fe", 1),)),
        "¹³C": (None, (("C", 1),)),
    }
    for source, (charge, elements) in cases.items():
        formula = parse_formula(source)
        assert formula.status == "parsed"
        assert formula.charge == charge
        assert formula.elements == elements
