"""Construct adapters from benchmark configuration."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .base import AgentAdapter
from .mock import MockAgent
from .openai_compatible import OpenAICompatibleAdapter

AdapterBuilder = Callable[[dict[str, Any], str], AgentAdapter]


def _build_mock(config: dict[str, Any], name: str) -> AgentAdapter:
    return MockAgent(config, name=name)


def _build_openai(config: dict[str, Any], name: str) -> AgentAdapter:
    return OpenAICompatibleAdapter(config, name=name)


_ADAPTER_BUILDERS: dict[str, AdapterBuilder] = {
    "mock": _build_mock,
    "openai": _build_openai,
}


def register_adapter(adapter_type: str, builder: AdapterBuilder, *, replace: bool = False) -> None:
    """Register an adapter builder for configuration-driven construction."""

    normalized_type = adapter_type.strip().lower()
    if not normalized_type:
        raise ValueError("Adapter type must be a non-empty string")
    if normalized_type in _ADAPTER_BUILDERS and not replace:
        raise ValueError(f"Adapter type is already registered: {normalized_type}")
    if not callable(builder):
        raise TypeError("Adapter builder must be callable")
    _ADAPTER_BUILDERS[normalized_type] = builder


def available_adapters() -> tuple[str, ...]:
    """Return registered adapter types in stable order."""

    return tuple(sorted(_ADAPTER_BUILDERS))


def build_adapter(config: dict[str, Any], *, name: str):
    adapter_type = str(config.get("type", "mock")).lower()
    try:
        builder = _ADAPTER_BUILDERS[adapter_type]
    except KeyError as exc:
        available = ", ".join(available_adapters())
        raise ValueError(
            f"Unsupported adapter type {adapter_type!r}; available types: {available}"
        ) from exc
    return builder(config, name)

