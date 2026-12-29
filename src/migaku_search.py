"""Run dictionary and collection searches from Anki's web views."""

import re
import typing

import aqt
from anki import utils
from aqt import qt

from . import midict, migaku_dictionary, migaku_widget_global, miutils


def _selectedText(page: qt.QWebEngineView) -> typing.Optional[str]:
    text = page.selectedText()

    if not text:
        return None

    return text


def getTarget(name: str) -> typing.Optional[str]:
    """Get the dictionary's name for one of Anki's editor windows."""
    if name in ("AddCards", "NewAddCards"):
        return "Add"
    elif name in ("EditCurrent", "NewEditCurrent", "MigakuEditCurrent"):
        return "Edit"
    elif name == "Browser":
        return name

    return None


def performColSearch(text: str) -> None:
    """Search the card browser for a piece of text."""
    if not text:  # colint: ignore[API-001]
        return

    text = text.strip()
    browser = aqt.DialogManager._dialogs["Browser"][1]

    if not browser:
        miutils.get_main_window().onBrowse()
        browser = aqt.DialogManager._dialogs["Browser"][1]

    if not browser:
        return

    browser.form.searchEdit.lineEdit().setText(text)
    browser.onSearchActivated()
    browser.activateWindow()

    if not utils.is_win:
        browser.setWindowState(
            browser.windowState() & ~qt.Qt.WindowState.WindowMinimized
            | qt.Qt.WindowState.WindowActive
        )
        browser.raise_()
    else:
        browser.setWindowFlags(
            browser.windowFlags() | qt.Qt.WindowType.WindowStaysOnTopHint
        )
        browser.show()
        browser.setWindowFlags(
            browser.windowFlags() & ~qt.Qt.WindowType.WindowStaysOnTopHint
        )
        browser.show()


def searchCol(self: qt.QWebEngineView) -> None:
    """Search the card collection for the selected text."""
    text = _selectedText(self)

    if text:
        performColSearch(text)


def _search_and_set_target(self: qt.QWebEngineView, text: str) -> None:
    dictionary = migaku_dictionary.get()
    dictionary.ensureVisible()
    dictionary.initSearch(text)

    title = self.title()

    if title == "main webview":
        if miutils.get_main_window().state == "review":
            dictionary.dict.setReviewer(miutils.get_main_window().reviewer)
    elif title == "editor":
        parent = migaku_widget_global.get_parent_editor()
        target = getTarget(type(parent.parentWindow).__name__)
        dictionary.dict.setCurrentEditor(parent, target=target or "")


def searchTerm(self: qt.QWebEngineView) -> None:
    """Search the dictionary for the selected text."""
    text = _selectedText(self)

    if not text:
        return

    text = re.sub(r"\[[^\]]+?\]", "", text)
    text = text.strip()

    if not migaku_dictionary.get_visible_dictionary():
        midict.dictionaryInit([text])

    _search_and_set_target(self, text)

    midict.showAfterGlobalSearch()
