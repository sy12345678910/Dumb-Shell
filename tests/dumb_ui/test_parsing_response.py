import json

from dumb_ui.api_client.parsing_response import (
    ResponseFormatterPipeline,
    _clean_dict_literals,
    _clean_raw_dicts,
    _collapse_blank_lines,
    _parse_dict_literal,
    _render_dict,
    default_stages,
)


def test_default_stages_contains_expected_pipeline():
    stages = default_stages()
    assert len(stages) == 3
    # First stage cleans dicts, last strips whitespace.
    assert stages[0]("{'a': 1}") == "a: 1"
    assert stages[-1]("  x  ") == "x"


def test_parse_dict_literal_dict_and_rejections():
    assert _parse_dict_literal("{'a': 1}") == {"a": 1}
    assert _parse_dict_literal('{"a": 2}') == {"a": 2}
    assert _parse_dict_literal("[1, 2]") is None
    assert _parse_dict_literal("not a dict") is None
    assert _parse_dict_literal("{unclosed") is None


def test_render_dict_nested_and_collections():
    rendered = _render_dict({"name": "x", "nested": {"k": 1}, "items": [1, 2]})
    assert rendered == "name: x\nnested:\nk: 1\nitems: [1, 2]"


def test_clean_dict_literals_replaces_dict_and_keeps_text():
    out = _clean_dict_literals("result: {'status': 'ok', 'n': 1} done")
    assert out == "result: status: ok\nn: 1 done"


def test_clean_dict_literals_leaves_non_dict_braces():
    assert _clean_dict_literals("a { b") == "a { b"


def test_clean_raw_dicts_preserves_fenced_code():
    text = "before {'a': 1}\n```json\n{'b': 2}\n```\nafter {'c': 3}"
    out = _clean_raw_dicts(text)
    assert "before a: 1" in out
    assert "{'b': 2}" in out  # fenced block untouched
    assert "after c: 3" in out


def test_clean_raw_dicts_tilde_fence():
    text = "~~~\n{'a': 1}\n~~~"
    assert _clean_raw_dicts(text) == text


def test_collapse_blank_lines():
    assert _collapse_blank_lines("a\n\n\n\nb") == "a\n\nb"
    assert _collapse_blank_lines("a\n\nb") == "a\n\nb"


def test_pipeline_run_applies_stages():
    pipeline = ResponseFormatterPipeline()
    out = pipeline.run("  {'a': 1}\n\n\n\n")
    assert out == "a: 1"


def test_pipeline_run_custom_stages():
    pipeline = ResponseFormatterPipeline(stages=[lambda s: s.upper()])
    assert pipeline.run("abc") == "ABC"


def test_pipeline_empty_stages_returns_input():
    pipeline = ResponseFormatterPipeline(stages=[])
    assert pipeline.run("  x  ") == "  x  "


def test_format_response_plain_content():
    pipeline = ResponseFormatterPipeline()
    assert pipeline.format_response("  hello  ") == "hello"


def test_format_response_falls_back_to_action_summary():
    pipeline = ResponseFormatterPipeline()
    actions = json.dumps(
        [
            {"action_name": "list_files", "result": "3 files"},
            {"action_name": "delete_file", "error": "denied"},
            {"action_name": "ping", "result": {"ok": True}},
            {"action_name": "noop"},
            "not-a-dict",
        ]
    )
    out = pipeline.format_response("", actions)
    assert "list_files: 3 files" in out
    assert "delete_file: помилка — denied" in out
    # The pipeline re-cleans the embedded JSON dict into key: value lines.
    assert "ping: ok: True" in out
    assert "\nnoop" in out or out.endswith("noop")


def test_format_response_prefers_content_over_actions():
    pipeline = ResponseFormatterPipeline()
    actions = json.dumps([{"action_name": "x", "result": "y"}])
    assert pipeline.format_response("answer", actions) == "answer"


def test_format_response_empty_content_and_bad_json():
    pipeline = ResponseFormatterPipeline()
    assert pipeline.format_response("", "not json") == ""
    assert pipeline.format_response("", "") == ""
    assert pipeline.format_response("", '{"not": "a list"}') == ""
