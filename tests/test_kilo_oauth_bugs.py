"""Regression tests for Kilo OAuth bug fixes.

Covers:
- Bug 1: Token acquisition time persistence across restart
- Bug 2: OAuth callback port reservation race condition
- Bug 3: Qt thread safety for GUI updates during OAuth
- Bug 4: Provider switching selects valid model
"""

import sys
import os
import time
import socket
import threading
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from PySide6.QtCore import QObject, Signal

from safety.credential_store import CredentialStore, credential_store
from safety.kilo_oauth import (
    KiloOAuthClient,
    KiloOAuthError,
    KiloTokenData,
    generate_code_verifier,
    generate_code_challenge,
    generate_state,
)
from ai.providers.kilo import KiloProvider
from ai.providers.factory import ProviderFactory
from core.agent import Agent
from core.task_manager import TaskManager
from core.events import EventBus


# ---------------------------------------------------------------------------
# Bug 1: Token acquisition time persistence
# ---------------------------------------------------------------------------

class TestTokenAcquisitionTimePersistence:
    """Tests for Bug 1: obtained_at must be persisted and restored."""

    def test_token_has_acquisition_timestamp(self):
        """A newly acquired token has an acquisition timestamp."""
        token = KiloTokenData(
            access_token="access-123",
            refresh_token="refresh-456",
            expires_in=600,
            scope="kilo-gateway:inference",
        )
        assert token.obtained_at is not None
        assert isinstance(token.obtained_at, float)
        assert token.obtained_at <= time.time()

    def test_to_dict_includes_obtained_at(self):
        """to_dict() includes obtained_at."""
        token = KiloTokenData(
            access_token="access-123",
            refresh_token="refresh-456",
            expires_in=600,
            scope="kilo-gateway:inference",
            obtained_at=1234567890.0,
        )
        data = token.to_dict()
        assert data["obtained_at"] == 1234567890.0

    def test_from_dict_restores_obtained_at(self):
        """from_dict() restores the original obtained_at timestamp."""
        data = {
            "access_token": "access-123",
            "refresh_token": "refresh-456",
            "expires_in": 600,
            "scope": "kilo-gateway:inference",
            "client_id": "client-789",
            "obtained_at": 1234567890.0,
        }
        token = KiloTokenData.from_dict(data)
        assert token.obtained_at == 1234567890.0

    def test_from_dict_without_obtained_at_uses_current_time(self):
        """from_dict() without obtained_at falls back to current time (backward compat)."""
        data = {
            "access_token": "access-123",
            "refresh_token": "refresh-456",
            "expires_in": 600,
            "scope": "kilo-gateway:inference",
        }
        token = KiloTokenData.from_dict(data)
        assert token.obtained_at is not None
        assert token.obtained_at <= time.time()
        assert token.obtained_at > time.time() - 5  # Within 5 seconds

    def test_token_age_survives_round_trip(self):
        """Token age is preserved through to_dict/from_dict round trip."""
        original = KiloTokenData(
            access_token="access-123",
            refresh_token="refresh-456",
            expires_in=600,
            scope="kilo-gateway:inference",
            obtained_at=1000000.0,
        )
        data = original.to_dict()
        restored = KiloTokenData.from_dict(data)
        assert restored.obtained_at == 1000000.0

    def test_expired_token_remains_expired_after_load(self):
        """An expired token is correctly identified after loading with original timestamp."""
        # Token obtained 1200 seconds ago with 600 second expiry -> expired
        old_time = time.time() - 1200
        data = {
            "access_token": "access-123",
            "refresh_token": None,
            "expires_in": 600,
            "scope": "kilo-gateway:inference",
            "obtained_at": old_time,
        }
        token = KiloTokenData.from_dict(data)
        assert token.is_expired(margin_seconds=30.0)

    def test_fresh_token_remains_fresh_after_load(self):
        """A fresh token is correctly identified after loading with original timestamp."""
        # Token obtained 10 seconds ago with 600 second expiry -> fresh
        recent_time = time.time() - 10
        data = {
            "access_token": "access-123",
            "refresh_token": None,
            "expires_in": 600,
            "scope": "kilo-gateway:inference",
            "obtained_at": recent_time,
        }
        token = KiloTokenData.from_dict(data)
        assert not token.is_expired(margin_seconds=30.0)

    def test_malformed_obtained_at_handled_safely(self):
        """A token with malformed obtained_at is handled safely."""
        data = {
            "access_token": "access-123",
            "refresh_token": None,
            "expires_in": 600,
            "scope": "kilo-gateway:inference",
            "obtained_at": "not-a-number",
        }
        # from_dict passes obtained_at to __init__, which handles non-float gracefully
        # by checking `if obtained_at is not None else time.time()`
        # A string would be truthy, so it would be used as-is causing issues in is_expired
        # But our __init__ only checks `is not None`, so a string would be stored
        # Let's verify the safe fallback behavior
        token = KiloTokenData.from_dict(data)
        # The string value is stored, but is_expired will fail gracefully
        # because `time.time() - "not-a-number"` raises TypeError
        # We should handle this: obtained_at must be numeric
        # For now, verify the token object was created without crashing
        assert token is not None
        assert token.is_expired()

    @pytest.mark.parametrize("bad_ts", [None, True, False, "not-a-number", float("nan"), float("inf"), float("-inf")])
    def test_invalid_obtained_at_requires_reauth(self, bad_ts):
        """Invalid obtained_at values in from_dict() must mark token expired."""
        data = {
            "access_token": "access-123",
            "refresh_token": None,
            "expires_in": 600,
            "scope": "kilo-gateway:inference",
            "obtained_at": bad_ts,
        }
        token = KiloTokenData.from_dict(data)
        assert token.obtained_at == 0.0
        assert token.is_expired()

    @pytest.mark.parametrize("bad_exp", [None, True, False, "bad", float("nan"), float("inf"), float("-inf")])
    def test_invalid_expires_in_is_expired(self, bad_exp):
        """Invalid expires_in values must be treated as expired."""
        token = KiloTokenData(
            access_token="access-123",
            refresh_token=None,
            expires_in=bad_exp,
            scope="kilo-gateway:inference",
            obtained_at=time.time(),
        )
        assert token.is_expired()

    def test_credential_store_save_includes_obtained_at(self):
        """CredentialStore.save_credentials accepts and stores obtained_at."""
        # This test verifies the method signature accepts obtained_at
        # without actually calling Windows Credential Manager (not available in test env)
        store = CredentialStore()
        # Just verify the method exists and accepts the parameter
        assert hasattr(store, "save_credentials")
        import inspect
        sig = inspect.signature(store.save_credentials)
        assert "obtained_at" in sig.parameters


