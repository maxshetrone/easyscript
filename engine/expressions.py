"""
expressions.py
--------------
The expression half of EasyScript: AST nodes and a small recursive-descent /
precedence parser.

Statements are handled by transpiler.py.  Keeping expressions in their own
module means the rules for maths, comparisons, calls and text interpolation
live in one readable place.
"""

from __future__ import annotations

import keyword
from dataclasses import dataclass, field
from typing import Union

from errors import EasyScriptError
from language_spec import INTERNAL_PREFIXES, RESERVED_WORDS
from lexer import NAME, NUMBER, RAW_STRING, STRING, SYMBOL, Token, tokenize_line

# ---------------------------------------------------------------------------
# AST nodes
#
# These classes are deliberately tiny.  The parser builds them, and the
# transpiler's PythonGenerator walks them to produce Python source.
# ---------------------------------------------------------------------------


@dataclass
class Node:
    """Base class: every node remembers where it came from."""

    line: int
    column: int


@dataclass
class NumberNode(Node):
    value: str


@dataclass
class BooleanNode(Node):
    value: bool


@dataclass
class NothingNode(Node):
    pass


@dataclass
class TextNode(Node):
    # Each part is either a literal string or an expression node that should
    # be converted to text when the program runs.
    parts: list[Union[str, Node]] = field(default_factory=list)


@dataclass
class NameNode(Node):
    name: str = ""


@dataclass
class ListLiteralNode(Node):
    items: list[Node] = field(default_factory=list)


@dataclass
class UnaryNode(Node):
    operator: str = ""
    operand: Node | None = None


@dataclass
class BinaryNode(Node):
    operator: str = ""
    left: Node | None = None
    right: Node | None = None


@dataclass
class CallNode(Node):
    callee: Node | None = None
    arguments: list[Node] = field(default_factory=list)


@dataclass
class IndexNode(Node):
    target: Node | None = None
    index: Node | None = None


@dataclass
class AskNode(Node):
    prompt: Node | None = None


# ---------------------------------------------------------------------------
# Operator precedence
#
# Higher numbers bind more tightly.  Every binary operation is emitted with
# parentheses later, so EasyScript does not inherit any surprising Python
# precedence accidents.
# ---------------------------------------------------------------------------

PREC_OR = 1
PREC_AND = 2
PREC_NOT = 3
PREC_COMPARE = 4
PREC_ADD = 5
PREC_MULTIPLY = 6
PREC_UNARY = 7
PREC_POWER = 8
PREC_POSTFIX = 9

COMPARISON_OPERATORS = frozenset(
    {"is", "is not", "in", "not in", "<", ">", "<=", ">="}
)


def _token_label(token: Token | None) -> str:
    if token is None:
        return "the end of the line"
    if token.kind in (STRING, RAW_STRING):
        return "text"
    if token.kind == NUMBER:
        return f"the number {token.value}"
    return f"'{token.value}'"


