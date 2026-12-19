"""Pure, immutable notation policy context and unavailable-font-metric defaults.

Runtime policy construction is deliberately separate from offline calibration.
This module performs no font lookup, download, fitting, or semantic classification.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.specialists.notation_evidence import PageSpatialMap
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    NotationOwnerReference,
    NotationRelationshipGraph,
)


POLICY_PRODUCER = "notation_policy"
POLICY_RULE_VERSION = "1.0"
DEFAULT_FAMILY_POLICY_ID = "math.default.evidence_only.v1"
DEFAULT_FONT_PROFILE_ID = "font.default.unverified.v1"


def _digest(payload: object) -> str:
    return hashlib.sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")).hexdigest()


class MathFamilyPolicy(BaseModel):
    """Immutable family declaration; thresholds are absent until qualified."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_id: str = Field(min_length=1)
    family_id: str = Field(min_length=1)
    rule_ids: tuple[str, ...] = ()
    qualification_state: Literal["evidence_only", "qualified"] = "evidence_only"
    geometry_attachment_qualification: Literal["not_applicable", "deferred_m1b"] = "not_applicable"

    @model_validator(mode="after")
    def validate_policy(self) -> MathFamilyPolicy:
        if len(set(self.rule_ids)) != len(self.rule_ids):
            raise ValueError("family policy rule IDs must be unique")
        if self.qualification_state == "evidence_only" and self.rule_ids:
            raise ValueError("unqualified default family policies cannot declare active thresholds")
        return self


class DefaultMathFamilyPolicy(MathFamilyPolicy):
    policy_id: str = DEFAULT_FAMILY_POLICY_ID
    family_id: str = "default"
    qualification_state: Literal["evidence_only"] = "evidence_only"


class ScriptMathFamilyPolicy(MathFamilyPolicy):
    policy_id: str = "math.script.evidence_only.v1"
    family_id: str = "script"
    geometry_attachment_qualification: Literal["deferred_m1b"] = "deferred_m1b"


class FractionMathFamilyPolicy(MathFamilyPolicy):
    policy_id: str = "math.fraction.evidence_only.v1"
    family_id: str = "fraction"


class RadicalMathFamilyPolicy(MathFamilyPolicy):
    policy_id: str = "math.radical.evidence_only.v1"
    family_id: str = "radical"


class AccentMathFamilyPolicy(MathFamilyPolicy):
    policy_id: str = "math.accent.evidence_only.v1"
    family_id: str = "accent"


class LargeOperatorMathFamilyPolicy(MathFamilyPolicy):
    policy_id: str = "math.large_operator.evidence_only.v1"
    family_id: str = "large_operator"


class DefaultFontFamilyProfile(BaseModel):
    """Explicit unknown/unverified font profile; contains no invented metrics."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    profile_id: str = DEFAULT_FONT_PROFILE_ID
    metric_evidence_status: Literal["unavailable"] = "unavailable"
    reason: Literal["font_resource_identity_unverified"] = "font_resource_identity_unverified"


class FontAlias(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    exact_name: str = Field(min_length=1)
    profile_id: str = Field(min_length=1)


class PolicyRuleDefinition(BaseModel):
    """Static, evidence-only rule registration; no unqualified numeric threshold."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str = Field(min_length=1)
    family_id: str = Field(min_length=1)
    feature_schema_version: str = Field(min_length=1)
    qualification_state: Literal["unqualified"] = "unqualified"
    decision_effect: Literal["evidence_only"] = "evidence_only"


