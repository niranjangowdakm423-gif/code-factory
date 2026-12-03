"""Provider-agnostic OpenAI-compatible LLM client with free-tier rate-limit resilience."""

from __future__ import annotations

import json
import random
import re
import time
from dataclasses import dataclass, field
from typing import Any

from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    OpenAI,
    RateLimitError,
)
from rich.console import Console

from task_factory.config import FactoryConfig

console = Console()


@dataclass
class LLMUsageStats:
    provider: str
    model: str
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0


class LLMClient:
    """Thin wrapper around OpenAI-compatible chat completions for free-tier APIs."""

    def __init__(self, config: FactoryConfig) -> None:
        provider, model, base_url, api_key, extra_headers = config.resolve_llm()
        self.provider = provider
        self.model = model
        self.temperature = config.temperature
        self.request_delay_sec = config.request_delay_sec
        self.stats = LLMUsageStats(provider=provider, model=model)
        self._last_call_ts = 0.0
        self._client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            default_headers=extra_headers or None,
            timeout=120.0,
        )

    def _throttle(self) -> None:
        if self.request_delay_sec <= 0:
            return
        elapsed = time.monotonic() - self._last_call_ts
        if elapsed < self.request_delay_sec:
            time.sleep(self.request_delay_sec - elapsed)

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        max_tokens: int = 8192,
        json_mode: bool = False,
        max_retries: int = 6,
    ) -> str:
        """Send a chat completion request with exponential backoff for 429/5xx."""
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        last_err: Exception | None = None
        for attempt in range(1, max_retries + 1):
            self._throttle()
            try:
                self._last_call_ts = time.monotonic()
                response = self._client.chat.completions.create(**kwargs)
                self.stats.calls += 1
                if response.usage:
                    self.stats.prompt_tokens += response.usage.prompt_tokens or 0
                    self.stats.completion_tokens += response.usage.completion_tokens or 0
                content = response.choices[0].message.content or ""
                return content.strip()
            except (RateLimitError, APITimeoutError, APIConnectionError) as exc:
                last_err = exc
                backoff = min(60.0, (2.0**attempt) + random.uniform(0.5, 2.0))
                console.print(
                    f"[yellow]LLM {type(exc).__name__} (attempt {attempt}/{max_retries}); "
                    f"retrying in {backoff:.1f}s...[/yellow]"
                )
                time.sleep(backoff)
            except APIStatusError as exc:
                last_err = exc
                # Some free models reject response_format=json_object; fall back cleanly.
                if json_mode and exc.status_code == 400 and "response_format" in kwargs:
                    kwargs.pop("response_format", None)
                    continue
                if exc.status_code in {429, 500, 502, 503, 504}:
                    backoff = min(60.0, (2.0**attempt) + random.uniform(0.5, 2.0))
                    console.print(
                        f"[yellow]LLM HTTP {exc.status_code} (attempt {attempt}/{max_retries}); "
                        f"retrying in {backoff:.1f}s...[/yellow]"
                    )
                    time.sleep(backoff)
                    continue
                raise

        raise RuntimeError(f"LLM request failed after {max_retries} attempts: {last_err}")

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        max_tokens: int = 8192,
        parse_retries: int = 2,
    ) -> dict[str, Any]:
        """Request JSON output and parse robustly even if wrapped in code fences."""
        last_err: Exception | None = None
        for attempt in range(parse_retries + 1):
            raw = self.chat(
                system_prompt,
                user_prompt,
                temperature=temperature,
                max_tokens=max_tokens,
                json_mode=True,
            )
            try:
                return extract_json_object(raw)
            except (ValueError, json.JSONDecodeError) as exc:
                last_err = exc
                if attempt < parse_retries:
                    console.print(
                        f"[yellow]Malformed JSON from LLM (attempt {attempt + 1}/{parse_retries + 1}); retrying...[/yellow]"
                    )
        raise ValueError(f"Failed to parse valid JSON after {parse_retries + 1} attempts: {last_err}")


def extract_json_object(text: str) -> dict[str, Any]:
    """Extract a JSON object from raw LLM text (handles markdown code fences)."""
    cleaned = text.strip()

    # Strip ```json ... ``` fences if present
    fence_match = re.search(r"```(?:json)?\s*\n(.*?)\n```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: locate outermost {...}
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        parsed = json.loads(cleaned[start : end + 1])
        if isinstance(parsed, dict):
            return parsed

    raise ValueError(f"Failed to parse JSON object from LLM response:\n{text[:500]}")
