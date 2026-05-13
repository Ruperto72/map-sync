import shutil
from config import Config
import sync_engine


def _cfg(tmp_path, folders="all", exclude=None):
    return Config(
        source=str(tmp_path / "src"),
        destination=str(tmp_path / "dst"),
        folders=folders,
        exclude_patterns=exclude or [],
    )


def test_copies_new_file(tmp_path):
    src = tmp_path / "src" / "FolderA"
    src.mkdir(parents=True)
    (src / "file.txt").write_text("hello")

    result = sync_engine.run(_cfg(tmp_path, folders=["FolderA"]))

    assert result.files_copied == 1
    assert result.files_deleted == 0
    assert (tmp_path / "dst" / "FolderA" / "file.txt").read_text() == "hello"


def test_does_not_recopy_unchanged_file(tmp_path):
    src = tmp_path / "src" / "FolderA"
    dst = tmp_path / "dst" / "FolderA"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    (src / "file.txt").write_text("same")
    shutil.copy2(str(src / "file.txt"), str(dst / "file.txt"))

    result = sync_engine.run(_cfg(tmp_path, folders=["FolderA"]))

    assert result.files_copied == 0


def test_deletes_purged_file(tmp_path):
    src = tmp_path / "src" / "FolderA"
    dst = tmp_path / "dst" / "FolderA"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    (src / "keep.txt").write_text("keep")
    (dst / "orphan.txt").write_text("orphan")

    result = sync_engine.run(_cfg(tmp_path, folders=["FolderA"]))

    assert result.files_deleted == 1
    assert not (dst / "orphan.txt").exists()


def test_excludes_glob_pattern(tmp_path):
    src = tmp_path / "src" / "FolderA"
    src.mkdir(parents=True)
    (src / "keep.txt").write_text("keep")
    (src / "skip.ini").write_text("skip")

    result = sync_engine.run(_cfg(tmp_path, folders=["FolderA"], exclude=["*.ini"]))

    assert result.files_copied == 1
    assert not (tmp_path / "dst" / "FolderA" / "skip.ini").exists()


def test_destination_not_reachable(tmp_path):
    result = sync_engine.run(Config(
        source=str(tmp_path),
        destination=str(tmp_path / "nonexistent_parent" / "dst"),
    ))
    assert len(result.errors) == 1
    assert "not reachable" in result.errors[0].lower()


def test_syncs_all_subdirs(tmp_path):
    for name in ["A", "B"]:
        d = tmp_path / "src" / name
        d.mkdir(parents=True)
        (d / "file.txt").write_text(name)

    result = sync_engine.run(_cfg(tmp_path, folders="all"))

    assert result.files_copied == 2
    assert (tmp_path / "dst" / "A" / "file.txt").exists()
    assert (tmp_path / "dst" / "B" / "file.txt").exists()


def test_removes_empty_dir_after_purge(tmp_path):
    src = tmp_path / "src" / "FolderA"
    dst_sub = tmp_path / "dst" / "FolderA" / "old_subdir"
    src.mkdir(parents=True)
    dst_sub.mkdir(parents=True)
    (src / "file.txt").write_text("x")

    sync_engine.run(_cfg(tmp_path, folders=["FolderA"]))

    assert not dst_sub.exists()
