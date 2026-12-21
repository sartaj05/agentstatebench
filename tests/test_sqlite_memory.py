from agentstatebench.adapters.memory import SqliteMemoryStore


def test_sqlite_memory_store_persists_between_instances(tmp_path) -> None:
    path = tmp_path / "memory.db"

    with SqliteMemoryStore(path) as first:
        first.set("favorite_color", "blue")
        first.set("timezone", "UTC")

    with SqliteMemoryStore(path) as second:
        assert second.get("favorite_color") == "blue"
        assert second.snapshot() == {"favorite_color": "blue", "timezone": "UTC"}


def test_sqlite_memory_store_replace_is_atomic_for_the_store(tmp_path) -> None:
    with SqliteMemoryStore(tmp_path / "memory.db") as store:
        store.set("old", "value")
        store.replace({"new": "value"})

        assert store.snapshot() == {"new": "value"}
        assert store.get("old") is None

