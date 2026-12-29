"""Fill card exporter notes with dictionary definitions."""

from __future__ import annotations

import re
import typing

from anki import notes as notes_

from . import dictdb, google_imager, migaku_forvo, miutils, typer

if typing.TYPE_CHECKING:
    from anki import models


def _getTermHeaderText(
    termHeader: str, entry: typer.DictionaryResult, fb: str, bb: str
) -> str:
    term = entry["term"]
    altterm = entry["altterm"]

    if altterm == term:
        altterm == ""

    pron = entry["pronunciation"]

    if pron == term:
        pron = ""

    termHeader = ""

    for header in termHeader:
        if header == "term":
            termHeader += fb + term + bb
        elif header == "altterm":
            if altterm != "":
                termHeader += fb + altterm + bb
        elif header == "pronunciation":
            if pron != "":
                if termHeader != "":
                    termHeader += " "

                termHeader += pron + " "

    termHeader += entry["starCount"]

    return termHeader


def _get_note_type(note: notes_.Note) -> models.NotetypeDict:
    note_type = note.note_type()

    if not note_type:
        raise RuntimeError(f'Note "{note}" has no note type.')

    return note_type


def addDefinitionsToCardExporterNote(
    note: notes_.Note,
    term: str,
    dictionaryConfigurations: typing.Iterable[typer.DictionaryConfiguration],
) -> notes_.Note:
    """Add definitions of a term to the configured fields of a note."""
    config = typing.cast(
        typer.Configuration, miutils.get_main_window().addonManager.getConfig(__name__)
    )
    fb = config["frontBracket"]
    bb = config["backBracket"]
    lang = config["ForvoLanguage"]
    note_type = _get_note_type(note)

    fields = miutils.get_main_window().col.models.field_names(note_type)
    database = dictdb.get()

    for dictionary in dictionaryConfigurations:
        tableName = dictionary["tableName"]
        dictName = dictionary["dictName"]
        limit = dictionary["limit"]
        targetField = dictionary["field"]

        if targetField in fields:
            term = re.sub(r"<[^>]+>", "", term)
            term = re.sub(r"\[[^\]]+?\]", "", term)

            if not term:
                continue

            tresults: list[str] = []

            if tableName == "Google Images":
                tresults.append(google_imager.export_images(term, limit))
            elif tableName == "Forvo":
                tresults.append(migaku_forvo.export_audio(term, limit, lang))
            elif tableName != "None":
                dresults, dh, termHeader = database.getDefForMassExp(
                    term, tableName, str(limit), dictName
                )
                tresults.append(formatDefinitions(dresults, termHeader, dh, fb, bb))

            results = "<br><br>".join([i for i in tresults if i != ""])

            if results != "":
                if note[targetField] == "" or note[targetField] == "<br>":
                    note[targetField] = results
                else:
                    note[targetField] += "<br><br>" + results

    return note


def formatDefinitions(
    results: typing.Iterable[typer.DictionaryResult],
    termHeader: str,
    dh: int,
    fb: str,
    bb: str,
) -> str:
    """Format search results as the HTML that is written into a note field."""
    definitions: list[str] = []

    for r in results:
        text = ""

        if dh == 0:
            text = _getTermHeaderText(termHeader, r, fb, bb) + "<br>" + r["definition"]
        else:
            stars = r["starCount"]
            text = r["definition"]

            if "】" in text:
                text = text.replace("】", "】" + stars + " ", 1)
            elif "<br>" in text:
                text = text.replace("<br>", stars + "<br>", 1)
            else:
                text = stars + "<br>" + text

        definitions.append(text)

    return "<br><br>".join(definitions).replace("<br><br><br>", "<br><br>")
