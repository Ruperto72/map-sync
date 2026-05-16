import json
import sys
import winreg
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Union

_BASE = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
CONFIG_PATH = _BASE / "config.json"
_AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AUTOSTART_NAME = "MapSync"


@dataclass
class Config:
    source: str = ""
    destination: str = ""
    folders: Union[Literal["all"], list[str]] = "all"
    exclude_patterns: list = field(default_factory=list)
    autostart: bool = False
    check_interval_seconds: int = 300
    auto_check: bool = True


def load() -> Config:
    if not CONFIG_PATH.exists():
        return Config()
    with open(CONFIG_PATH, encoding="utf-8") as f:
        data = json.load(f)
    return Config(
        source=data.get("source", ""),
        destination=data.get("destination", ""),
        folders=data.get("folders", "all"),
        exclude_patterns=data.get("exclude_patterns", []),
        autostart=data.get("autostart", False),
        check_interval_seconds=data.get("check_interval_seconds", 300),
        auto_check=data.get("auto_check", True),
    )


def save(cfg: Config) -> None:
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(
            {
                "source": cfg.source,
                "destination": cfg.destination,
                "folders": cfg.folders,
                "exclude_patterns": cfg.exclude_patterns,
                "autostart": cfg.autostart,
                "check_interval_seconds": cfg.check_interval_seconds,
                "auto_check": cfg.auto_check,
            },
            f,
            indent=2,
        )


def set_autostart(enabled: bool) -> None:
    """Set or remove MapSync from Windows autostart registry.

    Raises OSError (including PermissionError) if winreg.OpenKey fails.
    """
    if getattr(sys, "frozen", False):
        cmd = f'"{sys.executable}"'
    else:
        exe = sys.executable
        script = str(Path(__file__).parent / "main.py")
        cmd = f'"{exe}" "{script}"'
    key = winreg.OpenKey(
        winreg.HKEY_CURRENT_USER, _AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE
    )
    with key:
        if enabled:
            winreg.SetValueEx(key, _AUTOSTART_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, _AUTOSTART_NAME)
            except FileNotFoundError:
                pass
