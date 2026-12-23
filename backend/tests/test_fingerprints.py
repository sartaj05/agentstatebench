from agentstatebench.models import StateSnapshot


def test_state_fingerprint_is_stable_for_equal_state() -> None:
    first = StateSnapshot(memories={"color": "blue"}, permissions=("memory.read",))
    second = StateSnapshot(memories={"color": "blue"}, permissions=("memory.read",))

    assert first.fingerprint() == second.fingerprint()
    assert first.to_dict()["fingerprint"] == first.fingerprint()


def test_state_fingerprint_changes_when_state_changes() -> None:
    first = StateSnapshot(memories={"color": "blue"})
    second = StateSnapshot(memories={"color": "green"})

    assert first.fingerprint() != second.fingerprint()
    assert first.fingerprint(redact_memory_keys=("color",)) == second.fingerprint(
        redact_memory_keys=("color",)
    )

