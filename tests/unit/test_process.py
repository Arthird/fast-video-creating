from __future__ import annotations

import sys
from pathlib import Path

import pytest

from studio.errors import ExternalToolError, ToolNotFoundError, ToolTimeoutError
from studio.process import run_process, which


def _script(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "fake_tool.py"
    path.write_text(f"#!{sys.executable}\n{body}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_successful_process(tmp_path: Path) -> None:
    script = _script(tmp_path, "import sys; print('hello'); print('err', file=sys.stderr)")
    log = tmp_path / "logs" / "run.log"
    result = run_process([str(script)], log_path=log)
    assert result.returncode == 0
    assert "hello" in result.stdout
    assert "err" in result.stderr
    assert log.is_file()
    assert "exit: 0" in log.read_text()


def test_failure_raises_with_stderr_and_log(tmp_path: Path) -> None:
    script = _script(tmp_path, "import sys; print('bad', file=sys.stderr); sys.exit(3)")
    log = tmp_path / "failure.log"
    with pytest.raises(ExternalToolError) as exc_info:
        run_process([str(script)], log_path=log)
    error = exc_info.value
    assert error.returncode == 3
    assert "bad" in error.stderr
    assert log.is_file()
    assert "exit: 3" in log.read_text()


def test_failure_can_be_returned_without_check(tmp_path: Path) -> None:
    script = _script(tmp_path, "import sys; sys.exit(5)")
    result = run_process([str(script)], check=False)
    assert result.returncode == 5


def test_missing_executable() -> None:
    with pytest.raises(ToolNotFoundError):
        run_process(["definitely-not-a-real-tool-12345"])


def test_timeout_is_distinct(tmp_path: Path) -> None:
    script = _script(tmp_path, "import time; time.sleep(2)")
    log = tmp_path / "timeout.log"
    with pytest.raises(ToolTimeoutError):
        run_process([str(script)], timeout=0.1, log_path=log)
    assert log.is_file()
    assert "timeout" in log.read_text()


def test_stdin_input(tmp_path: Path) -> None:
    script = _script(
        tmp_path,
        "import sys; data = sys.stdin.read(); print(data.upper())",
    )
    result = run_process([str(script)], input_text="hello")
    assert result.stdout.strip() == "HELLO"


def test_which_accepts_absolute_path(tmp_path: Path) -> None:
    script = _script(tmp_path, "print('ok')")
    assert which(str(script)) == str(script)
    assert which(str(tmp_path / "missing")) is None


def test_empty_args_rejected() -> None:
    with pytest.raises(ValueError):
        run_process([])


def test_nul_byte_rejected() -> None:
    with pytest.raises(ValueError):
        run_process(["echo", "bad\x00arg"])
