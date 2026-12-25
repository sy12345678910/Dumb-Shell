from shared.ipc_schemas import ProgressPayload


class ActivityPresenter:
    """Presents raw progress payloads as human-readable activity lines."""

    def present(self, payload: ProgressPayload) -> str:
        stage = payload.stage.lower().rsplit(".", maxsplit=1)[-1]
        message = payload.message
        if stage == "started":
            return message or "Agent is processing task"
        if stage == "completed":
            return message or "Agent finished"
        if stage in {"failed", "error"}:
            return f"Error: {message}" if message else "Error"
        return message or "Agent is executing action"
