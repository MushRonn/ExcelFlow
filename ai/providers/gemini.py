"""Google Gemini AI provider for AutoExcel."""

from __future__ import annotations

from typing import Any, Optional

try:
    import google.generativeai as genai
except ImportError:
    genai = None  # type: ignore

from ai.providers.base import AIProvider, AIResponse


class GeminiProvider(AIProvider):
    """Google Gemini provider."""

    def __init__(self, api_key: str, model: str = "gemini-1.5-pro", **kwargs: Any) -> None:
        super().__init__(api_key, model, **kwargs)
        if genai is None:
            raise ImportError("google-generativeai package not installed. Run: pip install google-generativeai")
        genai.configure(api_key=api_key)
        self._model = genai.GenerativeModel(model)

    def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> AIResponse:
        """Generate a completion using Gemini."""
        try:
            full_prompt = prompt
            if system_prompt:
                full_prompt = f"{system_prompt}\n\n{prompt}"

            generation_config = genai.types.GenerationConfig(
                max_output_tokens=kwargs.get("max_tokens", 4096),
                temperature=kwargs.get("temperature", 0.3),
                top_p=kwargs.get("top_p", 0.9),
            )

            response = self._model.generate_content(
                full_prompt,
                generation_config=generation_config,
            )

            return AIResponse(
                content=response.text,
                model=self.model,
                provider="gemini",
                usage={},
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