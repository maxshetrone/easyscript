"""
transpiler.py
-------------
Turns a whole EasyScript program into Python source.

The process is intentionally line based:

1. The lexer turns each line into tokens.
2. Block headers are translated to Python headers using indentation.
3. Expressions are parsed into a small AST and rendered as Python.
4. Every generated Python line remembers which .ez line produced it, so
   runtime errors can point back at the original source.

EasyScript does not have explicit ``end`` markers.  Just like Python, a block
ends when the indentation goes back to an outer level.
"""

from __future__ import annotations

from dataclasses import dataclass

from errors import EasyScriptError
from expressions import (
    AskNode,
    BinaryNode,
    BooleanNode,
    CallNode,
    IndexNode,
    ListLiteralNode,
    NameNode,
    Node,
    NothingNode,
    NumberNode,
    TextNode,
    UnaryNode,
    parse_expression_tokens,
)
from language_spec import validate_binding_name
from lexer import NAME, STRING, SYMBOL, Token
from logical_lines import LogicalLine, group_logical_lines


# ---------------------------------------------------------------------------
# Results and bookkeeping
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PendingBlock:
    """A block header that still needs an indented body."""

    line: int
    depth: int
    kind: str  # "if", "loop" or "function"
    keyword: str


@dataclass(frozen=True)
class ImportRequest:
    """One import statement discovered in a source file."""

    path: str
    line: int
    column: int


@dataclass
class TranspileResult:
    python_code: str
    line_map: list[int]
    source_lines: list[str]
    imports: list[ImportRequest]


# ---------------------------------------------------------------------------
# Expression -> Python
# ---------------------------------------------------------------------------


class PythonGenerator:
    """Render an EasyScript expression tree as a Python expression string."""

    _BINARY_OPERATORS = {
        "or": "or",
        "and": "and",
        "is": "==",
        "is not": "!=",
        "in": "in",
        "not in": "not in",
        "<": "<",
        ">": ">",
        "<=": "<=",
        ">=": ">=",
        "+": "+",
        "-": "-",
        "*": "*",
        "/": "/",
        "%": "%",
        "**": "**",
    }

    def generate(self, node: Node) -> str:
        if isinstance(node, NumberNode):
            return self._normalise_number(node.value)
        if isinstance(node, BooleanNode):
            return "True" if node.value else "False"
        if isinstance(node, NothingNode):
            return "None"
        if isinstance(node, NameNode):
            return node.name
        if isinstance(node, TextNode):
            return self._generate_text(node)
        if isinstance(node, ListLiteralNode):
            items = ", ".join(self.generate(item) for item in node.items)
            return f"[{items}]"
        if isinstance(node, UnaryNode):
            if node.operand is None:
                raise RuntimeError("Malformed unary expression.")
            operand = self.generate(node.operand)
            if node.operator == "not":
                return f"(not {operand})"
            if node.operator == "-":
                return f"(-{operand})"
            raise RuntimeError(f"Unknown unary operator {node.operator!r}.")
        if isinstance(node, BinaryNode):
            if node.left is None or node.right is None:
                raise RuntimeError("Malformed binary expression.")
            operator = self._BINARY_OPERATORS.get(node.operator)
            if operator is None:
                raise RuntimeError(f"Unknown binary operator {node.operator!r}.")
            left = self.generate(node.left)
            right = self.generate(node.right)
            return f"({left} {operator} {right})"
        if isinstance(node, CallNode):
            if node.callee is None:
                raise RuntimeError("Malformed call expression.")
            callee = self.generate(node.callee)
            arguments = ", ".join(self.generate(arg) for arg in node.arguments)
            return f"{callee}({arguments})"
        if isinstance(node, IndexNode):
            if node.target is None or node.index is None:
                raise RuntimeError("Malformed index expression.")
            return f"{self.generate(node.target)}[{self.generate(node.index)}]"
        if isinstance(node, AskNode):
            if node.prompt is None:
                return "ez_ask()"
            return f"ez_ask({self.generate(node.prompt)})"

        raise RuntimeError(f"Unknown expression node: {type(node).__name__}")

    def _generate_text(self, node: TextNode) -> str:
        pieces: list[str] = []
        for part in node.parts:
            if isinstance(part, str):
                pieces.append(repr(part))
            else:
                pieces.append(f"ez_text({self.generate(part)})")

        if not pieces:
            return '""'
        if len(pieces) == 1:
            return pieces[0]
        return "(" + " + ".join(pieces) + ")"

    @staticmethod
    def _normalise_number(value: str) -> str:
        """Make sure literals such as 007 are valid Python too."""

        if "." in value:
            whole, fraction = value.split(".", 1)
            whole = whole.lstrip("0") or "0"
            return f"{whole}.{fraction}"
        return str(int(value))