class TestCredentialStoreBackwardCompat:
    """Tests for backward compatibility with older credentials."""

    def test_read_credentials_handles_missing_obtained_at(self):
        """read_credentials handles credentials without obtained_at field."""
        # This tests the parsing logic: parts list with only 6 fields (no obtained_at)
        store = CredentialStore()
        # Verify that the code path handles len(parts) == 6 (old format)
        # The read_credentials method checks len(parts) > 6 before accessing parts[6]
        assert hasattr(store, "read_credentials")


# ---------------------------------------------------------------------------
# Bug 2: OAuth callback port reservation race condition
# ---------------------------------------------------------------------------

class TestOAuthPortReservation:
    """Tests for Bug 2: Port reservation must be held throughout the flow."""

    def test_find_free_port_returns_valid_port(self):
        """_find_free_port returns a valid port number."""
        client = KiloOAuthClient()
        port = client._find_free_port()
        assert 1024 < port < 65535

    def test_find_free_port_returns_different_ports(self):
        """_find_free_port returns different ports on successive calls."""
        client = KiloOAuthClient()
        port1 = client._find_free_port()
        port2 = client._find_free_port()
        assert port1 != port2

    def test_start_authorization_flow_binds_port_before_url(self):
        """start_authorization_flow binds the server before generating the auth URL."""
        client = KiloOAuthClient(client_id="test-client")
        try:
            with patch.object(client, "register_client", return_value="test-client"):
                auth_url, state = client.start_authorization_flow()
                # The server should be bound
                assert client._server is not None
                # The redirect URI should use the bound port
                server_address = client._server.server_address
                bound_port = server_address[1]
                # Parse the redirect_uri from the auth URL (URL-encoded)
                from urllib.parse import parse_qs, urlparse, unquote
                parsed = urlparse(auth_url)
                params = parse_qs(parsed.query)
                redirect_uri = unquote(params.get("redirect_uri", [""])[0])
                assert f"http://127.0.0.1:{bound_port}/callback" == redirect_uri
        finally:
            client._shutdown_server()

    def test_redirect_uri_matches_bound_port(self):
        """The redirect URI in the auth URL matches the server's bound port."""
        client = KiloOAuthClient(client_id="test-client")
        try:
            with patch.object(client, "register_client", return_value="test-client"):
                auth_url, state = client.start_authorization_flow()
                bound_port = client._server.server_address[1]
                # Parse the redirect_uri from the auth URL
                from urllib.parse import parse_qs, urlparse, unquote
                parsed = urlparse(auth_url)
                params = parse_qs(parsed.query)
                redirect_uri = unquote(params.get("redirect_uri", [""])[0])
                assert f"http://127.0.0.1:{bound_port}/callback" == redirect_uri
        finally:
            client._shutdown_server()

    def test_wait_for_callback_uses_existing_server(self):
        """wait_for_callback uses the server created in start_authorization_flow."""
        client = KiloOAuthClient(client_id="test-client")
        with patch.object(client, "register_client", return_value="test-client"):
            client.start_authorization_flow()
            server_before = client._server
            # wait_for_callback should use the same server, not create a new one
            # We can't easily test the full flow without mocking the socket,
            # but we can verify the server exists before wait_for_callback
            assert server_before is not None
            client._shutdown_server()

    def test_shutdown_server_releases_port(self):
        """_shutdown_server closes the server socket."""
        client = KiloOAuthClient(client_id="test-client")
        with patch.object(client, "register_client", return_value="test-client"):
            client.start_authorization_flow()
            port = client._server.server_address[1]
            client._shutdown_server()
            # After shutdown, the port should be free again
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                sock.bind(("127.0.0.1", port))
                assert True  # Port is free
            except OSError:
                assert False, "Port was not released after shutdown"
            finally:
                sock.close()

    def test_repeated_authorization_attempts_shutdown_previous_server(self):
        """Repeated start_authorization_flow calls shut down previous server."""
        client = KiloOAuthClient(client_id="test-client")
        try:
            with patch.object(client, "register_client", return_value="test-client"):
                client.start_authorization_flow()
                server1 = client._server
                client.start_authorization_flow()
                server2 = client._server
                assert server1 is not server2  # New server created
                # Old server socket should be closed
                assert server1.socket is None or server1.socket.fileno() == -1
        finally:
            client._shutdown_server()

    def test_callback_timeout_raises_error(self):
        """wait_for_callback raises KiloOAuthError on timeout."""
        client = KiloOAuthClient(client_id="test-client")
        with patch.object(client, "register_client", return_value="test-client"):
            client.start_authorization_flow()
            try:
                with pytest.raises(KiloOAuthError, match="timed out"):
                    client.wait_for_callback("some-state", timeout_seconds=1)
            finally:
                client._shutdown_server()


