# Neues Modell: vom Bedarf bis ins Spiel

Modelle entstehen **prozedural** per Python in Blender, nie von Hand. Blender läuft dabei immer im Hintergrund und unsichtbar.

## Oberflächen und Natur (seit 22.12.2026)

Stilregeln: `docs/art/stil_reich.md` (geht älteren Angaben zu Farbflächen und Budgets vor).

| Schritt | Befehl |
|---|---|
| Wiederholbare Oberflächen (Holz, Stein, Blech, Stoff) | `python tools/textures/gen_surfaces.py [--only=…]` |
| Zweige, Blätter, Gras, Blumen als Atlas | `python tools/textures/gen_foliage.py [--only=fir]` |
| Bodenbilder Wiese, Wald, Erde | `python tools/textures/gen_ground.py` |
| Fernbilder der Tannen (nach jeder Änderung am Tannen-Atlas oder an `fir()`) | `bash tools/blender/run_blender.sh tools/blender/render_treecards.py --out=<ordner>`, dann `python tools/textures/gen_treecards.py <ordner>` |
| Godot-Materialien `PAL_*.tres` und Importeinstellungen | `python tools/textures/gen_materials.py` (nach jeder Paletten-, Textur- oder neuen Modelldatei) |
| Natur exportieren | `bash tools/blender/run_blender.sh tools/blender/export_trees.py [--only=…]` (`assets_trees.py`, `assets_forest.py`) |
| Alle Familien | `bash tools/blender/export_all.sh` |

Welche Oberfläche eine Palettenfarbe trägt, steht in `data/palette.json` (`surface`). Danach Godot headless `--import`, bei neuen Texturen zweimal. Dreiecks-Obergrenzen, die von der Gruppe abweichen, stehen in `tools/blender/budgets.py`.

## Dateien der Pipeline

| Datei | Rolle |
|---|---|
| `tools/blender/stylekit.py` | Bausteine: `MeshBuilder.box`, `.beam`, `.cone`, `.lump`, `.build_object`; `material(name)` aus `data/palette.json`; `clear_scene()`; `export_asset(ob, ordner)` (schreibt `.glb` und `.blend`) |
| `tools/blender/assets_style.py` | Eine Funktion pro Modell (Tannen, Felsen, Kiste, Turmteile, Pickup, Strommast, Busch, Grasbüschel). Jede gibt ein Objekt mit richtigem Pivot zurück |
| `tools/blender/build_style_scene.py` | `make_assets()` baut alle Stil-Modelle; mit Export nach `art/style_scene/glb/` (`.glb` + `.blend`); setzt den Turm aus Teilen zusammen (`tower(a, state)`); rendert die Stil-Szene mit Cycles |
| `tools/blender/export_godot_assets.py` | Exportiert die Einzelmodelle aus der Liste `singles` und die zusammengesetzten Türme (`Tower_Ruin.glb`, `Tower_Restored.glb`) nach `godot/assets/models/` |
| `tools/blender/validate_models.py` | Validator T1–T7, S1–S2 auf den ausgelieferten `.glb` in `godot/assets/models/`; Report nach `art/style_scene/validation/report.md`; Turntables und Kontaktbogen nur mit Pillow |
| `tools/blender/assets_stone.py` | Steine: `chip_stone` (kantiger Bruchstein aus abgeschlagenen Ebenen, `world_cuts` = gemeinsame Kluft mehrerer Blöcke), `moss_pad`, `fit_box` / `fit_size` (feste Aussenmasse nach dem Bau) |
| `tools/blender/surfacekit.py` | Oberfläche: UV je Material, gebackene Verschattung und Farbabweichung in den Vertexfarben, `export_glb` (alle Export-Skripte gehen hier durch) |
| `tools/blender/cozykit.py` | Bausteine für reiche Requisiten: Drehkörper `turn`, Rohr `tube`, Rundholz `log`, Bretter `plank`, Stoff `sheet`, `cushion`, `throw`, dazu Bücher, Becher, Gläser, Kerzen, Seile |
| `tools/blender/assets_trees.py`, `assets_forest.py`, `export_trees.py` | Ganze Natur: Bäume, Sträucher, Farn, Gras; Felsen, Totholz, Blumen, Schilf, Pilze |
| `tools/blender/assets_camp.py`, `assets_work.py`, `assets_cozy.py`, `assets_furn.py`, `assets_home.py`, `assets_small.py`, `assets_crate.py`, `export_cozy.py` | Möbel, Lager, Werkplatz, Kochstelle, Sammelstellen, Kisten |
| `tools/blender/assets_tools.py`, `export_tools.py` | Werkzeuge und Trag-Gegenstände. Weitere Familien: `export_build.py` (Bauteile), `export_roof.py` (Satteldach aus Feldern, `assets_roof.py`), `export_godot_assets.py` (Turm), `export_pond.py`, `export_birds.py`, `export_character.py`, `export_wildlife.py` (Reh, Hase), `export_vehicle.py` |
| `tools/blender/assets_yard.py`, `assets_patio.py`, `export_yard.py` | Aussenteile: Zaun, Wege, Laternen, Bank; Feuerschale, Badezuber, Schaukel, Rosenbogen, Windspiel, Regentonne, Trockenmauer |
| `tools/blender/export_all.sh` | Alle Familien, mehrere Blender-Läufe gleichzeitig. `export_all.sh cozy tools` nur einzelne |
| `tools/blender/budgets.py` | Dreiecks-Obergrenzen je Modellname, geht allen anderen Tabellen vor |
| `tools/blender/render_review.py`, `rv.sh` | Prüfbilder einzelner Modelle aus der `.glb` (zwei Ansichten, neutrales Licht) und Kontaktbogen, siehe Schritt 6 |
| `tools/blender/run_blender.sh` | Startet ein Blender-Skript mit `--background` auf dem unsichtbaren Desktop, zeigt das Log, reicht den Exit-Code durch |
| `tools/test/hidden_run.py` | Startet ein Programm auf einem unsichtbaren Windows-Desktop |
| `tools/test/compare.py` | Setzt Vorher/Nachher- und Kachelbilder mit Beschriftung zusammen |

