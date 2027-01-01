"""Tests for Kilo OAuth 2.1 client."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import patch, MagicMock

from safety.kilo_oauth import (
    KiloOAuthClient,
    KiloOAuthError,
    KiloTokenData,
    generate_code_verifier,
    generate_code_challenge,
    generate_state,
)


class TestPKCEGeneration:
    """Tests for PKCE code verifier and challenge generation."""

    def test_code_verifier_length(self):
        verifier = generate_code_verifier()
        assert 43 <= len(verifier) <= 128
        # URL-safe base64 characters only
        assert all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for c in verifier)

    def test_code_verifier_unique(self):
        v1 = generate_code_verifier()
        v2 = generate_code_verifier()
        assert v1 != v2

    def test_code_challenge_is_sha256_of_verifier(self):
        verifier = generate_code_verifier()
        challenge = generate_code_challenge(verifier)
        import base64, hashlib
        expected = base64.urlsafe_b64encode(
            hashlib.sha256(verifier.encode("ascii")).digest()
        ).rstrip(b"=").decode("ascii")
        assert challenge == expected
        assert 43 <= len(challenge) <= 128

    def test_state_generation(self):
        state = generate_state()
        assert 43 <= len(state) <= 128
        s1 = generate_state()
        s2 = generate_state()
        assert s1 != s2


class TestKiloTokenData:
    """Tests for KiloTokenData."""

    def test_token_data_creation(self):
        token = KiloTokenData(
            access_token="access-123",
            refresh_token="refresh-456",
            expires_in=600,
            scope="kilo-gateway:inference",
        )
        assert token.access_token == "access-123"
        assert token.refresh_token == "refresh-456"
        assert token.expires_in == 600
        assert token.scope == "kilo-gateway:inference"
        assert token.has_refresh_token()

    def test_token_data_no_refresh(self):
        token = KiloTokenData(
            access_token="access-123",
            refresh_token=None,
            expires_in=600,
            scope="kilo-gateway:inference",
        )
        assert not token.has_refresh_token()

    def test_is_expired_fresh(self):
        token = KiloTokenData(
            access_token="access-123",
            refresh_token=None,
            expires_in=600,
            scope="kilo-gateway:inference",
        )
        assert not token.is_expired()

    def test_is_expired_margin(self):
        token = KiloTokenData(
            access_token="access-123",
            refresh_token=None,
            expires_in=1,  # 1 second lifetime
            scope="kilo-gateway:inference",
        )
        # Obtained just now, margin 30 seconds > expires_in, so expired
        assert token.is_expired(margin_seconds=30.0)

    def test_to_dict_from_dict(self):
        token = KiloTokenData(
            access_token="access-123",
            refresh_token="refresh-456",
            expires_in=600,
            scope="kilo-gateway:inference",
            refresh_token_expires_in=2592000,
            client_id="client-789",
        )
        data = token.to_dict()
        restored = KiloTokenData.from_dict(data)
        assert restored.access_token == "access-123"
        assert restored.refresh_token == "refresh-456"
        assert restored.expires_in == 600
        assert restored.scope == "kilo-gateway:inference"
        assert restored.refresh_token_expires_in == 2592000
        assert restored.client_id == "client-789"


class TestKiloOAuthClient:
    """Tests for KiloOAuthClient."""

    def test_client_creation_no_creds(self):
        with patch("safety.kilo_oauth.credential_store.read_credentials", return_value=None):
            client = KiloOAuthClient()
            assert not client.is_authenticated()
            assert client.get_access_token() is None
            assert client.get_connection_status() == "Disconnected"

    def test_client_with_client_id(self):
        client = KiloOAuthClient(client_id="test-client-id")
        assert client.client_id == "test-client-id"

    def test_register_client_network_error(self):
        client = KiloOAuthClient()
        with patch("safety.kilo_oauth.requests.post") as mock_post:
            mock_post.side_effect = Exception("Network error")
            with pytest.raises(KiloOAuthError):
                client.register_client()

    def test_register_client_bad_response(self):
        client = KiloOAuthClient()
        with patch("safety.kilo_oauth.requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 400
            mock_response.text = "Bad request"
            mock_post.return_value = mock_response
            with pytest.raises(KiloOAuthError):
                client.register_client()

    def test_register_client_success(self):
        client = KiloOAuthClient()
        with patch("safety.kilo_oauth.requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"client_id": "client-abc"}
            mock_post.return_value = mock_response
            result = client.register_client()
            assert result == "client-abc"
            assert client.client_id == "client-abc"

    def test_start_authorization_flow(self):
        client = KiloOAuthClient(client_id="client-abc")
        with patch.object(client, "register_client", return_value="client-abc"):
            auth_url, state = client.start_authorization_flow()
            assert "https://uts.kiloapps.io/authorize" in auth_url
            assert "client_id=client-abc" in auth_url
            assert "code_challenge_method=S256" in auth_url
            # Scope is URL-encoded (: becomes %3A)
            assert "scope=kilo-gateway%3Ainference" in auth_url or "scope=kilo-gateway:inference" in auth_url
            assert state == client._pending_state
            assert hasattr(client, "_pending_verifier")

    def test_exchange_code_no_client_id(self):
        client = KiloOAuthClient()
        with pytest.raises(KiloOAuthError):
            client.exchange_code_for_tokens("auth-code-123")

    def test_exchange_code_no_verifier(self):
        client = KiloOAuthClient(client_id="client-abc")
        with pytest.raises(KiloOAuthError):
            client.exchange_code_for_tokens("auth-code-123")

    def test_exchange_code_success(self):
        client = KiloOAuthClient(client_id="client-abc")
        client._pending_verifier = "verifier-xyz"
        client._pending_state = "state-123"

        with patch("safety.kilo_oauth.requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {
                "access_token": "access-token",
                "refresh_token": "refresh-token",
                "expires_in": 600,
                "scope": "kilo-gateway:inference",
            }
            mock_post.return_value = mock_response

            token_data = client.exchange_code_for_tokens("auth-code-123")
            assert token_data.access_token == "access-token"
            assert token_data.refresh_token == "refresh-token"
            assert token_data.expires_in == 600
            assert client.is_authenticated()

    def test_refresh_access_token_no_refresh(self):
        client = KiloOAuthClient(client_id="client-abc")
        token = KiloTokenData(
            access_token="old-token",
            refresh_token=None,
            expires_in=600,
            scope="kilo-gateway:inference",
        )
        client._token_data = token
        with pytest.raises(KiloOAuthError):
            client._refresh_access_token()

    def test_revoke_tokens(self):
        client = KiloOAuthClient(client_id="client-abc")
        token = KiloTokenData(
            access_token="access-token",
            refresh_token="refresh-token",
            expires_in=600,
            scope="kilo-gateway:inference",
        )
        client._token_data = token

        with patch("safety.kilo_oauth.requests.post") as mock_post:
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_post.return_value = mock_response

            client.revoke_tokens()
            assert client._token_data is None
            assert client.client_id is None
            assert not client.is_authenticated()

    def test_get_connection_info_disconnected(self):
        client = KiloOAuthClient()
        info = client.get_connection_info()
        assert info["connected"] is False
        assert info["status"] == "Disconnected"
        assert info["has_refresh_token"] is False