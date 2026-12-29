"""The shared instance of the settings window."""

import typing

from . import addonSettings

_INSTANCE: typing.Optional[addonSettings.SettingsGui] = None


def clear() -> None:
    """Forget the settings window."""
    _INSTANCE = None


def initialize(settings: addonSettings.SettingsGui) -> None:
    """Set the settings window."""
    global _INSTANCE

    _INSTANCE = settings


def get() -> addonSettings.SettingsGui:
    """Get the settings window, raising if there is none."""
    if _INSTANCE:
        return _INSTANCE

    raise RuntimeError("No settings GUI was initialized.")


def get_unsafe() -> typing.Optional[addonSettings.SettingsGui]:
    """Get the settings window, or ``None`` if there is none."""
    return _INSTANCE