Stilregeln: `docs/art/stil_reich.md`.

## 1. Bedarf klären

- Steht das Modell in der Asset-Liste (`docs/gdd/11_art_audio.md`, ★ = für Playtest M2 nötig)?
- Klasse und Tri-Budget (GDD 11, «Tri-Budgets»). Der Validator liest die Tabellen aus `BUDGET_SOURCES` (`validate_models.py`); ein Eintrag je Modellname geht jedem Präfix vor, und von mehreren Namens-Tabellen gilt die letzte der Liste (`budgets.py`). Stand 21.12.2026: Werkzeuge `SM_Tool_` 450, `SM_Prop_` 600, Gegenstände 200, Felsen `SM_Env_RockA/B` 340, `SM_Env_MossRock` 200, `SM_Env_PondStones` 300, Sammelstellen je Name 280 bis 560 (`export_props.py`), Bäume je Name in `export_forest.py`. Ursprüngliche Reihenfolge: 1. genauer Modellname in `BUDGET` von `tools/blender/assets_nature.py` (Natur-Kleinmodelle, z. B. `SM_Env_FernA` 120, `SM_Env_FirFar` 40), 2. Präfix in `BUDGET` von `tools/blender/export_camp.py` (`SM_Prop_` 600, `SM_Res_` 300), 3. Liste `BUDGET` in `validate_models.py` nach Namensbestandteil (`Env_Fir` 600, `Env_Rock` 400, `Env_Bush` 300, `Env_` 800, `Furn_` 800, `Veh_` 4000, `Bld_` 1200 …), 4. 1000. Ein neues Natur- oder Lager-Modell bekommt sein Budget also im Export-Skript, nicht im Validator; die Tabellen werden als Text gelesen, nichts wird doppelt gepflegt.
- Erwartete Grösse (Warnung S2): Liste `SIZE` in `validate_models.py`, grösste Ausdehnung in Metern. Für ein neues Modell dort einen Eintrag mit dem Entwurfsmass und rund einem Viertel Spielraum ergänzen (spezielle Namen vor allgemeinen, `Env_FirFar` vor `Env_Fir`). Ohne Eintrag gilt für `Prop_*` 0.1 bis 2.5 m, für `Res_*` 0.2 bis 1.6 m, sonst 0.05 bis 30 m.
- Name: `SM_<Kat>_<Name>` (statisch) bzw. `SK_<Kat>_<Name>` (mit Skelett). Der Validator verlangt das Muster `^S[MK]_[A-Z][a-z]+_[A-Za-z0-9]+$`. Kategorien im Bestand: `Env`, `Prop`, `Bld`, `Veh`; im Validator vorgesehen auch `Furn`, `Char`.
- **Figuren erst nach 2–3 Referenzbildern vom User.**
- D7 zuerst: Wie sieht die Silhouette aus der Spielkamera aus (First-Person, Augenhöhe laut `player.eye_height_m`)?

