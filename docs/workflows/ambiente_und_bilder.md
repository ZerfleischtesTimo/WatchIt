# Ambiente und Bilder aus der Engine

Zwei Themen, die zusammengehören: wie Licht, Himmel, Dunst, Bergketten, Weiher, Wind und Unterwuchs gesteuert werden, und wie man das Ergebnis anschaut, ohne dass ein Fenster aufgeht.

## Art-Richtung «cozy» (Kurzfassung aus GDD 11 und `CLAUDE.md`)

- **Ambiente zuerst.** Die Formen bleiben simpel, die Stimmung kommt aus Licht, Dunst und Silhouetten. Vorgabe des Users: gemütlich, warm, atmosphärisch.
- **Warmes Licht.** Die Goldene Stunde (17–20 Uhr) ist das Leitbild: tiefe, orange Sonne, Himmel von Apricot nach Lavendel. Die Stützstelle 19:00 ist der abgenommene Abend-Look.
- **Luftperspektive ist Pflicht.** Jeder Waldkamm wird mit der Entfernung heller und wärmer; so entstehen die geschichteten Tannen-Silhouetten. Tannen im Vordergrund dürfen im Gegenlicht fast schwarz sein, sie rahmen den Blick.
- **Zuhause-Gefühl.** Warmes Innenlicht in der Kabine ab der Dämmerung, von aussen sichtbar. Die Nacht ist ruhig, blau und lesbar (nicht schwarz), mit Sternen.
- **Eigene Palette:** Scheunenrot und Creme am Turm, Tannengrün, Apricot-Himmel, Lavendel. Keine bestehende Key-Art, Komposition oder Markenpalette kopieren.
- **Rauch bleibt das wichtigste Objekt.** Nichts anderes darf wie Rauch aussehen: keine grauen Wolkenbänder auf Horizonthöhe, keine weissen Schwärme in der Ferne. Das gilt für jede Änderung an Wolken, Dunst und Partikeln.
- Bildaufbereitung: AgX, sanfter Bloom, leicht erhöhte Sättigung (stehen in `evening.tres`).

Stimmung je Tageszeit (GDD 11):

| Tageszeit | Sonne | Himmel | Dunst |
|---|---|---|---|
| Morgen 06–09 | flach, kühl-gold | Pfirsich → Hellblau | dicht |
| Mittag 10–14 | hoch, neutral-warm | Hellblau | gering |
| Nachmittag 14–17 | warm | Hellblau → gelblich | mittel |
| Goldene Stunde 17–20 | tief, orange | Apricot → Lavendel | warm, schichtet die Kämme |
| Nacht | Mond kühl-blau, Lampen warm | Tiefblau mit Sternen | kühl |

Offene Ambiente-Arbeit steht in `NEXT_TODO.md` unter «Nächste Arbeitspakete», Punkt 0a.

## Wie alles zusammenhängt

```
data/daylight.json ──> GameData.Db.Daylight (Records in godot/src/Core/Defs.cs)
        │
        ├─ DayLight.cs  (Node "DayLight" in scenes/game/Game.tscn, nur im Spiel)
        │     ├─ Sonne:      World/Sun            Energie, Farbe, Richtung, Schatten
        │     ├─ Umgebung:   World/WorldEnvironment (Kopie von evening.tres)
        │     │                 Umgebungslicht, Dunstfarbe, Dunstdichte
        │     ├─ Himmel:     assets/shaders/sky_stylized.gdshader
        │     │                 top_color, horizon_color, cloud_color, stars, cloud_offset
        │     ├─ Bergketten: Backdrop.SetColors(ridge_color, sky_horizon)
        │     └─ Lampe:      Punktlicht "CabinLamp" in der Kabine
        │
        └─ Backdrop.cs  (Node "Backdrop" in scenes/world/KettleRidge.tscn, auch im Menü)
              baut die Ringe aus daylight.backdrop, Shader assets/shaders/backdrop.gdshader

godot/assets/env/evening.tres ──> WorldEnvironment in KettleRidge.tscn
        feste Werte für Menü und Welt-Szene; im Spiel die Grundlage, die DayLight überschreibt
```

### `data/daylight.json`

