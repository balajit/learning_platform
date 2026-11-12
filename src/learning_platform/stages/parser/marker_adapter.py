"""Marker adapter — wraps VikParuchuri/marker and converts output to CanonicalDocument.

This adapter does NOT implement parsing internals. It delegates to Marker's
``convert_pdf`` (or ``convert_single``) and maps the result into the canonical
tree of ``DocumentNode`` instances.

Marker specializes in fast PDF-to-markdown conversion with good layout
preservation.
"""

from __future__ import annotations

import logging

from learning_platform.models.document import DocumentEnvelope

_LOG = logging.getLogger(__name__)


class MarkerAdapter:
    """Adapter wrapping VikParuchuri/marker for use as an ``AbstractParser``.

    Parameters
    ----------
    marker_config : dict | None
        Configuration forwarded to the Marker conversion function.
    """

    def __init__(self, marker_config: dict | None = None) -> None:
        self._config = marker_config or {}

    # ── AbstractParser Protocol ───────────────────────────────────────────

    def parse(self, source: str) -> DocumentEnvelope:
        """Convert *source* into a ``DocumentEnvelope`` via Marker.

        Raises
        ------
        NotImplementedError
            Always — the Marker integration is not implemented yet.  A
            previous version of this method returned a ``"[Marker stub]"``
            placeholder document, which silently substituted junk for real
            content; fail-loud is the only safe behavior until wired.
        """
        raise NotImplementedError(
            "MarkerAdapter.parse is not implemented. "
            f"Refusing to fabricate content for {source}."
        )

    def supports(self, source: str) -> bool:
        """Return ``False`` — an unimplemented adapter supports nothing.

        Claiming PDF support would let a confidence-based router prefer
        this stub over working parsers.
        """
        return False

    def confidence(self, source: str) -> float:
        """Return ``0.0`` — an unimplemented adapter has no confidence."""
        return 0.0

    # ── Internal helpers ──────────────────────────────────────────────────

    def _run_marker(self, source: str) -> str:
        """Run Marker's conversion and return raw markdown output.

        When Marker is installed this method imports and calls
        ``marker.convert_single`` (or ``marker.convert_pdf``). The lazy
        import avoids hard-dependency at module load time.

        Returns
        -------
        str
            Markdown text produced by Marker.

        Raises
        ------
        NotImplementedError
            If the ``marker`` package is not installed.
        """
        _LOG.info("Running Marker conversion for %s with config: %s", source, self._config)
        # TODO: import and call the real Marker conversion here.
        # Example (when marker is installed):
        #   from marker.convert import convert_pdf
        #   rendered = convert_pdf(source, **self._config)
        #   return rendered.markdown
        raise NotImplementedError(
            "Marker conversion is not yet implemented. "
            "Install marker-py and implement _run_marker()."
        )
