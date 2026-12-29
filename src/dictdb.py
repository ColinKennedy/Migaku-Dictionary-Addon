# -*- coding: utf-8 -*-

"""Store and search the imported dictionaries in an SQLite database."""

from __future__ import annotations

import json
import logging
import os.path
import re
import sqlite3
import typing

from . import typer

_addon_path = os.path.dirname(__file__)

from . import miutils  # noqa: E402

_DictionaryHeader = tuple[str, ...]
_INSTANCE: typing.Optional[DictDB] = None
DictSearchResults = dict[str, list[typer.DictionaryResult]]
_LOGGER = logging.getLogger(__name__)


class _DictionaryResultTuple(typing.NamedTuple):
    # See Also: typing.DictionaryResult
    term: str
    altterm: str
    pronunciation: str
    pos: int
    definition: str
    examples: str
    audio: str
    starCount: str


@typing.final
class DictDB:
    """The connection to the add-on's dictionary database."""

    def __init__(self) -> None:
        """Open the database in the add-on's ``user_files`` folder."""
        super().__init__()

        directory = os.path.join(
            miutils.get_main_window().pm.addonFolder(), _addon_path, "user_files", "db"
        )
        os.makedirs(directory, exist_ok=True)

        db_file = os.path.join(directory, "dictionaries.sqlite")

        self._conn: sqlite3.Connection = sqlite3.connect(
            db_file, check_same_thread=False
        )
        cursor = self._conn.cursor()

        if not cursor:
            raise RuntimeError(f'Database "{db_file}" has no cursor. Cannot connect!')

        self._c = cursor
        self._c.execute("PRAGMA foreign_keys = ON")
        self._c.execute("PRAGMA case_sensitive_like=ON;")

        self._c.execute("""
            CREATE TABLE IF NOT EXISTS langnames (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                langname TEXT UNIQUE NOT NULL
            )
            """)

        self._c.execute("""
            CREATE TABLE IF NOT EXISTS dictnames (
                dictname TEXT PRIMARY KEY,
                lid INTEGER NOT NULL,
                fields TEXT NOT NULL,
                addtype TEXT NOT NULL,
                termHeader TEXT,
                duplicateHeader INTEGER DEFAULT 0,
                FOREIGN KEY (lid) REFERENCES langnames(id)
            )
            """)

    def _getDuplicateSetting(self, name: str) -> typing.Optional[tuple[int, str]]:
        self._c.execute(
            "SELECT duplicateHeader, termHeader  FROM dictnames WHERE dictname=?",
            (name,),
        )

        try:
            duplicateHeader, termHeader = self._c.fetchone()

            return duplicateHeader, json.loads(termHeader)
        except BaseException:
            return None

    def _getDefEx(self, sT: str) -> bool:
        return sT in ["Definition", "Example"]

    def _getDictToTable(self) -> dict[str, typer.DictionaryLanguagePair]:
        self._c.execute(
            "SELECT dictname, lid, langname FROM dictnames INNER JOIN langnames ON langnames.id = dictnames.lid;"
        )
        dicts: dict[str, typer.DictionaryLanguagePair] = {}

        try:
            allDs = self._c.fetchall()
        except BaseException:
            return {}

        for d in allDs:
            dicts[d[0]] = {"dict": self._formatDictName(d[1], d[0]), "lang": d[2]}

        return dicts

    def _getQueryCriteria(
        self, col: str, terms: typing.Sequence[str], op: str = "LIKE"
    ) -> str:

        toQuery = ""

        for idx, _ in enumerate(terms):
            if idx == 0:
                toQuery += " " + col + " " + op + " ? "
            else:
                toQuery += " OR " + col + " " + op + " ? "

        return toQuery

    def _applySearchType(self, terms: list[str], sT: typer.SearchTerm) -> None:
        for idx, _ in enumerate(terms):
            if sT in {"Forward", "Pronunciation"}:
                terms[idx] = terms[idx] + "%"
            elif sT == "Backward":
                terms[idx] = "%_" + terms[idx]
            elif sT == "Anywhere":
                terms[idx] = "%" + terms[idx] + "%"
            elif sT == "Exact":
                terms[idx] = terms[idx]
            elif sT == "Definition":
                terms[idx] = "%" + terms[idx] + "%"
            else:
                terms[idx] = "%「%" + terms[idx] + "%」%"

    def _createDB(self, text: str) -> None:
        self._c.execute(
            "CREATE TABLE  IF NOT EXISTS  "
            + text
            + "(term CHAR(40) NOT NULL, altterm CHAR(40), pronunciation CHAR(100), pos CHAR(40), definition TEXT, examples TEXT, audio TEXT, frequency MEDIUMINT, starCount TEXT);"
        )
        self._c.execute(
            "CREATE INDEX IF NOT EXISTS it" + text + " ON " + text + " (term);"
        )
        self._c.execute(
            "CREATE INDEX IF NOT EXISTS itp"
            + text
            + " ON "
            + text
            + " ( term, pronunciation );"
        )
        self._c.execute(
            "CREATE INDEX IF NOT EXISTS ia" + text + " ON " + text + " (altterm);"
        )
        self._c.execute(
            "CREATE INDEX IF NOT EXISTS iap"
            + text
            + " ON "
            + text
            + " ( altterm, pronunciation );"
        )
        self._c.execute(
            "CREATE INDEX IF NOT EXISTS ia" + text + " ON " + text + " (pronunciation);"
        )

    def _deconjugate(
        self,
        terms: list[str],
        conjugations: typing.Sequence[typer.Conjugation],
    ) -> list[str]:
        deconjugations = self._collect_deconjugations(conjugations, terms)

        deconjugations = list(filter(lambda x: len(x) > 1, deconjugations))
        deconjugations = list(set(deconjugations))

        return terms + deconjugations

    def _collect_deconjugations(
        self, conjugations: typing.Sequence[typer.Conjugation], terms: list[str]
    ) -> list[str]:
        deconjugations: list[str] = []

        for term in terms:
            for c in conjugations:
                if term.endswith(c["inflected"]):
                    for x in c["dict"]:
                        deinflected = self._rreplace(term, c["inflected"], x, 1)

                        if "prefix" in c:
                            prefix = c["prefix"]

                            if deinflected.startswith(prefix):
                                deprefixedDeinflected = deinflected[len(prefix) :]

                                if deprefixedDeinflected not in deconjugations:
                                    deconjugations.append(deprefixedDeinflected)

                        if deinflected not in deconjugations:
                            deconjugations.append(deinflected)

        return deconjugations

    def _dropTables(self, text: str) -> None:
        self._c.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE ?;",
            (text,),
        )
        dicts = self._c.fetchall()

        for name in dicts:
            self._c.execute("DROP TABLE " + name[0] + " ;")

    def _executeSearch(
        self,
        dictName: str,
        toQuery: str,
        dictLimit: str,
        termTuple: tuple[str, ...],
    ) -> list[_DictionaryResultTuple]:
        try:
            self._c.execute(
                "SELECT term, altterm, pronunciation, pos, definition, examples, audio, starCount FROM "
                + dictName
                + " WHERE "
                + toQuery
                + " ORDER BY LENGTH(term) ASC, frequency ASC LIMIT "
                + dictLimit
                + " ;",
                termTuple,
            )

            return self._c.fetchall()
        except BaseException:
            return []

    def _formatDictName(self, lid: object, name: str) -> str:
        return "l" + str(lid) + "name" + name

    def _rreplace(self, s: str, old: str, new: str, occurrence: int) -> str:
        li = s.rsplit(old, occurrence)

        return new.join(li)

    def _resultToDict(self, r: _DictionaryResultTuple) -> typer.DictionaryResult:
        return {
            "term": r[0],
            "altterm": r[1],
            "pronunciation": r[2],
            "pos": r[3],
            "definition": r[4],
            "examples": r[5],
            "audio": r[6],
            "starCount": r[7],
        }

    def closeConnection(self) -> None:
        """Close the database cursor."""
        self._c.close()

    def getLangId(self, lang: str) -> typing.Optional[int]:
        """Get the ID of a language, or ``None`` if it is not in the database."""
        self._c.execute("SELECT id FROM langnames WHERE langname = ?;", (lang,))

        row = self._c.fetchone()

        if row is None:
            return None

        # TODO: @ColinKennedy - I think ``lid`` is an int or str but don't know
        lid: int = row[0]

        return lid

    def deleteDict(self, d: str) -> None:
        """Delete a dictionary and its table."""
        self._dropTables(d)
        d_clean = self.cleanDictName(d)
        self._c.execute("DELETE FROM dictnames WHERE dictname = ?;", (d_clean,))
        self.commitChanges()
        self._c.execute("VACUUM;")

    def addDict(self, dictname: str, lang: str, termHeader: str) -> None:
        """Register a new dictionary of a language and create its table."""
        lid = self.getLangId(lang)
        self._c.execute(
            'INSERT INTO dictnames (dictname, lid, fields, addtype, termHeader, duplicateHeader) VALUES (?, ?, "[]", "add", ?, 0);',
            (dictname, lid, termHeader),
        )
        self._createDB(self._formatDictName(lid, dictname))
        self.commitChanges()

    def deleteLanguage(self, langname: str) -> None:
        """Delete a language together with all of its dictionaries."""
        self._dropTables("l" + str(self.getLangId(langname)) + "name%")
        self._c.execute("DELETE FROM langnames WHERE langname = ?;", (langname,))
        self.commitChanges()
        self._c.execute("VACUUM;")

    def addLanguages(self, list: typing.Iterable[str]) -> None:
        """Add new languages."""
        for language in list:
            self._c.execute("INSERT INTO langnames (langname) VALUES (?);", (language,))

        self.commitChanges()

    def hasDbLangs(self) -> bool:
        """Check whether the language table can be read."""
        try:
            self._c.execute("SELECT langname FROM langnames;")
        except sqlite3.OperationalError:
            _LOGGER.warning(
                "No language dictionaries were found. "
                "Maybe the user has not added any dictionaries yet.",
            )

            return False

        return True

    def getCurrentDbLangs(self) -> list[str]:
        """Get the names of every language in the database."""
        self._c.execute("SELECT langname FROM langnames;")

        # TODO: @ColinKennedy add a better try / except or remove it
        try:
            allLs = self._c.fetchall()
        except BaseException:
            return []

        langs: list[str] = []

        for row in allLs:
            langs.append(row[0])

        return langs

    def getUserGroups(self, dicts: list[str]) -> list[typer.DictionaryLanguagePair]:
        """Pair each named dictionary that still exists with its language."""
        currentDicts = self._getDictToTable()
        foundDicts: list[typer.DictionaryLanguagePair] = []

        for d in dicts:
            if d in currentDicts or d in ["Google Images", "Forvo"]:
                if d == "Google Images":
                    foundDicts.append({"dict": "Google Images", "lang": ""})
                elif d == "Forvo":
                    foundDicts.append({"dict": "Forvo", "lang": ""})
                else:
                    foundDicts.append(currentDicts[d])

        return foundDicts

    def getAllDicts(self) -> list[str]:
        """Get the display names of every dictionary."""
        self._c.execute("SELECT dictname, lid FROM dictnames;")
        dicts: list[str] = []

        try:
            allDs = self._c.fetchall()
        except BaseException:
            return []

        for d in allDs:
            dicts.append(self._formatDictName(d[1], d[0]))

        return dicts

    def getAllDictsWithLang(self) -> list[typer.DictionaryLanguagePair]:
        """Get every dictionary along with its language."""
        self._c.execute(
            "SELECT dictname, lid, langname FROM dictnames INNER JOIN langnames ON langnames.id = dictnames.lid;"
        )
        dicts: list[typer.DictionaryLanguagePair] = []

        try:
            allDs = self._c.fetchall()
        except BaseException:
            return []

        for d in allDs:
            dicts.append({"dict": self._formatDictName(d[1], d[0]), "lang": d[2]})

        return dicts

    def getDefaultGroups(self) -> dict[str, list[typer.DictionaryLanguagePair]]:
        """Build one default dictionary group per language."""
        langs = self.getCurrentDbLangs()
        dictsByLang: dict[str, list[typer.DictionaryLanguagePair]] = {}

        for lang in langs:
            self._c.execute(
                "SELECT dictname, lid FROM dictnames INNER JOIN langnames ON langnames.id = dictnames.lid WHERE langname = ?;",
                (lang,),
            )
            dictionaries = self._read_group_dictionaries(lang)

            if dictionaries:
                dictsByLang[lang] = dictionaries

        return dictsByLang

    def _read_group_dictionaries(self, lang: str) -> list[typer.DictionaryLanguagePair]:
        allDs = self._c.fetchall()
        dictionaries: list[typer.DictionaryLanguagePair] = []

        for d in allDs:
            dictionaries.append(
                {"dict": self._formatDictName(d[1], d[0]), "lang": lang}
            )

        return dictionaries

    def cleanDictName(self, name: str) -> str:
        """Strip the internal ``l<id>name`` prefix from a dictionary table name."""
        return re.sub(r"l\d+name", "", name)

    def searchTerm(  # colint: ignore[API-002]
        self,
        term: str,
        selectedGroup: typer.DictionaryGroup2,
        conjugations: dict[str, list[typer.Conjugation]],
        sT: typer.SearchTerm,
        deinflect: bool,
        dictLimit: str,
        maxDefs: int,
    ) -> tuple[DictSearchResults, set[str]]:
        """Search a dictionary group for a term, trying its deconjugations too."""
        alreadyConjTyped: dict[str, list[str]] = {}
        results: dict[str, list[typer.DictionaryResult]] = {}
        group = selectedGroup["dictionaries"]
        totalDefs = 0
        defEx = self._getDefEx(sT)
        op = "LIKE"

        if defEx:
            column = "definition"
        elif sT == "Pronunciation":
            column = "pronunciation"
        else:
            column = "term"

        if sT == "Exact":
            op = "="

        terms = [term]
        terms.append(term.lower())
        terms.append(term.capitalize())
        terms = list(set(terms))
        known_dictionaries: set[str] = set()

        for dic in group:
            if dic["dict"] == "Google Images":
                known_dictionaries.add("Google Images")

                continue
            elif dic["dict"] == "Forvo":
                known_dictionaries.add("Forvo")

                continue

            if deinflect:
                if dic["lang"] in alreadyConjTyped:
                    terms = alreadyConjTyped[dic["lang"]]
                elif dic["lang"] in conjugations:
                    terms = self._deconjugate(terms, conjugations[dic["lang"]])
                    self._applySearchType(terms, sT)
                    alreadyConjTyped[dic["lang"]] = terms
                else:
                    self._applySearchType(terms, sT)
                    alreadyConjTyped[dic["lang"]] = terms
            else:
                if term in alreadyConjTyped:
                    terms = alreadyConjTyped[term]
                else:
                    self._applySearchType(terms, sT)
                    alreadyConjTyped[term] = terms

            toQuery = self._getQueryCriteria(column, terms, op)
            termTuple = tuple(terms)
            allRs = self._executeSearch(dic["dict"], toQuery, dictLimit, termTuple)
            dictRes: list[typer.DictionaryResult] = []

            if len(allRs) > 0:
                for r in allRs:
                    totalDefs += 1
                    dictRes.append(self._resultToDict(r))

                    if totalDefs >= maxDefs:
                        results[self.cleanDictName(dic["dict"])] = dictRes

                        return results, known_dictionaries

                results[self.cleanDictName(dic["dict"])] = dictRes
            elif not defEx and not sT == "Pronunciation":
                columns = ["altterm", "pronunciation"]

                for col in columns:
                    toQuery = self._getQueryCriteria(col, terms, op)
                    termTuple = tuple(terms)
                    allRs = self._executeSearch(
                        dic["dict"], toQuery, dictLimit, termTuple
                    )

                    if len(allRs) > 0:
                        for r in allRs:
                            totalDefs += 1
                            dictRes.append(self._resultToDict(r))

                            if totalDefs >= maxDefs:
                                results[self.cleanDictName(dic["dict"])] = dictRes

                                return results, known_dictionaries

                        results[self.cleanDictName(dic["dict"])] = dictRes

                        break

        return results, known_dictionaries

    def getDefForMassExp(
        self,
        term: str,
        dN: str,
        limit: str,
        rN: str,
    ) -> tuple[list[typer.DictionaryResult], int, str]:
        """Look up definitions of a term for a mass definition export."""
        result = self._get_required_duplicate_setting(rN)

        duplicateHeader, termHeader = result
        results: list[typer.DictionaryResult] = []
        columns = ["term", "altterm", "pronunciation"]

        for col in columns:
            terms = [term]
            toQuery = " " + col + " = ? "
            termTuple = tuple(terms)
            allRs = self._executeSearch(dN, toQuery, limit, termTuple)

            if len(allRs) > 0:
                for r in allRs:
                    results.append(self._resultToDict(r))

                break

        return results, duplicateHeader, termHeader

    def _get_required_duplicate_setting(self, rN: str) -> tuple[int, str]:
        result = self._getDuplicateSetting(rN)

        if not result:
            raise RuntimeError(f'Cannot get duplicate settings from "{rN}" rN.')

        return result

    def importToDict(
        self, dictName: str, dictionaryData: typing.Iterable[list[str]]
    ) -> None:
        """Insert entries into a dictionary's table."""
        self._c.executemany(
            "INSERT INTO "
            + dictName
            + " (term, altterm, pronunciation, pos, definition, examples, audio, frequency, starCount) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);",
            dictionaryData,
        )

    def setFieldsSetting(self, name: str, fields: str) -> None:
        """Save which note fields a dictionary exports into."""
        self._c.execute(
            "UPDATE dictnames SET fields = ? WHERE dictname=?", (fields, name)
        )
        self.commitChanges()

    def setAddType(self, name: str, addType: str) -> None:
        """Save how a dictionary's definitions are added to a field."""
        self._c.execute(
            "UPDATE dictnames SET addtype = ? WHERE dictname=?", (addType, name)
        )
        self.commitChanges()

    def getFieldsSetting(self, name: str) -> typing.Optional[list[str]]:
        """Get the note fields a dictionary exports into."""
        self._c.execute("SELECT fields FROM dictnames WHERE dictname=?", (name,))

        # TODO: Remove try/except
        try:
            (fields,) = self._c.fetchone()
        except BaseException:
            return None

        return typing.cast(list[str], json.loads(fields))

    def getAddTypeAndFields(
        self, dictName: str
    ) -> typing.Optional[tuple[list[str], str]]:
        """Get a dictionary's export fields and add type."""
        self._c.execute(
            "SELECT fields, addtype FROM dictnames WHERE dictname=?", (dictName,)
        )

        # TODO: Remove try/except
        try:
            fields, addType = self._c.fetchone()

            return json.loads(fields), addType
        except BaseException:
            return None

    def getDupHeaders(self) -> typing.Optional[dict[str, int]]:
        """Get the duplicate header setting of every dictionary."""
        # TODO: @ColinKennedy - the dict value might be int or bool. Not sure.
        self._c.execute("SELECT dictname, duplicateHeader FROM dictnames")

        # TODO: Remove try/except
        try:
            dictHeaders = self._c.fetchall()
            results: dict[str, int] = {}

            if len(dictHeaders) > 0:
                for r in dictHeaders:
                    results[r[0]] = r[1]

                return results
        except BaseException:
            return None

        return None

    def setDupHeader(self, duplicateHeader: str, name: str) -> None:
        """Save the duplicate header setting of a dictionary."""
        self._c.execute(
            "UPDATE dictnames SET duplicateHeader = ? WHERE dictname=?",
            (duplicateHeader, name),
        )
        self.commitChanges()

    def getTermHeaders(self) -> typing.Optional[dict[str, _DictionaryHeader]]:
        """Get the definition header layout of every dictionary."""
        self._c.execute("SELECT dictname, termHeader FROM dictnames")

        # TODO: Remove try/except
        try:
            results = self._read_term_headers()

            return results
        except BaseException:
            _LOGGER.exception("Unable to get term headers.")

            return None

    def _read_term_headers(self) -> dict[str, tuple[str, ...]]:
        dictHeaders = typing.cast(list[tuple[str, str]], self._c.fetchall())
        # wanna-split: ignore[WS201]
        results: dict[str, _DictionaryHeader] = {}

        for entry in dictHeaders:
            dictionary_name = entry[0]
            headers = entry[1]
            results[dictionary_name] = typing.cast(
                _DictionaryHeader,
                tuple(json.loads(headers)),
            )

        return results

    def getAddType(self, name: str) -> typing.Optional[typer.AddType]:
        """Get how a dictionary's definitions are added to a field."""
        self._c.execute("SELECT addtype FROM dictnames WHERE dictname=?", (name,))

        # TODO: Remove try/except
        try:
            (addType,) = self._c.fetchone()

            return typing.cast(typer.AddType, addType)
        except BaseException:
            return None

    def getDictTermHeader(self, dictname: str) -> str:
        """Get the definition header layout of one dictionary."""
        self._c.execute(
            "SELECT termHeader FROM dictnames WHERE dictname=?", (dictname,)
        )

        return typing.cast(str, self._c.fetchone()[0])

    def setDictTermHeader(self, dictname: str, termheader: str) -> None:
        """Save the definition header layout of a dictionary."""
        self._c.execute(
            "UPDATE dictnames SET termHeader = ? WHERE dictname=?",
            (termheader, dictname),
        )
        self.commitChanges()

    def commitChanges(self) -> None:
        """Commit the pending database changes."""
        self._conn.commit()


def get() -> DictDB:
    """Get the shared database, raising if it was not initialized."""
    if _INSTANCE:
        return _INSTANCE

    raise RuntimeError("No database has been initialized yet.")


def clear() -> None:
    """Forget the shared database."""
    global _INSTANCE

    _INSTANCE = None


def initialize(database: DictDB) -> None:
    """Set the shared database."""
    global _INSTANCE

    _INSTANCE = database
