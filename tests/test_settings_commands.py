"""Tests for dumb_ui.settings.commands (GetSchemaFields / SetSettingValue)."""

import pytest
from pydantic import ValidationError

from dumb_ui.settings.commands import (
    GetSchemaFieldsCommand,
    SetSettingValueCommand,
)
from shared.settings_schemas import ACCENT_PRESETS, SettingsSchema


def test_get_schema_fields_filters_sorts_and_marks_keys() -> None:
    fields = GetSchemaFieldsCommand("interface").execute()
    keys = [f["key"] for f in fields]

    # every returned field belongs to the requested category and exposes its key
    assert fields
    assert all(f.get("category") == "interface" for f in fields)
    assert all(f["key"] in SettingsSchema.model_fields for f in fields)

    # sorted by declared order
    orders = [f.get("order", 0) for f in fields]
    assert orders == sorted(orders)

    # hidden fields are excluded even if category matched
    assert "accent_color" not in keys

    # stable anchors that must keep their relative order
    assert keys.index("is_dark") < keys.index("language")

    # ai category returns a disjoint set
    ai_keys = {f["key"] for f in GetSchemaFieldsCommand("ai").execute()}
    assert ai_keys and not ai_keys & set(keys)

    # unknown category yields nothing
    assert GetSchemaFieldsCommand("nonexistent").execute() == []


def test_set_setting_value_updates_and_tracks_change() -> None:
    current = SettingsSchema()
    command = SetSettingValueCommand(current, "font_scale", 1.2)
    updated = command.execute()

    assert command.changed is True
    assert updated.font_scale == 1.2
    assert command.undo() is current


def test_set_setting_value_noop_cases() -> None:
    current = SettingsSchema()

    unknown = SetSettingValueCommand(current, "no_such_key", 1)
    assert unknown.execute() is current
    assert unknown.changed is False

    same = SetSettingValueCommand(current, "language", "uk")
    assert same.execute() is current
    assert same.changed is False


def test_set_setting_value_accent_preset_syncs_color() -> None:
    current = SettingsSchema(is_dark=True)
    command = SetSettingValueCommand(current, "accent_preset", "crimson")
    updated = command.execute()

    assert updated.accent_preset == "crimson"
    assert updated.accent_color == ACCENT_PRESETS["crimson"][1]  # dark variant

    light = SetSettingValueCommand(
        SettingsSchema(is_dark=False), "accent_preset", "emerald"
    )
    updated_light = light.execute()
    assert updated_light.accent_color == ACCENT_PRESETS["emerald"][0]  # light variant

    # unknown preset does not touch accent_color
    weird = SetSettingValueCommand(current, "accent_preset", "neon")
    updated_weird = weird.execute()
    assert updated_weird.accent_preset == "neon"
    assert updated_weird.accent_color == current.accent_color


def test_set_setting_value_is_dark_syncs_color() -> None:
    current = SettingsSchema(is_dark=True, accent_preset="purple")
    command = SetSettingValueCommand(current, "is_dark", False)
    updated = command.execute()

    assert updated.is_dark is False
    assert updated.accent_color == ACCENT_PRESETS["purple"][0]


def test_set_setting_value_invalid_value_raises() -> None:
    current = SettingsSchema()
    command = SetSettingValueCommand(current, "temperature", 5.0)
    with pytest.raises(ValidationError):
        command.execute()