| Feld | Bedeutung |
|---|---|
| `sunrise_hour`, `sunset_hour` | Dazwischen läuft die Sonne von Ost (90°) über Süd nach West (270°), sonst steht der Mond fest (`moon_elevation_deg`, `moon_azimuth_deg`). Azimut im Uhrzeigersinn ab Nord, Nord = −Z |
| `sun_max_elevation_deg`, `sun_min_elevation_deg` | Höchststand am Mittag, Untergrenze am Rand (flaches Licht statt Licht von unten) |
| `update_interval_s` | Wie oft `DayLight` nachführt |
| `keys[]` | Stützstellen über die Uhrzeit, aufsteigend nach `hour` (0 ≤ hour < 24). Dazwischen linear, über Mitternacht zyklisch |
| `clouds` | `cover`, `scale`, `drift_per_hour` (Wolken ziehen mit der Spielzeit) |
| `backdrop` | Form der Bergketten: `seed`, `segments`, `base_y`, `foot_haze`, `default_hour`, `broad_freq`, `peak_freq`, `peak_share`, `min_height_factor`, `layers[]` mit `radius`, `height`, `haze` |
| `lamp` | Kabinenlampe: `position`, `color`, `energy`, `range_m`, Blendzeiten `fade_in_*` (abends) und `fade_out_*` (morgens) |

Felder einer Stützstelle: `hour`, `sun_energy`, `sun_color`, `ambient_energy`, `sky_top`, `sky_horizon`, `fog_color`, `fog_density`, `cloud_color`, `ridge_color`, `stars`. Farben als RGB 0..1.

Aktuelle Stützstellen: 0.0, 5.0, 5.9, 6.5, 8.5, 13.0, 17.0, 19.0, 20.4, 21.0, 22.0. Die Stellen 0.0 und 22.0 tragen dieselben Werte (die Nacht bleibt von 22 bis 5 Uhr gleich).

`fog_density` ist hier eine **Deckkraft 0..1** (Tiefen-Nebel mit Obergrenze), keine Exponential-Dichte. Der Lint lehnt Werte über 1 ab.

Dazu der Abschnitt `fireflies` (Glühwürmchen über der Lichtung, `DayLight.BuildFireflies`).

### `DayLight.cs`

- Läuft nur, wenn `TimeService.Instance.Running` (also in einer Sitzung). Im Menü und in der reinen Welt-Szene gibt es kein `DayLight`.
- Arbeitet auf einer **Kopie** des Environments, damit `evening.tres` unverändert bleibt.
- Schaltet den Sonnenschatten ab, wenn die Sonnenenergie praktisch null ist.
- `cloud_cover` und `cloud_scale` setzt es einmal beim Start aus `daylight.clouds`.
- Lampe: `DayLight.LampFactor(lamp, hour)` (0 = aus, 1 = voll). Die Lampe ist ein Platzhalter-Zylinder.

### `Backdrop.cs` und `backdrop.gdshader`

- Erzeugt beim Start pro Eintrag in `backdrop.layers` einen Ring aus `segments` Abschnitten; der Kamm kommt aus Rauschen (`broad_freq` grobe Form, `peak_freq` Zacken, `peak_share` Anteil der Zacken, `min_height_factor` tiefste Stelle als Anteil der Höhe).
- `haze` je Ring (0..1, im Vertex-Rot) mischt die Kettenfarbe zur Horizontfarbe: weiter hinten = heller. `foot_haze` hellt den Fuss auf (Talnebel).
- Der Shader ist unbeleuchtet und ohne Engine-Dunst; die Farbe kommt allein aus `ridge_color` und `sky_horizon` der Stützstelle.
- Ohne `DayLight` (Menü) gelten die Farben der Stützstelle `backdrop.default_hour` (aktuell 19.0). Es muss eine Stützstelle mit genau dieser Stunde geben (Lint und Selbsttest prüfen das).

### Shader und Materialien

| Datei | Zweck |
|---|---|
| `godot/assets/shaders/sky_stylized.gdshader` | Himmel: Verlauf, Wolkenbänke, Sonnen-/Mondscheibe, Sterne |
| `godot/assets/shaders/backdrop.gdshader` | Ferne Bergketten als Silhouetten |
| `godot/assets/shaders/terrain.gdshader` | Kern-Gelände nach Splat-Karte (R Gras, G Erde/Weg, B Nadelstreu, A Fels) |
| `godot/assets/shaders/terrain_far.gdshader` | Fernwald / Bergzug: Höhenfarbe, Detail aus dem Dunst |
| `godot/assets/shaders/road.gdshader` | Forstweg |
| `godot/assets/shaders/smoke_plume.gdshader` | Rauchsäule (4 Stufen) |
| `godot/assets/shaders/fire_flame.gdshader` | Flammen an allen Feuerstellen (`Camp.Flames`): Karten, die sich zur Kamera drehen, Rand aus gerechnetem Rauschen |
| `godot/assets/shaders/pond_water.gdshader` | Wasserfläche des Weihers (`Pond.cs`, Werte aus `tuning.pond`) |
| `godot/assets/shaders/vegetation_wind.gdshader` | Wind in der Vegetation (`Wind.cs`, Werte aus `tuning.wind`) |
| `godot/assets/env/*.tres` | `evening.tres`, Materialien (`mat_terrain`, `mat_terrain_far`, `mat_road`, `mat_cable`), `noise_tile.tres`, `theme_main.tres` |

