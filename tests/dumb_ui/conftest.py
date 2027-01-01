"""Shared fixtures for the dumb_ui tests."""

import os

import pytest

# No display needed and no test windows on the desktop. Set QT_QPA_PLATFORM to override.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _gui_application(qapp) -> None:
    """Create the process-wide Qt application as a GUI one in every test order.

    Qt keeps a single application instance. A bare QCoreApplication made by an earlier
    test would be reused by `qapp`/`qtbot`, and creating a window on it aborts Python.
    """
