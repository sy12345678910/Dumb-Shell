from typing import Literal
from pydantic import BaseModel, Field

ZoneName = Literal["left", "center", "right", "hidden"]

class TopBarLayoutSchema(BaseModel):
    left: list[str] = Field(default_factory=lambda: ["workspaces", "active_window"])
    center: list[str] = Field(default_factory=lambda: ["clock"])
    right: list[str] = Field(default_factory=lambda: ["audio", "wifi", "battery", "ai_launcher"])
    hidden: list[str] = Field(default_factory=list)

    def move_item(self, item_id: str, target_zone: ZoneName, index: int | None = None) -> None:
        """Видаляє елемент зі старої зони і вставляє в потрібну позицію нової."""
        for zone in ("left", "center", "right", "hidden"):
            items: list[str] = getattr(self, zone)
            if item_id in items:
                items.remove(item_id)

        target_list: list[str] = getattr(self, target_zone)
        if index is None or index >= len(target_list):
            target_list.append(item_id)
        else:
            target_list.insert(max(0, index), item_id)