class NotationPolicyOverride(BaseModel):
    """Explicit future scope override; no override is enabled by this manifest."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    override_id: str = Field(min_length=1)
    scope: Literal["document", "page", "equation"]
    archive_id: str = Field(min_length=64, max_length=64)
    document_id: str = Field(min_length=1)
    page_number: int | None = Field(default=None, ge=1)
    owner_path: tuple[NotationOwnerReference, ...] = ()
    source_reference_digest: str | None = None
    family_policy_id: str = Field(min_length=1)
    font_profile_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_override_scope(self) -> NotationPolicyOverride:
        if self.scope == "document" and (
            self.page_number is not None or self.owner_path or self.source_reference_digest is not None
        ):
            raise ValueError("document override cannot narrow to page/equation scope")
        if self.scope == "page" and (
            self.page_number is None or self.owner_path or self.source_reference_digest is not None
        ):
            raise ValueError("page override requires only a physical page scope")
        if self.scope == "equation" and (
            self.page_number is None or not self.owner_path or not self.source_reference_digest
        ):
            raise ValueError("equation override requires page, owner and source-reference identity")
        return self


class NotationPolicyManifest(BaseModel):
    """Digest-verified immutable policy configuration; no runtime mutation."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    manifest_version: str = "notation-policy-manifest-1"
    manifest_sha256: str = Field(min_length=64, max_length=64)
    family_policies: tuple[MathFamilyPolicy, ...]
    construct_family_registry_sha256: str = Field(min_length=64, max_length=64)
    font_aliases: tuple[FontAlias, ...] = ()
    font_alias_registry_sha256: str = Field(min_length=64, max_length=64)
    font_profiles: tuple[DefaultFontFamilyProfile, ...]
    font_profile_registry_sha256: str = Field(min_length=64, max_length=64)
    rule_definitions: tuple[PolicyRuleDefinition, ...]
    feature_schema_versions: tuple[str, ...] = ("notation-features-1",)
    overrides: tuple[NotationPolicyOverride, ...] = ()
    default_family_policy_id: str = DEFAULT_FAMILY_POLICY_ID
    default_font_profile_id: str = DEFAULT_FONT_PROFILE_ID
    qualified_threshold_set_refs: tuple[str, ...] = ()
    policy_evaluation_version: str = POLICY_RULE_VERSION
    resource_budget_version: str = "notation-budgets-1"

    def identity_payload(self) -> dict[str, object]:
        return {
            "manifest_version": self.manifest_version,
            "family_policies": [
                item.model_dump(mode="json")
                for item in sorted(self.family_policies, key=lambda item: item.policy_id)
            ],
            "construct_family_registry_sha256": self.construct_family_registry_sha256,
            "font_aliases": [
                item.model_dump(mode="json")
                for item in sorted(self.font_aliases, key=lambda item: item.exact_name)
            ],
            "font_alias_registry_sha256": self.font_alias_registry_sha256,
            "font_profiles": [
                item.model_dump(mode="json")
                for item in sorted(self.font_profiles, key=lambda item: item.profile_id)
            ],
            "font_profile_registry_sha256": self.font_profile_registry_sha256,
            "rule_definitions": [
                item.model_dump(mode="json")
                for item in sorted(self.rule_definitions, key=lambda item: item.rule_id)
            ],
            "feature_schema_versions": sorted(self.feature_schema_versions),
            "overrides": [
                item.model_dump(mode="json")
                for item in sorted(self.overrides, key=lambda item: item.override_id)
            ],
            "default_family_policy_id": self.default_family_policy_id,
            "default_font_profile_id": self.default_font_profile_id,
            "qualified_threshold_set_refs": sorted(self.qualified_threshold_set_refs),
            "policy_evaluation_version": self.policy_evaluation_version,
            "resource_budget_version": self.resource_budget_version,
        }

    @model_validator(mode="after")
    def validate_manifest(self) -> NotationPolicyManifest:
        family_ids = [item.family_id for item in self.family_policies]
        policy_ids = [item.policy_id for item in self.family_policies]
        alias_names = [item.exact_name for item in self.font_aliases]
        if len(family_ids) != len(set(family_ids)) or len(policy_ids) != len(set(policy_ids)):
            raise ValueError("policy manifest family and policy identities must be unique")
        if len(alias_names) != len(set(alias_names)):
            raise ValueError("font aliases must be exact and unique")
        if self.default_family_policy_id not in policy_ids:
            raise ValueError("policy manifest must explicitly contain its default family policy")
        expected_family_digest = _digest([
            item.model_dump(mode="json")
            for item in sorted(self.family_policies, key=lambda item: item.policy_id)
        ])
        expected_font_digest = _digest([
            item.model_dump(mode="json")
            for item in sorted(self.font_aliases, key=lambda item: item.exact_name)
        ])
        if self.construct_family_registry_sha256 != expected_family_digest:
            raise ValueError("construct-family registry digest mismatch")
        if self.font_alias_registry_sha256 != expected_font_digest:
            raise ValueError("font-alias registry digest mismatch")
        if (
            len(self.font_profiles) != 1
            or self.font_profiles[0].profile_id != self.default_font_profile_id
            or self.font_profiles[0].metric_evidence_status != "unavailable"
        ):
            raise ValueError("this increment requires exactly one explicit unavailable default font profile")
        expected_profile_digest = _digest([
            item.model_dump(mode="json")
            for item in sorted(self.font_profiles, key=lambda item: item.profile_id)
        ])
        if self.font_profile_registry_sha256 != expected_profile_digest:
            raise ValueError("font-profile registry digest mismatch")
        if not self.feature_schema_versions or len(set(self.feature_schema_versions)) != len(self.feature_schema_versions):
            raise ValueError("feature schema versions must be nonempty and unique")
        if any(item.feature_schema_version not in self.feature_schema_versions for item in self.rule_definitions):
            raise ValueError("policy rule references an undeclared feature schema")
        if any(item.family_id not in set(family_ids) for item in self.rule_definitions):
            raise ValueError("policy rule references an unknown construct family")
        rule_ids = [item.rule_id for item in self.rule_definitions]
        if len(rule_ids) != len(set(rule_ids)):
            raise ValueError("policy rule identities must be unique")
        if self.overrides:
            raise ValueError("scope overrides require an owner-approved qualified policy increment")
        if self.default_font_profile_id != DEFAULT_FONT_PROFILE_ID:
            raise ValueError("this increment supports only the explicit unverified default font profile")
        if self.font_aliases:
            raise ValueError("font aliases require independently qualified exact font-resource evidence")
        if self.qualified_threshold_set_refs:
            raise ValueError("no threshold set is qualified in this increment")
        if _digest(self.identity_payload()) != self.manifest_sha256:
            raise ValueError("notation policy manifest digest mismatch")
        return self


