"""Typed, source-addressed notation candidates over immutable V1 evidence.

Lexical alternatives preserve uncertainty; bounded SD-05 grammar productions
recognize mathematical expression patterns from those source-addressed tokens.
"""
from __future__ import annotations

import hashlib
import json
import unicodedata
from collections import defaultdict
from collections.abc import Mapping
from typing import Literal, cast

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    field_validator,
    model_validator,
)

from learning_platform.pipeline.scientific_symbol_registry import (
    UNIT_REGISTRY_VERSION,
    V1_UNIT_SYMBOLS,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    PageSpatialMap,
    SpatialObservation,
)
from learning_platform.pipeline.v1.specialists.notation_grammar import (
    CONVENTION_PROFILE_VERSION,
    GRAMMAR_VERSION,
    PARSER_VERSION,
    GrammarResult,
    chemical_element_symbol,
    chemical_symbol_segments,
    packed_parse_node_dict,
    parse_alternative_dict,
    parse_notation_tokens,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationOwnerReference,
    NotationRelationshipGraph,
    notation_owner_key,
)

CANDIDATE_PRODUCER = "notation_candidates"
CANDIDATE_RULE_VERSION = "1.15"
TOKEN_RULE_VERSION = "1.7"

LexicalKind = Literal[
    "identifier_candidate",
    "prose_candidate",
    "single_symbol_candidate",
    "unit_candidate",
    "number_candidate",
    "operator_candidate",
    "delimiter_candidate",
    "punctuation_candidate",
    "whitespace",
    "script_character_candidate",
    "function_name_candidate",
    "chemical_element_candidate",
    "chemical_symbol_sequence_candidate",
    "ellipsis_candidate",
    "differential_candidate",
    "unknown",
]

_OPERATOR_CHARS = frozenset("=+-−×÷*/·^_<>≤≥≈≠∝→↔⇌∑∫√∏∂∇!:")
_DELIMITER_CHARS = frozenset("()[]{}")
UNIT_VOCABULARY_VERSION = UNIT_REGISTRY_VERSION
# Deliberately bounded V1 lexical vocabulary. This is not a complete SI
# registry; new unit conventions require an explicit versioned extension.
_V1_DIFFERENTIAL_TOKENS = frozenset({
    "dx", "dy", "dz", "dt", "du", "dv", "dw", "dr", "ds",
    "dθ", "dτ", "dρ", "dℓ", "dA", "dV", "dS", "dT", "dP", "dQ",
})

_V1_UNIT_SYMBOLS = V1_UNIT_SYMBOLS


class NotationLexicalAlternative(BaseModel):
    """One non-exclusive lexical interpretation of an exact source token."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: LexicalKind
    rule_id: str = Field(min_length=1)
    rule_version: str = TOKEN_RULE_VERSION


class NotationToken(BaseModel):
    """An exact token boundary over one or more existing source observations."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    token_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    source_address_ids: tuple[str, ...] = Field(min_length=1)
    source_observation_ids: tuple[str, ...] = Field(min_length=1)
    source_order_start: tuple[int, ...] = Field(min_length=1)
    source_order_end: tuple[int, ...] = Field(min_length=1)
    source_range_address_id: str = Field(min_length=1)
    source_range_start: int = Field(ge=0)
    source_range_end: int = Field(ge=1)
    source_range_unit: Literal["rawdict_span_character_index"] = "rawdict_span_character_index"
    text: str = Field(min_length=1)
    alternatives: tuple[NotationLexicalAlternative, ...] = Field(min_length=1)
    script_position_evidence_ids: tuple[str, ...] = ()
    correspondence_ids: tuple[str, ...] = ()
    script_position_measurement_status: Literal["unavailable", "unqualified", "qualified"] = "unavailable"

    @property
    def script_vertical_role(self) -> Literal["upper", "lower"] | None:
        if not self.is_script_candidate:
            return None
        names = tuple(unicodedata.name(character, "") for character in self.text)
        if names and all("SUPERSCRIPT" in name for name in names):
            return "upper"
        if names and all("SUBSCRIPT" in name for name in names):
            return "lower"
        return None

    @property
    def is_script_candidate(self) -> bool:
        return any(
            item.kind == "script_character_candidate"
            for item in self.alternatives
        )

    @model_validator(mode="after")
    def validate_token(self) -> NotationToken:
        if len(set(self.source_address_ids)) != len(self.source_address_ids):
            raise ValueError("notation token source-address references must be unique")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("notation token source-observation references must be unique")
        if len(set(self.script_position_evidence_ids)) != len(self.script_position_evidence_ids):
            raise ValueError("notation token script-position evidence references must be unique")
        if len(set(self.correspondence_ids)) != len(self.correspondence_ids):
            raise ValueError("notation token correspondence references must be unique")
        if any(len(item) != 64 for item in self.correspondence_ids):
            raise ValueError("notation token correspondence references must be SHA-256 identities")
        if self.script_position_measurement_status == "qualified" and not self.script_position_evidence_ids:
            raise ValueError("qualified script-position token requires source evidence references")
        if len({item.kind for item in self.alternatives}) != len(self.alternatives):
            raise ValueError("notation token lexical alternatives must be unique by kind")
        if self.source_order_end < self.source_order_start:
            raise ValueError("notation token source-order boundaries must be ordered")
        if len(self.source_address_ids) != 1:
            raise ValueError("notation token source range must be scoped to one provider span")
        if self.source_range_address_id not in self.source_address_ids:
            raise ValueError("notation token source range must identify its provider span")
        if self.source_range_end <= self.source_range_start:
            raise ValueError("notation token source range must be a non-empty half-open interval")
        return self



class NotationPackedForestAlternative(BaseModel):
    """Immutable derivation edge retaining production, profile and family metadata."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    production_id: str = Field(min_length=1)
    child_node_ids: tuple[str, ...] = ()
    attributes: tuple[tuple[str, str], ...] = ()

    @field_validator("attributes", mode="before")
    @classmethod
    def freeze_attributes(cls, value: object) -> object:
        if isinstance(value, Mapping):
            return tuple(sorted((str(key), str(item)) for key, item in value.items()))
        return value

    @field_serializer("attributes")
    def serialize_attributes(
        self, value: tuple[tuple[str, str], ...]
    ) -> dict[str, str]:
        return dict(value)

    @model_validator(mode="after")
    def validate_alternative(self) -> NotationPackedForestAlternative:
        if len(set(self.child_node_ids)) != len(self.child_node_ids):
            raise ValueError("packed forest derivation child references must be unique")
        keys = [key for key, _ in self.attributes]
        if len(keys) != len(set(keys)):
            raise ValueError("packed forest derivation attributes must have unique keys")
        return self


class NotationPackedForestNode(BaseModel):
    """Immutable packed-forest node retaining interval, terminal and lexical evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    node_id: str = Field(min_length=1)
    kind: str = Field(min_length=1)
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    terminal_kind: str | None = None
    attributes: tuple[tuple[str, str], ...] = ()
    token_ids: tuple[str, ...] = ()
    alternatives: tuple[NotationPackedForestAlternative, ...] = ()

    @field_validator("attributes", mode="before")
    @classmethod
    def freeze_attributes(cls, value: object) -> object:
        if isinstance(value, Mapping):
            return tuple(sorted((str(key), str(item)) for key, item in value.items()))
        return value

    @field_serializer("attributes")
    def serialize_attributes(
        self, value: tuple[tuple[str, str], ...]
    ) -> dict[str, str]:
        return dict(value)

    @model_validator(mode="after")
    def validate_forest_node(self) -> NotationPackedForestNode:
        if self.end <= self.start:
            raise ValueError("packed forest node intervals must be non-empty and forward")
        attributes = dict(self.attributes)
        lexical_subspan = attributes.get("lexical_subspan")
        if lexical_subspan is not None:
            try:
                subspan_start_text, subspan_end_text = lexical_subspan.split(":", 1)
                subspan_start = int(subspan_start_text)
                subspan_end = int(subspan_end_text)
            except (TypeError, ValueError) as error:
                raise ValueError("packed forest lexical subspan must be a half-open integer range") from error
            if (
                subspan_start < 0
                or subspan_end <= subspan_start
                or subspan_end - subspan_start != self.end - self.start
            ):
                raise ValueError("packed forest lexical subspan width must match its exact node interval")
            if len(attributes.get("text", "")) != self.end - self.start:
                raise ValueError("packed forest terminal text must match its exact node interval")
        if len(set(self.token_ids)) != len(self.token_ids):
            raise ValueError("packed forest node token references must be unique")
        keys = [key for key, _ in self.attributes]
        if len(keys) != len(set(keys)):
            raise ValueError("packed forest node attributes must have unique keys")
        signatures = [
            (item.production_id, item.child_node_ids, item.attributes)
            for item in self.alternatives
        ]
        if len(signatures) != len(set(signatures)):
            raise ValueError("packed forest node derivations must be unique")
        return self


