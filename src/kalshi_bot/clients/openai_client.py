"""OpenAI client helpers for strict structured responses."""

from __future__ import annotations

import json
from typing import TypeVar

from openai import OpenAI
from pydantic import BaseModel

from kalshi_bot.config.settings import Settings

ModelT = TypeVar("ModelT", bound=BaseModel)


class OpenAIClient:
    """Thin OpenAI wrapper that enforces strict JSON schema output."""

    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is required")
        self._settings = settings
        self._client = OpenAI(api_key=settings.openai_api_key, timeout=settings.openai_timeout_seconds)

    def create_structured_response(
        self,
        *,
        model_cls: type[ModelT],
        system_prompt: str,
        user_prompt: str,
    ) -> ModelT:
        """Create and validate a strict structured response."""

        response = self._client.responses.create(
            model=self._settings.openai_model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            text={
                "format": {
                    "type": "json_schema",
                    "name": model_cls.__name__,
                    "strict": True,
                    "schema": self._to_strict_json_schema(model_cls.model_json_schema()),
                }
            },
        )
        payload = json.loads(response.output_text)
        return model_cls.model_validate(payload)

    @classmethod
    def _to_strict_json_schema(cls, schema: dict) -> dict:
        """Recursively enforce strict object schemas for Responses API."""

        if isinstance(schema, dict):
            for key, value in list(schema.items()):
                schema[key] = cls._to_strict_json_schema(value)
            if schema.get("type") == "object":
                schema.setdefault("additionalProperties", False)
                properties = schema.get("properties")
                if isinstance(properties, dict):
                    schema["required"] = list(properties.keys())
        elif isinstance(schema, list):
            return [cls._to_strict_json_schema(item) for item in schema]
        return schema