def default_notation_policy_manifest() -> NotationPolicyManifest:
    """Return the explicit, deterministic evidence-only policy manifest."""
    policies = (
        DefaultMathFamilyPolicy(),
        ScriptMathFamilyPolicy(),
        FractionMathFamilyPolicy(),
        RadicalMathFamilyPolicy(),
        AccentMathFamilyPolicy(),
        LargeOperatorMathFamilyPolicy(),
    )
    family_registry_digest = _digest([
        item.model_dump(mode="json") for item in sorted(policies, key=lambda item: item.policy_id)
    ])
    font_alias_registry_digest = _digest([])
    font_profiles = (DefaultFontFamilyProfile(),)
    font_profile_registry_digest = _digest([
        item.model_dump(mode="json")
        for item in sorted(font_profiles, key=lambda item: item.profile_id)
    ])
    rules = tuple(
        PolicyRuleDefinition(
            rule_id=f"{item.family_id}.evidence_only.v1",
            family_id=item.family_id,
            feature_schema_version="notation-features-1",
        )
        for item in policies
    )
    payload = {
        "manifest_version": "notation-policy-manifest-1",
        "family_policies": [
            item.model_dump(mode="json") for item in sorted(policies, key=lambda item: item.policy_id)
        ],
        "construct_family_registry_sha256": family_registry_digest,
        "font_aliases": [],
        "font_alias_registry_sha256": font_alias_registry_digest,
        "font_profiles": [
            item.model_dump(mode="json") for item in sorted(font_profiles, key=lambda item: item.profile_id)
        ],
        "font_profile_registry_sha256": font_profile_registry_digest,
        "rule_definitions": [
            item.model_dump(mode="json") for item in sorted(rules, key=lambda item: item.rule_id)
        ],
        "feature_schema_versions": ["notation-features-1"],
        "overrides": [],
        "default_family_policy_id": DEFAULT_FAMILY_POLICY_ID,
        "default_font_profile_id": DEFAULT_FONT_PROFILE_ID,
        "qualified_threshold_set_refs": [],
        "policy_evaluation_version": POLICY_RULE_VERSION,
        "resource_budget_version": "notation-budgets-1",
    }
    return NotationPolicyManifest(
        manifest_sha256=_digest(payload),
        family_policies=policies,
        construct_family_registry_sha256=family_registry_digest,
        font_aliases=(),
        font_alias_registry_sha256=font_alias_registry_digest,
        font_profiles=font_profiles,
        font_profile_registry_sha256=font_profile_registry_digest,
        rule_definitions=rules,
    )