class NotationCandidate(BaseModel):
    """A bounded owner-line candidate with source-backed grammar evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    token_ids: tuple[str, ...] = Field(min_length=1)
    source_observation_ids: tuple[str, ...] = Field(min_length=1)
    outcome: Literal[
        "recognized",
        "pattern_only",
        "insufficient_evidence",
        "ambiguous",
        "unsupported",
        "partially_recognized",
        "resource_limit_exceeded",
        "unavailable",
        "excluded_by_scope",
        "failed",
    ]
    pattern_labels: tuple[str, ...] = ()
    grammar_production_ids: tuple[str, ...] = ()
    grammar_evidence_token_ids: tuple[str, ...] = ()
    unconsumed_token_ids: tuple[str, ...] = ()
    lexical_operand_candidate_token_ids: tuple[str, ...] = ()
    parse_alternatives: tuple[dict[str, object], ...] = ()
    parse_forest_nodes: tuple[NotationPackedForestNode, ...] = ()
    grammar_root_node_id: str | None = None
    grammar_root_node_ids: tuple[str, ...] = ()
    grammar_partial_root_node_ids: tuple[str, ...] = ()
    grammar_partial_token_ids: tuple[str, ...] = ()
    grammar_forest_only_token_ids: tuple[str, ...] = ()
    grammar_projection_outcome: Literal["complete", "limited", "not_requested", "unavailable"] = "complete"
    grammar_projection_limit_name: str | None = None
    grammar_projection_limit_value: int | None = Field(default=None, ge=1)
    partial_projection_limit_exceeded: bool = False
    partial_projection_limit_name: str | None = None
    partial_projection_limit_value: int | None = Field(default=None, ge=1)
    family_labels: tuple[str, ...] = ()
    structural_prerequisites: tuple[str, ...] = ()
    grammar_version: str = GRAMMAR_VERSION
    convention_profile_version: str = CONVENTION_PROFILE_VERSION
    parser_version: str = PARSER_VERSION
    grammar_steps: int = Field(default=0, ge=0)
    grammar_limit_exceeded: bool = False
    grammar_limit_name: str | None = None
    grammar_limit_value: int | None = Field(default=None, ge=1)
    failure_code: str | None = None
    diagnostics: tuple[str, ...] = ()
    producer: str = CANDIDATE_PRODUCER
    rule_version: str = CANDIDATE_RULE_VERSION

    @model_validator(mode="after")
    def validate_candidate(self) -> NotationCandidate:
        if len(set(self.token_ids)) != len(self.token_ids):
            raise ValueError("notation candidate token references must be unique")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("notation candidate source observations must be unique")
        if self.outcome == "pattern_only" and not self.pattern_labels:
            raise ValueError("pattern-only notation candidates require an explicit pattern label")
        if len(set(self.grammar_production_ids)) != len(self.grammar_production_ids):
            raise ValueError("notation grammar production references must be unique")
        if len(set(self.grammar_evidence_token_ids)) != len(self.grammar_evidence_token_ids):
            raise ValueError("notation grammar evidence token references must be unique")
        if len(set(self.unconsumed_token_ids)) != len(self.unconsumed_token_ids):
            raise ValueError("uncovered notation token references must be unique")
        if len(set(self.grammar_partial_token_ids)) != len(self.grammar_partial_token_ids):
            raise ValueError("partial-root token references must be unique")
        if len(set(self.grammar_forest_only_token_ids)) != len(self.grammar_forest_only_token_ids):
            raise ValueError("forest-only token references must be unique")
        if len(set(self.grammar_partial_root_node_ids)) != len(self.grammar_partial_root_node_ids):
            raise ValueError("partial grammar root references must be unique")

        if not set(self.grammar_evidence_token_ids).issubset(self.token_ids):
            raise ValueError("notation grammar evidence must reference candidate tokens")
        if not set(self.unconsumed_token_ids).issubset(self.token_ids):
            raise ValueError("unconsumed notation tokens must reference candidate tokens")
        coverage_categories = (
            set(self.grammar_evidence_token_ids),
            set(self.grammar_partial_token_ids),
            set(self.unconsumed_token_ids),
        )
        for index, category in enumerate(coverage_categories):
            if any(category & other for other in coverage_categories[index + 1:]):
                raise ValueError("complete, partial and unconsumed token sets must be disjoint")
        if not set(self.lexical_operand_candidate_token_ids).issubset(self.token_ids):
            raise ValueError("lexical operand candidates must reference candidate tokens")
        has_grammar_evidence = bool(
            self.grammar_production_ids and self.grammar_evidence_token_ids
        )
        if self.outcome == "recognized" and (
            not has_grammar_evidence or self.unconsumed_token_ids
            or self.grammar_root_node_id is None
        ):
            raise ValueError("recognized notation candidates require a complete packed root and source coverage")
        if len(set(self.structural_prerequisites)) != len(self.structural_prerequisites):
            raise ValueError("notation structural prerequisites must be unique")
        if len(set(self.family_labels)) != len(self.family_labels):
            raise ValueError("notation family labels must be unique")
        forest_node_ids = [item.node_id for item in self.parse_forest_nodes]
        if len(forest_node_ids) != len(set(forest_node_ids)):
            raise ValueError("packed parse forest node identities must be unique")
        known_forest_nodes = set(forest_node_ids)
        if len(set(self.grammar_root_node_ids)) != len(self.grammar_root_node_ids):
            raise ValueError("packed grammar root references must be unique")
        if not set(self.grammar_root_node_ids).issubset(known_forest_nodes):
            raise ValueError("packed grammar roots must exist in the serialized forest")
        if not set(self.grammar_partial_root_node_ids).issubset(self.grammar_root_node_ids):
            raise ValueError("partial grammar roots must be included in root references")
        if self.grammar_root_node_id is not None and self.grammar_root_node_id in self.grammar_partial_root_node_ids:
            raise ValueError("complete and partial grammar root references must be disjoint")
        classified_root_ids = set(self.grammar_partial_root_node_ids)
        if self.grammar_root_node_id is not None:
            classified_root_ids.add(self.grammar_root_node_id)
        if classified_root_ids != set(self.grammar_root_node_ids):
            raise ValueError("every grammar root must be classified as complete or partial")
        if self.grammar_root_node_id is not None and (
            self.grammar_root_node_id not in self.grammar_root_node_ids
        ):
            raise ValueError("complete grammar root must be included in root references")
        for root_node_id in self.grammar_root_node_ids:
            root = next(
                item for item in self.parse_forest_nodes
                if item.node_id == root_node_id
            )
            if root.start is None or root.end is None:
                raise ValueError("packed grammar roots must retain exact source boundaries")
        if self.grammar_root_node_id is not None:
            complete_root = next(
                item for item in self.parse_forest_nodes
                if item.node_id == self.grammar_root_node_id
            )
            if set(complete_root.token_ids) != set(self.grammar_evidence_token_ids):
                raise ValueError("complete-root source coverage must match grammar evidence")
        forest_by_id = {item.node_id: item for item in self.parse_forest_nodes}
        complete_tokens = set(self.grammar_evidence_token_ids)
        # A packed partial root can span source tokens that were skipped by
        # the grammar (for example, prose surrounding an inline equation).
        # Only tokens in a materialized derivation are grammar evidence; the
        # remaining forest inventory is retained as provenance, not coverage.
        partial_root_ids = set(self.grammar_partial_root_node_ids)
        partial_root_tokens = {
            token_id
            for alternative in self.parse_alternatives
            if str(alternative.get("root_node_id", "")) in partial_root_ids
            for token_id in cast("list[str]", alternative.get("token_ids", []))
        } - complete_tokens
        all_forest_tokens = {
            token_id
            for node in self.parse_forest_nodes
            for token_id in node.token_ids
        }
        forest_only_tokens = all_forest_tokens - complete_tokens - partial_root_tokens
        if partial_root_tokens != set(self.grammar_partial_token_ids):
            raise ValueError("partial-root token coverage must match partial root references")
        if forest_only_tokens != set(self.grammar_forest_only_token_ids):
            raise ValueError("forest-only token coverage must match packed forest contents")
        if not forest_only_tokens.issubset(set(self.unconsumed_token_ids)):
            raise ValueError("forest-only tokens must remain unconsumed until covered by a grammar root")
        # Whether a token is significant (rather than whitespace) is known only
        # by NotationCandidateSet, which owns the source token records. Validate
        # unconsumed significant coverage there instead of treating whitespace
        # as missing grammar evidence here.
        if self.partial_projection_limit_exceeded and (
            self.partial_projection_limit_name is None
            or self.partial_projection_limit_value is None
        ):
            raise ValueError("partial AST projection limit must retain its exact disposition")
        if not set(self.grammar_partial_token_ids).issubset(self.token_ids):
            raise ValueError("partial-root tokens must reference candidate tokens")
        if not set(self.grammar_forest_only_token_ids).issubset(self.token_ids):
            raise ValueError("forest-only tokens must reference candidate tokens")
        if self.grammar_projection_outcome == "limited" and (
            self.grammar_projection_limit_name is None
            or self.grammar_projection_limit_value is None
        ):
            raise ValueError("limited grammar projection must retain its exact limit")
        for node in self.parse_forest_nodes:
            child_ids = {
                child_id
                for alternative in node.alternatives
                for child_id in alternative.child_node_ids
            }
            if not child_ids.issubset(known_forest_nodes):
                raise ValueError("packed parse forest contains an unknown child node")
            if not set(node.token_ids).issubset(self.token_ids):
                raise ValueError("packed parse forest nodes must reference candidate source tokens")
        for alternative in self.parse_alternatives:
            alternative_token_ids = set(cast("list[str]", alternative.get("token_ids", [])))
            if not alternative_token_ids.issubset(self.token_ids):
                raise ValueError("parse alternatives must reference candidate source tokens")
            if str(alternative.get("root_node_id", "")) not in known_forest_nodes:
                raise ValueError("parse alternative root must exist in its packed parse forest")
        if self.outcome in {"pattern_only", "ambiguous", "partially_recognized", "unsupported"} and not (
            self.pattern_labels or self.parse_alternatives or self.grammar_production_ids
        ):
            raise ValueError("non-terminal notation candidates require grammar production or parse evidence")
        if self.grammar_limit_exceeded and (
            self.outcome != "resource_limit_exceeded"
            or self.grammar_limit_name is None
            or self.grammar_limit_value is None
        ):
            raise ValueError("grammar limit exhaustion must carry its exact limit disposition")
        if self.outcome == "failed" and not self.failure_code:
            raise ValueError("failed notation candidates require a stable failure code")
        if self.failure_code is not None and self.outcome != "failed":
            raise ValueError("notation failure codes are valid only for failed candidates")
        return self


class NotationTerminalDisposition(BaseModel):
    """Exactly-one terminal accounting for one declared owner-line candidate unit."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    terminal_unit_id: str = Field(min_length=64, max_length=64)
    disposition: Literal[
        "recognized", "pattern_only", "partially_recognized", "ambiguous",
        "unsupported", "insufficient_evidence", "unavailable",
        "excluded_by_scope", "failed", "resource_limit_exceeded",
    ]
    token_ids: tuple[str, ...] = Field(min_length=1)
    source_observation_ids: tuple[str, ...] = Field(min_length=1)
    reason: str = Field(min_length=1)
    rule_version: str = CANDIDATE_RULE_VERSION

    @model_validator(mode="after")
    def validate_terminal(self) -> NotationTerminalDisposition:
        if len(set(self.token_ids)) != len(self.token_ids):
            raise ValueError("notation terminal token references must be unique")
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("notation terminal source observations must be unique")
        if not self.reason.strip():
            raise ValueError("notation terminal disposition requires a reason")
        return self


