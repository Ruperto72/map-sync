# Spec: Systray-ikon — folder + sync-symbol

**Datum:** 2026-05-16  
**Status:** Godkänd

## Bakgrund

Nuvarande tray-ikon är en enkel fylld cirkel i statusfärg. Målet är en distinkt ikon som kommunicerar appens syfte (mappsynkronisering) och tillstånd genom form, inte bara färg.

## Design

**Stil:** Design C2 — konturfmapp (outline) med tillståndsspecifik inre symbol.

Mappen ritas som ett linjeskikt med svagt transparent fyllning i statusfärgen. Inuti mappen visas en symbol som varierar per tillstånd:

| Tillstånd | Färg | Symbol inuti mappen |
|-----------|------|---------------------|
| Synkad | `#4CAF50` grön | Bock (checkmark) |
| Aktiv (synkar/kontrollerar) | `#FFC107` gul | Cirkulära sync-pilar |
| Ur synk | `#FF9800` orange | Cirkulära sync-pilar |
| Fel / destination saknas | `#F44336` röd | Kryss (×) |

### Geometri — canvas 64×64 RGBA

**Mappform** (polygon):
- Kropp: `M6 20 Q6 16 10 16 L26 16 L30 12 L54 12 Q58 12 58 16 L58 52 Q58 56 54 56 L10 56 Q6 56 6 52 Z`
- Kontur: stroke-width 3.5 px i statusfärgen
- Fyllning: statusfärg med 15 % opacitet

**Bock** (synkad):
- Polyline: `(17,35) → (27,46) → (47,26)`
- Stroke-width 5 px, round linecap + linejoin

**Sync-pilar** (aktiv / ur synk):
- Övre halvcirkel: båge centroid `(32,36)`, radius 13, vänster → höger
- Nedre halvcirkel: båge centroid `(32,36)`, radius 13, höger → vänster
- Pilspetsar (polygon) vid bågändarna, fyllda i statusfärg
- Stroke-width 3.5 px

**Kryss** (fel):
- Linje 1: `(20,26) → (44,46)`
- Linje 2: `(44,26) → (20,46)`
- Stroke-width 5 px, round linecap

## Implementation

### 1. `tray.py` — ny `_make_icon()`

Ersätt nuvarande `_make_icon(color)` (cirklar) med fyra separata funktioner:

```python
_make_icon_synced()    # grön bock
_make_icon_active()    # gul sync-pilar
_make_icon_outofSync() # orange sync-pilar
_make_icon_error()     # röd kryss
```

Alla returnerar `Image.Image` (64×64 RGBA) ritade med `PIL.ImageDraw`.  
PIL saknar inbyggd anti-aliasing för linjer — rita på 128×128 och nedsampla till 64×64 med `Image.LANCZOS` för mjuka kanter.

`_ICONS`-cachen uppdateras:

```python
_ICONS = {
    "green":  _make_icon_synced(),
    "yellow": _make_icon_active(),
    "orange": _make_icon_out_of_sync(),
    "red":    _make_icon_error(),
}
```

Ingen annan kod i `tray.py` ändras.

### 2. `icon.ico` — exe-ikon

Genereras med PIL från `_make_icon_active()` (gul/aktiv — visar att appen är en sync-tool).

Spara som multi-resolution ICO: storlekar `[16, 24, 32, 48, 64, 256]`.  
Filen läggs i projektroten: `icon.ico`.

Generering sker via ett litet skript `generate_icon.py` som körs en gång och committade ICO-filen checkas in i repot.

### 3. `map-sync.spec` — lägg till `icon`

```python
exe = EXE(
    ...
    icon='icon.ico',
    ...
)
```

### 4. `build.cmd` — lägg till `--icon`

```cmd
python -m PyInstaller --onefile --noconsole --name map-sync --hidden-import pystray._win32 --icon icon.ico main.py
```

## Filer som påverkas

| Fil | Ändring |
|-----|---------|
| `tray.py` | Ny ritlogik för `_make_icon_*` |
| `icon.ico` | Ny fil (genererad, committad) |
| `generate_icon.py` | Nytt hjälpskript för ICO-generering |
| `map-sync.spec` | Lägg till `icon='icon.ico'` |
| `build.cmd` | Lägg till `--icon icon.ico` |

## Inga nya beroenden

PIL (`Pillow`) används redan. Ingen förändring av `requirements.txt` eller liknande.
