"""Document-scoped PyMuPDF ownership for V1 capture."""

from __future__ import annotations

import pymupdf

from typing import Any

from learning_platform.models.v1.document import NativeObjectRecord, SourceAddress
from learning_platform.pipeline.v1.admission.source_admission import AdmittedSource
from learning_platform.pipeline.v1.capture.contracts import (
    CaptureProfile,
    CapturedFacetOutcome,
)


class PyMuPDFDocumentSession:
    """Own one live PyMuPDF document handle; never return it in capture results."""

    def __init__(self, source: AdmittedSource, profile: CaptureProfile) -> None:
        self._source = source
        self._profile = profile
        self._document: Any | None = None

    def __enter__(self) -> PyMuPDFDocumentSession:
        self._document = pymupdf.open(str(self._source.path))  # type: ignore[no-untyped-call]
        if bool(getattr(self._document, "needs_pass", False)):
            self._document.close()  # type: ignore[no-untyped-call]
            self._document = None
            raise ValueError("encrypted PDF requires a password; password capture is unsupported")
        page_count = len(self._document)
        if page_count > self._profile.limits.max_pages:
            self.close()
            raise ValueError(
                f"PDF page count exceeds max_pages ({self._profile.limits.max_pages})"
            )
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    @property
    def document(self) -> Any:
        if self._document is None:
            raise RuntimeError("PyMuPDF document session is not open")
        return self._document

    @property
    def page_count(self) -> int:
        return len(self.document)

    @property
    def document_id(self) -> str:
        return f"sha256:{self._source.identity.sha256}"

    @property
    def source_name(self) -> str:
        return self._source.identity.original_filename or self._source.path.name

    def capture_document_facts(
        self,
    ) -> tuple[dict[str, Any], tuple[NativeObjectRecord, ...], tuple[CapturedFacetOutcome, ...]]:
        """Capture metadata and navigation as serializable document-level facts."""
        facets: list[CapturedFacetOutcome] = []
        try:
            metadata = dict(self.document.metadata or {})
            facets.append(CapturedFacetOutcome(
                facet="metadata",
                status="observed" if metadata else "checked_absent",
            ))
        except Exception as exc:
            metadata = {}
            facets.append(CapturedFacetOutcome(
                facet="metadata", status="capture_failed", detail=type(exc).__name__
            ))
        source = SourceAddress(
            provider="pymupdf",
            document_id=self.document_id,
            page_number=None,
            element_type="document_metadata",
            native_position=(),
            stable_id=f"pymupdf:{self.document_id}:document:metadata",
        )
        native_objects: list[NativeObjectRecord] = [
            NativeObjectRecord(
                kind="document_metadata",
                source_address=source,
                payload=metadata,
            )
        ]
        observations: dict[str, Any] = {"metadata": metadata, "navigation": {}}

        try:
            toc = self.document.get_toc(simple=True)
            observations["navigation"]["outline"] = toc
            facets.append(CapturedFacetOutcome(
                facet="navigation",
                status="observed" if toc else "checked_absent",
            ))
            native_objects.append(
                NativeObjectRecord(
                    kind="document_outline",
                    source_address=SourceAddress(
                        provider="pymupdf",
                        document_id=self.document_id,
                        page_number=None,
                        element_type="document_outline",
                        native_position=(),
                        stable_id=f"pymupdf:{self.document_id}:document:outline",
                    ),
                    payload={"entries": toc},
                )
            )
        except Exception as exc:  # provider facet failure remains explicit
            observations["navigation"]["outline_error"] = type(exc).__name__
            facets.append(CapturedFacetOutcome(
                facet="navigation", status="capture_failed", detail=type(exc).__name__
            ))

        get_page_labels = getattr(self.document, "get_page_labels", None)
        if callable(get_page_labels):
            try:
                labels = get_page_labels()
                observations["navigation"]["page_labels"] = labels
                facets.append(CapturedFacetOutcome(
                    facet="page_labels",
                    status="observed" if labels else "checked_absent",
                ))
            except Exception as exc:
                observations["navigation"]["page_labels_error"] = type(exc).__name__
                facets.append(CapturedFacetOutcome(
                    facet="page_labels", status="capture_failed", detail=type(exc).__name__
                ))
        else:
            observations["navigation"]["page_labels_status"] = "unsupported"
            facets.append(CapturedFacetOutcome(facet="page_labels", status="unsupported"))

        return observations, tuple(native_objects), tuple(facets)

    def close(self) -> None:
        if self._document is not None:
            self._document.close()
            self._document = None
