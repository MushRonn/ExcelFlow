"""Kilo Code OAuth 2.1 client for AutoExcel.

Implements the official Kilo OAuth 2.1 third-party app flow:
- RFC 7591 dynamic client registration (loopback-only)
- Authorization Code grant with PKCE (S256)
- Loopback HTTP listener for authorization callback
- Access token exchange and refresh token rotation
- Token revocation on disconnect
- State validation and issuer verification

Follows https://kilo.ai/docs/gateway/oauth exactly.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Optional
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from safety.credential_store import credential_store, CredentialStoreError

# Official Kilo OAuth 2.1 endpoints (from discovery document)
KILO_ISSUER = "https://uts.kiloapps.io"
KILO_AUTHORIZATION_ENDPOINT = f"{KILO_ISSUER}/authorize"
KILO_TOKEN_ENDPOINT = f"{KILO_ISSUER}/token"
KILO_REVOCATION_ENDPOINT = f"{KILO_ISSUER}/revoke"
KILO_REGISTRATION_ENDPOINT = f"{KILO_ISSUER}/register"
KILO_AUTHORIZATION_SERVER_METADATA = f"{KILO_ISSUER}/.well-known/oauth-authorization-server"

# AI Gateway resource
KILO_GATEWAY_RESOURCE = "https://ai-gateway.kilo.ai"

# Required scope for inference
KILO_SCOPE_INFERENCE = "kilo-gateway:inference"
KILO_SCOPE_PROFILE_READ = "kilo-gateway:profile.read"

# Default scope: inference only (as required by the task)
DEFAULT_SCOPES = KILO_SCOPE_INFERENCE

# Loopback redirect URI (ephemeral port, RFC 8252 section 7.3)
KILO_REDIRECT_URI = "http://127.0.0.1/callback"

# Client name shown on the consent screen
KILO_CLIENT_NAME = "AutoExcel"

# Token lifetimes from documentation
ACCESS_TOKEN_LIFETIME_SECONDS = 600
REFRESH_TOKEN_IDLE_LIFETIME_SECONDS = 2592000  # 30 days
GRANT_FAMILY_HARD_MAXIMUM_SECONDS = 7776000  # 90 days


class KiloOAuthError(Exception):
    """Raised when Kilo OAuth operations fail."""


class KiloTokenData:
    """Holds OAuth token data for a Kilo connection."""

    def __init__(
        self,
        access_token: str,
        refresh_token: Optional[str],
        expires_in: int,
        scope: str,
        refresh_token_expires_in: Optional[int] = None,
        client_id: Optional[str] = None,
        obtained_at: Optional[float] = None,
    ) -> None:
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.expires_in = expires_in
        self.scope = scope
        self.refresh_token_expires_in = refresh_token_expires_in
        self.client_id = client_id
        if obtained_at is None:
            self.obtained_at = time.time()
        else:
            try:
                value = float(obtained_at)
            except (TypeError, ValueError):
                value = 0.0
            import math
            if isinstance(obtained_at, bool) or not math.isfinite(value):
                value = 0.0
            self.obtained_at = value
        self._lock = threading.Lock()

    def is_expired(self, margin_seconds: float = 30.0) -> bool:
        """Check if the access token is expired (with margin)."""
        import math

        if not self.access_token:
            return True
        if isinstance(self.obtained_at, bool) or isinstance(self.expires_in, bool):
            return True
        try:
            obtained_at = float(self.obtained_at)
            expires_in = float(self.expires_in)
        except (TypeError, ValueError):
            return True
        if not math.isfinite(obtained_at) or not math.isfinite(expires_in):
            return True
        elapsed = time.time() - obtained_at
        return elapsed >= (expires_in - margin_seconds)

    def has_refresh_token(self) -> bool:
        return bool(self.refresh_token)

    def to_dict(self) -> dict[str, Any]:
        return {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
            "expires_in": self.expires_in,
            "expires_in_original": self.expires_in,
            "scope": self.scope,
            "refresh_token_expires_in": self.refresh_token_expires_in,
            "client_id": self.client_id,
            "obtained_at": self.obtained_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "KiloTokenData":
        if "obtained_at" in data:
            raw = data.get("obtained_at")
            if raw is None or isinstance(raw, bool):
                obtained_at = 0.0
            else:
                try:
                    value = float(raw)
                except (TypeError, ValueError):
                    obtained_at = 0.0
                else:
                    import math
                    obtained_at = value if math.isfinite(value) else 0.0
        else:
            obtained_at = None
        return cls(
            access_token=data["access_token"],
            refresh_token=data.get("refresh_token"),
            expires_in=data.get("expires_in", 600),
            scope=data.get("scope", DEFAULT_SCOPES),
            refresh_token_expires_in=data.get("refresh_token_expires_in"),
            client_id=data.get("client_id"),
            obtained_at=obtained_at,
        )


def generate_code_verifier() -> str:
    """Generate a cryptographically secure PKCE code_verifier (43-128 chars)."""
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")


def generate_code_challenge(code_verifier: str) -> str:
    """Generate PKCE code_challenge = BASE64URL(SHA256(code_verifier))."""
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def generate_state() -> str:
    """Generate a cryptographically secure state value."""
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode("ascii")


class _CallbackHandler(BaseHTTPRequestHandler):
    """HTTP handler for the OAuth loopback callback."""

    code: Optional[str] = None
    state: Optional[str] = None
    error: Optional[str] = None
    error_description: Optional[str] = None
    iss: Optional[str] = None
    received_event: Optional[threading.Event] = None

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        params = parse_qs(parsed.query)

        _CallbackHandler.code = params.get("code", [None])[0]
        _CallbackHandler.state = params.get("state", [None])[0]
        _CallbackHandler.error = params.get("error", [None])[0]
        _CallbackHandler.error_description = params.get(
            "error_description", [None]
        )[0]
        _CallbackHandler.iss = params.get("iss", [None])[0]

        if _CallbackHandler.error or not _CallbackHandler.code:
            body = f"Authorization failed: {_CallbackHandler.error or 'no code'}"
            self.send_response(400)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))
        else:
            body = "You can close this tab and return to AutoExcel."
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        if _CallbackHandler.received_event:
            _CallbackHandler.received_event.set()

    def log_message(self, format: str, *args: Any) -> None:
        # Suppress default request logging to keep tokens out of terminal
        pass


class KiloOAuthClient:
    """OAuth 2.1 client for Kilo Code third-party app integration."""

    def __init__(
        self,
        client_id: Optional[str] = None,
        redirect_uri: str = KILO_REDIRECT_URI,
        scopes: str = DEFAULT_SCOPES,
        resource: str = KILO_GATEWAY_RESOURCE,
    ) -> None:
        self.client_id = client_id
        self.redirect_uri = redirect_uri
        self.scopes = scopes
        self.resource = resource
        self._token_data: Optional[KiloTokenData] = None
        self._refresh_lock = threading.Lock()
        self._server: Optional[HTTPServer] = None
        self._callback_event: Optional[threading.Event] = None
        self._pending_verifier: Optional[str] = None
        self._pending_state: Optional[str] = None
        self._serving = False

        # Try to load existing credentials from secure storage
        self._load_stored_credentials()

    def _load_stored_credentials(self) -> None:
        """Load stored credentials from Windows Credential Manager.

        Does not overwrite constructor-provided values.
        """
        try:
            data = credential_store.read_credentials()
            if data:
                self._token_data = KiloTokenData.from_dict(data)
                # Only use stored client_id if none was provided at construction
                if data.get("client_id") and self.client_id is None:
                    self.client_id = data["client_id"]
        except CredentialStoreError:
            # Credential store unavailable; start fresh
            self._token_data = None

    def _persist_credentials(self, token_data: KiloTokenData) -> None:
        """Persist credentials to Windows Credential Manager."""
        try:
            credential_store.save_credentials(
                access_token=token_data.access_token,
                refresh_token=token_data.refresh_token,
                refresh_token_expires_in=token_data.refresh_token_expires_in,
                expires_in=token_data.expires_in,
                scope=token_data.scope,
                client_id=token_data.client_id,
                obtained_at=token_data.obtained_at,
            )
        except CredentialStoreError as exc:
            raise KiloOAuthError(f"Failed to store credentials: {exc}") from exc

    def _clear_stored_credentials(self) -> None:
        """Clear stored credentials from Windows Credential Manager."""
        try:
            credential_store.delete_credentials()
        except CredentialStoreError:
            pass

    def is_authenticated(self) -> bool:
        """Check if we have a valid access token (not expired)."""
        if self._token_data is None:
            return False
        return not self._token_data.is_expired()

    def get_connection_status(self) -> str:
        """Return human-readable connection status."""
        if self._token_data is None:
            return "Disconnected"
        if self._token_data.is_expired():
            if self._token_data.has_refresh_token():
                return "Expired"
            return "Expired"
        return "Connected"

    def get_access_token(self) -> Optional[str]:
        """Get the current access token, refreshing if needed."""
        if self._token_data is None:
            return None

        with self._refresh_lock:
            if self._token_data.is_expired():
                if self._token_data.has_refresh_token():
                    try:
                        self._refresh_access_token()
                    except KiloOAuthError:
                        return None
                else:
                    return None
            return self._token_data.access_token

    def register_client(self) -> str:
        """Register a dynamic OAuth client via RFC 7591.

        Returns the client_id (a URL to a hosted metadata document, or
        an assigned client ID). For local apps without a hosted CIMD,
        we register with loopback redirect URIs.
        """
        registration_data = {
            "client_name": KILO_CLIENT_NAME,
            "redirect_uris": [self.redirect_uri],
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
            "token_endpoint_auth_method": "none",
        }

        try:
            response = requests.post(
                KILO_REGISTRATION_ENDPOINT,
                json=registration_data,
                timeout=30,
                headers={"Content-Type": "application/json"},
            )
        except Exception as exc:
            raise KiloOAuthError(f"Client registration request failed: {exc}") from exc

        if response.status_code not in (200, 201):
            raise KiloOAuthError(
                f"Client registration failed: HTTP {response.status_code}: {response.text}"
            )

        try:
            result = response.json()
        except json.JSONDecodeError as exc:
            raise KiloOAuthError("Client registration returned invalid JSON") from exc

        client_id = result.get("client_id")
        if not client_id:
            raise KiloOAuthError("Client registration response missing client_id")

        self.client_id = client_id
        return client_id

    def _find_free_port(self) -> int:
        """Find a free ephemeral port on loopback for the OAuth callback."""
        import socket

        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
        return port

    def _create_bound_server(self, port: int = 0) -> HTTPServer:
        """Create an HTTPServer bound to the given port without starting it.

        When port is 0, the OS atomically assigns and binds a free ephemeral
        port in a single operation, avoiding any TOCTOU port race.
        Sets allow_reuse_address so the port can be rebound quickly after
        a previous server on the same port has been shut down.
        """
        HTTPServer.allow_reuse_address = True
        return HTTPServer(("127.0.0.1", port), _CallbackHandler)

    def _shutdown_server(self) -> None:
        """Shut down and close the callback server if one exists.

        Calls shutdown() only if serve_forever() was running, to avoid
        blocking on a server that was created but never started serving.
        """
        if self._server is not None:
            if self._serving:
                try:
                    self._server.shutdown()
                except Exception:
                    pass
            try:
                self._server.server_close()
            except Exception:
                pass
            self._server = None
        self._serving = False
        _CallbackHandler.received_event = None
        self._callback_event = None

    def start_authorization_flow(self) -> tuple[str, str]:
        """Start the OAuth 2.1 authorization code flow with PKCE.

        Returns (authorization_url, state) so the caller can open the URL
        in the user's browser and verify the returned state.

        The callback listener is bound to a free ephemeral port *before*
        the authorization URL is generated, so the redirect URI used in
        the auth request matches the URI the loopback listener will accept.
        The server socket remains bound throughout the authorization
        process, preventing another process from claiming the port.
        """
        # Shut down any existing listener from a previous attempt
        self._shutdown_server()

        if not self.client_id:
            self.register_client()

        # Atomically bind the listener to a free ephemeral port (port 0)
        # before generating the authorization URL, keeping the socket bound
        # continuously until wait_for_callback() finishes or cleans up.
        self._server = self._create_bound_server(0)
        try:
            port = self._server.server_address[1]
            self.redirect_uri = f"http://127.0.0.1:{port}/callback"

            code_verifier = generate_code_verifier()
            code_challenge = generate_code_challenge(code_verifier)
            state = generate_state()

            # Store the verifier and state for callback validation
            self._pending_verifier = code_verifier
            self._pending_state = state

            params = {
                "response_type": "code",
                "client_id": self.client_id,
                "redirect_uri": self.redirect_uri,
                "scope": self.scopes,
                "resource": self.resource,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
                "state": state,
            }

            auth_url = f"{KILO_AUTHORIZATION_ENDPOINT}?{urlencode(params)}"
            return auth_url, state
        except Exception:
            self._shutdown_server()
            raise

    def wait_for_callback(self, expected_state: str, timeout_seconds: int = 300) -> str:
        """Wait for the OAuth callback on the loopback listener.

        Returns the authorization code.
        """
        if self._server is None:
            raise KiloOAuthError("No callback server bound. Call start_authorization_flow() first.")

        # Reset shared handler fields before waiting for a new callback
        _CallbackHandler.code = None
        _CallbackHandler.state = None
        _CallbackHandler.error = None
        _CallbackHandler.error_description = None
        _CallbackHandler.iss = None
        self._callback_event = threading.Event()
        _CallbackHandler.received_event = self._callback_event
        self._serving = True

        server_thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        server_thread.start()

        try:
            if not self._callback_event.wait(timeout=timeout_seconds):
                raise KiloOAuthError("Authorization callback timed out")
        finally:
            self._shutdown_server()

        # Verify issuer
        if _CallbackHandler.iss and _CallbackHandler.iss != KILO_ISSUER:
            raise KiloOAuthError(
                f"Callback issuer mismatch: expected {KILO_ISSUER}, got {_CallbackHandler.iss}"
            )

        # Verify state
        if _CallbackHandler.state != expected_state:
            raise KiloOAuthError("OAuth state mismatch - possible replay attack")

        if _CallbackHandler.error:
            raise KiloOAuthError(
                f"Authorization error: {_CallbackHandler.error} - "
                f"{_CallbackHandler.error_description or ''}"
            )

        if not _CallbackHandler.code:
            raise KiloOAuthError("No authorization code received")

        return _CallbackHandler.code

    def exchange_code_for_tokens(self, code: str) -> KiloTokenData:
        """Exchange an authorization code for access and refresh tokens."""
        if not self.client_id:
            raise KiloOAuthError("No client_id available for token exchange")

        verifier = getattr(self, "_pending_verifier", None)
        if not verifier:
            raise KiloOAuthError("No PKCE code_verifier available")

        data = {
            "grant_type": "authorization_code",
            "client_id": self.client_id,
            "code": code,
            "redirect_uri": self.redirect_uri,
            "code_verifier": verifier,
        }

        try:
            response = requests.post(
                KILO_TOKEN_ENDPOINT,
                data=data,
                timeout=30,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        except requests.RequestException as exc:
            raise KiloOAuthError(f"Token exchange request failed: {exc}") from exc

        if response.status_code != 200:
            raise KiloOAuthError(
                f"Token exchange failed: HTTP {response.status_code}: {response.text}"
            )

        try:
            result = response.json()
        except json.JSONDecodeError as exc:
            raise KiloOAuthError("Token exchange returned invalid JSON") from exc

        # Find the inference token from issued_tokens
        access_token = result.get("access_token")
        scope = result.get("scope", self.scopes)
        refresh_token = result.get("refresh_token")
        expires_in = result.get("expires_in", ACCESS_TOKEN_LIFETIME_SECONDS)
        refresh_token_expires_in = result.get("refresh_token_expires_in")

        # If issued_tokens present, match the inference scope token
        issued_tokens = result.get("issued_tokens", [])
        if issued_tokens:
            for tok in issued_tokens:
                if tok.get("scope") == KILO_SCOPE_INFERENCE:
                    access_token = tok.get("access_token", access_token)
                    scope = tok.get("scope", scope)
                    expires_in = tok.get("expires_in", expires_in)
                    break

        token_data = KiloTokenData(
            access_token=access_token or "",
            refresh_token=refresh_token,
            expires_in=expires_in,
            scope=scope,
            refresh_token_expires_in=refresh_token_expires_in,
            client_id=self.client_id,
        )

        self._token_data = token_data
        self._persist_credentials(token_data)

        # Clear the pending verifier after successful exchange
        self._pending_verifier = None
        self._pending_state = None

        return token_data

    def _refresh_access_token(self) -> KiloTokenData:
        """Refresh the access token using the rotating refresh token.

        Must be called with self._refresh_lock held.
        """
        if not self._token_data or not self._token_data.refresh_token:
            raise KiloOAuthError("No refresh token available")

        if not self.client_id:
            raise KiloOAuthError("No client_id available for refresh")

        data = {
            "grant_type": "refresh_token",
            "client_id": self.client_id,
            "refresh_token": self._token_data.refresh_token,
        }

        try:
            response = requests.post(
                KILO_TOKEN_ENDPOINT,
                data=data,
                timeout=30,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        except requests.RequestException as exc:
            raise KiloOAuthError(f"Token refresh request failed: {exc}") from exc

        # 429 cooldown - wait and retry once with the same token
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            if retry_after:
                try:
                    wait_seconds = float(retry_after)
                except ValueError:
                    wait_seconds = 5.0
            else:
                wait_seconds = 5.0
            time.sleep(wait_seconds)
            # Retry once with the same current refresh token
            try:
                response = requests.post(
                    KILO_TOKEN_ENDPOINT,
                    data=data,
                    timeout=30,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
            except requests.RequestException as exc:
                raise KiloOAuthError(f"Token refresh retry failed: {exc}") from exc

        if response.status_code == 400:
            # invalid_grant - revoked or expired refresh token
            self._clear_stored_credentials()
            self._token_data = None
            raise KiloOAuthError(
                "Refresh token invalid or revoked. Re-authentication required."
            )

        if response.status_code != 200:
            raise KiloOAuthError(
                f"Token refresh failed: HTTP {response.status_code}: {response.text}"
            )

        try:
            result = response.json()
        except json.JSONDecodeError as exc:
            raise KiloOAuthError("Token refresh returned invalid JSON") from exc

        # Refresh tokens rotate - old value is retired
        new_refresh_token = result.get("refresh_token")
        access_token = result.get("access_token")
        scope = result.get("scope", self._token_data.scope)
        expires_in = result.get("expires_in", ACCESS_TOKEN_LIFETIME_SECONDS)
        refresh_token_expires_in = result.get("refresh_token_expires_in")

        issued_tokens = result.get("issued_tokens", [])
        if issued_tokens:
            for tok in issued_tokens:
                if tok.get("scope") == KILO_SCOPE_INFERENCE:
                    access_token = tok.get("access_token", access_token)
                    scope = tok.get("scope", scope)
                    expires_in = tok.get("expires_in", expires_in)
                    break

        token_data = KiloTokenData(
            access_token=access_token or "",
            refresh_token=new_refresh_token or self._token_data.refresh_token,
            expires_in=expires_in,
            scope=scope,
            refresh_token_expires_in=refresh_token_expires_in,
            client_id=self.client_id,
        )

        # Persist the new refresh token atomically before using the access token
        self._token_data = token_data
        self._persist_credentials(token_data)

        return token_data

    def revoke_tokens(self) -> None:
        """Revoke the refresh token and clear all stored credentials.

        Revoking the refresh token ends the entire grant family.
        """
        if self._token_data and self._token_data.refresh_token and self.client_id:
            data = {
                "client_id": self.client_id,
                "token": self._token_data.refresh_token,
            }
            try:
                requests.post(
                    KILO_REVOCATION_ENDPOINT,
                    data=data,
                    timeout=30,
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                )
            except requests.RequestException:
                # Revocation failure should not prevent local cleanup
                pass

        self._clear_stored_credentials()
        self._token_data = None
        self.client_id = None

    def disconnect(self) -> None:
        """Disconnect from Kilo - revoke tokens and clear storage."""
        self.revoke_tokens()

    def get_connection_info(self) -> dict[str, Any]:
        """Return connection status information for the UI."""
        if self._token_data is None:
            return {
                "connected": False,
                "status": "Disconnected",
                "has_refresh_token": False,
                "scope": self.scopes,
            }
        return {
            "connected": not self._token_data.is_expired(),
            "status": self.get_connection_status(),
            "has_refresh_token": self._token_data.has_refresh_token(),
            "scope": self._token_data.scope,
            "expires_in": self._token_data.expires_in,
            "obtained_at": self._token_data.obtained_at,
        }