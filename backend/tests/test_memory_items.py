from agentstatebench.adapters.memory import InMemoryMemoryStore, SqliteMemoryStore


def _assert_items(store) -> None:
    store.set("z", "last", namespace="profile")
    store.set("a", "first", namespace="profile")

    assert store.keys(namespace="profile") == ("a", "z")
    assert store.items(namespace="profile") == (("a", "first"), ("z", "last"))


def test_in_memory_store_exposes_sorted_items() -> None:
    _assert_items(InMemoryMemoryStore())


def test_sqlite_store_exposes_sorted_items(tmp_path) -> None:
    with SqliteMemoryStore(tmp_path / "memory.db") as store:
        _assert_items(store)
