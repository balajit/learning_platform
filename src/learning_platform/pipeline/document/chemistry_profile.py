"""Source-backed chemistry formula and reaction interpretation.

This module intentionally does not alter generic math reconstruction and never
balances, corrects, or rewrites source chemistry.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass


class ChemistryParseError(ValueError):
    """Raised internally for a formula construct outside the bounded grammar."""


@dataclass(frozen=True, slots=True)
class ChemistryFormula:
    source: str
    status: str
    coefficient: int = 1
    elements: tuple[tuple[str, int], ...] = ()
    charge: int | None = None
    isotope: str | None = None
    phase: str | None = None
    hydrates: tuple[str, ...] = ()
    diagnostics: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "status": self.status,
            "coefficient": self.coefficient,
            "elements": {key: value for key, value in self.elements},
            "charge": self.charge,
            "isotope": self.isotope,
            "phase": self.phase,
            "hydrates": list(self.hydrates),
            "diagnostics": list(self.diagnostics),
        }


@dataclass(frozen=True, slots=True)
class ChemistryParticipant:
    source: str
    formula: ChemistryFormula
    source_references: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "source": self.source,
            "formula": self.formula.to_dict(),
            "source_references": list(self.source_references),
        }


@dataclass(frozen=True, slots=True)
class ChemistryReaction:
    source: str
    arrow: str
    reactants: tuple[ChemistryParticipant, ...]
    products: tuple[ChemistryParticipant, ...]
    status: str = "parsed"
    diagnostics: tuple[str, ...] = ()
    source_references: tuple[str, ...] = ()
    conditions: tuple[str, ...] = ()
    catalysts: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": "1",
            "source": self.source,
            "arrow": self.arrow,
            "reactants": [item.to_dict() for item in self.reactants],
            "products": [item.to_dict() for item in self.products],
            "status": self.status,
            "diagnostics": list(self.diagnostics),
            "source_references": list(self.source_references),
            "conditions": list(self.conditions),
            "catalysts": list(self.catalysts),
        }


@dataclass(frozen=True, slots=True)
class ChemistryValidation:
    schema_version: str = "1"
    status: str = "not_run"
    atom_balance: bool | None = None
    charge_balance: bool | None = None
    diagnostics: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "status": self.status,
            "atom_balance": self.atom_balance,
            "charge_balance": self.charge_balance,
            "diagnostics": list(self.diagnostics),
        }


_ARROWS = ("⇌", "⇄", "⇋", "↔", "⟷", "⟶", "→", "->")
_PHASE_RE = re.compile(r"\((aq|s|l|g)\)$", re.IGNORECASE)
_CHARGE_RE = re.compile(r"(?:\^([0-9]+)?([+-])|([⁺⁻]))$")
_COEFFICIENT_RE = re.compile(r"^([0-9]+)(?=(?:\^?[0-9]+)?[A-Z])")


def _parse_count(text: str, index: int) -> tuple[int, int]:
    match = re.match(r"[0-9]+", text[index:])
    if not match:
        return 1, index
    value = int(match.group(0))
    if value <= 0:
        raise ChemistryParseError("non-positive-multiplier")
    return value, index + len(match.group(0))


class _FormulaParser:
    def __init__(self, source: str) -> None:
        self.source = source
        self.index = 0

    def sequence(self, closing: str | None = None) -> Counter[str]:
        result: Counter[str] = Counter()
        while self.index < len(self.source):
            char = self.source[self.index]
            if closing and char == closing:
                self.index += 1
                return result
            if char in "([":
                self.index += 1
                group = self.sequence(")" if char == "(" else "]")
                multiplier, self.index = _parse_count(self.source, self.index)
                result.update({key: value * multiplier for key, value in group.items()})
                continue
            if char.isupper():
                element = char
                self.index += 1
                if self.index < len(self.source) and self.source[self.index].islower():
                    element += self.source[self.index]
                    self.index += 1
                multiplier, self.index = _parse_count(self.source, self.index)
                result[element] += multiplier
                continue
            raise ChemistryParseError(f"unexpected-glyph:{char}")
        if closing:
            raise ChemistryParseError("unclosed-group")
        return result


def parse_formula(source: str) -> ChemistryFormula:
    """Parse one case-sensitive formula without changing its source text."""
    value = str(source or "").strip()
    original = value
    try:
        phase_match = _PHASE_RE.search(value)
        phase = phase_match.group(1).lower() if phase_match else None
        if phase_match:
            value = value[:phase_match.start()]
        charge_match = _CHARGE_RE.search(value)
        charge: int | None = None
        if charge_match:
            sign = charge_match.group(2) or ("+" if charge_match.group(3) == "⁺" else "-")
            magnitude = int(charge_match.group(1) or 1)
            charge = magnitude if sign == "+" else -magnitude
            value = value[:charge_match.start()]
        coefficient_match = _COEFFICIENT_RE.match(value)
        coefficient = int(coefficient_match.group(1)) if coefficient_match else 1
        if coefficient_match:
            value = value[coefficient_match.end():]
        hydrates = tuple(part for part in re.split(r"[·.]", value) if part)
        if not hydrates:
            raise ChemistryParseError("empty-formula")
        total: Counter[str] = Counter()
        isotope = None
        for part in hydrates:
            hydrate_coefficient_match = _COEFFICIENT_RE.match(part)
            hydrate_coefficient = (
                int(hydrate_coefficient_match.group(1))
                if hydrate_coefficient_match else 1
            )
            if hydrate_coefficient_match:
                part = part[hydrate_coefficient_match.end():]
            isotope_match = re.match(r"(?:\^?([0-9]+))?([A-Z].*)$", part)
            if isotope_match and isotope_match.group(1):
                isotope = isotope_match.group(1)
                part = isotope_match.group(2)
            parsed_part = _FormulaParser(part).sequence()
            total.update({key: value * hydrate_coefficient for key, value in parsed_part.items()})
        return ChemistryFormula(
            source=original,
            status="parsed",
            coefficient=coefficient,
            elements=tuple(sorted(total.items())),
            charge=charge,
            isotope=isotope,
            phase=phase,
            hydrates=hydrates if len(hydrates) > 1 else (),
        )
    except ChemistryParseError as exc:
        return ChemistryFormula(source=original, status="unresolved", diagnostics=(str(exc),))


def _split_participants(side: str) -> tuple[str, ...]:
    return tuple(part.strip() for part in re.split(r"\s+\+\s+", side) if part.strip())


def parse_reaction(
    source: str,
    *,
    source_references: tuple[str, ...] = (),
    explicit_relation_link: bool = False,
) -> ChemistryReaction:
    """Parse an explicitly arrow-separated reaction without balancing it."""
    value = str(source or "").strip()
    if len(set(source_references)) > 1 and not explicit_relation_link:
        return ChemistryReaction(
            value, "", (), (), "unresolved", ("ambiguous-cross-source-ownership",),
            source_references,
        )
    arrow = next((candidate for candidate in _ARROWS if candidate in value), "")
    if not arrow:
        return ChemistryReaction(
            value, "", (), (), "unresolved", ("missing-reaction-arrow",),
            source_references,
        )
    left, right = value.split(arrow, 1)
    annotations = tuple(re.findall(r"\[([^\]]+)\]", right))
    catalysts = tuple(item[4:].strip() for item in annotations
                      if item.strip().lower().startswith("cat:"))
    conditions = tuple(item for item in annotations
                       if not item.strip().lower().startswith("cat:"))
    right = re.sub(r"\[[^\]]+\]", "", right)
    reactants = tuple(ChemistryParticipant(part, parse_formula(part), source_references)
                      for part in _split_participants(left))
    products = tuple(ChemistryParticipant(part, parse_formula(part), source_references)
                     for part in _split_participants(right))
    diagnostics = tuple(
        f"unresolved-participant:{item.source}"
        for item in (*reactants, *products)
        if item.formula.status != "parsed"
    )
    return ChemistryReaction(
        value, arrow, reactants, products,
        "parsed" if not diagnostics else "unresolved",
        diagnostics, source_references, conditions, catalysts,
    )


def validate_reaction(reaction: ChemistryReaction) -> ChemistryValidation:
    """Report atom/charge balance separately; never modify the reaction."""
    if reaction.status != "parsed":
        return ChemistryValidation(status="indeterminate", diagnostics=("unresolved-reaction",))
    left: Counter[str] = Counter()
    right: Counter[str] = Counter()
    left_charge = right_charge = 0
    for participant in reaction.reactants:
        for element, count in participant.formula.elements:
            left[element] += count * participant.formula.coefficient
        left_charge += (participant.formula.charge or 0) * participant.formula.coefficient
    for participant in reaction.products:
        for element, count in participant.formula.elements:
            right[element] += count * participant.formula.coefficient
        right_charge += (participant.formula.charge or 0) * participant.formula.coefficient
    atoms_balanced = left == right
    charge_balanced = left_charge == right_charge
    return ChemistryValidation(
        status="valid" if atoms_balanced and charge_balanced else "invalid",
        atom_balance=atoms_balanced,
        charge_balance=charge_balanced,
        diagnostics=tuple(
            item for item, valid in (
                ("atom-imbalance", atoms_balanced),
                ("charge-imbalance", charge_balanced),
            )
            if not valid
        ),
    )


__all__ = [
    "ChemistryFormula",
    "ChemistryParseError",
    "ChemistryParticipant",
    "ChemistryReaction",
    "ChemistryValidation",
    "parse_formula",
    "parse_reaction",
    "validate_reaction",
]
