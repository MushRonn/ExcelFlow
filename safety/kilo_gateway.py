"""Kilo AI Gateway client for AutoExcel.

Provides access to the Kilo AI Gateway at https://ai-gateway.kilo.ai/api/v1
using OAuth 2.1 access tokens as Bearer authentication.

Implements:
- OpenAI-compatible chat completions
- Model catalog retrieval with free model detection
- Proper error handling for HTTP 401, 402, 403, 429, 500-series
- Retry logic with Retry-After header support
- Rate limit handling

Follows https://kilo.ai/docs/gateway exactly.
"""

from __future__ import annotations

import json
import time
from typing import Any, Optional

import requests

from safety.kilo_oauth import KiloOAuthClient, KiloOAuthError

GATEWAY_BASE_URL = "https://ai-gateway.kilo.ai/api/v1"
GATEWAY_MODELS_ENDPOINT = f"{GATEWAY_BASE_URL}/models"
GATEWAY_CHAT_COMPLETIONS_ENDPOINT = f"{GATEWAY_BASE_URL}/chat/completions"
GATEWAY_PROFILE_ENDPOINT = f"{GATEWAY_BASE_URL}/profile"

DEFAULT_REQUEST_TIMEOUT = 60
MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 2.0


class KiloGatewayError(Exception):
    """Raised when Kilo Gateway API calls fail."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        retry_after: Optional[float] = None,
        should_retry: bool = False,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after
        self.should_retry = should_retry


class KiloModel:
    """Represents a model from the Kilo Gateway catalog."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.id = data.get("id", "")
        self.name = data.get("name", self.id)
        self.provider = data.get("provider", "")
        self.description = data.get("description", "")
        self.pricing = data.get("pricing", {}) or {}
        self.context_window = data.get("context_window")
        self.features = data.get("features", []) or []
        self.is_free = self._determine_free(data)
        self.is_available = data.get("available", True)

    def _determine_free(self, data: dict[str, Any]) -> bool:
        """Determine if a model is free based on API data.

        Per documentation, models tagged with `:free` in their model ID
        are free. We also check pricing and explicit free flags.
        """
        model_id = self.id.lower()
        if ":free" in model_id:
            return True
        # Check explicit pricing - if pricing is zero or not present for paid
        pricing = self.pricing
        if isinstance(pricing, dict):
            if pricing.get("free") is True:
                return True
            if pricing.get("cost") == 0:
                return True
        # Check explicit availability flag
        if data.get("is_free") is True:
            return True
        return False

    @property
    def is_auto_model(self) -> bool:
        return self.id.startswith("kilo-auto/")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "description": self.description,
            "is_free": self.is_free,
            "is_available": self.is_available,
            "is_auto_model": self.is_auto_model,
            "context_window": self.context_window,
            "features": self.features,
            "pricing": self.pricing,
        }


