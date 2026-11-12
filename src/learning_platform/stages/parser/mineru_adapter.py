"""MinerU adapter — wraps OpenDataLab MinerU and converts output to CanonicalDocument.

This adapter does NOT implement parsing internals. It delegates to MinerU's
``MagicData`` pipeline and maps the result into the canonical tree of
``DocumentNode`` instances.

MinerU specializes in academic paper extraction with strong support for
mathematical formulae, tables, and multi-column layouts.
"""

from __future__ import annotations

import logging

from learning_platform.models.document import DocumentEnvelope

_LOG = logging.getLogger(__name__)


class MinerUAdapter:
    """Adapter wrapping OpenDataLab MinerU for use as an ``AbstractParser``.

    Parameters
    ----------
    pipeline_kwargs : dict | None
        Keyword arguments forwarded to the MinerU pipeline constructor.
    """

    def __init__(self, pipeline_kwargs: dict | None = None) -> None:
        self._pipeline_kwargs = pipeline_kwargs or {}
        self._pipeline: object | None = None

    # ── AbstractParser Protocol ───────────────────────────────────────────

    def parse(self, source: str) -> DocumentEnvelope:
        """Convert *source* into a ``DocumentEnvelope`` via MinerU.

        Raises
        ------
        NotImplementedError
            Always — the MinerU integration is not implemented yet.  A
            previous version of this method returned a ``"[MinerU stub]"``
            placeholder document, which silently substituted junk for real
            content; fail-loud is the only safe behavior until wired.
        """
        raise NotImplementedError(
            "MinerUAdapter.parse is not implemented. "
            f"Refusing to fabricate content for {source}."
        )

    def supports(self, source: str) -> bool:
        """Return ``False`` — an unimplemented adapter supports nothing.

        Claiming broad extension support would let a confidence-based
        router prefer this stub over working parsers.
        """
        return False

    def confidence(self, source: str) -> float:
        """Return ``0.0`` — an unimplemented adapter has no confidence."""
        return 0.0

    # ── Internal helpers ──────────────────────────────────────────────────

    def _get_pipeline(self) -> object:
        """Return the MinerU pipeline, creating one if needed.

        When MinerU is installed this method imports and initialises
        ``magic_pdf.data.data_reader_writer.PipeRunner`` (or equivalent).
        The lazy import avoids hard-dependency at module load time.
        """
        if self._pipeline is not None:
            return self._pipeline

        _LOG.info("Initialising MinerU pipeline with kwargs: %s", self._pipeline_kwargs)
        # TODO: import and instantiate the real MinerU pipeline here.
        # Example (when mineru is installed):
        #   from magic_pdf.data.data_reader_writer import PipeRunner
        #   self._pipeline = PipeRunner(**self._pipeline_kwargs)
        raise NotImplementedError(
            "MinerU pipeline integration is not yet implemented. "
            "Install magic-pdf and implement _get_pipeline()."
        )
