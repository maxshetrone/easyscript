# EasyScript (`.ez`)

EasyScript is a small, readable programming language that transpiles to
Python. It is designed as a playful learning language: `:` ends block headers,
indentation closes blocks, `//` starts comments, conditions use `is`, `is not`,
`and` and `or`, and friendly commands make small projects quick to build.

Version 1.3 adds native desktop GUI windows, a `global`-powered GUI event
model, and `ez build` packaging for standalone Windows executables. Version 1.2
added browser GUIs with real HTML/CSS, the `global` keyword, and backtick raw
text for CSS/HTML. Version 1.1 added imports, nested functions, default
parameters, multi-line expressions and required block-header colons.

## What's here

```text
engine/
    easyscript.py          CLI: translate and run a .ez file
    lexer.py               source -> tokens
    logical_lines.py       physical lines -> complete multi-line statements
    expressions.py         expression AST + parser
    transpiler.py          statements, indentation, Python generation
    modules.py             import graph loading and module ordering
    standard_library.py    all 40 core built-in commands
    gui.py                 desktop window/client, HTML page builder and theme
    build.py               .exe packaging with PyInstaller
    requirements-build.txt PyInstaller build dependency
    requirements-desktop.txt optional native-window dependency
    language_spec.py       keywords, built-in names, naming rules
    errors.py              friendly source-located errors
    SYNTAX.md              full cheat sheet and command reference
    BUILDING.md            standalone .exe build guide
    test.ez                The Number Oracle guessing game
    oracle_style.ez        imported presentation helpers for the game
    gui_demo.ez            desktop GUI example

vscode-extension/
    package.json
    language-configuration.json
    syntaxes/easyscript.tmLanguage.json
    snippets/easyscript.code-snippets
    README.md              exact local installation instructions
```

## Run the showcase game

If `ez` is on your PATH:

```powershell
ez engine/test.ez
```

From inside `engine/`:

```powershell
cd engine
ez test.ez
# or: python easyscript.py test.ez
```

Useful options:

```powershell
ez engine/test.ez --show-python   # inspect every generated Python module
ez engine/test.ez --seed 1        # repeatable random numbers
ez engine/test.ez --debug         # extra traceback details on errors
```

The game supports colour, pauses, numeric input validation, a replay loop,
best-score tracking and a little oracle-themed flavour. It uses imports,
variables, constants, lists, nested functions, default parameters, `while`,
`repeat N times`, `for each`, multi-line conditions, interpolation,
input/output and many standard-library commands.

## Run the GUI example

```powershell
ez engine/gui_demo.ez
```

This opens a polished desktop window. It uses `gui_start`, the `ui_*` page
commands, CSS styling, text inputs and button events. There is no external web
server: EasyScript serves the page itself on `127.0.0.1`.

The default `window="auto"` mode uses the optional **pywebview** bridge for an
embedded WebView2 window when it is installed:

```powershell
python -m pip install -r engine/requirements-desktop.txt
```

Without pywebview, the same GUI opens in a chromeless Edge/Chrome **app
window** (no tabs or address bar). To deliberately use a normal browser tab:

```ez
gui_start("Browser mode", page, on_event, "", "dark", true, 0, "browser")
```

`window="none"` is useful for testing: it prints the local URL and waits for a
request without opening a window.

## Build a standalone `.exe`

```powershell
python -m pip install -r engine/requirements-build.txt
ez build engine/gui_demo.ez --windowed
```

The default `--onefile` mode produces one self-contained executable. To get the
folder layout with the `.exe`, bundled `.ez` files and data files visible, use:

```powershell
ez build engine/gui_demo.ez --onedir --name EasyGuiDemo
```

See [`engine/BUILDING.md`](engine/BUILDING.md) for `--windowed`, `--icon`,
`--include`, dry runs, and the folder layout.

## Learn the language

Open [`engine/SYNTAX.md`](engine/SYNTAX.md) for the complete v1.3 reference:
every keyword, operator, indentation rule, import rule, multi-line rule, GUI
command, and all 49 built-in commands with short examples.

## VS Code support

The local extension in `vscode-extension/` adds syntax highlighting,
indentation rules, comments, backtick raw-text highlighting, and snippets for
every block, import, default parameter, GUI structure and built-in command.
See [`vscode-extension/README.md`](vscode-extension/README.md) for exact
instructions to copy it into your local `.vscode/extensions` directory.

No package manager or build step is needed for normal scripting. Desktop
windows use the optional `pywebview` bridge when available and otherwise fall
back to a chromeless Edge/Chrome app window. The `.exe` packaging command uses
PyInstaller; see [`engine/BUILDING.md`](engine/BUILDING.md).
