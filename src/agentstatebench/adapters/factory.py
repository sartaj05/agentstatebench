"""Construct adapters from benchmark configuration."""

from __future__ import annotations

from typing import Any

from .mock import MockAgent


def build_adapter(config: dict[str, Any], *, name: str):
    adapter_type = str(config.get("type", "mock")).lower()
    if adapter_type == "mock":
        return MockAgent(config, name=name)
    raise ValueError(f"Unsupported adapter type {adapter_type!r}; available types: mock")

