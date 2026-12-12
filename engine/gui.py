"""
gui.py
------
Desktop and browser GUIs for EasyScript.

A GUI is a tiny local app, so it gets real HTML and CSS without requiring
tkinter, Qt, or a custom widget toolkit. Scripts describe the page with the
``ui_*`` commands, and ``gui_start`` serves it in a native desktop window when
pywebview/WebView2 is available.  If it is not available, EasyScript uses a
chromeless Edge/Chrome app window, then a normal browser tab as a last resort.
Buttons and text inputs post an action back to the running EasyScript program.
"""

from __future__ import annotations

import html
import importlib.util
import os
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from contextvars import ContextVar
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Callable

from language_spec import GUI_BUILTIN_NAMES
from standard_library import _fail, _require_text, _require_whole_number, _text_of

_ACTION_FIELD = "_ez_action"
_QUIT_ACTION = "__ez_quit__"
_WINDOW_MODES = ("auto", "window", "native", "app", "browser", "none")
_NATIVE_WINDOW_SIZE = (920, 760)
_APP_WINDOW_SIZE = (920, 760)


class _NativeUnavailable(Exception):
    """Raised internally when pywebview cannot provide a desktop window."""


# ---------------------------------------------------------------------------
# Current render context
# ---------------------------------------------------------------------------


@dataclass
class _UiContext:
    parts: list[str] = field(default_factory=list)
    values: dict[str, str] = field(default_factory=dict)
    can_build: bool = True


_CURRENT: ContextVar[_UiContext | None] = ContextVar(
    "easyscript_gui_context",
    default=None,
)


def _context(command: str, *, can_build: bool) -> _UiContext:
    context = _CURRENT.get()
    if context is None:
        _fail(
            f"'{command}' can only be used while a GUI is running.",
            hint="Call gui_start and use this command inside its page or event function.",
        )
    if can_build and not context.can_build:
        _fail(
            f"'{command}' builds part of a page, so it can't be used in an event function.",
            hint="Put page-building commands in the function passed to gui_start as 'page'.",
        )
    return context


def _append(markup: str, command: str) -> None:
    _context(command, can_build=True).parts.append(markup)


def _escaped_text(value: Any) -> str:
    return html.escape(_text_of(value), quote=True)


def _class_names(base: str, extra: Any, command: str) -> str:
    extra_text = _require_text(extra, command, "class name") if extra else ""
    names = base if not extra_text else f"{base} {extra_text}"
    return html.escape(names, quote=True)


def _action_button(label: Any, action: Any, class_name: Any, command: str) -> None:
    action_text = _require_text(action, command, "action")
    if not action_text:
        _fail(
            f"'{command}' needs a non-empty action name.",
            hint="Use a name such as \"add\" or \"save\".",
        )

    label_text = _escaped_text(label)
    action_text = html.escape(action_text, quote=True)
    classes = _class_names("ez-button", class_name, command)
    _append(
        f'<button class="{classes}" type="submit" '
        f'name="{_ACTION_FIELD}" value="{action_text}">{label_text}</button>',
        command,
    )


# ---------------------------------------------------------------------------
# Page-building commands
# ---------------------------------------------------------------------------


def ui_heading(value: Any, level: Any = 1, class_name: Any = "") -> None:
    """Add a page heading (h1-h6)."""

    heading_level = _require_whole_number(level, "ui_heading", "level")
    if not 1 <= heading_level <= 6:
        _fail(
            "'ui_heading' needs a level from 1 to 6.",
            hint="Try 1 for the main title and 2 for a smaller section title.",
        )
    classes = _class_names("ez-heading", class_name, "ui_heading")
    _append(
        f'<h{heading_level} class="{classes}">{_escaped_text(value)}</h{heading_level}>',
        "ui_heading",
    )


def ui_text(value: Any, class_name: Any = "") -> None:
    """Add a paragraph of text to the page."""

    classes = _class_names("ez-text", class_name, "ui_text")
    _append(f'<p class="{classes}">{_escaped_text(value)}</p>', "ui_text")