class NotationPolicyCohort(BaseModel):
    """Exact owner/line/frame/font cohort; never pools across unknown boundaries."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    cohort_id: str = Field(min_length=64, max_length=64)
    owner_path: tuple[NotationOwnerReference, ...] = Field(min_length=1)
    block_index: int = Field(ge=0)
    line_index: int = Field(ge=0)
    coordinate_space: str = Field(min_length=1)
    writing_mode: int
    writing_direction: tuple[float, float]
    writing_frame_id: str | None = Field(default=None, min_length=64, max_length=64)
    exact_raw_font_face_key: str = Field(min_length=1)
    font_profile_id: str = DEFAULT_FONT_PROFILE_ID
    feature_schema_version: str = "notation-features-1"
    scale_kind: Literal["glyph_height", "em"] = "glyph_height"
    source_observation_ids: tuple[str, ...]

    @model_validator(mode="after")
    def validate_cohort(self) -> NotationPolicyCohort:
        if not self.source_observation_ids or tuple(sorted(set(self.source_observation_ids))) != self.source_observation_ids:
            raise ValueError("policy cohort source IDs must be nonempty, unique and sorted")
        if not all(math.isfinite(value) for value in self.writing_direction):
            raise ValueError("policy cohort writing direction must be finite")
        if _digest({
            "owner_path": [item.model_dump(mode="json") for item in self.owner_path],
            "block_index": self.block_index,
            "line_index": self.line_index,
            "coordinate_space": self.coordinate_space,
            "writing_mode": self.writing_mode,
            "writing_direction": list(self.writing_direction),
            "writing_frame_id": self.writing_frame_id,
            "exact_raw_font_face_key": self.exact_raw_font_face_key,
            "font_profile_id": self.font_profile_id,
            "feature_schema_version": self.feature_schema_version,
            "scale_kind": self.scale_kind,
            "source_observation_ids": list(self.source_observation_ids),
        }) != self.cohort_id:
            raise ValueError("policy cohort identity mismatch")
        return self


class NotationPolicyContext(BaseModel):
    """Immutable binding between page evidence, graph and policy manifest."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    context_digest: str = Field(min_length=64, max_length=64)
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    spatial_map_id: str = Field(min_length=64, max_length=64)
    relationship_graph_id: str = Field(min_length=64, max_length=64)
    manifest_sha256: str = Field(min_length=64, max_length=64)
    capture_profile_id: str
    capture_profile_version: str
    pymupdf_version: str | None = None
    mupdf_version: str | None = None
    cohorts: tuple[NotationPolicyCohort, ...] = ()

    def identity_payload(self) -> dict[str, object]:
        return {
            "archive_id": self.archive_id,
            "source_index_sha256": self.source_index_sha256,
            "page_number": self.page_number,
            "spatial_map_id": self.spatial_map_id,
            "relationship_graph_id": self.relationship_graph_id,
            "manifest_sha256": self.manifest_sha256,
            "capture_profile_id": self.capture_profile_id,
            "capture_profile_version": self.capture_profile_version,
            "pymupdf_version": self.pymupdf_version,
            "mupdf_version": self.mupdf_version,
            "cohorts": [item.model_dump(mode="json") for item in self.cohorts],
        }

    @model_validator(mode="after")
    def validate_context(self) -> NotationPolicyContext:
        if _digest(self.identity_payload()) != self.context_digest:
            raise ValueError("notation policy context digest mismatch")
        if tuple(sorted(self.cohorts, key=lambda item: item.cohort_id)) != self.cohorts:
            raise ValueError("notation policy cohorts must be sorted")
        return self


