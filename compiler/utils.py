"""Shared diagnostics, path resolution, and generated-program execution helpers."""

import os
from dataclasses import dataclass
from pathlib import Path
import subprocess
import sys


@dataclass(frozen=True)
class Diagnostic:
    """A compiler message with a phase and optional source line."""

    stage: str
    message: str
    line: int | None = None
    column: int | None = None
    suggestion: str | None = None
    severity: str = "error"

    def __str__(self) -> str:
        location = ""
        if self.line is not None:
            location = f" (Line {self.line}"
            if self.column is not None:
                location += f", Column {self.column}"
            location += ")"
        message = f"{self.stage.title()} Error{location}: {self.message}"
        if self.suggestion:
            message += f" Suggestion: {self.suggestion}"
        return message


class SemanticError(Exception):
    """Raised when semantic analysis finds one or more invalid operations."""

    def __init__(self, diagnostics: list[Diagnostic]):
        self.diagnostics = diagnostics
        super().__init__("\n".join(str(item) for item in diagnostics))


@dataclass(frozen=True)
class ExecutionResult:
    """Captured result of running the generated Python program."""

    return_code: int
    stdout: str
    stderr: str


def resolve_input_path(project_root: Path, filename: str) -> Path:
    """Resolve LOAD paths relative to the project or its input directory."""
    path = Path(filename).expanduser()
    if path.is_absolute():
        return path.resolve()
    candidates = (project_root / path, project_root / "input" / path)
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    return candidates[-1].resolve()


def resolve_output_path(project_root: Path, filename: str) -> Path:
    """Place relative SAVE paths under output unless already there."""
    path = Path(filename).expanduser()
    if path.is_absolute():
        return path.resolve()
    if path.parts and path.parts[0].lower() == "output":
        return (project_root / path).resolve()
    return (project_root / "output" / path).resolve()


def execute_generated(path: Path, project_root: Path) -> ExecutionResult:
    """Run generated Python in a child process and capture its console output."""
    environment = os.environ.copy()
    environment["MPLBACKEND"] = "Agg"
    process = subprocess.run(
        [sys.executable, str(path)],
        cwd=project_root,
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )
    return ExecutionResult(process.returncode, process.stdout, process.stderr)
