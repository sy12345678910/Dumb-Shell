"""Tests for dumb_ui.ui_endpoint.Localization."""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtQml import QQmlApplicationEngine

from dumb_ui.ui_endpoint import Localization


def test_localization_switches_and_falls_back(qapp) -> None:
    engine = QQmlApplicationEngine()
    localization = Localization(qapp, engine)

    emissions: list[str] = []
    localization.localeChanged.connect(lambda: emissions.append(localization.locale))

    initial = localization.locale

    # switching to a shipped translation emits once
    localization.setLocale("de")
    assert localization.locale == "de"
    assert emissions == ["de"]

    # same locale is a no-op
    localization.setLocale("de")
    assert emissions == ["de"]

    # empty name is a no-op
    localization.setLocale("")
    assert localization.locale == "de"
    assert emissions == ["de"]

    # unsupported locale falls back to English translator but keeps the name
    localization.setLocale("fr")
    assert localization.locale == "fr"
    assert emissions == ["de", "fr"]

    # back to a real locale works again
    localization.setLocale("en")
    assert localization.locale == "en"
    assert emissions == ["de", "fr", "en"]

    # restoring the initial locale is fine even if it equals current
    if initial != "en":
        localization.setLocale(initial)
        assert localization.locale == initial
