"""Kilo Code AI provider for AutoExcel.

Implements the AIProvider interface using the Kilo AI Gateway API
with OAuth 2.1 authentication (PKCE, loopback callback, token rotation).

Follows https://kilo.ai/docs/gateway exactly.
"""

from __future__ import annotations

from typing import Any, Optional

from ai.providers.base import AIProvider, AIResponse

from safety.kilo_oauth import KiloOAuthClient
from safety.kilo_gateway import KiloGatewayClient


class KiloProvider(AIProvider):
    """Kilo Code AI provider via the Kilo AI Gateway."""

    def __init__(self, api_key: str = "", model: str = "", **kwargs: Any) -> None:
        # Kilo uses OAuth tokens, not static API keys. api_key is accepted
        # for interface compatibility but ignored.
        super().__init__(api_key or "", model or "kilo-auto/kilo-claude-sonnet-4", **kwargs)

        self.oauth_client = KiloOAuthClient()
        self.gateway_client = KiloGatewayClient(self.oauth_client)
        self._connection_validated = False

    def complete(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        **kwargs: Any,
    ) -> AIResponse:
        """Generate a completion using the Kilo AI Gateway."""
        try:
            messages: list[dict[str, str]] = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            model = kwargs.get("model", self.model)
            max_tokens = kwargs.get("max_tokens", 4096)
            temperature = kwargs.get("temperature", 0.3)
            top_p = kwargs.get("top_p", 0.9)

            result = self.gateway_client.chat_completion(
                messages=messages,
                model=model,
                max_tokens=max_tokens,
                temperature=temperature,
                top_p=top_p,
            )

            if result.get("success"):
                return AIResponse(
                    content=result.get("content", ""),
                    model=result.get("model", model),
                    provider="kilo",
                    usage=result.get("usage", {}),
                    success=True,
                )

            return AIResponse(
                content="",
                model=model,
                provider="kilo",
                success=False,
                error=result.get("error", "Unknown Kilo Gateway error"),
            )
        except Exception as exc:  # noqa: BLE001
            return AIResponse(
                content="",
                model=self.model,
                provider="kilo",
                success=False,
                error=str(exc),
            )

    def validate_connection(self) -> bool:
        """Validate the Kilo OAuth connection and Gateway access."""
        try:
            # Check if we have an authenticated token
            if not self.oauth_client.is_authenticated():
                return False

            # Validate using the gateway client with a minimal request
            result = self.gateway_client.validate_connection(self.model)
            self._connection_validated = result.get("success", False)
            return self._connection_validated
        except Exception:  # noqa: BLE001
            return False

    def get_available_models(self) -> list[str]:
        """Get available free models from the Kilo Gateway catalog."""
        try:
            free_models = self.gateway_client.get_free_models()
            return [m.id for m in free_models]
        except Exception:  # noqa: BLE001
            # Fallback to known free models if catalog is unavailable
            return [
                "kilo-auto/kilo-claude-sonnet-4",
                "kilo-auto/kilo-claude-haiku-3-5",
                "kilo-auto/kilo-gpt-5-mini",
            ]

    def is_authenticated(self) -> bool:
        """Check if the Kilo OAuth connection is authenticated."""
        return self.oauth_client.is_authenticated()

    def get_connection_status(self) -> str:
        """Return human-readable connection status."""
        return self.oauth_client.get_connection_status()

    def get_connection_info(self) -> dict[str, Any]:
        """Return detailed connection info for the UI."""
        return self.oauth_client.get_connection_info()

    def start_oauth_flow(self) -> tuple[str, str]:
        """Start the OAuth 2.1 authorization flow.

        Returns (authorization_url, state) for the caller to open in a browser.
        """
        return self.oauth_client.start_authorization_flow()

    def complete_oauth_flow(self, code: str):
        """Complete the OAuth flow with an authorization code.

        Returns the KiloTokenData after exchanging the code for tokens.
        """
        return self.oauth_client.exchange_code_for_tokens(code)

    def disconnect(self) -> None:
        """Disconnect from Kilo - revoke tokens and clear storage."""
        self.oauth_client.disconnect()
        self._connection_validated = False
