"""The shared copy of the add-on's configuration."""

import typing

from . import miutils, typer

_INSTANCE: typing.Optional[typer.Configuration] = None


def initialize_by_namespace() -> None:
    """Load the configuration from Anki's add-on manager."""
    global _INSTANCE

    _INSTANCE = typing.cast(
        typer.Configuration, miutils.get_main_window().addonManager.getConfig(__name__)
    )


def get() -> typer.Configuration:
    """Get the configuration, raising if it was not loaded."""
    if not _INSTANCE:
        raise RuntimeError("No Migaku dictionary configuration was found.")

    return _INSTANCE


def override_configuration(configuration: typer.Configuration) -> None:
    """Replace the shared configuration."""
    global _INSTANCE

    _INSTANCE = configuration


def refresh_configuration(configuration: typing.Optional[typer.Configuration]) -> None:
    """Replace the configuration, reloading it from Anki if none is given."""
    if configuration is None:  # colint: ignore[API-006]
        initialize_by_namespace()

        return

    override_configuration(configuration)