### `evening.tres` (Menü und Grundlage)

Hier stehen die Werte, die **nicht** über die Uhrzeit laufen: Tonemapping (AgX, Belichtung 1.05), SSAO, Glow, Art des Nebels (Tiefen-Nebel, `fog_depth_begin` 30 m, `fog_depth_end` 3400 m, `fog_depth_curve`), `fog_sun_scatter`, `fog_aerial_perspective`, `fog_sky_affect`, Sättigung, die Rausch-Textur des Himmels.

- Wer den Abend-Look ändert, ändert **beides von Hand**: die Stützstelle 19.0 in `daylight.json` und die Farbwerte in `evening.tres` (plus `light_color` / `light_energy` am Node `Sun` in `KettleRidge.tscn`). Sonst sieht das Menü anders aus als das Spiel um 19 Uhr.
- Stand 21.12.2026 weichen sie leicht ab: Dunstfarbe `evening.tres` (0.9, 0.72, 0.6) gegen Stützstelle 19.0 (0.93, 0.72, 0.58); Sonnenfarbe am Node `Sun` (1, 0.78, 0.56) gegen (1, 0.76, 0.52). Ob gewollt, ist offen.
- `evening.tres` ist eine Textdatei und wird von Hand bearbeitet. `godot/tools/bake_world.gd` kennt seit dem 21.12.2026 denselben Stand (Himmel-Shader `sky_stylized` mit allen acht Parametern, Tiefen-Nebel, Materialfarben, in der Szene die Knoten `Backdrop` und `Scatter`, die verschobene `Cam_Game_Clearing`, beide Demo-Rauchsäulen). **Wer `evening.tres`, `mat_*.tres` oder `KettleRidge.tscn` von Hand ändert, trägt dieselbe Änderung in `bake_world.gd` nach** (`_save_env`, `_save_materials`, die Konstanten am Kopf), sonst geht sie beim nächsten `--force` verloren.
- Schutz im Bake-Werkzeug: `--env` und `--scene` schreiben ohne `--force` **nichts** nach `res://`, sondern legen `evening.tres`, `mat_*.tres` und (bei `--scene`) `KettleRidge.tscn` zum Vergleich nach `user://bake_preview/` (der echte Pfad steht in der Ausgabe). Erst vergleichen, dann mit `--force` wiederholen:

  ```
  source tools/test/godot_env.sh
  "$GODOT" --headless --path "$ROOT/godot" --script res://tools/bake_world.gd -- --scene          # Vergleichslauf
  diff <vorschau>/evening.tres godot/assets/env/evening.tres                                     # ebenso mat_*.tres, KettleRidge.tscn
  "$GODOT" --headless --path "$ROOT/godot" --script res://tools/bake_world.gd -- --scene --force  # überschreibt die echten Dateien
  ```

  Erwartete, harmlose Unterschiede: andere `id=`- und `unique_id=`-Werte, andere Reihenfolge der `ext_resource`-Zeilen, `shader_parameter/c_needles` und `c_moss` fallen aus `mat_terrain.tres` weg (der Shader kennt sie nicht mehr). Alles andere ist ein Fehler im Bake-Werkzeug. **Der Vergleichslauf ist noch nie gelaufen** (Stand 21.12.2026); `--scene` braucht ein gebautes C#-Projekt, weil es `Backdrop.cs` und `Scatter.cs` an die Knoten hängt, und bricht sonst ab, ohne zu schreiben.

## Weiher, Wind und Unterwuchs (`data/tuning.json`)

Diese drei laufen nicht über `daylight.json`, sondern über `tuning.json`. Alle sind reine Darstellung (kein Netz-Abgleich, keine Kollision). Nach einer Änderung: Lint, `tools/test/run_tests.sh`, Vorher- und Nachher-Bild. Neue Pfade, die der Code liest, gehören in `SelfTest.cs` (`TestTuning`); die Sim liest keinen dieser Abschnitte.

### Weiher (`tuning.pond`, `World/Pond.cs`, Knoten `Pond` in `Game.tscn`)

| Pfad | Wirkung |
|---|---|
| `pond.center_xz`, `pond.size_m` | Mitte und Grösse des Wasser-Rechtecks (heute −38.5 / 47.5, 22 × 14 m). Sichtbar ist nur, was tiefer als der Pegel liegt: das Gelände schneidet das Ufer |
| `pond.deepest_xz`, `pond.depth_m` | Pegel = Geländehöhe an diesem Punkt + Tiefe (heute 1.1 m). Mehr Tiefe = grössere Wasserfläche |
| `pond.clear_radius_m` | Kreis um die Mitte ohne Tannen (Bild und Kollision) und ohne Streuung (heute 8.5 m) |
| `pond.color_shallow`, `color_deep`, `deep_m` | Farbe am Ufer und in der Tiefe; ab `deep_m` Wassertiefe gilt die tiefe Farbe |
| `pond.color_foam`, `foam_m` | Heller Ufersaum und seine Breite als Wassertiefe |
| `pond.ripple_m`, `ripple_speed`, `ripple_strength` | Grösse, Tempo und Stärke der Glanzflecken |
| `pond.props[]` | Ufermodelle mit Standorten `[x, z, Drehung in Grad, Skala]`, Höhe = Pegel. Wie die heutigen Standorte gerechnet sind: `neues_modell.md`, c2 |