## 2. Modell schreiben

Neue Funktion in `tools/blender/assets_style.py` (oder in einer eigenen Datei nach dem Muster von `assets_cozy.py`). Vorlage: `supply_crate()`.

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
- Weg über eine eigene Familie: in `make_all()` der eigenen Asset-Datei aufnehmen (Muster `assets_cozy.py` / `export_cozy.py`).

### Bauteile und Möbel des Bausystems (`SM_Build_<id>`, `SM_Furn_<id>`)

Diese Modelle heissen nach ihrer Daten-Id (`buildparts.json` / `furniture.json`, snake_case; Zustände mit Endung `_Broken` / `_Boarded`) und müssen genau in den Quader passen, den das Spiel als Platzhalter und Kollision nutzt.
Wände mit Öffnung haben zusätzlich je Verkleidung ein Modell (`_Logs`, `_Shingles`, `_Metal`, `_Stone`, `_Timber`, siehe `buildparts.json → cladding`); eine neue Öffnungswand braucht alle fünf. Eckmodelle je Verkleidung (`SM_Prop_Corner*`, `assets_wall.py`) sind freiwillig.

- Funktion in `tools/blender/assets_build.py` (Dict `PARTS`, Zustände in `VARIANTS`) bzw. `assets_furn.py` (Dict `FURNITURE`) oder `assets_home.py` (Dict `HOME`, Einrichtung für Häuser) oder `assets_small.py` (Dict `SMALL`, Kleinzeug für Tische) eintragen.
- Sollmasse kommen aus `tools/blender/build_shapes.py` (liest `tuning.json → build.place`, `buildparts.json`, `furniture.json`). Eine gewollte Abweichung dort in `expect` mit Begründung eintragen, nicht im Modell verstecken.
- Export: `bash tools/blender/run_blender.sh tools/blender/export_build.py` (`--only=parts`, `furn` oder `tower`). Muss mit `BUILD-EXPORT ALLES OK` enden. `--only=tower` schreibt auch `Tower_Core_*.glb` und `data/tower_parts.json` neu.
- Bilder: `tools/blender/render_tower_parts.py --out=art/review/<datum>` (Turm alt gegen neu, Baukasten-Szene, Böden).
- Der Validator prüft diese Namen in T1 gegen die Daten-Ids und in T3 gegen den Quader.

## 3. Export: Blender im Hintergrund über `run_blender.sh`

Ein Aufruf, aus Git Bash im Repo-Wurzelordner:

```
tools/blender/run_blender.sh tools/blender/export_godot_assets.py
tools/blender/run_blender.sh tools/blender/build_style_scene.py --no-export
```

Was der Wrapper tut:

1. Schreibt eine `.bat` in einen Temp-Ordner: `cd /d` ins Repo, dann `blender.exe --background --python-exit-code 1 --python <skript> -- <argumente> > log 2>&1`. Die `.bat` ist nötig, weil Pfade mit Leerzeichen und verschachtelte Anführungszeichen zwischen Git Bash, Python und `CreateProcess` sonst zu Hängern führen, und weil `hidden_run.py` die Konsolenausgabe nicht durchreicht.
2. Startet sie über `python tools/test/hidden_run.py --timeout=… cmd.exe /d /c <bat>` auf dem unsichtbaren Desktop.
3. Gibt das Log aus; die letzte Zeile nennt Exit-Code und Log-Datei (`run_blender: Exit-Code 0, Log: …`).

