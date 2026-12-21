#!/usr/bin/env python3
"""
Desktop launcher for MSEDCL Bill Studio.

Starts the local FastAPI engine on an available loopback port and opens the
UI inside a native desktop window (via pywebview / Edge WebView2 on Windows).
Registers the window handle with app.server so native folder-picker dialogs
attach cleanly on top of the app. Logs diagnostics to data/bill_studio.log.
Falls back cleanly to the default web browser if pywebview is unavailable.
"""
from __future__ import annotations

import io
import logging
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn

from app.server import DATA_DIR, app, set_desktop_window


class _NullStream(io.TextIOBase):
    """Minimal writable text stream with isatty() == False for windowed builds."""

    encoding = "utf-8"

    def write(self, s: str) -> int:
        return len(s)

    def writable(self) -> bool:
        return True

    def isatty(self) -> bool:
        return False


def _ensure_stdio() -> None:
    """Provide safe streams when running as a console=False Windows executable."""
    if sys.stdout is None:
        sys.stdout = _NullStream()
    if sys.stderr is None:
        sys.stderr = _NullStream()


def _configure_logging() -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        log_file = DATA_DIR / "bill_studio.log"
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
            handlers=[logging.FileHandler(log_file, encoding="utf-8")],
        )
    except OSError:
        logging.basicConfig(level=logging.WARNING)


def _pick_free_port(preferred: int = 8765) -> int:
    for port in (preferred, *range(preferred + 1, preferred + 20), 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind(("127.0.0.1", port))
                return sock.getsockname()[1]
            except OSError:
                continue
    return preferred


def _wait_for_server(url: str, timeout: float = 15.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(0.15)
    return False


def main() -> None:
    _ensure_stdio()
    _configure_logging()
    log = logging.getLogger("bill_studio.launcher")

    port = _pick_free_port()
    url = f"http://127.0.0.1:{port}"
    log.info("Starting Bill Studio on %s (frozen=%s)", url, getattr(sys, "frozen", False))

    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        log_config=None,
        use_colors=False,
        access_log=False,
    )
    server = uvicorn.Server(config)

    def _run_server() -> None:
        try:
            server.run()
        except BaseException:
            log.exception("Local server crashed.")

    thread = threading.Thread(target=_run_server, daemon=True)
    thread.start()

    if not _wait_for_server(url):
        log.error("Local server failed to become healthy within timeout.")
        print("Error: Bill Studio server failed to start.", file=sys.stderr)
        sys.exit(1)

    no_window = "--browser" in sys.argv
    if not no_window:
        try:
            import webview

            window = webview.create_window(
                title="Bill Studio",
                url=url,
                width=1320,
                height=840,
                min_size=(920, 620),
                text_select=True,
                confirm_close=False,
            )
            set_desktop_window(window)
            webview.start(gui=None)
            set_desktop_window(None)
            server.should_exit = True
            log.info("Desktop window closed cleanly.")
            return
        except Exception as exc:
            log.warning("pywebview unavailable (%s); falling back to browser.", exc)
            set_desktop_window(None)

    print(f"Bill Studio running at {url}")
    print("Close this window to exit.")
    webbrowser.open(url)
    try:
        while thread.is_alive():
            time.sleep(0.5)
    except KeyboardInterrupt:
        server.should_exit = True


if __name__ == "__main__":
    main()
