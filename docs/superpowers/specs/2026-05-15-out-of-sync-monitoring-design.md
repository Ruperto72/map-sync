# Out-of-Sync Monitoring Design Spec
**Date:** 2026-05-15
**Status:** Approved

## Overview

Add passive out-of-sync monitoring to the map-sync tray app. A background thread periodically compares source and destination and updates the tray icon to orange if differences are detected. Sync remains a manual action. The user can also disable automatic checks and trigger a manual check from the tray menu.

---

## Config (`config.json`)

Two new fields:

```json
"check_interval_seconds": 300,
"auto_check": true
```

| Field | Type | Default | Meaning |
|-------|------|---------|---------|
| `check_interval_seconds` | int | 300 | Seconds between automatic checks |
| `auto_check` | bool | true | Whether the background check runs automatically |

Both fields are re-read on every watcher cycle — no restart needed after editing. The `auto_check` toggle in the tray menu writes directly to `config.json` (same pattern as `autostart`).

---

## sync_engine — `check()`

New public function added to `sync_engine.py`:

```python
@dataclass
class CheckResult:
    in_sync: bool
    files_to_copy: int
    files_to_delete: int
    folders_to_delete: int

def check(cfg: Config) -> CheckResult:
    ...
```

**Behavior:**
- Runs the same comparison logic as `run()` but performs no file operations
- Returns `CheckResult(in_sync=True, ...)` immediately if destination is not reachable (destination availability is the red icon's responsibility — not duplicated here)
- Returns `CheckResult(in_sync=True, ...)` immediately if source does not exist
- Counts files that would be copied, files that would be deleted, and top-level folders that would be deleted
- Does not log individual file comparisons (too noisy for a passive check)

`run()` is not modified.

---

## Icon States

Four states, evaluated in priority order:

| Priority | Color | Condition |
|----------|-------|-----------|
| 1 | Yellow | Sync or check in progress |
| 2 | Red | Destination not reachable |
| 3 | Orange | Out of sync (differences detected) |
| 4 | Green | In sync, destination reachable |

The orange icon is generated programmatically with Pillow, same as the existing icons.

---

## TrayApp State

Three new instance variables (all protected by the existing `_lock`):

| Variable | Type | Meaning |
|----------|------|---------|
| `_check_result` | `CheckResult \| None` | Result of the last check; `None` = not yet checked |
| `_was_in_sync` | `bool \| None` | Previous check's sync state; used to detect transitions for notifications |
| `_checking` | `bool` | True while `sync_engine.check()` is running (watcher or manual); shows yellow icon and disables menu actions |

After a successful manual `run()`, `_check_result` is reset to `None` and `_was_in_sync` to `None` so the notification can fire again if osynk is detected on the next check.

---

## Watcher Logic

The `_watcher` thread is updated:

```
loop:
    cfg = config.load()
    sleep(cfg.check_interval_seconds)
    if cfg.auto_check:
        run check
    else:
        refresh icon/menu only
```

The sleep happens first so the check does not run immediately on startup (destination availability is shown on startup via `_current_color()`).

**Manual check** (`on_check_now` menu handler): runs `sync_engine.check()` in a background thread (same pattern as `on_sync`). Disabled while a check or sync is already in progress.

---

## Notification

- Fires **once** on transition from in-sync → out-of-sync
- Does **not** fire on every poll cycle
- Does **not** fire when `_was_in_sync is None` (first check after startup or after a sync)
- Title: `"Ur synk"`
- Message: `"3 filer att kopiera, 2 att radera"` (counts from `CheckResult`)
- After a manual sync, `_was_in_sync` is reset to `None`, allowing the notification to fire again on the next detected out-of-sync transition

---

## Tray Menu

```
Sync now                      ← disabled while syncing or checking
Check now                     ← disabled while syncing or checking
──────────────────────────────
Last sync: 2026-05-15 14:32   ← or "Never"
Status: <status string>
──────────────────────────────
Auto-check              ✓     ← toggle, writes to config.json
Start with Windows      ✓     ← existing
──────────────────────────────
Quit
```

**Status strings:**

| Condition | String |
|-----------|--------|
| No check yet | `Ej kontrollerad` |
| In sync | `OK` |
| Out of sync | `Ur synk — {n} att kopiera, {m} att radera` |
| Destination unreachable | `Destination ej nåbar` |
| Syncing | `Synkar...` |
| Checking | `Kontrollerar...` |

---

## Testing

New tests in `tests/test_sync_engine.py`:

- `test_check_in_sync` — source and destination match, returns `in_sync=True`
- `test_check_file_to_copy` — source has new file, returns `files_to_copy=1`
- `test_check_file_to_delete` — destination has orphan file, returns `files_to_delete=1`
- `test_check_folder_to_delete` — destination has orphan folder not in source, returns `folders_to_delete=1`
- `test_check_destination_not_reachable` — returns `in_sync=True` (not check's responsibility)

`tray.py` is not unit-tested (pystray requires a display).

---

## Config dataclass changes

```python
@dataclass
class Config:
    source: str = ""
    destination: str = ""
    folders: Union[str, list] = "all"
    exclude_patterns: list = field(default_factory=list)
    autostart: bool = False
    check_interval_seconds: int = 300   # new
    auto_check: bool = True             # new
```

`load()` and `save()` updated to include the new fields.

---

## Out of Scope

- Automatic sync triggered by detected out-of-sync state
- Per-folder status breakdown in the menu
- Persistent check history
