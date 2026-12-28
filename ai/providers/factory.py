"""AI provider factory and registry for AutoExcel."""

from __future__ import annotations

from typing import Optional

from ai.providers.base import AIProvider
from ai.providers.claude import ClaudeProvider
from ai.providers.gemini import GeminiProvider
from ai.providers.kilo import KiloProvider
from ai.providers.openai_provider import OpenAIProvider

from config import (
    ANTHROPIC_API_KEY,
    GEMINI_API_KEY,
    OPENAI_API_KEY,
    DEFAULT_PROVIDER,
    DEFAULT_MODEL_CLAUDE,
    DEFAULT_MODEL_GEMINI,
    DEFAULT_MODEL_KILO,
    DEFAULT_MODEL_OPENAI,
    KILO_API_KEY,
)


class ProviderFactory:
    """Factory for creating AI provider instances."""

    _providers = {
        "anthropic": ClaudeProvider,
        "gemini": GeminiProvider,
        "kilo": KiloProvider,
        "openai": OpenAIProvider,
    }

    _api_keys = {
        "anthropic": ANTHROPIC_API_KEY,
        "gemini": GEMINI_API_KEY,
        "kilo": KILO_API_KEY,
        "openai": OPENAI_API_KEY,
    }

    _default_models = {
        "anthropic": DEFAULT_MODEL_CLAUDE,
        "gemini": DEFAULT_MODEL_GEMINI,
        "kilo": DEFAULT_MODEL_KILO,
        "openai": DEFAULT_MODEL_OPENAI,
    }

    @classmethod
    def create_provider(
        cls,
        provider_name: str,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
    ) -> AIProvider:
        """Create an AI provider instance."""
        provider_name = provider_name.lower()

        if provider_name not in cls._providers:
            raise ValueError(f"Unknown provider: {provider_name}. Available: {list(cls._providers.keys())}")

        provider_class = cls._providers[provider_name]

        if api_key is None:
            api_key = cls._api_keys.get(provider_name, "")

        # Kilo uses OAuth tokens instead of static API keys, so it does not
        # require an api_key to be configured upfront.
        if not api_key and provider_name != "kilo":
            raise ValueError(
                f"No API key available for {provider_name}. "
                f"Set the appropriate environment variable."
            )

        if model is None:
            model = cls._default_models.get(provider_name)

        return provider_class(api_key=api_key or "", model=model)

    @classmethod
    def get_available_providers(cls) -> list[str]:
        """Get list of available provider names."""
        return list(cls._providers.keys())

    @classmethod
    def validate_provider(cls, provider_name: str) -> tuple[bool, str]:
        """Validate that a provider can be configured.

        Returns (is_valid, message).
        """
        provider_name = provider_name.lower()
        if provider_name not in cls._providers:
            return False, f"Unknown provider: {provider_name}"

        # Kilo uses OAuth tokens instead of static API keys.
        if provider_name == "kilo":
            return True, "OK"

        api_key = cls._api_keys.get(provider_name, "")
        if not api_key:
            return False, f"No API key configured for {provider_name}"

        return True, "OK"