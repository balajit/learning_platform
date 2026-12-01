"""Source-backed chemistry formula and reaction interpretation.

This module intentionally does not alter generic math reconstruction and never
balances, corrects, or rewrites source chemistry.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from learning_platform.pipeline.document.math_helper import reaction_arrows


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


_PHASE_RE = re.compile(r"\((aq|s|l|g)\)$", re.IGNORECASE)
_CHARGE_RE = re.compile(r"(?:\^([0-9]+)?([+-])|([⁰¹²³⁴⁵⁶⁷⁸⁹]+)?([⁺⁻])|([+-]))$")
_COEFFICIENT_RE = re.compile(r"^([0-9]+)(?=(?:\^?[0-9]+)?[A-Z])")
_MAX_COUNT = 1_000_000
_SUBSCRIPT_TRANSLATION = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
_SUPERSCRIPT_TRANSLATION = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_ELEMENTS = frozenset(
    {
        "H",
        "He",
        "Li",
        "Be",
        "B",
        "C",
        "N",
        "O",
        "F",
        "Ne",
        "Na",
        "Mg",
        "Al",
        "Si",
        "P",
        "S",
        "Cl",
        "Ar",
        "K",
        "Ca",
        "Sc",
        "Ti",
        "V",
        "Cr",
        "Mn",
        "Fe",
        "Co",
        "Ni",
        "Cu",
        "Zn",
        "Ga",
        "Ge",
        "As",
        "Se",
        "Br",
        "Kr",
        "Rb",
        "Sr",
        "Y",
        "Zr",
        "Nb",
        "Mo",
        "Tc",
        "Ru",
        "Rh",
        "Pd",
        "Ag",
        "Cd",
        "In",
        "Sn",
        "Sb",
        "Te",
        "I",
        "Xe",
        "Cs",
        "Ba",
        "La",
        "Ce",
        "Pr",
        "Nd",
        "Pm",
        "Sm",
        "Eu",
        "Gd",
        "Tb",
        "Dy",
        "Ho",
        "Er",
        "Tm",
        "Yb",
        "Lu",
        "Hf",
        "Ta",
        "W",
        "Re",
        "Os",
        "Ir",
        "Pt",
        "Au",
        "Hg",
        "Tl",
        "Pb",
        "Bi",
        "Po",
        "At",
        "Rn",
        "Fr",
        "Ra",
        "Ac",
        "Th",
        "Pa",
        "U",
        "Np",
        "Pu",
        "Am",
        "Cm",
        "Bk",
        "Cf",
        "Es",
        "Fm",
        "Md",
        "No",
        "Lr",
        "Rf",
        "Db",
        "Sg",
        "Bh",
        "Hs",
        "Mt",
        "Ds",
        "Rg",
        "Cn",
        "Nh",
        "Fl",
        "Mc",
        "Lv",
        "Ts",
        "Og",
    }
)


def _parse_count(text: str, index: int) -> tuple[int, int]:
    match = re.match(r"[0-9]+", text[index:])
    if not match:
        return 1, index
    value = int(match.group(0))
    if value <= 0 or value > _MAX_COUNT:
        raise ChemistryParseError("multiplier-out-of-range")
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
                if not result:
                    raise ChemistryParseError("empty-group")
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
                if element not in _ELEMENTS:
                    raise ChemistryParseError(f"unknown-element:{element}")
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
            value = value[: phase_match.start()]
        charge_match = _CHARGE_RE.search(value)
        charge: int | None = None
        if charge_match:
            superscript_magnitude = charge_match.group(3)
            sign_glyph = charge_match.group(4) or charge_match.group(5) or charge_match.group(2)
            sign = "+" if sign_glyph in {"+", "⁺"} else "-"
            magnitude = int(
                charge_match.group(1)
                or (
                    superscript_magnitude.translate(_SUPERSCRIPT_TRANSLATION)
                    if superscript_magnitude
                    else "1"
                )
            )
            value_before_charge = value[: charge_match.start()]
            if charge_match.group(5):
                single_element_charge = re.fullmatch(
                    r"([A-Z][a-z]?)([0-9]+)",
                    value_before_charge,
                )
                if single_element_charge and single_element_charge.group(1) in _ELEMENTS:
                    magnitude = int(single_element_charge.group(2))
                    value_before_charge = single_element_charge.group(1)
            charge = magnitude if sign == "+" else -magnitude
            value = value_before_charge
        elif value.endswith(("+", "-")):
            charge = 1 if value[-1] == "+" else -1
            value = value[:-1]
        else:
            ascii_charge = re.search(r"([A-Z][a-z]?)([0-9]+)([+-])$", value)
            if ascii_charge and ascii_charge.group(1) in _ELEMENTS:
                charge = int(ascii_charge.group(2)) * (1 if ascii_charge.group(3) == "+" else -1)
                value = value[: ascii_charge.start() + len(ascii_charge.group(1))]
        coefficient_match = _COEFFICIENT_RE.match(value)
        coefficient = int(coefficient_match.group(1)) if coefficient_match else 1
        if coefficient <= 0 or coefficient > _MAX_COUNT:
            raise ChemistryParseError("coefficient-out-of-range")
        if coefficient_match:
            value = value[coefficient_match.end() :]
        value = value.translate(_SUBSCRIPT_TRANSLATION)
        hydrates = tuple(re.split(r"[·.]", value))
        if not hydrates or any(not part for part in hydrates):
            raise ChemistryParseError("empty-formula")
        total: Counter[str] = Counter()
        isotope = None
        for part in hydrates:
            isotope_match = re.match(
                r"(?:\^([0-9]+)|([⁰¹²³⁴⁵⁶⁷⁸⁹]+))([A-Z].*)$",
                part,
            )
            if isotope_match:
                isotope = isotope_match.group(1) or isotope_match.group(2).translate(
                    _SUPERSCRIPT_TRANSLATION,
                )
                part = isotope_match.group(3)
            part = part.translate(_SUPERSCRIPT_TRANSLATION)
            hydrate_coefficient_match = _COEFFICIENT_RE.match(part)
            hydrate_coefficient = (
                int(hydrate_coefficient_match.group(1)) if hydrate_coefficient_match else 1
            )
            if hydrate_coefficient_match:
                part = part[hydrate_coefficient_match.end() :]
            if hydrate_coefficient <= 0 or hydrate_coefficient > _MAX_COUNT:
                raise ChemistryParseError("hydrate-coefficient-out-of-range")
            parsed_part = _FormulaParser(part).sequence()
            if not parsed_part:
                raise ChemistryParseError("empty-hydrate-component")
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
            value,
            "",
            (),
            (),
            "unresolved",
            ("ambiguous-cross-source-ownership",),
            source_references,
        )
    arrows = reaction_arrows()
    arrow = next((candidate for candidate in arrows if candidate in value), "")
    if not arrow:
        return ChemistryReaction(
            value,
            "",
            (),
            (),
            "unresolved",
            ("missing-reaction-arrow",),
            source_references,
        )
    if value.count(arrow) != 1 or any(other in value.replace(arrow, "") for other in arrows):
        return ChemistryReaction(
            value,
            arrow,
            (),
            (),
            "unresolved",
            ("multiple-reaction-arrows",),
            source_references,
        )
    left, right = value.split(arrow, 1)
    if (
        not left.strip()
        or not right.strip()
        or re.search(r"(?:^|\+)\s*\+|\+\s*(?:$|\+)", left)
        or re.search(r"(?:^|\+)\s*\+|\+\s*(?:$|\+)", right)
    ):
        return ChemistryReaction(
            value,
            arrow,
            (),
            (),
            "unresolved",
            ("incomplete-reaction-side",),
            source_references,
        )
    annotations = tuple(re.findall(r"\[([^\]]+)\]", right))
    catalysts = tuple(
        item[4:].strip() for item in annotations if item.strip().lower().startswith("cat:")
    )
    conditions = tuple(item for item in annotations if not item.strip().lower().startswith("cat:"))
    right = re.sub(r"\[[^\]]+\]", "", right)
    reactants = tuple(
        ChemistryParticipant(part, parse_formula(part), source_references)
        for part in _split_participants(left)
    )
    products = tuple(
        ChemistryParticipant(part, parse_formula(part), source_references)
        for part in _split_participants(right)
    )
    diagnostics = tuple(
        f"unresolved-participant:{item.source}"
        for item in (*reactants, *products)
        if item.formula.status != "parsed"
    )
    if not reactants or not products:
        diagnostics = (*diagnostics, "incomplete-reaction-side")
    return ChemistryReaction(
        value,
        arrow,
        reactants,
        products,
        "parsed" if not diagnostics else "unresolved",
        diagnostics,
        source_references,
        conditions,
        catalysts,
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
            item
            for item, valid in (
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
