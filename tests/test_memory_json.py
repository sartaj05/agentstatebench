import json

import pytest

from agentstatebench.adapters.memory import (
    InMemoryMemoryStore,
    export_memory_json,
    import_memory_json,
)


def test_memory_json_round_trip_preserves_namespace(tmp_path) -> None:
    source = InMemoryMemoryStore()
    source.set("favorite_color", "blue", namespace="profile")
    path = export_memory_json(source, tmp_path / "profile.json", namespace="profile")

    target = InMemoryMemoryStore({"stale": "value"})
    import_memory_json(target, path, namespace="profile")

    assert json.loads(path.read_text(encoding="utf-8")) == {"favorite_color": "blue"}
    assert target.snapshot(namespace="profile") == {"favorite_color": "blue"}
    assert target.snapshot() == {"stale": "value"}


def test_memory_json_import_rejects_non_string_values(tmp_path) -> None:
    path = tmp_path / "invalid.json"
    path.write_text('{"count": 1}', encoding="utf-8")

    with pytest.raises(ValueError, match="string keys and values"):
        import_memory_json(InMemoryMemoryStore(), path)
