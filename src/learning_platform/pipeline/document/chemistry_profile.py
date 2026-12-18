"""Source-backed chemistry formula and reaction interpretation.

This module intentionally does not alter generic math reconstruction and never
balances, corrects, or rewrites source chemistry.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from learning_platform.pipeline.document.math_helper import reaction_arrows
from learning_platform.pipeline.scientific_symbol_registry import ELEMENT_SYMBOLS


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
_ELEMENTS = ELEMENT_SYMBOLS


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
        # Native PDF text can insert spaces between glyph runs in one formula.
        # Normalize only for parsing; retain the exact original in the result.
        value = re.sub(r"\s+", " ", value).replace("−", "-").strip()
        phase_match = _PHASE_RE.search(value)
        phase = phase_match.group(1).lower() if phase_match else None
        if phase_match:
            value = value[: phase_match.start()].strip()

        # A separated magnitude/sign (e.g. "C 2 O 4 2-") is a charge suffix,
        # not a final atom-count multiplier.
        spaced_charge = re.search(r"\s+([0-9]+)\s*([+-])$", value)
        if spaced_charge:
            charge = int(spaced_charge.group(1)) * (
                1 if spaced_charge.group(2) == "+" else -1
            )
            value = value[: spaced_charge.start()].strip()
        else:
            charge = None

        charge_match = _CHARGE_RE.search(value) if charge is None else None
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
                charge = int(ascii_charge.group(2)) * (
                    1 if ascii_charge.group(3) == "+" else -1
                )
                value = value[: ascii_charge.start() + len(ascii_charge.group(1))]

        # Join only formula-internal glyph boundaries. Whitespace around
        # participants is handled by parse_reaction before this function.
        value = value.strip()
        value = re.sub(r"^([0-9]+)\s+(?=[A-Z])", r"\1", value)
        value = re.sub(r"(?<=[A-Za-z)\]])\s+(?=[0-9])", "", value)
        value = re.sub(r"(?<=[0-9])\s+(?=[A-Z])", "", value)
        value = re.sub(r"\s*([()\[\]])\s*", r"\1", value)
        value = re.sub(r"\s*([·.])\s*", r"\1", value)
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
            total.update({key: count * hydrate_coefficient for key, count in parsed_part.items()})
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


def formula_semantic_evidence(formula: ChemistryFormula) -> tuple[str, ...]:
    """Return lexical evidence that distinguishes a formula from an identifier.

    The bounded formula grammar can parse strings such as CO or H2 that are
    also plausible identifiers. Parsing alone is therefore not a domain
    classification. Stronger notation (charge, phase, isotope, a multi-letter
    element symbol in a multi-element formula, or a subscripted multi-element
    formula) is required before assigning chemistry semantics.
    """
    if formula.status != "parsed":
        return ()
    evidence: list[str] = []
    if formula.charge is not None:
        evidence.append("ionic-charge")
    if formula.phase is not None:
        evidence.append("phase-annotation")
    if formula.isotope is not None:
        evidence.append("isotope-notation")
    if len(formula.elements) > 1:
        if any(len(element) > 1 for element, _count in formula.elements):
            evidence.append("multi-character-element-symbol")
        if any(count > 1 for _element, count in formula.elements):
            evidence.append("multi-element-subscript-pattern")
    if len(formula.hydrates) > 1:
        evidence.append("hydrate-components")
    return tuple(evidence)


def reaction_semantic_evidence(reaction: ChemistryReaction) -> tuple[str, ...]:
    """Require chemical participant evidence as well as a reaction arrow.

    Arrows are also used in mappings, implications, and other mathematical
    notation. A bare arrow plus formula-grammar-compatible identifiers is not
    enough to classify an expression as a chemical reaction.
    """
    participant_evidence: list[str] = []
    for side, participants in (
        ("reactant", reaction.reactants),
        ("product", reaction.products),
    ):
        for index, participant in enumerate(participants):
            participant_evidence.extend(
                f"{side}-{index}:{item}"
                for item in formula_semantic_evidence(participant.formula)
            )
    if not reaction.arrow or not participant_evidence:
        return ()
    return ("reaction-arrow", *participant_evidence)


def _split_participants(side: str) -> tuple[str, ...]:
    # A spaced plus followed by a phase is an ion charge (for example,
    # "Ag + (aq)"), not a participant separator.
    return tuple(
        part.strip()
        for part in re.split(r"\s+\+\s+(?!\((?:aq|s|l|g)\))", side, flags=re.IGNORECASE)
        if part.strip()
    )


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
    "formula_semantic_evidence",
    "parse_formula",
    "parse_reaction",
    "reaction_semantic_evidence",
    "validate_reaction",
]
