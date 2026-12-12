#!/usr/bin/env python3
"""
easyscript.py
-------------
The EasyScript command-line runner.

Usage:
    ez test.ez
    ez test.ez --show-python
    ez test.ez --seed 7
    ez build test.ez --onedir

The .ez source is translated to Python (see transpiler.py), then executed in a
carefully prepared namespace.  Imports are loaded by modules.py and executed in
dependency order.  Only EasyScript names and the standard library are visible
to the program; Python's usual built-ins are hidden.
"""

from __future__ import annotations

import argparse
import sys
import traceback
from dataclasses import dataclass
from pathlib import Path
from types import CodeType

from errors import (
    EasyScriptError,
    EasyScriptRuntimeError,
    format_compile_error,
    format_runtime_error,
)
from language_spec import VERSION
from modules import LoadedModule, ModuleLoader
from standard_library import create_environment

_NAME_ERROR_HINTS = {
    "print": "Use 'say ...' to write output.",
    "input": "Use 'ask \"prompt\"' to read input.",
    "len": "Use 'length(value)' for text or a list.",
    "str": "Use 'text(value)' to turn a value into text.",
    "int": "Use 'number(value)' when you need to turn text into a number.",
    "float": "Use 'number(value)' when you need to turn text into a number.",
    "sleep": "Use 'wait(seconds)' to pause.",
    "True": "EasyScript's true value is lowercase: true.",
    "False": "EasyScript's false value is lowercase: false.",
    "None": "Use 'nothing' for an empty value.",
    "null": "Use 'nothing' for an empty value.",
}


@dataclass
class PreparedModule:
    """A loaded module compiled under its own generated-code filename."""

    module: LoadedModule
    py_filename: str
    compiled: CodeType


def _runtime_location(
    error: BaseException,
    modules_by_filename: dict[str, LoadedModule],
) -> tuple[LoadedModule, int | None] | None:
    """Find the deepest EasyScript module/source line active at an error."""

    found: tuple[LoadedModule, int | None] | None = None
    current = error.__traceback__
    while current is not None:
        module = modules_by_filename.get(current.tb_frame.f_code.co_filename)
        if module is not None:
            generated_line = current.tb_lineno
            source_line: int | None = None
            if 1 <= generated_line <= len(module.result.line_map):
                source_line = module.result.line_map[generated_line - 1]
            found = (module, source_line)
        current = current.tb_next
    return found


def _friendly_runtime_message(error: BaseException) -> tuple[str, str | None]:
    """Translate Python/runtime errors into friendly EasyScript language."""

    if isinstance(error, EasyScriptRuntimeError):
        return error.message, error.hint

    if isinstance(error, EOFError):
        return (
            "Input ended before an answer was given.",
            "This script asked for input, but there was nothing left to read.",
        )

    if isinstance(error, UnboundLocalError):
        name = getattr(error, "name", None) or "a variable"
        return (
            f"'{name}' was used before it had a value in this function.",
            "Set a variable before reading it; a function's variables are local to that function.",
        )

    if isinstance(error, NameError):
        name = getattr(error, "name", None)
        if name:
            hint = _NAME_ERROR_HINTS.get(
                name,
                "Check the spelling, or set the name before this line runs. Functions must be defined before they are called.",
            )
            return f"'{name}' isn't set yet.", hint
        return "A name is being used before it was set.", None

    if isinstance(error, ZeroDivisionError):
        return (
            "You can't divide by zero.",
            "Check the divisor before using / or %.",
        )

    if isinstance(error, IndexError):
        return (
            "That list index is out of bounds.",
            "Indexes start at 0. Use 0 through length(list) - 1, or -1 for the last item.",
        )

    if isinstance(error, RecursionError):
        return (
            "A function called itself too many times.",
            "Make sure a recursive function has a condition that eventually stops it.",
        )

    if isinstance(error, TypeError):
        text = str(error)
        if "unsupported operand type" in text or "not supported between instances" in text:
            message = "Those two values can't be used together with that operator."
            hint = "Check the types. text(value) and number(value) can convert values."
        elif "not subscriptable" in text:
            message = "That value can't be indexed with [ ]."
            hint = "Only lists and text can be indexed."
        elif "not iterable" in text:
            message = "That value can't be used in a 'for each' loop."
            hint = "Use a list, text, or range(...) after 'in'."
        elif "positional argument" in text and "takes" in text:
            message = "A function or built-in was given the wrong number of arguments."
            hint = "Check its signature in SYNTAX.md or the function definition."
        elif "missing" in text and "required positional argument" in text:
            message = "A function or built-in is missing an argument."
            hint = "Check its signature in SYNTAX.md or the function definition."
        else:
            message = text
            hint = "Check that the values have the right types for this operation."
        return message, hint

    if isinstance(error, ValueError):
        return str(error), "A built-in received a value it couldn't use."

    return str(error) or type(error).__name__, None