Hinweise:

- Blender-Pfad: Vorgabe `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`, überschreibbar mit `BLENDER=<pfad>`. Zeitlimit `BLENDER_TIMEOUT` (Sekunden, Vorgabe 900), Log-Datei `BLENDER_LOG`.
- Exit-Codes: `0` in Ordnung; `1` Python-Fehler im Skript (Traceback steht im Log); `sys.exit(n)` des Skripts kommt als `n` an; `124` Zeitüberschreitung; `3` der unsichtbare Desktop liess sich nicht anlegen (dann wird nichts gestartet); `2` Start fehlgeschlagen oder Blender nicht gefunden.
- Argumente für das Skript einfach anhängen; der Wrapper setzt das `--` davor. Ein Skript liest sie mit `sys.argv[sys.argv.index("--") + 1:]`. Argumente mit doppelten Anführungszeichen gehen nicht durch die `.bat`.
- Log lesen: `export_godot_assets.py` endet mit einer Zeile `exportiert: [...]`, `export_cozy.py` mit `ALLES OK`.
- Blenders eigenes Python hat **kein Pillow**. Skripte, die Bilder zusammensetzen, müssen ohne auskommen oder das im System-Python tun (`tools/test/compare.py`).
- Die Skripte laufen auch mit dem Python-Modul `bpy` (`pip install bpy`, so in früheren Linux-Sessions): `python3 tools/blender/export_godot_assets.py`. Auf diesem Windows-Rechner ist der Weg über `run_blender.sh` der geprüfte.
- Nie `blender.exe` von Hand ohne `--background` und ohne `hidden_run.py` starten.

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

- Für neue Meshes reicht der Aufruf ohne Schalter. `--env` und `--scene` braucht es dafür nicht; sie sind ohne `--force` nur ein Vergleichslauf nach `user://bake_preview/` und überschreiben erst mit `--force` (`evening.tres`, `mat_*.tres`, `KettleRidge.tscn`). Ablauf und Grenzen in `ambiente_und_bilder.md` («`evening.tres`»).
- Offen: `NEXT_TODO.md` (Übergabe, Punkt 5) sagt «Bake immer mit Fenster/Xvfb, nicht `--headless`», der Kopf von `bake_world.gd` nennt den Aufruf mit `--headless`. Auf diesem Windows-Rechner ist der Bake seit der Fenster-Regel nicht mehr gelaufen. Vor dem ersten Bake: Ergebnis mit `git diff --stat godot/assets/map` und einem Bild prüfen; falls headless nicht geht, den Lauf über `hidden_run.py` versuchen.
- **Tannen brauchen kein Neubacken mehr (seit 21.12.2026):** `VegetationTint.cs` ersetzt beim Start das gebackene Mesh der Knoten aus `tuning.json` → `tint.models` (`Forest_FirA/B/C` → `SM_Env_FirA/B/C`) durch das aktuelle Mesh aus der `.glb`. Nach einer Änderung an den Tannen genügt also Export und `--import`. Pivot und Höhe müssen gleich bleiben, weil Lage und Skala weiter aus dem gebackenen Puffer kommen. Headless (Tests) bleibt das gebackene Mesh, die Kollision hängt nicht daran. Büsche, Felsen und gebackenes Gras stehen nicht in `tint.models`; wer sie ändert, trägt sie dort ein oder backt neu.
- Die Wald-Kollision (`ForestCollision.cs`) liest die Positionen aus den MultiMeshes und erkennt sie am Knotennamen (Präfixe für Tannen und Felsen). Knoten nicht umbenennen.