- Die Angelstelle steht nicht hier, sondern in `interact.node_fixed.fishing_spot` (`[x, z, Drehung]`); liegt sie im Kreis des Weihers, sitzt sie mindestens auf dem Pegel. Wer Weiher oder Steg verschiebt, passt den Startpunkt im Testschritt `tools` an (`--tp=-33.7,23.0,52.5,50`).
- Der Weiher steht nur in der Spielszene, nicht im Menü und nicht in der reinen Welt-Szene.
- Bild: `art/engine/Weiher_2026-12-21.png`. Standort für eine neue Aufnahme z. B. der Startpunkt des Testschritts (`--tp=-33.7,23.0,52.5,50`, am Steg).
- Nicht gebaut: Kollision, Schwimmen, Wasserton.

### Wind (`tuning.wind`, `World/Wind.cs`)

| Pfad | Wirkung |
|---|---|
| `wind.enabled` | Hauptschalter. Bei false bleibt jedes Mesh beim Palettenmaterial |
| `wind.models.<Modellname>` | Auslenkung der Spitze in Metern (heute Tannen 0.26–0.3, Kiefer und Birke 0.3, Eiche 0.14, Schilf 0.1–0.16, Jungtannen 0.06–0.1, Gras, Farne, Blumen, Busch 0.03–0.07). Wächst quadratisch mit der Höhe, der Fuss steht. Ein Modell, das fehlt, steht still (Felsen, Stümpfe, Pilze, Reisig, Findlinge) |
| `wind.dir_deg` | Richtung, in die der Wind weht (0 = +X/Ost, 90 = +Z/Süd) |
| `wind.speed` | Tempo des Wiegens (rad/s) |
| `wind.gust_len_m`, `wind.gust_speed` | Wellenlänge und Tempo der Böen, die in Windrichtung über den Wald wandern |
| `wind.flutter` | Anteil des schnellen Zitterns |

- Ein neues Modell bekommt Wind, sobald sein Name in `wind.models` steht und es über `VegetationTint` (gebackener Wald, `tint.models`), `Scatter` (Streu-Schicht) oder `Pond` (`pond.props`) in die Welt kommt. Andere Wege rufen `Wind.For` bzw. `Wind.Apply` nicht auf.
- Headless (alle Tests) gibt es keinen Wind: `Wind.For` lässt das Mesh, wie es ist. Sichtbar ist er nur über `capture.sh`.
- Prüfen ohne Video: zwei Aufnahmen vom selben Standort mit verschiedenem `--frames` (z. B. 40 und 70) und mit `tools/test/compare.py` nebeneinander. So wurde der heutige Stand geprüft (4–6 % der Pixel ändern sich); in Bewegung gesehen hat ihn noch niemand, Stärke und Tempo sind geschätzt. `capture_series.sh` taugt dafür nicht (jedes Bild ist ein neuer Start).
- Offen: kein Schalter im Menü, Leistung nicht gemessen, keine Kopplung an Wetter oder an den Windton.

### Unterwuchs und Streuung (`tuning.scatter`, `World/Scatter.cs`)

Jede Schicht in `scatter.layers` ist ein MultiMesh-Feld. Felder einer Schicht:

| Feld | Wirkung |
|---|---|
| `id`, `models[]` | Kennung und Modelle (zufällig gemischt). Fehlt ein Modell, entfällt die Schicht |
| `count` | Anzahl Instanzen |
| `ground` | Bodenart aus der Splat-Karte: `forest`, `meadow`, `edge`, `far`, `any` |
| `inner_m`, `outer_m`, `inward_bias` | Ring um den Turm, in dem gestreut wird, und wie stark die Dichte nach innen zieht |
| `min_scale`, `max_scale` | Grösse je Instanz |
| `trunk_clear_m` | Mindestabstand zu Stämmen (Tannen und bereits gestreute feste Stämme) |
| `visibility_m`, `chunk_m`, `cast_shadow` | Sichtweite (0 = unbegrenzt), Kachelgrösse, Schattenwurf: die Stellschrauben für die Leistung |
| `tint` (optional) | Farbfaktor RGB für die ganze Schicht |
| `collide` (optional) | `[Radius, Höhe]`: Stamm wird fest (`ForestCollision.AddTrunk`) |

