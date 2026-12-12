"""Exceptions with actionable, CLI-friendly messages."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path


class StudioError(Exception):
    """Base class for expected failures.  The CLI prints the message and exits."""

    exit_code = 1

    def __init__(self, message: str, *, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint

    def render(self) -> str:
        if self.hint:
            return f"{self.message}\nHint: {self.hint}"
        return self.message


class ToolNotFoundError(StudioError):
    exit_code = 127

    def __init__(self, tool: str, *, hint: str | None = None) -> None:
        super().__init__(f"required executable not found: {tool}", hint=hint)
        self.tool = tool


class ToolTimeoutError(StudioError):
    exit_code = 124

    def __init__(
        self,
        executable: str,
        timeout: float,
        *,
        log_path: Path | None = None,
    ) -> None:
        hint = f"see log: {log_path}" if log_path else "increase the timeout or inspect the tool"
        super().__init__(f"{executable} timed out after {timeout:g}s", hint=hint)
        self.executable = executable
        self.timeout = timeout
        self.log_path = log_path


class ExternalToolError(StudioError):
    exit_code = 1

    def __init__(
        self,
        executable: str,
        args: Sequence[str],
        returncode: int,
        stderr: str,
        *,
        log_path: Path | None = None,
    ) -> None:
        tail = stderr.strip().splitlines()[-8:]
        detail = "\n".join(tail) if tail else "(no stderr)"
        hint = f"see log: {log_path}" if log_path else None
        super().__init__(
            f"{executable} failed with exit code {returncode}\n{detail}",
            hint=hint,
        )
        self.executable = executable
        self.arguments = list(args)
        self.returncode = returncode
        self.stderr = stderr
        self.log_path = log_path


class BlueprintLoadError(StudioError):
    pass


class MediaError(StudioError):
    pass


class AlignmentError(StudioError):
    pass


class VoicePipelineError(StudioError):
    pass


class PathSafetyError(StudioError):
    pass


class ConfigurationError(StudioError):
    pass