class ThresholdAdjudicationRecord(BaseModel):
    """Auditable evidence-only outcome; no unqualified threshold is applied."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    record_id: str = Field(min_length=64, max_length=64)
    policy_digest: str = Field(min_length=64, max_length=64)
    rule_id: str = Field(min_length=1)
    source_observation_ids: tuple[str, ...] = ()
    raw_features: dict[str, float | None] = Field(default_factory=dict)
    units: dict[str, str] = Field(default_factory=dict)
    normalized_features: dict[str, float | None] = Field(default_factory=dict)
    scale_source_observation_ids: tuple[str, ...] = ()
    uncertainty_available: bool = False
    font_profile_id: str = DEFAULT_FONT_PROFILE_ID
    metric_evidence_status: Literal["unavailable"] = "unavailable"
    disposition: Literal["evidence_only", "unknown"] = "evidence_only"
    fallback_reason: str | None = None

    @model_validator(mode="after")
    def validate_adjudication(self) -> ThresholdAdjudicationRecord:
        if len(set(self.source_observation_ids)) != len(self.source_observation_ids):
            raise ValueError("adjudication source observations must be unique")
        if len(set(self.scale_source_observation_ids)) != len(self.scale_source_observation_ids):
            raise ValueError("adjudication scale source observations must be unique")
        if any(not key for key in self.units):
            raise ValueError("adjudication feature units must be named")
        if any(
            value is not None and not math.isfinite(value)
            for values in (self.raw_features, self.normalized_features)
            for value in values.values()
        ):
            raise ValueError("adjudication features must be finite or explicitly unavailable")
        if self.disposition == "unknown" and not self.fallback_reason:
            raise ValueError("unknown adjudication requires a fallback reason")
        payload = {
            "policy_digest": self.policy_digest, "rule_id": self.rule_id,
            "source_observation_ids": list(self.source_observation_ids),
            "raw_features": self.raw_features, "units": self.units,
            "normalized_features": self.normalized_features,
            "scale_source_observation_ids": list(self.scale_source_observation_ids),
            "uncertainty_available": self.uncertainty_available,
            "font_profile_id": self.font_profile_id,
            "metric_evidence_status": self.metric_evidence_status,
            "disposition": self.disposition, "fallback_reason": self.fallback_reason,
        }
        if _digest(payload) != self.record_id:
            raise ValueError("threshold adjudication identity mismatch")
        return self


class EffectiveMathPolicy(BaseModel):
    """Candidate-specific policy binding; default behavior remains evidence-only."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    context_digest: str = Field(min_length=64, max_length=64)
    manifest_sha256: str = Field(min_length=64, max_length=64)
    family_policy_id: str = Field(min_length=1)
    family_id: str = Field(min_length=1)
    font_profile_id: str = DEFAULT_FONT_PROFILE_ID
    metric_evidence_status: Literal["unavailable"] = "unavailable"
    decision_mode: Literal["evidence_only"] = "evidence_only"
    rule_ids: tuple[str, ...] = ()
    policy_digest: str = Field(min_length=64, max_length=64)

    def evaluate(
        self,
        rule_id: str,
        observation_ids: tuple[str, ...],
        measured_features: dict[str, float | None],
        *,
        units: dict[str, str] | None = None,
        normalized_features: dict[str, float | None] | None = None,
        scale_source_observation_ids: tuple[str, ...] = (),
        uncertainty_available: bool = False,
    ) -> ThresholdAdjudicationRecord:
        if rule_id not in self.rule_ids:
            raise ValueError(f"unknown notation policy rule: {rule_id}")
        unknown_features = any(value is None for value in measured_features.values())
        disposition = "unknown" if unknown_features else "evidence_only"
        fallback = "required_measurement_unavailable" if unknown_features else None
        payload = {
            "policy_digest": self.policy_digest, "rule_id": rule_id,
            "source_observation_ids": list(observation_ids),
            "raw_features": measured_features, "units": units or {},
            "normalized_features": normalized_features or {},
            "scale_source_observation_ids": list(scale_source_observation_ids),
            "uncertainty_available": uncertainty_available,
            "font_profile_id": self.font_profile_id,
            "metric_evidence_status": self.metric_evidence_status,
            "disposition": disposition, "fallback_reason": fallback,
        }
        return ThresholdAdjudicationRecord(
            record_id=_digest(payload), policy_digest=self.policy_digest,
            rule_id=rule_id, source_observation_ids=observation_ids,
            raw_features=measured_features, units=units or {},
            normalized_features=normalized_features or {},
            scale_source_observation_ids=scale_source_observation_ids,
            uncertainty_available=uncertainty_available,
            font_profile_id=self.font_profile_id,
            disposition=disposition, fallback_reason=fallback,
        )