Die sieben Unterwuchs-Schichten vom Abend des 21.12.2026 (Modelle aus `tools/blender/assets_trees.py` und `assets_forest.py`):

| Schicht | Modelle | Anzahl | Boden |
|---|---|---|---|
| `fir_young` | `SM_Env_FirYoungA/B` | 2600 | Wald |
| `fir_young_edge` | `SM_Env_FirYoungA/B` | 260 | Waldrand |
| `wildflowers` | `SM_Env_FlowersA/B` | 1400 | Waldrand |
| `forest_flowers` | `SM_Env_FlowersB` | 900 | Wald |
| `branch_pile` | `SM_Env_BranchPile` | 700 | Wald |
| `moss_rock` | `SM_Env_MossRock` | 320 | Wald |
| `berry_bush` | `SM_Env_BerryBush` | 900 | Wald (nur Dekor; die Sammelstelle heisst gleich, ist aber `SM_Res_BerryBush` in `interact.node_placeholder`) |

- **Neue Schicht immer ans Ende** der Liste (Startwert = `scatter.seed` + Index × 7919; eine eingeschobene Schicht würfelt alle folgenden neu und bricht den Schritt `forest`). Einzelheiten: `neues_gameplay_system.md`, c.
- Freigehalten werden `scatter.clearings` (Kreise am Turm), `scatter.tower_clear_m`, der Weg (`scatter.road_max`), Fels (`scatter.rock_max`), `scatter.node_clear_m` um Sammelstellen (nur Schichten mit `collide`) und der Kreis des Weihers (`pond.clear_radius_m`).
- Nach jeder Änderung an `count` oder am Ring ein Bild machen (ob die übrigen Instanzen der Schicht dabei ihre Lage behalten, ist nicht geprüft). Bild des heutigen Stands: `art/engine/Unterwuchs_2026-12-21.png`.
- Bekannte Schwächen: Beerenstrauch aus der Nähe klumpig, Reisig flach, Findlinge und Jungtannen ohne Kollision.

## Stützstellen ändern und kontrollieren

1. **Vorher-Bilder** machen (siehe unten), für die betroffenen Stunden und mindestens zwei Kameras (eine weite, eine am Turm).
2. `data/daylight.json` ändern. Eine neue Stützstelle braucht alle elf Felder und muss nach `hour` einsortiert sein. Neue Felder zusätzlich in `Defs.cs` (`DaylightKey` bzw. `DaylightFile`), in `DayLight.Apply`, im Lint und im Selbsttest (`TestTuning`).
3. Prüfen:

```
python tools/data/lint_data.py
```

   Der Lint prüft: Reihenfolge der Stunden, RGB 0..1, Energien ≥ 0, `fog_density` ≤ 1, `default_hour` trifft eine Stützstelle, Ringe nach `radius` sortiert, `haze` 0..1, `clouds.cover` zwischen 0 und 1, Blendzeiten der Lampe. **Achtung:** Fehler aus dem Tageslicht-Teil zählen in «Lint: N Fehler» und im Exit-Code mit, ihr Text wird aber nicht ausgegeben (die Ausgabe der Fehlerliste steht im Skript vor diesem Block). Bei «N Fehler» ohne Text also `daylight.json` und `time.phases` von Hand gegen die Regeln oben prüfen.

4. **Nachher-Bilder** mit denselben Aufrufen. Nebeneinander anschauen. Fragen: Bleibt Rauch lesbar? Trennen sich die Waldkämme? Ist die Nacht lesbar? Wirkt der Abend warm, ohne dass Holz orange ausbrennt (bekannte Schwäche mit AgX)?
5. Die Nachbar-Stunden mitprüfen (Übergänge sind linear: eine geänderte Stelle färbt bis zu den beiden Nachbarn).
6. `tools/test/run_tests.sh` (der Selbsttest prüft Stützstellen, Bergketten, Lampe), dann Commit, Push, Export. Gute Bilder nach `art/engine/`, Vergleich als `Compare_<Thema>_<Datum>.png`.

Die Sim (`tools/balancing/sim.py`) liest `daylight.json` nicht.

## Bilder aus der Engine: `tools/test/capture.sh`

```
tools/test/capture.sh <szene> <ausgabe.png> [weitere Argumente]
```

