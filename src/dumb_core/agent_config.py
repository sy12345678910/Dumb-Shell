import logging
from dataclasses import dataclass

from dumb_db.client import DumbDbClient
from shared.settings_schemas import SettingsSchema

logger = logging.getLogger(__name__)

DEFAULT_PROVIDER = "ollama"


@dataclass(frozen=True)
class AgentRuntimeConfig:
    """Runtime configuration the engine needs for a single run."""

    model_name: str
    provider: str
    temperature: float
    history_limit: int
    max_undo_entries: int = 20
    api_provider: str = "google-gla"
    api_key: str = ""
    tool_search_limit: int = 5
    reply_timeout_seconds: int = 120


class AgentConfigStore:
    """Loads agent runtime config from the ('ui', 'settings') snapshot via dumb-db.

    `SettingsSchema` (written by the UI settings service) is the single source
    of truth for `default_model`, `temperature` and `history_limit`.
    Falls back to the last successfully loaded config (or schema defaults)
    when dumb-db is unreachable, so the engine never blocks on storage errors.
    """

    def __init__(self, client: DumbDbClient | None = None) -> None:
        self._client = client or DumbDbClient()
        defaults = SettingsSchema()
        self._cached = AgentRuntimeConfig(
            model_name=defaults.default_model,
            provider=DEFAULT_PROVIDER,
            temperature=defaults.temperature,
            history_limit=defaults.history_limit,
            max_undo_entries=defaults.max_undo_entries,
            api_provider=defaults.api_provider,
            api_key=defaults.api_key,
            tool_search_limit=defaults.tool_search_limit,
            reply_timeout_seconds=defaults.dbus_timeout_seconds,
        )

    async def load(self) -> AgentRuntimeConfig:
        try:
            settings = await self._client.load_settings()
        except Exception:
            logger.exception("Failed to load settings for agent config; using cached")
            return self._cached
        self._cached = AgentRuntimeConfig(
            model_name=settings.default_model,
            provider=DEFAULT_PROVIDER,
            temperature=settings.temperature,
            history_limit=settings.history_limit,
            max_undo_entries=settings.max_undo_entries,
            api_provider=settings.api_provider,
            api_key=settings.api_key,
            tool_search_limit=settings.tool_search_limit,
            reply_timeout_seconds=settings.dbus_timeout_seconds,
        )
        return self._cached

    async def close(self) -> None:
        await self._client.close()
