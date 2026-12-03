"""Configuration and free-tier LLM provider presets."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

TARGET_REPO_URL = "https://github.com/pallets/click.git"
TARGET_REPO_NAME = "pallets/click"
TARGET_REPO_LICENSE = "BSD-3-Clause"
DEFAULT_BASE_TAG = "8.5.1"
DEFAULT_BASE_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"


@dataclass(frozen=True)
class ProviderPreset:
    name: str
    base_url: str
    default_model: str
    api_key_env: str
    extra_headers: dict[str, str] | None = None


PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "gemini": ProviderPreset(
        name="gemini",
        base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        default_model="gemini-3.5-flash-lite",
        api_key_env="GEMINI_API_KEY",
    ),
    "groq": ProviderPreset(
        name="groq",
        base_url="https://api.groq.com/openai/v1",
        default_model="llama-3.3-70b-versatile",
        api_key_env="GROQ_API_KEY",
    ),
    "openrouter": ProviderPreset(
        name="openrouter",
        base_url="https://openrouter.ai/api/v1",
        default_model="qwen/qwen3-coder:free",
        api_key_env="OPENROUTER_API_KEY",
        extra_headers={
            "HTTP-Referer": "https://github.com/pallets/click",
            "X-Title": "Innodata Click Task Factory",
        },
    ),
}


@dataclass
class FactoryConfig:
    repo_url: str = TARGET_REPO_URL
    repo_name: str = TARGET_REPO_NAME
    repo_license: str = TARGET_REPO_LICENSE
    base_tag: str = DEFAULT_BASE_TAG
    base_commit: str = DEFAULT_BASE_COMMIT
    repo_dir: Path = Path("repos/click")
    output_dir: Path = Path("outputs")
    num_tasks: int = 5
    max_repair_attempts: int = 3
    max_mutants_per_task: int = 5
    llm_provider: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    llm_api_key: str = ""
    temperature: float = 0.2
    request_delay_sec: float = 1.5

    def resolve_llm(self) -> tuple[str, str, str, str, dict[str, str]]:
        """Resolve (provider, model, base_url, api_key, extra_headers)."""
        provider = (self.llm_provider or os.getenv("LLM_PROVIDER", "")).strip().lower()

        if not provider:
            for candidate, preset in PROVIDER_PRESETS.items():
                if os.getenv(preset.api_key_env):
                    provider = candidate
                    break
            if not provider and os.getenv("LLM_API_KEY"):
                provider = "custom"
            if not provider:
                provider = "gemini"

        if provider == "custom":
            base_url = self.llm_base_url or os.getenv("LLM_BASE_URL", "")
            api_key = self.llm_api_key or os.getenv("LLM_API_KEY", "")
            model = self.llm_model or os.getenv("LLM_MODEL", "")
            if not base_url or not model:
                raise ValueError(
                    "LLM_PROVIDER=custom requires LLM_BASE_URL and LLM_MODEL to be set."
                )
            return provider, model, base_url, api_key or "not-needed", {}

        if provider not in PROVIDER_PRESETS:
            supported = ", ".join([*PROVIDER_PRESETS.keys(), "custom"])
            raise ValueError(
                f"Unsupported LLM_PROVIDER={provider!r}. Supported: {supported}"
            )

        preset = PROVIDER_PRESETS[provider]
        api_key = (
            self.llm_api_key
            or os.getenv(preset.api_key_env, "")
            or os.getenv("LLM_API_KEY", "")
        )
        if not api_key:
            raise ValueError(
                f"Missing API key for provider '{provider}'. "
                f"Set {preset.api_key_env} in your environment or .env file."
            )

        model = self.llm_model or os.getenv("LLM_MODEL", "") or preset.default_model
        base_url = self.llm_base_url or os.getenv("LLM_BASE_URL", "") or preset.base_url
        return provider, model, base_url, api_key, dict(preset.extra_headers or {})
