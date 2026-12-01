"""Logging formatters and filters ensuring structured JSON output and DPDP PII redaction."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.services.privacy_masking import sanitize_for_llm


class PiiRedactionFilter(logging.Filter):
    """Sanitize log messages and formatted arguments before emission."""

    @staticmethod
    def _sanitize_arg(arg: Any) -> Any:
        if isinstance(arg, str):
            return sanitize_for_llm(arg)
        return arg

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = sanitize_for_llm(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: self._sanitize_arg(v) for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(self._sanitize_arg(v) for v in record.args)
            else:
                record.args = self._sanitize_arg(record.args)
        return True


class JsonLogFormatter(logging.Formatter):
    """Emit structured single-line JSON log records with PII redaction."""

    def format(self, record: logging.LogRecord) -> str:
        message = sanitize_for_llm(record.getMessage())
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "service": "dpdp-ready-scanner",
            "environment": settings.ENVIRONMENT,
            "message": message,
        }
        if record.exc_info:
            payload["exception"] = sanitize_for_llm(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    """Configure root logging with JSON/text formatter and PII redaction filter."""
    log_level = logging.DEBUG if (settings.DEBUG and settings.ENVIRONMENT == "development") else getattr(
        logging, settings.LOG_LEVEL.upper(), logging.INFO
    )
    redaction_filter = PiiRedactionFilter()

    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(redaction_filter)
    if settings.effective_log_format == "json":
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        )

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level)
    root_logger.addFilter(redaction_filter)
