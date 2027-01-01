"""Tests for AI modules."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from ai.providers.base import AIProvider, AIResponse
from ai.providers.factory import ProviderFactory
from ai.planner import Planner
from ai.memory import Memory, ActionRecord


class TestAIResponse:
    """Tests for AI response data class."""

    def test_ai_response_creation(self):
        response = AIResponse(
            content="Hello",
            model="test-model",
            provider="test-provider",
            success=True,
        )
        assert response.content == "Hello"
        assert response.model == "test-model"
        assert response.provider == "test-provider"
        assert response.success
        assert response.error is None

    def test_ai_response_error(self):
        response = AIResponse(
            content="",
            model="test",
            provider="test",
            success=False,
            error="API error",
        )
        assert not response.success
        assert response.error == "API error"


class TestMemory:
    """Tests for memory system."""

    def test_memory_creation(self):
        memory = Memory()
        assert memory is not None

    def test_record_action(self):
        memory = Memory()
        memory.record_action({"type": "click"}, {"success": True})
        recent = memory.get_recent_actions()
        assert len(recent) == 1
        assert recent[0].action == {"type": "click"}
        assert recent[0].result == {"success": True}

    def test_get_context(self):
        memory = Memory()
        memory.set_variable("key", "value")
        context = memory.get_context()
        assert context["variables"]["key"] == "value"

    def test_get_variable(self):
        memory = Memory()
        memory.set_variable("test_key", 42)
        assert memory.get_variable("test_key") == 42
        assert memory.get_variable("nonexistent", "default") == "default"

    def test_clear(self):
        memory = Memory()
        memory.record_action({}, {})
        memory.set_variable("x", 1)
        memory.clear()
        assert len(memory.get_recent_actions()) == 0
        assert memory.get_variable("x") is None


class TestPlanner:
    """Tests for task planner."""

    def test_planner_creation(self):
        class MockProvider:
            def complete(self, prompt, system_prompt=None, **kwargs):
                from ai.providers.base import AIResponse
                return AIResponse(
                    content='{"worksheets": ["Sheet1"]}',
                    model="test",
                    provider="test",
                    success=True,
                )

        provider = MockProvider()
        planner = Planner(provider)
        assert planner is not None

    def test_planner_parse_plan(self):
        class MockProvider:
            def complete(self, prompt, system_prompt=None, **kwargs):
                from ai.providers.base import AIResponse
                return AIResponse(
                    content='{"worksheets": ["Data", "Summary"], "formulas": []}',
                    model="test",
                    provider="test",
                    success=True,
                )

        provider = MockProvider()
        planner = Planner(provider)
        plan = planner.create_plan("Test instruction", {})
        assert "worksheets" in plan
        assert "Data" in plan["worksheets"]

    def test_planner_parse_invalid_json(self):
        class MockProvider:
            def complete(self, prompt, system_prompt=None, **kwargs):
                from ai.providers.base import AIResponse
                return AIResponse(
                    content="not valid json",
                    model="test",
                    provider="test",
                    success=True,
                )

        provider = MockProvider()
        planner = Planner(provider)
        plan = planner.create_plan("Test instruction", {})
        # Should return default plan on parse failure
        assert "worksheets" in plan


class TestProviderFactory:
    """Tests for provider factory."""

    def test_get_available_providers(self):
        providers = ProviderFactory.get_available_providers()
        assert "anthropic" in providers
        assert "gemini" in providers
        assert "openai" in providers

    def test_validate_provider_no_key(self):
        valid, message = ProviderFactory.validate_provider("anthropic")
        # No API key set, should be invalid
        assert not valid


class TestGeminiProviderMigration:
    """Unit tests for GeminiProvider migrated to google-genai SDK."""

    def test_gemini_complete_success_with_system_instruction(self):
        from unittest.mock import MagicMock, patch
        from ai.providers.gemini import GeminiProvider

        mock_response = MagicMock()
        mock_response.text = "OK"
        mock_response.usage_metadata = MagicMock(
            prompt_token_count=10,
            candidates_token_count=2,
            total_token_count=12,
        )

        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response

        with patch("ai.providers.gemini.genai.Client", return_value=mock_client) as client_cls:
            provider = GeminiProvider(api_key="test-key", model="gemini-1.5-flash")
            client_cls.assert_called_once_with(api_key="test-key")

            result = provider.complete("Ping", system_prompt="Reply OK", max_tokens=128, temperature=0.1)

        assert result.success is True
        assert result.content == "OK"
        assert result.provider == "gemini"
        assert result.model == "gemini-1.5-flash"
        assert result.usage == {"prompt_tokens": 10, "completion_tokens": 2, "total_tokens": 12}

        call_kwargs = mock_client.models.generate_content.call_args.kwargs
        assert call_kwargs["model"] == "gemini-1.5-flash"
        assert call_kwargs["contents"] == "Ping"
        assert call_kwargs["config"].system_instruction == "Reply OK"
        assert call_kwargs["config"].max_output_tokens == 128

    def test_gemini_complete_handles_exception(self):
        from unittest.mock import MagicMock, patch
        from ai.providers.gemini import GeminiProvider

        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = RuntimeError("quota exceeded")

        with patch("ai.providers.gemini.genai.Client", return_value=mock_client):
            provider = GeminiProvider(api_key="test-key")
            result = provider.complete("Ping")

        assert result.success is False
        assert result.content == ""
        assert "quota exceeded" in (result.error or "")

    def test_gemini_validate_connection_and_models(self):
        from unittest.mock import MagicMock, patch
        from ai.providers.gemini import GeminiProvider

        mock_response = MagicMock()
        mock_response.text = "OK"
        mock_response.usage_metadata = None
        mock_client = MagicMock()
        mock_client.models.generate_content.return_value = mock_response

        with patch("ai.providers.gemini.genai.Client", return_value=mock_client):
            provider = GeminiProvider(api_key="test-key")
            assert provider.validate_connection() is True
            models = provider.get_available_models()
            assert "gemini-1.5-pro" in models
            assert "gemini-1.5-flash" in models