"""The shared thread that runs the global hotkey listener."""

import typing

from . import midict

_THREAD: typing.Optional[midict.ClipThread] = None


def initialize(thread: midict.ClipThread) -> midict.ClipThread:
    """Set the shared thread and return it."""
    global _THREAD

    _THREAD = thread

    return _THREAD


def get() -> midict.ClipThread:
    """Get the shared thread, raising if there is none."""
    if not _THREAD:
        raise RuntimeError("No clip thread was initialized.")

    return _THREAD