class NotationCandidateSet(BaseModel):
    """Deterministic token/candidate output with explicit source accounting."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    candidate_set_id: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    relationship_graph_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    tokens: tuple[NotationToken, ...] = ()
    candidates: tuple[NotationCandidate, ...] = ()
    terminal_dispositions: tuple[NotationTerminalDisposition, ...] = ()
    source_text_observation_ids: tuple[str, ...] = ()
    unconsumed_observation_ids: tuple[str, ...] = ()
    producer: str = CANDIDATE_PRODUCER
    rule_version: str = CANDIDATE_RULE_VERSION

    @model_validator(mode="after")
    def validate_candidate_set(self) -> NotationCandidateSet:
        token_ids = [item.token_id for item in self.tokens]
        if len(token_ids) != len(set(token_ids)):
            raise ValueError("notation candidate set contains duplicate token identities")
        candidate_ids = [item.candidate_id for item in self.candidates]
        if len(candidate_ids) != len(set(candidate_ids)):
            raise ValueError("notation candidate set contains duplicate candidate identities")
        if any(item.page_number != self.page_number for item in self.tokens + self.candidates):
            raise ValueError("notation candidate set contains a token or candidate from another page")
        terminal_ids = [item.terminal_unit_id for item in self.terminal_dispositions]
        if len(terminal_ids) != len(set(terminal_ids)):
            raise ValueError("each notation terminal unit may have only one disposition")
        if set(terminal_ids) != set(candidate_ids):
            raise ValueError("every declared notation candidate requires exactly one terminal disposition")
        dispositions_by_id = {
            item.terminal_unit_id: item for item in self.terminal_dispositions
        }
        candidates_by_id = {item.candidate_id: item for item in self.candidates}
        for terminal_id, terminal in dispositions_by_id.items():
            candidate = candidates_by_id[terminal_id]
            if terminal.disposition != candidate.outcome:
                raise ValueError("notation terminal disposition differs from candidate outcome")
            if set(terminal.token_ids) != set(candidate.token_ids):
                raise ValueError("notation terminal disposition token accounting differs from candidate")
            if set(terminal.source_observation_ids) != set(candidate.source_observation_ids):
                raise ValueError("notation terminal disposition source accounting differs from candidate")
        known_tokens = set(token_ids)
        if any(not set(item.token_ids).issubset(known_tokens) for item in self.candidates):
            raise ValueError("notation candidate references an unknown token")
        source_observation_ids = [
            source_id for token in self.tokens for source_id in token.source_observation_ids
        ]
        if len(source_observation_ids) != len(set(source_observation_ids)):
            raise ValueError("a source observation may belong to only one lexical token")
        token_observation_ids = set(source_observation_ids)
        if token_observation_ids.intersection(self.unconsumed_observation_ids):
            raise ValueError("consumed and unconsumed source observations must be disjoint")
        source_text_ids = set(self.source_text_observation_ids)
        if len(source_text_ids) != len(self.source_text_observation_ids):
            raise ValueError("source text observation inventory must be unique")
        unconsumed_ids = set(self.unconsumed_observation_ids)
        if len(unconsumed_ids) != len(self.unconsumed_observation_ids):
            raise ValueError("unconsumed source observation inventory must be unique")
        if token_observation_ids | unconsumed_ids != source_text_ids:
            raise ValueError("every source text observation must be tokenized or explicitly unconsumed")
        known_observations = source_text_ids
        for candidate in self.candidates:
            candidate_tokens = [item for item in self.tokens if item.token_id in candidate.token_ids]
            expected_observations = {
                source_id for token in candidate_tokens for source_id in token.source_observation_ids
            }
            if set(candidate.source_observation_ids) != expected_observations:
                raise ValueError("candidate source observations must equal its token lineage")
            if not set(candidate.source_observation_ids).issubset(known_observations):
                raise ValueError("candidate references an unknown source observation")
            significant_token_ids = {
                token.token_id for token in candidate_tokens if not token.text.isspace()
            }
            if significant_token_ids != (
                set(candidate.grammar_evidence_token_ids)
                | set(candidate.grammar_partial_token_ids)
                | set(candidate.unconsumed_token_ids)
            ):
                raise ValueError(
                    "candidate significant tokens must have complete, partial or unconsumed disposition"
                )
            if not set(candidate.grammar_forest_only_token_ids).issubset(
                set(candidate.unconsumed_token_ids)
            ):
                raise ValueError(
                    "forest-only tokens must remain unconsumed until covered by a grammar root"
                )
            uncovered_significant_tokens = (
                significant_token_ids
                - set(candidate.grammar_evidence_token_ids)
                - set(candidate.grammar_partial_token_ids)
            )
            if uncovered_significant_tokens != set(candidate.unconsumed_token_ids):
                raise ValueError(
                    "unconsumed token coverage must match significant source tokens not covered by complete or partial roots"
                )
            # The packed forest and its classified roots are authoritative for
            # grammar evidence and production inventory. AST parse alternatives
            # are bounded projections and may be absent, partial, or capped;
            # they must not be used to re-derive complete-root coverage here.
            if candidate.outcome == "recognized" and (
                set(candidate.grammar_evidence_token_ids) != significant_token_ids
            ):
                raise ValueError("recognized candidates must cover every significant owner-line token")
        return self


def _digest(payload: object) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _is_script_character(char: str) -> bool:
    name = unicodedata.name(char, "")
    return (
        "SUPERSCRIPT" in name
        or "SUBSCRIPT" in name
        or name.startswith("MODIFIER LETTER")
    )


def _is_decimal_number(text: str) -> bool:
    if text.count(".") > 1:
        return False
    digits = text.replace(".", "")
    return bool(digits) and all(unicodedata.category(char) == "Nd" for char in digits)


def _lexical_alternatives(text: str) -> tuple[NotationLexicalAlternative, ...]:
    if text.isspace():
        kinds: tuple[LexicalKind, ...] = ("whitespace",)
    elif text in {"…", "..."}:
        kinds = ("ellipsis_candidate",)
    elif _is_decimal_number(text):
        kinds = ("number_candidate",)
    elif all(_is_script_character(char) for char in text):
        kinds = ("script_character_candidate",)
    elif text in _V1_UNIT_SYMBOLS and not all(
        unicodedata.category(char).startswith("L") for char in text
    ):
        kinds = ("unit_candidate",)
    elif all(unicodedata.category(char).startswith("L") for char in text):
        unit_alternative = (
            ("unit_candidate",) if text in _V1_UNIT_SYMBOLS else ()
        )
        family_alternatives: tuple[LexicalKind, ...] = (
            ("function_name_candidate",) if text in {
                "sin", "cos", "tan", "sec", "csc", "cot", "sinh", "cosh",
                "tanh", "arcsin", "arccos", "arctan", "log", "ln", "exp",
                "det", "tr", "lim", "max", "min", "arg", "abs", "floor", "ceil",
            } else ()
        )
        differential_alternative: tuple[LexicalKind, ...] = (
            ("differential_candidate",) if text in _V1_DIFFERENTIAL_TOKENS else ()
        )
        chemical_alternative: tuple[LexicalKind, ...] = (
            ("chemical_element_candidate",) if chemical_element_symbol(text)
            else ("chemical_symbol_sequence_candidate",)
            if chemical_symbol_segments(text) is not None else ()
        )
        kinds = (
            (*unit_alternative, *family_alternatives, *differential_alternative, *chemical_alternative,
             "single_symbol_candidate", "identifier_candidate", "prose_candidate")
            if len(text) == 1
            else (*unit_alternative, *family_alternatives, *differential_alternative,
                  *chemical_alternative, "identifier_candidate", "prose_candidate")
        )
    elif all(
        char in _OPERATOR_CHARS or unicodedata.category(char) == "Sm"
        for char in text
    ):
        kinds = ("operator_candidate",)
    elif len(text) == 1 and text in _DELIMITER_CHARS:
        kinds = ("delimiter_candidate",)
    elif all(unicodedata.category(char).startswith("P") for char in text):
        kinds = ("punctuation_candidate",)
    elif all(unicodedata.category(char) == "No" for char in text):
        kinds = ("single_symbol_candidate",)
    else:
        kinds = ("unknown",)
    return tuple(
        NotationLexicalAlternative(
            kind=kind,
            rule_id=(
                f"v1-unit-vocabulary-{UNIT_VOCABULARY_VERSION}"
                if kind == "unit_candidate"
                else f"unicode-{kind}"
            ),
        )
        for kind in kinds
    )


def _character_class(char: str) -> str:
    if char.isspace():
        return "whitespace"
    # Keep the degree sign with the following C so °C is one compound unit
    # token even when the PDF provider reports separate character observations.
    if char == "°":
        return "letter"
    category = unicodedata.category(char)
    if category == "Nd":
        return "number"
    if _is_script_character(char):
        return "script"
    if category.startswith("L"):
        return "letter"
    if char in _OPERATOR_CHARS or category == "Sm":
        return "operator"
    if char in _DELIMITER_CHARS:
        return "delimiter"
    if category.startswith("P"):
        return "punctuation"
    return "unknown"


def _token_id(
    spatial_map: PageSpatialMap,
    owner_path: tuple[NotationOwnerReference, ...],
    source_ids: tuple[str, ...],
    text: str,
) -> str:
    return _digest({
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "owner_path": [item.model_dump(mode="json") for item in owner_path],
        "source_observation_ids": source_ids,
        "text": text,
        "rule_version": TOKEN_RULE_VERSION,
    })


def _candidate_id(
    spatial_map: PageSpatialMap,
    owner_path: tuple[NotationOwnerReference, ...],
    token_ids: tuple[str, ...],
    grammar_production_ids: tuple[str, ...] = (),
    grammar_evidence_token_ids: tuple[str, ...] = (),
    parse_alternatives: tuple[dict[str, object], ...] = (),
    parse_forest_nodes: tuple[dict[str, object], ...] = (),
    outcome: str = "insufficient_evidence",
    unconsumed_token_ids: tuple[str, ...] = (),
    failure_code: str | None = None,
    structural_prerequisites: tuple[str, ...] = (),
    grammar_root_node_id: str | None = None,
    grammar_root_node_ids: tuple[str, ...] = (),
    grammar_partial_root_node_ids: tuple[str, ...] = (),
) -> str:
    return _digest({
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "owner_path": [item.model_dump(mode="json") for item in owner_path],
        "token_ids": token_ids,
        "grammar_production_ids": grammar_production_ids,
        "grammar_evidence_token_ids": grammar_evidence_token_ids,
        "parse_alternatives": parse_alternatives,
        "parse_forest_nodes": parse_forest_nodes,
        "grammar_root_node_id": grammar_root_node_id,
        "grammar_root_node_ids": grammar_root_node_ids,
        "grammar_partial_root_node_ids": grammar_partial_root_node_ids,
        "outcome": outcome,
        "unconsumed_token_ids": unconsumed_token_ids,
        "failure_code": failure_code,
        "structural_prerequisites": structural_prerequisites,
        "grammar_version": GRAMMAR_VERSION,
        "convention_profile_version": CONVENTION_PROFILE_VERSION,
        "parser_version": PARSER_VERSION,
        "rule_version": CANDIDATE_RULE_VERSION,
    })



_EQUALITY_OPERATORS = frozenset({"=", "≡", "≈"})
_BINARY_OPERATORS = frozenset({"+", "-", "−", "×", "*", "·", "÷", "/"})
_RADICAL_OPERATORS = frozenset({"√"})
_GRAMMAR_EQUATION = "sd05.equation.equality.v1"
_GRAMMAR_ADDITIVE = "sd05.expression.additive.v1"
_GRAMMAR_MULTIPLICATIVE = "sd05.expression.multiplicative.v1"
_GRAMMAR_SCRIPT = "sd05.expression.script_attachment.v1"
_GRAMMAR_JUXTAPOSITION = "sd05.expression.juxtaposition.v1"
_GRAMMAR_RADICAL = "sd05.expression.radical.v1"
_GRAMMAR_LEXICAL_OPERAND = "sd05.lexical.operand_candidate.v1"


def _has_kind(token: NotationToken, *kinds: str) -> bool:
    available = {item.kind for item in token.alternatives}
    return bool(available.intersection(kinds))


def _is_operand_token(token: NotationToken) -> bool:
    return _has_kind(
        token, "number_candidate", "identifier_candidate", "single_symbol_candidate"
    )


def _consume_atom_forward(
    tokens: list[NotationToken], index: int
) -> tuple[int, tuple[str, ...], tuple[str, ...]] | None:
    if index >= len(tokens):
        return None
    token = tokens[index]
    if token.text in _RADICAL_OPERATORS and index + 1 < len(tokens):
        operand = tokens[index + 1]
        if _is_operand_token(operand):
            end = index + 2
            evidence = [token.token_id, operand.token_id]
            productions = [_GRAMMAR_RADICAL]
            if (
                end < len(tokens)
                and _has_kind(tokens[end], "script_character_candidate")
                and not _has_kind(operand, "unit_candidate")
            ):
                evidence.append(tokens[end].token_id)
                productions.append(_GRAMMAR_SCRIPT)
                end += 1
            return end, tuple(evidence), tuple(productions)
    if not _is_operand_token(token):
        return None
    end = index + 1
    evidence = [token.token_id]
    productions: list[str] = []
    if (
        end < len(tokens)
        and _has_kind(tokens[end], "script_character_candidate")
        and not _has_kind(token, "unit_candidate")
    ):
        evidence.append(tokens[end].token_id)
        productions.append(_GRAMMAR_SCRIPT)
        end += 1
    return end, tuple(evidence), tuple(productions)


def _consume_atom_backward(
    tokens: list[NotationToken], end_index: int
) -> tuple[int, tuple[str, ...], tuple[str, ...]] | None:
    if end_index < 0:
        return None
    end = end_index
    evidence: list[str] = []
    productions: list[str] = []
    if _has_kind(tokens[end], "script_character_candidate"):
        if end == 0 or _has_kind(tokens[end - 1], "unit_candidate"):
            return None
        evidence.append(tokens[end].token_id)
        productions.append(_GRAMMAR_SCRIPT)
        end -= 1
    if end < 0 or not _is_operand_token(tokens[end]):
        return None
    evidence.insert(0, tokens[end].token_id)
    start = end
    if start > 0 and tokens[start - 1].text in _RADICAL_OPERATORS:
        start -= 1
        evidence.insert(0, tokens[start].token_id)
        productions.append(_GRAMMAR_RADICAL)
    return start, tuple(evidence), tuple(productions)


def _parse_expression_forward(
    tokens: list[NotationToken], start: int
) -> tuple[int, tuple[str, ...], tuple[str, ...], bool] | None:
    atom = _consume_atom_forward(tokens, start)
    if atom is None:
        return None
    end, evidence, productions = atom
    evidence_ids = list(evidence)
    production_ids = list(productions)
    has_binary_operator = False
    while end < len(tokens) and tokens[end].text in _BINARY_OPERATORS:
        next_atom = _consume_atom_forward(tokens, end + 1)
        if next_atom is None:
            break
        next_end, next_evidence, next_productions = next_atom
        operator = tokens[end].text
        evidence_ids.extend((tokens[end].token_id, *next_evidence))
        production_ids.append(
            _GRAMMAR_ADDITIVE
            if operator in {"+", "-", "−"}
            else _GRAMMAR_MULTIPLICATIVE
        )
        production_ids.extend(next_productions)
        end = next_end
        has_binary_operator = True
    return end, tuple(evidence_ids), tuple(production_ids), has_binary_operator


def _parse_expression_backward(
    tokens: list[NotationToken], end_index: int
) -> tuple[int, tuple[str, ...], tuple[str, ...], bool] | None:
    atom = _consume_atom_backward(tokens, end_index)
    if atom is None:
        return None
    start, evidence, productions = atom
    evidence_ids = list(evidence)
    production_ids = list(productions)
    has_binary_operator = False
    while start > 0 and tokens[start - 1].text in _BINARY_OPERATORS:
        previous_atom = _consume_atom_backward(tokens, start - 2)
        if previous_atom is None:
            break
        previous_start, previous_evidence, previous_productions = previous_atom
        operator = tokens[start - 1].text
        evidence_ids = [
            *previous_evidence, tokens[start - 1].token_id, *evidence_ids
        ]
        production_ids.append(
            _GRAMMAR_ADDITIVE
            if operator in {"+", "-", "−"}
            else _GRAMMAR_MULTIPLICATIVE
        )
        production_ids.extend(previous_productions)
        start = previous_start
        has_binary_operator = True
    return start, tuple(evidence_ids), tuple(production_ids), has_binary_operator


def _has_complete_grammar_coverage(
    line_tokens: list[NotationToken],
    grammar_production_ids: tuple[str, ...],
    grammar_evidence_token_ids: tuple[str, ...],
) -> bool:
    """Require a grammar parse to account for every significant line token."""
    significant_token_ids = {
        item.token_id for item in line_tokens if not item.text.isspace()
    }
    return bool(grammar_production_ids) and (
        set(grammar_evidence_token_ids) == significant_token_ids
    )


def _grammar_evidence(
    line_tokens: list[NotationToken],
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Legacy flat matcher retained for compatibility tests; production uses SD-05 parser."""
    significant = [item for item in line_tokens if not item.text.isspace()]
    if not significant:
        return (), ()
    productions: set[str] = set()
    evidence: set[str] = set()

    # Adjacent source tokens can form an implicit-product candidate. Keep this
    # deliberately narrow: a non-unit single-symbol operand followed immediately
    # by a number. A later structural pass may distinguish inline juxtaposition
    # from a raised/lowered attachment; this production does not assign that role.
    significant_positions = [
        (index, token)
        for index, token in enumerate(line_tokens)
        if not token.text.isspace()
    ]
    for (left_index, left), (right_index, right) in zip(
        significant_positions, significant_positions[1:]
    ):
        if (
            right_index == left_index + 1
            and _has_kind(left, "single_symbol_candidate")
            and not _has_kind(left, "unit_candidate")
            and not _has_kind(right, "unit_candidate")
            and _has_kind(right, "number_candidate")
        ):
            productions.add(_GRAMMAR_JUXTAPOSITION)
            evidence.update((left.token_id, right.token_id))

    for index, token in enumerate(significant):
        if token.text not in _EQUALITY_OPERATORS:
            continue
        left = _parse_expression_backward(significant, index - 1)
        right = _parse_expression_forward(significant, index + 1)
        if left is None or right is None:
            continue
        left_start, left_ids, left_productions, _ = left
        right_end, right_ids, right_productions, _ = right
        if left_start >= index or right_end <= index + 1:
            continue
        productions.add(_GRAMMAR_EQUATION)
        productions.update(left_productions)
        productions.update(right_productions)
        evidence.update(left_ids)
        evidence.add(token.token_id)
        evidence.update(right_ids)

    for start in range(len(significant)):
        parsed = _parse_expression_forward(significant, start)
        if parsed is None:
            continue
        end, matched_ids, matched_productions, has_binary_operator = parsed
        if end <= start + 1 and not matched_productions:
            continue
        if has_binary_operator or matched_productions:
            productions.update(matched_productions)
            evidence.update(matched_ids)

    ordered_evidence = tuple(
        item.token_id for item in line_tokens if item.token_id in evidence
    )
    return tuple(sorted(productions)), ordered_evidence


