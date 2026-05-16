# map-sync Design Spec
**Date:** 2026-05-13  
**Status:** Approved

## Overview

A local Python application that mirrors subdirectories from a source folder to a destination folder (similar to `robocopy /MIR /PURGE`). The source is never modified. The app lives in the system tray, showing sync status and destination availability, and sync is triggered manually.

## File Structure

```
map-sync/
├── main.py           — entry point, wires everything together
├── config.py         — reads/writes config.json
├── sync_engine.py    — MIR/PURGE sync logic
├── tray.py           — pystray icon, menu, status updates
├── logger.py         — rotating file log + tray notification helper
├── config.json       — user-edited configuration
├── map_sync.log      — created at runtime
└── requirements.txt
```

## Configuration (`config.json`)

```json
{
  "source": "C:/source",
  "destination": "C:/destination",
  "folders": "all",
  "exclude_patterns": ["*.ini", "thumbs.db", "desktop.ini"],
  "autostart": false
}
```

- `"folders"` is either the string `"all"` (sync every subdirectory of source) or a list of specific subdirectory names, e.g. `["Project A", "Project B"]`
- Config is re-read on every sync run — no restart needed after editing

## Sync Engine (`sync_engine.py`)

Implements MIR/PURGE behavior:

1. Build list of source files recursively under each target subdirectory
2. Filter out files matching any `exclude_patterns` glob (matched against filename only, not full path)
3. Compare source ↔ destination using `filecmp` — copy if file is missing or differs (size + mtime)
4. Delete files in destination that no longer exist in source (PURGE)
5. Delete empty directories in destination that no longer exist in source

**Guarantees:**
- All write operations are on the destination only — source is never touched
- If destination is not reachable at sync start, abort immediately and log the error
- Sync runs in a background thread so the tray remains responsive

**Return value:** A result object with `files_copied`, `files_deleted`, `errors` (list of strings) used by the logger and tray notification.

## Tray Icon & Menu (`tray.py`)

**Three icon states** (generated programmatically with Pillow — no external image files needed):

| Icon  | Meaning                                           |
|-------|---------------------------------------------------|
| Green | Destination reachable, ready                      |
| Yellow| Sync in progress                                  |
| Red   | Destination unreachable or last sync failed       |

**Right-click menu:**
```
Sync now                      ← disabled if destination unreachable
─────────────────────────────
Last sync: 2026-05-13 14:32   ← or "Never"
Status: OK / Error: <short message>
─────────────────────────────
Start with Windows  ✓         ← toggle, writes to config.json + registry
─────────────────────────────
Quit
```

**Availability check:** A background thread polls `os.path.exists(destination)` every 30 seconds and updates the icon. This only affects the icon color — it does not trigger sync.

## Logging (`logger.py`)

**Log file:** `map_sync.log` in the same directory as `main.py`, rotating at 1 MB, keeping 3 backups (`RotatingFileHandler`).

**Log format:** `2026-05-13 14:32:01 [INFO] Sync completed: 12 copied, 3 deleted, 0 errors`

**Logged events:**
- Sync start (with source, destination, folder list)
- Each file copied or deleted
- Individual file errors (non-fatal)
- Sync result summary
- Destination unreachable
- Autostart toggle changes

**Tray notifications (Windows balloon):**
- On success: `"Sync complete — 12 copied, 3 deleted"`
- On failure: `"Sync failed — destination not reachable"`
- Individual file errors: logged to file only (no notification spam)

## Autostart (`config.py` + `winreg`)

Toggled via the tray menu. Writes/removes the app's path from:
`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`

State persisted in `config.json` (`"autostart": true/false`).

## Dependencies (`requirements.txt`)

```
pystray
Pillow
```

Standard library covers the rest: `shutil`, `filecmp`, `fnmatch`, `threading`, `winreg`, `logging`.

## Out of Scope

- Scheduling / automatic sync (manual trigger only)
- GUI for editing config (config.json is edited directly)
- Sync of individual files in the source root (only subdirectories are synced)