def build_notation_policy_context(
    spatial_map: PageSpatialMap,
    relationship_graph: NotationRelationshipGraph,
    policy_manifest: NotationPolicyManifest,
) -> NotationPolicyContext:
    """Build exact owner-line-font cohorts without mutating the relationship graph."""
    if (
        spatial_map.archive_id != relationship_graph.archive_id
        or spatial_map.source_index_sha256 != relationship_graph.source_index_sha256
        or spatial_map.page_number != relationship_graph.page_number
        or not relationship_graph.verify_identity()
    ):
        raise ValueError("policy context inputs do not share verified archive/index/page identity")
    NotationPolicyManifest.model_validate(policy_manifest.model_dump(mode="python"))

    attribution = {item.observation_id: item for item in relationship_graph.owner_attributions}
    script_positions = {item.observation_id: item for item in relationship_graph.script_positions}
    observations = {item.observation_id: item for item in spatial_map.observations}
    groups: dict[tuple[object, ...], list[str]] = defaultdict(list)
    for observation_id, position in script_positions.items():
        observation = observations.get(observation_id)
        owner = attribution.get(observation_id)
        if (
            observation is None or owner is None or owner.status != "attributed"
            or not owner.owner_path or any(item.element_type == "page_root" for item in owner.owner_path)
            or len(observation.source_order) < 2
            or position.writing_mode is None
        ):
            continue
        font = observation.attributes.get("rawdict_font_name")
        if not isinstance(font, str) or not font:
            continue
        direction = tuple(position.writing_direction)
        key = (
            owner.owner_path, observation.source_order[0], observation.source_order[1],
            position.coordinate_space, position.writing_mode, direction,
            position.common_writing_frame_id, font,
            DEFAULT_FONT_PROFILE_ID, "notation-features-1", "glyph_height",
        )
        groups[key].append(observation_id)

    cohorts: list[NotationPolicyCohort] = []
    for key, ids in groups.items():
        owner_path, block, line, space, mode, direction, frame_id, font, profile, schema, scale = key
        cohort_payload = {
            "owner_path": [item.model_dump(mode="json") for item in owner_path],
            "block_index": block, "line_index": line, "coordinate_space": space,
            "writing_mode": mode, "writing_direction": list(direction),
            "writing_frame_id": frame_id,
            "exact_raw_font_face_key": font, "font_profile_id": profile,
            "feature_schema_version": schema, "scale_kind": scale,
            "source_observation_ids": sorted(ids),
        }
        cohorts.append(NotationPolicyCohort(
            cohort_id=_digest(cohort_payload), owner_path=owner_path,
            block_index=block, line_index=line, coordinate_space=space,
            writing_mode=mode, writing_direction=direction,
            writing_frame_id=frame_id,
            exact_raw_font_face_key=font, font_profile_id=profile,
            feature_schema_version=schema, scale_kind=scale,
            source_observation_ids=tuple(sorted(ids)),
        ))
    cohorts.sort(key=lambda item: item.cohort_id)
    spatial_id = _digest(spatial_map.model_dump(mode="json"))
    runtime_pairs = {
        (item.glyph_geometry.pymupdf_version, item.glyph_geometry.mupdf_version)
        for item in spatial_map.observations
        if item.glyph_geometry is not None
        and item.glyph_geometry.pymupdf_version is not None
        and item.glyph_geometry.mupdf_version is not None
    }
    if len(runtime_pairs) > 1:
        raise ValueError("spatial map contains conflicting glyph-geometry runtime provenance")
    pymupdf_version, mupdf_version = next(iter(runtime_pairs), (None, None))
    payload = {
        "archive_id": spatial_map.archive_id,
        "source_index_sha256": spatial_map.source_index_sha256,
        "page_number": spatial_map.page_number,
        "spatial_map_id": spatial_id,
        "relationship_graph_id": relationship_graph.graph_id,
        "manifest_sha256": policy_manifest.manifest_sha256,
        "capture_profile_id": spatial_map.capture_profile_id,
        "capture_profile_version": spatial_map.capture_profile_version,
        "pymupdf_version": pymupdf_version,
        "mupdf_version": mupdf_version,
        "cohorts": [item.model_dump(mode="json") for item in cohorts],
    }
    return NotationPolicyContext(
        context_digest=_digest(payload),
        archive_id=spatial_map.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        spatial_map_id=spatial_id,
        relationship_graph_id=relationship_graph.graph_id,
        manifest_sha256=policy_manifest.manifest_sha256,
        capture_profile_id=spatial_map.capture_profile_id,
        capture_profile_version=spatial_map.capture_profile_version,
        pymupdf_version=pymupdf_version,
        mupdf_version=mupdf_version,
        cohorts=tuple(cohorts),
    )


