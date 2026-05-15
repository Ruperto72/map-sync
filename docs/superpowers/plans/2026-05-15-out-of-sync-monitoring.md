# Out-of-Sync Monitoring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add passive out-of-sync monitoring — a background check that detects differences between source and destination and shows an orange tray icon, with configurable interval, enable/disable toggle, and a manual check action.

**Architecture:** `sync_engine.check()` compares source/destination without modifying anything and returns a `CheckResult`. `TrayApp` gains a `_do_check()` method called by the updated `_watcher` and a new "Check now" menu item. Icon gets a fourth state (orange = out of sync). Two new config fields control the check interval and whether auto-check is enabled.

**Tech Stack:** Python 3.11+, pystray, Pillow, pytest. No new dependencies.

---

## File Map

| File | Change |
|------|--------|
| `config.py` | Add `check_interval_seconds: int` and `auto_check: bool` to `Config`, `load()`, `save()` |
| `sync_engine.py` | Add `CheckResult` dataclass, `_check_dir()` helper, `check()` function |
| `tray.py` | Add orange icon, `_checking`/`_check_result`/`_was_in_sync` state, `_do_check()`, update `_watcher()`, `_build_menu()`, `_do_sync()` |
| `tests/test_config.py` | Add two tests for new config fields |
| `tests/test_sync_engine.py` | Add five tests for `check()` |

---

## Task 1: Config — new fields

**Files:**
- Modify: `config.py`
- Modify: `tests/test_config.py`

- [ ] **Step 1: Write two failing tests**

Add to `tests/test_config.py`:

```python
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_config.py -v
```

Expected: 2 new tests fail with `TypeError: Config.__init__() got an unexpected keyword argument 'check_interval_seconds'`

- [ ] **Step 3: Update Config dataclass in config.py**

Replace the `Config` dataclass:

```python
@dataclass
class Config:
    source: str = ""
    destination: str = ""
    folders: Union[Literal["all"], list[str]] = "all"
    exclude_patterns: list = field(default_factory=list)
    autostart: bool = False
    check_interval_seconds: int = 300
    auto_check: bool = True
```

- [ ] **Step 4: Update load() in config.py**

Replace the `load()` function:

```python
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
```

- [ ] **Step 5: Update save() in config.py**

Replace the `save()` function:

```python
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
```

- [ ] **Step 6: Run all config tests**

```bash
pytest tests/test_config.py -v
```

Expected: 5 PASSED

- [ ] **Step 7: Commit**

```bash
git add config.py tests/test_config.py
git commit -m "feat: add check_interval_seconds and auto_check to config"
```

---

## Task 2: sync_engine — CheckResult and check()

**Files:**
- Modify: `sync_engine.py`
- Modify: `tests/test_sync_engine.py`

- [ ] **Step 1: Write five failing tests**

Add to `tests/test_sync_engine.py`:

```python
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
```

- [ ] **Step 2: Run tests to confirm they fail**

```bash
pytest tests/test_sync_engine.py -k "test_check" -v
```

Expected: 5 failures with `AttributeError: module 'sync_engine' has no attribute 'check'`

- [ ] **Step 3: Add CheckResult dataclass to sync_engine.py**

Add after the `SyncResult` dataclass (after line 16):

```python
@dataclass
class CheckResult:
    in_sync: bool
    files_to_copy: int
    files_to_delete: int
    folders_to_delete: int
```

- [ ] **Step 4: Add _check_dir() helper to sync_engine.py**

Add before `_sync_dir()`:

```python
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
```

- [ ] **Step 5: Add check() function to sync_engine.py**

Add at the end of `sync_engine.py`:

```python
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
```

- [ ] **Step 6: Run all sync_engine tests**

```bash
pytest tests/test_sync_engine.py -v
```

Expected: 13 PASSED

- [ ] **Step 7: Commit**

```bash
git add sync_engine.py tests/test_sync_engine.py
git commit -m "feat: add CheckResult and check() to sync_engine"
```

---

## Task 3: tray — orange icon, state, _do_check(), menu

**Files:**
- Modify: `tray.py`

No unit tests (pystray requires a display). Verified by manual run after implementation.

- [ ] **Step 1: Add orange icon to _ICONS**

Replace the `_ICONS` dict:

```python
_ICONS = {
    "green": _make_icon("#4CAF50"),
    "yellow": _make_icon("#FFC107"),
    "orange": _make_icon("#FF9800"),
    "red": _make_icon("#F44336"),
}
```

- [ ] **Step 2: Update __init__ with new state variables**

Replace the `__init__` method:

```python
def __init__(self):
    self._lock = threading.Lock()
    self._last_sync = "Never"
    self._status = "Ej kontrollerad"
    self._syncing = False
    self._checking = False
    self._check_result: sync_engine.CheckResult | None = None
    self._was_in_sync: bool | None = None
    self._icon: pystray.Icon | None = None
```

- [ ] **Step 3: Update _current_color() to include orange**

Replace the `_current_color()` method:

```python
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
```

- [ ] **Step 4: Add _do_check() method**

Add after `_do_sync()`:

```python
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
```

- [ ] **Step 5: Update _watcher() to call _do_check()**

Replace the `_watcher()` method:

```python
def _watcher(self) -> None:
    while True:
        cfg = config.load()
        time.sleep(cfg.check_interval_seconds)
        if cfg.auto_check:
            self._do_check()
        else:
            self._refresh()
```

- [ ] **Step 6: Update _do_sync() to reset check state on success**

Inside `_do_sync()`, replace the `with self._lock:` block that sets `_status` and `_last_sync`:

```python
with self._lock:
    if result.errors:
        self._status = f"Error: {result.errors[0][:50]}..."
    else:
        self._status = "OK"
        self._check_result = None
        self._was_in_sync = None
    self._last_sync = datetime.now().strftime("%Y-%m-%d %H:%M")
```

- [ ] **Step 7: Update _build_menu() with new items**

Replace the entire `_build_menu()` method:

```python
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
```

- [ ] **Step 8: Run all tests**

```bash
pytest -v
```

Expected: 21 PASSED

- [ ] **Step 9: Manual end-to-end test**

```bash
python main.py
```

Verify:
1. Icon starts green (or orange if out of sync)
2. "Check now" triggers a check — icon turns yellow briefly, then orange/green
3. After check detects out-of-sync: icon turns orange, status shows "Ur synk — N att kopiera"
4. Windows balloon notification appears on first out-of-sync detection
5. "Sync now" syncs, icon turns green, status "OK"
6. Next check finds in sync — no notification
7. Modify a file in source — next check turns orange again and notifies
8. Toggle "Auto-check" off — watcher no longer runs check, icon stays current
9. "Check now" still works even with auto-check disabled
10. Set `check_interval_seconds: 10` in `config.json` (no restart) — next poll is 10 s

- [ ] **Step 10: Commit**

```bash
git add tray.py
git commit -m "feat: add out-of-sync monitoring with orange icon and check menu"
```
