"""The shared instance of the dictionary window."""

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    # TODO: @ColinKennedy - there's a cyclic import that this if statement is hiding
    # Anki will not startup correctly if this is removed. Fix this issue later.
    #
    from . import midict


_DICTIONARY: typing.Optional[midict.DictInterface] = None


def get() -> midict.DictInterface:
    """Get the dictionary window, raising if there is none."""
    if _DICTIONARY:
        return _DICTIONARY

    raise RuntimeError("No dictionary was initialized.")


def get_unsafe() -> typing.Optional[midict.DictInterface]:
    """Get the dictionary window, or ``None`` if there is none."""
    return _DICTIONARY


def get_visible_dictionary() -> typing.Optional[midict.DictInterface]:
    """Get the dictionary window only if it is on screen."""
    if dictionary := get_unsafe():
        if dictionary.isVisible():
            return dictionary

    return None


def clear() -> None:
    """Forget the dictionary window."""
    global _DICTIONARY

    _DICTIONARY = None


def set(dictionary: midict.DictInterface) -> None:
    """Set the dictionary window."""
    global _DICTIONARY

    _DICTIONARY = dictionary