# ---------------------------------------------------------------------------
# The line-by-line transpiler
# ---------------------------------------------------------------------------


class Transpiler:
    """Translate a full EasyScript source string into Python source."""

    _MIGRATION_HINTS = {
        "end": "Blocks close automatically by indentation; remove 'end'.",
        "elif": "Use 'elseif' instead of 'elif'.",
        "var": "Use 'set name = value' to create a variable.",
        "let": "Use 'set name = value' to create a variable.",
        "const": "Use 'constant NAME = value' for a constant.",
        "def": "Use 'function name(...):' to define a function.",
        "return": "Use 'give back value' to return from a function.",
        "break": "Use 'stop' to leave a loop early.",
        "continue": "Use 'skip' to jump to the next loop turn.",
        "print": "Use 'say ...' to write output.",
        "input": "Use 'ask \"prompt\"' to read input.",
    }

    def __init__(self, source: str, filename: str = "<script>") -> None:
        self.filename = filename
        self.source_lines = source.splitlines()

        self.generated: list[str] = []
        self.line_map: list[int] = []
        self.imports: list[ImportRequest] = []
        self.seen_non_import = False

        # Indentation and block bookkeeping.
        self.indent_widths: list[int] = [0]
        self.block_stack: list[str] = ["module"]
        self.pending: PendingBlock | None = None
        self.if_chains: dict[int, str] = {}

        # Name rules.
        self.constants: dict[str, int] = {}
        self.bindings: dict[str, list[int]] = {}

        # Unique internal repeat counters.
        self.repeat_counter = 0

        self.generator = PythonGenerator()

    _BLOCK_HEADERS = frozenset(
        {"if", "elseif", "else", "while", "repeat", "for", "function"}
    )

    # -- public entry point ----------------------------------------------

    def transpile(self) -> TranspileResult:
        logical_lines = group_logical_lines(self.source_lines)
        for logical in logical_lines:
            self._process_line(logical)

        if self.pending is not None:
            self._error(
                f"Expected an indented block after '{self.pending.keyword}:'.",
                self.pending.line,
                hint="A block header needs at least one indented line under it.",
            )

        python_code = "\n".join(self.generated)
        if self.generated:
            python_code += "\n"
        return TranspileResult(
            python_code=python_code,
            line_map=self.line_map,
            source_lines=self.source_lines,
            imports=self.imports,
        )

    # -- core line processing --------------------------------------------

    def _process_line(self, logical: LogicalLine) -> None:
        line_number = logical.line
        tokens = logical.tokens
        first = tokens[0]
        keyword = first.value if first.kind == NAME else None

        depth = self._resolve_depth(
            logical.indent_width,
            line_number,
            logical.indent_width + 1,
        )

        # elseif and else are the only lines allowed to continue an if-chain.
        if keyword in ("elseif", "else"):
            chain = self.if_chains.get(depth)
            if chain is None:
                self._error(
                    f"'{keyword}' doesn't have a matching if at this indentation.",
                    first.line,
                    first.column,
                    hint="Line up elseif/else with the original if and keep them directly after its block.",
                )
            if chain == "closed":
                self._error(
                    f"This if statement already has an else; '{keyword}' can't follow it.",
                    first.line,
                    first.column,
                    hint="Only one else and any number of elseif lines belong to one if.",
                )
        else:
            # Any ordinary line at this level finishes the previous if-chain.
            self.if_chains.pop(depth, None)

        kind, block_keyword = self._handle_line(
            tokens, depth, line_number, logical.comment
        )

        if keyword != "import":
            self.seen_non_import = True

        if block_keyword == "if":
            self.if_chains[depth] = "open"
        elif block_keyword == "else":
            self.if_chains[depth] = "closed"

        if kind is not None and block_keyword is not None:
            self.pending = PendingBlock(
                line=line_number,
                depth=depth,
                kind=kind,
                keyword=block_keyword,
            )


    def _resolve_depth(self, indent_width: int, line_number: int, column: int) -> int:
        previous_width = self.indent_widths[-1]

        if indent_width > previous_width:
            if self.pending is None:
                self._error(
                    "Unexpected indentation.",
                    line_number,
                    column,
                    hint="A line only moves right after an if, loop, or function header ending in ':'.",
                )
            depth = len(self.indent_widths)
            self.indent_widths.append(indent_width)
            self._enter_pending_block(depth)
            return depth

        if indent_width == previous_width:
            if self.pending is not None:
                self._expected_body_error()
            return len(self.indent_widths) - 1

        # This is a dedent.
        if self.pending is not None:
            self._expected_body_error()
        if indent_width not in self.indent_widths:
            self._error(
                "This line doesn't line up with any outer block.",
                line_number,
                column,
                hint="Use consistent spaces for each indentation level.",
            )

        depth = self.indent_widths.index(indent_width)
        del self.indent_widths[depth + 1 :]
        del self.block_stack[depth + 1 :]
        return depth

    def _enter_pending_block(self, depth: int) -> None:
        pending = self.pending
        if pending is None:
            return

        self.block_stack = self.block_stack[:depth] + [pending.kind]

        # A new block cannot continue an if-chain left over from a previous
        # block at a deeper level.
        for chain_depth in [key for key in self.if_chains if key >= depth]:
            del self.if_chains[chain_depth]

        self.pending = None

    def _expected_body_error(self) -> None:
        if self.pending is None:
            return
        self._error(
            f"Expected an indented block after '{self.pending.keyword}:'.",
            self.pending.line,
            hint="Indent at least one line underneath the header before going back to its level.",
        )

    # -- output and errors -----------------------------------------------

    def _emit(
        self,
        python_code: str,
        source_line: int,
        depth: int,
        comment: str | None = None,
    ) -> None:
        line = ("    " * depth) + python_code
        if comment is not None:
            line += "  # " + comment
        self.generated.append(line)
        self.line_map.append(source_line)

    def _error(
        self,
        message: str,
        line: int,
        column: int | None = None,
        hint: str | None = None,
    ) -> None:
        raise EasyScriptError(message, line, column, hint)


    # -- statement dispatch ----------------------------------------------

    def _handle_line(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str | None, str | None]:
        first = tokens[0]
        if first.kind == NAME:
            word = first.value

            if word in self._MIGRATION_HINTS:
                looks_like_call = (
                    len(tokens) > 1
                    and tokens[1].value == "("
                    and word not in ("print", "input")
                )
                if not looks_like_call:
                    self._error(
                        f"'{word}' isn't part of EasyScript.",
                        first.line,
                        first.column,
                        hint=self._MIGRATION_HINTS[word],
                    )

            if word in self._BLOCK_HEADERS:
                tokens = self._require_header_colon(tokens, word)

            if word == "import":
                return self._handle_import(tokens, depth, line_number)
            if word == "set":
                return self._handle_set(tokens, depth, line_number, comment)
            if word == "constant":
                return self._handle_constant(tokens, depth, line_number, comment)
            if word == "global":
                return self._handle_global(tokens, depth, line_number, comment)
            if word == "say":
                return self._handle_say(tokens, depth, line_number, comment)
            if word == "if":
                return self._handle_if(tokens, depth, line_number, comment)
            if word == "elseif":
                return self._handle_elseif(tokens, depth, line_number, comment)
            if word == "else":
                return self._handle_else(tokens, depth, line_number, comment)
            if word == "while":
                return self._handle_while(tokens, depth, line_number, comment)
            if word == "repeat":
                return self._handle_repeat(tokens, depth, line_number, comment)
            if word == "for":
                return self._handle_for_each(tokens, depth, line_number, comment)
            if word == "function":
                return self._handle_function(tokens, depth, line_number, comment)
            if word == "give":
                return self._handle_give_back(tokens, depth, line_number, comment)
            if word == "stop":
                return self._handle_loop_jump(
                    tokens, depth, line_number, comment, "stop", "break"
                )
            if word == "skip":
                return self._handle_loop_jump(
                    tokens, depth, line_number, comment, "skip", "continue"
                )

        # Anything else is an expression used as a statement.  This is how
        # function calls such as greet("Ada") or sort(items) work.
        node = self._parse_expression(
            tokens,
            line_number,
            first.column,
            "an expression here",
        )
        self._emit(self.generator.generate(node), line_number, depth, comment)
        return None, None

    # -- imports and block headers ---------------------------------------

    def _require_header_colon(self, tokens: list[Token], word: str) -> list[Token]:
        colon_indexes = [
            index
            for index, token in enumerate(tokens)
            if token.kind == SYMBOL and token.value == ":"
        ]

        if not colon_indexes:
            hints = {
                "if": "Try: if score > 10:",
                "elseif": "Try: elseif score > 5:",
                "else": "Try: else:",
                "while": "Try: while lives > 0:",
                "repeat": "Try: repeat 5 times:",
                "for": "Try: for each item in items:",
                "function": "Try: function greet(name):",
            }
            self._error(
                f"The '{word}' header needs a ':' at the end.",
                tokens[0].line,
                tokens[0].column,
                hint=hints.get(word, "Put ':' after the header."),
            )

        if colon_indexes[-1] != len(tokens) - 1:
            colon = tokens[colon_indexes[-1]]
            self._error(
                "The ':' must be the last thing in a block header.",
                colon.line,
                colon.column,
                hint="Finish the condition or parameter list, then put the colon at the very end.",
            )

        if len(colon_indexes) > 1:
            colon = tokens[colon_indexes[0]]
            self._error(
                "A block header can only have one ':' at its end.",
                colon.line,
                colon.column,
                hint="Remove the extra colon.",
            )

        return tokens[:-1]

    def _handle_import(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
    ) -> tuple[None, None]:
        if depth != 0:
            self._error(
                "Imports must be at the top level.",
                tokens[0].line,
                tokens[0].column,
                hint="Move the import to column 1, before any blocks.",
            )

        if self.seen_non_import:
            self._error(
                "Imports must come before all other statements.",
                tokens[0].line,
                tokens[0].column,
                hint="Put every import at the top of the file, after comments.",
            )

        if len(tokens) != 2 or tokens[1].kind != STRING:
            self._error(
                "import needs one quoted .ez file path.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: import \"helpers.ez\"",
            )

        path_token = tokens[1]
        path_node = self._parse_expression(
            [path_token],
            path_token.line,
            path_token.column,
            "an import path",
        )
        if not isinstance(path_node, TextNode) or any(
            not isinstance(part, str) for part in path_node.parts
        ):
            self._error(
                "Import paths can't use interpolation.",
                path_token.line,
                path_token.column,
                hint="Use a plain quoted path, such as \"lib/helpers.ez\".",
            )

        import_path = "".join(part for part in path_node.parts if isinstance(part, str))
        if not import_path:
            self._error(
                "The import path can't be empty.",
                path_token.line,
                path_token.column,
                hint="Try: import \"helpers.ez\"",
            )

        self.imports.append(
            ImportRequest(
                path=import_path,
                line=path_token.line,
                column=path_token.column,
            )
        )
        return None, None


    # -- token and expression helpers ------------------------------------

    def _parse_expression(
        self,
        tokens: list[Token],
        line: int,
        column: int,
        description: str,
    ):
        if not tokens:
            self._error(
                f"Expected {description}.",
                line,
                column,
                hint="Add a value or an expression.",
            )
        return parse_expression_tokens(tokens, line, column)

    def _find_top_level_equals(self, tokens: list[Token], start: int) -> int | None:
        paren_depth = 0
        bracket_depth = 0

        for index in range(start, len(tokens)):
            token = tokens[index]
            if token.kind != SYMBOL:
                continue
            value = token.value
            if value == "(":
                paren_depth += 1
            elif value == ")":
                paren_depth -= 1
            elif value == "[":
                bracket_depth += 1
            elif value == "]":
                bracket_depth -= 1
            elif value == "=" and paren_depth == 0 and bracket_depth == 0:
                return index
        return None


    @staticmethod
    def _split_top_level_commas(tokens: list[Token]) -> list[list[Token]]:
        """Split tokens on commas, ignoring commas inside calls or lists."""

        parts: list[list[Token]] = []
        current: list[Token] = []
        paren_depth = 0
        bracket_depth = 0

        for token in tokens:
            if token.kind == SYMBOL:
                value = token.value
                if value == "(":
                    paren_depth += 1
                elif value == ")":
                    paren_depth -= 1
                elif value == "[":
                    bracket_depth += 1
                elif value == "]":
                    bracket_depth -= 1

                if value == "," and paren_depth == 0 and bracket_depth == 0:
                    parts.append(current)
                    current = []
                    continue

            current.append(token)

        parts.append(current)
        return parts

    # -- names, constants and bindings -----------------------------------

    def _register_binding(self, name: str, line: int, column: int) -> None:
        validate_binding_name(name, line, column)

        if name in self.constants:
            constant_line = self.constants[name]
            self._error(
                f"'{name}' is a constant and can't be used as a variable or parameter.",
                line,
                column,
                hint=f"It was declared as a constant on line {constant_line}.",
            )

        self.bindings.setdefault(name, []).append(line)

    def _declare_constant(self, name: str, line: int, column: int) -> None:
        validate_binding_name(name, line, column)

        if name in self.constants:
            self._error(
                f"The constant '{name}' was already declared on line {self.constants[name]}.",
                line,
                column,
                hint="Give each constant its own unique name.",
            )

        if name in self.bindings:
            used_on = self.bindings[name][-1]
            self._error(
                f"'{name}' is already used as a name on line {used_on}.",
                line,
                column,
                hint="Constants must have their own names so they can never be shadowed.",
            )

        self.constants[name] = line
        self.bindings.setdefault(name, []).append(line)


    # -- variable and constant statements --------------------------------


    def _handle_set(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[None, None]:
        if len(tokens) < 2:
            self._error(
                "set needs a name and a value.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: set score = 0",
            )

        equals = self._find_top_level_equals(tokens, 1)
        if equals is None:
            self._error(
                "set needs an '=' between the name and the value.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: set score = 0",
            )

        target_tokens = tokens[1:equals]
        value_tokens = tokens[equals + 1 :]

        if not target_tokens:
            self._error(
                "set needs a name before '='.",
                tokens[equals].line,
                tokens[equals].column,
                hint="Try: set score = 0",
            )
        if not value_tokens:
            self._error(
                "Expected a value after '='.",
                tokens[equals].line,
                tokens[equals].column + 1,
                hint="A value can be a number, text, list, function result, or expression.",
            )

        target = self._parse_target(target_tokens)
        value_node = self._parse_expression(
            value_tokens,
            value_tokens[0].line,
            value_tokens[0].column,
            "a value after '='",
        )
        value = self.generator.generate(value_node)
        self._emit(f"{target} = {value}", line_number, depth, comment)
        return None, None

    def _parse_target(self, tokens: list[Token]) -> str:
        first = tokens[0]
        if first.kind != NAME:
            self._error(
                "The left side of '=' must be a name or a list item.",
                first.line,
                first.column,
                hint="Try: set score = 0 or set items[0] = \"first\".",
            )

        name = first.value
        if name in self.constants:
            self._error(
                f"The constant '{name}' can't be changed.",
                first.line,
                first.column,
                hint=f"Constants are read-only. '{name}' was declared on line {self.constants[name]}.",
            )

        self._register_binding(name, first.line, first.column)
        target = name
        position = 1

        while position < len(tokens):
            token = tokens[position]
            if token.kind != SYMBOL or token.value != "[":
                if token.value == ".":
                    hint = "EasyScript v1 doesn't have dot properties."
                else:
                    hint = "Only list indexes can follow the name, like items[0]."
                self._error(
                    f"Unexpected {token.value!r} in the name being set.",
                    token.line,
                    token.column,
                    hint=hint,
                )

            bracket_start = position
            position += 1
            bracket_depth = 1
            inner_start = position

            while position < len(tokens) and bracket_depth > 0:
                if tokens[position].kind == SYMBOL and tokens[position].value == "[":
                    bracket_depth += 1
                elif tokens[position].kind == SYMBOL and tokens[position].value == "]":
                    bracket_depth -= 1
                    if bracket_depth == 0:
                        break
                position += 1

            if bracket_depth != 0:
                self._error(
                    "This list index is missing its closing ']'.",
                    tokens[bracket_start].line,
                    tokens[bracket_start].column,
                )

            inner_tokens = tokens[inner_start:position]
            if not inner_tokens:
                self._error(
                    "A list index can't be empty.",
                    tokens[bracket_start].line,
                    tokens[bracket_start].column + 1,
                )

            index_node = self._parse_expression(
                inner_tokens,
                inner_tokens[0].line,
                inner_tokens[0].column,
                "a list index",
            )
            target += f"[{self.generator.generate(index_node)}]"
            position += 1  # skip the closing ]

        return target


    def _handle_constant(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[None, None]:
        if depth != 0:
            self._error(
                "Constants must be declared at the top level.",
                tokens[0].line,
                tokens[0].column,
                hint="Move the constant declaration so it begins in column 1.",
            )

        if len(tokens) < 2:
            self._error(
                "constant needs a name and a value.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: constant MAX_LIVES = 3",
            )

        equals = self._find_top_level_equals(tokens, 1)
        if equals is None:
            self._error(
                "constant needs an '=' between the name and the value.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: constant MAX_LIVES = 3",
            )

        target_tokens = tokens[1:equals]
        value_tokens = tokens[equals + 1 :]

        if len(target_tokens) != 1 or target_tokens[0].kind != NAME:
            position = target_tokens[0] if target_tokens else tokens[equals]
            self._error(
                "A constant needs one plain name before '='.",
                position.line,
                position.column,
                hint="Constants can't be list items. Try: constant MAX_LIVES = 3",
            )
        if not value_tokens:
            self._error(
                "Expected a value after '='.",
                tokens[equals].line,
                tokens[equals].column + 1,
            )

        name_token = target_tokens[0]
        self._declare_constant(name_token.value, name_token.line, name_token.column)

        value_node = self._parse_expression(
            value_tokens,
            value_tokens[0].line,
            value_tokens[0].column,
            "a value after '='",
        )
        value = self.generator.generate(value_node)
        self._emit(
            f"{name_token.value} = {value}",
            line_number,
            depth,
            comment,
        )
        return None, None


    def _handle_global(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[None, None]:
        if "function" not in self.block_stack:
            self._error(
                "global can only be used inside a function.",
                tokens[0].line,
                tokens[0].column,
                hint="Put it near the top of the function that needs to change a top-level variable.",
            )

        if len(tokens) < 2:
            self._error(
                "global needs at least one variable name.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: global score",
            )

        names: list[str] = []
        position = 1
        while position < len(tokens):
            token = tokens[position]
            if token.kind != NAME:
                self._error(
                    "global needs a comma-separated list of plain names.",
                    token.line,
                    token.column,
                    hint="Try: global score, lives",
                )

            validate_binding_name(token.value, token.line, token.column)
            if token.value in self.constants:
                constant_line = self.constants[token.value]
                self._error(
                    f"The constant '{token.value}' can't be made global.",
                    token.line,
                    token.column,
                    hint=(
                        "Constants are read-only. "
                        f"'{token.value}' was declared on line {constant_line}."
                    ),
                )
            if token.value in names:
                self._error(
                    f"'{token.value}' is listed more than once in global.",
                    token.line,
                    token.column,
                )
            names.append(token.value)
            position += 1

            if position < len(tokens):
                if tokens[position].kind != SYMBOL or tokens[position].value != ",":
                    self._error(
                        "Expected a comma between names after global.",
                        tokens[position].line,
                        tokens[position].column,
                        hint="Try: global score, lives",
                    )
                position += 1
                if position == len(tokens):
                    self._error(
                        "global can't end with a comma.",
                        tokens[position - 1].line,
                        tokens[position - 1].column + 1,
                    )

        self._emit(
            "global " + ", ".join(names),
            line_number,
            depth,
            comment,
        )
        return None, None


    # -- output and conditionals -----------------------------------------

    def _handle_say(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[None, None]:
        if len(tokens) == 1:
            self._emit("ez_say()", line_number, depth, comment)
            return None, None

        segments = self._split_top_level_commas(tokens[1:])
        arguments: list[str] = []
        for index, segment in enumerate(segments):
            if not segment:
                # A trailing comma is harmless; a missing middle value is not.
                if index == len(segments) - 1:
                    continue
                self._error(
                    "Expected a value between the commas in say.",
                    tokens[0].line,
                    tokens[0].column,
                    hint="Try: say \"Score:\", score",
                )
            node = self._parse_expression(
                segment,
                segment[0].line,
                segment[0].column,
                "a value for say",
            )
            arguments.append(self.generator.generate(node))

        joined = ", ".join(arguments)
        self._emit(f"ez_say({joined})", line_number, depth, comment)
        return None, None

    def _condition_code(self, tokens: list[Token], keyword: str) -> str:
        if len(tokens) < 2:
            self._error(
                f"'{keyword}' needs a condition.",
                tokens[0].line,
                tokens[0].column,
                hint=f"Try: {keyword} score > 10:",
            )
        node = self._parse_expression(
            tokens[1:],
            tokens[1].line,
            tokens[1].column,
            f"a condition after '{keyword}'",
        )
        return self.generator.generate(node)

    def _handle_if(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str, str]:
        condition = self._condition_code(tokens, "if")
        self._emit(f"if {condition}:", line_number, depth, comment)
        return "if", "if"

    def _handle_elseif(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str, str]:
        condition = self._condition_code(tokens, "elseif")
        self._emit(f"elif {condition}:", line_number, depth, comment)
        return "if", "elseif"

    def _handle_else(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str, str]:
        if len(tokens) > 1:
            extra = tokens[1]
            if extra.kind == NAME and extra.value == "if":
                self._error(
                    "Use 'elseif' instead of 'else if'.",
                    extra.line,
                    extra.column,
                    hint="Put the next condition on one line: elseif score > 10:",
                )
            self._error(
                "else doesn't take a condition or a value.",
                extra.line,
                extra.column,
                hint="Use elseif for another condition, or remove the extra text.",
            )
        self._emit("else:", line_number, depth, comment)
        return "if", "else"

    def _handle_while(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str, str]:
        condition = self._condition_code(tokens, "while")
        self._emit(f"while {condition}:", line_number, depth, comment)
        return "loop", "while"


    # -- loops ------------------------------------------------------------

    def _handle_repeat(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str, str]:
        if len(tokens) < 3 or tokens[-1].kind != NAME or tokens[-1].value != "times":
            self._error(
                "repeat needs a count and the word 'times'.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: repeat 5 times:",
            )

        count_tokens = tokens[1:-1]
        if not count_tokens:
            self._error(
                "repeat needs a count before 'times'.",
                tokens[-1].line,
                tokens[-1].column,
                hint="Try: repeat 5 times:",
            )

        count_node = self._parse_expression(
            count_tokens,
            count_tokens[0].line,
            count_tokens[0].column,
            "a repeat count",
        )
        count = self.generator.generate(count_node)

        self.repeat_counter += 1
        counter_name = f"__ez_repeat_{self.repeat_counter}"
        self._emit(
            f"for {counter_name} in ez_repeat({count}):",
            line_number,
            depth,
            comment,
        )
        return "loop", "repeat"

    def _handle_for_each(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str, str]:
        if len(tokens) < 2 or tokens[1].kind != NAME or tokens[1].value != "each":
            self._error(
                "for needs 'each' after it.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: for each item in items:",
            )

        if len(tokens) < 3 or tokens[2].kind != NAME:
            self._error(
                "for each needs a variable name.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: for each item in items:",
            )

        variable_token = tokens[2]
        if (
            len(tokens) < 4
            or tokens[3].kind != NAME
            or tokens[3].value != "in"
        ):
            self._error(
                "for each needs 'in' after the variable name.",
                variable_token.line,
                variable_token.column + len(variable_token.value),
                hint="Try: for each item in items:",
            )

        expression_tokens = tokens[4:]
        if not expression_tokens:
            self._error(
                "for each needs a list or text after 'in'.",
                tokens[3].line,
                tokens[3].column,
                hint="Try: for each item in items:",
            )

        self._register_binding(
            variable_token.value,
            variable_token.line,
            variable_token.column,
        )

        iterable = self._parse_expression(
            expression_tokens,
            expression_tokens[0].line,
            expression_tokens[0].column,
            "a list or text after 'in'",
        )
        iterable_code = self.generator.generate(iterable)

        self._emit(
            f"for {variable_token.value} in {iterable_code}:",
            line_number,
            depth,
            comment,
        )
        return "loop", "for"


    # -- functions --------------------------------------------------------

    def _handle_function(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[str, str]:
        if len(tokens) < 2 or tokens[1].kind != NAME:
            self._error(
                "function needs a name after it.",
                tokens[0].line,
                tokens[0].column,
                hint="Try: function greet(name):",
            )

        name_token = tokens[1]
        if (
            len(tokens) < 3
            or tokens[2].kind != SYMBOL
            or tokens[2].value != "("
        ):
            self._error(
                "function needs '(' after the function name.",
                name_token.line,
                name_token.column + len(name_token.value),
                hint="Try: function greet(name):",
            )

        close_index: int | None = None
        paren_depth = 0
        for index in range(2, len(tokens)):
            if tokens[index].kind == SYMBOL and tokens[index].value == "(":
                paren_depth += 1
            elif tokens[index].kind == SYMBOL and tokens[index].value == ")":
                paren_depth -= 1
                if paren_depth == 0:
                    close_index = index
                    break

        if close_index is None:
            self._error(
                "This function signature is missing its closing ')'.",
                tokens[2].line,
                tokens[2].column,
                hint="Try: function greet(name):",
            )
        if close_index != len(tokens) - 1:
            extra = tokens[close_index + 1]
            self._error(
                "Nothing can follow the function parameters.",
                extra.line,
                extra.column,
                hint="Remove the extra text after ')'; the ':' belongs immediately after it.",
            )

        parameter_tokens = tokens[3:close_index]
        segments = self._split_top_level_commas(parameter_tokens)
        parameter_names: list[str] = []
        parameter_tokens_by_name: list[Token] = []
        signature_parts: list[str] = []
        seen_parameters: set[str] = set()
        seen_default = False

        for index, segment in enumerate(segments):
            if not segment:
                # A trailing comma is friendly; a hole in the middle is not.
                if index == len(segments) - 1:
                    continue
                self._error(
                    "Expected a parameter between the commas.",
                    tokens[2].line,
                    tokens[2].column,
                    hint="Try: function greet(first, last):",
                )

            first = segment[0]
            if first.kind != NAME:
                self._error(
                    "Function parameters must start with a plain name.",
                    first.line,
                    first.column,
                    hint="Try: function greet(name, greeting = \"Hello\"):",
                )

            name = first.value
            if name in seen_parameters:
                self._error(
                    f"The parameter '{name}' is listed twice.",
                    first.line,
                    first.column,
                    hint="Give each parameter a different name.",
                )
            seen_parameters.add(name)
            parameter_names.append(name)
            parameter_tokens_by_name.append(first)

            if len(segment) == 1:
                if seen_default:
                    self._error(
                        "Required parameters must come before parameters with defaults.",
                        first.line,
                        first.column,
                        hint="Move this parameter before the first default value.",
                    )
                signature_parts.append(name)
                continue

            equals = segment[1]
            if equals.kind != SYMBOL or equals.value != "=":
                self._error(
                    "Expected '=' or ',' after the parameter name.",
                    equals.line,
                    equals.column,
                    hint="Try: function greet(name, greeting = \"Hello\"):",
                )

            default_tokens = segment[2:]
            if not default_tokens:
                self._error(
                    "Expected a default value after '='.",
                    equals.line,
                    equals.column,
                    hint="Try: function greet(name, greeting = \"Hello\"):",
                )

            default_node = self._parse_expression(
                default_tokens,
                default_tokens[0].line,
                default_tokens[0].column,
                f"a default value for '{name}'",
            )
            default_code = self.generator.generate(default_node)
            signature_parts.append(f"{name}={default_code}")
            seen_default = True

        name = name_token.value
        self._register_binding(name, name_token.line, name_token.column)
        for parameter_name, parameter_token in zip(
            parameter_names, parameter_tokens_by_name
        ):
            self._register_binding(
                parameter_name,
                parameter_token.line,
                parameter_token.column,
            )

        signature = ", ".join(signature_parts)
        self._emit(f"def {name}({signature}):", line_number, depth, comment)
        return "function", "function"


    # -- returning and loop shortcuts ------------------------------------

    def _handle_give_back(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
    ) -> tuple[None, None]:
        if (
            len(tokens) < 2
            or tokens[1].kind != NAME
            or tokens[1].value != "back"
        ):
            self._error(
                "give must be followed by back.",
                tokens[0].line,
                tokens[0].column,
                hint="Use 'give back value' to return a value, or just 'give back'.",
            )

        if "function" not in self.block_stack:
            self._error(
                "give back can only be used inside a function.",
                tokens[0].line,
                tokens[0].column,
                hint="Define a function with 'function name(...)' and put give back inside it.",
            )

        if len(tokens) == 2:
            self._emit("return", line_number, depth, comment)
            return None, None

        value_tokens = tokens[2:]
        value_node = self._parse_expression(
            value_tokens,
            value_tokens[0].line,
            value_tokens[0].column,
            "a value after 'give back'",
        )
        self._emit(
            "return " + self.generator.generate(value_node),
            line_number,
            depth,
            comment,
        )
        return None, None

    def _handle_loop_jump(
        self,
        tokens: list[Token],
        depth: int,
        line_number: int,
        comment: str | None,
        word: str,
        python_word: str,
    ) -> tuple[None, None]:
        if len(tokens) > 1:
            extra = tokens[1]
            self._error(
                f"'{word}' doesn't take anything after it.",
                extra.line,
                extra.column,
                hint=f"Just write '{word}' on its own line.",
            )

        if "loop" not in self.block_stack:
            self._error(
                f"'{word}' can only be used inside a loop.",
                tokens[0].line,
                tokens[0].column,
                hint="Put it inside a repeat, while, or for each block.",
            )

        self._emit(python_word, line_number, depth, comment)
        return None, None

