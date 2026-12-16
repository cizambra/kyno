import pytest

from kyno.service import ControlPlane


@pytest.fixture
def interleave(store, monkeypatch):
    plane = ControlPlane(store)
    plane.apply_direction(mission="Initial", principles=("Keep",), change_note="start")
    plane.apply_direction(mission="Current", change_note="mission")
    plane.publish(with_history=True)
    original = store.head

    def read_then_commit(name):
        head = original(name)
        # Force a real commit after the selected head, without timing sleeps.
        monkeypatch.setattr(store, "head", original)
        plane.apply_direction(principles=("Review",), change_note="rule", expected_version=2)
        return head

    monkeypatch.setattr(store, "head", read_then_commit)
    return plane


@pytest.mark.parametrize("cursor", [0, 1, 2])
def test_changes_are_bounded_by_the_selected_head(interleave, cursor):
    changes = interleave.changes_since(cursor)
    assert changes.current_version == 2
    assert changes.mission == "Current"
    assert changes.change_notes == ("start", "mission")[cursor:]
    assert changes.changed is (cursor < 2)
    assert changes.changed_mission is (cursor < 2)
    assert changes.changed_principles is (cursor == 0)
    assert bool(changes.delta) is (cursor == 1)

    following = interleave.changes_since(changes.current_version)
    assert following.current_version == 3
    assert following.change_notes == ("rule",)
    assert following.changed_principles and not following.changed_mission
    assert interleave.changes_since(following.current_version).change_notes == ()


def test_public_history_never_runs_ahead_of_the_selected_head(interleave):
    first = interleave.public_constitution()
    assert first.version == 2
    assert [v.version for v in first.history] == [2, 1]
    second = interleave.public_constitution()
    assert second.version == 3
    assert [v.version for v in second.history] == [3, 2, 1]
