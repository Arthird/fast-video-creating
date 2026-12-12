"""Safe subprocess execution.

Every external tool invocation uses an argument list, never a shell.  Output is
captured, failures are logged, and missing executables and timeouts have
distinct error types.
"""

from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from studio.errors import ExternalToolError, ToolNotFoundError, ToolTimeoutError
from studio.paths import ensure_dir

DEFAULT_TIMEOUT = float(os.environ.get("STUDIO_TIMEOUT", "600"))


@dataclass(frozen=True)
class ProcessResult:
    args: list[str]
    returncode: int
    stdout: str
    stderr: str
    log_path: Path | None
    elapsed: float

    @property
    def command(self) -> str:
        return shlex.join(self.args)


def which(tool: str) -> str | None:
    """Resolve a tool name (or absolute path) without invoking a shell."""

    if "/" in tool:
        path = Path(tool)
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
        return None
    return shutil.which(tool)


def require_tool(tool: str, *, hint: str | None = None) -> str:
    resolved = which(tool)
    if resolved is None:
        raise ToolNotFoundError(tool, hint=hint)
    return resolved


def _write_log(
    log_path: Path,
    args: Sequence[str],
    cwd: Path | None,
    returncode: int | str,
    stdout: str,
    stderr: str,
    elapsed: float,
) -> None:
    ensure_dir(log_path.parent)
    lines = [
        f"command: {shlex.join(args)}",
        f"cwd: {cwd or Path.cwd()}",
        f"exit: {returncode}",
        f"elapsed: {elapsed:.3f}s",
        "",
        "--- stdout ---",
        stdout,
        "",
        "--- stderr ---",
        stderr,
        "",
    ]
    log_path.write_text("\n".join(lines), encoding="utf-8")


def run_process(
    args: Sequence[str],
    *,
    cwd: Path | None = None,
    timeout: float | None = None,
    env: Mapping[str, str] | None = None,
    log_path: Path | None = None,
    check: bool = True,
    input_text: str | None = None,
    tool_hint: str | None = None,
) -> ProcessResult:
    """Run an external program with an argument list and no shell."""

    if not args:
        raise ValueError("args must not be empty")
    argv = [str(arg) for arg in args]
    if any("\x00" in arg for arg in argv):
        raise ValueError("arguments must not contain NUL bytes")

    executable = require_tool(argv[0], hint=tool_hint)
    argv[0] = executable
    effective_timeout = DEFAULT_TIMEOUT if timeout is None else timeout
    if effective_timeout <= 0:
        raise ValueError("timeout must be positive")

    run_env = os.environ.copy()
    if env:
        run_env.update({str(key): str(value) for key, value in env.items()})

    started = time.monotonic()
    try:
        completed = subprocess.run(
            argv,
            cwd=str(cwd) if cwd is not None else None,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=effective_timeout,
            env=run_env,
            check=False,
        )
        elapsed = time.monotonic() - started
    except subprocess.TimeoutExpired as exc:
        elapsed = time.monotonic() - started
        stdout = _as_text(exc.stdout)
        stderr = _as_text(exc.stderr)
        if log_path is not None:
            _write_log(log_path, argv, cwd, "timeout", stdout, stderr, elapsed)
        raise ToolTimeoutError(executable, effective_timeout, log_path=log_path) from exc
    except OSError as exc:
        elapsed = time.monotonic() - started
        if log_path is not None:
            _write_log(log_path, argv, cwd, f"oserror: {exc}", "", str(exc), elapsed)
        raise ExternalToolError(
            executable,
            argv,
            127,
            str(exc),
            log_path=log_path,
        ) from exc

    result = ProcessResult(
        args=argv,
        returncode=completed.returncode,
        stdout=completed.stdout or "",
        stderr=completed.stderr or "",
        log_path=log_path,
        elapsed=elapsed,
    )
    if log_path is not None:
        _write_log(
            log_path,
            argv,
            cwd,
            result.returncode,
            result.stdout,
            result.stderr,
            result.elapsed,
        )
    if check and result.returncode != 0:
        raise ExternalToolError(
            executable,
            argv,
            result.returncode,
            result.stderr,
            log_path=log_path,
        )
    return result


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value
