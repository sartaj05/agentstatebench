from agentstatebench.adapters.memory import InMemoryMemoryStore, SqliteMemoryStore


def _assert_namespaces(store) -> None:
    store.set("key", "value", namespace="session")
    store.set("key", "value", namespace="profile")

    assert store.namespaces() == ("default", "profile", "session")


def test_in_memory_store_lists_namespaces() -> None:
    _assert_namespaces(InMemoryMemoryStore())


def test_sqlite_store_lists_namespaces(tmp_path) -> None:
    with SqliteMemoryStore(tmp_path / "memory.db") as store:
        _assert_namespaces(store)
