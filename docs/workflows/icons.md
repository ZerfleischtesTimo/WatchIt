# Icons rendern

Die HUD-Icons (Hotbar, Rucksack, Werkzeugliste, Baumenü) sind **gerenderte Bilder der eigenen Modelle**, keine fremden Grafiken. Darum braucht es keinen Lizenzeintrag. `UI/HudIcons.cs` lädt `res://assets/icons/<id>.png`; fehlt die Datei, zeigt das HUD das Platzhalterfeld mit zwei Buchstaben.

## Dateien

| Datei | Rolle |
|---|---|
| `tools/blender/render_icons.py` | Sammelt die Kennungen aus `data/*.json`, rendert je Kennung ein Bild nach `godot/assets/icons/<id>.png`, schreibt `art/review/icons_manifest.json` |
| `tools/blender/icon_map.json` | Zuordnung Kennung → Modell, Alias oder Stellvertreter; alle Werte für Kamera, Licht, Kontur (`render`) und Kontaktbogen (`sheet`) |
| `tools/blender/icon_proxies.py` | Stellvertreter-Objekte nur fürs Icon (Wand, Boden, Tür, Fenster, Treppe, Möbel …), kantig, nur `PAL_`-Farben. Keine Spielmodelle, werden nie exportiert |
| `tools/blender/icons_contact_sheet.py` | Kontaktbogen `art/review/icons_kontaktbogen.png` auf Slot-Braun, je Icon gross und in 48 px (System-Python mit Pillow) |

## Ablauf

```
bash tools/blender/run_blender.sh tools/blender/render_icons.py
python tools/blender/icons_contact_sheet.py
```

Danach Godot headless mit `--import` (sonst kennt das Spiel die neuen Bilder nicht), dann der Standard-Durchlauf. Blender nie direkt starten.

- Nur einzelne neu rendern: `--only=axe,wood`. Nur die Zuordnung zeigen, ohne zu rendern: `--list`.
- Das Log nennt je Kennung `ICON <id> <art> <quelle>`; `model` = ausgeliefertes `.glb`, `proxy` = Stellvertreter, ein Stern = Rückfall. `ICON-WARNUNG Rand berührt` heisst: etwas ist abgeschnitten.
- Kontaktbogen ansehen, vor allem die kleine Probe rechts (48 px, so gross ist ein Slot). Beschriftung weiss = Modell, gelb = Stellvertreter, blau = Alias, rot = Rückfall oder fehlt.

## Welche Kennungen

Materialien und Nahrung (`materials.json`), Werkzeuge, Ausbauten, Technik und Bestellware (`equipment.json`), Rezepte (`materials.crafting`), Möbel (`furniture.json`), Bauteile (`buildparts.json`). Das Baumenü (`UI/BuildTab.cs`) fragt bei Rezepten nach dem Werkzeug bzw. dem ersten Ergebnis, sonst nach der Kennung des Eintrags; die Rezept-Kennungen bekommen trotzdem ein Bild (Kopie des Ergebnisses), falls sie später direkt gebraucht werden.

## Zuordnung (Reihenfolge je Kennung)

1. `model` in `icon_map.json` (Name des `.glb` oder `{model, rot, az, el, fill, roll}`).
2. Namensregel wie `ToolService.HeldModel`: Werkzeug → `SM_Tool_<Pascal>`, sonst `SM_Item_<Pascal>`. Ein neues Modell mit passendem Namen wird also von selbst genommen.
3. `alias` (Bild einer anderen Kennung); Rezepte erben ihr Ergebnis ohne Eintrag.
4. `proxy`: Stellvertreter aus `icon_proxies.py`, `"bauer"` oder `["bauer", argumente …]` oder `{proxy, az, el, fill, roll}`.
5. `fallback_prefix` (z. B. `wall_` → Bretterwand), zuletzt `fallback` (Versorgungskiste).

**Neues Ding:** Hat es ein Modell mit passendem Namen, reicht neu rendern. Sonst Eintrag unter `model`, `alias` oder `proxy`. Bekommt ein Möbel oder Bauteil später ein echtes Modell, den `proxy`-Eintrag durch `model` ersetzen.

## Bildregeln

- 128 × 128 px, durchsichtiger Grund, gerendert in vierfacher Grösse und gemittelt.
- Eine Ansicht für alle: orthografisch von vorne rechts oben (`az`, `el`). Abweichungen nur, wenn die Form sonst nicht lesbar ist (gerade Treppe, Satteldach).
- Das Objekt füllt 80 % der Bildkante (`fill`), mittig.
- Lange, schmale Werkzeuge (Axt, Säge, Rute) liegen schräg im Bild (`roll_groups`, `roll_aspect`, `roll_deg`), sonst bleibt bei 48 px nur ein Strich.
- Warmes Licht ohne Schlagschatten, dunkle Kontur (`outline_px`), damit das Icon auf dem dunkelbraunen Slot steht. Glas wird fürs Icon deckender gemacht (`min_alpha`).
- Stellvertreter: wenige grosse Formen, zwei Töne im Wechsel (Bretter), ein Farbakzent. Was bei 48 px nicht mehr zu sehen ist, weglassen.
