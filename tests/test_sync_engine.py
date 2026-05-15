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


def test_deletes_folder_removed_from_source(tmp_path):
    src_a = tmp_path / "src" / "FolderA"
    src_a.mkdir(parents=True)
    (src_a / "file.txt").write_text("hello")

    dst_b = tmp_path / "dst" / "FolderB"
    dst_b.mkdir(parents=True)
    (dst_b / "old.txt").write_text("old")

    result = sync_engine.run(_cfg(tmp_path, folders="all"))

    assert not dst_b.exists()
    assert (tmp_path / "dst" / "FolderA" / "file.txt").exists()


def test_check_in_sync(tmp_path):
    src = tmp_path / "src" / "FolderA"
    dst = tmp_path / "dst" / "FolderA"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    (src / "file.txt").write_text("hello")
    shutil.copy2(str(src / "file.txt"), str(dst / "file.txt"))

    result = sync_engine.check(_cfg(tmp_path, folders="all"))

    assert result.in_sync is True
    assert result.files_to_copy == 0
    assert result.files_to_delete == 0
    assert result.folders_to_delete == 0


def test_check_detects_file_to_copy(tmp_path):
    src = tmp_path / "src" / "FolderA"
    dst = tmp_path / "dst"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    (src / "new.txt").write_text("new")

    result = sync_engine.check(_cfg(tmp_path, folders="all"))

    assert result.in_sync is False
    assert result.files_to_copy == 1


def test_check_detects_file_to_delete(tmp_path):
    src = tmp_path / "src" / "FolderA"
    dst = tmp_path / "dst" / "FolderA"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    (dst / "orphan.txt").write_text("orphan")

    result = sync_engine.check(_cfg(tmp_path, folders="all"))

    assert result.in_sync is False
    assert result.files_to_delete == 1


def test_check_detects_folder_to_delete(tmp_path):
    src = tmp_path / "src"
    dst = tmp_path / "dst" / "OldFolder"
    src.mkdir(parents=True)
    dst.mkdir(parents=True)
    (dst / "file.txt").write_text("x")

    result = sync_engine.check(_cfg(tmp_path, folders="all"))

    assert result.in_sync is False
    assert result.folders_to_delete == 1


def test_check_returns_in_sync_when_destination_missing(tmp_path):
    (tmp_path / "src").mkdir()

    result = sync_engine.check(Config(
        source=str(tmp_path / "src"),
        destination=str(tmp_path / "nonexistent"),
    ))

    assert result.in_sync is True