def ui_divider(class_name: Any = "") -> None:
    """Add a horizontal divider."""

    classes = _class_names("ez-divider", class_name, "ui_divider")
    _append(f'<hr class="{classes}">', "ui_divider")


def ui_button(label: Any, action: Any, class_name: Any = "") -> None:
    """Add a button that calls the GUI event function with *action*."""

    _action_button(label, action, class_name, "ui_button")


def ui_quit_button(label: Any = "Close", class_name: Any = "") -> None:
    """Add a button that closes the GUI."""

    label_text = _escaped_text(label)
    classes = _class_names("ez-button ez-close", class_name, "ui_quit_button")
    _append(
        f'<button class="{classes}" type="submit" '
        f'name="{_ACTION_FIELD}" value="{_QUIT_ACTION}">{label_text}</button>',
        "ui_quit_button",
    )


def ui_input(
    name: Any,
    placeholder: Any = "",
    value: Any = "",
    class_name: Any = "",
) -> None:
    """Add a text input.  Read its submitted value with ui_value(name)."""

    input_name = _require_text(name, "ui_input", "name")
    if not input_name:
        _fail("'ui_input' needs a non-empty name.", hint='Try: ui_input("name")')
    if input_name == _ACTION_FIELD:
        _fail(
            f"'{_ACTION_FIELD}' is reserved for GUI buttons.",
            hint="Choose another input name, such as \"name\".",
        )

    classes = _class_names("ez-input", class_name, "ui_input")
    _append(
        f'<input class="{classes}" type="text" '
        f'name="{html.escape(input_name, quote=True)}" '
        f'placeholder="{_escaped_text(placeholder)}" '
        f'value="{_escaped_text(value)}">',
        "ui_input",
    )


def ui_raw(markup: Any) -> None:
    """Add trusted HTML directly.  Text from users should be escaped first."""

    _append(_text_of(markup), "ui_raw")


def ui_value(name: Any) -> str:
    """Return the value of a text input from the latest form submission."""

    input_name = _require_text(name, "ui_value", "name")
    return _context("ui_value", can_build=False).values.get(input_name, "")

# ---------------------------------------------------------------------------
# The local GUI server
# ---------------------------------------------------------------------------


