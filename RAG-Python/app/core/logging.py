"""Structured JSON logging using Python's built-in logging module only.

No third-party packages required. Uses stdlib: logging, json, traceback, datetime.
"""

import json
import logging
from datetime import UTC, datetime
from typing import ClassVar

from app.core.config import settings


class JsonFormatter(logging.Formatter):
    """Formats every log record as a single-line JSON object.

    Emitted fields per record:
    - timestamp  : ISO-8601 UTC string
    - level      : DEBUG / INFO / WARNING / ERROR / CRITICAL
    - logger     : dotted logger name  (e.g. app.services.rag)
    - message    : the formatted log message
    - environment: from app settings
    - request_id : propagated via LogRecord.request_id if set by middleware
    - session_id : propagated via LogRecord.session_id if set by caller
    - exc_info   : full traceback string, only present when an exception is attached
    - extra      : any other kwargs passed via logger.extra={...}
    """

    # Fields that are already promoted to top-level or are internal noise
    _SKIP_ATTRS: frozenset[str] = frozenset(
        {
            "name",
            "msg",
            "args",
            "levelname",
            "levelno",
            "pathname",
            "filename",
            "module",
            "exc_info",
            "exc_text",
            "stack_info",
            "lineno",
            "funcName",
            "created",
            "msecs",
            "relativeCreated",
            "thread",
            "threadName",
            "processName",
            "process",
            "message",
            "taskName",
        }
    )

    def format(self, record: logging.LogRecord) -> str:
        record.message = record.getMessage()

        log: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.message,
            "environment": settings.environment,
        }

        # Propagate request_id and session_id if set via LogRecord extras
        for field in ("request_id", "session_id"):
            val = getattr(record, field, None)
            if val is not None:
                log[field] = val

        # Attach traceback string if an exception was logged
        if record.exc_info:
            log["exc_info"] = self.formatException(record.exc_info)
        elif record.exc_text:
            log["exc_info"] = record.exc_text

        # Attach any caller-supplied extra fields not in the skip list
        for key, val in record.__dict__.items():
            if key not in self._SKIP_ATTRS and not key.startswith("_"):
                log[key] = val

        return json.dumps(log, default=str)


class RequestContextFilter(logging.Filter):
    """Injects request_id and session_id into log records from a thread-local context.

    The API middleware populates these via the logging module's thread-local
    so that every log emitted during a request automatically carries the trace IDs.
    """

    _context: ClassVar[dict[str, object]] = {}

    @classmethod
    def set(cls, **kwargs: object) -> None:
        """Set context fields to be injected into all subsequent log records."""
        cls._context.update(kwargs)

    @classmethod
    def clear(cls) -> None:
        """Clear context fields (call after request ends)."""
        cls._context.clear()

    def filter(self, record: logging.LogRecord) -> bool:
        for key, val in self._context.items():
            setattr(record, key, val)
        return True


def configure_logging(level: str = "INFO") -> None:
    """Configure structured JSON logging using stdlib only.

    - In local/dev environment: uses a human-friendly colored text format.
    - In test/production: emits single-line JSON objects per log record.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    context_filter = RequestContextFilter()

    if settings.environment == "local":
        # Human-friendly format for local terminal development
        formatter: logging.Formatter = logging.Formatter(
            fmt="%(asctime)s %(levelname)-8s %(name)s  %(message)s" + "%(request_id_suffix)s",
            datefmt="%Y-%m-%dT%H:%M:%S",
        )
        # Patch: inject optional request_id suffix if present on record
        formatter.format = _patched_text_format(formatter)  # type: ignore[method-assign]
    else:
        # Machine-parseable JSON for production / test runners
        formatter = JsonFormatter()

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    handler.addFilter(context_filter)

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(numeric_level)

    # Silence noisy third-party loggers
    for noisy in ("httpx", "httpcore", "watchfiles", "langsmith"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def _patched_text_format(fmt: logging.Formatter):  # type: ignore[return]
    """Return a patched format() that appends request_id when present."""
    original_format = fmt.format

    def patched(record: logging.LogRecord) -> str:
        request_id = getattr(record, "request_id", None)
        session_id = getattr(record, "session_id", None)
        suffix_parts = []
        if request_id:
            suffix_parts.append(f"req={request_id[:8]}")
        if session_id:
            suffix_parts.append(f"session={session_id}")
        record.request_id_suffix = f"  [{', '.join(suffix_parts)}]" if suffix_parts else ""
        return original_format(record)

    return patched
