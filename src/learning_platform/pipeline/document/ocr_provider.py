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
import os
import pathlib
import tempfile
import threading
from typing import TYPE_CHECKING

from learning_platform.pipeline.document.profile import OCR_MIN_SCORE_FRAC

_LOG = logging.getLogger(__name__)

if TYPE_CHECKING:
    from collections.abc import Callable

_lock = threading.Lock()
_engine = None
_model_alias_dir: tempfile.TemporaryDirectory[str] | None = None


def _canonical_model_path(
    path: str, canonical_stem: str, architecture_text: str | None = None
) -> str:
    """Give RapidOCR's architecture lookup the canonical model filename."""
    source = pathlib.Path(path).expanduser()
    source_stem = source.stem
    target_stem = canonical_stem
    if architecture_text:
        if source_stem in architecture_text:
            target_stem = source_stem
        elif canonical_stem not in architecture_text:
            alternate = (
                canonical_stem.replace("ch_ppocr_", "ch_ptocr_")
                if canonical_stem.startswith("ch_ppocr_")
                else canonical_stem.replace("ch_ptocr_", "ch_ppocr_")
            )
            if alternate in architecture_text:
                target_stem = alternate
    if source_stem == target_stem:
        return str(source)

    global _model_alias_dir
    if _model_alias_dir is None:
        _model_alias_dir = tempfile.TemporaryDirectory(prefix="rapidocr-model-")
    alias = pathlib.Path(_model_alias_dir.name) / f"{target_stem}{source.suffix}"
    if not alias.exists():
        alias.symlink_to(source)
    return str(alias)


def _get_engine():
    global _engine
    if _engine is not None:
        return _engine
    with _lock:
        if _engine is not None:
            return _engine
        from rapidocr import EngineType, RapidOCR
        architecture_text = None
        try:
            architecture_path = (
                pathlib.Path(__import__("rapidocr").__file__).parent
                / "inference_engine/pytorch/networks/arch_config.yaml"
            )
            architecture_text = architecture_path.read_text()
        except (OSError, TypeError):
            pass

        params = {
            "Det.engine_type": EngineType.TORCH,
            "Cls.engine_type": EngineType.TORCH,
            "Rec.engine_type": EngineType.TORCH,
        }
        detector_path = os.environ.get("RAPIDOCR_DET_MODEL_PATH")
        if detector_path:
            params["Det.model_path"] = detector_path
            _LOG.info("pipeline: using RapidOCR detector model from %s", detector_path)
        classifier_path = os.environ.get("RAPIDOCR_CLS_MODEL_PATH")
        if classifier_path:
            classifier_path = _canonical_model_path(
                classifier_path,
                "ch_ppocr_mobile_v2.0_cls_mobile",
                architecture_text,
            )
            params["Cls.model_path"] = classifier_path
            _LOG.info("pipeline: using RapidOCR classifier model from %s", classifier_path)
        recognizer_path = os.environ.get("RAPIDOCR_REC_MODEL_PATH")
        if recognizer_path:
            recognizer_path = _canonical_model_path(
                recognizer_path, "PP-OCRv6_rec_small"
            )
            params["Rec.model_path"] = recognizer_path
            _LOG.info("pipeline: using RapidOCR recognizer model from %s", recognizer_path)
        recognizer_dict_path = os.environ.get("RAPIDOCR_REC_DICT_PATH")
        if recognizer_dict_path:
            params["Rec.rec_keys_path"] = recognizer_dict_path
            _LOG.info(
                "pipeline: using RapidOCR recognizer dictionary from %s",
                recognizer_dict_path,
            )
        _engine = RapidOCR(params=params)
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
        return [
            (text, bbox)
            for text, bbox, _confidence in self.ocr_region_with_confidence(image_bytes)
        ]

    def ocr_region_with_confidence(
        self, image_bytes: bytes
    ) -> list[tuple[str, tuple[float, float, float, float], float | None]]:
        """Return OCR lines with recognizer confidence when supplied."""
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
        lines: list[tuple[str, tuple[float, float, float, float], float | None]] = []
        for poly, text, score in zip(boxes, txts, scores or [1.0] * len(txts), strict=False):
            text = (text or "").strip()
            if not text or (score is not None and float(score) < OCR_MIN_SCORE_FRAC):
                continue
            if self._line_filter is not None and not self._line_filter(text):
                continue
            xs = [float(p[0]) for p in poly]
            ys = [float(p[1]) for p in poly]
            lines.append((text, (min(xs), min(ys), max(xs), max(ys)),
                         float(score) if score is not None else None))
        lines.sort(key=lambda item: (item[1][1], item[1][0]))
        return lines