class _GuiApp:
    def __init__(
        self,
        title: str,
        page: Callable[[], Any],
        on_event: Callable[[str], Any],
        css: str,
        theme: str,
        port: int,
    ) -> None:
        self.title = title
        self.page = page
        self.on_event = on_event
        self.css = css
        self.theme = theme
        self.port = port
        self.values: dict[str, str] = {}
        self.error: BaseException | None = None
        self.stop_requested = False
        self.auto_close_on_exit = False
        self.window: Any = None
        self.server: _GuiServer | None = None
        self.server_thread: threading.Thread | None = None
        self.window_loaded = False
        self.window_close_requested = False

    def render(self) -> str:
        context = _UiContext(values=dict(self.values), can_build=True)
        token = _CURRENT.set(context)
        try:
            self.page()
        finally:
            _CURRENT.reset(token)

        return _document(
            self.title,
            self.theme,
            self.css,
            "\n".join(context.parts),
        )

    def handle_event(self, action: str, values: dict[str, str]) -> None:
        self.values = dict(values)
        context = _UiContext(values=dict(values), can_build=False)
        token = _CURRENT.set(context)
        try:
            self.on_event(action)
        finally:
            _CURRENT.reset(token)

    def request_stop(self) -> None:
        """Stop accepting requests and close the desktop window, if there is one."""

        self.stop_requested = True
        window = self.window
        if window is not None:
            self.window_close_requested = True
            try:
                window.destroy()
            except Exception:
                # The window may already be closing.
                pass

    def _create_server(self) -> _GuiServer:
        try:
            server = _GuiServer(("127.0.0.1", self.port), _GuiRequestHandler)
        except OSError as error:
            _fail(
                f"Couldn't start the GUI server: {error}",
                hint=(
                    "The port may already be in use. Try gui_start without "
                    "a port to pick one automatically."
                ),
            )
        server.app = self
        self.server = server
        return server

    def serve(self, window_mode: str, allow_fallback: bool) -> None:
        """Serve the GUI using *window_mode*, which has already been resolved."""

        server = self._create_server()
        url = _server_url(server)
        print(f"GUI running at {url}", flush=True)
        print("Use the Close button in the page or press Ctrl+C to stop.", flush=True)

        if window_mode == "native":
            try:
                self._serve_native(server, url)
                return
            except _NativeUnavailable as error:
                try:
                    server.server_close()
                except Exception:
                    pass
                if not allow_fallback:
                    _fail(
                        "Couldn't open a native desktop window.",
                        hint=(
                            f"{error}. Install the optional desktop support with "
                            "'python -m pip install pywebview', or pass "
                            "window='browser' to gui_start."
                        ),
                    )
                fallback = "app" if _find_app_browser() is not None else "browser"
                article = "an" if fallback == "app" else "a"
                print(
                    f"Native window unavailable ({error}); "
                    f"using {article} {fallback} window instead.",
                    flush=True,
                )
                server = self._create_server()
                url = _server_url(server)
                print(f"GUI running at {url}", flush=True)
                window_mode = fallback

        if window_mode == "app":
            browser = _find_app_browser()
            if browser is None:
                _fail(
                    "Couldn't find Edge or Chrome for an app window.",
                    hint=(
                        "Install Microsoft Edge or Google Chrome, or pass "
                        "window='browser' to gui_start."
                    ),
                )
            self.auto_close_on_exit = True
            try:
                _open_app_window(browser, url)
            except OSError as error:
                _fail(
                    f"Couldn't open the app window: {error}",
                    hint="Pass window='browser' to open the GUI in a normal browser tab.",
                )
            print("Opened a desktop app window.", flush=True)
        elif window_mode == "browser":
            try:
                opened = webbrowser.open(url)
            except Exception:
                opened = False
            if not opened:
                print(
                    "Couldn't open a browser automatically. Open the URL above.",
                    flush=True,
                )

        self._serve_loop(server)


    def _serve_native(self, server: _GuiServer, url: str) -> None:
        try:
            import webview
        except Exception as error:  # optional dependency
            raise _NativeUnavailable(
                f"pywebview is not installed ({error})"
            ) from error

        self.window_loaded = False

        def run_server() -> None:
            try:
                server.serve_forever(poll_interval=0.1)
            except Exception as error:
                if self.error is None:
                    self.error = error
                self.request_stop()

        thread = threading.Thread(
            target=run_server,
            name="EasyScriptGUI",
            daemon=True,
        )
        self.server_thread = thread
        thread.start()

        startup_error: BaseException | None = None
        try:
            window = webview.create_window(
                self.title or "EasyScript GUI",
                url,
                width=_NATIVE_WINDOW_SIZE[0],
                height=_NATIVE_WINDOW_SIZE[1],
                min_size=(520, 420),
                resizable=True,
                background_color="#0b1020",
                text_select=True,
            )
            if window is None:
                raise RuntimeError("pywebview did not create a window.")
            self.window = window

            def on_loaded() -> None:
                self.window_loaded = True

            def on_closed() -> None:
                self.stop_requested = True
                try:
                    server.shutdown()
                except Exception:
                    pass

            window.events.loaded += on_loaded
            window.events.closed += on_closed
            webview.start()
        except Exception as error:
            startup_error = error
            self.stop_requested = True
            window = self.window
            self.window = None
            if window is not None:
                try:
                    window.destroy()
                except Exception:
                    pass
            try:
                server.shutdown()
            except Exception:
                pass
        finally:
            self.stop_requested = True
            self.window = None
            try:
                server.shutdown()
            except Exception:
                pass
            try:
                thread.join(timeout=3)
            except Exception:
                pass
            try:
                server.server_close()
            except Exception:
                pass

        if self.error is not None:
            # Re-raising keeps the original traceback, so the normal EasyScript
            # error report still points at the user's page/event function.
            raise self.error

        if self.window_close_requested or self.window_loaded:
            # The Close button was used while WebView2 was still starting, or
            # the window loaded and was later closed by its X button. Either is
            # a normal shutdown, not a failed window.
            return

        if startup_error is None and not self.window_loaded:
            startup_error = RuntimeError("the window did not finish loading")

        if startup_error is not None:
            raise _NativeUnavailable(str(startup_error)) from startup_error

    def _serve_loop(self, server: _GuiServer) -> None:
        try:
            while not self.stop_requested:
                server.handle_request()
        except KeyboardInterrupt:
            self.stop_requested = True
            raise
        finally:
            try:
                server.server_close()
            except Exception:
                pass

        if self.error is not None:
            # Re-raising keeps the original traceback, so the normal EasyScript
            # error report still points at the user's page/event function.
            raise self.error


