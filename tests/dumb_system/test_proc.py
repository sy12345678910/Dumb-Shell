"""Tests for dumb_system.hardware._proc.run (real subprocesses, no hardware)."""

import sys

import pytest

from dumb_system.hardware import _proc


@pytest.mark.asyncio
async def test_run_passes_input_data_on_stdin() -> None:
    code, out, _err = await _proc.run(
        sys.executable,
        "-c",
        "import sys; sys.stdout.write(sys.stdin.read())",
        input_data=b"secret\n",
    )
    assert code == 0
    assert out == "secret\n"


@pytest.mark.asyncio
async def test_run_reports_nonzero_exit_code() -> None:
    code, _out, err = await _proc.run(
        sys.executable,
        "-c",
        "import sys; sys.stderr.write('boom'); sys.exit(3)",
    )
    assert code == 3
    assert err == "boom"
