# map-sync

Windows-systray-verktyg som synkroniserar mappar i bakgrunden. Kopiera en källkatalog (eller valda undermappar) till en destination och håll dem i synk — automatiskt eller manuellt.

## Funktioner

- Synkroniserar alla eller valda undermappar från källa till destination
- Automatisk kontroll i bakgrunden med konfigurerbart intervall
- Tray-ikon visar synkstatus (grön / gul / orange / röd)
- Windows-notifikationer när synken är klar eller om något gått ur synk
- Autostart med Windows via registret
- Exkludera filer via glob-mönster (t.ex. `*.ini`, `thumbs.db`)

## Snabbstart

1. Placera `map-sync.exe` och `config.json` i samma mapp.
2. Redigera `config.json`:

```json
{
  "source": "C:/källa",
  "destination": "D:/backup",
  "folders": "all",
  "exclude_patterns": ["*.ini", "thumbs.db", "desktop.ini"],
  "check_interval_seconds": 300,
  "auto_check": true,
  "autostart": false
}
```

3. Kör `map-sync.exe` — ikonen dyker upp i systemfältet.

## Konfiguration

| Nyckel | Typ | Beskrivning |
|--------|-----|-------------|
| `source` | sträng | Källmapp |
| `destination` | sträng | Destinationsmapp |
| `folders` | `"all"` eller lista | Vilka undermappar att synka |
| `exclude_patterns` | lista | Glob-mönster för filer att hoppa över |
| `check_interval_seconds` | heltal | Sekunder mellan automatiska kontroller (standard: 300) |
| `auto_check` | bool | Aktivera automatisk kontroll i bakgrunden |
| `autostart` | bool | Starta med Windows (sätts via menyn) |

`folders: "all"` synkar alla undermappar i `source` och raderar undermappar i `destination` som inte längre finns i `source`. Ange en lista för att synka bara specifika mappar.

## Tray-ikon

| Färg | Betydelse |
|------|-----------|
| Grön | Synkad — källan och destinationen är identiska |
| Gul | Aktiv — synkar eller kontrollerar just nu |
| Orange | Ur synk — skillnader funna, synk ej körd ännu |
| Röd | Fel — destination saknas eller är ej nåbar |

## Bygga från källkod

```bash
pip install -r requirements.txt
python main.py          # Kör direkt
build.cmd               # Bygg map-sync.exe med PyInstaller
```

Kräver Python 3.11+ och Windows.

## Tester

```bash
pytest tests/ -v
```

## Synkbeteende

Synken är **destructiv i destinationsmappen**: filer och mappar som finns i destination men inte i källan raderas. Filer kopieras bara om de saknas eller skiljer sig (shallow-jämförelse via `filecmp`).