def _server_url(server: _GuiServer) -> str:
    return f"http://127.0.0.1:{server.server_address[1]}/"


def _pywebview_available() -> bool:
    try:
        return importlib.util.find_spec("webview") is not None
    except Exception:
        return False


def _find_app_browser() -> Path | None:
    """Find a Chromium-based browser that supports --app windows."""

    if sys.platform != "win32":
        return None

    candidates: list[Path] = []
    for variable in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA"):
        folder = os.environ.get(variable)
        if not folder:
            continue
        base = Path(folder)
        candidates.extend(
            [
                base / "Microsoft" / "Edge" / "Application" / "msedge.exe",
                base / "Google" / "Chrome" / "Application" / "chrome.exe",
            ]
        )

    for candidate in candidates:
        try:
            if candidate.is_file():
                return candidate
        except OSError:
            continue
    return None


def _open_app_window(browser: Path, url: str) -> None:
    width, height = _APP_WINDOW_SIZE
    subprocess.Popen(
        [
            str(browser),
            f"--app={url}",
            f"--window-size={width},{height}",
            "--no-first-run",
            "--no-default-browser-check",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )



class _GuiServer(HTTPServer):
    allow_reuse_address = True
    app: _GuiApp



class _GuiRequestHandler(BaseHTTPRequestHandler):
    server: _GuiServer
    server_version = "EasyScriptGUI/1.3"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        # The terminal belongs to the script, not to HTTP access logs.
        pass

    def do_GET(self) -> None:  # noqa: N802
        path = urllib.parse.urlsplit(self.path).path
        if path == "/favicon.ico":
            self._send_empty(204)
            return
        if path != "/":
            self._send_html(404, _message_document("Not found", "That page does not exist."))
            return

        try:
            self._send_html(200, self.server.app.render())
        except BaseException as error:
            self._stop_with_error(error)

    def do_POST(self) -> None:  # noqa: N802
        if urllib.parse.urlsplit(self.path).path != "/event":
            self._send_html(404, _message_document("Not found", "That page does not exist."))
            return

        try:
            length_text = self.headers.get("Content-Length", "0")
            length = int(length_text)
            if length < 0 or length > 1_000_000:
                raise ValueError("That form submission is too large.")
            raw = self.rfile.read(length)
            fields = urllib.parse.parse_qs(
                raw.decode("utf-8", "replace"),
                keep_blank_values=True,
            )
            actions = fields.pop(_ACTION_FIELD, [""])
            action = actions[-1] if actions else ""
            values = {key: items[-1] for key, items in fields.items()}

            if action == _QUIT_ACTION:
                self._send_html(
                    200,
                    _message_document(
                        "GUI closed",
                        "You can close this window now.",
                        auto_close=self.server.app.auto_close_on_exit,
                    ),
                )
                self.server.app.request_stop()
                return

            self.server.app.handle_event(action, values)
            self._redirect("/")
        except BaseException as error:
            self._stop_with_error(error)

    def _stop_with_error(self, error: BaseException) -> None:
        self.server.app.error = error
        try:
            self._send_html(
                500,
                _message_document(
                    "The GUI stopped",
                    "Check the terminal for the EasyScript error.",
                    auto_close=self.server.app.auto_close_on_exit,
                ),
            )
        except Exception:
            # The browser may already have gone away.  The original error is
            # still saved and will be raised by _GuiApp.serve().
            pass
        self.server.app.request_stop()

    def _send_empty(self, status: int) -> None:
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _redirect(self, location: str) -> None:
        self.send_response(303)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _send_html(self, status: int, body: str) -> None:
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)



