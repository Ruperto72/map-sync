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
        self._last_sync = "Never"
        self._status = "Ready"
        self._syncing = False
        self._icon: pystray.Icon | None = None

    def _notify(self, title: str, msg: str) -> None:
        if self._icon:
            self._icon.notify(msg, title)

    def _current_color(self) -> str:
        if self._syncing:
            return "yellow"
        cfg = config.load()
        if not cfg.destination or not Path(cfg.destination).exists():
            return "red"
        return "green"

    def _build_menu(self) -> pystray.Menu:
        cfg = config.load()
        dest_ok = bool(cfg.destination) and Path(cfg.destination).exists()

        def on_sync(icon, item):
            if not self._syncing:
                threading.Thread(target=self._do_sync, daemon=True).start()

        def on_autostart(icon, item):
            c = config.load()
            c.autostart = not c.autostart
            config.save(c)
            config.set_autostart(c.autostart)
            logger.info(f"Autostart {'enabled' if c.autostart else 'disabled'}")

        def on_quit(icon, item):
            icon.stop()

        return pystray.Menu(
            pystray.MenuItem("Sync now", on_sync, enabled=dest_ok and not self._syncing),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(f"Last sync: {self._last_sync}", None, enabled=False),
            pystray.MenuItem(f"Status: {self._status}", None, enabled=False),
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
        self._syncing = True
        self._status = "Syncing..."
        self._refresh()
        try:
            cfg = config.load()
            result = sync_engine.run(cfg)
            if result.errors:
                self._status = f"Error: {result.errors[0][:50]}"
                logger.notify("Sync failed", result.errors[0])
            else:
                self._status = "OK"
                logger.notify(
                    "Sync complete",
                    f"{result.files_copied} copied, {result.files_deleted} deleted",
                )
            self._last_sync = datetime.now().strftime("%Y-%m-%d %H:%M")
        finally:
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
