"""OpenAI-compatible AI provider for AutoExcel."""

from __future__ import annotations

from typing import Any, Optional

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None  # type: ignore

from ai.providers.base import AIProvider, AIResponse


class OpenAIProvider(AIProvider):
    """OpenAI-compatible provider (supports OpenAI API and compatible endpoints)."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4o",
        base_url: Optional[str] = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(api_key, model, **kwargs)
        if OpenAI is None:
            raise ImportError("openai package not installed. Run: pip install openai")
        self._client = OpenAI(api_key=api_key, base_url=base_url)

    def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> AIResponse:
        """Generate a completion using OpenAI."""
        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = self._client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=kwargs.get("max_tokens", 4096),
                temperature=kwargs.get("temperature", 0.3),
                top_p=kwargs.get("top_p", 0.9),
            )

            content = response.choices[0].message.content or ""

            return AIResponse(
                content=content,
                model=self.model,
                provider="openai",
                usage={
                    "input_tokens": response.usage.prompt_tokens,
                    "output_tokens": response.usage.completion_tokens,
                },
                success=True,
            )
        except Exception as exc:  # noqa: BLE001
            return AIResponse(
                content="",
                model=self.model,
                provider="openai",
                success=False,
                error=str(exc),
            )

    def validate_connection(self) -> bool:
        """Validate the OpenAI API connection."""
        try:
            response = self.complete("Hello", system_prompt="Respond with 'OK'")
            return response.success
        except Exception:  # noqa: BLE001
            return False

    def get_available_models(self) -> list[str]:
        """Get available OpenAI models."""
        return [
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-4-turbo",
            "gpt-3.5-turbo",
        ]