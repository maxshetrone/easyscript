# Building a Windows `.exe`

EasyScript can package a program with [PyInstaller](https://pyinstaller.org/)
so it runs without a separate Python install. The finished product is a normal
Windows executable.

## One-time setup

From a terminal:

```powershell
python -m pip install -r engine/requirements-build.txt
```

For a native embedded desktop window (the default when it is available), also
install the optional desktop bridge:

```powershell
python -m pip install -r engine/requirements-desktop.txt
```

Without `pywebview`, GUI programs use a chromeless Edge/Chrome app window, which
still has no tabs or address bar. A normal browser tab is used only as a last
resort, or when a script asks for it.

## Build commands

```powershell
# A single self-contained .exe (the default)
ez build engine/gui_demo.ez

# A folder with the .exe, the .ez files, and any included data
ez build engine/gui_demo.ez --onedir --name EasyGuiDemo

# A GUI app with no console window
ez build engine/gui_demo.ez --windowed

# Check the program and build plan without compiling
ez build engine/gui_demo.ez --dry-run
```

The output goes to `dist/` by default:

```text
dist/
    gui_demo.exe                 // single-file mode

dist/
    EasyGuiDemo/
        EasyGuiDemo.exe
        program/
            gui_demo.ez          // bundled EasyScript sources
        data/                    // --include files, when supplied
        _internal/               // PyInstaller runtime files
```

`--folder` is an alias for `--onedir`. The folder form starts faster and makes
the bundled source/data files easy to inspect. The single-file form is easier to
copy, but it extracts itself to a temporary folder when it starts, so it may
take a moment longer to open.

## Options

| Option | Meaning |
| --- | --- |
| `--output`, `-o` | Output folder. Default: `dist`. |
| `--name` | Executable name. Default: the main `.ez` filename. |
| `--onefile` | Build one self-contained `.exe` (default). |
| `--onedir`, `--folder` | Build a folder containing the `.exe` and its files. |
| `--windowed` | Hide the console. Use this for a GUI-only program. |
| `--icon FILE.ico` | Set the executable icon. |
| `--include PATH` | Copy a file or folder into the program's `data/` folder. Repeatable. |
| `--dry-run` | Validate imports and show the plan without compiling. |
| `--no-clean` | Reuse PyInstaller's work files instead of cleaning them. |

Examples with data and an icon:

```powershell
ez build game.ez --onedir --include music --include levels.json --icon game.ico
```

With `--onedir`, those paths become `data/music/` and `data/levels.json` next to
the executable. With `--onefile`, they are bundled inside the `.exe`.

## Imports and files

The build command follows the same `.ez` import graph as the normal runner and
bundles every imported file. In v1.3, imports must stay inside the main script's
folder (subfolders are fine), and build scripts should use relative import paths
rather than absolute `C:\...` paths. This keeps the staged program's relative
paths safe and predictable. If an import points outside that folder or is
absolute, the compiler explains which file needs to change.

The bundled `.ez` files are loaded by the executable at startup. They are not
edited by the finished `.exe`.

## Notes

* Build and test the console version first if you are unsure. A `--windowed`
  program has nowhere to print an error message.
* Standalone PyInstaller executables are not code-signed. Windows SmartScreen
  may warn the first time another person runs one. Code signing is a separate
  step and is not required for local use.
* `pywebview` uses the Microsoft Edge WebView2 runtime on Windows. It is
  normally already installed on Windows 10 and 11. The chromeless app-window
  fallback uses Edge or Chrome.
* `gui_start` still works from source without a build. The build command simply
  puts the interpreter, the EasyScript engine, and the `.ez` files together.
