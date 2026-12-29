"""Types shared across the add-on."""

from __future__ import annotations

import typing

T = typing.TypeVar("T")

AddType = typing.Union[
    typing.Literal["add"],
    typing.Literal["no"],
    typing.Literal["overwrite"],
]

GroupName = typing.Union[
    typing.Literal["All"], typing.Literal["Google Images"], typing.Literal["Forvo"]
]
SearchMode = typing.Union[
    typing.Literal["Forward"],
    typing.Literal["Backward"],
    typing.Literal["Exact"],
    typing.Literal["Anywhere"],
    typing.Literal["Definition"],
    typing.Literal["Example"],
    typing.Literal["Pronunciation"],
]
SearchTerm = typing.Union[
    typing.Literal["Forward"],
    typing.Literal["Pronunciation"],
    typing.Literal["Backward"],
    typing.Literal["Anywhere"],
    typing.Literal["Exact"],
    typing.Literal["Definition"],
]


class _GenerationPreferences(typing.TypedDict):
    addType: str
    destination: str
    dict1: str
    dict2: str
    dict3: str
    limit: int
    origin: str


class Card(typing.TypedDict):
    """A card sent by the browser extension."""

    # unknowns: list[str]
    audio: str
    bulk: bool
    image: typing.Optional[str]
    primary: str
    secondary: str
    total: int
    unknownWords: list[str]


# TODO: @ColinKennedy - Probably the Literal[False] is should be `| None`
class Configuration(typing.TypedDict):
    """The add-on's saved settings, as described in ``config.json``."""

    autoAddCards: bool
    autoAddDefinitions: bool
    autoDefinitionSettings: typing.Optional[list[DefinitionSetting]]
    backBracket: str
    condensedAudioDirectory: typing.Optional[str]
    currentDeck: typing.Optional[str]
    currentGroup: GroupName
    currentTemplate: typing.Optional[str]
    day: bool
    deinflect: bool
    dictAlwaysOnTop: bool
    dictOnStart: bool
    dictSearch: int
    dictSizePos: typing.Union[tuple[int, int, int, int], typing.Literal[False]]
    disableCondensed: bool
    displayAgain: bool
    exporterLastTags: str
    exporterSizePos: typing.Union[tuple[int, int, int, int], typing.Literal[False]]
    failedFFMPEGInstallation: bool
    fontSizes: tuple[int, int]
    frontBracket: str
    globalHotkeys: bool
    googleSearchRegion: str
    highlightSentences: bool
    highlightTarget: bool
    jReadingCards: bool
    jReadingEdit: bool
    massGenerationPreferences: _GenerationPreferences
    maxHeight: int
    maxSearch: int
    maxWidth: int
    mp3Convert: bool
    onetab: bool
    openOnGlobal: bool
    safeSearch: bool
    searchMode: SearchMode
    showTarget: bool
    tooltips: bool
    unknownsToSearch: int

    DictionaryGroups: dict[str, DictionaryGroup]
    ExportTemplates: dict[str, ExportTemplate]
    GoogleImageFields: list[str]
    ForvoFields: list[str]
    ForvoAddType: AddType
    ForvoLanguage: str  # typing.Literal["Japanese"]  # TODO: @ColinKennedy add more languages later
    GoogleImageAddType: AddType


class Conjugation(typing.TypedDict):
    """One rule that turns an inflected ending back into dictionary forms."""

    dict: str
    inflected: str
    prefix: str


class DefinitionSetting(typing.TypedDict):
    """A dictionary to add definitions from automatically, and how many."""

    name: str
    limit: int


class Dictionary(typing.NamedTuple):
    """A dictionary's position in a group."""

    dictionary_index: int
    order: int
    text: str


class DictionaryConfiguration(typing.TypedDict):
    """Where to put definitions from one dictionary."""

    dictName: str
    field: str
    limit: int
    tableName: str


class DictionaryLanguagePair(typing.TypedDict):
    """A dictionary's table name and its language."""

    dict: str
    lang: str  # TODO: @ColinKennedy this type may not be right


class DictionaryGroup2(typing.TypedDict):
    """A dictionary group resolved to its existing dictionaries."""

    # TODO: @ColinKennedy - I think bool is actually str. Test that later.
    customFont: bool
    dictionaries: list[DictionaryLanguagePair]
    font: str


class DictionaryGroup(typing.TypedDict):
    """A dictionary group as saved in the configuration."""

    # TODO: @ColinKennedy - I think bool is actually str. Test that later.
    customFont: bool
    dictionaries: list[str]
    font: str


class DictionaryResult(typing.TypedDict):
    """One entry found in a dictionary."""

    # TODO: @ColinKennedy - Check the types here, later
    term: str
    altterm: str
    pronunciation: str
    pos: int
    definition: str
    examples: str
    audio: str
    starCount: str


# TODO: @ColinKennedy - Rename this classes later
# TODO: @ColinKennedy - DictionaryFrequencyResult might actually be DictionaryResult
class DictionaryFrequencyResult(typing.TypedDict):
    """A dictionary entry along with its frequency ranking."""

    term: str
    altterm: str
    pronunciation: str
    pos: int
    definition: str
    examples: str
    audio: str
    starCount: str
    frequency: int


class DictionaryLanguageIndex(typing.TypedDict):
    """A language offered by a dictionary server, with its dictionaries."""

    # TODO: @ColinKennedy - Check if these key / values work
    name_en: str
    name_native: str
    to_languages: typing.Optional[typing.Sequence[DictionaryLanguageIndex]]
    dictionaries: typing.Sequence[IndexDictionary]

    conjugation_url: str
    frequency_url: str


class DictionaryLanguageIndex2Pack(typing.TypedDict):
    """The dictionary server's index of languages."""

    # TODO: @ColinKennedy - Check if these key / values work
    languages: typing.Optional[typing.Sequence[DictionaryLanguageIndex2Index]]


class DictionaryLanguageIndex2Index(typing.TypedDict):
    """The data files that a server offers for one language."""

    # TODO: @ColinKennedy - Can we merge this class with `DictionaryLanguageIndex`
    code: str
    dictionaries: typing.Sequence[IndexDictionary]
    frequency_url: str
    name_en: str
    name_native: str
    to_languages: typing.Optional[typing.Sequence[DictionaryLanguageIndex]]


class ExportTemplate(typing.TypedDict):
    """Which note fields each part of an exported card goes into."""

    audio: str
    image: str
    secondary: typing.Optional[str]
    sentence: str
    word: str

    # TODO: @ColinKennedy - Not sure if these keys/values are correct. It seemed as
    # though `src/cardExporter.py` needed them but still not sure.
    noteType: str
    notes: str
    separator: str

    # TODO: @ColinKennedy - Not sure if these keys/values are correct. It seemed as
    # though `src/cardExporter.py` needed them but still not sure.
    specific: dict[str, list[str]]
    unspecified: str


class IndexDictionary(typing.TypedDict):
    """A dictionary listed in a server's index."""

    name: str
    description: str
    url: str


def check_t(item: typing.Optional[T]) -> T:
    """Return the item, raising if it is ``None``."""
    if item is None:  # colint: ignore[API-006]
        raise RuntimeError("Item was not defined as expected.")

    return item
