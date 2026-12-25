import pytest

from dumb_ui.facades_for_qml.settings_facade import SettingsFacade
from shared.settings_schemas import SettingsSchema


@pytest.fixture
def settings_facade():
    facade = SettingsFacade()
    yield facade


def test_settings_facade_initial_state(settings_facade):
    assert settings_facade.fontScale == 1.0
    assert settings_facade.accentPreset == "blue"
    assert settings_facade.language == "uk"
    assert settings_facade.temperature == 0.7
    assert settings_facade.historyLimit == 50
    assert not settings_facade.isDirty


def test_settings_facade_set_font_scale(settings_facade):
    settings_facade.setFontScale(1.2)
    assert settings_facade.fontScale == 1.2
    assert settings_facade.isDirty


def test_settings_facade_cancel_restores_memento(settings_facade):
    original_scale = settings_facade.fontScale
    settings_facade.setFontScale(1.3)
    assert settings_facade.isDirty
    settings_facade.cancel()
    assert settings_facade.fontScale == original_scale
    assert not settings_facade.isDirty


def test_settings_facade_reset_to_defaults(settings_facade):
    settings_facade.setFontScale(1.2)
    settings_facade.setLanguage("en")
    settings_facade.resetToDefaults()
    assert settings_facade.fontScale == 1.0
    assert settings_facade.language == "uk"
    assert settings_facade.isDirty


def test_settings_facade_accent_presets(settings_facade):
    presets = settings_facade.accentPresets
    assert "blue" in presets
    assert "crimson" in presets
    assert presets["blue"][0].startswith("#")


def test_settings_schema_validation():
    with pytest.raises(ValueError, match="accent_color must be a valid hex color"):
        SettingsSchema(accent_color="invalid")

    with pytest.raises(ValueError, match="language must be one of"):
        SettingsSchema(language="fr")

    with pytest.raises(ValueError, match="Input should be less than or equal to 2"):
        SettingsSchema(temperature=3.0)
