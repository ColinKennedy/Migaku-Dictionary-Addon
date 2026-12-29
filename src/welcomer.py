"""Load the welcome screen shown in the dictionary window."""

import os

from anki import utils

_CURRENT_DIRECTORY = os.path.dirname(os.path.realpath(__file__))


def _getWelcomeScreen() -> str:
    htmlPath = os.path.join(_CURRENT_DIRECTORY, "welcome.html")

    with open(htmlPath, "r", encoding="utf-8") as fh:
        return fh.read()


def _getMacWelcomeScreen() -> str:
    htmlPath = os.path.join(_CURRENT_DIRECTORY, "macwelcome.html")

    with open(htmlPath, "r", encoding="utf-8") as fh:
        return fh.read()


if utils.is_mac:  # colint: ignore[STY-004]
    welcomeScreen = _getMacWelcomeScreen
else:
    welcomeScreen = _getWelcomeScreen
