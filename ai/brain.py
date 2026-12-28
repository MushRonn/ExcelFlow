"""AI Brain for AutoExcel.

The brain interprets natural-language instructions and translates them
into structured spreadsheet tasks and actions.
"""

from __future__ import annotations

from typing import Any, Optional

from ai.providers.factory import ProviderFactory
from ai.planner import Planner
from ai.memory import Memory
from ai.prompts import PLANNING_PROMPT, ACTION_PROMPT, VERIFICATION_PROMPT


class Brain:
    """The AI brain that plans and reasons about Excel tasks."""

    def __init__(
        self,
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        memory: Optional[Memory] = None,
    ) -> None:
        self.provider = ProviderFactory.create_provider(
            provider_name=provider_name,
            model=model,
            api_key=api_key,
        )
        self.planner = Planner(self.provider)
        self.memory = memory or Memory()

    def plan_task(self, instruction: str) -> dict[str, Any]:
        """Create a high-level plan for a natural-language instruction."""
        context = self.memory.get_context()
        return self.planner.create_plan(instruction, context)

    def plan_next_action(
        self,
        instruction: str,
        observation: dict[str, Any],
    ) -> dict[str, Any]:
        """Determine the next action based on current observation."""
        context = self.memory.get_context()
        return self.planner.next_action(instruction, observation, context)

    def verify_result(
        self,
        action_result: dict[str, Any],
        expected: dict[str, Any],
    ) -> dict[str, Any]:
        """Verify that an action produced the expected result."""
        prompt = VERIFICATION_PROMPT.format(
            action_result=action_result,
            expected=expected,
        )
        response = self.provider.complete(prompt)
        return self._parse_verification(response.content)

    def generate_formula(
        self,
        description: str,
        context: dict[str, Any],
    ) -> str:
        """Generate an Excel formula from a natural-language description."""
        prompt = f"""Generate an Excel formula for: {description}

Context: {context}

Return only the formula, starting with =, nothing else."""
        response = self.provider.complete(prompt)
        return response.content.strip()

    def record_action(self, action: dict[str, Any], result: dict[str, Any]) -> None:
        """Record an executed action and its result in memory."""
        self.memory.record_action(action, result)

    def get_memory(self) -> Memory:
        """Get the memory instance."""
        return self.memory

    def _parse_verification(self, content: str) -> dict[str, Any]:
        """Parse verification response from the AI."""
        import json

        try:
            return json.loads(content)
        except (json.JSONDecodeError, ValueError):
            # Fallback: simple text parsing
            return {
                "verified": "verified" in content.lower(),
                "details": content,
            }