# ---------------------------------------------------------------------------
# Page template and default theme
# ---------------------------------------------------------------------------


_BASE_CSS = """
:root {
    color-scheme: dark;
    --ez-glow-a: rgba(139, 92, 246, 0.24);
    --ez-glow-b: rgba(34, 211, 238, 0.18);
    --ez-bg-1: #0b1020;
    --ez-bg-2: #111827;
    --ez-surface: rgba(15, 23, 42, 0.90);
    --ez-surface-strong: #0f172a;
    --ez-text: #f8fafc;
    --ez-muted: #cbd5e1;
    --ez-heading: #f8fafc;
    --ez-accent: #8b5cf6;
    --ez-accent-2: #22d3ee;
    --ez-border: rgba(148, 163, 184, 0.20);
    --ez-input: rgba(2, 6, 23, 0.55);
    --ez-shadow: 0 30px 80px rgba(0, 0, 0, 0.55);
}
body[data-theme="light"] {
    color-scheme: light;
    --ez-glow-a: rgba(109, 40, 217, 0.13);
    --ez-glow-b: rgba(8, 145, 178, 0.12);
    --ez-bg-1: #eef2ff;
    --ez-bg-2: #f8fafc;
    --ez-surface: rgba(255, 255, 255, 0.92);
    --ez-surface-strong: #ffffff;
    --ez-text: #0f172a;
    --ez-muted: #475569;
    --ez-heading: #111827;
    --ez-accent: #6d28d9;
    --ez-accent-2: #0891b2;
    --ez-border: rgba(15, 23, 42, 0.12);
    --ez-input: rgba(248, 250, 252, 0.95);
    --ez-shadow: 0 30px 80px rgba(15, 23, 42, 0.14);
}
* { box-sizing: border-box; }
html { min-height: 100%; }
body {
    margin: 0;
    min-height: 100vh;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    color: var(--ez-text);
    background:
        radial-gradient(circle at 12% 0%, var(--ez-glow-a), transparent 42%),
        radial-gradient(circle at 88% 100%, var(--ez-glow-b), transparent 42%),
        linear-gradient(160deg, var(--ez-bg-1), var(--ez-bg-2));
    font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
        "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}
.ez-shell {
    width: 100%;
    display: flex;
    justify-content: center;
}
.ez-card {
    width: min(94vw, 720px);
    padding: clamp(24px, 4vw, 42px);
    border: 1px solid var(--ez-border);
    border-radius: 24px;
    background: var(--ez-surface);
    box-shadow: var(--ez-shadow);
    backdrop-filter: blur(18px);
    display: flex;
    flex-direction: column;
    gap: 16px;
}
.ez-heading {
    margin: 0;
    color: var(--ez-heading);
    font-size: clamp(2rem, 5vw, 3rem);
    font-weight: 750;
    line-height: 1.05;
    letter-spacing: -0.03em;
}
.ez-text {
    margin: 0;
    color: var(--ez-muted);
    font-size: 1.02rem;
    line-height: 1.65;
    white-space: pre-wrap;
}
.ez-divider {
    width: 100%;
    margin: 4px 0;
    border: 0;
    border-top: 1px solid var(--ez-border);
}
.ez-button {
    appearance: none;
    width: 100%;
    border: 0;
    border-radius: 13px;
    padding: 13px 18px;
    color: #ffffff;
    background: linear-gradient(135deg, var(--ez-accent), var(--ez-accent-2));
    box-shadow: 0 10px 24px rgba(99, 102, 241, 0.22);
    font: inherit;
    font-weight: 650;
    cursor: pointer;
    transition: transform 0.15s ease, box-shadow 0.15s ease, filter 0.15s ease;
}
.ez-button:hover {
    filter: brightness(1.08);
    transform: translateY(-1px);
    box-shadow: 0 14px 30px rgba(99, 102, 241, 0.30);
}
.ez-button:active {
    transform: translateY(0) scale(0.995);
}
.ez-button:focus-visible,
.ez-input:focus-visible {
    outline: 3px solid rgba(139, 92, 246, 0.75);
    outline-offset: 2px;
}
.ez-input {
    width: 100%;
    padding: 13px 15px;
    border: 1px solid var(--ez-border);
    border-radius: 13px;
    background: var(--ez-input);
    color: var(--ez-text);
    font: inherit;
    outline: none;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.ez-input::placeholder {
    color: var(--ez-muted);
    opacity: 0.72;
}
.ez-input:focus {
    border-color: var(--ez-accent);
    box-shadow: 0 0 0 4px rgba(139, 92, 246, 0.18);
}
.ez-footer {
    display: flex;
    justify-content: flex-end;
    padding-top: 4px;
}
.ez-close {
    width: auto;
    padding: 8px 14px;
    border: 1px solid var(--ez-border);
    background: transparent;
    color: var(--ez-muted);
    box-shadow: none;
    font-weight: 550;
}
.ez-close:hover {
    background: var(--ez-input);
    color: var(--ez-text);
    filter: none;
    box-shadow: none;
}
@media (max-width: 600px) {
    body { padding: 14px; }
    .ez-card { padding: 22px; border-radius: 18px; gap: 14px; }
}
@media (prefers-reduced-motion: reduce) {
    .ez-button, .ez-input { transition: none; }
}
"""



