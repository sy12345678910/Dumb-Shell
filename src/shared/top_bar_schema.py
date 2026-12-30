from typing import Literal

from pydantic import BaseModel, Field

ZoneName = Literal["left", "center", "right", "hidden"]

VALID_TOP_BAR_ITEMS = frozenset(
    {
        "workspaces",
        "active_window",
        "clock",
        "audio",
        "wifi",
        "brightness",
        "terminal",
        "apps",
        "theme",
        "settings",
        "power",
    }
)


class TopBarLayoutSchema(BaseModel):
    left: list[str] = Field(default_factory=lambda: ["workspaces", "active_window"])
    center: list[str] = Field(default_factory=lambda: ["clock"])
    right: list[str] = Field(
        default_factory=lambda: [
            "audio",
            "wifi",
            "brightness",
            "terminal",
            "apps",
            "theme",
            "settings",
            "power",
        ]
    )
    hidden: list[str] = Field(default_factory=list)

    def move_item(self, item_id: str, target_zone: ZoneName, index: int | None = None) -> None:
        """Delete items from old position and move it to new one."""
        if item_id not in VALID_TOP_BAR_ITEMS:
            raise ValueError(f"Unknown TopBar item: {item_id!r}")

        for zone in ("left", "center", "right", "hidden"):
            items: list[str] = getattr(self, zone)
            setattr(self, zone, [item for item in items if item != item_id])

        target_list: list[str] = getattr(self, target_zone)
        if index is None or index >= len(target_list):
            target_list.append(item_id)
        else:
            target_list.insert(max(0, index), item_id)