def resolve_effective_math_policy(
    context: NotationPolicyContext,
    policy_manifest: NotationPolicyManifest,
    *,
    structure_family_id: str,
    role_ordered_font_face_keys: tuple[str | None, ...],
    owner_path: tuple[NotationOwnerReference, ...],
    source_reference_digest: str,
) -> EffectiveMathPolicy:
    """Resolve exact family/font declarations; unknowns use explicit evidence-only defaults."""
    if context.manifest_sha256 != policy_manifest.manifest_sha256:
        raise ValueError("policy context was built from a different manifest")
    NotationPolicyManifest.model_validate(policy_manifest.model_dump(mode="python"))
    by_family = {item.family_id: item for item in policy_manifest.family_policies}
    family = by_family.get(structure_family_id) or by_family["default"]
    # This increment has no qualified aliases: every font key resolves to the explicit default.
    if not role_ordered_font_face_keys or any(not item for item in role_ordered_font_face_keys):
        profile_id = policy_manifest.default_font_profile_id
    else:
        exact_aliases = {item.exact_name: item.profile_id for item in policy_manifest.font_aliases}
        resolved = [exact_aliases.get(item) for item in role_ordered_font_face_keys if item is not None]
        profile_id = (
            resolved[0] if resolved and all(item == resolved[0] for item in resolved)
            else policy_manifest.default_font_profile_id
        )
    family_rule_ids = tuple(sorted(
        item.rule_id for item in policy_manifest.rule_definitions
        if item.family_id == family.family_id
    ))
    payload = {
        "context_digest": context.context_digest,
        "manifest_sha256": context.manifest_sha256,
        "family_policy_id": family.policy_id,
        "family_id": family.family_id,
        "font_profile_id": profile_id,
        "owner_path": [item.model_dump(mode="json") for item in owner_path],
        "source_reference_digest": source_reference_digest,
        "metric_evidence_status": "unavailable",
        "decision_mode": "evidence_only",
        "rule_ids": list(family_rule_ids),
    }
    return EffectiveMathPolicy(
        context_digest=context.context_digest,
        manifest_sha256=context.manifest_sha256,
        family_policy_id=family.policy_id,
        family_id=family.family_id,
        font_profile_id=profile_id,
        rule_ids=family_rule_ids,
        policy_digest=_digest(payload),
    )