def _collect_structural_prerequisites(
    value: object,
) -> tuple[str, ...]:
    found: set[str] = set()
    if isinstance(value, dict):
        attributes = value.get("attributes")
        if isinstance(attributes, dict):
            prerequisite = attributes.get("structural_prerequisite")
            if isinstance(prerequisite, str) and prerequisite:
                found.add(prerequisite)
        for child in value.values():
            found.update(_collect_structural_prerequisites(child))
    elif isinstance(value, (list, tuple)):
        for child in value:
            found.update(_collect_structural_prerequisites(child))
    return tuple(sorted(found))


def _forest_inventory(
    forest_nodes: tuple[dict[str, object], ...],
    root_node_ids: tuple[str, ...],
) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    """Collect grammar provenance from packed roots without expanding AST trees."""
    by_id = {
        str(node.get("node_id", "")): node
        for node in forest_nodes
    }
    pending = list(root_node_ids)
    visited: set[str] = set()
    productions: set[str] = set()
    families: set[str] = set()
    prerequisites: set[str] = set()
    while pending:
        node_id = pending.pop()
        if node_id in visited:
            continue
        visited.add(node_id)
        node = by_id.get(node_id)
        if node is None:
            continue
        for alternative in cast("list[dict[str, object]]", node.get("alternatives", [])):
            production_id = str(alternative.get("production_id", ""))
            if production_id:
                productions.add(production_id)
            attributes = cast("dict[str, object]", alternative.get("attributes", {}))
            family = attributes.get("family")
            if isinstance(family, str) and family:
                families.add(family)
            aliases = attributes.get("production_aliases")
            if isinstance(aliases, str):
                productions.update(value for value in aliases.split(",") if value)
            prerequisite = attributes.get("structural_prerequisite")
            if isinstance(prerequisite, str) and prerequisite:
                prerequisites.add(prerequisite)
            pending.extend(
                str(child_id)
                for child_id in cast("list[str]", alternative.get("child_node_ids", []))
            )
    return (
        tuple(sorted(productions)),
        tuple(sorted(families)),
        tuple(sorted(prerequisites)),
    )


