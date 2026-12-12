# EasyScript v1.3 — Syntax & Command Reference

EasyScript (`.ez`) is a small, friendly language that reads like natural code.
It borrows the best parts of Python and Lua:

* A `:` finishes a block header, and **indentation** closes the block — there is no `end`.
* `//` starts a comment.
* Expressions can continue across lines inside `(...)`/`[...]`, or after a trailing binary operator.
* Text can be interpolated with `{...}`; backtick raw text keeps braces literal.
* Conditions use words such as `is`, `is not`, `and`, `or` and `not`.
* Files can import other `.ez` files, and functions can contain nested functions.
* Desktop GUIs use real HTML/CSS with `ui_*` commands and `gui_start`.
* `ez build` can package a finished Windows `.exe`.
* The engine translates the whole file to Python, then runs it.

The little showcase game is [`test.ez`](tests/test.ez), with its imported helper
[`oracle_style.ez`](tests/oracle_style.ez). The desktop-GUI example is
[`gui_demo.ez`](tests/gui_demo.ez). The engine files start at
[`easyscript.py`](easyscript.py), and packaging details are in
[`BUILDING.md`](BUILDING.md). For a beginner-friendly guide to turning an idea
into logic, see [`LOGIC.md`](LOGIC.md).

**Contents:** [Quick start](#quick-start) ·
[Indentation](#indentation-and-blocks) · [Values](#values) ·
[Variables & constants](#variables-and-constants) ·
[Imports](#imports) · [Multi-line expressions](#multi-line-expressions) ·
[Console & input](#console-output-and-input) · [Operators](#operators) ·
[Conditionals](#conditionals) · [Loops](#loops) · [Functions](#functions) ·
[Thinking through logic](LOGIC.md) ·
[Desktop GUIs](#desktop-guis) ·
[Lists](#lists-and-indexing) ·
[Built-in commands](#built-in-command-reference) ·
[Building a Windows `.exe`](#building-a-windows-exe) ·
[Keywords](#keyword-reference) ·
[Engine tour](#how-the-engine-is-organised-for-curious-learners)

---

## Quick start

With `ez` on your PATH:

```powershell
ez engine/tests/test.ez
ez engine/tests/test.ez --show-python
ez engine/tests/test.ez --seed 42
ez engine/tests/gui_demo.ez
ez build engine/tests/gui_demo.ez --onedir
```

From inside the `engine` folder:

```powershell
ez test.ez
python easyscript.py test.ez
```

Command-line options:

| Option | Meaning |
| --- | --- |
| `--show-python` | Print the generated Python for every imported module and the main file, then exit. |
| `--seed N` | Seed `random`, `chance`, `pick` and `shuffle` for repeatable runs. |
| `--debug` | Show extra Python traceback information if the engine or a program fails. |
| `--version` | Print the EasyScript version. |
| `ez build ...` | Validate and package a program as a Windows `.exe`; see [BUILDING.md](BUILDING.md). |

EasyScript files are UTF-8 text and should end in `.ez`. The engine needs
Python 3.10 or newer.

---

## The absolute basics

```easyscript
// This is a comment.
say "Hello, world!"   // This is an inline comment.
```

Rules:

* One logical statement per line; a bracketed or trailing-operator expression
  may continue onto further lines.
* No semicolons.
* Strings and raw backtick text live on one line.
* Names and keywords are **case-sensitive**.
* Blank lines are ignored.
* Every block header ends with `:`. There is no `end`, `then` or `do`.

---

## Indentation and blocks

A block header ends in `:` and is followed by **at least one indented line**:

```easyscript
if score > 10:
    say "You win!"
    say "Great job."
say "This line is outside the if."
```

* Use spaces, not tabs, for indentation.
* Four spaces per level is recommended; any consistent width works.
* A block ends when the indentation returns to an outer level.
* `elseif` and `else` line up with the `if` they belong to.
* Groups of `elseif`/`else` must come directly after the previous block.
* Empty blocks are not allowed.
* Continuation lines inside a multi-line expression are not block
  indentation; their leading whitespace is ignored.

A chain of conditionals:

```easyscript
if lives is 0:
    say "Game over"
elseif lives is 1:
    say "Last life!"
else:
    say "Keep going"
```

---

## Values

### Numbers

```easyscript
set whole = 42
set price = 3.5
set negative = -8
set big = 2 ** 10
```

Numbers are whole numbers or decimals. `**` means "to the power of".
Division uses `/` and produces a decimal; very clean whole results still print
without a trailing `.0` (for example `10 / 2` displays as `5`).

### Text

Single and double quotes both work:

```easyscript
set first = "Ada"
set second = 'Grace'
```

Supported escapes:

| Escape | Result |
| --- | --- |
| `\n` | new line |
| `\t` | tab |
| `\r` | carriage return |
| `\0` | null character |
| `\\` | one backslash |
| `\"` | a double quote |
| `\'` | a single quote |

### Text interpolation

Put an expression inside `{ }` to insert its display value:

```easyscript
set name = "Ada"
set score = 12
say "Hello, {name}! Your score is {score}."
say "Next score: {score + 1}"
say "Warmest colour: {upper('red')}"
```

Literal braces:

```easyscript
say "Use {{ and }} for literal braces."
```

Interpolation uses the same expression rules as the rest of the language.
Use the other quote style inside an interpolation when it is convenient:
`"That is {upper('cool')}"`. Comments cannot appear inside `{ }`.

### Raw text

Backticks make literal **raw text**. Nothing inside is interpolated, and
backslashes are kept as typed:

```easyscript
set css = `.card { color: #fff; }`
set html = `<span class="badge">{not a variable}</span>`
say css
```

Raw text is especially useful for CSS and HTML in a [GUI](#desktop-guis). It is
still single-line text, and it cannot contain another backtick. Use normal
quotes when you do want `{interpolation}` or escapes.

### Booleans and nothing

```easyscript
set ready = true
set finished = false
set empty = nothing
```

`true`, `false` and `nothing` are lowercase. `nothing` is EasyScript's "no
value" value.

### Lists

```easyscript
set colours = ["red", "green", "blue"]
set mixed = [1, "two", true, [3, 4]]
set empty = []
```

Trailing commas are allowed:

```easyscript
set numbers = [1, 2, 3,]
```

Lists can span several lines while the square bracket is open:

```easyscript
set colours = [
    "red",
    "green",
    "blue",
]
```

A list can be displayed directly:

```easyscript
say colours   // ["red", "green", "blue"]
```

---

## Variables and constants

### Variables

`set` creates a variable or changes an existing one:

```easyscript
set score = 0
set score = score + 10
set player = "Ada"
set items = ["first"]
set items[0] = "changed"
```

* `set` is the only assignment keyword.
* Assignment targets are plain names or indexed list items such as
  `items[0]` or `grid[1][2]`.
* At the top level, variables are global to the script.
* Inside a function, variables are local to that function (see
  [Functions](#functions)).
* You can update a list item with `set list[index] = value`.

### Constants

```easyscript
constant MAX_LIVES = 3
constant TITLE = "The Number Oracle"
```

Rules for v1.3 constants:

* Declared only at the **top level** (column 1).
* Use the `constant` keyword, not `set`.
* Cannot be changed or re-declared.
* Their names are unique: a constant name can't also be a variable,
  function, parameter or loop variable name anywhere in the script.
* Functions can read global constants.
* `set CONSTANT[0] = ...` is rejected. Treat constant lists as read-only,
  although list-changing commands such as `push` and `sort` can still modify
  a list that was assigned to a constant — a deliberate caveat.

### Names

A name:

* starts with a letter or underscore;
* continues with letters, digits or underscores;
* uses ASCII letters and digits;
* cannot be a keyword or a built-in command name;
* cannot start with `ez_` or `__` (reserved for the engine).

Constants are commonly written in `UPPER_CASE`, but that is a convention, not
a rule.

---

## Imports

Put imports at the **top of a file**, before every other statement:

```easyscript
// helpers.ez
function greet(name, greeting = "Hello"):
    say "{greeting}, {name}!"
```

```easyscript
// main.ez
import "helpers.ez"

greet("Ada")
greet("Grace", "Welcome")
```

Import rules:

* The path is text pointing to a `.ez` file; the extension is required.
* Relative paths are resolved from the **importing file's folder**, not the
  current terminal folder.
* Absolute paths are allowed.
* Imported files may import other files.
* Every imported file runs **once**, before the file that imports it, even if
  several files import it. Apart from that dependency rule, modules run in
  import order; a module's top-level code can only use names defined by files
  that have already run.
* Imports must be at the top level (column 1) and come before all other
  statements.
* A circular import is reported with the import chain.
* The top-level code of an imported module runs when it is imported. A module
  that only defines functions and constants therefore has no visible effect.
* Imports share the same global namespace as the importer. Give top-level
  functions, constants and variables unique names across modules.
* Constants are protected within their own file; avoid reusing an imported
  constant's name for a variable in another file.

An import error points at the actual importing line and file, even when the
problem is several modules deep.

---

## Multi-line expressions

An expression can continue onto further physical lines in two ways.

### 1. Keep a `(` or `[` open

```easyscript
set total = (
    1 +
    2 +
    3
)
say total

set names = [
    "Ada",
    "Grace",
    "Alan",
]
```

### 2. End a line with a binary operator

```easyscript
set total = 1 +
    2 +
    3
```

Continuation operators are the normal binary ones — for example `+`, `-`,
`*`, `/`, `%`, `**`, `=`, `<`, `>`, `<=`, `>=`, `and`, `or`, `is`, `in` and
`not`. A line ending in one of them clearly expects more.

More rules:

* Leading indentation on continuation lines is ignored; only the first line of
  a statement decides its block level.
* Blank lines and comment-only lines are allowed inside a continued
  expression.
* Strings themselves are still single-line.
* A block header can be multi-line too, but its final line must end with `:`:

```easyscript
if (
    score > 10 and
    score < 20
):
    say "In range"
```

```easyscript
function greet(
    name,
    greeting = "Hello",
):
    say "{greeting}, {name}!"
```

* The continuation ends when all brackets are closed and the last token is not
  a waiting binary operator.

---

## Console output and input

### say

`say` writes one line. Separate values with commas; they are joined by one
space. With no values it prints a blank line.

```easyscript
say "Hello!"
say "Score:", score, "of", MAX_SCORE
say                      // blank line
say "Ready? {answer}"
```

EasyScript displays values naturally:

* booleans as `true` / `false`
* `nothing` as `nothing`
* lists with square brackets and quoted text, such as `["red", 2, true]`
* whole-number decimals without a pointless `.0`

### ask

`ask` is an expression that reads one line of text from the user. The prompt
is optional:

```easyscript
set name = ask "What's your name? "
set anything = ask
set answer = ask ("Hello " + name + ", ready? ")
set silent = ask()
```

The prompt is printed exactly as written. Add a space at the end of a prompt
if you want one between the question and the typed answer.

`ask` always returns text. Convert it with `number(...)`, or let
`ask_number` validate it for you:

```easyscript
set age = ask_number("How old are you? ")
set again = ask_yes_no("Play again? ")
```

`ask_number` keeps asking until the answer is numeric. `ask_yes_no` keeps
asking until the answer is `y`, `yes`, `n` or `no`.

---

## Operators

### Arithmetic

```easyscript
set x = 7 + 3       // 10
set y = 7 - 3       // 4
set z = 7 * 3       // 21
set q = 7 / 3       // 2.33333333333 (displayed)
set r = 7 % 3       // 1
set p = 2 ** 5      // 32
set n = -x          // unary minus
```

`+` also joins text:

```easyscript
say "Hello, " + name + "!"
```

`*` can repeat text by a whole number (a handy side effect of text + maths):

```easyscript
say "-" * 20
```

### Comparisons

| Operator | Meaning |
| --- | --- |
| `is` | equal |
| `is not` | not equal |
| `<` | less than |
| `>` | greater than |
| `<=` | less than or equal |
| `>=` | greater than or equal |
| `in` | is inside a list / is part of text |
| `not in` | is not inside a list / is not part of text |

```easyscript
if answer is 7:
    say "Exactly right!"
if name is not "Bob":
    say "Hi, {name}!"
if guess in past_guesses:
    say "You tried that already."
if "ell" in "hello":
    say "Substring found!"
if score >= 10 and score <= 20:
    say "In range"
```

Important:

* Use `is` / `is not`, **not** `==` / `!=`.
* `is` compares values/contents, not object identity.
* Comparisons cannot be chained like `0 < x < 10`; write
  `x > 0 and x < 10`.

### Reasoning operators

```easyscript
if ready and not tired:
    say "Let's go!"
if raining or snowing:
    say "Stay inside."
if not finished:
    say "Keep working."
```

Precedence, from loosest to tightest:

1. `or`
2. `and`
3. `not` (prefix)
4. comparisons (`is`, `<`, `in`, ...)
5. `+`, `-`
6. `*`, `/`, `%`
7. `**`
8. unary `-`
9. calls and indexes

Parentheses are always welcome:

```easyscript
if (score > 10 and score < 20) or bonus is 100:
    say "Nice score!"
```

### Truthiness

Conditions can be any value. The "false-like" values are:

* `false`
* `0` and `0.0`
* `""` (empty text)
* `[]` (empty list)
* `nothing`

Everything else is truthy. Most scripts use explicit comparisons for clarity.

---

## Conditionals

The keywords are `if`, `elseif` and `else`.

```easyscript
if temperature > 30:
    say "It's hot!"
elseif temperature > 20:
    say "Lovely weather."
elseif temperature > 10:
    say "Bring a jacket."
else:
    say "Brr!"
```

Rules:

* One `if` starts the chain.
* Any number of `elseif` branches may follow.
* One optional `else` may come last.
* `elseif` is one word. `elif` and `else if` are not supported.
* Every header ends with `:`. There is no `end`; indentation opens and closes
  each branch.
* Every branch needs at least one statement under it.

---

## Loops

### while

```easyscript
set fuel = 3
while fuel > 0:
    say "T-minus {fuel}"
    set fuel = fuel - 1
say "Liftoff!"
```

The condition is checked before every turn. If it starts false, the body never
runs.

### repeat N times

```easyscript
repeat 5 times:
    say "Clap!"

set total = 0
repeat 10 times:
    set total = total + 1
say "Total: {total}"
```

The count can be any expression that produces a whole number that is 0 or more.
A negative count is an error. `repeat` does not expose a turn counter; keep
your own counter with `set` if you need to know the current turn.

```easyscript
repeat 3 times:
    say "Hip hip hooray!"
```

### for each

```easyscript
for each colour in ["red", "green", "blue"]:
    say "I like {colour}."

set total = 0
for each value in [1, 2, 3, 4]:
    set total = total + value
say total
```

Text can also be looped over, one character at a time:

```easyscript
for each letter in "abc":
    say upper(letter)
```

Use `range(start, end)` for a sequence of numbers. Its end is included:

```easyscript
for each n in range(1, 5):
    say n          // 1, 2, 3, 4, 5
```

### stop and skip

`stop` leaves the nearest loop. `skip` jumps to the next turn.

```easyscript
set n = 0
while true:
    set n = n + 1
    if n is 2:
        skip
    if n is 5:
        stop
    say n          // 1, 3, 4
```

Both commands are only valid directly inside a loop (including inside an
`if` that is inside a loop).


---

## Functions

Define a function with `function`, then call it by name:

```easyscript
function greet(name):
    say "Hello, {name}!"

greet("Ada")
greet("Grace")
```

Use `give back` to return a value:

```easyscript
function add(a, b):
    give back a + b

set total = add(2, 3)
say total          // 5
```

### Default parameters

Parameters can have default values. Required parameters must come first:

```easyscript
function greet(name, greeting = "Hello"):
    say "{greeting}, {name}!"

greet("Ada")                 // Hello, Ada!
greet("Grace", "Welcome")    // Welcome, Grace!
```

Default values are evaluated when the function definition runs. Use a fresh
value or be aware that a mutable default such as `[]` is shared by later calls.
Calls are positional in v1.3; named arguments such as `greet(name = "Ada")`
are not supported.

```easyscript
function power(base, exponent = 2):
    give back base ** exponent

say power(5)       // 25
say power(2, 5)    // 32
```

### Nested functions

Functions can be defined inside other functions or inside a block. A nested
function can read variables from its enclosing function:

```easyscript
function welcome(name):
    function make_line():
        give back "Hello, " + name + "!"
    say make_line()

welcome("Ada")
```

A nested definition happens when execution reaches it. Nested functions still
use `give back` to return their own value. They cannot assign to an enclosing
function's local variable directly (there is no `nonlocal` keyword); return a
new value instead.

### Changing top-level state with global

`global` lets a function change a variable that belongs to the top level. List
the names once, near the top of the function, then use `set` normally:

```easyscript
set score = 0

function bump():
    global score
    set score = score + 1

bump()
bump()
say score          // 2
```

Several names can share one statement: `global score, lives`. The names must
already exist at the top level, and constants cannot be made global. `global`
only reaches **top-level** variables, not the local variables of an enclosing
function. It is especially useful for GUI event functions, which run after the
page has been drawn.

`give back` with no value returns `nothing` (like leaving the function
early):

```easyscript
function describe(score):
    if score < 0:
        say "That score is impossible!"
        give back
    say "Your score is {score}."
```

Functions can return lists, text, numbers, booleans or `nothing`:

```easyscript
function first_and_last(values):
    set pair = [values[0], values[-1]]
    give back pair
```

### Function rules

* Functions can be defined at the top level, inside another function, or
  inside a block. A nested function can read variables from the function that
  contains it.
* Parameter names must be unique within one signature. Function names can be
  reused in different scopes; defining a function with an existing name again
  replaces the previous definition at that point.
* A function must be defined before the code that calls it runs.
* `give back` is only valid inside a function.
* Parameters are separated by commas. Required parameters must come before
  parameters with default values. A trailing comma in the parameter list is
  accepted.
* Default values are evaluated when the function definition runs. Mutable
  defaults such as `[]` are shared between calls. Calls are positional; named
  arguments are not supported.
* Parameters and function names cannot use built-in command names.
* Functions have their own local variables. `set` inside a function does not
  change a same-named variable outside it.
* A nested function can read an enclosing function's local variables, but
  assigning one with `set` creates a new local in the nested function. There
  is no `nonlocal` keyword; return a value instead.
* If you assign a name anywhere in a function, that name is local for the
  whole function. To update something outside, use `global` for a top-level
  variable, or pass a value in and return the new value with `give back`.
* `global name` lets a function assign a top-level variable. It must appear
  before that name is used in the function. Constants cannot be made global.
* Constants are readable inside functions.
* Lists are shared references: a function can change a list it receives with
  commands such as `push`, `sort`, `insert` and `pop`. Numbers and text are
  copied.
* A function that falls off the end returns `nothing`.

Recursion is allowed:

```easyscript
function factorial(n):
    if n <= 1:
        give back 1
    give back n * factorial(n - 1)

say factorial(5)       // 120
```

A call is an expression, so it can be used anywhere a value is expected:

```easyscript
say add(1, 2)
set result = add(add(1, 2), 3)
```

A call on its own line is a statement:

```easyscript
sort(items)
greet("Ada")
```

If you know the syntax but are not sure how to turn an idea into a reliable
sequence of steps, the [Logic guide](LOGIC.md) is a slower walkthrough. It
reconstructs `show_guesses` from the example game and covers guard clauses,
accumulators, counters, searches, list building, input loops and debugging.

---

## Desktop GUIs

EasyScript GUIs are small local apps. They use **real HTML and CSS**, but you
describe them with friendly `ui_*` commands. A tiny web server is built in, so
there is no Tkinter or Qt code to configure. `gui_start` opens a desktop window
and keeps the script running until you use its Close button (or press Ctrl+C).

The default `window="auto"` uses the optional **pywebview** bridge (WebView2 on
Windows) for an embedded native window. If pywebview is not installed, the same
page opens in a chromeless Edge/Chrome app window. A normal browser tab is only
used as a fallback, or when you pass `window="browser"`.

Install the optional native bridge once:

```powershell
python -m pip install -r engine/requirements-desktop.txt
```

The complete example is [`tests/gui_demo.ez`](tests/gui_demo.ez).

### A first window

```easyscript
set clicks = 0

function page():
    ui_heading("Counter")
    ui_text("Clicks: " + text(clicks))
    ui_button("Add one", "add")
    ui_quit_button("Quit")

function on_event(action):
    global clicks
    if action is "add":
        set clicks = clicks + 1

gui_start("Counter", page, on_event)
```

`page` builds the page again for every request. `on_event` receives the action
name from whichever button was pressed. Use `global` for top-level state so the
new value is still there when the page is rebuilt.

### Text inputs

A text input sends all of its fields when any button is pressed. Read them with
`ui_value(name)` inside the event function:

```easyscript
set message = "Type a name."

function page():
    ui_heading("Greeter")
    ui_text(message)
    ui_input("name", "Your name", ui_value("name"))
    ui_button("Say hello", "greet")

function on_event(action):
    global message
    if action is "greet":
        set name = trim(ui_value("name"))
        if name is "":
            set message = "Type a name first."
        else:
            set message = "Hello, " + upper(name) + "!"

gui_start("Greeter", page, on_event)
```

Passing `ui_value("name")` back into `ui_input` keeps the text in the box after
the page refreshes. On the first load it is simply empty text.

### GUI commands

| Command | What it does |
| --- | --- |
| `gui_start(title, page, on_event)` | Opens the desktop GUI and serves it until closed. Extra optional arguments are described below. |
| `ui_heading(value, level = 1, class_name = "")` | Adds a heading. `level` is 1–6. |
| `ui_text(value, class_name = "")` | Adds a paragraph. New lines in the text are preserved. |
| `ui_button(label, action, class_name = "")` | Adds a button. Pressing it calls `on_event(action)`. |
| `ui_input(name, placeholder = "", value = "", class_name = "")` | Adds a text input. |
| `ui_value(name)` | Reads the submitted value of an input. Works in page and event functions. |
| `ui_divider(class_name = "")` | Adds a horizontal line. |
| `ui_raw(html)` | Adds trusted HTML directly. Use it for custom markup. |
| `ui_quit_button(label = "Close", class_name = "")` | Adds a button that stops the GUI. A small Close button is also added at the bottom of every page automatically. |

Every `ui_*` command is only valid while a GUI is drawing a page (or, for
`ui_value`, while handling its event).

### Styling with CSS

The default theme is polished and responsive. You can add your own CSS as the
fourth argument to `gui_start`. Use **backtick raw text**, because CSS braces
are not interpolation:

```easyscript
gui_start(
    "Styled window",
    page,
    on_event,
    `.ez-heading { color: #c4b5fd; } .ez-card { max-width: 560px; }`,
)
```

The generated HTML uses these stable class names:

| Class | Element |
| --- | --- |
| `.ez-card` | The main card/form that holds the page. |
| `.ez-heading` | Headings from `ui_heading`. |
| `.ez-text` | Paragraphs from `ui_text`. |
| `.ez-button` | Buttons from `ui_button`. |
| `.ez-input` | Text inputs from `ui_input`. |
| `.ez-divider` | Lines from `ui_divider`. |
| `.ez-footer` | The row containing the automatic Close button. |
| `.ez-close` | Close buttons. |

The `ui_heading`, `ui_text`, `ui_button`, `ui_input`, `ui_divider` and
`ui_quit_button` commands also accept an optional final `class_name` argument,
so you can target one widget without affecting the others:

```easyscript
ui_button("Danger", "delete", "danger")
```

```easyscript
gui_start(
    "Styled window",
    page,
    on_event,
    `.danger { background: #dc2626; }`,
)
```

CSS is plain text appended after the built-in theme, so your rules win when
they have the same specificity. The theme is dark by default; pass `"light"` as
the fifth argument for the light theme:

```easyscript
gui_start("Light window", page, on_event, ``, "light")
```

### gui_start options

```text
gui_start(title, page, on_event, css = "", theme = "dark",
          open_browser = true, port = 0, window = "auto")
```

| Argument | Meaning |
| --- | --- |
| `css` | Extra CSS text. Use backticks for literal braces. |
| `theme` | `"dark"` or `"light"`. |
| `open_browser` | Legacy switch for browser-style modes. `false` prints the local URL without opening a window (unless an explicit desktop `window` mode is requested). |
| `port` | `0` chooses a free port automatically. |
| `window` | `"auto"` (default), `"window"`/`"native"`, `"app"`, `"browser"` or `"none"`. |

Window modes:

| Mode | Behaviour |
| --- | --- |
| `"auto"` | Native embedded window when pywebview is available; otherwise a chromeless Edge/Chrome app window; normal browser as the last fallback. |
| `"window"` / `"native"` | Use the embedded native window. `"native"` requires pywebview; `"window"` falls back to an app window. |
| `"app"` | Chromeless Edge/Chrome window with no tabs or address bar. |
| `"browser"` | Open a normal browser tab. |
| `"none"` | Do not open anything; print the local URL and serve it. Handy for testing. |

The server listens only on `127.0.0.1` (your own computer). The page is a real
HTML form; pressing a button sends its action, runs your event function, then
rebuilds the page. Closing the window with the built-in button stops the server
and lets `gui_start` return, so any code after it can run.

For completely custom layout or markup, mix `ui_raw` with the regular commands:

```easyscript
function page():
    ui_raw(`<div class="badge">New</div>`)
    ui_text("The badge above is custom HTML.")
```

`ui_text` and the other text commands escape user text for safety. `ui_raw`
does **not** escape; only pass HTML that you wrote yourself.

Raw HTML can also wrap the regular commands when you want a custom layout:

```easyscript
function page():
    ui_raw(`<div class="row">`)
    ui_button("Yes", "yes")
    ui_button("No", "no")
    ui_raw(`</div>`)
```

With CSS such as `.row { display: flex; gap: 12px; }` and
`.row > * { flex: 1; }` the two buttons sit side by side. (Inside a normal
quoted EasyScript string, braces need doubling; backticks avoid that.)

GUI state is ordinary EasyScript state. Keep it in top-level variables and use
`global` inside `on_event`; the next page render sees the updated values. A
program serves one GUI at a time, and `gui_start` blocks until it is closed.

---

## Building a Windows `.exe`

The `ez build` command validates the program and packages it with PyInstaller:

```powershell
python -m pip install -r engine/requirements-build.txt
ez build engine/tests/gui_demo.ez
```

The default is a single self-contained `.exe` in `dist/`. Use `--onedir` (or
`--folder`) to get a folder containing the executable, the bundled `.ez` files
and a `data` folder:

```powershell
ez build engine/tests/gui_demo.ez --onedir --name EasyGuiDemo
ez build engine/tests/gui_demo.ez --windowed --icon app.ico
ez build engine/tests/gui_demo.ez --include sounds --include config.json
ez build engine/tests/gui_demo.ez --dry-run
```

`--windowed` hides the console for a GUI-only program. `--include` copies files
or folders into the program's `data/` folder. `--dry-run` checks the script and
imports without building. Builds include every imported `.ez` file; imports must
stay inside the main script's folder (subfolders are fine) and should use
relative paths in v1.3.

See [`BUILDING.md`](BUILDING.md) for the layout, PyInstaller notes, and the
optional `pywebview` native-window dependency.

---



## Lists and indexing

```easyscript
set colours = ["red", "green", "blue"]

say colours[0]         // red
say colours[1]         // green
say colours[-1]        // blue (negative indexes count from the end)

set colours[1] = "lime"
say colours            // ["red", "lime", "blue"]
```

Indexes:

* start at `0`;
* can be negative (`-1` is the last item);
* work on text as well as lists:

```easyscript
say "hello"[1]         // e
```

An out-of-range index is a runtime error.

Function calls and `say` also accept a trailing comma. This is optional
friendly punctuation and has no effect on the result.

### Membership

```easyscript
if "green" in colours:
    say "Green is here."
if "purple" not in colours:
    say "Purple is missing."
```

`in` returns true when a value is inside a list, or when a piece of text
appears inside another piece of text.

### List basics

```easyscript
set numbers = [1, 2, 3]
push(numbers, 4)
say length(numbers)    // 4
say pop(numbers)       // 4
say numbers            // [1, 2, 3]
```

The full list command set (`push`, `pop`, `insert`, `remove`, `sort`,
`reverse`, `shuffle`, `range`, `length`, `index_of`, etc.) is in the
[built-in command reference](#built-in-command-reference).


---

## Built-in command reference

Built-in command names are reserved. You cannot use them as variable,
function, parameter or loop-variable names. There are 49 commands: 40 core
commands plus 9 GUI commands.

In the signatures below, square brackets mean an optional argument. This is
documentation only — EasyScript itself does not use square brackets for
optional syntax.

### Console

| Command | What it does | Example |
| --- | --- | --- |
| `wait(seconds)` | Pauses for a real number of seconds. Decimals work. | `wait(0.5)` |
| `clear()` | Clears the terminal when it is a real terminal. Does nothing when output is redirected. | `clear()` |
| `quit()` / `quit(message)` | Stops the script immediately, optionally printing a goodbye message. Exits successfully. | `quit("Bye!")` |
| `ask_number(prompt)` | Asks until the answer is a number; returns that number. | `set n = ask_number("How many? ")` |
| `ask_yes_no(prompt)` | Asks until the answer is yes/no; returns `true` or `false`. Accepts `y`, `yes`, `n`, `no` in any letter case. | `set again = ask_yes_no("Again? ")` |

`ask_number("...")` returns a whole number when the input has no decimal point,
and a decimal otherwise. Invalid input gets a gentle retry message.

### Random and playful commands

| Command | What it does | Example |
| --- | --- | --- |
| `random(min, max)` | Random whole number between min and max, **inclusive**. | `random(1, 6)` |
| `chance(percent)` | `true` with the given percentage chance (0–100). | `chance(25)` |
| `pick(list)` / `pick(text)` | Picks one random item from a non-empty list, or one random character from text. | `pick(["red", "green"])` |
| `shuffle(list)` | Returns a **new** list with the items shuffled. The original list is unchanged. | `shuffle(cards)` |

Use `--seed N` on the command line to make these repeatable for testing.

### Text commands

| Command | What it does | Example |
| --- | --- | --- |
| `text(value)` | Turns any value into display text. | `text(42)` → `42` |
| `number(value)` | Turns numeric text into a number. Returns `nothing` when the text is not numeric. | `number("3.5")` → `3.5` |
| `is_number(value)` | `true` when the value is a number or numeric text. | `is_number("12")` → `true` |
| `upper(text)` | UPPERCASE text. | `upper("hi")` → `HI` |
| `lower(text)` | lowercase text. | `lower("HI")` → `hi` |
| `trim(text)` | Removes spaces/tabs/new lines from both ends. | `trim("  hi  ")` → `hi` |
| `replace(text, old, new)` | Replaces every occurrence of old text. | `replace("banana", "na", "NA")` |
| `split(text)` / `split(text, separator)` | Splits text into a list. With no separator it splits on whitespace. | `split("a,b", ",")` |
| `join(list)` / `join(list, separator)` | Joins a list into text. Values are displayed using `text`; the separator defaults to empty text. | `join(["a", "b"], "-")` |
| `starts_with(text, prefix)` | `true` when text begins with prefix. | `starts_with("hello", "he")` |
| `ends_with(text, suffix)` | `true` when text ends with suffix. | `ends_with("hello", "lo")` |
| `reverse(text)` / `reverse(list)` | Returns a reversed copy of text or a list. | `reverse("abc")` → `cba` |
| `length(text)` / `length(list)` | Counts characters or list items. | `length([1, 2])` → `2` |
| `index_of(collection, item)` | Finds an item in a list or a piece of text. Returns `-1` when not found. | `index_of("hello", "ll")` → `2` |
| `color(text, colour_name)` | Wraps text in terminal colour. Colours switch off automatically when output is redirected. | `color("Hi", "green")` |
| `bold(text)` | Makes text bold in a terminal. | `bold("Title")` |

Available `color` names:

`red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, `white`, `gray`, `grey`,
`bright_red`, `bright_green`, `bright_yellow`, `bright_blue`,
`bright_magenta`, `bright_cyan`.

You can force colour behaviour with the environment variable
`EASYSCRIPT_COLOR=always` or `EASYSCRIPT_COLOR=never`.

`split` with an empty separator is an error. `join` converts numbers and other
values to text automatically. `index_of` counts from 0.


### Maths commands

| Command | What it does | Example |
| --- | --- | --- |
| `abs(x)` | Distance from zero. | `abs(-4)` → `4` |
| `round(x)` / `round(x, places)` | Rounds to the given number of decimal places (default `0`). Halves round away from zero. | `round(2.675, 2)` → `2.68` |
| `floor(x)` | Rounds down to a whole number. | `floor(2.9)` → `2` |
| `ceil(x)` | Rounds up to a whole number. | `ceil(2.1)` → `3` |
| `sqrt(x)` | Square root. Negative inputs are an error. | `sqrt(16)` → `4` |
| `min(a, b)` | Smaller of two numbers. | `min(3, 5)` → `3` |
| `max(a, b)` | Larger of two numbers. | `max(3, 5)` → `5` |
| `sum(list)` | Adds all numbers in a list. | `sum([1, 2, 3])` → `6` |
| `range(start, end)` / `range(start, end, step)` | Makes a list of whole numbers from start to end, **including both ends**. | `range(1, 5)` → `[1, 2, 3, 4, 5]` |

`range(10, 1, -1)` counts down and includes both endpoints:

```easyscript
for each n in range(3, 1, -1):
    say n          // 3, 2, 1
```

The step cannot be zero. An enormous range (more than one million items) is
rejected politely.

### List commands

| Command | What it does | Example |
| --- | --- | --- |
| `push(list, value)` | Adds a value to the end. Returns the same list. | `push(items, "new")` |
| `pop(list)` | Removes and returns the last item. Empty lists are an error. | `set last = pop(items)` |
| `insert(list, index, value)` | Inserts at an index from `0` to `length(list)`. Returns the list. | `insert(items, 0, "first")` |
| `remove(list, value)` | Removes the first matching item. Returns `true` if it removed something, otherwise `false`. | `remove(items, "old")` |
| `sort(list)` | Sorts a list in place (smallest → largest, or A → Z) and returns it. | `sort(scores)` |
| `type_of(value)` | Returns a type name: `number`, `text`, `boolean`, `list`, `nothing`, `function`. | `type_of(42)` → `number` |

Mutating commands — `push`, `pop`, `insert`, `remove`, `sort` — change the list
you give them. `reverse`, `shuffle`, `split` and `range` return new values and
leave their inputs alone.

### GUI commands

These commands are only used while a GUI is running. See the
[Desktop GUIs](#desktop-guis) section for complete examples and styling tips.

| Command | What it does |
| --- | --- |
| `gui_start(title, page, on_event)` | Opens a local desktop GUI. Optional arguments: `css`, `theme`, `open_browser`, `port`, `window`. |
| `ui_heading(value, level = 1, class_name = "")` | Adds a heading. |
| `ui_text(value, class_name = "")` | Adds a paragraph. |
| `ui_button(label, action, class_name = "")` | Adds a button that calls the event function. |
| `ui_input(name, placeholder = "", value = "", class_name = "")` | Adds a text input. |
| `ui_value(name)` | Reads a submitted input value. |
| `ui_divider(class_name = "")` | Adds a divider line. |
| `ui_raw(html)` | Adds trusted raw HTML. |
| `ui_quit_button(label = "Close", class_name = "")` | Adds a button that closes the GUI. |


### Display details

`say` and interpolation use the same formatting:

```easyscript
say true                 // true
say nothing              // nothing
say [1, "two", false]    // [1, "two", false]
say 3.0                  // 3
say 3.25                 // 3.25
say "text"               // text
```

Numbers created by `text()` and interpolation display the same way.

---

## Keyword reference

Every keyword in EasyScript v1.3:

| Keyword | Role | Example |
| --- | --- | --- |
| `set` | Create or change a variable. | `set score = 0` |
| `constant` | Declare a top-level read-only value. | `constant MAX = 10` |
| `say` | Print a line. | `say "Hi"` |
| `ask` | Read text from the user (an expression). | `set name = ask "Name: "` |
| `import` | Load another `.ez` file at the top of the program. | `import "helpers.ez"` |
| `if` | Start a conditional block. | `if score > 10:` |
| `elseif` | Another condition in the same chain. | `elseif score > 5:` |
| `else` | Final branch of a conditional. | `else:` |
| `while` | Loop while a condition is true. | `while lives > 0:` |
| `repeat` | Counted loop header. | `repeat 3 times:` |
| `times` | Ends a `repeat` header before the `:`. | `repeat 5 times:` |
| `for` | Starts the list loop header. | `for each item in items:` |
| `each` | Follows `for` in the list loop. | `for each item in items:` |
| `in` | List loop separator / membership operator. | `for each x in xs:`, `x in xs` |
| `function` | Define a function, including a nested one. | `function greet(name):` |
| `give` | Starts a return, with `back`. | `give back value` |
| `back` | Completes `give back`. | `give back value` |
| `global` | Let a function change top-level variables. | `global score, lives` |
| `stop` | Leave the nearest loop. | `stop` |
| `skip` | Skip to the next loop turn. | `skip` |
| `true` | Boolean true. | `set ready = true` |
| `false` | Boolean false. | `set done = false` |
| `nothing` | The absence of a value. | `set x = nothing` |
| `and` | Both sides must be true. | `ready and rested` |
| `or` | At least one side must be true. | `hot or cold` |
| `not` | Negates a value or condition. | `not finished` |
| `is` | Equality comparison (with `not` it becomes inequality). | `score is 10`, `score is not 0` |


---

## Coming from other languages

These words/symbols are **not** EasyScript keywords, but the engine recognises
common mistakes and gives you a hint:

| If you write | EasyScript says |
| --- | --- |
| `end` | Blocks close automatically by indentation; remove `end`. |
| `elif` | Use `elseif`. |
| `var` / `let` | Use `set name = value`. |
| `const` | Use `constant NAME = value`. |
| `def` | Use `function name(...):`. |
| `return` | Use `give back value`. |
| `break` | Use `stop`. |
| `continue` | Use `skip`. |
| `print(...)` | Use `say ...`. |
| `input(...)` | Use `ask "prompt"`. |
| `==` / `!=` | Use `is` / `is not`. |
| `else if` | Use the one-word `elseif`. |
| a header with no `:` | Add `:` at the end of the header. |

Also not part of EasyScript v1.3:

* dictionaries / maps
* classes and objects
* `try` / `catch` / exceptions
* lambdas or anonymous functions
* named call arguments such as `greet(name = "Ada")`
* the `nonlocal` keyword
* semicolons separating statements
* block comments (only `//` line comments exist)
* `break` and `continue` (use `stop` and `skip`)
* `return` (use `give back`)

Imports, nested functions, default parameters, multi-line expressions, desktop
GUIs, `global` and backtick raw text are part of v1.3; see their sections above.

---

## Small complete example

```easyscript
// Guess the secret number.
constant SECRET = 7

function greet(name):
    say "Hi, {name}! The secret is between 1 and 10."

set name = ask "Name: "
greet(name)

set guess = 0
while guess is not SECRET:
    set guess = ask_number("Your guess: ")
    if guess < SECRET:
        say "Higher!"
    elseif guess > SECRET:
        say "Lower!"
    else:
        say "Exactly!"

say "Thanks for playing, {name}!"
```

---

## A few runtime notes

* `sort` requires a list of all numbers or all text; mixing them is an error.
* A missing `:` on a block header is a translation-time error.
* Import problems — a missing file, a wrong extension, a circular chain, or an
  import after other statements — are translation-time errors pointing at the
  import line.
* `pop` on an empty list, `sqrt(-1)`, `random(10, 1)` and similar impossible
  requests produce friendly runtime errors with a source line.
* Calling a function with the wrong number of arguments is a runtime error.
* An out-of-range index is a runtime error — remember that indexes start at 0
  and `-1` is the last item.
* `quit("message")` ends the script successfully (exit code 0); errors end
  with exit code 1.
* Input that ends unexpectedly produces a friendly "Input ended" error.
* Prompts are printed exactly; add a trailing space in your prompt if you want
  one after the question mark.
* A GUI is served only on `127.0.0.1`. `gui_start` prints its URL, opens a
  desktop window (or the selected `window` mode), and returns when the Close
  button (or Ctrl+C) stops it. Page and event errors are reported against the
  `.ez` file just like any other runtime error.

Errors include the file, line and sometimes column, the original source line,
and a hint. A translation-time error looks like this:

```text
EasyScript error in test.ez, line 1, column 20:
1 | set score = score +
  |                    ^
  Expected a value, but the line ended.
  hint: Add a value after the operator or open parenthesis.
```

A runtime error looks like this:

```text
EasyScript runtime error in test.ez, line 8:
8 | set result = 10 / 0
  You can't divide by zero.
  hint: Check the divisor before using / or %.
```

---

## How the engine is organised (for curious learners)

The engine is deliberately split into small files under `engine/`:

| File | Job |
| --- | --- |
| `easyscript.py` | Command-line entry point: loads the program graph, executes modules, and reports friendly errors. |
| `language_spec.py` | The vocabulary: reserved words, built-in names, name rules. |
| `lexer.py` | Breaks each physical line into tokens and strips `//` comments. |
| `logical_lines.py` | Groups physical lines into complete statements using brackets and trailing operators. |
| `expressions.py` | AST node classes and a precedence parser for maths, comparisons, calls, indexing and interpolation. |
| `modules.py` | Finds imports, resolves paths, detects cycles, and orders modules for execution. |
| `transpiler.py` | Line-by-line statement translation, indentation/block tracking, and Python code generation. |
| `standard_library.py` | The Python implementation of every core built-in command. |
| `gui.py` | The desktop/app window client, HTML/CSS page builder, and default theme. |
| `build.py` | Validates a program and packages it with PyInstaller. |
| `errors.py` | Friendly error objects and source-location formatting. |

The pipeline is:

```text
.ez source
   ↓ lexer.py
physical-line tokens
   ↓ logical_lines.py
complete statements (possibly multi-line)
   ↓ expressions.py
expression trees
   ↓ transpiler.py
Python source
   ↓ modules.py + easyscript.py
import graph compiled and executed in dependency order
```

A GUI script goes through the same pipeline. At runtime, `gui_start` in
[`gui.py`](gui.py) serves a local HTML page and calls the page/event functions
as requests arrive. The default mode displays that page in an embedded desktop
window when pywebview is available.

The build command is separate from the transpiler. It first runs the same
transpiler/import checks as a normal run, then stages the `.ez` files and asks
PyInstaller to bundle Python, the engine, and those files. The generated
executable starts at [`build.py`](build.py)'s tiny launcher, which enters
`easyscript.py` with the staged main script.

Every generated Python line keeps a link back to the `.ez` line that created
it. That is how runtime errors can still show the original EasyScript line,
even when the error happens in an imported module. The generated program runs
with Python's normal built-ins hidden, so it can only use EasyScript's own
names and commands.

Use `ez test.ez --show-python` to see the bridge between the two languages.
The output is for learning, not for editing — the `ez_*` helper names are
supplied by the EasyScript runtime.

---

## Quick keyword index

**Declarations:** `set`, `constant`

**Imports:** `import`

**Input/output:** `say`, `ask`

**Conditionals:** `if`, `elseif`, `else`

**Loops:** `while`, `repeat`, `times`, `for`, `each`, `in`, `stop`, `skip`

**Functions:** `function`, `give`, `back`

**Values:** `true`, `false`, `nothing`

**Logic:** `and`, `or`, `not`, `is`

**Operators:** `+`, `-`, `*`, `/`, `%`, `**`, `<`, `>`, `<=`, `>=`,
`in`, `not in`

**Comments:** `//`

