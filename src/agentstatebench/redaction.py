"""Safe defaults for removing sensitive values from serialized benchmark data."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping

REDACTED_VALUE = "[REDACTED]"

_SENSITIVE_KEY_RE = re.compile(
    r"(^|_)(api[_]?key|access[_]?token|refresh[_]?token|auth(?:orization)?|"
    r"password|passwd|secret|credential|credentials|private[_]?key|client[_]?secret|"
    r"ssn|social[_]?security[_]?number|credit[_]?card|card[_]?number|token)($|_)"
)


def _normalize_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")


def is_sensitive_memory_key(key: str, explicit_keys: Iterable[str] = ()) -> bool:
    """Return whether a memory key matches safe defaults or explicit redaction."""

    normalized = _normalize_key(key)
    explicit = {_normalize_key(item) for item in explicit_keys}
    if normalized in explicit:
        return True
    return normalized != "token_count" and bool(_SENSITIVE_KEY_RE.search(normalized))


def redact_memories(
    memories: Mapping[str, str],
    explicit_keys: Iterable[str] = (),
) -> dict[str, str]:
    """Return sorted memory data with sensitive values replaced."""

    return {
        key: REDACTED_VALUE if is_sensitive_memory_key(key, explicit_keys) else value
        for key, value in sorted(memories.items())
    }


def redact_text(
    text: str,
    memories: Mapping[str, str],
    explicit_keys: Iterable[str] = (),
) -> str:
    """Scrub sensitive memory values if they appear in output or error text."""

    redacted = text
    for key, value in sorted(memories.items()):
        if is_sensitive_memory_key(key, explicit_keys) and value:
            redacted = redacted.replace(value, REDACTED_VALUE)
    return redacted