- Startet Godot über `tools/test/hidden_run.py` auf einem unsichtbaren Windows-Desktop: echter Renderer, kein Fenster, kein Fokuswechsel. Nie Godot von Hand mit Fenster starten.
- Setzt selbst `--no-steam` und `--settings=user://capture.cfg`.
- Umgebungsvariablen: `SIZE=1920x1080` (Vorgabe `1280x720`), `TIMEOUT=180` (Sekunden, Vorgabe 120).
- Ausgabe: je Bild eine Zeile `CAPTURED <pfad> <B>x<H>`, Warnungen als `CAPTURE WARN …` (Kamera oder HUD nicht gefunden, Fenstergrösse nicht erreicht), dazu Zeilen mit `ERROR` oder `SCRIPT` aus dem Godot-Log. **Das Skript bricht bei einem Absturz nicht ab** («Godot endete mit Code …»): Erfolg heisst, dass die `CAPTURED`-Zeile da ist und die Datei existiert.
- Ausgabepfad absolut angeben (Windows-Schreibweise mit Schrägstrichen). Wohin ein relativer Pfad zeigt, ist nicht geprüft (Godot wechselt mit `--path` ins Projektverzeichnis).

```
OUT="$(cygpath -m "$PWD")/art/engine"
```

### Argumente

Die Aufnahme macht das Autoload `godot/tools/dev_capture.gd`. Es liest Argumente wie das Spiel (`CmdArgs.cs`): `--name=wert` und blanke Schalter `--name`:

| Argument | Wirkung |
|---|---|
| `--frames=40` | So viele Frames warten, dann aufnehmen (Vorgabe 4). Für Spielszenen 40 bis 60, damit Himmel, Schatten und Streuung stehen |
| `--cam=Name` / `--cams=A,B,C` | Diese `Camera3D` (per Name irgendwo in der Szene) aktiv schalten. Mehrere Kameras = mehrere Bilder in einem Lauf |
| `{cam}` im Ausgabepfad | Wird durch den Kameranamen ersetzt. Bei `--cams` nötig, sonst überschreiben sich die Bilder |
| `--size=1600x900` | Bildgrösse. `capture.sh` setzt sie aus `SIZE` (Vorgabe 1280x720); ein `--size=` in den weiteren Argumenten gewinnt |
| `--portrait` | Hochformat für Shorts: 1080x1920, ausser `SIZE`/`--size` ist schon hochkant (dann gilt das) |
| `--hide-hud` | Blendet den `CanvasLayer` «Hud» der Spielszene aus (Uhr, Fadenkreuz, Debug-Zeile). In Szenen ohne «Hud» nur eine Warnung |

Ist das gewünschte Bild grösser als der Bildschirm (1080x1920 auf einem 1080p-Schirm), macht `dev_capture.gd` das Fenster rahmenlos. Bekommt das Fenster die Grösse trotzdem nicht, wird das Bild mittig auf das Seitenverhältnis beschnitten und hochgerechnet; im Log steht dann `CAPTURE WARN Fenster ist … statt …`. Der Ausschnitt stimmt (das Sichtfeld ist vertikal definiert), die Schärfe nicht: Für Material, das veröffentlicht wird, darf die Warnung nicht erscheinen. Die Zeile `CAPTURED <pfad> <B>x<H>` nennt die geschriebene Grösse.

Dazu die Argumente des Spiels:

| Argument | Wirkung |
|---|---|
| `--solo` | Startet eine Solo-Sitzung in `Game.tscn` (Uhr läuft, `DayLight` arbeitet) |
| `--hour=19` | Startzeit. Nur in einer Sitzung wirksam |
| `--bot --bot-walk-s=0` | Kein Mausfang, die Figur bleibt stehen |
| `--tp=x,y,z,gier` | Standort und Blickrichtung der Figur (Grad). Kuppe: y ≈ 32.3, Kabinenboden ≈ 41.3 |
| `--time-scale=60`, `--fire-at=peilung,distanz` | Zeitraffer, Brand setzen (für Rauch-Bilder) |
| `--menu-view=play` | Nur `MainMenu.tscn`: springt in eine Menü-Ansicht (drückt den Knopf dieses Namens: `play`, `settings`, `credits`) |

### Kameras

In `godot/scenes/world/KettleRidge.tscn` unter `Cameras`:

| Kamera | Standort (x, y, z) | Zweck |
|---|---|---|
| `Cam_Game_Road` | −28.6, 31.7, 25.3 | Vom Weg zur Lichtung, Augenhöhe. In der Welt-Szene die aktive Kamera |
| `Cam_Game_Clearing` | −12.5, 33.6, 6.5 | Auf der Lichtung, Blick zum Turm hinauf |
| `Cam_Balcony_View` | 0, 42.7, −3.2 | Vom Balkon in die Ferne: Waldkämme, Bergketten, Rauch |
| `Cam_Hero` | 46, 50, 74 (FOV 30) | Tele auf den Turm, das «Plakat» |
| `Cam_Menu` | −34, 35.5, 30 (FOV 50) | Menü-Blick |

In `godot/scenes/ui/MainMenu.tscn`: `MenuCam` und die Ziele `Cam_Saves`, `Cam_Settings`, `Cam_Credits` unter `Targets`.

