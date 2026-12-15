"""Pinned PyMuPDF capture profile and runtime discovery."""

from __future__ import annotations

import platform

from learning_platform.pipeline.v1.admission.processing_limits import ProcessingLimits
from learning_platform.pipeline.v1.capture.contracts import CaptureProfile, CaptureRuntime
from learning_platform.pipeline.v1.capture.pymupdf.table_capture import TABLE_ATTEMPT_NAMES


def pymupdf_runtime() -> CaptureRuntime:
    """Return exact Python, PyMuPDF binding and MuPDF engine versions."""
    import pymupdf

    binding = getattr(pymupdf, "VersionBind", None) or getattr(pymupdf, "__version__", None)
    engine = getattr(pymupdf, "VersionFitz", None)
    if not binding or not engine:
        raise RuntimeError("PyMuPDF and MuPDF runtime versions are unavailable")
    return CaptureRuntime(
        python_version=platform.python_version(),
        pymupdf_version=str(binding),
        mupdf_version=str(engine),
    )


def create_pymupdf_capture_profile(
    limits: ProcessingLimits,
    *,
    execution_mode: str = "sequential",
    table_attempts: tuple[str, ...] = ("baseline_default",),
) -> CaptureProfile:
    """Create the native-evidence profile for the installed pinned runtime.

    Raw text is captured unsorted and without normalization. Geometric sorting
    and normalized text are derived views and are not part of this profile.
    """
    import pymupdf

    if not table_attempts or table_attempts[0] != "baseline_default":
        raise ValueError("table attempts must include baseline_default first")
    if len(set(table_attempts)) != len(table_attempts):
        raise ValueError("table attempt names must be unique")
    unknown_attempts = [name for name in table_attempts if name not in TABLE_ATTEMPT_NAMES]
    if unknown_attempts:
        raise ValueError(f"unsupported table attempt names: {', '.join(unknown_attempts)}")

    if execution_mode != "sequential":
        raise ValueError(
            "only sequential capture is enabled until the P1 execution-mode benchmark qualifies parallelism"
        )
    required_flags = (
        "TEXT_PRESERVE_WHITESPACE",
        "TEXT_PRESERVE_LIGATURES",
        "TEXT_PRESERVE_IMAGES",
    )
    missing = [name for name in required_flags if not hasattr(pymupdf, name)]
    if missing:
        raise RuntimeError(f"pinned PyMuPDF runtime lacks required text flags: {', '.join(missing)}")
    text_flags = tuple(required_flags)

    return CaptureProfile(
        profile_id="pymupdf-native",
        profile_version="6",
        api_calls=(
            "Document.metadata",
            "Document.get_toc",
            "Document.get_page_labels",
            "Page.rect",
            "Page.mediabox",
            "Page.cropbox",
            "Page.rotation",
            "Page.get_text(rawdict, sort=False)",
            "Document.to_chunks(use_ocr=False) -> Chunk.metadata.lists/types",
            "Page.get_images(full=True)",
            "Document.extract_image(xref)",
            "Page.get_drawings(extended=True)",
            "Page.get_links",
            "Page.annots",
            "Page.widgets",
            "Page.get_texttrace",
            "Page.get_bboxlog(layers=True)",
            f"Page.find_tables() [attempts: {', '.join(table_attempts)}]",
        ),
        text_flags=text_flags,
        table_attempts=table_attempts,
        sort_text=False,
        text_page_reuse=False,
        normalization_policy="none",
        required_facets=("geometry", "text"),
        optional_facets=(
            "layout_lists",
            "metadata",
            "navigation",
            "page_labels",
            "images",
            "drawings",
            "links",
            "annotations",
            "widgets",
            "texttrace",
            "bboxlog",
            "tables",
        ),
        unsupported_facets=("ocr",),
        execution_mode="sequential",
        limits=limits,
    )
