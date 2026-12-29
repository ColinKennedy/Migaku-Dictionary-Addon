"""Decide what a note field should contain after sending definitions.

This covers "Send this definition" and "Export Definitions".
"""

import enum
import re
import typing

# NOTE: What Anki's editor leaves behind in an "empty" field.
_BLANK_PATTERN = re.compile(r"<br\s*/?>|&nbsp;|\s+", re.IGNORECASE)

_LEADING_BLANK_PATTERN = re.compile(r"^(?:<br\s*/?>|&nbsp;|\s)+", re.IGNORECASE)

_SEPARATOR = "<br><br>"

# NOTE: The labels of the "Export Definitions" dialog's mode drop-down.
_EXPORT_LABELS = {
    "Add": "add",
    "If Empty": "no",
    "Overwrite": "overwrite",
}


class AddType(str, enum.Enum):
    """How "Send this definition" combines text with a field's existing content."""

    ADD = "add"
    """Append, separated from any existing text."""

    NO = "no"
    """Only fill the field if it is empty."""

    OVERWRITE = "overwrite"
    """Replace whatever is there."""

    @classmethod
    def parse(cls, value: typing.Optional[str]) -> typing.Optional["AddType"]:
        """Convert a stored string (config / database) to an :class:`AddType`.

        Returns:
            None if ``value`` is None or isn't a known type.

        """
        try:
            return cls(value)
        except ValueError:
            return None

    @classmethod
    def from_export_label(cls, label: str) -> typing.Optional["AddType"]:
        """Convert an "Export Definitions" drop-down label (e.g. ``"If Empty"``).

        Returns:
            None if ``label`` isn't a known label.

        """
        return cls.parse(_EXPORT_LABELS.get(label))


def _is_blank(html: str) -> bool:
    """Check if ``html`` has no visible content (e.g. ``""`` or ``"<br>"``)."""
    return not _BLANK_PATTERN.sub("", html)


def _strip_leading_blank(html: str) -> str:
    """Remove line breaks, ``&nbsp;`` and whitespace from the start of ``html``."""
    return _LEADING_BLANK_PATTERN.sub("", html)


def join(parts: typing.Iterable[str]) -> str:
    """Join ``parts`` with the entry separator, skipping blank ones.

    Args:
        parts: Text from each source (e.g. one per dictionary). Blank parts
            are dropped so that they don't leave empty lines behind.

    Returns:
        The combined text, or ``""`` if every part is blank.

    """
    return _SEPARATOR.join(
        _strip_leading_blank(part) for part in parts if not _is_blank(part)
    )


def merge(
    current: str,
    definition: str,
    add_type: typing.Optional[AddType],
) -> str:
    """Get the new field content.

    Args:
        current: What the field contains now.
        definition: The text being sent to the field.
        add_type: How to combine them. None (or an unknown type) overwrites.

    Returns:
        The new content. This is ``current`` unchanged if there is nothing to do.

    """
    # NOTE: Whatever the mode, the definition never begins with blank lines,
    # so a field that starts empty never ends up with leading whitespace.
    #
    definition = _strip_leading_blank(definition)

    if add_type == AddType.ADD:
        if _is_blank(definition):
            return current

        # NOTE: Only separate from existing text. A blank field must not start
        # with blank lines.
        #
        if _is_blank(current):
            return definition

        return current + _SEPARATOR + definition

    if add_type == AddType.NO:
        return definition if _is_blank(current) else current

    # ``AddType.OVERWRITE``, None, and anything unrecognized
    return definition