def _document(title: str, theme: str, custom_css: str, content: str) -> str:
    safe_title = html.escape(title or "EasyScript GUI")
    extra_style = f"\n{custom_css.strip()}" if custom_css.strip() else ""
    return f"""<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="color-scheme" content="dark light">
    <title>{safe_title}</title>
    <style>
{_BASE_CSS}{extra_style}
    </style>
</head>
<body data-theme="{theme}">
    <main class="ez-shell">
        <form class="ez-card" method="post" action="/event" autocomplete="off">
            {content}
            <div class="ez-footer">
                <button class="ez-button ez-close" type="submit"
                    name="{_ACTION_FIELD}" value="{_QUIT_ACTION}">Close</button>
            </div>
        </form>
    </main>
</body>
</html>"""


def _message_document(title: str, message: str, auto_close: bool = False) -> str:
    safe_title = html.escape(title)
    safe_message = html.escape(message)
    close_script = (
        "\n    <script>window.setTimeout(function () { window.close(); }, 150);</script>"
        if auto_close
        else ""
    )
    return f"""<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{safe_title}</title>
    <style>
        body {{
            min-height: 100vh;
            margin: 0;
            display: grid;
            place-items: center;
            padding: 24px;
            color: #f8fafc;
            background: radial-gradient(circle at top, #1e293b, #020617 70%);
            font-family: ui-sans-serif, system-ui, "Segoe UI", sans-serif;
        }}
        main {{
            width: min(92vw, 560px);
            padding: 32px;
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 20px;
            background: rgba(15, 23, 42, 0.92);
            box-shadow: 0 30px 80px rgba(0, 0, 0, 0.5);
        }}
        h1 {{ margin: 0 0 12px; font-size: 1.8rem; }}
        p {{ margin: 0; color: #cbd5e1; line-height: 1.6; }}
    </style>
</head>
<body>
    <main>
        <h1>{safe_title}</h1>
        <p>{safe_message}</p>
    </main>{close_script}
</body>
</html>"""


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def gui_start(
    title: Any,
    page: Any,
    on_event: Any,
    css: Any = "",
    theme: Any = "dark",
    open_browser: Any = True,
    port: Any = 0,
    window: Any = "auto",
) -> None:
    """Open a GUI window and serve it until the Close button is used."""

    if _CURRENT.get() is not None:
        _fail(
            "gui_start can't be called from inside a GUI page or event.",
            hint="Start one GUI at the top level of the program.",
        )

    title_text = _text_of(title)
    if not callable(page):
        _fail(
            "'gui_start' needs a function for its page.",
            hint="Pass the name of a function that calls ui_heading, ui_text, and friends.",
        )
    if not callable(on_event):
        _fail(
            "'gui_start' needs a function for events.",
            hint="Pass the name of a function that receives the button action as its parameter.",
        )

    css_text = _require_text(css, "gui_start", "custom CSS")
    theme_text = _require_text(theme, "gui_start", "theme").lower()
    if theme_text not in ("dark", "light"):
        _fail(
            "'gui_start' theme must be \"dark\" or \"light\".",
            hint="Use gui_start(title, page, on_event) for the default dark theme.",
        )
    if not isinstance(open_browser, bool):
        _fail(
            "'gui_start' needs true or false for open_browser.",
            hint="Pass false when you want to open the printed URL yourself.",
        )

    window_text = _require_text(window, "gui_start", "window").strip().lower()
    if window_text == "desktop":
        window_text = "window"
    if window_text not in _WINDOW_MODES:
        _fail(
            f"'gui_start' doesn't know the window mode '{window_text}'.",
            hint=(
                "Use \"auto\", \"window\", \"native\", \"app\", \"browser\" "
                "or \"none\"."
            ),
        )

    port_number = _require_whole_number(port, "gui_start", "port")
    if not 0 <= port_number <= 65535:
        _fail(
            "'gui_start' port must be between 0 and 65535.",
            hint="Use 0 to let the computer choose a free port.",
        )

    has_native = _pywebview_available()
    has_app = _find_app_browser() is not None

    if window_text == "auto":
        if not open_browser:
            window_mode = "none"
        elif has_native:
            window_mode = "native"
        elif has_app:
            window_mode = "app"
        else:
            window_mode = "browser"
        allow_fallback = True
    elif window_text == "window":
        if has_native:
            window_mode = "native"
        elif has_app:
            window_mode = "app"
        else:
            window_mode = "browser"
        allow_fallback = True
    elif window_text == "native":
        if not has_native:
            _fail(
                "Native desktop windows need the optional pywebview package.",
                hint="Install it with: python -m pip install pywebview",
            )
        window_mode = "native"
        allow_fallback = False
    elif window_text == "app":
        if not has_app:
            _fail(
                "Couldn't find Edge or Chrome for an app window.",
                hint="Install Microsoft Edge or Google Chrome.",
            )
        window_mode = "app"
        allow_fallback = False
    elif window_text == "browser":
        window_mode = "browser" if open_browser else "none"
        allow_fallback = False
    else:
        window_mode = "none"
        allow_fallback = False

    app = _GuiApp(
        title_text,
        page,
        on_event,
        css_text,
        theme_text,
        port_number,
    )
    app.serve(window_mode, allow_fallback)


GUI_COMMANDS = {
    "gui_start": gui_start,
    "ui_button": ui_button,
    "ui_divider": ui_divider,
    "ui_heading": ui_heading,
    "ui_input": ui_input,
    "ui_quit_button": ui_quit_button,
    "ui_raw": ui_raw,
    "ui_text": ui_text,
    "ui_value": ui_value,
}

if set(GUI_COMMANDS) != set(GUI_BUILTIN_NAMES):
    raise RuntimeError("GUI command registry does not match language_spec.")

