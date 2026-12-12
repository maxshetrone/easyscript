"""
build.py
--------
Package an EasyScript program as a standalone Windows executable.

The compiler itself is PyInstaller.  EasyScript provides the friendly command
line, gathers the import graph, stages the .ez files, and generates a tiny
launcher so the finished program can run without the source tree.

Examples:
    ez build game.ez
    ez build game.ez --onedir --name MyGame
    ez build game.ez --windowed --icon artwork.ico
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Sequence

from errors import EasyScriptError, format_compile_error
from language_spec import VERSION
from modules import LoadedModule, ModuleLoader

ENGINE_DIR = Path(__file__).resolve().parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="easyscript.py build",
        description=(
            "Build an EasyScript .ez program into a standalone .exe with "
            "PyInstaller."
        ),
    )
    parser.add_argument("script", help="path to the main .ez file")
    parser.add_argument(
        "--output",
        "-o",
        default="dist",
        help="folder that receives the finished program (default: dist)",
    )
    parser.add_argument(
        "--name",
        help="program/exe name (default: the main .ez file's name)",
    )
    build_mode = parser.add_mutually_exclusive_group()
    build_mode.add_argument(
        "--onefile",
        dest="onedir",
        action="store_false",
        help="make one self-contained .exe (default)",
    )
    build_mode.add_argument(
        "--onedir",
        "--folder",
        dest="onedir",
        action="store_true",
        help="make a folder containing the .exe and its files",
    )
    parser.add_argument(
        "--windowed",
        action="store_true",
        help="hide the console window (use this for a GUI-only program)",
    )
    parser.add_argument(
        "--icon",
        help="optional .ico file for the executable",
    )
    parser.add_argument(
        "--include",
        action="append",
        default=[],
        metavar="PATH",
        help=(
            "copy a file or folder into the program's data folder; "
            "may be repeated"
        ),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate the program and show the build plan without compiling",
    )
    parser.add_argument(
        "--no-clean",
        action="store_true",
        help="reuse PyInstaller's temporary work files",
    )
    parser.set_defaults(onedir=False)
    return parser


def _read_script(path: Path, display_path: str) -> str | None:
    try:
        return path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        print(f"EasyScript couldn't find '{display_path}'.", file=sys.stderr)
    except IsADirectoryError:
        print(f"'{display_path}' is a folder, not an EasyScript file.", file=sys.stderr)
    except UnicodeDecodeError:
        print(
            f"'{display_path}' isn't valid UTF-8 text. Save it as UTF-8 and try again.",
            file=sys.stderr,
        )
    except OSError as error:
        print(f"EasyScript couldn't read '{display_path}': {error}", file=sys.stderr)
    return None


def _load_modules(path: Path, source: str, display_path: str) -> list[LoadedModule] | None:
    try:
        return ModuleLoader().load_program(path, source, display_path)
    except EasyScriptError as error:
        filename = error.filename or display_path
        source_lines = error.source_lines or source.splitlines()
        print(format_compile_error(error, source_lines, filename), file=sys.stderr)
    return None


def _safe_name(raw: str | None, script: Path) -> str:
    name = (raw or script.stem).strip()
    if name.lower().endswith(".exe"):
        name = name[:-4]
    invalid = set('<>:"/\\|?*')
    name = "".join(
        "_" if character in invalid or ord(character) < 32 else character
        for character in name
    )
    return name.strip(" .")


def _relative_module_path(module: LoadedModule, main_root: Path) -> Path | None:
    try:
        relative = module.path.resolve().relative_to(main_root)
    except ValueError:
        return None
    if relative.is_absolute() or ".." in relative.parts:
        return None
    return relative

def _stage_program(
    modules: list[LoadedModule],
    staging: Path,
    main_root: Path,
    main_path: Path,
) -> str | None:
    """Copy the import graph into staging/program and return main's relative path."""

    program_root = staging / "program"
    program_root.mkdir(parents=True, exist_ok=True)
    main_relative: str | None = None

    for module in modules:
        for request in module.result.imports:
            if Path(request.path).is_absolute():
                print(
                    "Bundled builds don't support absolute import paths yet.\n"
                    f"  In '{module.display_path}', import path '{request.path}' should be relative.",
                    file=sys.stderr,
                )
                return None

        relative = _relative_module_path(module, main_root)
        if relative is None:
            print(
                "Bundled builds currently require imports to stay inside the "
                "main script's folder.\n"
                f"  Move or copy '{module.display_path}' into {main_root} and try again.",
                file=sys.stderr,
            )
            return None

        destination = program_root / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(module.source, encoding="utf-8")
        if module.path.resolve() == main_path.resolve():
            main_relative = relative.as_posix()

    if main_relative is None:
        print("EasyScript couldn't locate the main module in the import graph.", file=sys.stderr)
    return main_relative


