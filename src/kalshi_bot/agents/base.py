"""Base abstractions for small prompt-driven agents."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Generic, TypeVar

from pydantic import BaseModel

from kalshi_bot.clients.openai_client import OpenAIClient

InputT = TypeVar("InputT")
OutputT = TypeVar("OutputT", bound=BaseModel)


class BaseAgent(ABC, Generic[InputT, OutputT]):
    """Small wrapper around a structured OpenAI prompt."""

    def __init__(self, client: OpenAIClient) -> None:
        self._client = client

    @property
    @abstractmethod
    def output_model(self) -> type[OutputT]:
        """Return the agent output schema."""

    @property
    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system prompt."""

    @abstractmethod
    def build_user_prompt(self, payload: InputT) -> str:
        """Build the user prompt for the agent."""

    def run(self, payload: InputT) -> OutputT:
        """Execute the agent and validate the response."""

        return self._client.create_structured_response(
            model_cls=self.output_model,
            system_prompt=self.system_prompt,
            user_prompt=self.build_user_prompt(payload),
        )
