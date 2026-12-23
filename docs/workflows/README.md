# Arbeitsabläufe · Watch It

Stand: 21.12.2026. Diese Anleitungen beschreiben, **wie** im Repo gearbeitet wird. **Was** gebaut wird, steht im GDD (`docs/gdd/00_index.md`), der aktuelle Stand in `NEXT_TODO.md`, die Regeln in `CLAUDE.md`. Bei Widerspruch gilt: `CLAUDE.md` vor dieser Doku, Code vor Doku (und der Widerspruch wird behoben oder in `NEXT_TODO.md` notiert).

## Welche Anleitung wofür

| Aufgabe | Anleitung |
|---|---|
| Neues Spielsystem (Dienst, Regeln, Netz, HUD, Tests) | [`neues_gameplay_system.md`](neues_gameplay_system.md) |
| Neues oder geändertes 3D-Modell bis ins Spiel | [`neues_modell.md`](neues_modell.md) |
| HUD-Icons aus den Modellen rendern, Kontaktbogen | [`icons.md`](icons.md) |
| Licht, Himmel, Dunst, Bergketten, Weiher, Wind, Unterwuchs, Bilder aus der Engine | [`ambiente_und_bilder.md`](ambiente_und_bilder.md) |
| Testen, einzelne Schritte wiederholen, Build exportieren, Stolpersteine | [`test_und_release.md`](test_und_release.md) |
| Im Spiel testen: Admin-Panel (F2), Konsole (F1), Bilder vom HUD | [`admin.md`](admin.md) |

## Harte Regeln (Kurzform)

1. **Nie ein sichtbares Godot- oder Blender-Fenster.** Der User arbeitet nebenher.
   - Tests, Import, Export: Godot mit `--headless`.
   - Bilder aus der Engine: nur `tools/test/capture.sh` (startet Godot über `tools/test/hidden_run.py` auf einem unsichtbaren Windows-Desktop).
   - Blender: nur über `tools/blender/run_blender.sh` (`--background`, startet über `tools/test/hidden_run.py`; siehe `neues_modell.md`).
   - Nie `godot` oder `blender.exe` direkt ohne diese Schalter starten, nie den Editor öffnen.
2. **Tests immer mit `--no-steam`** (sonst erscheint der User bei Steam als «spielt Spacewar»). `run_tests.sh` und `capture.sh` setzen das selbst; bei Aufrufen von Hand daran denken.
3. **`data/*.json` ist die einzige Quelle für Werte.** Keine Magic Numbers im Code. `data/tuning.json` gilt für Spiel und Sim. Nach jeder Datenänderung Lint und Sim.
4. **Nach jeder Änderung, in dieser Reihenfolge:** testen → committen → pushen → exportieren.
5. **`NEXT_TODO.md` aktuell halten** (Stand, Entscheide, Fertig, offene User-Entscheide, bekannte Schwächen, nächste Pakete). Auch reine Doku-Änderungen werden committet und gepusht.
6. Sprache: Deutsch mit Schweizer Schreibweise (kein Eszett), Code-Bezeichner Englisch, Commit-Meldungen Deutsch und kurz. Git-Autor ist der User (lokale git config), keine `Co-Authored-By`-Zeilen.

## Der Standard-Durchlauf

Alle Befehle aus dem Repo-Wurzelordner in Git Bash.

```
python tools/data/lint_data.py
python tools/balancing/sim.py
tools/test/run_tests.sh
git add -A
git commit -m "Kurze deutsche Meldung"
git push
tools/build/export_build.sh
```

- Lint und Sim nur nötig, wenn `data/*.json` geändert wurde (Sim-Report `docs/balancing/sim_report.md` mit committen). `run_tests.sh` führt den Lint ohnehin als ersten Schritt aus, die Sim nicht.
- `run_tests.sh` muss mit «ALLE TESTS OK» enden.
- Erst committen, dann exportieren: Mit uncommitteten Änderungen bekommt der Build den Hash `<hash>-dirty` und findet nur Builds mit demselben Hash.
- Nach neuen UI-Texten vor den Tests:

```
python tools/data/gen_strings.py
source tools/test/godot_env.sh
"$GODOT" --headless --path "$ROOT/godot" --import
```

## Werkzeuge auf einen Blick

| Befehl | Zweck |
|---|---|
| `tools/test/godot_env.sh` | Wird per `source` eingebunden, setzt `ROOT`, `GODOT`, `PYTHON`. Godot wird unter `~/Desktop/Godot App/Godot_v4.8-stable_mono_win64/` gesucht, sonst `GODOT=<pfad>` setzen. |
| `python tools/data/lint_data.py` | Pflichtfelder, eindeutige Ids, Referenzen zwischen den Datendateien, Tageslicht, Tagesphasen. Exit-Code 1 bei Fehlern. |
| `python tools/balancing/sim.py [--runs 300] [--seed 1]` | Balancing-Simulation, schreibt `docs/balancing/sim_report.md`. Rechnet in mehreren Prozessen (ca. 30 s), `--jobs 1` nacheinander mit gleichem Ergebnis. |
| `python tools/data/gen_strings.py` | Erzeugt `godot/locale/strings.csv` aus den Daten-Labels und `locale/strings_manual.csv`. |
| `tools/test/run_tests.sh [--skip-net] [--only=<schritt>]` | Alle automatischen Prüfungen, headless. `--only` wiederholt einzelne Schritte (ersetzt den vollen Lauf nicht). |
| `tools/test/capture.sh <szene> <png> [args]` | Bild aus der Engine ohne sichtbares Fenster. `--portrait` = 1080x1920, `--hide-hud` = ohne HUD. |
| `tools/test/capture_series.sh <ordner> [optionen]` | Bildfolge (Tagesablauf, Kamerafahrt) über `capture.sh`, mit `ffmpeg` als MP4. `--dry-run` zeigt nur die Befehle. |
| `tools/build/export_build.sh [preset] [--debug]` | Build nach `builds/<Datum>_<Zeit>_v<Version>_<Hash>/` und `builds/latest/`. |
| `tools/blender/*.py` | Modell-Pipeline (nur mit Blender im Hintergrund, siehe `neues_modell.md`). |

## Mehrere Sessions gleichzeitig

Wenn mehrere Agenten parallel im selben Arbeitsordner arbeiten:

- `run_tests.sh` nicht zweimal gleichzeitig starten. Die Netztests benutzen einen festen ENet-Port (`net.enet_port` in `data/tuning.json`) und die LAN-Suche; zwei Läufe stören sich gegenseitig. (Aus dem Code abgeleitet, nicht ausprobiert.)
- `export_build.sh` legt während des Exports `godot/data/` an und löscht es am Ende wieder. Nicht parallel zu einem zweiten Export starten.
- Vor dem Commit `git status` lesen: Es können fremde, halbfertige Änderungen im Arbeitsordner liegen. Nur die eigenen Dateien committen.