def _stage_includes(paths: Sequence[str], staging: Path) -> list[str] | None:
    """Copy requested files/folders under staging/data and return their names."""

    if not paths:
        return []

    data_root = staging / "data"
    data_root.mkdir(parents=True, exist_ok=True)
    names: list[str] = []
    seen: set[str] = set()

    for raw in paths:
        source = Path(raw).expanduser()
        if not source.is_absolute():
            source = Path.cwd() / source
        source = source.resolve()
        if not source.exists():
            print(f"Included path '{raw}' does not exist.", file=sys.stderr)
            return None

        name = source.name
        if not name or name in seen:
            print(
                f"Included path '{raw}' needs a unique file or folder name.",
                file=sys.stderr,
            )
            return None
        seen.add(name)
        destination = data_root / name
        try:
            if source.is_dir():
                shutil.copytree(source, destination)
            else:
                shutil.copy2(source, destination)
        except OSError as error:
            print(f"Couldn't include '{raw}': {error}", file=sys.stderr)
            return None
        names.append(name)

    return names


def _launcher_text(main_relative: str) -> str:
    """Return the small Python entry point embedded in the executable."""

    return f'''"""Generated by EasyScript's build command."""
import os
import sys
from pathlib import Path


def _launch_root():
    exe_root = Path(sys.executable).resolve().parent
    if (exe_root / "program").is_dir():
        return exe_root
    return Path(getattr(sys, "_MEIPASS", exe_root))


def main():
    root = _launch_root()
    script = root / "program" / {main_relative!r}
    if not script.is_file():
        print(
            "EasyScript app data is missing: " + str(script),
            file=sys.stderr,
        )
        return 1
    os.chdir(root)
    from easyscript import main as run_easyscript
    return run_easyscript([str(script), *sys.argv[1:]])


if __name__ == "__main__":
    raise SystemExit(main())
'''


def _has_package(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def _add_data_argument(source: Path, destination: str) -> str:
    # PyInstaller uses ';' on Windows and ':' on POSIX.
    return f"{source}{os.pathsep}{destination}"


def _pyinstaller_command(
    launcher: Path,
    staging: Path,
    output: Path,
    work: Path,
    name: str,
    onedir: bool,
    windowed: bool,
    icon: Path | None,
    include_names: Sequence[str],
    clean: bool,
    include_webview: bool,
) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--name",
        name,
        "--distpath",
        str(output),
        "--workpath",
        str(work),
        "--specpath",
        str(work),
        "--paths",
        str(ENGINE_DIR),
        "--hidden-import",
        "gui",
        "--log-level",
        "WARN",
    ]
    if clean:
        command.append("--clean")
    command.append("--onedir" if onedir else "--onefile")
    if windowed:
        command.append("--windowed")
    if icon is not None:
        command.extend(["--icon", str(icon)])

    if not onedir:
        command.extend(
            [
                "--add-data",
                _add_data_argument(staging / "program", "program"),
            ]
        )
        for include_name in include_names:
            command.extend(
                [
                    "--add-data",
                    _add_data_argument(
                        staging / "data" / include_name,
                        f"data/{include_name}",
                    ),
                ]
            )

    if include_webview:
        command.extend(
            [
                "--collect-all",
                "webview",
                "--hidden-import",
                "webview",
            ]
        )

    command.append(str(launcher))
    return command


def _executable_path(output: Path, name: str, onedir: bool) -> Path:
    executable = f"{name}.exe" if os.name == "nt" else name
    if onedir:
        return output / name / executable
    return output / executable


