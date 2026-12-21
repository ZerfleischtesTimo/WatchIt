# Neues Modell: vom Bedarf bis ins Spiel

Modelle entstehen **prozedural** per Python in Blender, nie von Hand. Blender läuft dabei immer im Hintergrund und unsichtbar.

## Dateien der Pipeline

| Datei | Rolle |
|---|---|
| `tools/blender/stylekit.py` | Bausteine: `MeshBuilder.box`, `.beam`, `.cone`, `.lump`, `.build_object`; `material(name)` aus `data/palette.json`; `clear_scene()`; `export_asset(ob, ordner)` (schreibt `.glb` und `.blend`) |
| `tools/blender/assets_style.py` | Eine Funktion pro Modell (Tannen, Felsen, Kiste, Turmteile, Pickup, Strommast, Busch, Grasbüschel). Jede gibt ein Objekt mit richtigem Pivot zurück |
| `tools/blender/build_style_scene.py` | `make_assets()` baut alle Stil-Modelle; mit Export nach `art/style_scene/glb/` (`.glb` + `.blend`); setzt den Turm aus Teilen zusammen (`tower(a, state)`); rendert die Stil-Szene mit Cycles |
| `tools/blender/export_godot_assets.py` | Exportiert die Einzelmodelle aus der Liste `singles` und die zusammengesetzten Türme (`Tower_Ruin.glb`, `Tower_Restored.glb`) nach `godot/assets/models/` |
| `tools/blender/validate_models.py` | Validator T1–T7, S1–S2, Turntables, Kontaktbogen, Report nach `art/style_scene/validation/` |
| `tools/test/hidden_run.py` | Startet ein Programm auf einem unsichtbaren Windows-Desktop |

In Arbeit beim Schreiben dieser Anleitung (21.12.2026, noch nicht committet): `tools/blender/assets_nature.py` + `export_nature.py` für Natur-Kleinmodelle (Farn, Blumen, Pilze, Stumpf, Stamm, Birke, Fern-Tanne). `export_nature.py` exportiert nur diese Modelle und prüft Dreieckszahl, Pivot, Geschlossenheit und Material gleich selbst (Zeilen `NATURE … OK`, am Ende `NATURE-EXPORT ALLES OK`). Für eine neue Modellfamilie ist das die schlankere Vorlage als der Weg über `build_style_scene.py`.

## 1. Bedarf klären

- Steht das Modell in der Asset-Liste (`docs/gdd/11_art_audio.md`, ★ = für Playtest M2 nötig)?
- Klasse und Tri-Budget (GDD 11, «Tri-Budgets») und die Budget-Tabelle im Validator (`BUDGET` in `validate_models.py`, nach Namensbestandteil: `Env_Fir` 600, `Env_Rock` 400, `Env_Bush` 300, `Env_` 800, `Prop_` 1000, `Furn_` 800, `Veh_` 4000, `Bld_` 1200 …).
- Name: `SM_<Kat>_<Name>` (statisch) bzw. `SK_<Kat>_<Name>` (mit Skelett). Der Validator verlangt das Muster `^S[MK]_[A-Z][a-z]+_[A-Za-z0-9]+$`. Kategorien im Bestand: `Env`, `Prop`, `Bld`, `Veh`; im Validator vorgesehen auch `Furn`, `Char`.
- **Figuren erst nach 2–3 Referenzbildern vom User.**
- D7 zuerst: Wie sieht die Silhouette aus der Spielkamera aus (First-Person, Augenhöhe laut `player.eye_height_m`)?

## 2. Modell schreiben

Neue Funktion in `tools/blender/assets_style.py` (oder in einer eigenen Datei nach dem Muster von `assets_nature.py`). Vorlage: `supply_crate()`.

```
def my_prop(name="SM_Prop_MyProp"):
    """Kurzbeschreibung. Pivot Boden-Mitte."""
    mb = MeshBuilder()
    mb.box((0.9, 0.6, 0.5), loc=(0, 0, 0.25), mat="PAL_WoodWeathered", bevel=0.015)
    return mb.build_object(name)
```

