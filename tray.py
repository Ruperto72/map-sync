import threading
import time
from datetime import datetime
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

import config
import logger
import sync_engine


def _make_icon(color: str) -> Image.Image:
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4, 4, 60, 60], fill=color)
    return img


_ICONS = {
    "green": _make_icon("#4CAF50"),
    "yellow": _make_icon("#FFC107"),
    "red": _make_icon("#F44336"),
}


class TrayApp:
    def __init__(self):
        self._lock = threading.Lock()
        self._last_sync = "Never"
        self._status = "Ready"
        self._syncing = False
        self._icon: pystray.Icon | None = None

    def _notify(self, title: str, msg: str) -> None:
        if self._icon:
            self._icon.notify(msg, title)

    def _current_color(self) -> str:
        with self._lock:
            syncing = self._syncing
        if syncing:
            return "yellow"
        cfg = config.load()
        if not cfg.destination or not Path(cfg.destination).exists():
            return "red"
        return "green"

    def _build_menu(self) -> pystray.Menu:
        with self._lock:
            last_sync = self._last_sync
            status = self._status
            syncing = self._syncing
        cfg = config.load()
        dest_ok = bool(cfg.destination) and Path(cfg.destination).exists()

        def on_sync(icon, item):
            with self._lock:
                if self._syncing:
                    return
            threading.Thread(target=self._do_sync, daemon=True).start()

        def on_autostart(icon, item):
            c = config.load()
            c.autostart = not c.autostart
            config.save(c)
            try:
                config.set_autostart(c.autostart)
                logger.info(f"Autostart {'enabled' if c.autostart else 'disabled'}")
            except OSError as exc:
                logger.error(f"Autostart registry failed: {exc}")
                c.autostart = not c.autostart
                config.save(c)

        def on_quit(icon, item):
            icon.stop()

        return pystray.Menu(
            pystray.MenuItem("Sync now", on_sync, enabled=dest_ok and not syncing),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda item: f"Last sync: {self._last_sync}", None, enabled=False),
            pystray.MenuItem(lambda item: f"Status: {self._status}", None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Start with Windows",
                on_autostart,
                checked=lambda item: config.load().autostart,
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", on_quit),
        )

    def _refresh(self) -> None:
        if self._icon:
            self._icon.icon = _ICONS[self._current_color()]
            self._icon.menu = self._build_menu()

    def _do_sync(self) -> None:
        with self._lock:
            self._syncing = True
            self._status = "Syncing..."
        self._refresh()
        try:
            cfg = config.load()
            result = sync_engine.run(cfg)
            with self._lock:
                if result.errors:
                    self._status = f"Error: {result.errors[0][:50]}..."
                else:
                    self._status = "OK"
                self._last_sync = datetime.now().strftime("%Y-%m-%d %H:%M")
            if result.errors:
                logger.notify("Sync failed", result.errors[0])
            else:
                logger.notify(
                    "Sync complete",
                    f"{result.files_copied} copied, {result.files_deleted} deleted",
                )
        finally:
            with self._lock:
                self._syncing = False
            self._refresh()

    def _watcher(self) -> None:
        while True:
            time.sleep(30)
            self._refresh()

    def run(self) -> None:
        logger.set_notify(self._notify)
        threading.Thread(target=self._watcher, daemon=True).start()
        self._icon = pystray.Icon(
            "map-sync",
            _ICONS[self._current_color()],
            "map-sync",
            menu=self._build_menu(),
        )
        self._icon.run()
