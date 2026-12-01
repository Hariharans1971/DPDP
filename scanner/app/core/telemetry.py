"""Sentry-compatible error tracking hooks with strict DPDP PII scrubbing."""

from __future__ import annotations

import logging
from typing import Any

from app.core.config import settings
from app.services.privacy_masking import sanitize_for_llm

logger = logging.getLogger("dpdp_scanner.telemetry")
_SENTRY_INITIALIZED = False


def _scrub_value(value: Any) -> Any:
    if isinstance(value, str):
        return sanitize_for_llm(value)
    if isinstance(value, dict):
        return {k: _scrub_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_scrub_value(item) for item in value]
    return value


def _before_send(event: dict[str, Any], _hint: dict[str, Any]) -> dict[str, Any]:
    """Redact personal data and credentials before dispatching events to Sentry."""
    for key in ("message", "logentry", "extra", "contexts", "tags"):
        if key in event:
            event[key] = _scrub_value(event[key])

    exception_block = event.get("exception")
    if isinstance(exception_block, dict) and isinstance(exception_block.get("values"), list):
        for exc_item in exception_block["values"]:
            if isinstance(exc_item, dict) and isinstance(exc_item.get("value"), str):
                exc_item["value"] = sanitize_for_llm(exc_item["value"])

    # Drop raw request headers/cookies/user PII
    request_block = event.get("request")
    if isinstance(request_block, dict):
        request_block.pop("cookies", None)
        request_block.pop("data", None)
        headers = request_block.get("headers")
        if isinstance(headers, dict):
            for sensitive_hdr in ("authorization", "cookie", "x-scanner-api-key"):
                headers.pop(sensitive_hdr, None)
                headers.pop(sensitive_hdr.title(), None)
    event.pop("user", None)
    return event


def init_error_tracking(*, with_celery: bool = False) -> bool:
    """Initialize Sentry SDK when SENTRY_DSN is configured."""
    global _SENTRY_INITIALIZED
    if _SENTRY_INITIALIZED or not settings.SENTRY_DSN:
        return _SENTRY_INITIALIZED

    try:
        import sentry_sdk
        from sentry_sdk.integrations.fastapi import FastApiIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration

        integrations: list[Any] = [
            FastApiIntegration(),
            LoggingIntegration(level=logging.INFO, event_level=logging.ERROR),
        ]
        if with_celery:
            from sentry_sdk.integrations.celery import CeleryIntegration

            integrations.append(CeleryIntegration())

        sentry_sdk.init(
            dsn=settings.SENTRY_DSN,
            environment=settings.SENTRY_ENVIRONMENT or settings.ENVIRONMENT,
            release=settings.SENTRY_RELEASE,
            traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
            send_default_pii=False,
            before_send=_before_send,
            integrations=integrations,
        )
        _SENTRY_INITIALIZED = True
        logger.info(
            "Sentry error tracking initialized for environment '%s'.",
            settings.SENTRY_ENVIRONMENT or settings.ENVIRONMENT,
        )
        return True
    except ImportError:
        logger.warning(
            "SENTRY_DSN is set but sentry-sdk is not installed; falling back to JSON log hooks."
        )
        return False
    except Exception as exc:
        logger.warning("Failed to initialize Sentry SDK: %s", sanitize_for_llm(str(exc)))
        return False


def capture_exception(exc: Exception, *, extra: dict[str, Any] | None = None) -> None:
    """Capture an exception via Sentry if configured, otherwise log scrubbed telemetry."""
    safe_extra = _scrub_value(extra or {})
    if settings.SENTRY_DSN:
        try:
            import sentry_sdk

            with sentry_sdk.push_scope() as scope:
                for k, v in safe_extra.items():
                    scope.set_extra(str(k), v)
                sentry_sdk.capture_exception(exc)
            return
        except ImportError:
            pass
        except Exception:
            pass

    logger.error(
        "Unhandled exception captured: %s | context=%s",
        sanitize_for_llm(str(exc)),
        safe_extra,
    )
