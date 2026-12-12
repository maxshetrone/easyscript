"""
modules.py
----------
Loads an EasyScript program and every file it imports.

Imports are resolved relative to the importing file.  Dependencies run before
the files that import them, and a file is executed only once even when several
modules import it.  Imported code shares the same EasyScript global namespace
as the importer.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from errors import EasyScriptError
from transpiler import ImportRequest, TranspileResult, Transpiler


@dataclass
class LoadedModule:
    """A compiled .ez file ready to run."""

    path: Path
    display_path: str
    source: str
    result: TranspileResult


class ModuleLoader:
    """Compile a main script plus its import graph in execution order."""

    def __init__(self) -> None:
        self.loaded: dict[Path, LoadedModule] = {}
        self.loading: list[Path] = []
        self.order: list[LoadedModule] = []

    def load_program(
        self,
        main_path: Path,
        main_source: str,
        main_display: str,
    ) -> list[LoadedModule]:
        self._load_known(main_path, main_source, main_display)
        return self.order

    # -- internal loading -------------------------------------------------

    def _load_known(
        self,
        path: Path,
        source: str,
        display_path: str,
    ) -> LoadedModule:
        resolved = path.resolve()

        if resolved in self.loaded:
            return self.loaded[resolved]

        self.loading.append(resolved)
        try:
            try:
                result = Transpiler(source, filename=display_path).transpile()
            except EasyScriptError as error:
                error.attach_source(display_path, source.splitlines())
                raise

            module = LoadedModule(
                path=resolved,
                display_path=display_path,
                source=source,
                result=result,
            )

            for request in result.imports:
                self._load_import(module, request)

            self.loaded[resolved] = module
            self.order.append(module)
            return module
        finally:
            self.loading.pop()

    def _load_import(
        self,
        importer: LoadedModule,
        request: ImportRequest,
    ) -> LoadedModule:
        target = self._resolve_target(importer, request)

        if target.suffix.lower() != ".ez":
            raise self._importer_error(
                importer,
                request,
                f"Imports must point to a .ez file, not '{request.path}'.",
                hint="Add the .ez extension, for example: import \"helpers.ez\"",
            )

        if target in self.loaded:
            return self.loaded[target]

        if target in self.loading:
            chain_start = self.loading.index(target)
            chain = self.loading[chain_start:] + [target]
            chain_names = " -> ".join(self._display_name(path) for path in chain)
            raise self._importer_error(
                importer,
                request,
                f"Circular import detected: {chain_names}.",
                hint="Break the cycle by moving shared code into a separate module.",
            )

        try:
            file_exists = target.is_file()
        except OSError as error:
            raise self._importer_error(
                importer,
                request,
                f"Couldn't check imported file '{request.path}': {error}",
            ) from None

        if not file_exists:
            raise self._importer_error(
                importer,
                request,
                f"Couldn't find imported file '{request.path}'.",
                hint=f"Looked for: {target}",
            )
        try:
            source = target.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            raise self._importer_error(
                importer,
                request,
                f"The imported file '{request.path}' isn't valid UTF-8 text.",
                hint="Save every .ez file as UTF-8.",
            ) from None
        except OSError as error:
            raise self._importer_error(
                importer,
                request,
                f"Couldn't read imported file '{request.path}': {error}",
            ) from None

        return self._load_known(
            target,
            source,
            self._display_name(target),
        )

    def _resolve_target(self, importer: LoadedModule, request: ImportRequest) -> Path:
        raw_path = Path(request.path)
        try:
            if raw_path.is_absolute():
                return raw_path.resolve()
            return (importer.path.parent / raw_path).resolve()
        except OSError as error:
            raise self._importer_error(
                importer,
                request,
                f"Couldn't resolve the import path '{request.path}': {error}",
                hint="Check the path and try again.",
            ) from None

    @staticmethod
    def _display_name(path: Path) -> str:
        try:
            return path.relative_to(Path.cwd()).as_posix()
        except ValueError:
            return path.as_posix()

    @staticmethod
    def _importer_error(
        importer: LoadedModule,
        request: ImportRequest,
        message: str,
        hint: str | None = None,
    ) -> EasyScriptError:
        error = EasyScriptError(
            message,
            request.line,
            request.column,
            hint,
        )
        return error.attach_source(
            importer.display_path,
            importer.source.splitlines(),
        )
