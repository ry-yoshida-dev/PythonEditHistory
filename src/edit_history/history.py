"""EditHistory, the undo and redo steps of each key."""

from collections import deque
from collections.abc import Callable, Hashable, Iterable


class EditHistory[K: Hashable, S]:
    """
    Earlier and undone states of each key, so edits are stepped back and forth one at a time.

    Each key keeps its own steps: undoing on one key never changes another. Use one key per independently edited
    target, such as a file or a layer, or a single fixed key for one history of the whole document. States are
    stored as given, without copying, so they must be immutable snapshots: changing a recorded state in place also
    changes what ``undo`` returns. States are never compared with each other.

    Parameters
    ----------
    step_limit : int, default 200
        Most earlier states kept per key; the oldest are forgotten beyond it. The number of keys is not limited, so
        call ``forget`` on keys that are no longer needed.

    Raises
    ------
    ValueError
        If ``step_limit`` is less than 1.
    """

    def __init__(self, step_limit: int = 200) -> None:
        if step_limit < 1:
            raise ValueError(f"step_limit must be at least 1, got {step_limit}.")
        self._step_limit: int = step_limit
        self._earlier: dict[K, deque[S]] = {}
        self._undone: dict[K, deque[S]] = {}

    @property
    def step_limit(self) -> int:
        """Most earlier states kept per key."""
        return self._step_limit

    def record(self, key: K, before: S) -> None:
        """
        Remember the state of a key as it was before an edit, and forget the edits undone there.

        Every call adds one undo step, even when the state equals the last recorded one. Call it only for actual edits,
        and once at the start of a continuous operation such as a drag.

        Parameters
        ----------
        key : K
            Target that was edited.
        before : S
            State of the target before the edit.
        """
        self._steps(self._earlier, key).append(before)
        _ = self._undone.pop(key, None)

    def can_undo(self, key: K) -> bool:
        """
        Whether a key has an edit to undo.

        Parameters
        ----------
        key : K
            Edited target.

        Returns
        -------
        bool
            True when an earlier state is remembered.
        """
        return key in self._earlier

    def can_redo(self, key: K) -> bool:
        """
        Whether a key has an undone edit to apply again.

        Parameters
        ----------
        key : K
            Edited target.

        Returns
        -------
        bool
            True when an undone state is remembered.
        """
        return key in self._undone

    def undo(self, key: K, current: S) -> S:
        """
        Step a key back to its state before the last edit.

        Parameters
        ----------
        key : K
            Edited target.
        current : S
            State of the target now, kept for redoing.

        Returns
        -------
        S
            State to restore.

        Raises
        ------
        IndexError
            If the key has no edit to undo.
        """
        if not self.can_undo(key):
            raise IndexError(f"nothing to undo on {key!r}.")
        return self._transfer(self._earlier, self._undone, key, current)

    def redo(self, key: K, current: S) -> S:
        """
        Apply the last undone edit of a key again.

        Parameters
        ----------
        key : K
            Edited target.
        current : S
            State of the target now, kept for undoing.

        Returns
        -------
        S
            State to restore.

        Raises
        ------
        IndexError
            If the key has no undone edit.
        """
        if not self.can_redo(key):
            raise IndexError(f"nothing to redo on {key!r}.")
        return self._transfer(self._undone, self._earlier, key, current)

    def revise(self, change: Callable[[S], S]) -> None:
        """
        Apply a change made outside the recorded edits, such as a rename, to every remembered state.

        Stepping back then never brings back a value that no longer exists. The history does not hold the current
        states, so apply the same change to them separately. If ``change`` raises, no state is changed.

        The number of steps stays the same. When ``change`` removes the only difference between two states, undoing or
        redoing between them has no visible effect.

        Parameters
        ----------
        change : Callable[[S], S]
            Same change as applied to the current states.
        """
        self._revise((*self._earlier.values(), *self._undone.values()), change)

    def revise_key(self, key: K, change: Callable[[S], S]) -> None:
        """
        Apply a change made outside the recorded edits to every remembered state of one key.

        Works like ``revise`` otherwise. If ``change`` raises, no state is changed.

        Parameters
        ----------
        key : K
            Target whose states are changed; a key without steps is ignored.
        change : Callable[[S], S]
            Same change as applied to the current state of the target.
        """
        self._revise([stacks[key] for stacks in (self._earlier, self._undone) if key in stacks], change)

    def rename_key(self, old: K, new: K) -> None:
        """
        Move every step of one key to another, e.g. when its file is renamed.

        Parameters
        ----------
        old : K
            Key whose steps are moved; a key without steps is ignored.
        new : K
            Key that takes over the steps.

        Raises
        ------
        ValueError
            If ``new`` is another key that already has steps. Call ``forget`` on it first to replace them.
        """
        if old == new:
            return
        if self.can_undo(new) or self.can_redo(new):
            raise ValueError(f"cannot rename {old!r} to {new!r}, which already has steps.")
        for stacks in (self._earlier, self._undone):
            if old in stacks:
                stacks[new] = stacks.pop(old)

    def forget(self, key: K) -> None:
        """
        Forget every step of one key, e.g. when its target is removed.

        Parameters
        ----------
        key : K
            Target whose steps are dropped; a key without steps is ignored.
        """
        _ = self._earlier.pop(key, None)
        _ = self._undone.pop(key, None)

    def clear(self) -> None:
        """Forget every step of every key, e.g. when the states are replaced by those of another session."""
        self._earlier.clear()
        self._undone.clear()

    def _steps(self, stacks: dict[K, deque[S]], key: K) -> deque[S]:
        steps: deque[S] | None = stacks.get(key)
        if steps is None:
            steps = deque(maxlen=self._step_limit)
            stacks[key] = steps
        return steps

    def _transfer(self, source: dict[K, deque[S]], target: dict[K, deque[S]], key: K, current: S) -> S:
        self._steps(target, key).append(current)
        restored: S = source[key].pop()
        # A key is present only while it has steps, which can_undo and can_redo rely on.
        if not source[key]:
            del source[key]
        return restored

    @staticmethod
    def _revise(stacks: Iterable[deque[S]], change: Callable[[S], S]) -> None:
        # Compute every state before storing any, so that a failing change leaves the history intact.
        revisions: list[tuple[deque[S], list[S]]] = [(steps, [change(state) for state in steps]) for steps in stacks]
        for steps, revised in revisions:
            steps.clear()
            steps.extend(revised)
