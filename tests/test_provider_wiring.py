"""Acceptance tests for AI provider wiring.

Verifies that the provider selected in settings actually powers the
autonomous agent, using mocked network responses.
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from unittest.mock import patch, MagicMock

from core.agent import Agent, AgentConfig
from core.task_manager import TaskManager
from core.events import EventBus
from ai.providers.factory import ProviderFactory
from ai.providers.claude import ClaudeProvider
from ai.providers.gemini import GeminiProvider
from ai.providers.kilo import KiloProvider
from ai.providers.openai_provider import OpenAIProvider
from ai.providers.base import AIResponse


class TestProviderFactorySelection:
    """ProviderFactory must create the requested provider, not default to Anthropic."""

    def test_create_anthropic_provider(self):
        provider = ProviderFactory.create_provider(
            "anthropic", model="claude-3-5-sonnet-20241022", api_key="test-key"
        )
        assert isinstance(provider, ClaudeProvider)
        assert provider.model == "claude-3-5-sonnet-20241022"

    def test_create_gemini_provider(self):
        provider = ProviderFactory.create_provider(
            "gemini", model="gemini-1.5-pro", api_key="test-key"
        )
        assert isinstance(provider, GeminiProvider)
        assert provider.model == "gemini-1.5-pro"

    def test_create_openai_provider(self):
        provider = ProviderFactory.create_provider(
            "openai", model="gpt-4o", api_key="test-key"
        )
        assert isinstance(provider, OpenAIProvider)
        assert provider.model == "gpt-4o"

    def test_create_kilo_provider(self):
        provider = ProviderFactory.create_provider(
            "kilo", model="kilo-auto/kilo-claude-sonnet-4"
        )
        assert isinstance(provider, KiloProvider)
        assert provider.model == "kilo-auto/kilo-claude-sonnet-4"

    def test_create_kilo_provider_without_api_key(self):
        """Kilo must not require an API key (uses OAuth)."""
        provider = ProviderFactory.create_provider("kilo")
        assert isinstance(provider, KiloProvider)

    def test_unknown_provider_raises_clear_error(self):
        with pytest.raises(ValueError, match="Unknown provider"):
            ProviderFactory.create_provider("nonexistent")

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


class TestAgentProviderReconfiguration:
    """Changing settings must update the agent's provider at runtime."""

    def test_agent_stores_provider_configuration(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="anthropic",
            model="claude-3-5-sonnet-20241022",
            api_key="test-key",
        )
        info = agent.get_provider_info()
        assert info["provider"] == "anthropic"
        assert info["model"] == "claude-3-5-sonnet-20241022"
        assert info["has_api_key"] is True

    def test_agent_reconfigure_changes_provider(self):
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

    def test_agent_reconfigure_partial_update(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="anthropic",
            model="claude-3-5-sonnet-20241022",
            api_key="test-key",
        )
        agent.reconfigure(model="claude-3-opus-20240229")
        info = agent.get_provider_info()
        assert info["provider"] == "anthropic"
        assert info["model"] == "claude-3-opus-20240229"

    def test_brain_uses_configured_provider(self):
        """Brain created by the agent must use the configured provider class."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-claude-sonnet-4",
        )
        brain = agent.get_brain()
        assert isinstance(brain.provider, KiloProvider)
        assert brain.provider.model == "kilo-auto/kilo-claude-sonnet-4"

    def test_brain_uses_anthropic_when_configured(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="anthropic",
            model="claude-3-5-sonnet-20241022",
            api_key="test-key",
        )
        brain = agent.get_brain()
        assert isinstance(brain.provider, ClaudeProvider)

    def test_brain_uses_gemini_when_configured(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="gemini",
            model="gemini-1.5-pro",
            api_key="test-key",
        )
        brain = agent.get_brain()
        assert isinstance(brain.provider, GeminiProvider)

    def test_brain_uses_openai_when_configured(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="openai",
            model="gpt-4o",
            api_key="test-key",
        )
        brain = agent.get_brain()
        assert isinstance(brain.provider, OpenAIProvider)


class TestProviderRequestRouting:
    """Verify that the selected provider's model is used for actual requests."""

    @patch("ai.providers.kilo.KiloGatewayClient.chat_completion")
    def test_kilo_request_uses_configured_model(self, mock_chat_completion):
        mock_chat_completion.return_value = {
            "success": True,
            "content": '{"action": "click_cell", "target": "A1"}',
            "model": "kilo-auto/kilo-gpt-5-mini",
            "usage": {},
        }

        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-gpt-5-mini",
        )
        brain = agent.get_brain()
        response = brain.provider.complete("Plan a task", system_prompt="You are helpful")
        assert response.success
        assert response.model == "kilo-auto/kilo-gpt-5-mini"
        assert response.provider == "kilo"
        mock_chat_completion.assert_called_once()
        # Verify the model passed to the gateway matches the configured model
        call_kwargs = mock_chat_completion.call_args[1]
        assert call_kwargs["model"] == "kilo-auto/kilo-gpt-5-mini"

    @patch("ai.providers.claude.anthropic")
    def test_anthropic_request_uses_configured_model(self, mock_anthropic):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_block = MagicMock()
        mock_block.text = "Plan result"
        mock_response.content = [mock_block]
        mock_response.usage.input_tokens = 10
        mock_response.usage.output_tokens = 5
        mock_client.messages.create.return_value = mock_response
        mock_anthropic.Anthropic.return_value = mock_client

        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="anthropic",
            model="claude-3-opus-20240229",
            api_key="test-key",
        )
        brain = agent.get_brain()
        response = brain.provider.complete("Plan a task")
        assert response.success
        assert response.model == "claude-3-opus-20240229"
        mock_anthropic.Anthropic.assert_called_once_with(api_key="test-key")

    @patch("ai.providers.openai_provider.OpenAI")
    def test_openai_request_uses_configured_model(self, mock_openai):
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_choice = MagicMock()
        mock_choice.message.content = "Plan result"
        mock_response.choices = [mock_choice]
        mock_response.usage.prompt_tokens = 10
        mock_response.usage.completion_tokens = 5
        mock_client.chat.completions.create.return_value = mock_response
        mock_openai.return_value = mock_client

        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="openai",
            model="gpt-4o-mini",
            api_key="test-key",
        )
        brain = agent.get_brain()
        response = brain.provider.complete("Plan a task")
        assert response.success
        assert response.model == "gpt-4o-mini"
        assert response.provider == "openai"
        mock_openai.assert_called_once_with(api_key="test-key", base_url=None)


