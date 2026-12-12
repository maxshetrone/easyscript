"""
language_spec.py
----------------
The single place that records what EasyScript version 1.3 looks like.

Keeping the vocabulary here means the lexer, parser, transpiler, standard
library and documentation can all agree on the same names.
"""

from __future__ import annotations

import keyword

from errors import EasyScriptError

VERSION = "1.3.0"

# These words belong to EasyScript's grammar.  They may not be used as
# variable names, function names, parameter names or loop variables.
RESERVED_WORDS = frozenset(
    {
        "and",
        "ask",
        "back",
        "constant",
        "each",
        "else",
        "elseif",
        "false",
        "for",
        "function",
        "give",
        "global",
        "if",
        "import",
        "in",
        "is",
        "nothing",
        "not",
        "or",
        "repeat",
        "say",
        "set",
        "skip",
        "stop",
        "times",
        "true",
        "while",
    }
)

# Words that represent literal values inside expressions.
LITERAL_WORDS = frozenset({"true", "false", "nothing"})

# Words that act like reasoning/maths operators inside expressions.
OPERATOR_WORDS = frozenset({"and", "or", "not", "is", "in"})

# Kept alphabetical so it is easy to check against SYNTAX.md.
CORE_BUILTIN_NAMES = (
    "abs",
    "ask_number",
    "ask_yes_no",
    "bold",
    "ceil",
    "chance",
    "clear",
    "color",
    "ends_with",
    "floor",
    "index_of",
    "insert",
    "is_number",
    "join",
    "length",
    "lower",
    "max",
    "min",
    "number",
    "pick",
    "pop",
    "push",
    "quit",
    "random",
    "range",
    "remove",
    "replace",
    "reverse",
    "round",
    "shuffle",
    "sort",
    "split",
    "sqrt",
    "starts_with",
    "sum",
    "text",
    "trim",
    "type_of",
    "upper",
    "wait",
)

# GUI commands live in gui.py.  They are part of the public vocabulary too, so
# scripts cannot use their names for variables or functions.
GUI_BUILTIN_NAMES = (
    "gui_start",
    "ui_button",
    "ui_divider",
    "ui_heading",
    "ui_input",
    "ui_quit_button",
    "ui_raw",
    "ui_text",
    "ui_value",
)

BUILTIN_NAMES = CORE_BUILTIN_NAMES + GUI_BUILTIN_NAMES

# Names that the engine keeps for itself.  A leading double underscore would
# also let a script interfere with Python internals, so those are off limits.
INTERNAL_PREFIXES = ("ez_", "__")


def validate_binding_name(name: str, line: int, column: int) -> None:
    """Raise a friendly error if *name* cannot be introduced by a script."""

    if name in BUILTIN_NAMES:
        raise EasyScriptError(
            f"'{name}' is a built-in command and can't be used as a name.",
            line,
            column,
            hint="Choose a different name, such as 'my_" + name + "'.",
        )

    if name in RESERVED_WORDS:
        raise EasyScriptError(
            f"'{name}' is a reserved keyword and can't be used as a name.",
            line,
            column,
            hint="Try adding a word to it, like '" + name + "_value'.",
        )

    # The generated Python must remain valid.  It is simpler to block Python's
    # own keywords than to rename every user identifier behind the scenes.
    if keyword.iskeyword(name):
        raise EasyScriptError(
            f"'{name}' is a reserved word and can't be used as a name.",
            line,
            column,
            hint="Choose a name that is not part of the language's grammar.",
        )

    if name.startswith(INTERNAL_PREFIXES):
        raise EasyScriptError(
            f"Names starting with 'ez_' or '__' are reserved for the engine.",
            line,
            column,
            hint="Choose a name such as 'my_" + name.lstrip("_") + "'.",
        )
