"""Verified source admission and processing resource contracts."""

from learning_platform.pipeline.v1.admission.processing_limits import ProcessingLimits
from learning_platform.pipeline.v1.admission.source_admission import (
    AdmittedSource,
    SourceAdmissionError,
    admit_source,
)
from learning_platform.pipeline.v1.admission.source_identity import SourceIdentity

__all__ = [
    "AdmittedSource",
    "ProcessingLimits",
    "SourceAdmissionError",
    "SourceIdentity",
    "admit_source",
]