**Konventionen**

- Meter, Z-up, Front −Y (in Godot +Z).
- Pivot Boden-Mitte. Wände: Kantenmitte unten. Böden: Oberkante Mitte. Bauteile: Pivot = Slot-Ursprung.
- Jedes Primitive ist eine eigene, geschlossene Insel (manifold). `MeshBuilder` sorgt dafür; eigene Geometrie muss es selbst einhalten.

**Kanten-Regel (User-Feedback 21.12.2026: «alles so KI-mässig abgerundet»)**

- Gebautes (Holz, Kisten, Blech, Fundamente): flach schattiert, höchstens 8 mm Fase, keine weichen Rundungen.
- Das erzwingt `MeshBuilder.box`: `flat=True` ist Vorgabe, die Fase wird auf `CHAMFER_MAX = 0.008` gekappt, egal welcher `bevel` übergeben wird. Ausnahme: `bevel >= BODY_BEVEL_MIN` (0.1 m) bleibt als einstufige, kantige Abschrägung erhalten (Motorhaube des Pickups).
- `flat=False` nur für Organisches. `cone` hat `flat=False` als Vorgabe, also für Gebautes ausdrücklich `flat=True` setzen.
- Organisches (Felsen, Büsche): `lump` (facettiert, `flat=True` als Vorgabe).

**Material**

- Nur Palettenmaterial `PAL_<Name>` aus `data/palette.json` → `world` (aktuell: `PinNeedle`, `PinNeedleLite`, `PinNeedleDark`, `Bark`, `WoodFresh`, `WoodWeathered`, `WoodDark`, `WoodCharred`, `Rock`, `RockDark`, `Grass`, `GrassDry`, `Dirt`, `MetalRust`, `MetalGrey`, `MetalDark`, `CrateOlive`, `CrateStencil`, `RadioBody`, `RadioFace`, `SignalRed`, `Rope`, `Glass`, `Smoke`, `Ember`, `Sky`).
- Anmalbare Flächen: Slots `PAINT_A` / `PAINT_B`.
- Fehlt eine Farbe: zuerst in `data/palette.json` ergänzen (danach `python tools/data/lint_data.py`), nie eine freie Farbe im Skript.

**Anmelden**

- Weg über die Stil-Szene: Objekt in `make_assets()` in `build_style_scene.py` in die Liste `obs` aufnehmen **und** den Namen in `singles` in `export_godot_assets.py` eintragen. (Das Grasbüschel wird in `export_godot_assets.py` gesondert erzeugt, weil es nicht in `make_assets()` steht.)
- Weg über eine eigene Familie: in `make_all()` der eigenen Asset-Datei aufnehmen (Muster `assets_nature.py` / `export_nature.py`).

## 3. Export: Blender im Hintergrund über `hidden_run.py`

Blender 5.2 liegt auf diesem Rechner unter `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`.

**Die .bat-Technik.** Der Aufruf wird nicht direkt an `hidden_run.py` übergeben: Pfade mit Leerzeichen und verschachtelte Anführungszeichen zwischen Git Bash, Python und `CreateProcess` führen sonst zu Hängern. Stattdessen:

1. Eine Batch-Datei schreiben (ausserhalb des Repos, z. B. im Temp- oder Scratch-Ordner), die ins Repo wechselt und Blender aufruft. Ausgabe in eine Log-Datei umleiten, denn `hidden_run.py` reicht die Konsolenausgabe des Programms nicht durch.

```
@echo off
cd /d C:\Users\memes\Desktop\WatchIt
"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe" --background --python tools\blender\export_godot_assets.py > "%TEMP%\watchit_blender.log" 2>&1
```

2. Die Batch-Datei an `hidden_run.py` geben (Pfad ohne Leerzeichen wählen):