class TestUnavailableProvider:
    """An unavailable provider must produce a clear error, not silently fail."""

    def test_create_provider_without_api_key_for_non_kilo(self):
        """Non-Kilo providers without an API key must raise a clear error."""
        with pytest.raises(ValueError, match="No API key available"):
            ProviderFactory.create_provider("anthropic")

    def test_validate_provider_returns_false_without_key(self):
        valid, message = ProviderFactory.validate_provider("anthropic")
        assert not valid
        assert "No API key" in message

    def test_kilo_provider_always_valid(self):
        valid, message = ProviderFactory.validate_provider("kilo")
        assert valid
        assert message == "OK"

    def test_agent_with_unauthenticated_kilo_returns_error_response(self):
        """Agent with Kilo but no authentication returns an error response, not a crash."""
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-claude-sonnet-4",
        )
        brain = agent.get_brain()
        response = brain.provider.complete("Test prompt")
        # Not authenticated, so the request fails gracefully
        assert not response.success
        assert response.provider == "kilo"
        assert response.error is not None


class TestModelChangeUpdatesActualRequest:
    """Changing the model must change the model used in actual requests."""

    def test_reconfigure_changes_brain_provider_model(self):
        manager = TaskManager()
        bus = EventBus()
        agent = Agent(
            task_manager=manager,
            event_bus=bus,
            provider_name="kilo",
            model="kilo-auto/kilo-claude-sonnet-4",
        )
        brain1 = agent.get_brain()
        assert brain1.provider.model == "kilo-auto/kilo-claude-sonnet-4"

        agent.reconfigure(model="kilo-auto/kilo-gpt-5-mini")
        brain2 = agent.get_brain()
        assert brain2.provider.model == "kilo-auto/kilo-gpt-5-mini"

    def test_reconfigure_creates_new_brain_when_provider_changes(self):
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
        assert isinstance(brain2.provider, ClaudeProvider)
        assert brain1 is not brain2  # new brain for new provider