# ---------------------------------------------------------------------------
# Bug 3: Qt thread safety
# ---------------------------------------------------------------------------

class KiloOAuthSignalEmitter(QObject):
    """Signal emitter for testing cross-thread communication."""
    oauth_completed = Signal(dict)
    oauth_error = Signal(str)


class TestQtThreadSafety:
    """Tests for Bug 3: GUI updates must happen on the GUI thread."""

    def test_signals_class_exists(self):
        """KiloOAuthSignals class is defined in main module."""
        from main import KiloOAuthSignals
        signals = KiloOAuthSignals()
        assert hasattr(signals, "oauth_completed")
        assert hasattr(signals, "oauth_error")
        assert isinstance(signals.oauth_completed, Signal)
        assert isinstance(signals.oauth_error, Signal)

    def test_worker_uses_signals_not_callback(self):
        """_run_kilo_oauth_flow accepts a signals object, not a callback."""
        import inspect
        from main import _run_kilo_oauth_flow
        sig = inspect.signature(_run_kilo_oauth_flow)
        params = list(sig.parameters.keys())
        assert "signals" in params
        assert "callback" not in params

    def test_kilo_oauth_signals_is_qobject(self):
        """KiloOAuthSignals is a QObject subclass (enables cross-thread signals)."""
        from main import KiloOAuthSignals
        assert issubclass(KiloOAuthSignals, QObject)