**c) Streuung zur Laufzeit (Kleinbewuchs, Einzelbäume, Fern-Tannen).** `godot/src/World/Scatter.cs` (Node `Scatter` in `KettleRidge.tscn`) streut Modelle als MultiMesh nach `data/tuning.json` → `scatter.layers` (Felder: `id`, `models`, `count`, `ground` = `meadow` | `forest` | `edge` | `any` | `far`, `inner_m`, `outer_m`, `min_scale`, `max_scale`, `trunk_clear_m`, `inward_bias`, `visibility_m`, `chunk_m`, `cast_shadow`; optional `tint` = Farbfaktor `[r, g, b]` für die ganze Schicht und `collide` = `[Radius, Höhe]` in Metern bei Skala 1). Mit `collide` wird der Stamm fest: `Scatter` meldet ihn bei `ForestCollision.AddTrunk` an, er bekommt wie die Tannen nur in Spielernähe einen Zylinder und hält `scatter.node_clear_m` Abstand zu Sammelstellen. So stehen Kiefern, Eichen, Birken, tote Bäume und Strünke in der Welt. Neue Schichten immer **ans Ende** der Liste setzen: Der Zufallsstartwert hängt am Listenplatz, sonst verschiebt sich alles dahinter (auch Bäume, auf die sich Tests verlassen). Standorte einer festen Schicht listet `--list-scatter=<id>`. Ein neues Kleinmodell kommt dann ohne Szenenänderung ins Spiel: Name in `models` einer Schicht eintragen. Fehlt die `.glb`, wird die Schicht ausgelassen (Log «Streuung: Schicht … ausgelassen»).

**c2) Weiher.** Modelle mit Pivot auf dem Wasserspiegel (`tools/blender/assets_pond.py`, Export `export_pond.py`; Validator-Pivot-Art «water», Teile reichen bis 0.4 m unter den Pivot). Standorte stehen in `tuning.json` → `pond.props` als `[x, z, Drehung, Skala]`, die Höhe ist der Pegel. Die heutigen Standorte sind aus `godot/assets/map/heights_core.bin` gerechnet (513 × 513 Float32 über 640 m, Zeile = z): Schilf bei 3–30 cm Wassertiefe, Seerosen ab 50 cm, Steine an der Wasserlinie.

**c3) Unterwuchs.** Jungtannen (`SM_Env_FirYoungA/B`), Wiesenblumen (`SM_Env_FlowersA/B`), Reisig (`SM_Env_BranchPile`), bemooster Findling (`SM_Env_MossRock`) und Beerenstrauch als Dekor (`SM_Env_BerryBush`) stehen in `tools/blender/assets_trees.py` und `assets_forest.py`, Export `export_trees.py` (prüft zusätzlich höchstens 3 Materialien je Modell). Gedacht für `scatter.layers`. Der Findling reicht 0.15 m unter den Pivot (Validator-Pivot-Art «sunk»).

**d) Platzhalter ersetzen.** Feldbett, Feldfunkgerät, Sammelstellen und Kabinenlampe sind Quader bzw. ein Zylinder, die der Code aus Tuning-Werten baut (`Bed.cs`, `Radio.cs`, `ResourceNode.cs`, `DayLight.BuildLamp`). Ein Modell dafür ersetzt das `MeshInstance3D` im Code; die Kollisionsform bleibt eine einfache Box.

## 6. Validator und Detail-Regeln

**Prüfbilder vor dem Validator.** Jedes neue oder geänderte Modell rendern, ansehen, nachbessern, mindestens zwei Durchgänge:

```
REVIEW_DIR=mein_thema bash tools/blender/rv.sh d1 Bogenname SM_Prop_MyProp SM_Res_Other
REVIEW_FLOOR=min bash tools/blender/rv.sh d1 Tools SM_Tool_Axe SM_Prop_OilLantern
```

`rv.sh <tag> <Bogen> <Modelle…>` rendert die genannten `.glb` aus `godot/assets/models/` nach `art/review/<REVIEW_DIR>/<Modell>_<tag>_a.png` / `_b.png` und setzt sie zu `Bogen_<tag>_<Bogen>.png` zusammen. `REVIEW_FLOOR=min` legt den Grund an die Unterkante des Modells (nötig bei Pivot oben oder am Griff, sonst versinkt das Modell). Die Zeilen `REVIEW <Modell> tris=… size=…` nennen Dreiecke und Masse. Für einen Vorher-Stand: `render_review.py --src=<ordner mit alten .glb>`. Das ersetzt das Engine-Bild nicht (Schritt 7).

