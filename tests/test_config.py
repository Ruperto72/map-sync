import json
import pytest
import config as cfg_module
from config import Config


def test_load_missing_file_returns_defaults(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg_module, "CONFIG_PATH", tmp_path / "config.json")
    result = cfg_module.load()
    assert result.source == ""
    assert result.destination == ""
    assert result.folders == "all"
    assert result.exclude_patterns == []
    assert result.autostart is False


def test_save_and_reload_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg_module, "CONFIG_PATH", tmp_path / "config.json")
    original = Config(
        source="C:/src",
        destination="C:/dst",
        folders=["FolderA", "FolderB"],
        exclude_patterns=["*.ini", "thumbs.db"],
        autostart=True,
    )
    cfg_module.save(original)
    loaded = cfg_module.load()
    assert loaded.source == "C:/src"
    assert loaded.destination == "C:/dst"
    assert loaded.folders == ["FolderA", "FolderB"]
    assert loaded.exclude_patterns == ["*.ini", "thumbs.db"]
    assert loaded.autostart is True


def test_save_writes_valid_json(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(cfg_module, "CONFIG_PATH", path)
    cfg_module.save(Config(source="X", destination="Y"))
    data = json.loads(path.read_text())
    assert data["source"] == "X"
    assert data["destination"] == "Y"


def test_new_fields_save_and_reload(tmp_path, monkeypatch):
    monkeypatch.setattr(cfg_module, "CONFIG_PATH", tmp_path / "config.json")
    original = Config(
        source="C:/src",
        destination="C:/dst",
        check_interval_seconds=60,
        auto_check=False,
    )
    cfg_module.save(original)
    loaded = cfg_module.load()
    assert loaded.check_interval_seconds == 60
    assert loaded.auto_check is False


def test_load_old_config_returns_new_field_defaults(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(
        '{"source":"X","destination":"Y","folders":"all","exclude_patterns":[],"autostart":false}'
    )
    monkeypatch.setattr(cfg_module, "CONFIG_PATH", path)
    result = cfg_module.load()
    assert result.check_interval_seconds == 300
    assert result.auto_check is True