class Parser:
    """Turn a list of tokens into an expression tree."""

    def __init__(self, tokens: list[Token], end_line: int, end_column: int) -> None:
        self.tokens = tokens
        self.index = 0
        self.end_line = end_line
        self.end_column = end_column

    # -- token helpers ----------------------------------------------------

    def _peek(self, offset: int = 0) -> Token | None:
        position = self.index + offset
        if position >= len(self.tokens):
            return None
        return self.tokens[position]

    def _advance(self) -> Token | None:
        token = self._peek()
        if token is not None:
            self.index += 1
        return token

    def _error(self, message: str, token: Token | None, hint: str | None = None) -> None:
        if token is None:
            raise EasyScriptError(message, self.end_line, self.end_column, hint)
        raise EasyScriptError(message, token.line, token.column, hint)

    def _error_here(self, message: str, hint: str | None = None) -> None:
        self._error(message, self._peek(), hint)

    def _expect_symbol(self, value: str, description: str) -> Token:
        token = self._peek()
        if token is None or token.value != value:
            self._error_here(f"Expected {description}, but found {_token_label(token)}.")
        return self._advance()  # type: ignore[return-value]

    # -- public entry point ----------------------------------------------

    def parse_full(self) -> Node:
        """Parse exactly one complete expression, rejecting leftovers."""

        if not self.tokens:
            self._error("Expected a value here.", None)

        node = self.parse_expression(0)
        leftover = self._peek()
        if leftover is not None:
            hint = None
            if leftover.value == ":":
                hint = "A ':' belongs at the very end of a block header."
            elif leftover.value in ("==", "!="):
                hint = "Use 'is' and 'is not' for comparisons."
            elif leftover.value == "=":
                hint = "To assign, start the line with 'set name = value'."
            self._error(
                f"Unexpected {_token_label(leftover)} after the expression.",
                leftover,
                hint,
            )
        return node

    # -- the precedence-climbing expression parser -----------------------

    def parse_expression(self, minimum_precedence: int = 0) -> Node:
        left = self._parse_prefix()

        while True:
            token = self._peek()
            if token is None:
                break

            # Calls and indexes are "postfix" operations: they attach directly
            # to the value on their left.  f(1)[2] is therefore fine.
            if token.value == "(" and PREC_POSTFIX >= minimum_precedence:
                left = self._parse_call(left)
                continue
            if token.value == "[" and PREC_POSTFIX >= minimum_precedence:
                left = self._parse_index(left)
                continue

            info = self._infix_info(token)
            if info is None:
                break

            operator, precedence, right_associative, token_count = info
            if precedence < minimum_precedence:
                break

            if operator in COMPARISON_OPERATORS and isinstance(left, BinaryNode):
                if left.operator in COMPARISON_OPERATORS:
                    self._error(
                        "Comparisons can't be chained like this.",
                        token,
                        hint="Combine them with 'and', for example: a < b and b < c.",
                    )

            for _ in range(token_count):
                self._advance()

            next_minimum = precedence if right_associative else precedence + 1
            right = self.parse_expression(next_minimum)
            left = BinaryNode(
                token.line,
                token.column,
                operator=operator,
                left=left,
                right=right,
            )

        return left

    def _infix_info(self, token: Token) -> tuple[str, int, bool, int] | None:
        """Return (EasyScript operator, precedence, right_assoc, tokens)."""

        value = token.value

        if token.kind == NAME:
            if value == "or":
                return ("or", PREC_OR, False, 1)
            if value == "and":
                return ("and", PREC_AND, False, 1)
            if value == "is":
                following = self._peek(1)
                if following is not None and following.kind == NAME and following.value == "not":
                    return ("is not", PREC_COMPARE, False, 2)
                return ("is", PREC_COMPARE, False, 1)
            if value == "in":
                return ("in", PREC_COMPARE, False, 1)
            if value == "not":
                following = self._peek(1)
                if following is not None and following.kind == NAME and following.value == "in":
                    return ("not in", PREC_COMPARE, False, 2)
                return None

        if token.kind == SYMBOL:
            if value in ("==", "!="):
                raise EasyScriptError(
                    f"The symbol '{value}' is not used in EasyScript.",
                    token.line,
                    token.column,
                    hint="Use 'is' for equality and 'is not' for inequality.",
                )
            if value in ("<", ">", "<=", ">="):
                return (value, PREC_COMPARE, False, 1)
            if value in ("+", "-"):
                return (value, PREC_ADD, False, 1)
            if value in ("*", "/", "%"):
                return (value, PREC_MULTIPLY, False, 1)
            if value == "**":
                return (value, PREC_POWER, True, 1)

        return None


    # -- prefix values and operators -------------------------------------

    def _parse_prefix(self) -> Node:
        token = self._peek()
        if token is None:
            self._error(
                "Expected a value, but the line ended.",
                None,
                hint="Add a value after the operator or open parenthesis.",
            )

        if token.kind == NUMBER:
            self._advance()
            return NumberNode(token.line, token.column, value=token.value)

        if token.kind == RAW_STRING:
            self._advance()
            return TextNode(token.line, token.column, parts=[token.value])

        if token.kind == STRING:
            self._advance()
            return self._parse_text(token)

        if token.kind == NAME:
            value = token.value

            if value == "true":
                self._advance()
                return BooleanNode(token.line, token.column, value=True)
            if value == "false":
                self._advance()
                return BooleanNode(token.line, token.column, value=False)
            if value == "nothing":
                self._advance()
                return NothingNode(token.line, token.column)

            if value == "ask":
                self._advance()
                return self._parse_ask(token)

            if value == "not":
                self._advance()
                operand = self.parse_expression(PREC_NOT)
                return UnaryNode(
                    token.line,
                    token.column,
                    operator="not",
                    operand=operand,
                )

            if value in RESERVED_WORDS:
                if value in ("and", "or", "is", "in"):
                    hint = "Operators need a value on both sides."
                else:
                    hint = "Statement keywords can't be used inside an expression."
                self._error(
                    f"'{value}' can't be used as a value here.",
                    token,
                    hint,
                )

            if keyword.iskeyword(value):
                if value == "True":
                    hint = "EasyScript's true value is lowercase: true."
                elif value == "False":
                    hint = "EasyScript's false value is lowercase: false."
                elif value == "None":
                    hint = "Use 'nothing' for an empty value."
                else:
                    hint = "This word belongs to Python's grammar, not EasyScript."
                self._error(
                    f"'{value}' can't be used as a value here.",
                    token,
                    hint,
                )

            if value.startswith(INTERNAL_PREFIXES):
                self._error(
                    f"'{value}' is reserved for the engine.",
                    token,
                    hint="Names starting with 'ez_' or '__' can't be used in EasyScript code.",
                )

            self._advance()
            return NameNode(token.line, token.column, name=value)

        if token.value == "(":
            self._advance()
            following = self._peek()
            if following is not None and following.value == ")":
                self._error(
                    "Empty parentheses need an expression inside them.",
                    following,
                    hint="Write (1 + 2), not ().",
                )
            node = self.parse_expression(0)
            self._expect_symbol(")", "')' to close the group")
            return node

        if token.value == "[":
            return self._parse_list_literal(token)

        if token.value == "-":
            self._advance()
            operand = self.parse_expression(PREC_UNARY)
            return UnaryNode(
                token.line,
                token.column,
                operator="-",
                operand=operand,
            )

        if token.value == ":":
            self._error(
                "Expected a value before ':'.",
                token,
                hint="A ':' belongs at the very end of a block header.",
            )

        self._error(
            f"Expected a value, but found {_token_label(token)}.",
            token,
        )


    # -- postfix calls and list indexes ----------------------------------

    def _parse_call(self, callee: Node) -> Node:
        self._advance()  # the opening (
        arguments: list[Node] = []

        following = self._peek()
        if following is not None and following.value == ")":
            self._advance()
            return CallNode(
                callee.line,
                callee.column,
                callee=callee,
                arguments=arguments,
            )

        while True:
            arguments.append(self.parse_expression(0))
            token = self._peek()

            if token is None:
                self._error(
                    "This call is missing its closing ')'.",
                    None,
                    hint="Add ')' to finish the arguments.",
                )
            if token.value == ",":
                self._advance()
                following = self._peek()
                if following is not None and following.value == ")":
                    self._advance()
                    break
                continue
            if token.value == ")":
                self._advance()
                break
            self._error(
                f"Expected ',' or ')', but found {_token_label(token)}.",
                token,
            )

        return CallNode(
            callee.line,
            callee.column,
            callee=callee,
            arguments=arguments,
        )

    def _parse_index(self, target: Node) -> Node:
        self._advance()  # the opening [
        token = self._peek()
        if token is not None and token.value == "]":
            self._error(
                "A list index can't be empty.",
                token,
                hint="Put a number or expression inside the brackets.",
            )

        index_node = self.parse_expression(0)
        self._expect_symbol("]", "']' after the index")
        return IndexNode(
            target.line,
            target.column,
            target=target,
            index=index_node,
        )

    def _parse_list_literal(self, opening: Token) -> Node:
        self._advance()  # the opening [
        items: list[Node] = []

        following = self._peek()
        if following is not None and following.value == "]":
            self._advance()
            return ListLiteralNode(opening.line, opening.column, items=items)

        while True:
            items.append(self.parse_expression(0))
            token = self._peek()

            if token is None:
                self._error(
                    "This list is missing its closing ']'.",
                    None,
                    hint="Add ']' to finish the list.",
                )
            if token.value == ",":
                self._advance()
                following = self._peek()
                if following is not None and following.value == "]":
                    self._advance()
                    break
                continue
            if token.value == "]":
                self._advance()
                break
            self._error(
                f"Expected ',' or ']', but found {_token_label(token)}.",
                token,
            )

        return ListLiteralNode(opening.line, opening.column, items=items)


    # -- text, escapes and {interpolation} -------------------------------

    _ESCAPES = {
        "n": "\n",
        "t": "\t",
        "r": "\r",
        "0": "\0",
        "\\": "\\",
        '"': '"',
        "'": "'",
    }

    def _parse_text(self, token: Token) -> Node:
        raw = token.value
        parts: list[str | Node] = []
        buffer: list[str] = []

        def flush_buffer() -> None:
            if buffer:
                parts.append("".join(buffer))
                buffer.clear()

        index = 0
        while index < len(raw):
            character = raw[index]

            if character == "\\":
                if index + 1 >= len(raw):
                    self._error(
                        "A text escape needs a character after the backslash.",
                        token,
                        hint="Use \\\\ for a backslash or \\n for a new line.",
                    )
                escaped = raw[index + 1]
                decoded = self._ESCAPES.get(escaped)
                if decoded is None:
                    raise EasyScriptError(
                        f"Unknown text escape '\\{escaped}'.",
                        token.line,
                        token.column + 1 + index,
                        hint="Supported escapes: \\n, \\t, \\r, \\0, \\\\, \\\" and \\'.",
                    )
                buffer.append(decoded)
                index += 2
                continue

            if character == "{":
                if index + 1 < len(raw) and raw[index + 1] == "{":
                    buffer.append("{")
                    index += 2
                    continue

                close = self._find_closing_brace(raw, index + 1, token)
                flush_buffer()

                inner_start = index + 1
                inner_source = raw[inner_start:close]
                if not inner_source.strip():
                    raise EasyScriptError(
                        "An interpolation needs an expression inside { }.",
                        token.line,
                        token.column + 1 + index,
                        hint="Write {name} or {score + 1}.",
                    )

                node = parse_interpolation_expression(
                    inner_source,
                    token.line,
                    token.column + 1 + inner_start,
                )
                parts.append(node)
                index = close + 1
                continue

            if character == "}":
                if index + 1 < len(raw) and raw[index + 1] == "}":
                    buffer.append("}")
                    index += 2
                    continue
                raise EasyScriptError(
                    "A single '}' has no matching '{'.",
                    token.line,
                    token.column + 1 + index,
                    hint="Use '}}' if you want a literal brace.",
                )

            buffer.append(character)
            index += 1

        flush_buffer()
        if not parts:
            parts.append("")
        return TextNode(token.line, token.column, parts=parts)

    def _find_closing_brace(self, raw: str, start: int, token: Token) -> int:
        """Find the '}' that ends an interpolation, skipping quoted text."""

        depth = 0
        quote: str | None = None
        index = start

        while index < len(raw):
            character = raw[index]

            if quote is not None:
                if character == "\\":
                    index += 2
                    continue
                if character == quote:
                    quote = None
                index += 1
                continue

            if character == "\\":
                # An escape belongs to the surrounding text token.  Skip it so
                # an escaped quote doesn't look like the start of a string in
                # the interpolation expression.
                index += 2
                continue
            if character in ('"', "'"):
                quote = character
            elif character in "([":
                depth += 1
            elif character in ")]":
                depth -= 1
            elif character == "}" and depth == 0:
                return index
            elif character == "{":
                raise EasyScriptError(
                    "Nested '{' isn't allowed inside an interpolation.",
                    token.line,
                    token.column + 1 + index,
                    hint="Keep each {expression} simple, or use {{ and }} for literal braces.",
                )
            index += 1

        raise EasyScriptError(
            "This interpolation is missing its closing '}'.",
            token.line,
            token.column + start,
            hint="Finish the {expression} with a '}'.",
        )

    # -- the ask keyword -------------------------------------------------

    def _parse_ask(self, token: Token) -> Node:
        following = self._peek()
        prompt: Node | None = None

        if following is not None and following.kind in (STRING, RAW_STRING):
            text_token = self._advance()
            if text_token.kind == RAW_STRING:
                prompt = TextNode(
                    text_token.line,
                    text_token.column,
                    parts=[text_token.value],
                )
            else:
                prompt = self._parse_text(text_token)
        elif following is not None and following.value == "(":
            self._advance()  # (
            inner = self._peek()
            if inner is not None and inner.value == ")":
                self._advance()  # empty () means no prompt
            else:
                prompt = self.parse_expression(0)
                self._expect_symbol(")", "')' after the ask prompt")
        elif following is not None and following.kind in (NAME, NUMBER):
            self._error(
                "The ask prompt needs to be text.",
                following,
                hint="Use ask \"Name: \" or ask (prompt_variable).",
            )

        return AskNode(token.line, token.column, prompt=prompt)


