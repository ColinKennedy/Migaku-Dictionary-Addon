# -*- coding: utf-8 -*-
#

"""Small message box helpers."""

import typing
from os.path import dirname, join

import aqt
from aqt import main, qt

_T = typing.TypeVar("_T")
_addon_path = dirname(__file__)


def _verify(item: typing.Optional[_T]) -> _T:
    if item is not None:  # colint: ignore[API-006]
        return item

    raise RuntimeError("Expected item to exist but got none.")


def get_main_window() -> main.AnkiQt:
    """Get the Anki main window, which is None until Anki finishes starting."""
    return _verify(aqt.mw)


def miInfo(
    text: str,
    parent: typing.Optional[qt.QWidget] = None,
    level: str = "msg",
    day: bool = True,
) -> int:
    """Show a message box with an OK button."""
    if level == "wrn":
        title = "Migaku Dictionary Warning"
    elif level == "not":
        title = "Migaku Dictionary Notice"
    elif level == "err":
        title = "Migaku Dictionary Error"
    else:
        title = "Migaku Dictionary"

    if not parent:
        parent = get_main_window().app.activeWindow() or get_main_window()

    icon = qt.QIcon(join(_addon_path, "icons", "migaku.png"))
    mb = qt.QMessageBox(parent)

    if not day:
        mb.setStyleSheet(" QMessageBox {background-color: #272828;}")

    mb.setText(text)
    mb.setWindowIcon(icon)
    mb.setWindowTitle(title)
    b = _verify(mb.addButton(qt.QMessageBox.StandardButton.Ok))
    b.setFixedSize(100, 30)
    b.setDefault(True)

    return mb.exec()


def _add_answer_buttons(
    customText: typing.Sequence[str], msg: qt.QMessageBox
) -> qt.QPushButton:
    b = _verify(msg.addButton(qt.QMessageBox.StandardButton.Yes))

    b.setFixedSize(100, 30)
    b.setDefault(True)
    c = _verify(msg.addButton(qt.QMessageBox.StandardButton.No))
    c.setFixedSize(100, 30)

    if customText:
        b.setText(customText[0])
        c.setText(customText[1])
        b.setFixedSize(120, 40)
        c.setFixedSize(120, 40)

    return b


def miAsk(
    text: str,
    parent: typing.Optional[qt.QWidget] = None,
    day: bool = True,
    customText: typing.Sequence[str] = "",
) -> bool:
    """Ask the user a yes or no question."""
    msg = qt.QMessageBox(parent)
    msg.setWindowTitle("Migaku Dictionary")
    msg.setText(text)
    icon = qt.QIcon(join(_addon_path, "icons", "migaku.png"))
    b = _add_answer_buttons(customText, msg)

    if not day:
        msg.setStyleSheet(" QMessageBox {background-color: #272828;}")

    msg.setWindowIcon(icon)
    msg.exec()

    return msg.clickedButton() == b