class KiloGatewayClient:
    """Client for the Kilo AI Gateway API."""

    def __init__(
        self,
        oauth_client: KiloOAuthClient,
        base_url: str = GATEWAY_BASE_URL,
        request_timeout: int = DEFAULT_REQUEST_TIMEOUT,
    ) -> None:
        self.oauth_client = oauth_client
        self.base_url = base_url
        self.request_timeout = request_timeout
        self._models_cache: Optional[list[KiloModel]] = None
        self._models_cache_time: float = 0
        self._models_cache_ttl = 300  # 5 minutes

    def _get_headers(self) -> dict[str, str]:
        """Build request headers with Bearer token."""
        token = self.oauth_client.get_access_token()
        if not token:
            raise KiloOAuthError("No valid access token available")
        return {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def _handle_response(
        self,
        response: requests.Response,
        operation: str = "request",
    ) -> dict[str, Any]:
        """Handle Gateway API response with proper error branching."""
        if response.ok:
            try:
                return response.json()
            except json.JSONDecodeError:
                return {}

        status_code = response.status_code
        retry_after = None
        should_retry = False

        # Check Retry-After header
        retry_after_header = response.headers.get("Retry-After")
        if retry_after_header:
            try:
                retry_after = float(retry_after_header)
            except ValueError:
                retry_after = None

        # Check x-should-retry header (429)
        should_retry_header = response.headers.get("x-should-retry")
        if should_retry_header:
            should_retry = should_retry_header.lower() == "true"

        error_message = f"{operation} failed: HTTP {status_code}"
        try:
            body = response.json()
            if isinstance(body, dict):
                error = body.get("error", body.get("error_type", ""))
                if isinstance(error, dict):
                    error_message += f": {error.get('message', error.get('code', ''))}"
                elif error:
                    error_message += f": {error}"
                code = body.get("error", {}).get("code") if isinstance(body.get("error"), dict) else None
                if code:
                    error_message += f" (code: {code})"
        except (json.JSONDecodeError, ValueError):
            error_message += f": {response.text[:200]}"

        if status_code == 401:
            raise KiloGatewayError(
                error_message,
                status_code=status_code,
                retry_after=retry_after,
                should_retry=False,
            )
        elif status_code == 402:
            raise KiloGatewayError(
                error_message,
                status_code=status_code,
                retry_after=retry_after,
                should_retry=False,
            )
        elif status_code == 403:
            raise KiloGatewayError(
                error_message,
                status_code=status_code,
                retry_after=retry_after,
                should_retry=False,
            )
        elif status_code == 429:
            raise KiloGatewayError(
                error_message,
                status_code=status_code,
                retry_after=retry_after,
                should_retry=should_retry,
            )
        elif 500 <= status_code < 600:
            raise KiloGatewayError(
                error_message,
                status_code=status_code,
                retry_after=retry_after,
                should_retry=True,
            )
        else:
            raise KiloGatewayError(
                error_message,
                status_code=status_code,
                retry_after=retry_after,
                should_retry=False,
            )

    def _request_with_retry(
        self,
        method: str,
        url: str,
        operation: str = "request",
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Make a Gateway API request with retry logic."""
        last_exception: Optional[Exception] = None

        for attempt in range(MAX_RETRIES):
            try:
                # Ensure we have a valid token
                self.oauth_client.get_access_token()

                kwargs["headers"] = self._get_headers()
                kwargs["timeout"] = self.request_timeout

                response = requests.request(method, url, **kwargs)

                # Check for 401 - try refresh once under lock
                if response.status_code == 401:
                    # The oauth_client.get_access_token() already attempts refresh
                    # If we still get 401, the token is truly invalid
                    raise KiloGatewayError(
                        f"{operation} failed: HTTP 401 Unauthorized - token may be expired or revoked",
                        status_code=401,
                        should_retry=False,
                    )

                if response.ok:
                    try:
                        return response.json()
                    except json.JSONDecodeError:
                        return {}

                self._handle_response(response, operation)

            except KiloGatewayError as exc:
                last_exception = exc
                if exc.should_retry and exc.retry_after and attempt < MAX_RETRIES - 1:
                    time.sleep(exc.retry_after)
                    continue
                if exc.status_code == 429 and exc.should_retry and attempt < MAX_RETRIES - 1:
                    wait = exc.retry_after or (RETRY_BACKOFF_BASE ** attempt)
                    time.sleep(min(wait, 30))
                    continue
                raise

            except requests.RequestException as exc:
                last_exception = exc
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_BACKOFF_BASE ** attempt)
                    continue
                raise KiloGatewayError(
                    f"{operation} failed: network error: {exc}",
                    should_retry=False,
                )

        if last_exception:
            raise last_exception
        raise KiloGatewayError(f"{operation} failed after {MAX_RETRIES} retries")

    def list_models(self, force_refresh: bool = False) -> list[KiloModel]:
        """Fetch available models from the Kilo Gateway catalog.

        GET /api/v1/models requires no authentication per documentation,
        but we still pass the token if available.
        """
        now = time.time()
        if (
            not force_refresh
            and self._models_cache is not None
            and now - self._models_cache_time < self._models_cache_ttl
        ):
            return self._models_cache

        try:
            result = self._request_with_retry(
                "GET", GATEWAY_MODELS_ENDPOINT, operation="list models"
            )
        except KiloGatewayError:
            # If we don't have a token, try anonymous (no auth)
            try:
                response = requests.get(
                    GATEWAY_MODELS_ENDPOINT,
                    timeout=self.request_timeout,
                    headers={"Content-Type": "application/json"},
                )
                if response.ok:
                    result = response.json()
                else:
                    raise
            except Exception:
                raise

        models_data = result.get("data", result) if isinstance(result, dict) else result
        if not isinstance(models_data, list):
            models_data = []

        models = [KiloModel(item) for item in models_data]
        self._models_cache = models
        self._models_cache_time = now
        return models

    def get_free_models(self, force_refresh: bool = False) -> list[KiloModel]:
        """Return only models explicitly marked as free."""
        all_models = self.list_models(force_refresh=force_refresh)
        return [m for m in all_models if m.is_free and m.is_available]

    def get_model_by_id(self, model_id: str, force_refresh: bool = False) -> Optional[KiloModel]:
        """Find a model by its ID from the catalog."""
        all_models = self.list_models(force_refresh=force_refresh)
        for m in all_models:
            if m.id == model_id:
                return m
        return None

    def is_model_free(self, model_id: str, force_refresh: bool = False) -> bool:
        """Check if a specific model is free per the catalog."""
        model = self.get_model_by_id(model_id, force_refresh=force_refresh)
        return model is not None and model.is_free

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        model: str,
        max_tokens: int = 4096,
        temperature: float = 0.3,
        top_p: float = 0.9,
        stream: bool = False,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Create a chat completion via the Kilo Gateway.

        POST /api/v1/chat/completions
        OpenAI-compatible request/response format.
        """
        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "stream": stream,
        }
        payload.update(kwargs)

        try:
            result = self._request_with_retry(
                "POST",
                GATEWAY_CHAT_COMPLETIONS_ENDPOINT,
                operation="chat completion",
                json=payload,
            )
        except KiloGatewayError as exc:
            return {
                "success": False,
                "error": str(exc),
                "status_code": exc.status_code,
                "should_retry": exc.should_retry,
                "retry_after": exc.retry_after,
            }

        return {
            "success": True,
            "content": result.get("choices", [{}])[0]
            .get("message", {})
            .get("content", ""),
            "model": result.get("model", model),
            "usage": result.get("usage", {}),
            "raw": result,
        }

    def get_profile(self) -> dict[str, Any]:
        """Get user profile and balance (requires kilo-gateway:profile.read scope).

        GET /api/v1/profile
        """
        try:
            result = self._request_with_retry(
                "GET", GATEWAY_PROFILE_ENDPOINT, operation="get profile"
            )
            return {"success": True, "data": result}
        except KiloGatewayError as exc:
            return {
                "success": False,
                "error": str(exc),
                "status_code": exc.status_code,
            }

    def validate_connection(self, model: str) -> dict[str, Any]:
        """Validate the connection by performing a minimal test request.

        Sends a small chat completion to confirm the selected model works.
        """
        try:
            result = self.chat_completion(
                messages=[{"role": "user", "content": "Hello"}],
                model=model,
                max_tokens=10,
            )
            if result.get("success"):
                return {
                    "success": True,
                    "message": "Connection validated successfully",
                    "model": model,
                }
            return {
                "success": False,
                "error": result.get("error", "Unknown error"),
                "status_code": result.get("status_code"),
                "model": model,
            }
        except KiloGatewayError as exc:
            return {
                "success": False,
                "error": str(exc),
                "status_code": exc.status_code,
                "model": model,
            }