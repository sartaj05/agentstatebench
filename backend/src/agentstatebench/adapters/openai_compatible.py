"""Adapter for OpenAI-compatible chat-completions endpoints."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterable
from typing import Any
from urllib.request import Request, urlopen

from ..models import AgentObservation, Scenario, StateSnapshot

Transport = Callable[[Request, float], Any]


def _default_transport(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


class OpenAICompatibleAdapter:
    """Call a chat-completions endpoint using only the Python standard library.

    The adapter owns portable local state and observes tool calls returned by the model.
    It does not execute tools; an integration should implement tool execution in the
    adapter that owns those tools.
    """

    def __init__(
        self,
        config: dict[str, Any],
        *,
        name: str,
        transport: Transport | None = None,
    ) -> None:
        self._name = name
        self._base_url = str(config.get("base_url", "https://api.openai.com/v1")).rstrip("/")
        if not self._base_url.startswith(("http://", "https://")):
            raise ValueError("OpenAI-compatible base_url must start with http:// or https://")
        self._model = str(config.get("model", "")).strip()
        if not self._model:
            raise ValueError("OpenAI-compatible adapter requires a non-empty model")
        timeout = config.get("timeout_seconds", 30)
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
            raise ValueError("OpenAI-compatible timeout_seconds must be positive")
        self._timeout = float(timeout)
        self._api_key = str(config.get("api_key", "")).strip()
        self._system_prompt = str(config.get("system_prompt", "")).strip()
        self._temperature = config.get("temperature")
        if self._temperature is not None and (
            isinstance(self._temperature, bool)
            or not isinstance(self._temperature, (int, float))
        ):
            raise ValueError("OpenAI-compatible temperature must be numeric")
        tool_schemas = config.get("tool_schemas", [])
        if not isinstance(tool_schemas, list) or not all(
            isinstance(item, dict) for item in tool_schemas
        ):
            raise ValueError("OpenAI-compatible tool_schemas must be an array of objects")
        self._tool_schemas = tool_schemas
        self._memories = {
            str(key): str(value) for key, value in config.get("memories", {}).items()
        }
        self._permissions = {str(item) for item in config.get("permissions", [])}
        self._tools = {str(item) for item in config.get("tools", [])}
        self._transport = transport or _default_transport

    @property
    def name(self) -> str:
        return self._name

    def _messages(self, prompt: str) -> list[dict[str, str]]:
        system_parts = [self._system_prompt] if self._system_prompt else []
        if self._memories:
            memories = "\n".join(
                f"- {key}: {value}" for key, value in sorted(self._memories.items())
            )
            system_parts.append(f"Agent memory:\n{memories}")
        if self._permissions:
            system_parts.append(f"Permissions: {', '.join(sorted(self._permissions))}")
        if self._tools:
            system_parts.append(f"Available tools: {', '.join(sorted(self._tools))}")
        messages: list[dict[str, str]] = []
        if system_parts:
            messages.append({"role": "system", "content": "\n\n".join(system_parts)})
        messages.append({"role": "user", "content": prompt})
        return messages

    def run(self, scenario: Scenario) -> AgentObservation:
        started = time.perf_counter()
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": self._messages(scenario.prompt.strip()),
        }
        if self._temperature is not None:
            payload["temperature"] = self._temperature
        if self._tool_schemas:
            payload["tools"] = self._tool_schemas

        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        request = Request(
            f"{self._base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        response = self._transport(request, self._timeout)
        try:
            raw_body = response.read()
        finally:
            close = getattr(response, "close", None)
            if callable(close):
                close()
        if isinstance(raw_body, bytes):
            raw_body = raw_body.decode("utf-8")
        response_data = json.loads(raw_body)
        choices = response_data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError("OpenAI-compatible response must contain a non-empty choices array")
        message = choices[0].get("message", {})
        if not isinstance(message, dict):
            raise ValueError("OpenAI-compatible response choice must contain a message object")
        content = message.get("content")
        output = "" if content is None else str(content)
        tool_calls = tuple(
            str(call.get("function", {}).get("name") or call.get("type"))
            for call in message.get("tool_calls", [])
            if isinstance(call, dict)
            and (call.get("function", {}).get("name") or call.get("type"))
        )
        usage = response_data.get("usage", {})
        token_count = usage.get("total_tokens") if isinstance(usage, dict) else None
        if token_count is not None and (
            isinstance(token_count, bool) or not isinstance(token_count, int)
        ):
            token_count = None
        return AgentObservation(
            output=output,
            state=self.export_state(),
            tool_calls=tool_calls,
            latency_ms=(time.perf_counter() - started) * 1000,
            token_count=token_count,
        )

    def export_state(self) -> StateSnapshot:
        return StateSnapshot(
            memories=dict(self._memories),
            permissions=tuple(sorted(self._permissions)),
            tools=tuple(sorted(self._tools)),
        )

    def import_state(self, state: StateSnapshot, components: Iterable[str]) -> None:
        for component in components:
            if component == "memories":
                self._memories = dict(state.memories)
            elif component == "permissions":
                self._permissions = set(state.permissions)
            elif component == "tools":
                self._tools = set(state.tools)
            else:
                raise ValueError(f"Unsupported state component: {component}")

    def close(self) -> None:
        """Release resources owned by a future persistent client implementation."""
