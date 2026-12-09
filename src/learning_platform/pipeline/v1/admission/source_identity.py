"""Stable identity for the exact source bytes admitted to a V1 capture run."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SourceIdentity(BaseModel):
    """Identity of source bytes, independent of path or caller-provided filename."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    sha256: str = Field(min_length=64, max_length=64)
    size_bytes: int = Field(ge=0)
    original_filename: str | None = None

    @model_validator(mode="after")
    def validate_digest(self) -> "SourceIdentity":
        if any(character not in "0123456789abcdef" for character in self.sha256):
            raise ValueError("sha256 must be a lowercase hexadecimal digest")
        return self

    def capture_identity(
        self,
        *,
        capture_schema_version: str,
        capture_profile_id: str,
        capture_profile_version: str,
        pymupdf_version: str,
        mupdf_version: str,
        python_version: str,
        configuration: dict[str, Any],
    ) -> str:
        """Return the deterministic identity for a source/profile/runtime tuple."""
        if not all(
            (
                capture_schema_version,
                capture_profile_id,
                capture_profile_version,
                pymupdf_version,
                mupdf_version,
                python_version,
            )
        ):
            raise ValueError("capture schema, profile and runtime versions are required")
        identity = {
            "source_sha256": self.sha256,
            "source_size_bytes": self.size_bytes,
            "capture_schema_version": capture_schema_version,
            "capture_profile_id": capture_profile_id,
            "capture_profile_version": capture_profile_version,
            "pymupdf_version": pymupdf_version,
            "mupdf_version": mupdf_version,
            "python_version": python_version,
            "configuration": configuration,
        }
        canonical = json.dumps(
            identity,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        return hashlib.sha256(canonical).hexdigest()
