# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Kommandon

```bash
# Kör appen (utan att bygga exe)
python main.py

# Kör alla tester
pytest tests/ -v

# Kör ett enskilt test
pytest tests/test_sync_engine.py::test_check_in_sync -v

# Bygg exe (Windows, kräver PyInstaller)
build.cmd

# Generera om icon.ico efter ändringar i ikondesign
python generate_icon.py
```

## Arkitektur

Appen är ett Windows-systray-verktyg som synkroniserar mappar. Startpunkten är `main.py` → `TrayApp.run()` som blockerar tråden via pystray.

**Moduler och ansvar:**

- **`config.py`** — `Config`-dataclass + `load()`/`save()` mot `config.json`. Vid fryst exe (PyInstaller) löses sökvägen relativt `sys.executable`, annars relativt källfilen. `set_autostart()` skriver Windows-registret (`HKCU\...\Run`).

- **`sync_engine.py`** — All filoperationslogik. `run(cfg)` kopierar/tar bort filer och returnerar `SyncResult`. `check(cfg)` jämför källa mot destination utan att ändra något och returnerar `CheckResult`. Synken är destructiv: filer i destination som saknas i källan raderas.

- **`tray.py`** — `TrayApp` hanterar tray-ikonen, menyn och bakgrundstrådar. `_watcher()`-tråden kör `check()` automatiskt med intervall från `cfg.check_interval_seconds`. Ikonerna genereras av `_render_icon(color_hex, symbol)` via PIL-supersampling (128×128 → 64×64 LANCZOS).

- **`logger.py`** — Tunn wrapper runt Pythons `logging`. `setup()` aktiverar roterande fillogg (`map_sync.log`, max 1 MB × 3). `set_notify()` kopplar in en callback för Windows-notifikationer från pystray.

**Ikontillstånd och färger:**

| Tillstånd | Färg | Symbol |
|-----------|------|--------|
| Synkad | `#4CAF50` grön | Bock |
| Synkar / kontrollerar | `#FFC107` gul | Sync-pilar |
| Ur synk | `#FF9800` orange | Sync-pilar |
| Fel / destination saknas | `#F44336` röd | Kryss |

**Trådar:**
- Huvud-tråden kör pystray (blockerar).
- `_watcher()` sover `check_interval_seconds` och anropar `_do_check()` om `auto_check=True`.
- `_do_sync()` och `_do_check()` startas i separata daemon-trådar från menyåtgärder. `_lock` (threading.Lock) skyddar `_syncing`, `_checking`, `_check_result`, `_last_sync`, `_status`.

## Konfiguration

`config.json` läggs bredvid exe-filen (eller källkoden under utveckling). Nyckelvärdena:

```json
{
  "source": "C:/sökväg/till/källa",
  "destination": "C:/sökväg/till/destination",
  "folders": "all",
  "exclude_patterns": ["*.ini", "thumbs.db"],
  "check_interval_seconds": 300,
  "auto_check": true,
  "autostart": false
}
```

`folders` kan vara `"all"` (synka alla undermappar i source) eller en lista med mappnamn.

## Bygga exe

`build.cmd` anropar PyInstaller med `--onefile --noconsole`. Specfilen `map-sync.spec` är det alternativa sättet att bygga — båda pekar på `icon.ico`. Om ikondesignen ändras: kör `python generate_icon.py` och committa den uppdaterade `icon.ico` innan du bygger.

## Testning

Tester finns i `tests/`. `test_sync_engine.py` använder `tmp_path`-fixture och testar verklig filsystemslogik — ingen mocking. `test_tray_icons.py` importerar `tray`-modulen direkt och validerar PIL-ikonernas storlek, läge och färg.
