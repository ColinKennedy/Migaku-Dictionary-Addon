# -*- coding: utf-8 -*-
#

"""The search history model and its window."""

from __future__ import annotations

import datetime
import typing

from anki import utils
from aqt import qt

from . import miutils

if typing.TYPE_CHECKING:
    from . import midict


class HistoryModel(qt.QAbstractTableModel):
    """A table model over the past searches."""

    # TODO: @ColinKennedy fix the cyclic dependency (midict -> history -> midict.DictInterface) later
    def __init__(
        self,
        history: list[list[str]],
        parent: "midict.DictInterface",
    ) -> None:
        """Wrap the saved history entries."""
        super().__init__(parent)

        self.history = history
        self.dictInt = parent
        self.justTerms = [item[0] for item in history]

    def rowCount(self, index: qt.QModelIndex = qt.QModelIndex()) -> int:
        """Get the number of history entries."""
        return len(self.history)

    def columnCount(self, index: qt.QModelIndex = qt.QModelIndex()) -> int:
        """Get the number of columns: the term and its date."""
        return 2

    def data(
        self,
        index: qt.QModelIndex,
        role: int = qt.Qt.ItemDataRole.DisplayRole,
    ) -> typing.Optional[str]:
        """Get the text shown in a table cell."""
        if not index.isValid():  # colint: ignore[API-001]
            # TODO: @ColinKennedy this check is not necessary
            return None

        if not 0 <= index.row() < len(self.history):
            return None

        if (
            role == qt.Qt.ItemDataRole.DisplayRole
            or role == qt.Qt.ItemDataRole.EditRole
        ):
            term = self.history[index.row()][0]
            date = self.history[index.row()][1]

            if index.column() == 0:
                return term
            elif index.column() == 1:
                return date

        return None

    def headerData(
        self,
        section: int,
        orientation: qt.Qt.Orientation,
        role: int = qt.Qt.ItemDataRole.DisplayRole,
    ) -> typing.Optional[str]:
        """Get the label of a row or column header."""
        if role != qt.Qt.ItemDataRole.DisplayRole:  # colint: ignore[API-001]
            return None

        if orientation == qt.Qt.Orientation.Vertical:
            return str(section + 1)

        return None

    def insertRows(
        self,
        position: typing.Optional[int] = None,
        rows: int = 1,
        index: qt.QModelIndex = qt.QModelIndex(),
        term: str = "",
        date: str = "",
    ) -> bool:
        """Insert a search into the history."""
        if not position:
            position = self.rowCount()

        if rows < 0:
            return False

        changed = False

        self.beginInsertRows(qt.QModelIndex(), position, position)

        for row in range(rows):
            if term and date:
                if term in self.justTerms:
                    index_ = self.justTerms.index(term)
                    self.removeRows(index_)

                    del self.justTerms[index_]

                self.history.insert(0, [term, date])
                self.justTerms.insert(0, term)

                changed = True

        self.endInsertRows()
        self.dictInt.saveHistory()

        return changed

    def removeRows(
        self,
        position: int,
        rows: int = 1,
        index: qt.QModelIndex = qt.QModelIndex(),
    ) -> bool:
        """Remove history entries and save the result."""
        # TODO: @ColinKennedy add range-check here
        # TODO: @ColinKennedy this code probably doesn't work. Fix?
        self.beginRemoveRows(qt.QModelIndex(), position, position + rows - 1)
        del self.history[position : position + rows]
        self.endRemoveRows()
        self.dictInt.saveHistory()

        return True


class HistoryBrowser(qt.QWidget):
    """The window that lists past searches."""

    def __init__(
        self,
        historyModel: HistoryModel,
        parent: midict.DictInterface,
    ) -> None:
        """Build the history table."""
        super().__init__(parent, qt.Qt.WindowType.Window)

        self.setAutoFillBackground(True)
        self.resize(300, 200)
        self.tableView = qt.QTableView()
        self.model = historyModel
        self.dictInt = parent
        self.tableView.setModel(self.model)
        self.clearHistory = qt.QPushButton("Clear History")
        self.clearHistory.setToolTip("Delete every entry of the search history")
        self.clearHistory.clicked.connect(self._deleteHistory)
        self.tableView.doubleClicked.connect(self._searchAgain)
        self._setupTable()
        self.setLayout(self._getLayout())
        self.setColors()
        self.hotkeyEsc = qt.QShortcut(qt.QKeySequence("Esc"), self)
        self.hotkeyEsc.activated.connect(self.hide)

    def _getLayout(self) -> qt.QVBoxLayout:
        vbox = qt.QVBoxLayout()
        vbox.addWidget(self.tableView)
        hbox = qt.QHBoxLayout()
        self.clearHistory.setFixedSize(100, 30)
        hbox.addStretch()
        hbox.addWidget(self.clearHistory)
        vbox.addLayout(hbox)
        vbox.setContentsMargins(2, 2, 2, 2)

        return vbox

    def _deleteHistory(self) -> None:
        if not miutils.miAsk(
            "Clearing your history cannot be undone. Would you like to proceed?", self
        ):
            return

        self.model.removeRows(0, len(self.model.history))

    def _searchAgain(self) -> None:
        date = str(datetime.date.today())
        model = self.tableView.selectionModel()

        if not model:
            raise RuntimeError(
                f'Cannot search again. "{self.tableView}" has no selection model.'
            )

        term = self.model.index(model.currentIndex().row(), 0).data()
        self.model.insertRows(term=term, date=date)
        self.dictInt.initSearch(term)

    def _setupTable(self) -> None:
        tableHeader = self.tableView.horizontalHeader()

        if not tableHeader:
            raise RuntimeError(f'No horizontalHeader for "{self.tableView}" was found.')

        tableHeader.setSectionResizeMode(0, qt.QHeaderView.ResizeMode.Stretch)
        tableHeader.setSectionResizeMode(1, qt.QHeaderView.ResizeMode.Stretch)
        self.tableView.setSelectionBehavior(
            qt.QAbstractItemView.SelectionBehavior.SelectRows
        )
        tableHeader.hide()

    def setColors(self) -> None:
        """Apply the day or night color theme."""
        if self.dictInt.nightModeToggler.day:
            if utils.is_mac:
                self.tableView.setStyleSheet(self.dictInt.getMacTableStyle())
            else:
                self.tableView.setStyleSheet("")

            self.setPalette(self.dictInt.ogPalette)
        else:
            self.setPalette(self.dictInt.nightPalette)
            self.tableView.setStyleSheet(self.dictInt.getTableStyle())
