"""
logical_lines.py
----------------
Turns physical source lines into logical statements.

EasyScript strings still fit on one line, but an expression may continue onto
more lines in two friendly ways:

* keep a ``(`` or ``[`` open, or
* leave a binary operator at the end of the line.

Indentation on continuation lines is ignored; only the first physical line of a
statement decides its block level.  A block header must finish its whole
logical line with ``:``.

Grouping happens before block parsing so the transpiler can keep its simple
indentation-based design.
"""

from __future__ import annotations

from dataclasses import dataclass

from errors import EasyScriptError
from lexer import NAME, SYMBOL, Token, tokenize_line

# If the final token on a physical line is one of these, the expression
# clearly is not finished yet.
_CONTINUATION_WORDS = frozenset({"and", "or", "is", "in", "not"})
_CONTINUATION_SYMBOLS = frozenset(
    {"+", "-", "*", "/", "%", "**", "=", "<", ">", "<=", ">="}
)

_BRACKET_PAIRS = {")": "(", "]": "["}


@dataclass
class LogicalLine:
    """One complete statement, possibly assembled from several physical lines."""

    tokens: list[Token]
    comment: str | None
    line: int
    indent_width: int


def _update_brackets(stack: list[Token], tokens: list[Token]) -> None:
    for token in tokens:
        if token.kind != SYMBOL:
            continue
        if token.value in ("(", "["):
            stack.append(token)
        elif token.value in (")", "]"):
            if not stack or stack[-1].value != _BRACKET_PAIRS[token.value]:
                raise EasyScriptError(
                    f"Unexpected closing '{token.value}'.",
                    token.line,
                    token.column,
                    hint="Use matching parentheses and square brackets.",
                )
            stack.pop()


def _needs_continuation(tokens: list[Token], bracket_stack: list[Token]) -> bool:
    if bracket_stack:
        return True
    if not tokens:
        return False

    last = tokens[-1]
    if last.kind == NAME and last.value in _CONTINUATION_WORDS:
        return True
    if last.kind == SYMBOL and last.value in _CONTINUATION_SYMBOLS:
        return True
    return False


def group_logical_lines(source_lines: list[str]) -> list[LogicalLine]:
    """Group physical lines while respecting strings, comments and brackets."""

    logical_lines: list[LogicalLine] = []
    index = 0
    total = len(source_lines)

    while index < total:
        raw_line = source_lines[index]

        # Blank lines and comment-only lines do not start statements.
        if not raw_line.strip():
            index += 1
            continue

        lexed = tokenize_line(raw_line, index + 1)
        if not lexed.tokens:
            index += 1
            continue

        content = raw_line.lstrip(" \t")
        leading = raw_line[: len(raw_line) - len(content)]
        if "\t" in leading:
            raise EasyScriptError(
                "Tabs can't be used for indentation.",
                index + 1,
                leading.index("\t") + 1,
                hint="Use spaces: four spaces per indentation level is recommended.",
            )

        start_line = index + 1
        indent_width = len(leading)
        tokens = list(lexed.tokens)
        comments: list[str] = []
        if lexed.comment is not None:
            comments.append(lexed.comment)

        bracket_stack: list[Token] = []
        _update_brackets(bracket_stack, lexed.tokens)
        index += 1

        while _needs_continuation(tokens, bracket_stack):
            # Find the next physical line that contains actual code.  Blank
            # lines and comment-only lines inside a continued expression are
            # ignored, just like anywhere else.
            next_index = index
            next_lexed = None
            while next_index < total:
                candidate = source_lines[next_index]
                if not candidate.strip():
                    next_index += 1
                    continue
                candidate_lexed = tokenize_line(candidate, next_index + 1)
                if not candidate_lexed.tokens:
                    next_index += 1
                    continue
                next_lexed = candidate_lexed
                break

            if next_lexed is None:
                last = tokens[-1]
                raise EasyScriptError(
                    "This expression continues onto another line, but the file ended.",
                    last.line,
                    last.column,
                    hint="Finish the expression, or close the open parenthesis/bracket.",
                )

            tokens.extend(next_lexed.tokens)
            if next_lexed.comment is not None:
                comments.append(next_lexed.comment)
            _update_brackets(bracket_stack, next_lexed.tokens)
            index = next_index + 1

        comment = " | ".join(comments) if comments else None
        logical_lines.append(
            LogicalLine(
                tokens=tokens,
                comment=comment,
                line=start_line,
                indent_width=indent_width,
            )
        )

    return logical_lines
