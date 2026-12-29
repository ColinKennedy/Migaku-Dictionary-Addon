# -*- coding: utf-8 -*-

"""Connect the add-on to Anki's windows, menus and editors."""

from __future__ import annotations

import functools
import logging
import os
import re
import time
import typing

import aqt.utils
from anki import hooks
from anki import notes as notes_
from anki import utils
from aqt import editcurrent
from aqt import editor as editor_
from aqt import gui_hooks, mw, qt
from aqt import reviewer as reviewer_
from aqt import tagedit
from aqt.addcards import AddCards
from aqt.browser import browser as browser_
from aqt.browser import previewer as previewer_
from PyQt6.QtCore import Qt

from . import (
    addonSettings,
    dictdb,
    editor_compat,
    field_merge,
    global_state,
    google_imager,
    keypress_tracker,
    midict,
    migaku_configuration,
    migaku_dictionary,
    migaku_exporter,
    migaku_forvo,
    migaku_search,
    migaku_settings,
    migaku_widget_global,
    miutils,
    threader,
    typer,
)

if typing.TYPE_CHECKING:
    from anki import models

_IS_EXPORTING_DEFINITIONS = False
_MENU = None
_LOGGER = logging.getLogger(__name__)
_T = typing.TypeVar("_T")


class _ExporterBaseWidget(qt.QWidget):
    def closeEvent(self, event: typing.Optional[qt.QCloseEvent]) -> None:
        _IS_EXPORTING_DEFINITIONS = False

        if event:
            event.accept()


class _ProgressWidget(_ExporterBaseWidget):
    def __init__(self, parent: typing.Optional[qt.QWidget] = None) -> None:
        super().__init__(parent=parent)

        main_layout = qt.QHBoxLayout()
        self.setLayout(main_layout)

        self._bar = qt.QProgressBar()
        # NOTE: A progress display; its text already says what it shows.
        self._label = qt.QLabel()

        main_layout.addWidget(self._bar)
        main_layout.addWidget(self._label)

        if utils.is_mac:
            self._bar.setFixedSize(380, 50)
        else:
            self._bar.setFixedSize(390, 50)

        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def set_maximum(self, value: int) -> None:
        self._bar.setMaximum(value)

    def set_minimum(self, value: int) -> None:
        self._bar.setMinimum(value)

    def set_value(self, value: int) -> None:
        self._bar.setValue(value)


def _get_configuration() -> typer.Configuration:
    return typing.cast(
        typer.Configuration, miutils.get_main_window().addonManager.getConfig(__name__)
    )


def _verify(item: typing.Optional[_T]) -> _T:
    if item is not None:  # colint: ignore[API-006]
        return item

    raise RuntimeError("Expected item to exist but got none.")


def _get_original(
    originals: dict[
        type[object], typing.Callable[[editor_compat.AnyEditor, str], object]
    ],
    instance: object,
) -> typing.Callable[[editor_compat.AnyEditor, str], object]:
    for class_, function in originals.items():
        if isinstance(instance, class_):
            return function

    raise RuntimeError(f'No original function found for "{instance}".')


