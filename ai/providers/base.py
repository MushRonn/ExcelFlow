"""Base class for AI providers in AutoExcel."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass
class AIResponse:
    """Response from an AI provider."""
    content: str
    model: str
    provider: str
    usage: dict[str, Any] = field(default_factory=dict)
    success: bool = True
    error: Optional[str] = None


class AIProvider(ABC):
    """Abstract base class for AI providers."""

    def __init__(self, api_key: str, model: str, **kwargs: Any) -> None:
        self.api_key = api_key
        self.model = model
        self.kwargs = kwargs

    @abstractmethod
    def complete(self, prompt: str, system_prompt: Optional[str] = None, **kwargs: Any) -> AIResponse:
        """Generate a completion for the given prompt."""
        pass

    @abstractmethod
    def validate_connection(self) -> bool:
        """Validate that the API connection is working."""
        pass

    @abstractmethod
    def get_available_models(self) -> list[str]:
        """Get list of available models for this provider."""
        pass