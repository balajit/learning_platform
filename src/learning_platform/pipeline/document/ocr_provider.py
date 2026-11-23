"""Document pipeline OCR provider — torch-backed RapidOCR.

Fenced behind the ``OcrProvider`` protocol in ``detect.py``: the stage calls
``ocr_region``; this module owns engine construction. Torch backend (not
onnxruntime) because the deployed venv has torch but no onnxruntime, and the
models download on first use.

The engine is a process-wide lazy singleton (model load is seconds; per-page
construction would be prohibitive). RapidOCR is thread-safe for inference
after construction; a lock guards the one-time init only.

The provider is content-agnostic: it returns what the recognizer saw. Any
document-specific line policy (language expectations, junk filters) is an
injected ``line_filter`` predicate owned by the caller — never baked in here.
"""

from __future__ import annotations

import io
import logging
import threading
from typing import Callable

from learning_platform.pipeline.document.profile import OCR_MIN_SCORE_FRAC

_LOG = logging.getLogger(__name__)

_lock = threading.Lock()
_engine = None


def _get_engine():
    global _engine
    if _engine is not None:
        return _engine
    with _lock:
        if _engine is not None:
            return _engine
        from rapidocr import EngineType, RapidOCR

        _engine = RapidOCR(params={
            "Det.engine_type": EngineType.TORCH,
            "Cls.engine_type": EngineType.TORCH,
            "Rec.engine_type": EngineType.TORCH,
        })
        _LOG.info("pipeline: RapidOCR torch engine initialized")
        return _engine


class TorchRapidOcrProvider:
    """Default ``OcrProvider``: RapidOCR over the torch backend.

    ``line_filter`` is an optional keep-line predicate ``(text) -> bool``.
    ``None`` (default) keeps everything the recognizer returned.
    """

    def __init__(self, line_filter: Callable[[str], bool] | None = None) -> None:
        self._line_filter = line_filter

    def ocr_region(
        self, image_bytes: bytes
    ) -> list[tuple[str, tuple[float, float, float, float]]]:
        """OCR a PNG/JPEG region; return (text, bbox) lines in image pixels."""
        import numpy as np
        from PIL import Image

        engine = _get_engine()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        arr = np.asarray(img)
        out = engine(arr)
        boxes = getattr(out, "boxes", None)
        txts = getattr(out, "txts", None)
        scores = getattr(out, "scores", None)
        n = len(boxes) if boxes is not None else 0
        if n == 0 or not txts:
            return []
        lines: list[tuple[str, tuple[float, float, float, float]]] = []
        for poly, text, score in zip(boxes, txts, scores or [1.0] * len(txts)):
            text = (text or "").strip()
            if not text or (score is not None and float(score) < OCR_MIN_SCORE_FRAC):
                continue
            if self._line_filter is not None and not self._line_filter(text):
                continue
            xs = [float(p[0]) for p in poly]
            ys = [float(p[1]) for p in poly]
            lines.append((text, (min(xs), min(ys), max(xs), max(ys))))
        lines.sort(key=lambda item: (item[1][1], item[1][0]))
        return lines
