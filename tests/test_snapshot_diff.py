from agentstatebench.models import StateSnapshot


def test_state_snapshot_diff_reports_structured_changes() -> None:
    before = StateSnapshot(
        memories={"changed": "old", "removed": "value"},
        permissions=("memory.read",),
        tools=("old-tool",),
    )
    after = StateSnapshot(
        memories={"changed": "new", "added": "value"},
        permissions=("memory.read", "memory.write"),
        tools=("new-tool",),
    )

    assert before.diff(after) == {
        "memories": {
            "changed": {"changed": {"before": "old", "after": "new"}},
            "added": ["added"],
            "removed": ["removed"],
        },
        "permissions": {"added": ["memory.write"], "removed": []},
        "tools": {"added": ["new-tool"], "removed": ["old-tool"]},
    }
