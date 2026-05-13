import filecmp
import fnmatch
import shutil
from dataclasses import dataclass, field
from pathlib import Path

import logger
from config import Config


@dataclass
class SyncResult:
    files_copied: int = 0
    files_deleted: int = 0
    errors: list[str] = field(default_factory=list)


def _matches_any(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _sync_dir(src: Path, dst: Path, exclude: list[str], result: SyncResult) -> None:
    dst.mkdir(parents=True, exist_ok=True)

    for src_file in src.rglob("*"):
        if src_file.is_dir():
            continue
        if _matches_any(src_file.name, exclude):
            continue
        rel = src_file.relative_to(src)
        dst_file = dst / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        if not dst_file.exists() or not filecmp.cmp(
            str(src_file), str(dst_file), shallow=True
        ):
            try:
                shutil.copy2(str(src_file), str(dst_file))
                logger.info(f"Copied: {dst_file}")
                result.files_copied += 1
            except Exception as exc:
                msg = f"Error copying {src_file}: {exc}"
                logger.error(msg)
                result.errors.append(msg)

    for dst_file in list(dst.rglob("*")):
        if dst_file.is_dir():
            continue
        rel = dst_file.relative_to(dst)
        if not (src / rel).exists():
            try:
                dst_file.unlink()
                logger.info(f"Deleted: {dst_file}")
                result.files_deleted += 1
            except Exception as exc:
                msg = f"Error deleting {dst_file}: {exc}"
                logger.error(msg)
                result.errors.append(msg)

    for dst_dir in sorted(dst.rglob("*"), reverse=True):
        if not dst_dir.is_dir():
            continue
        src_dir = src / dst_dir.relative_to(dst)
        if not src_dir.exists() and not any(dst_dir.iterdir()):
            try:
                dst_dir.rmdir()
            except Exception:
                pass


def run(cfg: Config) -> SyncResult:
    result = SyncResult()
    src = Path(cfg.source)
    dst = Path(cfg.destination)

    if not src.exists():
        msg = f"Source not found: {src}"
        logger.error(msg)
        result.errors.append(msg)
        return result

    if not dst.exists():
        if not dst.parent.exists():
            msg = f"Destination not reachable: {dst}"
            logger.error(msg)
            result.errors.append(msg)
            return result
        dst.mkdir(parents=True, exist_ok=True)

    if cfg.folders == "all":
        folders = [f for f in src.iterdir() if f.is_dir()]
    else:
        folders = [src / name for name in cfg.folders]

    logger.info(f"Sync started: {src} -> {dst}, folders={cfg.folders!r}")

    for folder in folders:
        if not folder.is_dir():
            msg = f"Source folder not found: {folder}"
            logger.error(msg)
            result.errors.append(msg)
            continue
        _sync_dir(folder, dst / folder.name, cfg.exclude_patterns, result)

    logger.info(
        f"Sync completed: {result.files_copied} copied, "
        f"{result.files_deleted} deleted, {len(result.errors)} errors"
    )
    return result
