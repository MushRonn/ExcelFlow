"""Tests for Kilo AI provider and factory integration."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import patch, MagicMock

from ai.providers.base import AIResponse
from ai.providers.factory import ProviderFactory
from ai.providers.kilo import KiloProvider


class TestKiloProvider:
    """Tests for KiloProvider."""

    def test_provider_creation(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        assert provider.model == "kilo-auto/kilo-claude-sonnet-4"
        assert provider.provider == "kilo"  # set by AIResponse, check via complete
        assert not provider.is_authenticated()
        assert provider.get_connection_status() == "Disconnected"

    def test_provider_is_ai_provider(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        from ai.providers.base import AIProvider
        assert isinstance(provider, AIProvider)

    def test_complete_no_auth(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        response = provider.complete("Hello")
        assert not response.success
        assert response.provider == "kilo"
        assert response.model == "kilo-auto/kilo-claude-sonnet-4"

    def test_complete_with_system_prompt(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        response = provider.complete("Hello", system_prompt="You are helpful")
        assert not response.success  # No auth, so it will fail
        assert response.provider == "kilo"

    def test_validate_connection_no_auth(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        assert not provider.validate_connection()

    def test_get_available_models(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        models = provider.get_available_models()
        assert isinstance(models, list)
        assert len(models) > 0
        assert "kilo-auto/kilo-claude-sonnet-4" in models

    def test_disconnect_when_not_connected(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        # Should not raise
        provider.disconnect()

    def test_get_connection_info(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        info = provider.get_connection_info()
        assert info["connected"] is False
        assert info["status"] == "Disconnected"


class TestKiloFactoryIntegration:
    """Tests for Kilo provider registration in ProviderFactory."""

    def test_kilo_in_available_providers(self):
        providers = ProviderFactory.get_available_providers()
        assert "kilo" in providers
        assert "anthropic" in providers
        assert "gemini" in providers
        assert "openai" in providers

    def test_create_kilo_provider_no_key(self):
        # Kilo should not require an API key
        provider = ProviderFactory.create_provider("kilo")
        assert isinstance(provider, KiloProvider)
        assert provider.model == "kilo-auto/kilo-claude-sonnet-4"

    def test_create_kilo_provider_with_model(self):
        provider = ProviderFactory.create_provider("kilo", model="kilo-auto/kilo-gpt-5-mini")
        assert isinstance(provider, KiloProvider)
        assert provider.model == "kilo-auto/kilo-gpt-5-mini"

    def test_validate_provider_kilo(self):
        valid, message = ProviderFactory.validate_provider("kilo")
        assert valid
        assert message == "OK"

    def test_validate_provider_unknown(self):
        valid, message = ProviderFactory.validate_provider("unknown")
        assert not valid
        assert "Unknown provider" in message

    def test_create_unknown_provider(self):
        with pytest.raises(ValueError):
            ProviderFactory.create_provider("unknown")

    def test_other_providers_still_require_key(self):
        # Anthropic should still require an API key
        valid, message = ProviderFactory.validate_provider("anthropic")
        assert not valid
        assert "No API key" in message


class TestKiloResponseFormat:
    """Tests that KiloProvider returns proper AIResponse format."""

    def test_ai_response_fields(self):
        provider = KiloProvider(api_key="", model="kilo-auto/kilo-claude-sonnet-4")
        response = provider.complete("Test prompt")
        assert isinstance(response, AIResponse)
        assert hasattr(response, "content")
        assert hasattr(response, "model")
        assert hasattr(response, "provider")
        assert hasattr(response, "usage")
        assert hasattr(response, "success")
        assert hasattr(response, "error")
        assert response.provider == "kilo"
