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
    "orange": _make_icon("#FF9800"),
    "red": _make_icon("#F44336"),
}


class TrayApp:
    def __init__(self):
        self._lock = threading.Lock()
        self._last_sync = "Never"
        self._status = "Ej kontrollerad"
        self._syncing = False
        self._checking = False
        self._check_result: sync_engine.CheckResult | None = None
        self._was_in_sync: bool | None = None
        self._icon: pystray.Icon | None = None

    def _notify(self, title: str, msg: str) -> None:
        if self._icon:
            self._icon.notify(msg, title)

    def _current_color(self) -> str:
        with self._lock:
            syncing = self._syncing
            checking = self._checking
            check_result = self._check_result
        if syncing or checking:
            return "yellow"
        cfg = config.load()
        if not cfg.destination or not Path(cfg.destination).exists():
            return "red"
        if check_result is not None and not check_result.in_sync:
            return "orange"
        return "green"

    def _build_menu(self) -> pystray.Menu:
        with self._lock:
            last_sync = self._last_sync
            status = self._status
            syncing = self._syncing
            checking = self._checking
        cfg = config.load()
        dest_ok = bool(cfg.destination) and Path(cfg.destination).exists()
        busy = syncing or checking

        def on_sync(icon, item):
            with self._lock:
                if self._syncing or self._checking:
                    return
            threading.Thread(target=self._do_sync, daemon=True).start()

        def on_check_now(icon, item):
            with self._lock:
                if self._checking or self._syncing:
                    return
            threading.Thread(target=self._do_check, daemon=True).start()

        def on_auto_check(icon, item):
            c = config.load()
            c.auto_check = not c.auto_check
            config.save(c)
            logger.info(f"Auto-check {'enabled' if c.auto_check else 'disabled'}")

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
            pystray.MenuItem("Sync now", on_sync, enabled=dest_ok and not busy),
            pystray.MenuItem("Check now", on_check_now, enabled=not busy),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(lambda item: f"Last sync: {self._last_sync}", None, enabled=False),
            pystray.MenuItem(lambda item: f"Status: {self._status}", None, enabled=False),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Auto-check",
                on_auto_check,
                checked=lambda item: config.load().auto_check,
            ),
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
                    self._check_result = None
                    self._was_in_sync = None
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

    def _do_check(self) -> None:
        with self._lock:
            if self._checking or self._syncing:
                return
            self._checking = True
            self._status = "Kontrollerar..."
        self._refresh()
        try:
            cfg = config.load()
            result = sync_engine.check(cfg)
            with self._lock:
                prev_in_sync = self._was_in_sync
                self._check_result = result
                self._was_in_sync = result.in_sync
                if result.in_sync:
                    self._status = "OK"
                else:
                    parts = []
                    if result.files_to_copy:
                        parts.append(f"{result.files_to_copy} att kopiera")
                    if result.files_to_delete:
                        parts.append(f"{result.files_to_delete} att radera")
                    if result.folders_to_delete:
                        parts.append(f"{result.folders_to_delete} mapp(ar) att radera")
                    self._status = "Ur synk — " + ", ".join(parts)
            if prev_in_sync is True and not result.in_sync:
                parts = []
                if result.files_to_copy:
                    parts.append(f"{result.files_to_copy} filer att kopiera")
                total_delete = result.files_to_delete + result.folders_to_delete
                if total_delete:
                    parts.append(f"{total_delete} att radera")
                logger.notify("Ur synk", ", ".join(parts) if parts else "Skillnader funna")
        finally:
            with self._lock:
                self._checking = False
            self._refresh()

    def _watcher(self) -> None:
        while True:
            cfg = config.load()
            time.sleep(cfg.check_interval_seconds)
            if cfg.auto_check:
                self._do_check()
            else:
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
