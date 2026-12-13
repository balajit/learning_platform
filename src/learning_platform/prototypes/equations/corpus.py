"""Load and validate the curated, versioned equation corpus."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from learning_platform.prototypes.equations.models import EquationCorpus


def load_corpus(path: Path) -> EquationCorpus:
    """Load corpus JSON and enforce stable identifiers and typed records."""
    if path.suffix == ".gz":
        payload = json.loads(gzip.decompress(path.read_bytes()))
    else:
        payload = json.loads(path.read_text(encoding="utf-8"))
    return EquationCorpus.model_validate(payload)
