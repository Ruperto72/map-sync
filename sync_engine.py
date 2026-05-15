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


@dataclass
class CheckResult:
    in_sync: bool
    files_to_copy: int
    files_to_delete: int
    folders_to_delete: int


def _matches_any(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in patterns)


def _check_dir(src: Path, dst: Path, exclude: list[str]) -> tuple[int, int]:
    to_copy = 0
    to_delete = 0

    if not dst.exists():
        for src_file in src.rglob("*"):
            if src_file.is_file() and not _matches_any(src_file.name, exclude):
                to_copy += 1
        return to_copy, to_delete

    for src_file in src.rglob("*"):
        if src_file.is_dir():
            continue
        if _matches_any(src_file.name, exclude):
            continue
        dst_file = dst / src_file.relative_to(src)
        if not dst_file.exists() or not filecmp.cmp(str(src_file), str(dst_file), shallow=True):
            to_copy += 1

    for dst_file in dst.rglob("*"):
        if dst_file.is_dir():
            continue
        if not (src / dst_file.relative_to(dst)).exists():
            to_delete += 1

    return to_copy, to_delete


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

    if cfg.folders == "all":
        src_names = {f.name for f in folders}
        for dst_dir in list(dst.iterdir()):
            if dst_dir.is_dir() and dst_dir.name not in src_names:
                try:
                    shutil.rmtree(str(dst_dir))
                    logger.info(f"Deleted folder: {dst_dir}")
                    result.files_deleted += 1
                except Exception as exc:
                    msg = f"Error deleting folder {dst_dir}: {exc}"
                    logger.error(msg)
                    result.errors.append(msg)

    logger.info(
        f"Sync completed: {result.files_copied} copied, "
        f"{result.files_deleted} deleted, {len(result.errors)} errors"
    )
    return result


def check(cfg: Config) -> CheckResult:
    src = Path(cfg.source)
    dst = Path(cfg.destination)

    if not src.exists() or not dst.exists():
        return CheckResult(in_sync=True, files_to_copy=0, files_to_delete=0, folders_to_delete=0)

    if cfg.folders == "all":
        folders = [f for f in src.iterdir() if f.is_dir()]
    else:
        folders = [src / name for name in cfg.folders if (src / name).is_dir()]

    total_to_copy = 0
    total_to_delete = 0
    total_folders_to_delete = 0

    for folder in folders:
        to_copy, to_delete = _check_dir(folder, dst / folder.name, cfg.exclude_patterns)
        total_to_copy += to_copy
        total_to_delete += to_delete

    if cfg.folders == "all":
        src_names = {f.name for f in folders}
        for dst_dir in dst.iterdir():
            if dst_dir.is_dir() and dst_dir.name not in src_names:
                total_folders_to_delete += 1

    in_sync = total_to_copy == 0 and total_to_delete == 0 and total_folders_to_delete == 0
    return CheckResult(
        in_sync=in_sync,
        files_to_copy=total_to_copy,
        files_to_delete=total_to_delete,
        folders_to_delete=total_folders_to_delete,
    )