def _read_source(path: Path, display_path: str) -> str | None:
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        print(
            f"EasyScript couldn't find '{display_path}'.\n"
            "  Check the path, then try again.",
            file=sys.stderr,
        )
    except IsADirectoryError:
        print(
            f"'{display_path}' is a folder, not an EasyScript file.",
            file=sys.stderr,
        )
    except UnicodeDecodeError:
        print(
            f"'{display_path}' isn't valid UTF-8 text.\n"
            "  Save the file with UTF-8 encoding and try again.",
            file=sys.stderr,
        )
    except OSError as error:
        print(
            f"EasyScript couldn't read '{display_path}': {error}",
            file=sys.stderr,
        )
    return None


def _show_python(modules: list[LoadedModule], main_display: str) -> None:
    print(f"# Generated Python for EasyScript {VERSION}")
    print("# Imported modules run before the files that import them.")
    print(
        "# The ez_* names used below are supplied by the EasyScript runtime, not defined here.\n"
    )
    for module in modules:
        tag = "main" if module.display_path == main_display else "imported"
        print(f"# ===== {module.display_path} ({tag}) =====")
        print(module.result.python_code, end="")
        print()


def _prepare_modules(
    modules: list[LoadedModule],
    debug: bool,
) -> list[PreparedModule] | None:
    prepared: list[PreparedModule] = []
    for index, module in enumerate(modules):
        py_filename = f"<EasyScript:{index}:{module.display_path}>"
        try:
            compiled = compile(module.result.python_code, py_filename, "exec")
        except SyntaxError as error:
            print(
                "EasyScript engine error: the generated Python for "
                f"'{module.display_path}' was not valid.\n  {error}",
                file=sys.stderr,
            )
            if debug:
                traceback.print_exc()
            return None
        prepared.append(
            PreparedModule(
                module=module,
                py_filename=py_filename,
                compiled=compiled,
            )
        )
    return prepared


def _run_modules(
    modules: list[LoadedModule],
    seed: int | None,
    debug: bool,
) -> int:
    prepared = _prepare_modules(modules, debug)
    if prepared is None:
        return 1

    try:
        environment = create_environment(seed=seed)
    except Exception as error:  # pragma: no cover - only if the engine is broken
        print(f"EasyScript engine error while building the library: {error}", file=sys.stderr)
        if debug:
            traceback.print_exc()
        return 1

    # Keep the language self-contained: user programs cannot reach Python's
    # built-in functions unless EasyScript deliberately exposes them.
    environment["__builtins__"] = {}
    environment["__name__"] = "__easyscript__"

    modules_by_filename = {
        prepared_module.py_filename: prepared_module.module
        for prepared_module in prepared
    }

    try:
        for prepared_module in prepared:
            exec(prepared_module.compiled, environment)
    except SystemExit as error:
        code = error.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        print(code, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nStopped.", file=sys.stderr)
        return 130
    except BaseException as error:
        try:
            sys.stdout.flush()
        except Exception:
            pass

        location = _runtime_location(error, modules_by_filename)
        if location is not None:
            module, line = location
        else:
            module, line = prepared[-1].module, None

        message, hint = _friendly_runtime_message(error)
        print(
            format_runtime_error(
                message,
                module.result.source_lines,
                module.display_path,
                line,
                hint,
            ),
            file=sys.stderr,
        )
        if debug:
            traceback.print_exc()
        return 1

    return 0



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="easyscript.py",
        description="Translate and run an EasyScript (.ez) program.",
    )
    parser.add_argument("script", nargs="?", help="path to a .ez file")
    parser.add_argument(
        "--show-python",
        action="store_true",
        help="show the generated Python instead of running it",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="seed the random commands so a game behaves the same each run",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="show Python tracebacks when something goes wrong (engine debugging)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"EasyScript {VERSION}",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    raw_arguments = list(sys.argv[1:] if argv is None else argv)
    if raw_arguments and raw_arguments[0] in ("build", "compile"):
        from build import main as build_main

        return build_main(raw_arguments[1:])

    parser = build_parser()
    arguments = parser.parse_args(raw_arguments)

    if not arguments.script:
        parser.print_help()
        return 2

    display_path = arguments.script
    path = Path(display_path)

    if path.suffix.lower() != ".ez":
        print(
            f"EasyScript files use the .ez extension, but '{display_path}' does not.",
            file=sys.stderr,
        )
        return 1

    source = _read_source(path, display_path)
    if source is None:
        return 1

    try:
        modules = ModuleLoader().load_program(path, source, display_path)
    except EasyScriptError as error:
        filename = error.filename or display_path
        source_lines = error.source_lines or source.splitlines()
        print(
            format_compile_error(error, source_lines, filename),
            file=sys.stderr,
        )
        if arguments.debug:
            traceback.print_exc()
        return 1

    if arguments.show_python:
        _show_python(modules, display_path)
        return 0

    return _run_modules(
        modules,
        arguments.seed,
        arguments.debug,
    )


if __name__ == "__main__":
    raise SystemExit(main())