```
python tools/test/hidden_run.py --timeout=600 C:\Pfad\zur\export_models.bat
```

   Startet die Batch-Datei so nicht (Exit-Code 2), den Befehlsinterpreter davorsetzen: `python tools/test/hidden_run.py --timeout=600 cmd.exe /c C:\Pfad\zur\export_models.bat`. Welche der beiden Formen am 21.12.2026 benutzt wurde, ist im Repo nicht festgehalten.

3. Log lesen. `export_godot_assets.py` endet mit einer Zeile `exportiert: [...]`; Python-Fehler stehen als Traceback im Log.

Hinweise:

- Rückgabewerte von `hidden_run.py`: Exit-Code des Programms, `124` bei Zeitüberschreitung (Vorgabe 120 s, darum `--timeout=` setzen), `3` wenn der unsichtbare Desktop nicht angelegt werden konnte (dann wird nichts gestartet), `2` wenn der Start fehlschlug.
- Die Skripte laufen auch mit dem Python-Modul `bpy` (`pip install bpy`, so in früheren Linux-Sessions): `python3 tools/blender/export_godot_assets.py`. Auf diesem Windows-Rechner ist der Weg über `blender.exe --background` der geprüfte.
- Argumente an ein Skript unter `blender.exe` stehen hinter `--` (so liest sie `build_style_scene.py`). **Achtung `validate_models.py`:** siehe Schritt 6.
- Im Repo liegt keine fertige `.bat`. Offen: ein kleines Skript `tools/blender/run_blender.sh`, das Batch-Datei und Log selbst anlegt.

## 4. Import in Godot (headless)

Neue oder geänderte `.glb` müssen importiert werden, bevor Szenen, Tests oder der Export sie sehen:

```
source tools/test/godot_env.sh
"$GODOT" --headless --path "$ROOT/godot" --import
```

Die entstandenen `*.glb.import`-Dateien mit committen.

## 5. Einbau ins Spiel

**a) Einzelstück in einer Szene.** Szenen sind Textdateien und werden von Hand ergänzt (kein Editor-Fenster). Muster aus `godot/scenes/world/KettleRidge.tscn`:

```
[ext_resource type="PackedScene" path="res://assets/models/SM_Prop_SupplyCrate.glb" id="17_llj8v"]

[node name="Crate" parent="Props" instance=ExtResource("17_llj8v")]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, -7.5, 32, 7.5)
```

- `KettleRidge.tscn` ist die Quelle der Wahrheit für die Welt (User-Entscheid). Höhe der Kuppe am Turmfuss: y = 32.
- Der Turm hängt über `godot/scenes/tower/Tower_Ruin.tscn` bzw. `Tower_Restored.tscn` am Modell `Tower_*.glb`; die Kollision baut `TowerCollision.cs` beim Start aus den Meshes. **Der Mesh-Name `SM_Bld_StairFlight` ist dort fest verdrahtet** (intakte Treppe = Rampe), die Treppenmasse spiegeln `stair_flight()` in `assets_style.py`. Wer die Treppe ändert, prüft die Turm-Schritte in `run_tests.sh`.

**b) Gebackene Streuung (Tannen, Büsche, Felsen, Gras).** Die MultiMeshes in `godot/assets/map/*.res` enthalten das Mesh aus der `.glb` zum Zeitpunkt des Backens (`godot/tools/bake_world.gd`, `_bake_multimeshes`). Nach einer Änderung an `SM_Env_FirA/B/C`, `SM_Env_BushA`, `SM_Env_RockA/B`, `SM_Env_GrassTuft` müssen die Ressourcen neu gebacken werden:

```
"$GODOT" --headless --path "$ROOT/godot" --script res://tools/bake_world.gd
```