Das Hauptmenü zeigt dieselbe Welt wie das Spiel: `MainMenu.BuildBackdrop` hängt Baumtausch, Weiher, Tageslicht, Lager, Gras, Laub und Nebel an die Szene. Uhrzeit, Wetter und Wolkenzug stehen in `tuning.menu_world`. Wer der Spielszene neue Ambiente-Knoten gibt (`GameWorld._Ready`, `Game.tscn`), ergänzt sie dort. Die Kartentafel ist `SM_Prop_TrailBoard` (`assets_work.py`); die Stecknadel darauf zeigt den echten Spielstand.

Im Spiel schaltet `GameWorld` die Welt-Kameras ab (aktiv ist die Kamera der Figur). `--cams` schaltet sie für die Aufnahme wieder ein; so sind `art/engine/g_Cam_*.png` entstanden (Spielszene mit Tageslicht), `art/engine/Cam_*.png` zeigen die Welt-Szene.

### Rezepte

Tageszeit prüfen, vier Kameras, im Spiel:

```
tools/test/capture.sh res://scenes/game/Game.tscn "$OUT/amb19_{cam}.png" --frames=60 --solo --bot --bot-walk-s=0 --hour=19 --cams=Cam_Hero,Cam_Balcony_View,Cam_Game_Road,Cam_Game_Clearing
```

Tagesverlauf an einer Kamera (ein Godot-Start pro Stunde):

```
for h in 5.9 6.5 8.5 13 17 19 20.4 21 23; do
  tools/test/capture.sh res://scenes/game/Game.tscn "$OUT/tag_${h}_{cam}.png" --frames=60 --solo --bot --bot-walk-s=0 --hour=$h --cams=Cam_Balcony_View
done
```

Aus Sicht der Figur (ohne `--cams`):

```
tools/test/capture.sh res://scenes/game/Game.tscn "$OUT/Game_FirstPerson.png" --frames=40 --solo --bot --bot-walk-s=0 --hour=15 --tp=-10,32.3,-11,0
```

Menü (fester Abend-Look aus `evening.tres`):

```
tools/test/capture.sh res://scenes/ui/MainMenu.tscn "$OUT/MainMenu.png" --frames=60
tools/test/capture.sh res://scenes/ui/MainMenu.tscn "$OUT/MainMenu_Play.png" --frames=120 --menu-view=play
```

Welt-Szene allein (kein `DayLight`, `--hour` wirkt nicht, Demo-Rauch sichtbar):

```
tools/test/capture.sh res://scenes/world/KettleRidge.tscn "$OUT/{cam}.png" --frames=30 --cams=Cam_Hero,Cam_Game_Road
```

Hochformat ohne HUD (Standbild für ein Short):

```
tools/test/capture.sh res://scenes/game/Game.tscn "$OUT/short_{cam}.png" --frames=60 --solo --bot --bot-walk-s=0 --hour=19 --cams=Cam_Game_Clearing --portrait --hide-hud
```

Die Rezepte folgen dem Code und den vorhandenen Bildern; die genauen Zeilen sind beim Schreiben dieser Anleitung nicht ausgeführt worden. Arbeitsbilder gehören in den Scratch-Ordner, nach `art/engine/` nur, was bleiben soll.

### Stolpersteine

- **`--solo` und `dev_capture.gd`:** Mit `--solo`, `--host` oder `--join` (blank oder mit `=`) wechselt `NetSession.AutoStartFromArgs` selbst in die Spielszene; `dev_capture.gd` wartet dann nur, bis sie steht. Bis zum 21.12.2026 erkannte das Skript das blanke `--solo` nicht und wechselte parallel dazu selbst die Szene. Behoben, aber **nach der Änderung noch nicht in der Engine geprüft**: das erste Rezept oben einmal laufen lassen. Lädt die Szene nicht, wartet der Lauf bis zum `TIMEOUT` von `capture.sh` (Exit-Code 124).
- Sporadisch endete Godot bei Nacht-Aufnahmen **nach** dem Speichern mit «Illegal instruction» (`NEXT_TODO.md`, 0a). Das Bild ist dann trotzdem da. Beobachten.
- `--tp`, `--time-scale`, `--fire-at` wirken nur in Debug-Builds (der Lauf aus dem Projekt ist einer).
- Rauch leuchtet nachts hell (Material ohne Tageslicht-Bezug), mittags Moiré in den Schatten auf Tannen, Turmholz zu orange: bekannte Schwächen, nicht mit den Stützstellen «wegdrehen».
- Vergleichsbilder (`Compare_*.png`): `tools/test/compare.py`.

## Bildfolgen für Zeitraffer und Kamerafahrt: `tools/test/capture_series.sh`

```
tools/test/capture_series.sh <ausgabe-ordner> [optionen] [-- weitere Argumente für capture.sh / das Spiel]
```

