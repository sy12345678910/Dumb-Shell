import importlib.util
import inspect
import logging
import os
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import NamedTuple

from pydantic_ai import Agent, ModelSettings, RunContext
from pydantic_ai.capabilities import ToolSearch
from pydantic_ai.models import Model

from dumb_core.long_term_memory import LongTermMemory
from dumb_core.model_probe import ModelProbe
from dumb_core.providers import build_model, list_all_models
from dumb_core.undo_tracker import UndoTracker
from shared.dynamic_types import JsonObject

logger = logging.getLogger(__name__)

SECRET_ARG_MARKERS = ("password", "secret", "token", "api_key")

# Tools the model may call without searching first; all others are found via search.
_ALWAYS_VISIBLE_TOOLS = frozenset(
    {
        "remember_fact",
        "recall_memories",
        "forget_memory",
        "run_shell_command",
        "get_disk_usage",
        "list_files",
        "get_cpu_usage",
        "get_memory_usage",
        "list_processes",
    }
)
# Pydantic AI default is 1: one wrong tool call from a small model ends the run.
_TOOL_RETRIES = 3


class ApprovalResult(NamedTuple):
    """Outcome of a user approval request, optionally carrying user input."""

    approved: bool
    user_input: str = ""
    timed_out: bool = False

    def __bool__(self) -> bool:
        return self.approved


ApprovalOutcome = ApprovalResult | bool | Awaitable[ApprovalResult | bool]
EngineCallback = Callable[[str, JsonObject, str], ApprovalOutcome]
ProgressReporter = Callable[[str, str], Awaitable[None] | None]


def mask_secret_args(args: JsonObject) -> JsonObject:
    """Replace values of secret-looking args so they never reach logs or storage."""
    return {
        key: ("[hidden]" if any(m in key.lower() for m in SECRET_ARG_MARKERS) else value)
        for key, value in args.items()
    }


def load_tools_from_dir(plugins_dir: Path) -> list[Callable[..., object]]:
    """Import every `*.py` module in `plugins_dir` and collect marked tools."""
    tools: list[Callable[..., object]] = []
    if not plugins_dir.is_dir():
        return tools

    for file_path in sorted(plugins_dir.glob("*.py")):
        if file_path.name.startswith("_"):
            continue
        spec = importlib.util.spec_from_file_location(
            f"dumb_core_plugin_{file_path.stem}", file_path
        )
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        tools.extend(
            attr
            for attr in vars(module).values()
            if callable(attr) and getattr(attr, "_is_system_tool", False)
        )
    return tools


class EngineDeps:
    """Per-run dependencies injected into agent tools via `RunContext.deps`."""

    def __init__(
        self,
        session_id: str,
        approval_callback: EngineCallback | None = None,
        progress: ProgressReporter | None = None,
        memory: LongTermMemory | None = None,
        undo: UndoTracker | None = None,
    ) -> None:
        self.session_id = session_id
        self.memory = memory
        self.undo = undo
        self._approval_callback = approval_callback
        self._progress = progress

    async def request_approval(self, action_name: str, args: JsonObject) -> ApprovalResult:
        if self._approval_callback is None:
            return ApprovalResult(approved=False)
        result = self._approval_callback(action_name, args, self.session_id)
        if inspect.isawaitable(result):
            result = await result
        if isinstance(result, ApprovalResult):
            return result
        return ApprovalResult(approved=bool(result))

    async def report(self, stage: str, message: str) -> None:
        if self._progress is None:
            return
        result = self._progress(stage, message)
        if inspect.isawaitable(result):
            await result


_AGENT_INSTRUCTIONS = (
    "You are the assistant of a lightweight Linux desktop shell. "
    "Use the provided tools to inspect the system and perform actions. "
    "Some actions require user approval before execution. "
    "Tools are hidden until found: search for them with short English keywords. "
    "Answer concisely in the user's language."
)


async def _memory_instructions(ctx: RunContext[EngineDeps]) -> str | None:
    """Dynamic instruction injecting long-term memory into every run."""
    if ctx.deps.memory is None:
        return None
    return await ctx.deps.memory.render_instructions()


class AgentFactory:
    """Builds and owns the Pydantic AI agent: tools, model and settings."""

    def __init__(
        self,
        model_name: str,
        provider: str,
        temperature: float = 0.7,
        tool_search_limit: int = 5,
    ) -> None:
        self._model_name = model_name
        self._provider = provider
        self._temperature = temperature
        self._tool_search_limit = tool_search_limit
        self._probe = ModelProbe()
        self._api_key = ""
        self._base_url = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
        self._tools: list[Callable[..., object]] = []
        self._agent: Agent[EngineDeps] | None = None

    @property
    def agent(self) -> Agent[EngineDeps] | None:
        return self._agent

    def add_tools(self, tools: list[Callable[..., object]]) -> None:
        known = {tool.__name__ for tool in self._tools}
        for tool in tools:
            if tool.__name__ in known:
                continue
            known.add(tool.__name__)
            self._tools.append(tool)
        if self._agent is not None:
            self._agent = self._build_agent()

    def set_tool_search_limit(self, limit: int) -> None:
        """Cap how many tools one tool search reveals to the model."""
        if limit == self._tool_search_limit:
            return
        self._tool_search_limit = limit
        if self._agent is not None:
            self._agent = self._build_agent()

    def ensure_agent(
        self,
        model_name: str | None = None,
        provider: str | None = None,
        temperature: float | None = None,
        api_key: str | None = None,
    ) -> Agent[EngineDeps]:
        model = model_name or self._model_name
        prov = provider or self._provider
        temp = self._temperature if temperature is None else temperature
        key = self._api_key if api_key is None else api_key
        if (
            self._agent is not None
            and model == self._model_name
            and prov == self._provider
            and temp == self._temperature
            and key == self._api_key
        ):
            return self._agent

        previous = (self._model_name, self._provider, self._temperature, self._api_key)
        self._model_name = model
        self._provider = prov
        self._temperature = temp
        self._api_key = key
        try:
            self._agent = self._build_agent()
        except Exception:
            # Keep the working agent and its settings, so a failed switch is not followed
            # by a run on the old model.
            self._model_name, self._provider, self._temperature, self._api_key = previous
            raise
        return self._agent

    async def list_models(self, api_provider: str = "", api_key: str = "") -> list[str]:
        """Return local Ollama models plus live models for the configured API key."""
        return await list_all_models(self._base_url, api_provider, api_key, self._probe)

    def _resolve_model(self) -> Model | str:
        return build_model(self._provider, self._model_name, self._api_key, self._base_url)

    def _deferred_tool_names(self) -> list[str]:
        return [tool.__name__ for tool in self._tools if tool.__name__ not in _ALWAYS_VISIBLE_TOOLS]

    def _build_agent(self) -> Agent[EngineDeps]:
        return Agent(
            self._resolve_model(),
            name="dumb-core",
            instructions=[_AGENT_INSTRUCTIONS, _memory_instructions],
            deps_type=EngineDeps,
            tools=self._tools,
            retries=_TOOL_RETRIES,
            # "keywords" searches locally, so `max_results` applies to every provider.
            capabilities=[
                ToolSearch(
                    strategy="keywords",
                    tools=self._deferred_tool_names(),
                    max_results=self._tool_search_limit,
                )
            ],
            model_settings=ModelSettings(temperature=self._temperature, thinking=False),
        )
