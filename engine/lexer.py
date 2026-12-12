"""
lexer.py
--------
Turns one line of EasyScript into a list of tokens.

A token is the smallest useful piece of the language: a number, a piece of
text, a name, or a punctuation/operator symbol.  EasyScript is line based, so
comments and expressions never cross a line boundary.
"""

from __future__ import annotations

from dataclasses import dataclass

from errors import EasyScriptError

# Token kinds.  Expressions and statements never rely on Python's tokenizer,
# which keeps the language rules entirely in our hands.
NUMBER = "NUMBER"
STRING = "STRING"
RAW_STRING = "RAW_STRING"
NAME = "NAME"
SYMBOL = "SYMBOL"

_TWO_CHAR_SYMBOLS = frozenset({"**", "<=", ">=", "==", "!="})


@dataclass(frozen=True)
class Token:
    """One meaningful piece of source text."""

    kind: str
    value: str
    line: int
    column: int
    end_column: int


@dataclass
class LexResult:
    """The tokens on a line plus the optional // comment at its end."""

    tokens: list[Token]
    comment: str | None
    end_column: int


def tokenize_line(
    source: str,
    line_number: int,
    start_column: int = 1,
    allow_comments: bool = True,
) -> LexResult:
    """Tokenize a single line of EasyScript.

    ``start_column`` lets small expression fragments (such as the inside of a
    ``{...}`` interpolation) keep accurate source locations.  Comments are
    stripped only when ``allow_comments`` is true.
    """

    tokens: list[Token] = []
    comment: str | None = None
    index = 0
    length = len(source)

    while index < length:
        character = source[index]

        # Whitespace is never meaningful between tokens.
        if character.isspace():
            index += 1
            continue

        # Comments run from // to the end of the line.
        if character == "/" and index + 1 < length and source[index + 1] == "/":
            if not allow_comments:
                raise EasyScriptError(
                    "Comments can't be used inside { } interpolation.",
                    line_number,
                    start_column + index,
                )
            comment = source[index + 2 :].strip()
            break

        # Numbers: 12 or 3.5.  Negative values are handled by the expression
        # parser as a unary minus, so the minus is not part of this token.
        if character.isdigit():
            begin = index
            while index < length and source[index].isdigit():
                index += 1
            if index < length and source[index] == ".":
                # Only consume the dot if a digit follows it.
                if index + 1 < length and source[index + 1].isdigit():
                    index += 1
                    while index < length and source[index].isdigit():
                        index += 1
            tokens.append(
                Token(
                    NUMBER,
                    source[begin:index],
                    line_number,
                    start_column + begin,
                    start_column + index,
                )
            )
            continue

        # Names: letters, digits and underscores, but must start with a letter
        # or underscore.  Keywords are recognised by the parser, not here.
        if _is_name_start(character):
            begin = index
            while index < length and _is_name_part(source[index]):
                index += 1
            tokens.append(
                Token(
                    NAME,
                    source[begin:index],
                    line_number,
                    start_column + begin,
                    start_column + index,
                )
            )
            continue

        # Text: both "double" and 'single' quotes are accepted.  Backslashes
        # keep the following character (including an escaped quote) inside the
        # token.  The parser later validates and decodes the escape itself.
        if character in ('"', "'"):
            quote = character
            begin = index
            index += 1
            content_start = index

            while index < length:
                current = source[index]
                if current == "\\":
                    index += 2
                    continue
                if current == quote:
                    value = source[content_start:index]
                    index += 1
                    tokens.append(
                        Token(
                            STRING,
                            value,
                            line_number,
                            start_column + begin,
                            start_column + index,
                        )
                    )
                    break
                index += 1
            else:
                raise EasyScriptError(
                    "This text is missing its closing quote.",
                    line_number,
                    start_column + begin,
                    hint=f"Finish the text with a matching {quote} quote on the same line.",
                )
            continue

        # Raw text uses backticks and is taken exactly as written.  It is handy
        # for CSS and HTML, where braces should not be read as interpolation.
        if character == "`":
            begin = index
            index += 1
            content_start = index

            while index < length and source[index] != "`":
                index += 1

            if index >= length:
                raise EasyScriptError(
                    "This raw text is missing its closing backtick.",
                    line_number,
                    start_column + begin,
                    hint="Finish raw text with a matching ` on the same line.",
                )

            value = source[content_start:index]
            index += 1
            tokens.append(
                Token(
                    RAW_STRING,
                    value,
                    line_number,
                    start_column + begin,
                    start_column + index,
                )
            )
            continue

        # Two-character symbols are checked before single-character ones so
        # **, <= and >= stay together.  == and != are tokenized deliberately
        # so the parser can politely suggest "is" and "is not".
        pair = source[index : index + 2]
        if pair in _TWO_CHAR_SYMBOLS:
            tokens.append(
                Token(
                    SYMBOL,
                    pair,
                    line_number,
                    start_column + index,
                    start_column + index + 2,
                )
            )
            index += 2
            continue

        # Any remaining punctuation becomes a single symbol token.  The parser
        # gives the useful error if it is not valid in that position.
        tokens.append(
            Token(
                SYMBOL,
                character,
                line_number,
                start_column + index,
                start_column + index + 1,
            )
        )
        index += 1

    return LexResult(tokens, comment, start_column + length)


def _is_name_start(character: str) -> bool:
    return (character.isalpha() and character.isascii()) or character == "_"


def _is_name_part(character: str) -> bool:
    return (character.isalnum() and character.isascii()) or character == "_"