def _window_loaded() -> None:  # wanna-split: ignore[WS201, WS202, WS208]
    migaku_configuration.initialize_by_namespace()
    _IS_EXPORTING_DEFINITIONS = False
    migaku_settings.clear()
    dictdb.initialize(dictdb.DictDB())
    addon_path = os.path.dirname(__file__)
    tmpdir = os.path.join(addon_path, "temp")
    global_state.IS_BULK_MEDIA_EXPORT_CANCELLED = False

    def _remove_files_inside(path: str) -> None:
        innerDirFiles = [df for df in os.listdir(path)]

        for df in innerDirFiles:
            innerPath = os.path.join(path, df)
            os.remove(innerPath)

    def removeTempFiles() -> None:
        # NOTE: ``temp/`` isn't part of the add-on package, so it doesn't exist
        # on a fresh install. Other modules also write into it.
        os.makedirs(tmpdir, exist_ok=True)
        filelist = [f for f in os.listdir(tmpdir)]

        for f in filelist:
            path = os.path.join(tmpdir, f)

            try:
                os.remove(path)
            except BaseException:
                _remove_files_inside(path)

                os.rmdir(path)

    removeTempFiles()

    # TODO: @ColinKennedy What is this code doing? Remove?
    # js_file = QFile(':/qtwebchannel/qwebchannel.js')
    # assert js_file.open(QIODevice.OpenModeFlag.ReadOnly)
    # js = js_file.readAll().data().decode('utf-8')

    def exportSentence(sentence: str) -> None:
        if (  # colint: ignore[API-001]
            dictionary := migaku_dictionary.get_visible_dictionary()
        ):
            dictionary.dict.exportSentence(sentence)
            showCardExporterWindow()

    def exportImage(img: typing.Sequence[str]) -> None:
        if (  # colint: ignore[API-001]
            dictionary := migaku_dictionary.get_visible_dictionary()
        ):
            if img[1].startswith("[sound:"):
                # TODO: @ColinKennedy - check these type-hints later
                img = typing.cast(tuple[str, str, str], img)
                dictionary.dict.exportAudio(img)
            else:
                img = typing.cast(tuple[str, str], img)
                dictionary.dict.exportImage(img)

            showCardExporterWindow()

    def _initialize_dictionary_if_needed() -> midict.DictInterface:
        if not migaku_dictionary.get_visible_dictionary():
            midict.dictionaryInit()

        return migaku_dictionary.get()

    def extensionBulkTextExport(cards: typing.Sequence[typer.Card]) -> None:
        dictionary = _initialize_dictionary_if_needed()
        dictionary.dict.bulkTextExport(cards)

    def extensionBulkMediaExport(card: typer.Card) -> None:
        dictionary = _initialize_dictionary_if_needed()
        dictionary.dict.bulkMediaExport(card)

    def cancelBulkMediaExport() -> None:
        if (  # colint: ignore[API-001]
            dictionary := migaku_dictionary.get_visible_dictionary()
        ):
            dictionary.dict.cancelBulkMediaExport()

    def extensionCardExport(card: typer.Card) -> None:
        primary = card["primary"]
        secondary = card["secondary"]
        image = card["image"]
        audio = card["audio"]
        configuration = migaku_configuration.get()
        unknownsToSearch = configuration.get("unknownsToSearch", 3)
        autoExportCards = configuration.get("autoAddCards", False)
        unknownWords = card["unknownWords"][:unknownsToSearch]

        if len(unknownWords) > 0:
            if not autoExportCards:
                searchTermList(unknownWords)
                dictionary = migaku_dictionary.get()
            else:
                dictionary = _initialize_dictionary_if_needed()

            dictionary.dict.exportWord(unknownWords[0])
        else:
            dictionary = _initialize_dictionary_if_needed()
            dictionary.dict.exportWord("")

        if audio:
            dictionary.dict.exportAudio(
                (
                    os.path.join(miutils.get_main_window().col.media.dir(), audio),
                    "[sound:" + audio + "]",
                    audio,
                )
            )

        if image:
            dictionary.dict.exportImage(
                (os.path.join(miutils.get_main_window().col.media.dir(), image), image)
            )

        dictionary.dict.exportSentence(primary, secondary)
        _verify(dictionary.dict.addWindow).focusWindow()
        dictionary.dict.attemptAutoAdd(False)
        showCardExporterWindow()

    def showCardExporterWindow() -> None:
        adder = _verify(migaku_dictionary.get().dict.addWindow)
        cardWindow = adder.scrollArea

        if not utils.is_win:
            cardWindow.setWindowState(
                cardWindow.windowState() & ~Qt.WindowState.WindowMinimized
                | Qt.WindowState.WindowActive
            )
            cardWindow.raise_()
        else:
            cardWindow.setWindowFlags(
                cardWindow.windowFlags() | Qt.WindowType.WindowStaysOnTopHint
            )
            cardWindow.show()

            if not adder.alwaysOnTop:
                cardWindow.setWindowFlags(
                    cardWindow.windowFlags() & ~Qt.WindowType.WindowStaysOnTopHint
                )
                cardWindow.show()

    def trySearch(term: str) -> None:
        if dictionary := migaku_dictionary.get_visible_dictionary():
            dictionary.initSearch(term)
            midict.showAfterGlobalSearch()
        elif (
            migaku_configuration.get()["openOnGlobal"]
            and not migaku_dictionary.get_visible_dictionary()
        ):
            midict.dictionaryInit([term])

    def attemptAddCard(*_: object, **__: object) -> None:
        if (  # colint: ignore[API-001]
            dictionary := migaku_dictionary.get_visible_dictionary()
        ):
            window = dictionary.dict.addWindow

            if window and window.scrollArea.isVisible():
                time.sleep(0.3)
                window.addCard()

    def openDictionarySettings() -> None:
        if not migaku_settings.get_unsafe():
            migaku_settings.initialize(
                addonSettings.SettingsGui(
                    miutils.get_main_window(), addon_path, openDictionarySettings
                )
            )

        settings = migaku_settings.get()
        settings.show()

        if settings.windowState() == Qt.WindowState.WindowMinimized:
            settings.setWindowState(Qt.WindowState.WindowNoState)

        settings.setFocus()
        settings.activateWindow()

    def initialize_menu() -> None:
        menu = qt.QMenu("Migaku", mw)

        settings_action = qt.QAction("Dictionary Settings", mw)
        settings_action.triggered.connect(openDictionarySettings)
        menu.addAction(settings_action)

        shortcut = "(Ctrl+W)"

        if utils.is_mac:
            shortcut = "⌘W"

        open_dictionary_action = qt.QAction(f"Open Dictionary {shortcut}", mw)
        open_dictionary_action.triggered.connect(midict.dictionaryInit)
        menu.addAction(open_dictionary_action)

        miutils.get_main_window().form.menubar.insertMenu(
            miutils.get_main_window().form.menuHelp.menuAction(), menu
        )

    initialize_menu()

    migaku_dictionary.clear()

    def _limit_terms(terms: list[str]) -> list[str]:
        configuration = migaku_configuration.get()
        limit = configuration.get("unknownsToSearch", 3)
        terms = terms[:limit]

        return terms

    def searchTermList(terms: list[str]) -> None:
        terms = _limit_terms(terms)

        if not (dictionary := migaku_dictionary.get_visible_dictionary()):
            midict.dictionaryInit(terms)

            return

        for term in terms:
            dictionary.initSearch(term)

        midict.showAfterGlobalSearch()

    def extensionFileNotFound() -> None:
        miutils.miInfo(
            'The media files were not found in your "Download Directory", please make sure you have selected the correct directory.'
        )

    def initGlobalHotkeys() -> None:
        thread = threader.initialize(
            midict.ClipThread(miutils.get_main_window(), addon_path)
        )
        thread.sentence.connect(exportSentence)
        thread.search.connect(trySearch)
        thread.colSearch.connect(migaku_search.performColSearch)
        thread.image.connect(exportImage)
        thread.bulkTextExport.connect(extensionBulkTextExport)
        thread.add.connect(attemptAddCard)
        thread.test.connect(keypress_tracker.capture_key)
        thread.release.connect(keypress_tracker.release_key)
        thread.pageRefreshDuringBulkMediaImport.connect(cancelBulkMediaExport)
        thread.bulkMediaExport.connect(extensionBulkMediaExport)
        thread.extensionCardExport.connect(extensionCardExport)
        thread.searchFromExtension.connect(searchTermList)
        thread.extensionFileNotFound.connect(extensionFileNotFound)
        thread.run()

    if _get_configuration()["globalHotkeys"]:
        initGlobalHotkeys()

    hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+W"), mw)
    hotkey.activated.connect(midict.dictionaryInit)

    hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+S"), mw)
    hotkey.activated.connect(
        lambda: migaku_search.searchTerm(miutils.get_main_window().web)
    )
    hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+Shift+B"), mw)
    hotkey.activated.connect(
        lambda: migaku_search.searchCol(miutils.get_main_window().web)
    )

    def addToContextMenu(self: editor_.EditorWebView, menu: qt.QMenu) -> None:
        def _add_action(menu: qt.QMenu, text: str) -> qt.QAction:
            if action := menu.addAction(text):
                return action

            raise RuntimeError(f'Action "{text}" could not be added.')

        a = _add_action(menu, "Search (Ctrl+S)")
        a.triggered.connect(functools.partial(migaku_search.searchTerm, self))
        b = _add_action(menu, "Search Collection (Ctrl/⌘+Shift+B)")
        b.triggered.connect(functools.partial(migaku_search.searchCol, self))

    # TODO: @ColinKennedy dedent

    def _make_output_column(
        addType: qt.QComboBox, howMany: qt.QSpinBox
    ) -> qt.QVBoxLayout:
        # wanna-split: ignore[WS201]
        bLayout = qt.QVBoxLayout()
        bh1 = qt.QHBoxLayout()
        bh2 = qt.QHBoxLayout()
        bh1.addWidget(qt.QLabel("Output Mode:"))
        bh1.addWidget(addType)
        bh2.addWidget(qt.QLabel("Max Per Dict:"))
        bh2.addWidget(howMany)
        bLayout.addStretch()
        bLayout.addLayout(bh1)
        bLayout.addLayout(bh2)
        bLayout.addStretch()
        bLayout.setContentsMargins(6, 0, 6, 0)

        return bLayout

    def _make_field_column(
        destination: qt.QComboBox, origin: qt.QComboBox
    ) -> qt.QVBoxLayout:
        # wanna-split: ignore[WS201]
        oLayout = qt.QVBoxLayout()
        oh1 = qt.QHBoxLayout()
        oh2 = qt.QHBoxLayout()
        oh1.addWidget(qt.QLabel("Input Field:"))
        oh1.addWidget(origin)
        oh2.addWidget(qt.QLabel("Output Field:"))
        oh2.addWidget(destination)
        oLayout.addStretch()
        oLayout.addLayout(oh1)
        oLayout.addLayout(oh2)
        oLayout.addStretch()
        oLayout.setContentsMargins(6, 0, 6, 0)

        return oLayout

    def exportDefinitionsWidget(  # colint: ignore[API-002]
        browser: browser_.Browser,
    ) -> None:
        # NOTE: Imported here because it is only needed, or only available, at this point.
        import anki.find

        notes = list(browser.selectedNotes())

        if notes:
            fields = anki.find.fieldNamesForNotes(miutils.get_main_window().col, notes)
            generateWidget = qt.QDialog(None, Qt.WindowType.Window)
            layout = qt.QHBoxLayout()
            origin = qt.QComboBox()
            origin.setToolTip("Field to read the word from")
            origin.addItems(fields)
            addType = qt.QComboBox()
            addType.setToolTip("How definitions are added to the field")
            addType.addItems(["Add", "Overwrite", "If Empty"])
            dicts = qt.QComboBox()
            dicts.setToolTip("First dictionary to export from")
            dict2 = qt.QComboBox()
            dict2.setToolTip("Second dictionary to export from")
            dict3 = qt.QComboBox()
            dict3.setToolTip("Third dictionary to export from")
            dictDict = {}
            tempdicts = []
            database = dictdb.get()

            for d in database.getAllDicts():
                dictName = database.cleanDictName(d)
                dictDict[dictName] = d
                tempdicts.append(dictName)

            tempdicts.append("Google Images")
            tempdicts.append("Forvo")
            dicts.addItems(sorted(tempdicts))
            dict2.addItem("None")
            dict2.addItems(sorted(tempdicts))
            dict3.addItem("None")
            dict3.addItems(sorted(tempdicts))
            dictDict["Google Images"] = "Google Images"
            dictDict["Forvo"] = "Forvo"
            dictDict["None"] = "None"
            ex = qt.QPushButton("Execute")
            ex.setToolTip("Add definitions to the selected cards")
            ex.clicked.connect(
                lambda: exportDefinitions(
                    origin.currentText(),
                    destination.currentText(),
                    addType.currentText(),
                    [
                        dictDict[dicts.currentText()],
                        dictDict[dict2.currentText()],
                        dictDict[dict3.currentText()],
                    ],
                    howMany.value(),
                    notes,
                    generateWidget,
                    [dicts.currentText(), dict2.currentText(), dict3.currentText()],
                )
            )
            destination = qt.QComboBox()
            destination.setToolTip("Field to write the definitions into")
            destination.addItems(fields)
            howMany = qt.QSpinBox()
            howMany.setValue(1)
            howMany.setMinimum(1)
            howMany.setMaximum(20)
            oLayout = _make_field_column(destination, origin)
            layout.addLayout(oLayout)
            dlay = qt.QHBoxLayout()
            dlay.addWidget(qt.QLabel("Dictionaries:"))
            dictLay = qt.QVBoxLayout()
            dictLay.addWidget(dicts)
            dictLay.addWidget(dict2)
            dictLay.addWidget(dict3)
            dlay.addLayout(dictLay)
            dlay.setContentsMargins(6, 0, 6, 0)
            layout.addLayout(dlay)
            bLayout = _make_output_column(addType, howMany)
            layout.addLayout(bLayout)
            layout.addWidget(ex)
            layout.setContentsMargins(10, 6, 10, 6)
            generateWidget.setWindowFlags(
                generateWidget.windowFlags()
                | Qt.WindowType.MSWindowsFixedSizeDialogHint
            )
            generateWidget.setWindowTitle("Migaku Dictionary: Export Definitions")
            generateWidget.setWindowIcon(
                qt.QIcon(os.path.join(addon_path, "icons", "migaku.png"))
            )
            generateWidget.setLayout(layout)
            config = _get_configuration()
            savedPreferences = config.get("massGenerationPreferences")

            if savedPreferences:
                if dicts.findText(savedPreferences["dict1"]) != -1:
                    dicts.setCurrentText(savedPreferences["dict1"])

                if dict2.findText(savedPreferences["dict2"]) != -1:
                    dict2.setCurrentText(savedPreferences["dict2"])

                if dict3.findText(savedPreferences["dict3"]) != -1:
                    dict3.setCurrentText(savedPreferences["dict3"])

                if origin.findText(savedPreferences["origin"]) != -1:
                    origin.setCurrentText(savedPreferences["origin"])

                if destination.findText(savedPreferences["destination"]) != -1:
                    destination.setCurrentText(savedPreferences["destination"])

                addType.setCurrentText(savedPreferences["addType"])
                howMany.setValue(savedPreferences["limit"])

            generateWidget.exec()
        else:
            miutils.miInfo(
                "Please select some cards before attempting to export definitions.",
                level="not",
            )

    def getProgressWidgetDefs(
        parent: typing.Optional[qt.QWidget] = None,
    ) -> _ProgressWidget:
        # NOTE: A progress display; its text already says what it shows.
        progressWidget = _ProgressWidget(parent)
        progressWidget.setFixedSize(400, 70)
        progressWidget.setWindowIcon(
            qt.QIcon(os.path.join(addon_path, "icons", "migaku.png"))
        )
        progressWidget.setWindowTitle("Generating Definitions...")
        progressWidget.setWindowModality(Qt.WindowModality.ApplicationModal)

        return progressWidget

    def _get_note_type(note: notes_.Note) -> models.NotetypeDict:
        note_type = note.note_type()

        if not note_type:
            raise RuntimeError(f'Note "{note}" has no note type.')

        return note_type

    def exportDefinitions(
        og: str,
        dest: str,
        addType: str,
        dictNs: list[str],
        howMany: int,
        notes: typing.Sequence[notes_.NoteId],
        generateWidget: qt.QWidget,
        rawNames: list[str],
    ) -> None:
        config = _get_configuration()
        config["massGenerationPreferences"] = {
            "dict1": rawNames[0],
            "dict2": rawNames[1],
            "dict3": rawNames[2],
            "origin": og,
            "destination": dest,
            "addType": addType,
            "limit": howMany,
        }
        miutils.get_main_window().addonManager.writeConfig(
            __name__,
            typing.cast(dict[str, object], config),
        )
        miutils.get_main_window().checkpoint("Definition Export")

        if not miutils.miAsk(
            'Are you sure you want to export definitions for the "'
            + og
            + '" field into the "'
            + dest
            + '" field?'
        ):
            return

        progress = getProgressWidgetDefs()
        progress.set_minimum(0)
        progress.set_maximum(len(notes))

        progress.show()

        val = 0
        fb = config["frontBracket"]
        bb = config["backBracket"]
        lang = config["ForvoLanguage"]
        _IS_EXPORTING_DEFINITIONS = True
        database = dictdb.get()

        for nid in notes:
            if not _IS_EXPORTING_DEFINITIONS:
                break

            note = miutils.get_main_window().col.get_note(nid)
            note_type = _get_note_type(note)

            fields = miutils.get_main_window().col.models.field_names(note_type)

            if og in fields and dest in fields:
                term = re.sub(r"<[^>]+>", "", note[og])
                term = re.sub(r"\[[^\]]+?\]", "", term)

                if not term:
                    continue

                tresults: list[str] = []
                dCount = 0

                for dictN in dictNs:
                    if dictN == "Google Images":
                        tresults.append(google_imager.export_images(term, howMany))
                    elif dictN == "Forvo":
                        tresults.append(migaku_forvo.export_audio(term, howMany, lang))
                    elif dictN != "None":
                        dresults, dh, termHeader = database.getDefForMassExp(
                            term, dictN, str(howMany), rawNames[dCount]
                        )
                        tresults.append(
                            migaku_exporter.formatDefinitions(
                                dresults, termHeader, dh, fb, bb
                            )
                        )

                    dCount += 1

                note[dest] = field_merge.merge(
                    note[dest],
                    field_merge.join(tresults),
                    field_merge.AddType.from_export_label(addType),
                )

                note.flush()

            val += 1
            progress.set_value(val)
            miutils.get_main_window().app.processEvents()

        miutils.get_main_window().progress.finish()
        miutils.get_main_window().reset()
        generateWidget.hide()
        generateWidget.deleteLater()

    def dictOnStart() -> None:
        configuration = _get_configuration()

        if configuration["dictOnStart"]:
            midict.dictionaryInit()

    def setupMenu(browser: browser_.Browser) -> None:
        a = qt.QAction("Export Definitions", browser)
        a.triggered.connect(lambda: exportDefinitionsWidget(browser))
        browser.form.menuEdit.addSeparator()
        browser.form.menuEdit.addAction(a)

    def closeDictionary() -> None:
        if (  # colint: ignore[API-001]
            dictionary := migaku_dictionary.get_visible_dictionary()
        ):
            dictionary.saveSizeAndPos()
            dictionary.hide()

    hooks.addHook("unloadProfile", closeDictionary)
    hooks.addHook("EditorWebView.contextMenuEvent", addToContextMenu)
    hooks.addHook("AnkiWebView.contextMenuEvent", addToContextMenu)
    hooks.addHook("profileLoaded", dictOnStart)
    hooks.addHook("browser.setupMenus", setupMenu)

    def _set_focused_editor(
        self: editor_compat.AnyEditor,
    ) -> None:
        if dictionary := migaku_dictionary.get_visible_dictionary():
            if editor_compat.has_note(self):
                widget = editor_compat.get_window_name(self)

                target = migaku_search.getTarget(widget)

                if not target:
                    raise RuntimeError(
                        f'No target was found for "{widget}" widget. '
                        "Cannot set the current editor to it.",
                    )

                dictionary.dict.setCurrentEditor(self, target)

    def _get_required_target(widget: str) -> str:
        target = migaku_search.getTarget(widget)

        if not target:
            raise RuntimeError("Widget has no target.")

        return target

    def bridgeReroute(self: editor_compat.AnyEditor, cmd: str) -> None:
        ogReroute = _get_original(ogReroutes, self)

        if cmd == "bodyClick":
            dictionary = migaku_dictionary.get_visible_dictionary()

            if not dictionary:
                return

            if not editor_compat.has_note(self):
                return

            widget = editor_compat.get_window_name(self)

            target = _get_required_target(widget)

            dictionary.dict.setCurrentEditor(self, target)

            if hasattr(mw, "migakuEditorLoaded"):
                ogReroute(self, cmd)

            return

        if cmd.startswith("focus"):
            _set_focused_editor(self)

        ogReroute(self, cmd)

    # NOTE: Anki can have more than one editor class (e.g. ``Editor`` and ``NewEditor``).
    ogReroutes: dict[
        type[object], typing.Callable[[editor_compat.AnyEditor, str], object]
    ] = {}

    for editor_class in editor_compat.editor_classes():
        ogReroutes[editor_class] = typing.cast(
            typing.Callable[[editor_compat.AnyEditor, str], object],
            editor_class.onBridgeCmd,
        )
        editor_class.onBridgeCmd = bridgeReroute  # type: ignore[method-assign]

    def setBrowserEditor(self: browser_.Browser) -> None:
        if (  # colint: ignore[API-001]
            dictionary := migaku_dictionary.get_visible_dictionary()
        ):
            if self.editor and editor_compat.has_note(self.editor):
                dictionary.dict.setCurrentEditor(self.editor, "Browser")
            else:
                dictionary.dict.closeEditor()

    browser_.Browser.on_all_or_selected_rows_changed = hooks.wrap(  # type: ignore[method-assign]
        browser_.Browser.on_all_or_selected_rows_changed,
        setBrowserEditor,
    )

    def addHistoryActivated(
        caller: typing.Callable[[AddCards], None],
        *args: object,
        **kwargs: object,
    ) -> None:
        widget = qt.QApplication.focusWidget()

        while widget:
            if isinstance(widget, AddCards):
                break

            widget = typing.cast(typing.Optional[qt.QWidget], widget.parent())

        widget = typing.cast(AddCards, _verify(widget))
        caller(widget)

        dictionary = migaku_dictionary.get_visible_dictionary()

        if not dictionary:
            _LOGGER.error("No visible dictionary found. Cannot edit activated.")

            return

        name = type(widget).__name__
        target = migaku_search.getTarget(name)

        if not target:
            raise RuntimeError(
                f'No target found for "{name}". '
                "Cannot set the current dictionary editor to it.",
            )

        dictionary.dict.setCurrentEditor(widget.editor, target)

    def addEditActivated(
        self: typing.Union[AddCards, editcurrent.EditCurrent],
        event: typing.Optional[qt.QMouseEvent] = None,
    ) -> None:
        dictionary = migaku_dictionary.get_visible_dictionary()

        if not dictionary:
            _LOGGER.error("No visible dictionary found. Cannot edit activated.")

            return

        widget = type(self).__name__
        target = migaku_search.getTarget(widget)

        if not target:
            raise RuntimeError(
                f'No target found for "{widget}". '
                "Cannot set the current dictionary editor to it.",
            )

        dictionary.dict.setCurrentEditor(self.editor, target)

    bodyClick = """document.addEventListener("click", function (ev) {
            pycmd("bodyClick")
        }, false);"""

    def addBodyClick(self: editor_compat.AnyEditor) -> None:
        self.web.eval(bodyClick)

    AddCards.addCards = hooks.wrap(AddCards.addCards, addEditActivated)
    AddCards.onHistory = functools.partial(addHistoryActivated, AddCards.onHistory)  # type: ignore

    def addHotkeys(self: editor_compat.AnyEditor) -> None:
        hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+S"), self.parentWindow)
        hotkey.activated.connect(lambda: migaku_search.searchTerm(self.web))
        hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+Shift+B"), self.parentWindow)
        hotkey.activated.connect(lambda: migaku_search.searchCol(self.web))
        hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+W"), self.parentWindow)
        hotkey.activated.connect(midict.dictionaryInit)

    def addHotkeysToPreview(self: previewer_.Previewer) -> None:
        hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+S"), self._web)
        hotkey.activated.connect(lambda: migaku_search.searchTerm(_verify(self._web)))
        hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+Shift+B"), self._web)
        hotkey.activated.connect(lambda: migaku_search.searchCol(_verify(self._web)))
        hotkey = qt.QShortcut(qt.QKeySequence("Ctrl+W"), self._web)
        hotkey.activated.connect(midict.dictionaryInit)

    previewer_.Previewer.open = hooks.wrap(  # type: ignore[method-assign]
        previewer_.Previewer.open,
        addHotkeysToPreview,
    )

    def _get_parent_widget(widget: qt.QWidget) -> qt.QWidget:
        return _verify(widget.parentWidget())

    def addEditorFunctionality(self: editor_compat.AnyEditor) -> None:
        migaku_widget_global.PARENT_EDITOR = self
        addBodyClick(self)
        addHotkeys(self)

    def gt(obj: object) -> str:
        return type(obj).__name__

    def announceParent(
        self: tagedit.TagEdit, event: typing.Optional[qt.QFocusEvent] = None
    ) -> None:
        dictionary = migaku_dictionary.get_visible_dictionary()

        if not dictionary:
            return

        get = _get_parent_widget
        parent = typing.cast(browser_.Browser, get(get(self)))
        pName = gt(parent)

        if gt(parent) not in [
            "AddCards",
            "EditCurrent",
            "NewAddCards",
            "NewEditCurrent",
        ]:
            parent = typing.cast(
                browser_.Browser,
                aqt.DialogManager._dialogs["Browser"][1],
            )

            if not parent:
                return

            pName = "Browser"

        if not parent.editor:
            return

        dictionary.dict.setCurrentEditor(
            parent.editor, target=migaku_search.getTarget(pName) or ""
        )

    tagedit.TagEdit.focusInEvent = hooks.wrap(  # type: ignore[method-assign]
        tagedit.TagEdit.focusInEvent, announceParent
    )

    for editor_class in editor_compat.editor_classes():
        editor_class.setupWeb = hooks.wrap(  # type: ignore[method-assign]
            editor_class.setupWeb, addEditorFunctionality
        )

    AddCards.mousePressEvent = addEditActivated  # type: ignore[method-assign,assignment]
    editcurrent.EditCurrent.mousePressEvent = addEditActivated  # type: ignore[method-assign,assignment]

    for new_dialog in editor_compat.new_dialog_classes():
        new_dialog.mousePressEvent = addEditActivated  # type: ignore[method-assign,assignment]

    # TODO: @ColinKennedy - replace with functools.partial
    def miLinks(self: reviewer_.Reviewer, cmd: str) -> None:
        if dictionary := migaku_dictionary.get_visible_dictionary():
            dictionary.dict.setReviewer(self)

        ogLinks(self, cmd)

    ogLinks = reviewer_.Reviewer._linkHandler
    reviewer_.Reviewer._linkHandler = miLinks  # type: ignore
    reviewer_.Reviewer.show = hooks.wrap(reviewer_.Reviewer.show, addBodyClick)  # type: ignore


def initialize() -> None:
    """Register the add-on's setup to run when Anki's main window loads."""
    gui_hooks.main_window_did_init.append(_window_loaded)
