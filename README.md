# PythonEditHistory

## Overview

PythonEditHistory (`edit_history`) is a dependency-free Python package that keeps undo and redo history for an editor. It stores immutable snapshots of state rather than commands, and keeps a separate history per key, so the caller decides the unit of undo: one key per file or layer, or a single fixed key for the whole document.

[TSEditHistory](https://github.com/ry-yoshida-dev/TSEditHistory) is its TypeScript port, which follows the behavior of this package.

- Recording an edit forgets the edits undone on that key.
- Each key keeps at most `step_limit` earlier states (default 200).
- `revise` applies a change made outside the recorded edits, such as a rename, to every remembered state; `revise_key` applies it to one key only.
- `rename_key` moves the history of a key to another, such as when a file is renamed.
- The number of keys is not limited; call `forget` when a key is no longer needed, such as when a file is closed.

## Installation

```bash
pip install .
```

## Usage

Keep one history for the whole document with a single fixed key:

```python
from edit_history import EditHistory

DOCUMENT = "document"
history: EditHistory[str, tuple[str, ...]] = EditHistory()

layers: tuple[str, ...] = ("roads",)
history.record(DOCUMENT, layers)
layers = ("roads", "rivers")

layers = history.undo(DOCUMENT, layers)  # ("roads",)
layers = history.redo(DOCUMENT, layers)  # ("roads", "rivers")
```

States are stored without copying, so record immutable values. A state changed in place is lost:

```python
labels = ["cat"]
mutable: EditHistory[str, list[str]] = EditHistory()
mutable.record(DOCUMENT, labels)  # record tuple(labels) instead
labels.append("dog")
print(mutable.undo(DOCUMENT, labels))  # ['cat', 'dog'], not ['cat']
```

Each `record` adds one undo step. For a continuous operation such as a drag or typing, call it once at the start, so that a single undo reverts the whole operation.

Keep a history per file, and propagate a rename to every remembered state:

```python
from pathlib import Path

from edit_history import EditHistory

history: EditHistory[Path, tuple[str, ...]] = EditHistory(step_limit=50)
history.record(Path("a.png"), ("cat",))
current: tuple[str, ...] = ("cat", "bird")


def rename_cat(labels: tuple[str, ...]) -> tuple[str, ...]:
    return tuple("dog" if label == "cat" else label for label in labels)


current = rename_cat(current)  # the history does not hold the current state
history.revise(rename_cat)
history.rename_key(Path("a.png"), Path("b.png"))
print(history.undo(Path("b.png"), current))  # ('dog',)
```

`revise` keeps the number of steps, so an undo has no visible effect when the change removed the only difference between two states.
