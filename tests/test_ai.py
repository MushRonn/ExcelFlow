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