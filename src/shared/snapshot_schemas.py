from pydantic import BaseModel

from shared.settings_schemas import SettingsSchema

SNAPSHOT_SCHEMAS: dict[tuple[str, str], type[BaseModel]] = {
    ("ui", "settings"): SettingsSchema,
}