def build_notation_candidate_set(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    *,
    max_tokens: int = 50_000,
    max_candidate_tokens: int = 2_000,
) -> NotationCandidateSet:
    """Tokenize attributed RAWDICT characters and recognize bounded text grammar.

    Token boundaries remain inside provider spans. Grammar may combine those
    source-addressed tokens across spans on the same canonical owner line.
    Alphabetic runs remain whole source tokens. Case-sensitive element-symbol
    segmentations are retained as lexical alternatives without splitting or
    rewriting the original source token.
    """
    if max_tokens < 1 or max_candidate_tokens < 1:
        raise ValueError("notation token and candidate limits must be positive")
    if (
        relationship_graph.archive_id != spatial_map.archive_id
        or relationship_graph.source_index_sha256 != spatial_map.source_index_sha256
        or relationship_graph.page_number != spatial_map.page_number
    ):
        raise ValueError("notation relationship graph belongs to another archived page")

    attribution_by_id = {
        item.observation_id: item for item in relationship_graph.owner_attributions
    }
    script_position_by_id = {
        item.observation_id: item for item in relationship_graph.script_positions
    }
    correspondence_by_observation_id: dict[str, set[str]] = defaultdict(set)
    for correspondence in relationship_graph.correspondences:
        for observation_id in correspondence.rawdict_observation_ids:
            correspondence_by_observation_id[observation_id].add(
                correspondence.correspondence_id
            )
    line_groups: dict[
        tuple[tuple[tuple[str, str], ...], tuple[int, ...]],
        list[tuple[SpatialObservation, tuple[NotationOwnerReference, ...]]],
    ] = defaultdict(list)
    for observation in spatial_map.observations:
        if observation.kind != "text_character" or not observation.text:
            continue
        attribution = attribution_by_id.get(observation.observation_id)
        if attribution is None or attribution.status != "attributed":
            continue
        if len(observation.source_order) < 4 or observation.source_address_id is None:
            continue
        line_key = (
            notation_owner_key(attribution.owner_path),
            observation.source_order[:2],
        )
        line_groups[line_key].append((observation, attribution.owner_path))

    tokens: list[NotationToken] = []
    candidates: list[NotationCandidate] = []
    unconsumed: set[str] = {
        item.observation_id for item in spatial_map.observations
        if item.kind == "text_character"
    }
    for line_key, members in sorted(line_groups.items(), key=lambda item: item[0]):
        members.sort(key=lambda item: (
            item[0].source_order, item[0].observation_id
        ))
        owner_path = members[0][1]
        line_tokens: list[NotationToken] = []
        run: list[SpatialObservation] = []
        run_class: str | None = None
        previous_index: int | None = None

        def flush() -> None:
            nonlocal run, run_class
            if not run:
                return
            observations = tuple(run)
            text = "".join(item.text or "" for item in observations)
            source_ids = tuple(item.observation_id for item in observations)
            address_ids = tuple(dict.fromkeys(
                item.source_address_id for item in observations
                if item.source_address_id is not None
            ))
            token = NotationToken(
                token_id=_token_id(spatial_map, owner_path, source_ids, text),
                page_number=spatial_map.page_number,
                owner_path=owner_path,
                source_address_ids=address_ids,
                source_observation_ids=source_ids,
                source_order_start=observations[0].source_order,
                source_order_end=observations[-1].source_order,
                source_range_address_id=address_ids[0],
                source_range_start=observations[0].source_order[-1],
                source_range_end=observations[-1].source_order[-1] + 1,
                text=text,
                alternatives=_lexical_alternatives(text),
                correspondence_ids=tuple(sorted({
                    correspondence_id
                    for observation in observations
                    for correspondence_id in correspondence_by_observation_id.get(
                        observation.observation_id, set()
                    )
                })),
                script_position_evidence_ids=tuple(
                    item.observation_id for item in observations
                    if item.observation_id in script_position_by_id
                ),
                script_position_measurement_status=(
                    "unavailable" if not any(
                        item.observation_id in script_position_by_id for item in observations
                    ) else "qualified" if all(
                        item.observation_id in script_position_by_id
                        and script_position_by_id[item.observation_id].position_classification_status == "qualified"
                        and script_position_by_id[item.observation_id].measurement_uncertainty_status == "bounded"
                        for item in observations
                    ) else "unqualified"
                ),
            )
            line_tokens.append(token)
            tokens.append(token)
            unconsumed.difference_update(source_ids)
            run = []
            run_class = None

        for member_index, (observation, _path) in enumerate(members):
            char = observation.text or ""
            char_class = _character_class(char)
            next_char = (
                members[member_index + 1][0].text or ""
                if member_index + 1 < len(members) else ""
            )
            decimal_separator = (
                char == "." and run_class == "number" and bool(run)
                and run[-1].text is not None and run[-1].text.isdecimal()
                and next_char.isdecimal()
            )
            effective_class = "number" if decimal_separator else char_class
            char_index = observation.source_order[-1]
            if (
                run
                and (
                    effective_class != run_class
                    or previous_index is None
                    or char_index != previous_index + 1
                    or observation.source_address_id != run[0].source_address_id
                )
            ):
                flush()
            run.append(observation)
            run_class = effective_class
            previous_index = char_index
        flush()

        if not line_tokens:
            continue
        token_ids = tuple(item.token_id for item in line_tokens)
        observation_ids = tuple(
            source_id for item in line_tokens for source_id in item.source_observation_ids
        )
        has_operator = any(
            alternative.kind == "operator_candidate"
            for token in line_tokens for alternative in token.alternatives
        )
        has_unit_alternative = any(
            alternative.kind == "unit_candidate"
            for token in line_tokens for alternative in token.alternatives
        )
        grammar_failure_code: str | None = None
        if len(line_tokens) > max_candidate_tokens:
            grammar_result = GrammarResult(
                alternatives=(),
                unconsumed_token_ids=tuple(
                    item.token_id for item in line_tokens if not item.text.isspace()
                ),
                limit_exceeded=True,
                steps=0,
                limit_name="max_candidate_tokens",
                limit_value=max_candidate_tokens,
            )
        elif len(tokens) > max_tokens:
            grammar_result = GrammarResult(
                alternatives=(),
                unconsumed_token_ids=tuple(
                    item.token_id for item in line_tokens if not item.text.isspace()
                ),
                limit_exceeded=True,
                steps=0,
                limit_name="max_total_tokens",
                limit_value=max_tokens,
            )
        else:
            try:
                grammar_result = parse_notation_tokens(
                    line_tokens,
                    allow_physics_patterns=any(
                        item.element_type == "equation" for item in owner_path
                    ),
                )
            except Exception as error:
                # Fail one owner-line candidate closed; unrelated page candidates
                # continue. The exception class is recorded without source payload.
                grammar_failure_code = type(error).__name__
                grammar_result = GrammarResult(
                    alternatives=(),
                    unconsumed_token_ids=tuple(
                        item.token_id for item in line_tokens if not item.text.isspace()
                    ),
                    limit_exceeded=False,
                    steps=0,
                )
        parse_alternatives = tuple(
            parse_alternative_dict(item) for item in grammar_result.alternatives
        )
        parse_forest_nodes = tuple(
            packed_parse_node_dict(item) for item in grammar_result.forest_nodes
        )
        root_node_ids = grammar_result.root_node_ids
        complete_root_node_id = grammar_result.root_node_id
        forest_by_id = {
            str(item.get("node_id", "")): item for item in parse_forest_nodes
        }
        complete_root = (
            forest_by_id.get(complete_root_node_id)
            if complete_root_node_id is not None else None
        )
        if complete_root is not None:
            grammar_production_ids, family_labels, forest_prerequisites = _forest_inventory(
                parse_forest_nodes, (complete_root_node_id,)
            )
            grammar_evidence_set = set(cast("list[str]", complete_root.get("token_ids", [])))
        else:
            if root_node_ids:
                grammar_production_ids, family_labels, forest_prerequisites = _forest_inventory(
                    parse_forest_nodes, root_node_ids
                )
            else:
                grammar_production_ids = tuple(sorted({
                    production_id for item in grammar_result.alternatives
                    for production_id in item.production_ids
                }))
                family_labels = tuple(sorted({
                    family for item in grammar_result.alternatives
                    for family in item.family_labels
                }))
                forest_prerequisites = ()
            # Partial roots and packed substructure are not complete grammar
            # evidence. They are accounted for separately below.
            grammar_evidence_set = set()
        grammar_evidence_token_ids = tuple(
            item.token_id for item in line_tokens if item.token_id in grammar_evidence_set
        )
        grammar_evidence_ids = set(grammar_evidence_token_ids)
        partial_root_ids = grammar_result.partial_root_node_ids
        # Partial packed roots may span skipped prose. Attribute partial
        # coverage only to tokens present in a materialized partial derivation.
        partial_root_id_set = set(partial_root_ids)
        partial_token_ids = {
            token_id
            for alternative in parse_alternatives
            if str(alternative.get("root_node_id", "")) in partial_root_id_set
            for token_id in cast("list[str]", alternative.get("token_ids", []))
        } - grammar_evidence_ids
        all_forest_token_ids = {
            token_id
            for node in parse_forest_nodes
            for token_id in cast("list[str]", node.get("token_ids", []))
        }
        forest_only_token_ids = all_forest_token_ids - grammar_evidence_ids - partial_token_ids
        grammar_partial_token_ids = tuple(
            item.token_id for item in line_tokens if item.token_id in partial_token_ids
        )
        grammar_forest_only_token_ids = tuple(
            item.token_id for item in line_tokens if item.token_id in forest_only_token_ids
        )
        root_covered_token_ids = grammar_evidence_ids | partial_token_ids
        unconsumed_token_ids = tuple(
            item.token_id for item in line_tokens
            if not item.text.isspace() and item.token_id not in root_covered_token_ids
        )
        prerequisite_alternatives = (
            tuple(
                item for item in parse_alternatives
                if item.get("root_node_id") == complete_root_node_id
            )
            if complete_root_node_id is not None else parse_alternatives
        )
        structural_prerequisites = tuple(sorted(set(forest_prerequisites).union({
            prerequisite for item in prerequisite_alternatives
            for prerequisite in _collect_structural_prerequisites(item)
        })))
        has_structural_prerequisite = bool(structural_prerequisites)
        parse_spans = {
            frozenset(cast("list[str]", item["token_ids"]))
            for item in parse_alternatives
            if complete_root_node_id is not None
            and item.get("root_node_id") == complete_root_node_id
        }

        def parse_tree_signature(node: object) -> tuple[object, ...]:
            """Match the grammar materializer's structural-equivalence contract.

            Production IDs and derivation aliases are provenance, not syntax.
            Node kind, exact source span/token membership, ordered children, and
            meaning-bearing attributes define structural identity. Keep this
            projection identical to notation_grammar.structural_signature.
            """
            if not isinstance(node, dict):
                return ("invalid-node",)
            attributes = node.get("attributes", {})
            structural_attributes = (
                tuple(sorted(
                    (str(key), json.dumps(value, sort_keys=True, ensure_ascii=False))
                    for key, value in attributes.items()
                    if key not in {
                        "production_aliases",
                        "production_provenance_ids",
                    }
                ))
                if isinstance(attributes, dict) else ()
            )
            return (
                node.get("kind"),
                node.get("start"),
                node.get("end"),
                tuple(node.get("token_ids", [])),
                structural_attributes,
                tuple(
                    parse_tree_signature(child)
                    for child in node.get("children", [])
                ),
            )

        complete_signatures_by_span: dict[
            frozenset[str], set[tuple[object, ...]]
        ] = defaultdict(set)
        for alternative in parse_alternatives:
            if (
                complete_root_node_id is not None
                and alternative.get("root_node_id") == complete_root_node_id
            ):
                span = frozenset(cast("list[str]", alternative["token_ids"]))
                complete_signatures_by_span[span].add(
                    parse_tree_signature(alternative.get("root"))
                )

        # Nested recognized spans are compositional structure, not competing
        # interpretations (for example, an equation root containing an additive
        # expression). Only overlapping, incomparable spans conflict. Equal-span
        # alternatives conflict only when their projected syntax trees differ;
        # multiple packed derivations of the same tree retain provenance without
        # downgrading the candidate to ambiguous.
        ambiguous_parse = any(
            left.intersection(right)
            and not left.issubset(right)
            and not right.issubset(left)
            for left in parse_spans for right in parse_spans if left != right
        ) or any(
            len(signatures) > 1
            for signatures in complete_signatures_by_span.values()
        )
        # A single isolated lexical atom is not a complete mathematical
        # expression. Preserve it as a neutral operand candidate so M3 can
        # combine independently sourced numerator/bar/denominator evidence.
        lexical_operand_candidate_token_ids = tuple(
            item.token_id for item in line_tokens
            if (
                not item.text.isspace()
                and _has_kind(item, "number_candidate", "single_symbol_candidate")
                and not _has_kind(item, "unit_candidate")
            )
        )
        significant_token_ids = {
            item.token_id for item in line_tokens if not item.text.isspace()
        }
        # A complete primary parse for one atom is lexical operand evidence,
        # not a complete mathematical expression. M3 may combine independently
        # sourced operands with its own structural evidence (for example, a bar).
        operand_only = (
            bool(lexical_operand_candidate_token_ids)
            and significant_token_ids
            == set(lexical_operand_candidate_token_ids)
        )
        complete_grammar_coverage = _has_complete_grammar_coverage(
            line_tokens, grammar_production_ids, grammar_evidence_token_ids
        )
        parser_limit_name = grammar_result.earley_limit_name or (
            grammar_result.limit_name
            if grammar_result.limit_name in {
                "max_candidate_tokens", "max_total_tokens", "max_region_tokens",
                "max_token_text_length", "max_lexical_alternatives", "max_steps",
                "max_chart_states", "max_forest_nodes",
                "max_alternatives_per_state", "max_alternatives_per_node",
            } else None
        )
        projection_limit_name = (
            grammar_result.limit_name
            if grammar_result.limit_name in {
                "max_parse_alternatives", "max_materialization_combinations",
                "max_nesting_depth",
            } else grammar_result.partial_projection_limit_name
        )
        projection_limit_value = (
            grammar_result.limit_value
            if grammar_result.limit_name in {
                "max_parse_alternatives", "max_materialization_combinations",
                "max_nesting_depth",
            } else grammar_result.partial_projection_limit_value
        )
        if grammar_failure_code is not None:
            outcome = "failed"
        elif parser_limit_name is not None:
            outcome = "resource_limit_exceeded"
        elif ambiguous_parse:
            outcome = "ambiguous"
        elif operand_only:
            outcome = "pattern_only"
        elif (
            complete_root is not None
            and complete_grammar_coverage
            and not has_structural_prerequisite
        ):
            outcome = "recognized"
        elif (
            (parse_alternatives or root_node_ids)
            and (
                unconsumed_token_ids
                or grammar_partial_token_ids
                or grammar_forest_only_token_ids
                or len(parse_spans) > 1
                or complete_root is None
            )
        ):
            outcome = "partially_recognized"
        elif parse_alternatives or grammar_production_ids or has_operator or lexical_operand_candidate_token_ids:
            outcome = "pattern_only"
        else:
            outcome = "insufficient_evidence"
        candidates.append(NotationCandidate(
            candidate_id=_candidate_id(
                spatial_map,
                owner_path,
                token_ids,
                grammar_production_ids,
                grammar_evidence_token_ids,
                parse_alternatives,
                parse_forest_nodes,
                outcome,
                unconsumed_token_ids,
                grammar_failure_code,
                structural_prerequisites,
                complete_root_node_id,
                root_node_ids,
                partial_root_ids,
            ),
            page_number=spatial_map.page_number,
            owner_path=owner_path,
            token_ids=token_ids,
            source_observation_ids=observation_ids,
            outcome=outcome,
            pattern_labels=(
                tuple(sorted(grammar_production_ids))
                if grammar_production_ids
                else ("operator_bearing_owner_line",) if has_operator
                else ("lexical_operand_candidate",) if lexical_operand_candidate_token_ids else ()
            ),
            grammar_production_ids=grammar_production_ids,
            grammar_evidence_token_ids=grammar_evidence_token_ids,
            unconsumed_token_ids=unconsumed_token_ids,
            lexical_operand_candidate_token_ids=lexical_operand_candidate_token_ids,
            parse_alternatives=parse_alternatives,
            parse_forest_nodes=tuple(
                NotationPackedForestNode.model_validate(item)
                for item in parse_forest_nodes
            ),
            grammar_root_node_id=complete_root_node_id,
            grammar_root_node_ids=root_node_ids,
            grammar_partial_root_node_ids=partial_root_ids,
            grammar_partial_token_ids=grammar_partial_token_ids,
            grammar_forest_only_token_ids=grammar_forest_only_token_ids,
            grammar_projection_outcome=(
                "unavailable" if parser_limit_name is not None
                else "limited" if projection_limit_name is not None
                else "complete"
            ),
            grammar_projection_limit_name=projection_limit_name,
            grammar_projection_limit_value=projection_limit_value,
            partial_projection_limit_exceeded=grammar_result.partial_projection_limit_exceeded,
            partial_projection_limit_name=grammar_result.partial_projection_limit_name,
            partial_projection_limit_value=grammar_result.partial_projection_limit_value,
            family_labels=family_labels,
            structural_prerequisites=structural_prerequisites,
            grammar_steps=grammar_result.steps,
            grammar_limit_exceeded=parser_limit_name is not None,
            grammar_limit_name=parser_limit_name,
            grammar_limit_value=(
                grammar_result.earley_limit_value
                if grammar_result.earley_limit_name is not None
                else grammar_result.limit_value
            ),
            failure_code=grammar_failure_code,
            diagnostics=(
                (
                    f"notation grammar failed closed: {grammar_failure_code}",
                ) if grammar_failure_code is not None else (
                    "bounded compositional grammar reached an explicit resource limit",
                ) if parser_limit_name is not None else (
                    "packed grammar root retained; bounded AST projection is limited",
                ) if projection_limit_name is not None else (
                    "multiple supported parses overlap; no alternative selected",
                ) if ambiguous_parse else (
                    "isolated lexical operand retained for later structural combination; not promoted to a complete expression",
                ) if operand_only else (
                    "notation subregion recognized; surrounding owner tokens remain unconsumed",
                ) if outcome == "partially_recognized" else (
                    "compositional grammar recognized with complete token coverage; no page geometry used",
                ) if complete_grammar_coverage and not has_structural_prerequisite else (
                    "grammar candidate requires neutral SD-06/SD-07 structural evidence",
                ) if has_structural_prerequisite else (
                    "partial grammar evidence retained; unconsumed significant tokens prevent complete recognition",
                ) if grammar_production_ids else (
                    "lexical pattern found; no configured grammar production matched",
                ) if has_operator else (
                    "no configured notation pattern established",
                )
            ) + (("unit lexical alternative preserved",) if has_unit_alternative else ()),
        ))

    terminal_dispositions = tuple(
        NotationTerminalDisposition(
            terminal_unit_id=item.candidate_id,
            disposition=item.outcome,
            token_ids=item.token_ids,
            source_observation_ids=item.source_observation_ids,
            reason=item.diagnostics[0] if item.diagnostics else item.outcome,
        )
        for item in candidates
    )
    payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "relationship_graph_id": relationship_graph.graph_id,
        "page_number": spatial_map.page_number,
        "tokens": [item.model_dump(mode="json") for item in tokens],
        "candidates": [item.model_dump(mode="json") for item in candidates],
        "terminal_dispositions": [item.model_dump(mode="json") for item in terminal_dispositions],
        "source_text_observation_ids": sorted(
            item.observation_id for item in spatial_map.observations
            if item.kind == "text_character"
        ),
        "unconsumed_observation_ids": sorted(unconsumed),
        "rule_version": CANDIDATE_RULE_VERSION,
    }
    return NotationCandidateSet(
        candidate_set_id=_digest(payload),
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        relationship_graph_id=relationship_graph.graph_id,
        page_number=spatial_map.page_number,
        tokens=tuple(tokens),
        candidates=tuple(candidates),
        terminal_dispositions=terminal_dispositions,
        source_text_observation_ids=tuple(sorted(
            item.observation_id for item in spatial_map.observations
            if item.kind == "text_character"
        )),
        unconsumed_observation_ids=tuple(sorted(unconsumed)),
    )
