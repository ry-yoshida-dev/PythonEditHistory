import pytest

from edit_history import EditHistory


def test_undo_and_redo_step_back_and_forth() -> None:
    history: EditHistory[str, int] = EditHistory()
    history.record("a", 1)
    history.record("a", 2)

    assert history.undo("a", 3) == 2
    assert history.undo("a", 2) == 1
    assert not history.can_undo("a")
    assert history.redo("a", 1) == 2
    assert history.redo("a", 2) == 3
    assert not history.can_redo("a")
    assert history.can_undo("a")


def test_record_forgets_undone_edits() -> None:
    history: EditHistory[str, int] = EditHistory()
    history.record("a", 1)
    _ = history.undo("a", 2)

    history.record("a", 1)

    assert not history.can_redo("a")


def test_keys_are_independent() -> None:
    history: EditHistory[str, int] = EditHistory()
    history.record("a", 1)
    history.record("b", 10)
    _ = history.undo("b", 11)

    history.record("a", 2)

    assert history.can_redo("b")
    assert history.redo("b", 10) == 11
    assert history.undo("a", 3) == 2
    assert history.undo("a", 2) == 1


def test_step_limit_drops_oldest_states() -> None:
    history: EditHistory[str, int] = EditHistory(step_limit=2)
    for state in range(5):
        history.record("a", state)

    assert history.undo("a", 5) == 4
    assert history.undo("a", 4) == 3
    assert not history.can_undo("a")


def test_every_step_within_limit_can_be_redone() -> None:
    history: EditHistory[str, int] = EditHistory(step_limit=2)
    history.record("a", 0)
    history.record("a", 1)
    assert history.undo("a", 2) == 1
    assert history.undo("a", 1) == 0

    assert history.redo("a", 0) == 1
    assert history.redo("a", 1) == 2
    assert not history.can_redo("a")


def test_step_limit_is_exposed() -> None:
    assert EditHistory[str, int]().step_limit == 200
    assert EditHistory[str, int](step_limit=2).step_limit == 2


def test_step_limit_must_be_positive() -> None:
    with pytest.raises(ValueError, match="step_limit"):
        _ = EditHistory[str, int](step_limit=0)


def test_undo_and_redo_without_steps_raise() -> None:
    history: EditHistory[str, int] = EditHistory()

    with pytest.raises(IndexError, match="undo"):
        _ = history.undo("a", 0)
    with pytest.raises(IndexError, match="redo"):
        _ = history.redo("a", 0)


def test_revise_changes_earlier_and_undone_states() -> None:
    history: EditHistory[str, str] = EditHistory()
    history.record("a", "cat")
    history.record("a", "cat dog")
    _ = history.undo("a", "cat dog cat")

    history.revise(lambda state: state.replace("cat", "lion"))

    assert history.undo("a", "x") == "lion"
    assert history.redo("a", "lion") == "x"
    assert history.redo("a", "x") == "lion dog lion"


def test_revise_keeps_step_limit() -> None:
    history: EditHistory[str, int] = EditHistory(step_limit=2)
    history.record("a", 0)
    history.record("a", 1)
    history.revise(lambda state: state + 10)

    history.record("a", 2)

    assert history.undo("a", 3) == 2
    assert history.undo("a", 2) == 11
    assert not history.can_undo("a")


def test_failed_revise_changes_nothing() -> None:
    history: EditHistory[str, str] = EditHistory()
    history.record("a", "1")
    history.record("b", "x")

    with pytest.raises(ValueError, match="invalid literal"):
        history.revise(lambda state: str(int(state) + 10))

    assert history.undo("a", "2") == "1"
    assert history.undo("b", "y") == "x"


def test_revise_key_changes_only_that_key() -> None:
    history: EditHistory[str, int] = EditHistory()
    for key in ("a", "b"):
        history.record(key, 1)
        history.record(key, 2)
        _ = history.undo(key, 3)

    history.revise_key("a", lambda state: state + 10)
    history.revise_key("missing", lambda state: state + 10)

    assert history.redo("a", 2) == 13
    assert history.undo("a", 13) == 2
    assert history.undo("a", 2) == 11
    assert history.redo("b", 2) == 3
    assert history.undo("b", 3) == 2
    assert history.undo("b", 2) == 1
    assert not history.can_undo("missing")


def test_rename_key_moves_earlier_and_undone_states() -> None:
    history: EditHistory[str, int] = EditHistory()
    history.record("old", 1)
    history.record("old", 2)
    _ = history.undo("old", 3)

    history.rename_key("old", "new")
    history.rename_key("new", "new")
    history.rename_key("missing", "other")

    assert not history.can_undo("old")
    assert not history.can_redo("old")
    assert not history.can_undo("other")
    assert history.redo("new", 2) == 3
    assert history.undo("new", 3) == 2
    assert history.undo("new", 2) == 1


def test_rename_key_rejects_key_with_steps() -> None:
    history: EditHistory[str, int] = EditHistory()
    history.record("a", 1)
    history.record("undoable", 10)
    history.record("redoable", 20)
    _ = history.undo("redoable", 21)

    for new in ("undoable", "redoable"):
        with pytest.raises(ValueError, match="already has steps"):
            history.rename_key("a", new)

    assert history.undo("a", 2) == 1
    assert history.undo("undoable", 11) == 10
    assert history.redo("redoable", 20) == 21


def test_forget_drops_one_key() -> None:
    history: EditHistory[str, int] = EditHistory()
    history.record("a", 1)
    history.record("b", 1)
    _ = history.undo("b", 2)

    history.forget("b")
    history.forget("missing")

    assert history.can_undo("a")
    assert not history.can_undo("b")
    assert not history.can_redo("b")


def test_clear_drops_every_key() -> None:
    history: EditHistory[str, int] = EditHistory()
    history.record("a", 1)
    history.record("b", 1)
    _ = history.undo("b", 2)

    history.clear()

    assert not history.can_undo("a")
    assert not history.can_redo("b")


def test_revise_keeps_steps_that_become_equal() -> None:
    history: EditHistory[str, tuple[str, ...]] = EditHistory()
    history.record("a", ("cat",))
    history.record("a", ("cat", "dog"))

    history.revise(lambda labels: tuple(label for label in labels if label != "dog"))

    assert history.undo("a", ("cat",)) == ("cat",)
    assert history.undo("a", ("cat",)) == ("cat",)
    assert not history.can_undo("a")
