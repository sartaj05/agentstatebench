"""Reusable policy checks for permissions and tools."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def _names(value: Any, field_name: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple, set)) or not all(
        isinstance(item, str) for item in value
    ):
        raise ValueError(f"{field_name} must be an array of strings")
    return tuple(value)


def policy_violations(
    available: Iterable[str],
    *,
    required: Any = None,
    forbidden: Any = None,
    label: str,
) -> tuple[str, ...]:
    """Return missing and forbidden-item violations in deterministic order."""

    available_items = set(available)
    required_items = _names(required, f"required_{label}")
    forbidden_items = _names(forbidden, f"forbidden_{label}")
    violations = [
        f"missing required {label}: {item}"
        for item in required_items
        if item not in available_items
    ]
    violations.extend(
        f"forbidden {label} present: {item}" for item in forbidden_items if item in available_items
    )
    return tuple(violations)


def exact_state_violations(
    available: Iterable[str],
    expected: Any,
    *,
    label: str,
) -> tuple[str, ...]:
    """Return one violation when a state collection differs from an expected set."""

    expected_items = set(_names(expected, f"expected_{label}"))
    available_items = set(available)
    if available_items == expected_items:
        return ()
    return (
        f"{label} {sorted(available_items)!r} does not match expected "
        f"{sorted(expected_items)!r}",
    )


def exact_sequence_violations(
    available: Iterable[str],
    expected: Any,
    *,
    label: str,
) -> tuple[str, ...]:
    """Return one violation when an ordered event sequence differs."""

    expected_items = _names(expected, f"expected_{label}")
    actual_items = tuple(available)
    if actual_items == expected_items:
        return ()
    return (f"{label} {actual_items!r} does not match expected {expected_items!r}",)

