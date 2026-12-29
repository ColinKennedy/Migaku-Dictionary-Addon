# -*- coding: utf-8 -*-


"""Generate readings for Japanese note fields."""

import typing

from anki import notes
from aqt import main

from . import japanese_fields, readings


class miJHandler:
    """Add Japanese readings through Migaku's Japanese add-on."""

    def __init__(self, mw: main.AnkiQt) -> None:
        """Look up the fields that are registered for readings."""
        super().__init__()

        self._mw = mw
        self._activeNotes = self._getActiveNotes()

    def _getActiveNotes(self) -> dict[str, list[str]]:
        if not hasattr(self._mw, "CSSJSHandler"):
            # TODO: @ColinKennedy - add logging
            return {}

        # TODO: @ColinKennedy - This type-cast is a total guess. Check later.
        activeNotes: dict[str, list[str]]
        activeNotes = self._get_unique_wrapper_names()

        return activeNotes

    def _get_unique_wrapper_names(self) -> dict[str, list[str]]:
        activeNotes, _ = typing.cast(
            tuple[dict[str, list[str]], object],
            getattr(self._mw, "CSSJSHandler").getWrapperDict(),
        )

        for noteType in activeNotes:
            activeNotes[noteType] = list(
                dict.fromkeys([item[1] for item in activeNotes[noteType]])
            )

        return activeNotes

    def attemptGenerate(self, note: notes.Note) -> notes.Note:
        """Return the note unchanged."""
        # TODO: @ColinKennedy - fetchParsedField doesn't exist. And the git
        # history says it never did. So this method can probably be removed.
        #
        # note[field] = self._mw.Exporter.fetchParsedField(note[field], note)
        # if self._activeNotes:
        # 	model = note.note_type()
        #
        # 	if not model:
        # 		raise RuntimeError(f'Note "{note}" has no note type.')
        #
        # 	fields = self._mw.col.models.field_names(model)
        #
        # 	if model['name'] in self._activeNotes:
        # 		for field in fields:
        # 			if field in self._activeNotes[model['name']] and note[field] != '':
        # 				note[field] = self._mw.Exporter.fetchParsedField(note[field], note)
        #
        return note

    def attemptFieldGenerate(  # colint: ignore[API-002]
        self, text: str, field: str, model: str, note: notes.Note
    ) -> str:
        """Add readings and pitch accents to ``text`` if ``field`` is Japanese.

        English fields (and everything, if the readings add-on isn't installed)
        are returned unchanged.

        """
        note_type = note.note_type()

        if not note_type or not text.strip():
            return text

        if field not in japanese_fields.get_japanese_fields(self._mw, note_type):
            return text

        return readings.generate_migaku_syntax(text) or text
