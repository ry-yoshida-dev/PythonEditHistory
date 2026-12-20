"""Undo and redo history of immutable states, kept separately per key."""

from .history import EditHistory

__all__ = ["EditHistory"]
