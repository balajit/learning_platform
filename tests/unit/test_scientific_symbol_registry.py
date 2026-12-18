from __future__ import annotations

from learning_platform.pipeline.document.chemistry_profile import parse_formula
from learning_platform.pipeline.document.math_helper import reaction_arrows
from learning_platform.pipeline.scientific_symbol_registry import (
    ELEMENT_SYMBOLS,
    LEGACY_UNIT_SYMBOLS,
    REACTION_ARROW_SYMBOLS,
    SCIENTIFIC_SYMBOL_REGISTRY_VERSION,
    UNIT_REGISTRY_VERSION,
    V1_UNIT_SYMBOLS,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    UNIT_VOCABULARY_VERSION,
    _character_class,
    _lexical_alternatives,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    chemical_element_symbol,
    chemical_symbol_segments,
)


def test_shared_element_registry_is_complete_case_sensitive_and_used_by_both_paths() -> None:
    assert SCIENTIFIC_SYMBOL_REGISTRY_VERSION == "scientific-symbols-1.0"
    assert len(ELEMENT_SYMBOLS) == 118
    assert chemical_element_symbol("Co")
    assert not chemical_element_symbol("CO")
    assert chemical_symbol_segments("NaCl") == ("Na", "Cl")
    assert chemical_symbol_segments("Nacl") is None

    assert parse_formula("Co").elements == (("Co", 1),)
    assert parse_formula("CO").elements == (("C", 1), ("O", 1))


def test_reaction_arrow_registry_is_the_shared_candidate_vocabulary() -> None:
    assert set(reaction_arrows()) == set(REACTION_ARROW_SYMBOLS)
    assert set(REACTION_ARROW_SYMBOLS) == {
        "→", "⇌", "⇄", "⇋", "↔", "⟷", "⟶", "->",
    }



def test_versioned_unit_registry_preserves_legacy_profile_and_adds_celsius_to_v1() -> None:
    assert UNIT_REGISTRY_VERSION == "1.3"
    assert UNIT_VOCABULARY_VERSION == UNIT_REGISTRY_VERSION
    assert len(LEGACY_UNIT_SYMBOLS) == 21
    assert len(V1_UNIT_SYMBOLS) == 45
    assert "°C" in V1_UNIT_SYMBOLS
    assert "°C" not in LEGACY_UNIT_SYMBOLS
    assert _character_class("°") == _character_class("C") == "letter"
    assert any(
        item.kind == "unit_candidate"
        for item in _lexical_alternatives("°C")
    )
