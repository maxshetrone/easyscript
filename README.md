> **A quick note about EasyScript**
>
> EasyScript was fully coded with AI. I made it because I've always had trouble
> coding in other languages like Python, HTML, JavaScript, and others, and I just
> wanted a really easy language I could use to build some projects. It's meant
> for fun and learning, and it's not recommended for important or big projects -
> please use a more established language when reliability matters.

# EasyScript

![EasyScript version](https://img.shields.io/badge/version-1.3.0-7c3aed)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
[![License](https://img.shields.io/badge/license-source--available-orange)](LICENSE)

> A small, friendly programming language that transpiles to Python.

EasyScript (`.ez`) is a readable, indentation-based language for learning and
small projects. It borrows the friendly parts of Python and Lua: `:` ends block
headers, indentation closes blocks, `//` starts comments, conditions use `is`,
`is not`, `and` and `or`, and built-in commands keep simple programs short.

```ez
say "Hello, world!"

set name = ask "What's your name? "
if name is not "":
    say "Nice to meet you, {name}!"
```

## Why EasyScript?

- **Readable by design** - no semicolons, no `end` keywords, and explicit block
  headers.
- **Friendly errors** - runtime and translation errors point back to the `.ez`
  file, line and source line.
- **Small language, complete projects** - variables, constants, lists,
  functions, imports, loops, text interpolation and 49 built-in commands.
- **Desktop GUIs with HTML/CSS** - build a real desktop window using `ui_*`
  commands, a polished default theme, inputs and button events.
- **Standalone Windows builds** - package a program as an `.exe` with
  PyInstaller, either as one file or a folder containing its files.
- **VS Code support** - syntax highlighting, indentation rules and snippets for
  the whole language.

## Quick start

From the repository root:

```powershell
python engine/easyscript.py engine/tests/test.ez
```

Or, if the `ez` command is on your PATH:

```powershell
ez engine/tests/test.ez
```

Useful options:

```powershell
python engine/easyscript.py engine/tests/test.ez --show-python
python engine/easyscript.py engine/tests/test.ez --seed 1
python engine/easyscript.py engine/tests/test.ez --debug
```

`--show-python` prints the generated Python, `--seed` makes random results
repeatable, and `--debug` adds traceback details when investigating a problem.

## Example game

The showcase script `engine/tests/test.ez` is a small Number Oracle guessing
game. It demonstrates imports, constants, lists, nested functions, loops,
default parameters, input validation, colour and replayable rounds.

## A taste of the language

```ez
constant GREETING = "Hello"

function greet(name):
    say "{GREETING}, {name}!"

set name = ask "Name: "
greet(name)

set scores = [3, 8, 5]
sort(scores)
say "Best score: {scores[-1]}"
```

The language supports nested functions, default parameters, multi-line
expressions, imports, `global`, lists and backtick raw text. The full syntax and
command reference is in [`engine/SYNTAX.md`](engine/SYNTAX.md).

If the syntax is not the hard part and you are not sure how to turn an idea
into steps, read [`engine/LOGIC.md`](engine/LOGIC.md). It walks through the
`show_guesses` function from the example game and gives reusable patterns for
guards, loops, counters, searches and building lists.

## What's new in 1.3?

- **Native desktop GUI windows** using WebView2 through the optional
  `pywebview` bridge, with a chromeless Edge/Chrome app-window fallback.
- **`ez build`** packaging for Windows `.exe` files, including `--onefile`,
  `--onedir`/`--folder`, `--windowed`, `--icon` and `--include`.
- Updated GUI documentation, build guide and VS Code extension 1.3.0.

## Desktop GUIs

EasyScript GUIs are local HTML/CSS apps described with friendly `ui_*`
commands. `gui_start` opens them in a desktop window; no external web server or
GUI toolkit is needed.

```powershell
python engine/easyscript.py engine/tests/gui_demo.ez
```

If `ez` is available:

```powershell
ez engine/tests/gui_demo.ez
```

A minimal GUI:

```ez
set clicks = 0

function page():
    ui_heading("Counter")
    ui_text("Clicks: " + text(clicks))
    ui_button("Add one", "add")

function on_event(action):
    global clicks
    if action is "add":
        set clicks = clicks + 1

gui_start("Counter", page, on_event)
```

The default `window="auto"` mode uses WebView2 through the optional
`pywebview` bridge. Install it once with:

```powershell
python -m pip install -r engine/requirements-desktop.txt
```

Without `pywebview`, the GUI uses a chromeless Edge/Chrome app window. Pass
`window="browser"` as the final `gui_start` argument to use a normal browser
tab, or `window="none"` to print the URL and serve without opening a window.
See [`engine/SYNTAX.md`](engine/SYNTAX.md) for the complete `gui_start`,
`ui_*`, CSS and event documentation.

## Build a standalone `.exe`

Install the build dependency, then package a program:

```powershell
python -m pip install -r engine/requirements-build.txt
python engine/easyscript.py build engine/tests/gui_demo.ez --windowed
```

The default `--onefile` mode creates one self-contained executable. For a
folder containing the executable, bundled `.ez` files and data files:

```powershell
python engine/easyscript.py build engine/tests/gui_demo.ez --onedir --windowed --name EasyGuiDemo
```

Result:

```text
dist/
    EasyGuiDemo/
        EasyGuiDemo.exe
        program/
        data/
        _internal/
```

Useful build options include `--folder` (the same as `--onedir`), `--icon`,
`--include PATH`, and `--dry-run`. See
[`engine/BUILDING.md`](engine/BUILDING.md) for the complete guide and build
limitations.

## Project structure

```text
engine/
    easyscript.py          command-line runner
    language_spec.py       keywords, built-in names and version
    lexer.py               source -> tokens
    logical_lines.py       multi-line statement assembly
    expressions.py         expression parser
    transpiler.py          EasyScript -> Python
    modules.py             import graph loader
    standard_library.py    core built-in commands
    gui.py                 desktop GUI window, page builder and theme
    build.py               standalone .exe packaging
    errors.py              friendly source-located errors
    requirements-build.txt PyInstaller build dependency
    requirements-desktop.txt optional native-window dependency
    SYNTAX.md              complete language and command reference
    LOGIC.md               beginner guide for planning and debugging logic
    BUILDING.md            .exe build guide
    tests/
        test.ez            The Number Oracle game
        gui_demo.ez        desktop GUI example
        oracle_style.ez    imported game helpers

vscode-extension/
    package.json
    language-configuration.json
    syntaxes/
    snippets/
    README.md              local VS Code installation guide

.gitignore
LICENSE
README.md
```

## Requirements

- **Python 3.10+** for the core language and runner.
- No third-party packages are required for normal console scripts.
- **`pywebview`** is optional and enables the embedded native GUI window.
- **PyInstaller** is required only for `ez build` / `.exe` packaging.
- `.exe` builds target Windows; the language and GUI also run from source on
  other platforms.

## VS Code support

`vscode-extension/` contains a local extension with syntax highlighting,
indentation rules, bracket and quote handling, comments, raw-text support and
snippets for blocks, imports, GUI structure and all built-in commands. It is
not required to run EasyScript. See
[`vscode-extension/README.md`](vscode-extension/README.md) for installation
instructions.

## Documentation

- [Language and command reference](engine/SYNTAX.md)
- [Thinking through logic](engine/LOGIC.md)
- [Building a Windows executable](engine/BUILDING.md)
- [VS Code extension guide](vscode-extension/README.md)
- [License](LICENSE)

## Feedback

Issues, bug reports, and suggestions are welcome through the repository's
GitHub Issues page. When reporting a bug, include the `.ez` source, the command
you ran, and the full EasyScript error message if possible.

## License

EasyScript is **source-available**, not an OSI-approved open-source project.
You may download, edit and fork the source with attribution. Forks must keep
the license and original credit, clearly identify their changes, and must not
present the original project as their own work. See [`LICENSE`](LICENSE) for
the full terms.

