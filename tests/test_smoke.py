"""Make sure the add-on loads on whichever Anki version is installed."""

import importlib
import unittest
from unittest import mock

from . import _support


class Smoke(unittest.TestCase):
    """Check that the add-on can be imported."""

    def test_addon_imports(self) -> None:
        """The add-on's ``__init__`` (and every module it pulls in) must import.

        This is what Anki does at startup. If it fails, Anki shows the
        "Add-on Startup Failed" dialog.

        """
        _support.load_addon()

    def test_vendored_six_supports_this_python(self) -> None:
        """Old vendored ``six`` broke on Python 3.12+ (``six.moves`` import)."""
        _support.load_addon()

        # NOTE: Imported here because Anki can only be imported once the test has set it up.
        from six.moves import queue  # type: ignore[import-untyped]

        self.assertTrue(hasattr(queue, "Queue"))

    def test_message_configuration_uses_anki_addon_manager(self) -> None:
        """The message settings must be read through Anki's add-on manager."""
        addon = _support.load_addon()
        message = importlib.import_module(addon.__name__ + ".migakuMessage")
        manager = mock.Mock(spec_set=["getConfig"])
        manager.getConfig.return_value = {"displayAgain": False}
        window = mock.Mock(addonManager=manager)

        with mock.patch.object(message.miutils, "get_main_window", return_value=window):
            self.assertEqual({"displayAgain": False}, message._getConfig())

        manager.getConfig.assert_called_once_with(message.__name__)
