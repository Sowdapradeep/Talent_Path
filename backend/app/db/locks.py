"""Row locks for read-modify-write of JSON state.

A check or assessment keeps its answers, submissions, chatbot doubts and proctoring events in one JSON column.
Two requests that rewrite it at the same time (for example a Submit and a "left the window" event) would each
save their own copy, and the later one would silently drop the other's change. Re-reading the row with
SELECT ... FOR UPDATE just before the change makes the second request wait for the first and see its change.
(SQLite has a single writer, so there the lock is not needed and is not emitted.)"""
from __future__ import annotations

from sqlalchemy.orm import Session


def lock_row(db: Session, obj) -> None:
    """Re-read obj from the database and lock its row until this transaction ends. Unsaved changes to obj are
    discarded, so call this before changing it."""
    db.refresh(obj, with_for_update=True)
