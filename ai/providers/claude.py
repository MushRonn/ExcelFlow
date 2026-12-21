"""Anthropic Claude AI provider for AutoExcel."""

from __future__ import annotations

from typing import Any, Optional

try:
    import anthropic
except ImportError:
    anthropic = None  # type: ignore

from ai.providers.base import AIProvider, AIResponse


class ClaudeProvider(AIProvider):
    """Anthropic Claude provider."""

    def __init__(self, api_key: str, model: str = "claude-3-5-sonnet-20241022", **kwargs: Any) -> None:
        super().__init__(api_key, model, **kwargs)
        if anthropic is None:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")
        self._client = anthropic.Anthropic(api_key=api_key)

    def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> AIResponse:
        """Generate a completion using Claude."""
        try:
            messages = [{"role": "user", "content": prompt}]
            system = system_prompt or ""

            response = self._client.messages.create(
                model=self.model,
                max_tokens=kwargs.get("max_tokens", 4096),
                temperature=kwargs.get("temperature", 0.3),
                system=system,
                messages=messages,
            )

            content = ""
            for block in response.content:
                if hasattr(block, "text"):
                    content += block.text

            return AIResponse(
                content=content,
                model=self.model,
                provider="anthropic",
                usage={
                    "input_tokens": response.usage.input_tokens,
                    "output_tokens": response.usage.output_tokens,
                },
                success=True,
            )
        except Exception as exc:  # noqa: BLE001
            return AIResponse(
                content="",
                model=self.model,
                provider="anthropic",
                success=False,
                error=str(exc),
            )

    def validate_connection(self) -> bool:
        """Validate the Claude API connection."""
        try:
            response = self.complete("Hello", system_prompt="Respond with 'OK'")
            return response.success
        except Exception:  # noqa: BLE001
            return False

    def get_available_models(self) -> list[str]:
        """Get available Claude models."""
        return [
            "claude-3-5-sonnet-20241022",
            "claude-3-5-haiku-20241022",
            "claude-3-opus-20240229",
        ]