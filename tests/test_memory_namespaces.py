from agentstatebench.adapters.memory import InMemoryMemoryStore, SqliteMemoryStore


def _assert_namespaces(store) -> None:
    store.set("color", "blue", namespace="profile")
    store.set("color", "green", namespace="session")

    assert store.get("color", namespace="profile") == "blue"
    assert store.get("color", namespace="session") == "green"
    assert store.snapshot(namespace="profile") == {"color": "blue"}
    store.clear(namespace="profile")
    assert store.get("color", namespace="profile") is None
    assert store.get("color", namespace="session") == "green"


def test_in_memory_store_isolates_namespaces() -> None:
    _assert_namespaces(InMemoryMemoryStore())


def test_sqlite_store_isolates_namespaces(tmp_path) -> None:
    with SqliteMemoryStore(tmp_path / "memory.db") as store:
        _assert_namespaces(store)
