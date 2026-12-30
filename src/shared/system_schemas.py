from pydantic import BaseModel, ConfigDict, Field


class _SystemBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AudioStateSchema(_SystemBase):
    volume: int = 50
    muted: bool = False


class WifiNetworkSchema(_SystemBase):
    ssid: str
    signal: int = 0
    active: bool = False
    secure: bool = False
    saved: bool = False


class WifiScanResult(_SystemBase):
    networks: list[WifiNetworkSchema] = Field(default_factory=list)
    signal_strength: int = 0
    active_ssid: str = ""


class WifiStatusSchema(_SystemBase):
    enabled: bool = True
    scan: WifiScanResult = Field(default_factory=WifiScanResult)


class AppEntrySchema(_SystemBase):
    desktop_id: str
    name: str
    icon: str = ""


class AppsSnapshotSchema(_SystemBase):
    profile_name: str = ""
    apps: list[AppEntrySchema] = Field(default_factory=list)