- **Nie mit `--scene` oder `--env` aufrufen**, ohne den Code zu lesen: `--scene` baut `KettleRidge.tscn` neu auf (ohne `Backdrop`, `Scatter` und alle Handänderungen), `--env` überschreibt `assets/env/evening.tres` mit dem alten Standard-Himmel und Exponential-Nebel.
- Offen: `NEXT_TODO.md` (Übergabe, Punkt 5) sagt «Bake immer mit Fenster/Xvfb, nicht `--headless`», der Kopf von `bake_world.gd` nennt den Aufruf mit `--headless`. Auf diesem Windows-Rechner ist der Bake seit der Fenster-Regel nicht mehr gelaufen. Vor dem ersten Bake: Ergebnis mit `git diff --stat godot/assets/map` und einem Bild prüfen; falls headless nicht geht, den Lauf über `hidden_run.py` versuchen.
- Die Wald-Kollision (`ForestCollision.cs`) liest die Positionen aus den MultiMeshes und erkennt sie am Knotennamen (Präfixe für Tannen und Felsen). Knoten nicht umbenennen.

**c) Streuung zur Laufzeit (Kleinbewuchs, Fern-Tannen).** In Arbeit, noch nicht committet: `godot/src/World/Scatter.cs` (Node `Scatter` in `KettleRidge.tscn`) streut Modelle als MultiMesh nach `data/tuning.json` → `scatter.layers` (Felder: `id`, `models`, `count`, `ground` = `meadow` | `forest` | `edge` | `any` | `far`, `inner_m`, `outer_m`, `min_scale`, `max_scale`, `trunk_clear_m`, `inward_bias`, `visibility_m`, `chunk_m`, `cast_shadow`). Ein neues Kleinmodell kommt dann ohne Szenenänderung ins Spiel: Name in `models` einer Schicht eintragen. Fehlt die `.glb`, wird die Schicht ausgelassen (Log «Streuung: Schicht … ausgelassen»).

**d) Platzhalter ersetzen.** Feldbett, Feldfunkgerät, Sammelstellen und Kabinenlampe sind Quader bzw. ein Zylinder, die der Code aus Tuning-Werten baut (`Bed.cs`, `Radio.cs`, `ResourceNode.cs`, `DayLight.BuildLamp`). Ein Modell dafür ersetzt das `MeshInstance3D` im Code; die Kollisionsform bleibt eine einfache Box.

## 6. Validator und Detail-Regeln

**Validator** `tools/blender/validate_models.py` (muss grün sein, 0 harte Fehler):

| Regel | Prüft |
|---|---|
| T1 | Name nach Muster |
| T2 | Transforms angewendet (Ort 0, Rotation 0, Skalierung 1) |
| T3 | Pivot (je nach Art: Boden-Mitte, Deck = Oberkante Mitte, …) |
| T4 | Tri-Budget |
| T5 | nur `PAL_*`, `PAINT_A`, `PAINT_B` |
| T6 | geschlossen (jede Kante hat genau zwei Flächen) |
| T7 | Normalen zeigen nach aussen |
| S1, S2 | Warnungen: Fasen vorhanden, Grösse plausibel (Tabelle `SIZE`) |

Was man wissen muss:

- Der Validator liest die **`.blend`-Dateien** aus `art/style_scene/glb/` (Vorgabe), nicht die `.glb` in `godot/assets/models/`. Diese `.blend` schreibt nur `build_style_scene.py` (ohne `--no-export`), das dabei auch die Stil-Szene mit Cycles rendert. `export_godot_assets.py` ruft `make_assets(export=False)` auf und aktualisiert sie **nicht**.
- Stand 21.12.2026: `art/style_scene/glb/` stammt noch von vor dem Kanten-Umbau, und der Validator ist seither nicht gelaufen (`NEXT_TODO.md`, Paket 0). Er braucht Pillow in Blenders Python (Turntables); ohne Pillow nur mit `--no-turntable`.
- **Stolperstein unter `blender.exe`:** `validate_models.py` nimmt das erste Argument ohne `--` aus `sys.argv` als Quellordner. Unter `blender.exe --background --python tools\blender\validate_models.py` ist das der Skriptpfad selbst; der Validator findet dann 0 Modelle und meldet trotzdem `FAILS 0`. Im Report muss darum die Zeile «Quelle: … · N Modelle» mit N > 0 stehen. Sauber läuft er als Python-Modul (`python3 tools/blender/validate_models.py`, braucht `bpy`); für `blender.exe` muss das Skript erst die Argumente hinter `--` lesen lernen (offen).
- Report: `art/style_scene/validation/report.md`, Kontaktbogen `contact_sheet.png`, Turntables `tt_<Name>.png`. Mit committen.

