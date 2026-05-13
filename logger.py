import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_PATH = Path(__file__).parent / "map_sync.log"

_log = logging.getLogger("map_sync")
_log.addHandler(logging.NullHandler())

_notify_fn = None


def setup() -> None:
    _log.setLevel(logging.DEBUG)
    h = RotatingFileHandler(
        LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    h.setFormatter(
        logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S"
        )
    )
    _log.addHandler(h)


def set_notify(fn) -> None:
    global _notify_fn
    _notify_fn = fn


def info(msg: str) -> None:
    _log.info(msg)


def error(msg: str) -> None:
    _log.error(msg)


def notify(title: str, msg: str) -> None:
    if _notify_fn:
        _notify_fn(title, msg)
