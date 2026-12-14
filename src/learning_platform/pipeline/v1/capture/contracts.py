"""Versioned, serializable contracts for V1 capture and page work."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.admission.processing_limits import ProcessingLimits
from learning_platform.pipeline.v1.admission.source_identity import SourceIdentity

FacetStatus = Literal[
    "observed",
    "checked_absent",
    "partial",
    "capture_failed",
    "unsupported",
    "unavailable",
    "not_applicable",
    "not_checked",
]


class CaptureRuntime(BaseModel):
    """Exact runtime versions that participate in capture identity."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    python_version: str = Field(min_length=1)
    pymupdf_version: str = Field(min_length=1)
    mupdf_version: str = Field(min_length=1)


class CaptureProfile(BaseModel):
    """Pinned API and behavior profile for one provider capture."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    profile_id: str = Field(min_length=1)
    profile_version: str = Field(min_length=1)
    api_calls: tuple[str, ...] = ()
    text_flags: tuple[str, ...] = ()
    table_attempts: tuple[str, ...] | None = None
    sort_text: bool = False
    text_page_reuse: bool = False
    normalization_policy: Literal["none"] = "none"
    required_facets: tuple[str, ...] = ()
    optional_facets: tuple[str, ...] = ()
    unsupported_facets: tuple[str, ...] = ()
    execution_mode: Literal["sequential", "process"] = "sequential"
    limits: ProcessingLimits

    @model_validator(mode="after")
    def validate_facet_declarations(self) -> CaptureProfile:
        groups = [
            set(self.required_facets),
            set(self.optional_facets),
            set(self.unsupported_facets),
        ]
        if any(len(group) != len(values) for group, values in zip(
            groups, (self.required_facets, self.optional_facets, self.unsupported_facets)
        )):
            raise ValueError("facet declarations must not contain duplicates")
        if groups[0] & groups[1] or groups[0] & groups[2] or groups[1] & groups[2]:
            raise ValueError("each facet must have exactly one required/optional/unsupported policy")
        if self.profile_version == "4" and self.table_attempts is None:
            raise ValueError("profile-v4 must declare its table attempt policy")
        if self.table_attempts is not None:
            if not self.table_attempts or self.table_attempts[0] != "baseline_default":
                raise ValueError("table capture attempts must include the baseline first")
            if len(set(self.table_attempts)) != len(self.table_attempts):
                raise ValueError("table capture attempts must not contain duplicates")
        if not self.api_calls:
            raise ValueError("capture profile must declare its PyMuPDF API calls")
        if self.execution_mode == "sequential" and self.limits.max_workers != 1:
            raise ValueError("sequential capture requires max_workers=1")
        if self.execution_mode == "sequential" and self.limits.page_chunk_size != 1:
            raise ValueError("sequential capture requires page_chunk_size=1")
        return self

    def capture_identity_configuration(self) -> dict[str, Any]:
        """Return the canonical profile configuration included in capture identity.

        Profile versions 1–3 predate the explicit table-attempt policy. Preserve
        their established identity when that field is unset; newer profiles keep
        the field in identity configuration.
        """
        configuration = self.model_dump(mode="json")
        if self.profile_version in {"1", "2", "3"} and self.table_attempts is None:
            configuration.pop("table_attempts", None)
        return configuration


class PageWorkItem(BaseModel):
    """One physical page's deterministic work identity; page_index is zero-based."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    capture_identity: str = Field(min_length=64, max_length=64)
    source_sha256: str = Field(min_length=64, max_length=64)
    page_index: int = Field(ge=0)
    profile_id: str = Field(min_length=1)
    profile_version: str = Field(min_length=1)
    attempt: int = Field(default=0, ge=0)

    @property
    def page_number(self) -> int:
        """Return the one-based physical page number used by source addresses."""
        return self.page_index + 1

    @property
    def work_id(self) -> str:
        return (
            f"{self.capture_identity}:page:{self.page_index}:"
            f"{self.profile_id}:{self.profile_version}"
        )

    @model_validator(mode="after")
    def validate_digests(self) -> PageWorkItem:
        for name, digest in (
            ("capture_identity", self.capture_identity),
            ("source_sha256", self.source_sha256),
        ):
            if any(character not in "0123456789abcdef" for character in digest):
                raise ValueError(f"{name} must be lowercase hexadecimal")
        return self


class CapturePageOutcome(BaseModel):
    """Exactly one terminal capture outcome for a physical page."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page_index: int = Field(ge=0)
    status: Literal["captured", "failed", "unavailable"]
    extraction_id: str | None = None
    reason: str | None = None


class CapturedFacetOutcome(BaseModel):
    """Explicit result for one declared capture facet."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    facet: str = Field(min_length=1)
    status: FacetStatus
    detail: str | None = None


class PageCaptureResult(BaseModel):
    """Serializable worker output; contains no live PyMuPDF objects."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    work_item: PageWorkItem
    outcome: CapturePageOutcome
    mapper_page: dict[str, Any] | None = None
    raw_observations: dict[str, Any] = Field(default_factory=dict)
    facets: tuple[CapturedFacetOutcome, ...] = ()
    asset_digests: tuple[str, ...] = ()
    failures: tuple[dict[str, Any], ...] = ()

    @model_validator(mode="after")
    def validate_result_identity(self) -> PageCaptureResult:
        if self.outcome.page_index != self.work_item.page_index:
            raise ValueError("page result outcome does not match its work item")
        if self.outcome.status == "captured" and self.mapper_page is None:
            raise ValueError("captured page outcome requires mapper_page observations")
        if self.outcome.status != "captured" and self.mapper_page is not None:
            raise ValueError("failed/unavailable page outcome cannot contain mapper_page observations")
        if len(set(self.asset_digests)) != len(self.asset_digests):
            raise ValueError("page result contains duplicate asset digests")
        return self


class CaptureEvidence(BaseModel):
    """Archive evidence: exact mapper projection input plus full raw provider facts."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    mapper_input: dict[str, Any]
    document_observations: tuple[dict[str, Any], ...] = ()
    page_observations: tuple[dict[str, Any], ...] = ()
    asset_references: tuple[dict[str, Any], ...] = ()
    document_facets: tuple[CapturedFacetOutcome, ...] = ()


def build_page_work_items(
    *,
    capture_identity: str,
    source_identity: SourceIdentity,
    profile: CaptureProfile,
    page_count: int,
) -> tuple[PageWorkItem, ...]:
    """Create one stable work item for every zero-based physical page index."""
    if page_count < 0:
        raise ValueError("page_count must be non-negative")
    if page_count > profile.limits.max_pages:
        raise ValueError(f"page_count exceeds max_pages ({profile.limits.max_pages})")
    return tuple(
        PageWorkItem(
            capture_identity=capture_identity,
            source_sha256=source_identity.sha256,
            page_index=page_index,
            profile_id=profile.profile_id,
            profile_version=profile.profile_version,
        )
        for page_index in range(page_count)
    )