def build(arguments: argparse.Namespace) -> int:
    script_path = Path(arguments.script)
    if script_path.suffix.lower() != ".ez":
        print(
            f"EasyScript files use the .ez extension, but '{arguments.script}' does not.",
            file=sys.stderr,
        )
        return 1

    source = _read_script(script_path, arguments.script)
    if source is None:
        return 1

    modules = _load_modules(script_path, source, arguments.script)
    if modules is None:
        return 1

    name = _safe_name(arguments.name, script_path)
    if not name:
        print("The build name can't be empty.", file=sys.stderr)
        return 1

    output = Path(arguments.output).expanduser()
    if not output.is_absolute():
        output = Path.cwd() / output
    output = output.resolve()

    icon: Path | None = None
    if arguments.icon:
        icon = Path(arguments.icon).expanduser()
        if not icon.is_absolute():
            icon = Path.cwd() / icon
        icon = icon.resolve()
        if not icon.is_file():
            print(f"Couldn't find the icon file '{arguments.icon}'.", file=sys.stderr)
            return 1
        if icon.suffix.lower() != ".ico":
            print("The build icon must be a Windows .ico file.", file=sys.stderr)
            return 1

    with tempfile.TemporaryDirectory(prefix="easyscript-build-") as temporary:
        staging = Path(temporary) / "staging"
        staging.mkdir(parents=True, exist_ok=True)
        main_root = script_path.resolve().parent
        main_relative = _stage_program(
            modules,
            staging,
            main_root,
            script_path.resolve(),
        )
        if main_relative is None:
            return 1

        include_names = _stage_includes(arguments.include, staging)
        if include_names is None:
            return 1

        launcher = staging / "launcher.py"
        launcher.write_text(_launcher_text(main_relative), encoding="utf-8")

        mode = "folder (--onedir)" if arguments.onedir else "single file (--onefile)"
        print(f"EasyScript {VERSION} build plan")
        print(f"  Program:  {arguments.script}")
        print(f"  Name:     {name}")
        print(f"  Output:   {mode}")
        print(f"  Folder:   {output}")
        print(f"  Modules:  {len(modules)} .ez file(s)")
        if include_names:
            print("  Included: " + ", ".join(include_names))
        if arguments.windowed:
            print("  Console:  hidden (--windowed)")

        if arguments.dry_run:
            print(
                "  Builder:  "
                + ("PyInstaller is available." if _has_package("PyInstaller")
                   else "PyInstaller is not installed; install it with "
                        "'python -m pip install pyinstaller'.")
            )
            print("Dry run complete; nothing was compiled.")
            return 0

        if not _has_package("PyInstaller"):
            print(
                "PyInstaller is required to build an .exe.\n"
                "  Install it once with: python -m pip install pyinstaller",
                file=sys.stderr,
            )
            return 1

        try:
            output.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            print(f"Couldn't create the output folder '{output}': {error}", file=sys.stderr)
            return 1
        work = Path(temporary) / "work"
        work.mkdir(parents=True, exist_ok=True)
        include_webview = bool(
            any("gui_start" in module.source for module in modules)
            and _has_package("webview")
        )
        command = _pyinstaller_command(
            launcher,
            staging,
            output,
            work,
            name,
            arguments.onedir,
            arguments.windowed,
            icon,
            include_names,
            not arguments.no_clean,
            include_webview,
        )

        print("Building with PyInstaller...", flush=True)
        try:
            completed = subprocess.run(command)
        except OSError as error:
            print(f"Couldn't run PyInstaller: {error}", file=sys.stderr)
            return 1
        if completed.returncode != 0:
            print(
                f"PyInstaller failed with exit code {completed.returncode}.",
                file=sys.stderr,
            )
            return completed.returncode

        executable = _executable_path(output, name, arguments.onedir)
        if not executable.is_file():
            print(f"PyInstaller finished, but '{executable}' was not created.", file=sys.stderr)
            return 1

        if arguments.onedir:
            app_folder = output / name
            program_target = app_folder / "program"
            try:
                if program_target.exists():
                    shutil.rmtree(program_target)
                shutil.copytree(staging / "program", program_target)
                if include_names:
                    data_target = app_folder / "data"
                    if data_target.exists():
                        shutil.rmtree(data_target)
                    shutil.copytree(staging / "data", data_target)
            except OSError as error:
                print(
                    "The executable was built, but its source/data files could not "
                    f"be copied: {error}",
                    file=sys.stderr,
                )
                return 1

        print(f"Built {executable}")
        if arguments.onedir:
            print("The program and its .ez files are in the build folder.")
        return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    return build(arguments)


if __name__ == "__main__":
    raise SystemExit(main())