**Validator** (muss grün sein: `MODELLE N FAILS 0`, Exit-Code 0):

```
tools/blender/run_blender.sh tools/blender/validate_models.py
tools/blender/run_blender.sh tools/blender/validate_models.py --only=FieldCot
```

| Regel | Prüft |
|---|---|
| T1 | Dateiname nach Muster, Objekt in der `.glb` heisst gleich |
| T2 | Transforms angewendet (Ort 0, Rotation 0, Skalierung 1) |
| T3 | Pivot (je nach Art: Boden-Mitte, Deck = Oberkante Mitte, …). Unterkante darf ±7 cm um den Pivot liegen (Modelle stecken bewusst einige Millimeter im Boden) |
| T4 | Tri-Budget (Dreiecke, wie sie im Spiel ankommen). Quelle des Budgets siehe Schritt 1; der Report nennt unter «Budgets und Groessen», welche Tabellen gelesen wurden |
| T5 | nur `PAL_*`, `PAINT_A`, `PAINT_B` |
| T6 | geschlossen: keine Kante mit ungerader Flächenzahl |
| T7 | Normalen zeigen nach aussen (Volumen jeder Insel positiv) |
| S1, S2 | Warnungen: Fasen vorhanden, Grösse plausibel (Tabelle `SIZE`) |

Was man wissen muss:

- Geprüft wird, **was ausgeliefert wird**: jede `.glb` in `godot/assets/models/` wird frisch importiert (Blender dreht glTF Y-up zurück nach Z-up, Front −Y). Also erst exportieren, dann validieren. Die alten `.blend` in `art/style_scene/glb/` spielen keine Rolle mehr.
- glTF trennt Ecken an harten Kanten und Materialgrenzen. Für T6/T7 verschmilzt der Validator Ecken über ihre Position. Eine Kante mit 1 oder 3 Flächen ist offen; 4 und mehr heisst nur, dass sich zwei geschlossene Teile an einer Kante berühren.
- **0 Modelle ist ein Fehler** (Exit-Code 2, «FEHLER: keine .glb in …»). Harte Fehler ergeben Exit-Code 1 und je eine Zeile `FAIL <Modell>: <Regel>`.
- **Ausnahmen** stehen als Listen oben im Skript, jede mit Grund, und erscheinen im Report unter «Ausnahmen»:
  - `PIVOT_MODE`: andere Pivot-Art. `SM_Prop_OilLantern` = `top` (Pivot ist der Aufhängepunkt oben).
  - `ASSEMBLIES`: Baugruppen `Tower_Ruin`, `Tower_Restored`. T2 entfällt; alle anderen Regeln gelten je Bauteil (erkannt am Mesh-Namen `SM_Bld_*`, eine Zeile je Bauteil-Art mit Anzahl) in dessen eigenen Koordinaten. Belegte Anmal-Slots `PAINT_A.<farbe>` / `PAINT_B.<farbe>` zählen dort als Anmal-Slot.
  - `EXCEPTIONS`: einzelne Regel für ein Modell aussetzen (`{"SM_Kat_Name": {"T6": "Grund"}}`), im Report als «–». Aktuell leer.
  - Wird ein Modell rot: Modell korrigieren oder eine Ausnahme begründen. Regeln nicht lockern.