Ruft `capture.sh` je Bild einmal auf, schreibt `<präfix>_0001.png …` in den Ordner und baut mit `ffmpeg` ein MP4, falls `ffmpeg` im Pfad ist (sonst gibt es den Befehl zum späteren Bauen aus; installiert wird nichts). Jedes Bild ist ein eigener Godot-Start (rund 10 bis 20 s): Die Uhrzeit lässt sich nur beim Start setzen. Ein Tagesablauf mit 33 Bildern dauert also etliche Minuten. **Nie parallel zu Tests, Export oder anderen Aufnahmen.**

| Option | Wirkung |
|---|---|
| `--hours=VON:BIS:SCHRITT` | Tagesablauf, z. B. `6:22:0.5` = 33 Bilder. `BIS` kleiner als `VON` läuft über Mitternacht |
| `--tp="x,y,z,gier;x,y,z,gier"` / `--tp-file=<datei>` | Liste von Standorten (in der Datei eine Zeile je Bild, `#` = Kommentar) |
| `--tp-from=… --tp-to=… --steps=N` | Gerade Fahrt in N Bildern, Gier wird mit interpoliert |
| `--cam=Name` | Feste Szenen-Kamera. Ohne `--cam` zeigt das Bild den Blick der Figur (mit `--tp`) |
| `--hour=H` | Uhrzeit, wenn `--hours` fehlt (Vorgabe 19) |
| `--portrait`, `--size=BxH`, `--hide-hud`, `--frames=N`, `--scene=…` | Wie bei `capture.sh` (Vorgaben: 1280x720, 60 Frames, `Game.tscn`) |
| `--fps=N`, `--name=<präfix>`, `--mp4=<datei>`, `--no-video` | Video: Vorgabe 12 Bilder/s, `frame`, `<ordner>/<präfix>.mp4` |
| `--resume` | Vorhandene Bilder nicht neu aufnehmen (nach einem Abbruch) |
| `--dry-run` | Startet nichts, gibt nur die Befehle aus |

Eine Liste mit einem Eintrag gilt für alle Bilder; zwei Listen müssen gleich lang sein und laufen gemeinsam. Fehlt ein Bild, versucht es das Skript einmal neu (wegen der sporadischen Abstürze nach dem Speichern) und bricht sonst mit Exit-Code 1 ab.

```
# Tagesablauf vom Balkon, 33 Bilder, 12 Bilder/s
tools/test/capture_series.sh "$OUT/tag" --hours=6:22:0.5 --cam=Cam_Balcony_View --hide-hud
# Fahrt über die Lichtung im Hochformat, 48 Bilder, 24 Bilder/s
tools/test/capture_series.sh "$OUT/fahrt" --tp-from=-20,32.3,20,-45 --tp-to=-6,32.3,8,-45 --steps=48 --hour=19 --portrait --hide-hud --fps=24
```

Grenzen: Zwischen den Bildern läuft nichts weiter (Wolken stehen an der Stelle der jeweiligen Uhrzeit, Rauch, Gras und Glühwürmchen springen), weil jedes Bild ein neuer Start ist. Für weiche Bewegung in Echtzeit bräuchte es eine Aufnahme innerhalb eines Laufs (Godot `--write-movie`); das ist nicht gebaut. Geprüft ist das Skript nur im Trockenlauf (`--dry-run`), nicht mit echten Aufnahmen und nicht mit `ffmpeg`.

## Leistung messen

`tools/test/capture.sh` gibt je Bild eine Zeile `CAPTURE PERF cpu_ms=… gpu_ms=… draws=… prims=…` aus (Mittel der letzten 30 Bilder, Renderzeit des Bild-Viewports). Vor und nach jeder Änderung an Wald, Streuung, Schatten oder Nebel an denselben vier Standorten messen (Turm Nord `0.5,43,-2.6,0`, Wald `30,27,60,200`, Weiher `-46,24.5,46,270`, Lichtung `10,33.5,-14,150`, 13 Uhr). Richtwert am 21.12.2026: 9–10 ms GPU, 7 Mio. Dreiecke. Am 23.12.2026 mit reichen Modellen und dichtem Waldboden: 9–13 ms bei 1280×720. Der Wald ist geometriegebunden, nicht füllratengebunden (640×360 spart kaum etwas): zuerst `tint.chunks.size_m`/`mid_begin_m`/`lod_begin_m` prüfen, erst dann den Shader. `--perf-off=mm:Fir` zeigt den Anteil der Tannen. Stellschrauben: `tint.chunks` (Kachelgrösse, Beginn des Fernmodells), `visibility_m` und `cast_shadow` je Streu-Schicht. Unterwuchs wächst mit `patch_m`/`patch_share` in Flecken; gleichmässig verteilt wirkt er künstlich.
