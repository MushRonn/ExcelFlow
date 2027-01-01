"""Google Gemini AI provider for AutoExcel."""

from __future__ import annotations

from typing import Any, Optional

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None  # type: ignore
    types = None  # type: ignore

from ai.providers.base import AIProvider, AIResponse


class GeminiProvider(AIProvider):
    """Google Gemini provider using the supported google-genai SDK."""

    def __init__(self, api_key: str, model: str = "gemini-1.5-pro", **kwargs: Any) -> None:
        super().__init__(api_key, model, **kwargs)
        if genai is None or types is None:
            raise ImportError("google-genai package not installed. Run: pip install google-genai")
        self._client = genai.Client(api_key=api_key)

    def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> AIResponse:
        """Generate a completion using Gemini."""
        try:
            config = types.GenerateContentConfig(
                max_output_tokens=kwargs.get("max_tokens", 4096),
                temperature=kwargs.get("temperature", 0.3),
                top_p=kwargs.get("top_p", 0.9),
                system_instruction=system_prompt if system_prompt else None,
            )

            response = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=config,
            )

            usage: dict[str, Any] = {}
            usage_meta = getattr(response, "usage_metadata", None)
            if usage_meta is not None:
                usage = {
                    "prompt_tokens": getattr(usage_meta, "prompt_token_count", None),
                    "completion_tokens": getattr(usage_meta, "candidates_token_count", None),
                    "total_tokens": getattr(usage_meta, "total_token_count", None),
                }

            return AIResponse(
                content=response.text or "",
                model=self.model,
                provider="gemini",
                usage=usage,
                success=True,
            )
        except Exception as exc:  # noqa: BLE001
            return AIResponse(
                content="",
                model=self.model,
                provider="gemini",
                success=False,
                error=str(exc),
            )

    def validate_connection(self) -> bool:
        """Validate the Gemini API connection."""
        try:
            response = self.complete("Hello", system_prompt="Respond with 'OK'")
            return response.success
        except Exception:  # noqa: BLE001
            return False

    def get_available_models(self) -> list[str]:
        """Get available Gemini models."""
        return [
            "gemini-1.5-pro",
            "gemini-1.5-flash",
        ]