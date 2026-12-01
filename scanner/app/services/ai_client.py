from __future__ import annotations

import asyncio
import json
import math
import time
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import status

from app.core.config import Settings, get_settings
from app.core.errors import AppError

_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})


def estimate_tokens(text: str) -> int:
    """Rough deterministic token estimate (~4 chars/token) for pre-flight limit checks."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def estimate_cost_usd(
    prompt_tokens: int, completion_tokens: int, settings: Settings
) -> float:
    """Calculate estimated USD cost using configurable token rates."""
    cost = (prompt_tokens / 1000.0) * settings.AI_INPUT_COST_PER_1K_USD + (
        completion_tokens / 1000.0
    ) * settings.AI_OUTPUT_COST_PER_1K_USD
    return round(cost, 6)


def strip_json_fences(raw_text: str) -> str:
    """Remove optional Markdown ```json fences around an LLM JSON response."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return cleaned


@dataclass(frozen=True)
class LlmCompletionResult:
    """Structured outcome from an OpenAI-compatible chat completion call."""

    content: str
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    latency_ms: int


class OpenAICompatibleClient:
    """Provider-agnostic OpenAI-compatible async chat completion client."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def complete(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        expect_json: bool = True,
    ) -> LlmCompletionResult:
        """Execute chat completion with token limits, timeout handling, and retry backoff."""
        if not self.settings.AI_API_KEY:
            raise AppError(
                message="AI assistant provider is not configured (missing AI_API_KEY).",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        # Enforce input token cap
        max_prompt_tokens = self.settings.AI_MAX_INPUT_TOKENS
        sys_tokens = estimate_tokens(system_prompt)
        avail_user_tokens = max(200, max_prompt_tokens - sys_tokens)
        max_user_chars = avail_user_tokens * 4
        bounded_user_prompt = (
            user_prompt[:max_user_chars]
            if len(user_prompt) > max_user_chars
            else user_prompt
        )

        url = f"{self.settings.AI_API_BASE_URL.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.AI_API_KEY}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.settings.AI_MODEL,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": bounded_user_prompt},
            ],
            "max_tokens": self.settings.AI_MAX_OUTPUT_TOKENS,
            "temperature": self.settings.AI_TEMPERATURE,
        }
        if expect_json:
            payload["response_format"] = {"type": "json_object"}

        timeout = httpx.Timeout(self.settings.AI_TIMEOUT_SECONDS)
        started = time.perf_counter()
        last_error: Exception | None = None

        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(self.settings.AI_MAX_RETRIES + 1):
                try:
                    response = await client.post(url, headers=headers, json=payload)
                    if response.status_code in _RETRYABLE_STATUS_CODES:
                        last_error = AppError(
                            message=f"AI provider returned HTTP {response.status_code}.",
                            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        )
                        if attempt < self.settings.AI_MAX_RETRIES:
                            await asyncio.sleep(0.25 * (2**attempt))
                            continue
                        raise last_error

                    if response.status_code >= 400:
                        raise AppError(
                            message=f"AI provider rejected request (HTTP {response.status_code}).",
                            status_code=status.HTTP_502_BAD_GATEWAY,
                        )

                    body = response.json()
                    choices = body.get("choices") or []
                    if not choices:
                        raise AppError(
                            message="AI provider returned an empty response.",
                            status_code=status.HTTP_502_BAD_GATEWAY,
                        )

                    content = str(choices[0].get("message", {}).get("content") or "").strip()
                    if not content:
                        raise AppError(
                            message="AI provider returned empty message content.",
                            status_code=status.HTTP_502_BAD_GATEWAY,
                        )

                    usage = body.get("usage") or {}
                    prompt_tokens = int(
                        usage.get("prompt_tokens")
                        or estimate_tokens(system_prompt + bounded_user_prompt)
                    )
                    completion_tokens = int(
                        usage.get("completion_tokens") or estimate_tokens(content)
                    )
                    total_tokens = int(
                        usage.get("total_tokens") or (prompt_tokens + completion_tokens)
                    )
                    model_name = str(body.get("model") or self.settings.AI_MODEL)
                    latency_ms = int((time.perf_counter() - started) * 1000)

                    return LlmCompletionResult(
                        content=content,
                        model_name=model_name,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                        estimated_cost_usd=estimate_cost_usd(
                            prompt_tokens, completion_tokens, self.settings
                        ),
                        latency_ms=latency_ms,
                    )
                except httpx.TimeoutException as exc:
                    last_error = exc
                    if attempt < self.settings.AI_MAX_RETRIES:
                        await asyncio.sleep(0.25 * (2**attempt))
                        continue
                    raise AppError(
                        message="AI assistant request timed out. Please try again.",
                        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    ) from exc
                except httpx.TransportError as exc:
                    last_error = exc
                    if attempt < self.settings.AI_MAX_RETRIES:
                        await asyncio.sleep(0.25 * (2**attempt))
                        continue
                    raise AppError(
                        message="Unable to reach AI assistant provider.",
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    ) from exc

        raise AppError(
            message=f"AI assistant request failed: {last_error}",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    @staticmethod
    def parse_json_content(raw: str) -> dict[str, Any]:
        """Parse JSON payload returned by the model cleanly."""
        cleaned = strip_json_fences(raw)
        data = json.loads(cleaned)
        if not isinstance(data, dict):
            raise ValueError("LLM response JSON root must be an object.")
        return data
