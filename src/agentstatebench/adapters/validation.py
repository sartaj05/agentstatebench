"""Runtime validation for configured agent adapters."""

from __future__ import annotations

from ..models import StateSnapshot

_REQUIRED_METHODS = ("run", "export_state", "import_state")


def validate_adapter(adapter) -> tuple[str, ...]:
    """Return contract violations without invoking a scenario."""

    problems: list[str] = []
    name = getattr(adapter, "name", None)
    if not isinstance(name, str) or not name.strip():
        problems.append("adapter.name must be a non-empty string")
    for method_name in _REQUIRED_METHODS:
        if not callable(getattr(adapter, method_name, None)):
            problems.append(f"adapter.{method_name} must be callable")
    if not problems and not isinstance(adapter.export_state(), StateSnapshot):
        problems.append("adapter.export_state() must return StateSnapshot")
    return tuple(problems)


def require_valid_adapter(adapter) -> None:
    """Raise a readable error when an adapter does not satisfy the contract."""

    problems = validate_adapter(adapter)
    if problems:
        adapter_name = getattr(adapter, "name", "<unknown>")
        raise ValueError(f"Invalid adapter {adapter_name!r}: {'; '.join(problems)}")

