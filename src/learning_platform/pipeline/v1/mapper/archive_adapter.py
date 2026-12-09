"""Verified adapter from the immutable V1 capture archive to mapper input."""

from __future__ import annotations

from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    CaptureObservationDocument,
)


class ArchiveToMapperAdapter:
    """Supply the mapper with the exact typed projection stored in a sealed archive."""

    def to_mapper_input(self, archive: CaptureArchive) -> CaptureObservationDocument:
        archive.verify()
        payload = dict(archive.evidence.mapper_input)
        if payload.get("source_sha256") not in (None, archive.manifest.source_identity.sha256):
            raise ValueError("mapper input source digest differs from capture archive")
        if payload.get("expected_page_count") not in (
            None,
            archive.manifest.expected_page_count,
        ):
            raise ValueError("mapper input page count differs from capture manifest")
        if payload.get("page_outcomes") not in (None, []):
            if payload["page_outcomes"] != [
                {
                    "page_number": item.page_index + 1,
                    "status": item.status,
                    "extraction_id": item.extraction_id,
                    "reason": item.reason,
                }
                for item in archive.manifest.page_outcomes
            ]:
                raise ValueError("mapper input page outcomes differ from capture manifest")

        payload.update(
            {
                "source_sha256": archive.manifest.source_identity.sha256,
                "source_size": archive.manifest.source_identity.size_bytes,
                "archive_id": archive.archive_id,
                "manifest_id": archive.manifest_id,
                "expected_page_count": archive.manifest.expected_page_count,
                "page_outcomes": [
                    {
                        "page_number": item.page_index + 1,
                        "status": item.status,
                        "extraction_id": item.extraction_id,
                        "reason": item.reason,
                    }
                    for item in archive.manifest.page_outcomes
                ],
                "capture_status": (
                    "complete"
                    if all(item.status == "captured" for item in archive.manifest.page_outcomes)
                    else "failed"
                    if all(item.status != "captured" for item in archive.manifest.page_outcomes)
                    else "partial"
                ),
            }
        )
        return CaptureObservationDocument.model_validate(payload)
