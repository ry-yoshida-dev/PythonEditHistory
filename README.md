# EditHistory

## Overview

EditHistory (`edit_history`) is a dependency-free Python package that keeps undo and redo history for an editor. It stores immutable snapshots of state rather than commands, and keeps a separate history per key, so the caller decides the unit of undo: one key per file or layer, or a single fixed key for the whole document.

- Recording an edit forgets the edits undone on that key.
- Each key keeps at most `step_limit` earlier states (default 200).
- `revise` applies a change made outside the recorded edits, such as a rename, to every remembered state; `revise_key` applies it to one key only.
- `rename_key` moves the history of a key to another, such as when a file is renamed.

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

Keep a history per file, and propagate a rename to every remembered state:

```python
from pathlib import Path

from edit_history import EditHistory

history: EditHistory[Path, tuple[str, ...]] = EditHistory(step_limit=50)
history.record(Path("a.png"), ("cat",))
history.revise(lambda labels: tuple("dog" if label == "cat" else label for label in labels))
history.rename_key(Path("a.png"), Path("b.png"))
print(history.can_undo(Path("a.png")), history.can_undo(Path("b.png")))  # False True
```
