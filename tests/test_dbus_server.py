import asyncio

import pytest
from dbus_fast.service import ServiceInterface

from dumb_core.api_gatewey import CoreDBusInterface
from shared.ipc_schemas import ApprovalRequestPayload, PromptRequest, PromptResponse


def _get_dbus_method(interface: CoreDBusInterface, name: str):
    for m in ServiceInterface._get_methods(interface):
        if m.name == name:
            return m.fn
    raise AssertionError(f"D-Bus method {name!r} not found")


@pytest.mark.asyncio
async def test_dbus_interface_ping_and_send_prompt() -> None:
    interface = CoreDBusInterface()
    ping = _get_dbus_method(interface, "Ping")
    send_prompt = _get_dbus_method(interface, "SendPrompt")

    assert ping(interface) == "pong"

    request = PromptRequest(
        session_id="sess-1",
        text="Привіт",
        model_name="test-model",
        provider="local",
    )
    raw_response = await send_prompt(interface, request.model_dump_json())
    response = PromptResponse.model_validate_json(raw_response)

    assert response.session_id == "sess-1"
    assert "Привіт" in response.content
    assert response.error is None


@pytest.mark.asyncio
async def test_dbus_interface_invalid_prompt_returns_error() -> None:
    interface = CoreDBusInterface()
    send_prompt = _get_dbus_method(interface, "SendPrompt")

    raw_response = await send_prompt(interface, "{bad json")
    response = PromptResponse.model_validate_json(raw_response)

    assert response.error is not None
    assert "Invalid PromptRequest" in response.error


@pytest.mark.asyncio
async def test_dbus_interface_approval_resolution() -> None:
    interface = CoreDBusInterface()
    resolve_approval = _get_dbus_method(interface, "ResolveApproval")
    payload = ApprovalRequestPayload(action_id="act-1", action_name="run_shell")

    task = asyncio.create_task(interface.request_approval(payload))
    await asyncio.sleep(0)

    assert resolve_approval(interface, "act-1", True) is True
    assert resolve_approval(interface, "unknown", False) is False
    assert await task is True