# ---------------------------------------------------------------------------
# Small public helpers used by the transpiler and by nested interpolation
# ---------------------------------------------------------------------------


def parse_expression_tokens(tokens: list[Token], line: int, column: int) -> Node:
    """Parse a token slice as one complete expression."""

    if not tokens:
        raise EasyScriptError("Expected a value here.", line, column)

    end_line = tokens[-1].line
    end_column = tokens[-1].end_column
    return Parser(tokens, end_line, end_column).parse_full()


def _prepare_interpolation_source(source: str) -> tuple[str, list[int]]:
    """Undo the outer string's quote escapes for an interpolation expression.

    For example, inside ``"total={\"x\" + name}"`` the expression lexer needs
    to see ``"x" + name``.  Backslash escapes are left for nested text tokens
    to decode, except for the quote/backslash escapes that had to be used to
    put the expression inside the surrounding text.

    The returned position list maps characters in the prepared source back to
    the original raw string so error carets stay in the right place.
    """

    characters: list[str] = []
    positions: list[int] = []
    index = 0

    while index < len(source):
        character = source[index]
        if (
            character == "\\"
            and index + 1 < len(source)
            and source[index + 1] in ('"', "'", "\\")
        ):
            characters.append(source[index + 1])
            positions.append(index + 1)
            index += 2
        else:
            characters.append(character)
            positions.append(index)
            index += 1

    positions.append(len(source))
    return "".join(characters), positions


def parse_interpolation_expression(source: str, line: int, column: int) -> Node:
    """Parse an interpolation expression with friendly source positions."""

    prepared, raw_positions = _prepare_interpolation_source(source)
    try:
        lexed = tokenize_line(prepared, line, start_column=column, allow_comments=False)
        return parse_expression_tokens(lexed.tokens, line, lexed.end_column)
    except EasyScriptError as error:
        if error.line == line and error.column is not None:
            offset = error.column - column
            if 0 <= offset < len(raw_positions):
                raise EasyScriptError(
                    error.message,
                    error.line,
                    column + raw_positions[offset],
                    error.hint,
                ) from None
        raise


