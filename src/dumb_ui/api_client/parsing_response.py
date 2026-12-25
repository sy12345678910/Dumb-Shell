import ast
import json
import re
from collections.abc import Callable, Iterable

_TextStage = Callable[[str], str]

_BLANK_LINES_RE = re.compile(r"\n{3,}")


def _parse_dict_literal(candidate: str) -> dict | None:
    try:
        value = ast.literal_eval(candidate)
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        try:
            value = json.loads(candidate)
        except json.JSONDecodeError:
            return None
    return value if isinstance(value, dict) else None


def _render_dict(data: dict) -> str:
    lines: list[str] = []
    for key, value in data.items():
        if isinstance(value, dict):
            lines.append(f"{key}:")
            lines.append(_render_dict(value))
        elif isinstance(value, (list, tuple)):
            lines.append(f"{key}: {json.dumps(value, ensure_ascii=False)}")
        else:
            lines.append(f"{key}: {value}")
    return "\n".join(lines)


_FENCE_PREFIXES = ("```", "~~~")


def _clean_dict_literals(text: str) -> str:
    out: list[str] = []
    pos = 0
    while True:
        start = text.find("{", pos)
        if start == -1:
            out.append(text[pos:])
            break
        depth = 0
        end = -1
        for index in range(start, len(text)):
            char = text[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = index
                    break
        if end == -1:
            out.append(text[pos:])
            break
        candidate = text[start : end + 1]
        parsed = _parse_dict_literal(candidate)
        out.append(text[pos:start])
        out.append(_render_dict(parsed) if parsed is not None else candidate)
        pos = end + 1
    return "".join(out)


def _clean_raw_dicts(text: str) -> str:
    """Replace raw dict literals (``{'key': value}`` / ``{"key": "value"}``)
    echoed by the model with readable ``key: value`` lines.

    Fenced code blocks (``` / ~~~) are left untouched so legitimate
    JSON/dict examples in answers are not mangled.
    """
    parts: list[str] = []
    buffer: list[str] = []
    in_fence = False

    def flush() -> None:
        if buffer:
            segment = "".join(buffer)
            parts.append(segment if in_fence else _clean_dict_literals(segment))
            buffer.clear()

    for line in text.splitlines(keepends=True):
        if line.lstrip().startswith(_FENCE_PREFIXES):
            flush()
            in_fence = not in_fence
            parts.append(line)
            continue
        buffer.append(line)
    flush()
    return "".join(parts)


def _collapse_blank_lines(text: str) -> str:
    return _BLANK_LINES_RE.sub("\n\n", text)


def _strip_text(text: str) -> str:
    return text.strip()


def default_stages() -> list[_TextStage]:
    return [_clean_raw_dicts, _collapse_blank_lines, _strip_text]

class ResponseFormatterPipeline:
    """Pipeline that turns raw model output into clean display text."""

    def __init__(self, stages: Iterable[_TextStage] | None = None) -> None:
        self._stages = list(stages) if stages is not None else default_stages()

    def run(self, text: str) -> str:
        for stage in self._stages:
            text = stage(text)
        return text

    def format_response(self, content: str, action_json: str = "") -> str:
        base = content.strip()
        if not base:
            base = self._summarize_actions(action_json)
        return self.run(base)

    @staticmethod
    def _summarize_actions(action_json: str) -> str:
        try:
            actions = json.loads(action_json)
        except (json.JSONDecodeError, TypeError):
            return ""
        if not isinstance(actions, list):
            return ""

        lines: list[str] = []
        for action in actions:
            if not isinstance(action, dict):
                continue
            name = str(action.get("action_name") or "action")
            error = action.get("error")
            result = action.get("result")
            if error:
                lines.append(f"{name}: помилка — {error}")
            elif isinstance(result, str) and result.strip():
                lines.append(f"{name}: {result.strip()}")
            elif result is not None:
                lines.append(f"{name}: {json.dumps(result, ensure_ascii=False)}")
            else:
                lines.append(name)
        return "\n".join(lines)