**Detail-Regeln D1–D8** (vor der Abgabe selbst prüfen, am Turntable und im Engine-Bild):

| Regel | Frage |
|---|---|
| D1 | Durchdringen sich sichtbare Teile? (darf nicht) |
| D2 | Sind Vertiefungen wirklich vertieft (nicht nur aufgemalt)? |
| D3 | Folgen Bänder und Beschläge der Oberfläche? |
| D4 | Haben modulare Teile definierte Volumen (passen ans Raster)? |
| D5 | Schwebt etwas? |
| D6 | Stimmen die Massstäbe untereinander (Bretter, Griffe, Stufen)? |
| D7 | Liest sich die Silhouette aus der Spielkamera? |
| D8 | Hat jede Form einen Grund? |

## 7. Vorher/Nachher-Bild nach `art/engine/`

Vor der Änderung und danach dieselbe Aufnahme machen (gleiche Szene, Kamera, Uhrzeit). Details zu `capture.sh` in `ambiente_und_bilder.md`.

```
OUT="$(cygpath -m "$PWD")/art/engine"
tools/test/capture.sh res://scenes/game/Game.tscn "$OUT/Vorher_MyProp.png" --frames=40 --solo --bot --bot-walk-s=0 --hour=15 --tp=-7,32.3,10,200
```

- `--tp=x,y,z,gier` stellt den Spieler vor das Modell (Kuppe: y ≈ 32.3). Die Werte oben sind ein Beispiel, nicht geprüft.
- Vergleichsbilder im Bestand heissen `art/engine/Compare_<Thema>_<JJJJ-MM-TT>.png`. Für das Zusammensetzen gibt es kein Skript im Repo (offen); bisher von Hand mit Pillow.
- Bilder ansehen, bevor sie committet werden: D1, D5, D7 fallen erst in der Engine auf.

## 8. Abschluss

`CREDITS.md` nur anfassen, wenn fremdes Material dazukommt (Modelle sind eigene, prozedurale Arbeit). Dann der Standard-Durchlauf: `tools/test/run_tests.sh` → Commit → Push → `tools/build/export_build.sh`. `NEXT_TODO.md` nachführen (neues Modell unter «Fertig», offene Punkte ehrlich nennen).

## Checkliste

- [ ] Name `SM_<Kat>_<Name>`, Klasse und Tri-Budget geklärt
- [ ] Funktion im Asset-Skript, Pivot und Front nach Konvention
- [ ] Gebautes flach schattiert, Fase ≤ 8 mm; nur Organisches weich
- [ ] Nur `PAL_*` bzw. `PAINT_A` / `PAINT_B`; neue Farben in `data/palette.json`
- [ ] In der Export-Liste angemeldet
- [ ] Export mit Blender `--background` über `hidden_run.py` (.bat), Log gelesen
- [ ] Godot `--headless --import`, `.import`-Dateien dabei
- [ ] Eingebaut (Szene, Bake oder `scatter.layers`); bei gebackenen Modellen neu gebacken, ohne `--scene` / `--env`
- [ ] Validator grün und «N Modelle» > 0; D1–D8 am Bild geprüft
- [ ] Vorher/Nachher-Bild in `art/engine/`
- [ ] `run_tests.sh` «ALLE TESTS OK», `NEXT_TODO.md`, Commit, Push, Export
