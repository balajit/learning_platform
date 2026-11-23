"""Unit pins for the audit screens (harness Layer 6).

- syms(): the separator/operator multiset. tok/char screens keep
  [a-z0-9] only, so separator loss with space kept (``m/s`` → ``m s``)
  is invisible to them; syms keeps the separators and drops the
  words. Same fold both sides; Greek/vectors/PUA sit outside the
  keep-set on purpose (ignored both sides, never false-positive).
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent
                    / "pdfs" / "scripts"))

from audit_text import syms


def test_slash_loss_visible():
    assert syms("m/s") == Counter({"/": 1})
    assert syms("m s") == Counter()
    assert syms("m/s") != syms("m s")


def test_fused_form_matches_spaced():
    assert syms("ms") == Counter()


def test_frac_folds_to_slash():
    assert syms("\\frac{m}{s}") == syms("m/s")


def test_operator_commands_fold_to_print():
    assert syms("\\times") == syms("×")
    assert syms("\\cdot") == syms("·")
    assert syms("5.79 \\times 10^{10}") == syms("5.79 × 10^{10}")


def test_sqrt_folds():
    assert syms("\\sqrt{x}") == syms("√x")


def test_superscript_forms_match():
    assert syms("s^{-1}") == syms("s⁻¹") == Counter({"−": 1})


def test_greek_ignored_both_sides():
    assert syms("\\theta") == syms("θ") == Counter()


def test_vec_ignored_both_sides():
    assert syms("\\vec{v}") == Counter()


def test_digits_and_words_dropped():
    assert syms("pressure P pascal") == Counter()
