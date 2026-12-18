from __future__ import annotations

from learning_platform.pipeline.document.chemistry_profile import parse_formula
from learning_platform.pipeline.document.math_helper import reaction_arrows
from learning_platform.pipeline.scientific_symbol_registry import (
    ELEMENT_SYMBOLS,
    REACTION_ARROW_SYMBOLS,
    SCIENTIFIC_SYMBOL_REGISTRY_VERSION,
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
