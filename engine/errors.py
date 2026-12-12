"""
errors.py
---------
EasyScript's two error types plus the code that turns them into friendly
command-line messages with source locations.
"""

from __future__ import annotations


class EasyScriptError(Exception):
    """A problem found while reading or translating a .ez file."""

    def __init__(
        self,
        message: str,
        line: int | None = None,
        column: int | None = None,
        hint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.line = line
        self.column = column
        self.hint = hint
        # A module loader can attach the file that produced this error when it
        # comes from an imported .ez file rather than the main script.
        self.filename: str | None = None
        self.source_lines: list[str] | None = None

    def attach_source(self, filename: str, source_lines: list[str]) -> "EasyScriptError":
        self.filename = filename
        self.source_lines = source_lines
        return self


class EasyScriptRuntimeError(Exception):
    """A friendly error raised by one of the built-in commands."""

    def __init__(self, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint


def _source_line(source_lines: list[str], line: int | None) -> str | None:
    """Return a source line safely (line numbers are one-based)."""

    if line is None or line < 1 or line > len(source_lines):
        return None
    return source_lines[line - 1].expandtabs(4)


def format_compile_error(
    error: EasyScriptError,
    source_lines: list[str],
    filename: str,
) -> str:
    """Format a translation-time error with a source excerpt and caret."""

    if error.line is None:
        message = f"EasyScript error in {filename}:\n  {error.message}"
        if error.hint:
            message += f"\n  hint: {error.hint}"
        return message

    location = f"line {error.line}"
    if error.column is not None:
        location += f", column {error.column}"

    output = [f"EasyScript error in {filename}, {location}:"]
    text = _source_line(source_lines, error.line)

    if text is not None:
        gutter = len(str(error.line))
        output.append(f"{error.line:>{gutter}} | {text}")
        column = error.column or 1
        column = max(1, min(column, len(text) + 1))
        output.append(f"{' ' * gutter} | {' ' * (column - 1)}^")

    output.append(f"  {error.message}")
    if error.hint:
        output.append(f"  hint: {error.hint}")
    return "\n".join(output)


def format_runtime_error(
    message: str,
    source_lines: list[str],
    filename: str,
    line: int | None,
    hint: str | None = None,
) -> str:
    """Format an error that happened while the translated program was running."""

    if line is None:
        output = [f"EasyScript runtime error in {filename}:", f"  {message}"]
    else:
        output = [f"EasyScript runtime error in {filename}, line {line}:"]
        text = _source_line(source_lines, line)
        if text is not None:
            gutter = len(str(line))
            output.append(f"{line:>{gutter}} | {text}")
        output.append(f"  {message}")

    if hint:
        output.append(f"  hint: {hint}")
    return "\n".join(output)
