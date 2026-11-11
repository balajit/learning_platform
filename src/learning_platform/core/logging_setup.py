import contextvars
import logging
import logging.config
import os
import re
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

import yaml

INTERNAL_CONFIG_DIR = Path(__file__).resolve().parent

# ── Correlation context ───────────────────────────────────
# Carries pipeline_id / document_process_id through async call chains so
# every log record can be correlated without threading IDs through signatures.

_correlation_ctx: contextvars.ContextVar[dict[str, str] | None] = (
    contextvars.ContextVar("lp_correlation", default=None)
)


def _current_fields() -> dict[str, str]:
    """Return a copy of the active correlation fields (never ``None``)."""
    return dict(_correlation_ctx.get() or {})


def set_correlation(**fields: str) -> None:
    """Set correlation fields (e.g. ``pipeline_id=...``) for the current context."""
    current = _current_fields()
    current.update({k: v for k, v in fields.items() if v is not None})
    _correlation_ctx.set(current)


def clear_correlation() -> None:
    """Clear all correlation fields for the current context."""
    _correlation_ctx.set({})


@contextmanager
def correlation_context(**fields: str) -> Generator[None, None, None]:
    """Temporarily set correlation fields, restoring the previous values on exit."""
    previous = _current_fields()
    set_correlation(**fields)
    try:
        yield
    finally:
        _correlation_ctx.set(previous)


class CorrelationFilter(logging.Filter):
    """Inject active correlation fields into every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        for key, value in _current_fields().items():
            if not hasattr(record, key):
                setattr(record, key, value)
        return True


def get_logger(name: str) -> logging.Logger:
    """Return a module logger with correlation support.

    Drop-in replacement for ``logging.getLogger``; records automatically
    carry active correlation fields once ``init_logging`` has attached
    the :class:`CorrelationFilter` to the root handlers.
    """
    return logging.getLogger(name)


def get_external_config_path() -> Path:
    """Resolves config path using priority order:

    1. LOG_CONFIG_PATH env variable
    2. Local/Working Directory config/logging_config.yaml
    3. Bundled internal config/logging_config.yaml
    """
    env_path = os.getenv("LOG_CONFIG_PATH")
    if env_path:
        return Path(env_path)

    cwd = Path.cwd()
    candidate_paths = [
        cwd / "config" / "logging_config.yaml",
        cwd / "learning_platform/config/logging_config.yaml",
        cwd / "logging_config.yaml",
        Path("/etc/learning_platform/config/logging_config.yaml"), # Standard Linux config path
    ]

    for path in candidate_paths:
        if path.exists():
            return path

    return INTERNAL_CONFIG_DIR / "logging_config.yaml"


def init_logging(config_path: str | Path | None = None) -> None:
    """Initializes app-wide logging with dynamic directory and date-stamped file

    names.
    """
    resolved_path = Path(config_path) if config_path else get_external_config_path()

    if resolved_path.exists():
        try:
            with open(resolved_path, encoding="utf-8") as f:
                config = yaml.safe_load(f)

            # 1. Resolve target log directory (defaults to ./logs)
            log_dir_str = os.getenv("LOG_DIR", "logs")
            log_dir = Path(log_dir_str).resolve()
            log_dir.mkdir(parents=True, exist_ok=True)

            # 2. Build date-stamped filename: lp_MMDDYYYY.log
            date_str = datetime.now().strftime("%m%d%Y")
            dynamic_filename = f"lp_{date_str}.log"
            full_log_path = log_dir / dynamic_filename

            # 3. Inject path into all file handlers
            handlers = config.get("handlers", {})
            for handler in handlers.values():
                if "filename" in handler:
                    handler["filename"] = str(full_log_path)

            # 4. Apply configuration
            logging.config.dictConfig(config)
            # Attach correlation fields to root handlers (idempotent)
            _root = logging.getLogger()
            _filter = CorrelationFilter()
            for _handler in _root.handlers:
                if not any(isinstance(f, CorrelationFilter) for f in _handler.filters):
                    _handler.addFilter(_filter)
            logging.info(f"Logging initialized. Output target: {full_log_path}")
            return
        except Exception as e:
            logging.error(f"Failed to load logging config from {resolved_path}: {e}")

    # Fallback if config is unreadable or missing
    logging.basicConfig(level=logging.INFO)
    logging.warning(f"Using basicConfig fallback. Could not load: {resolved_path}")


### To implement a customer file name handler


class CustomSuffixRotatingFileHandler(RotatingFileHandler):
    def rotation_filename(self, default_name: str) -> str:
        """
        Transforms 'lp_08152026.log.1' into 'lp_08152026_1.log'
        """
        # Match 'filename.log.N'
        match = re.match(r"^(.+)\.log\.(\d+)$", default_name)
        if match:
            base_name, seq = match.groups()
            return f"{base_name}_{seq}.log"
        return default_name