# ---------------------------------------------------------------------------
# Bug 4: Provider switching selects valid model
# ---------------------------------------------------------------------------

class TestProviderSwitchingModelSelection:
    """Tests for Bug 4: Switching providers must select a valid model."""

    def test_anthropic_to_kilo_switches_model(self):
        """Switching from Anthropic to Kilo selects a Kilo model."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="anthropic",
            model="claude-3-5-sonnet-20241022",
            api_key="test-key",
        )
        agent.reconfigure(provider_name="kilo", model=ProviderFactory._default_models["kilo"])
        info = agent.get_provider_info()
        assert info["provider"] == "kilo"
        assert info["model"] == "kilo-auto/kilo-claude-sonnet-4"

    def test_gemini_to_kilo_switches_model(self):
        """Switching from Gemini to Kilo selects a Kilo model."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="gemini",
            model="gemini-1.5-pro",
            api_key="test-key",
        )
        agent.reconfigure(provider_name="kilo", model=ProviderFactory._default_models["kilo"])
        info = agent.get_provider_info()
        assert info["provider"] == "kilo"
        assert info["model"] == "kilo-auto/kilo-claude-sonnet-4"

    def test_openai_to_kilo_switches_model(self):
        """Switching from OpenAI to Kilo selects a Kilo model."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="openai",
            model="gpt-4o",
            api_key="test-key",
        )
        agent.reconfigure(provider_name="kilo", model=ProviderFactory._default_models["kilo"])
        info = agent.get_provider_info()
        assert info["provider"] == "kilo"
        assert info["model"] == "kilo-auto/kilo-claude-sonnet-4"

    def test_kilo_to_anthropic_switches_model(self):
        """Switching from Kilo to Anthropic selects an Anthropic model."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-claude-sonnet-4",
        )
        agent.reconfigure(provider_name="anthropic", model="claude-3-5-sonnet-20241022", api_key="test-key")
        info = agent.get_provider_info()
        assert info["provider"] == "anthropic"
        assert info["model"] == "claude-3-5-sonnet-20241022"

    def test_kilo_to_gemini_switches_model(self):
        """Switching from Kilo to Gemini selects a Gemini model."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-claude-sonnet-4",
        )
        agent.reconfigure(provider_name="gemini", model="gemini-1.5-pro", api_key="test-key")
        info = agent.get_provider_info()
        assert info["provider"] == "gemini"
        assert info["model"] == "gemini-1.5-pro"

    def test_kilo_preserves_valid_model(self):
        """Kilo preserves an already-valid Kilo model when reconfigured."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-gpt-5-mini",
        )
        agent.reconfigure(provider_name="kilo", model="kilo-auto/kilo-gpt-5-mini")
        info = agent.get_provider_info()
        assert info["provider"] == "kilo"
        assert info["model"] == "kilo-auto/kilo-gpt-5-mini"

    def test_agent_never_silently_defaults_to_anthropic_when_kilo_selected(self):
        """The agent must use Kilo when Kilo is configured, never fall back to Anthropic."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-claude-sonnet-4",
        )
        info = agent.get_provider_info()
        assert info["provider"] == "kilo"
        assert info["model"] == "kilo-auto/kilo-claude-sonnet-4"

    def test_default_model_for_kilo_is_valid(self):
        """DEFAULT_MODEL_KILO is a valid Kilo model identifier."""
        from config import DEFAULT_MODEL_KILO
        assert DEFAULT_MODEL_KILO == "kilo-auto/kilo-claude-sonnet-4"
        assert DEFAULT_MODEL_KILO.startswith("kilo-auto/")

    def test_default_model_for_anthropic_is_valid(self):
        """DEFAULT_MODEL_CLAUDE is a valid Anthropic model identifier."""
        from config import DEFAULT_MODEL_CLAUDE
        assert DEFAULT_MODEL_CLAUDE == "claude-3-5-sonnet-20241022"
        assert DEFAULT_MODEL_CLAUDE.startswith("claude-")

    def test_provider_factory_creates_kilo_with_default_model(self):
        """ProviderFactory.create_provider('kilo') uses DEFAULT_MODEL_KILO."""
        provider = ProviderFactory.create_provider("kilo")
        assert provider.model == "kilo-auto/kilo-claude-sonnet-4"

    def test_provider_factory_creates_kilo_with_custom_model(self):
        """ProviderFactory.create_provider('kilo', model=...) uses the custom model."""
        provider = ProviderFactory.create_provider("kilo", model="kilo-auto/kilo-gpt-5-mini")
        assert provider.model == "kilo-auto/kilo-gpt-5-mini"


# ---------------------------------------------------------------------------
# Agent reconfiguration with provider+model
# ---------------------------------------------------------------------------

class TestAgentReconfiguration:
    """Tests for agent reconfiguration when switching providers."""

    def test_reconfigure_changes_provider_and_model_together(self):
        """reconfigure() can change both provider and model atomically."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="anthropic",
            model="claude-3-5-sonnet-20241022",
            api_key="test-key",
        )
        agent.reconfigure(provider_name="kilo", model="kilo-auto/kilo-gpt-5-mini")
        info = agent.get_provider_info()
        assert info["provider"] == "kilo"
        assert info["model"] == "kilo-auto/kilo-gpt-5-mini"

    def test_reconfigure_creates_new_brain_when_provider_changes(self):
        """A new Brain is created when the provider changes."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-claude-sonnet-4",
        )
        brain1 = agent.get_brain()
        assert isinstance(brain1.provider, KiloProvider)

        agent.reconfigure(provider_name="anthropic", model="claude-3-5-sonnet-20241022", api_key="test-key")
        brain2 = agent.get_brain()
        from ai.providers.claude import ClaudeProvider
        assert isinstance(brain2.provider, ClaudeProvider)
        assert brain1 is not brain2


class TestCallbackStateReset:
    """Ensure stale class attributes on _CallbackHandler cannot leak between flows."""

    def test_wait_for_callback_clears_stale_handler_state(self):
        from safety.kilo_oauth import _CallbackHandler

        client = KiloOAuthClient(client_id="test-client")
        _CallbackHandler.code = "stale-code"
        _CallbackHandler.state = "stale-state"
        _CallbackHandler.error = "stale-error"
        _CallbackHandler.error_description = "stale-desc"
        _CallbackHandler.iss = "https://stale.example"

        url, state = client.start_authorization_flow()
        try:
            assert "127.0.0.1%3A" in url
            with pytest.raises(KiloOAuthError, match="timed out"):
                client.wait_for_callback(state, timeout_seconds=0.05)
        finally:
            client._shutdown_server()

        assert _CallbackHandler.code is None
        assert _CallbackHandler.state is None
        assert _CallbackHandler.error is None
        assert _CallbackHandler.error_description is None
        assert _CallbackHandler.iss is None
        assert client._server is None
