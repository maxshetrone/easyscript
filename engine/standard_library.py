"""
standard_library.py
-------------------
The Python implementation behind EasyScript's built-in commands.

Every public function here becomes a command that an .ez script can call.
A few private helpers are also exported to the generated Python (they all start
with ``ez_``); those are the bridge between the transpiler and the runtime,
not part of the user-facing standard library.
"""

from __future__ import annotations

import builtins as _py
import math
import os
import random as _random
import sys
import time
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from errors import EasyScriptRuntimeError
from language_spec import CORE_BUILTIN_NAMES, GUI_BUILTIN_NAMES


# ---------------------------------------------------------------------------
# Terminal niceties
# ---------------------------------------------------------------------------


def _enable_windows_ansi() -> None:
    """Ask modern Windows terminals to understand ANSI colour codes."""

    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        # Colour is a bonus, never a requirement.
        pass


if os.name == "nt":
    _enable_windows_ansi()


def _stdout_is_tty() -> bool:
    try:
        return bool(sys.stdout.isatty())
    except Exception:
        return False


def _color_enabled() -> bool:
    setting = os.environ.get("EASYSCRIPT_COLOR", "").strip().lower()
    if setting == "always":
        return True
    if setting == "never":
        return False
    return _stdout_is_tty()


_COLOR_CODES = {
    "gray": "\033[90m",
    "grey": "\033[90m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "white": "\033[37m",
    "bright_red": "\033[91m",
    "bright_green": "\033[92m",
    "bright_yellow": "\033[93m",
    "bright_blue": "\033[94m",
    "bright_magenta": "\033[95m",
    "bright_cyan": "\033[96m",
}


# ---------------------------------------------------------------------------
# Friendly failure helpers
# ---------------------------------------------------------------------------


def _fail(message: str, hint: str | None = None) -> None:
    raise EasyScriptRuntimeError(message, hint=hint)


def _kind_of(value: Any) -> str:
    if value is None:
        return "nothing"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "text"
    if isinstance(value, list):
        return "list"
    if callable(value):
        return "function"
    return "value"


def _is_number_value(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _require_number(value: Any, command: str, argument: str = "value") -> int | float:
    if not _is_number_value(value):
        _fail(
            f"'{command}' needs a number for {argument}, but got {_kind_of(value)}.",
            hint="Numbers look like 12, -4 or 3.5.",
        )
    return value


def _require_text(value: Any, command: str, argument: str = "value") -> str:
    if not isinstance(value, str):
        _fail(
            f"'{command}' needs text for {argument}, but got {_kind_of(value)}.",
            hint="Use text(value) to convert a value into text.",
        )
    return value


def _require_list(value: Any, command: str, argument: str = "value") -> list:
    if not isinstance(value, list):
        _fail(
            f"'{command}' needs a list for {argument}, but got {_kind_of(value)}.",
            hint="Lists look like [1, 2, 3].",
        )
    return value


def _require_whole_number(value: Any, command: str, argument: str = "value") -> int:
    number = _require_number(value, command, argument)
    if isinstance(number, float):
        if not number.is_integer():
            _fail(
                f"'{command}' needs a whole number for {argument}, but got {number}.",
                hint="Use a number like 3 instead of 3.5.",
            )
        return int(number)
    return int(number)


# ---------------------------------------------------------------------------
# Display text and input
# ---------------------------------------------------------------------------


def _quote_for_list(value: str) -> str:
    """Show text inside a printed list with quotes, e.g. ["red", "blue"]."""

    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
        .replace("\r", "\\r")
        .replace("\0", "\\0")
    )
    return f'"{escaped}"'


def _text_of(value: Any) -> str:
    """EasyScript's display rule for every value."""

    if value is None:
        return "nothing"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return value
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if math.isnan(value):
            return "nan"
        if math.isinf(value):
            return "inf" if value > 0 else "-inf"
        if value.is_integer():
            return str(int(value))
        return format(value, ".12g")
    if isinstance(value, list):
        return "[" + ", ".join(_text_of_item(item) for item in value) + "]"
    if callable(value):
        return "<function>"
    return str(value)


def _text_of_item(value: Any) -> str:
    if isinstance(value, str):
        return _quote_for_list(value)
    return _text_of(value)


def _say(*values: Any) -> None:
    """Backing implementation for the say statement."""

    if not values:
        print()
    else:
        print(" ".join(_text_of(value) for value in values))


def _ask(prompt: Any = None) -> str:
    """Backing implementation for the ask expression."""

    prompt_text = "" if prompt is None else _text_of(prompt)
    return input(prompt_text)


def _parse_number_text(value: str) -> int | float | None:
    raw = value.strip()
    if not raw:
        return None

    try:
        if "." in raw or "e" in raw.lower():
            number = float(raw)
            if not math.isfinite(number):
                return None
            return number
        return int(raw)
    except ValueError:
        return None


def _repeat(count: Any) -> range:
    """Backing implementation for repeat N times."""

    amount = _require_whole_number(count, "repeat", "count")
    if amount < 0:
        _fail(
            "repeat can't run a negative number of times.",
            hint="Use a count of 0 or more.",
        )
    return _py.range(amount)


# ---------------------------------------------------------------------------
# Console commands
# ---------------------------------------------------------------------------


def wait(seconds: Any) -> None:
    """Pause the program for a number of seconds (decimals are fine)."""

    amount = _require_number(seconds, "wait", "seconds")
    if amount < 0:
        _fail(
            "wait time can't be negative.",
            hint="Use a number of seconds such as 1 or 0.5.",
        )
    time.sleep(float(amount))


def clear() -> None:
    """Clear the terminal.  Does nothing when output is redirected."""

    if not _stdout_is_tty():
        return
    sys.stdout.write("\033[2J\033[H")
    sys.stdout.flush()


def quit(message: Any = None) -> None:
    """Stop the script immediately, optionally printing a goodbye message."""

    if message is not None:
        print(_text_of(message))
    raise SystemExit(0)


def ask_number(prompt: Any = "") -> int | float:
    """Ask again until the answer is a number, then return that number."""

    prompt_text = "" if prompt is None else _text_of(prompt)
    while True:
        answer = _ask(prompt_text)
        value = _parse_number_text(answer)
        if value is not None:
            return value
        print("Please enter a number, like 5 or 2.5.")


def ask_yes_no(prompt: Any = "") -> bool:
    """Ask again until the answer is yes/no, then return true or false."""

    prompt_text = "" if prompt is None else _text_of(prompt)
    while True:
        answer = _ask(prompt_text).strip().lower()
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("Please answer yes or no.")


# ---------------------------------------------------------------------------
# Random and playful commands
# ---------------------------------------------------------------------------


def random(minimum: Any, maximum: Any) -> int:
    """Return a random whole number between minimum and maximum (inclusive)."""

    low = _require_whole_number(minimum, "random", "minimum")
    high = _require_whole_number(maximum, "random", "maximum")
    if low > high:
        _fail(
            "random's minimum can't be bigger than its maximum.",
            hint="Try random(1, 6) to roll a six-sided die.",
        )
    return _random.randint(low, high)


def chance(percent: Any) -> bool:
    """Return true with the given percentage chance, from 0 to 100."""

    value = _require_number(percent, "chance", "percent")
    if value < 0 or value > 100:
        _fail(
            "chance needs a percentage from 0 to 100.",
            hint="Use chance(50) for a fifty-fifty result.",
        )
    return _random.random() * 100 < value


def pick(collection: Any) -> Any:
    """Pick one random item from a non-empty list, or one character from text."""

    if isinstance(collection, list):
        if not collection:
            _fail(
                "pick can't choose from an empty list.",
                hint="Add at least one item before calling pick.",
            )
        return _random.choice(collection)
    if isinstance(collection, str):
        if not collection:
            _fail(
                "pick can't choose from empty text.",
                hint="Give pick at least one character.",
            )
        return _random.choice(collection)
    _fail(
        "pick needs a list or text, but got " + _kind_of(collection) + ".",
        hint="Try pick([\"red\", \"green\", \"blue\"]).",
    )


def shuffle(items: Any) -> list:
    """Return a new list with the same items in a random order."""

    original = _require_list(items, "shuffle", "first argument")
    copy = list(original)
    _random.shuffle(copy)
    return copy



# ---------------------------------------------------------------------------
# Text commands
# ---------------------------------------------------------------------------


def text(value: Any) -> str:
    """Turn any value into the text EasyScript would display for it."""

    return _text_of(value)


def number(value: Any) -> int | float | None:
    """Turn text into a number, or return nothing when it is not numeric."""

    if _is_number_value(value):
        return value
    if isinstance(value, str):
        return _parse_number_text(value)
    return None


def is_number(value: Any) -> bool:
    """Return true when a value is a number, or text that contains one."""

    if isinstance(value, bool):
        return False
    if _is_number_value(value):
        return True
    if isinstance(value, str):
        return _parse_number_text(value) is not None
    return False


def upper(value: Any) -> str:
    """Return text in UPPERCASE."""

    return _require_text(value, "upper").upper()


def lower(value: Any) -> str:
    """Return text in lowercase."""

    return _require_text(value, "lower").lower()


def trim(value: Any) -> str:
    """Remove spaces, tabs and new lines from both ends of text."""

    return _require_text(value, "trim").strip()


def replace(value: Any, old: Any, replacement: Any) -> str:
    """Replace every occurrence of old text with replacement text."""

    source = _require_text(value, "replace", "first argument")
    find = _require_text(old, "replace", "old text")
    new = _require_text(replacement, "replace", "replacement")
    return source.replace(find, new)


def split(value: Any, separator: Any = None) -> list:
    """Split text into a list.  Without a separator, split on whitespace."""

    source = _require_text(value, "split", "first argument")
    if separator is None:
        return source.split()
    sep = _require_text(separator, "split", "separator")
    if sep == "":
        _fail(
            "split's separator can't be empty.",
            hint="Use split(text) to split on spaces.",
        )
    return source.split(sep)


def join(items: Any, separator: Any = None) -> str:
    """Join a list into text, using an optional separator between items."""

    source = _require_list(items, "join", "first argument")
    sep = "" if separator is None else _require_text(separator, "join", "separator")
    return sep.join(_text_of(item) for item in source)


def starts_with(value: Any, prefix: Any) -> bool:
    """Return true when text begins with the given prefix."""

    source = _require_text(value, "starts_with", "first argument")
    beginning = _require_text(prefix, "starts_with", "prefix")
    return source.startswith(beginning)


def ends_with(value: Any, suffix: Any) -> bool:
    """Return true when text ends with the given suffix."""

    source = _require_text(value, "ends_with", "first argument")
    ending = _require_text(suffix, "ends_with", "suffix")
    return source.endswith(ending)


def reverse(value: Any) -> str | list:
    """Return text or a list in reverse order."""

    if isinstance(value, str):
        return value[::-1]
    if isinstance(value, list):
        return list(reversed(value))
    _fail(
        "reverse needs text or a list, but got " + _kind_of(value) + ".",
        hint="Try reverse(\"hello\") or reverse([1, 2, 3]).",
    )


def length(value: Any) -> int:
    """Count the characters in text or the items in a list."""

    if isinstance(value, (str, list)):
        return len(value)
    _fail(
        "length needs text or a list, but got " + _kind_of(value) + ".",
        hint="Use length(\"hello\") or length([1, 2, 3]).",
    )


def index_of(collection: Any, item: Any) -> int:
    """Find an item or piece of text.  Returns -1 when it is not there."""

    if isinstance(collection, str):
        search = _require_text(item, "index_of", "search text")
        return collection.find(search)
    if isinstance(collection, list):
        try:
            return collection.index(item)
        except ValueError:
            return -1
    _fail(
        "index_of needs text or a list, but got " + _kind_of(collection) + ".",
        hint="Try index_of([\"a\", \"b\"], \"b\").",
    )



def color(value: Any, color_name: Any) -> str:
    """Wrap text in a terminal colour.  Colours switch off when redirected."""

    source = _text_of(value)
    name = _require_text(color_name, "color", "colour name").strip().lower()
    code = _COLOR_CODES.get(name)
    if code is None:
        _fail(
            f"Unknown colour '{name}'.",
            hint="Try red, green, yellow, blue, magenta, cyan, white or gray.",
        )
    if not _color_enabled():
        return source
    return f"{code}{source}\033[0m"


def bold(value: Any) -> str:
    """Make text bold in a terminal.  Bold switches off when redirected."""

    source = _text_of(value)
    if not _color_enabled():
        return source
    return f"\033[1m{source}\033[0m"


# ---------------------------------------------------------------------------
# Maths commands
# ---------------------------------------------------------------------------


def abs(value: Any) -> int | float:
    """Return the distance of a number from zero."""

    number_value = _require_number(value, "abs")
    return _py.abs(number_value)


def round(value: Any, places: Any = 0) -> int | float:
    """Round a number to the given decimal places, halves away from zero."""

    amount = _require_number(value, "round", "number")
    digits = _require_whole_number(places, "round", "places")
    quantum = Decimal("1").scaleb(-digits)
    rounded = Decimal(str(amount)).quantize(quantum, rounding=ROUND_HALF_UP)
    if digits == 0:
        return int(rounded)
    return float(rounded)


def floor(value: Any) -> int:
    """Round a number down to the nearest whole number."""

    return math.floor(_require_number(value, "floor"))


def ceil(value: Any) -> int:
    """Round a number up to the nearest whole number."""

    return math.ceil(_require_number(value, "ceil"))


def sqrt(value: Any) -> float:
    """Return the square root of a number that is zero or larger."""

    amount = _require_number(value, "sqrt")
    if amount < 0:
        _fail(
            "sqrt can't take the square root of a negative number.",
            hint="Use abs(value) first if you only care about the size.",
        )
    return math.sqrt(amount)


def min(first: Any, second: Any) -> int | float:
    """Return the smaller of two numbers."""

    left = _require_number(first, "min", "first number")
    right = _require_number(second, "min", "second number")
    return left if left <= right else right


def max(first: Any, second: Any) -> int | float:
    """Return the larger of two numbers."""

    left = _require_number(first, "max", "first number")
    right = _require_number(second, "max", "second number")
    return left if left >= right else right


def sum(items: Any) -> int | float:
    """Add up all the numbers in a list."""

    values = _require_list(items, "sum", "first argument")
    total: int | float = 0
    for item in values:
        total += _require_number(item, "sum", "list item")
    return total


def range(start: Any, end: Any, step: Any = 1) -> list[int]:
    """Make a list from start to end, including both ends.

    ``range(1, 5)`` gives [1, 2, 3, 4, 5].  A negative step counts down.
    """

    first = _require_whole_number(start, "range", "start")
    last = _require_whole_number(end, "range", "end")
    jump = _require_whole_number(step, "range", "step")
    if jump == 0:
        _fail(
            "range's step can't be 0.",
            hint="Use a positive step to count up or a negative step to count down.",
        )

    numbers: list[int] = []
    current = first
    if jump > 0:
        while current <= last:
            numbers.append(current)
            current += jump
            if len(numbers) > 1_000_000:
                _fail(
                    "That range would contain more than one million numbers.",
                    hint="Use a smaller range or a larger step.",
                )
    else:
        while current >= last:
            numbers.append(current)
            current += jump
            if len(numbers) > 1_000_000:
                _fail(
                    "That range would contain more than one million numbers.",
                    hint="Use a smaller range or a larger step.",
                )
    return numbers



# ---------------------------------------------------------------------------
# List commands
# ---------------------------------------------------------------------------


def push(items: Any, value: Any) -> list:
    """Add one item to the end of a list and return the list."""

    values = _require_list(items, "push", "first argument")
    values.append(value)
    return values


def pop(items: Any) -> Any:
    """Remove and return the last item of a list."""

    values = _require_list(items, "pop", "first argument")
    if not values:
        _fail(
            "pop can't take an item from an empty list.",
            hint="Check length(list) before calling pop.",
        )
    return values.pop()


def insert(items: Any, index: Any, value: Any) -> list:
    """Put an item into a list at an index and return the list."""

    values = _require_list(items, "insert", "first argument")
    position = _require_whole_number(index, "insert", "index")
    if position < 0 or position > len(values):
        _fail(
            f"insert's index must be between 0 and {len(values)}.",
            hint="Use length(list) to see the highest allowed insert position.",
        )
    values.insert(position, value)
    return values


def remove(items: Any, value: Any) -> bool:
    """Remove the first matching item.  Returns true when something was removed."""

    values = _require_list(items, "remove", "first argument")
    try:
        values.remove(value)
        return True
    except ValueError:
        return False


def sort(items: Any) -> list:
    """Sort a list in place, from smallest to largest or A to Z."""

    values = _require_list(items, "sort", "first argument")
    try:
        values.sort()
    except TypeError:
        _fail(
            "sort needs a list of all numbers or all text.",
            hint="Do not mix numbers and text in the same list when sorting.",
        )
    return values


def type_of(value: Any) -> str:
    """Return the EasyScript type name of a value."""

    return _kind_of(value)


# ---------------------------------------------------------------------------
# Building the environment used by the generated Python
# ---------------------------------------------------------------------------


def create_environment(seed: int | None = None) -> dict[str, Any]:
    """Return the globals dictionary that translated programs run inside.

    Public command names are taken directly from the language spec so the
    documentation and the implementation cannot quietly drift apart.
    """

    if seed is not None:
        _random.seed(seed)

    environment: dict[str, Any] = {}
    for name in CORE_BUILTIN_NAMES:
        command = globals().get(name)
        if not callable(command):
            raise RuntimeError(f"Standard library is missing built-in '{name}'.")
        environment[name] = command

    # The GUI commands live in their own module.  Importing here keeps the
    # standard library usable without starting a browser or web server.
    from gui import GUI_COMMANDS

    if set(GUI_COMMANDS) != set(GUI_BUILTIN_NAMES):
        raise RuntimeError("GUI command registry does not match language_spec.")
    environment.update(GUI_COMMANDS)

    # These are not user-facing commands; generated code calls them.
    environment.update(
        {
            "ez_say": _say,
            "ez_ask": _ask,
            "ez_text": _text_of,
            "ez_repeat": _repeat,
        }
    )
    return environment