- Optionen: Quellordner als erstes Argument, `--out=<ordner>`, `--only=<text>` (schreibt keinen Report), `--no-turntable`.
- **Turntables** (`tt_<Name>.png`, `contact_sheet.png`) entstehen nur, wenn Pillow im ausführenden Python vorhanden ist. Blenders Python hat es nicht: der Validator sagt dann «Turntables: uebersprungen …» und prüft trotzdem alles. Die `tt_*.png` und der Kontaktbogen in `art/style_scene/validation/` stammen von vor dem Kanten-Umbau und sind veraltet; der Report listet sie unter «Veraltete Bilder» (alles, was der jeweilige Lauf nicht selbst geschrieben hat). Nicht als Beleg für den heutigen Stand verwenden.
- Budgets hängen am Namen (Reihenfolge siehe Schritt 1). Ist eine der beiden Export-Tabellen nicht lesbar, steht das im Report unter «Budgets und Groessen» und es gelten die pauschalen Werte des Validators. Stand 21.12.2026: 37 Modelle, 0 harte Fehler, keine Budget- oder Grössen-Überschreitung; am knappsten sind `SM_Env_FlowerPatchC` (58/59), `SM_Res_JunkCrate` (296/300) und `SM_Res_ScrapPile` (288/300).
- Report: `art/style_scene/validation/report.md`. Mit committen.
- Stand 21.12.2026 (letzter Lauf): 37 `.glb` (35 Einzelmodelle, 2 Türme), 0 harte Fehler. Die Warnungen sind alle S1 («keine Fasen») an organischen Modellen (Tannen, Felsen, Büsche, Steine) und dort erwartet. Aktuelle Zahlen stehen im Report.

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
- Vergleichsbilder heissen `art/engine/Compare_<Thema>_<JJJJ-MM-TT>.png` und entstehen mit `tools/test/compare.py` (Pillow im System-Python; Beschriftung in Courier Prime aus `godot/assets/fonts`, Umlaute stimmen):

```
python tools/test/compare.py art/engine/Compare_MyProp_2026-12-21.png \
    art/engine/Vorher_MyProp.png=Vorher art/engine/Nachher_MyProp.png="Nachher: neue Kiste" --cols=2
```

  Optionen: `--cols=N`, `--tile=BxH` (Vorgabe 960x540, eingepasst ohne Verzerrung), `--crop` (Kachel füllen), `--title=<text>`, `--font=<ttf>`, `--font-size=N`, `--gap=N`. Beliebig viele Paare `bild.png=Beschriftung` ergeben ein Kachelbild.
- Bilder ansehen, bevor sie committet werden: D1, D5, D7 fallen erst in der Engine auf.

## 8. Abschluss

`CREDITS.md` nur anfassen, wenn fremdes Material dazukommt (Modelle sind eigene, prozedurale Arbeit). Dann der Standard-Durchlauf: `tools/test/run_tests.sh` → Commit → Push → `tools/build/export_build.sh`. `NEXT_TODO.md` nachführen (neues Modell unter «Fertig», offene Punkte ehrlich nennen).

## Checkliste

- [ ] Name `SM_<Kat>_<Name>`, Klasse und Tri-Budget geklärt
- [ ] Funktion im Asset-Skript, Pivot und Front nach Konvention
- [ ] Gebautes flach schattiert, Fase ≤ 8 mm; nur Organisches weich
- [ ] Nur `PAL_*` bzw. `PAINT_A` / `PAINT_B`; neue Farben in `data/palette.json`
- [ ] In der Export-Liste angemeldet (Budget je Name in `budgets.py`)
- [ ] Prüfbilder mit `rv.sh` angesehen, mindestens zwei Durchgänge
- [ ] Export mit `tools/blender/run_blender.sh <skript>`, Exit-Code 0, Log gelesen
- [ ] Godot `--headless --import`, `.import`-Dateien dabei
- [ ] Eingebaut (Szene, Bake oder `scatter.layers`); bei gebackenen Modellen neu gebacken, ohne `--scene` / `--env`
- [ ] Validator nach dem Export: `MODELLE N FAILS 0`, Report committet; D1–D8 am Bild geprüft
- [ ] Vorher/Nachher-Bild in `art/engine/` (`compare.py`)
- [ ] `run_tests.sh` «ALLE TESTS OK», `NEXT_TODO.md`, Commit, Push, Export

## Glas (seit 22.12.2026)
Modelle mit `PAL_Glass` bekommen im Spiel nicht das Glas aus dem Export, sondern das gemeinsame Material `godot/assets/materials/PAL_Glass.tres` (klarer: Alpha 0.14 statt 0.35 aus `palette.json`). Eingetragen ist das in der `.glb.import` des Modells unter `_subresources → materials → PAL_Glass → use_external`. Ein neues Modell mit Glas braucht denselben Eintrag (Muster: `SM_Build_window_cross.glb.import`), sonst wirkt seine Scheibe milchig. Godot legt die `.import` beim ersten `--import` an; danach den Block von Hand ergänzen und erneut importieren.
