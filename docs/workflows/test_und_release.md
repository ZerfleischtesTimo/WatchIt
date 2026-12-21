# Testen und Release

## Reihenfolge nach jeder Änderung am Spiel

```
tools/test/run_tests.sh
git add <eigene Dateien>
git commit -m "Kurze deutsche Meldung"
git push
tools/build/export_build.sh
```

Vorher, je nach Änderung:

| Geändert | Zuerst |
|---|---|
| `data/*.json` | `python tools/data/lint_data.py` und `python tools/balancing/sim.py` (Exit-Code 1, wenn ein Ziel verfehlt ist), Report `docs/balancing/sim_report.md` committen |
| Modell (`.glb`) neu exportiert | `tools/blender/run_blender.sh tools/blender/validate_models.py` (prüft die `.glb` in `godot/assets/models/`, Exit-Code 1 bei harten Fehlern), Report `art/style_scene/validation/report.md` committen |
| `locale/strings_manual.csv` oder Labels in den Daten | `python tools/data/gen_strings.py`, dann Godot `--headless --import` |
| `.glb`, Texturen, Fonts, Shader neu | Godot `--headless --import` |

```
source tools/test/godot_env.sh
"$GODOT" --headless --path "$ROOT/godot" --import
```

Alles läuft in Git Bash aus dem Repo-Wurzelordner. `tools/test/godot_env.sh` setzt `ROOT`, `GODOT` (Godot 4.8 .NET Konsolen-Binary unter `~/Desktop/Godot App/Godot_v4.8-stable_mono_win64/`, sonst `GODOT=<pfad>` setzen) und `PYTHON` (meidet den Windows-Store-Platzhalter `python3`).

## Was `tools/test/run_tests.sh` prüft

Aufruf: `tools/test/run_tests.sh` oder `tools/test/run_tests.sh --skip-net` (lässt alle Schritte mit zwei Instanzen weg). Einzelne Schritte wiederholen: `--only=<schritt>[,<schritt>…]`, siehe unten. Alles headless und mit `--no-steam`. Das Skript bricht beim ersten Fehler ab (`set -euo pipefail`) und nennt die Log-Datei. Die Logs liegen in einem Temp-Ordner (`mktemp -d`), der bei Fehlern in der Meldung steht. Erfolg = letzte Zeile **«ALLE TESTS OK»**.

Gemeinsames Muster der Engine-Schritte: Godot mit Bot-Argumenten starten, nach `--quit-after=<s>` gibt `GameWorld.ReportAndQuit` eine `NETSTATE`-Zeile aus, das Skript sucht darin und in den `[Bereich]`-Zeilen des Hosts. Zusätzlich gilt jede Zeile mit `SCRIPT ERROR` oder am Zeilenanfang `ERROR:` als Fehlschlag.

| # | Schritt | Prüft | Ein Fehlschlag bedeutet meist |
|---|---|---|---|
| 1 | Daten-Lint | `tools/data/lint_data.py`: Pflichtfelder, eindeutige Ids, Referenzen, Palette, Tageslicht, Tagesphasen | Tippfehler oder fehlende Referenz in `data/*.json` |
| 2 | C#-Build | `dotnet build godot/SmokeSpotters.csproj` | Compilerfehler; die letzten 3 Zeilen der Ausgabe werden gezeigt |
| 3 | Selbsttest | `-- --selftest` → `SelfTest.cs`: Daten, Tuning-Pfade, Rucksack, Schlaf-Regeln, Brand-Formeln, Einstellungen, Konsole, Szenen ladbar. Erwartet `SELFTEST OK` und **keine** Zeile mit `ERROR:` im ganzen Log | `SELFTEST FAIL <Text>` nennt die Prüfung. Häufig: neuer Tuning-Pfad fehlt, Übersetzung fehlt (kein `--import`), Datenfeld ohne Record (Ladefehler) |
| 4 | Turm-Kollision | Bot läuft: intakte Treppe hinauf (Höhe 34.8–35.3) und hinunter (31.9–32.3), kaputter Lauf sperrt (34.9–35.6), Kabinenboden trägt (40.9–41.2). Auswertung `check_pos.py` | Turm-Modell, `TowerCollision.cs`, Spielerbewegung oder Startpunkte geändert |
| 5 | Wald-Kollision | Bot läuft gegen die Tanne bei (−10.20, −14.23), muss bei z zwischen −14.1 und −13.5 stehen bleiben; dazu die gestreute Kiefer bei (4.2, 54.9), Halt bei z 55.3 bis 55.9 | `ForestCollision.cs`, `world_collision.*` oder der gebackene Wald geändert |
| 6 | Sammeln solo | `--bot-gather`: NETSTATE mit nicht leerem `inv=`, `hostinv=` und mindestens einer geleerten Stelle (`nodes=N/…`) | `ResourceNodes`, `InventoryService`, `Interactor` oder `interact.*` |
| 7 | Schlafen solo | Start 05:36 am Feldbett, `--bot-sleep`: Log «[Schlaf] Alle wach, Tag 2», NETSTATE `sleep=0/1 … time=running/2/06:…/morning` | `SleepService`, `TimeService`, `time.sleep_*`, `sleep.*` (Lage des Betts) |
| 8 | Brand → Waldbrand | 15:00, `--fire-at=45,400 --time-scale=60`: Log «entsteht: Peilung 45, 400 m», «(Tutorial-Brand)», «1 Stufe 3», «1 wird zum Waldbrand, Vertrauen -12»; NETSTATE `fires=2:s1 danger=… eco=0/…/candidate` (Tutorial-Brand bleibt auf Stufe 1) | `FireSystem`, `FireRules`, `fires.json`, `fire.*`, `penalties.wildfire.*` |
| 9 | Markieren und melden solo | `--bot-report --bot-hold-scale=0.2 --fire-at=120,900`: NETSTATE `fires=1:s0mr… danger=… eco=2/84/candidate` | Meldung, Belohnung (`report.*`), Startguthaben (`economy.credits_start`), Lage des Feldfunkgeräts |
| 10 | Lobbytest (LAN) | Instanz A `--lobby-host=Testturm`, Instanz B `--lobby-join`. `check_netstate.py`: Rollen, gleicher Build, Client sieht 2 Spieler, Positionen stimmen auf 0.5 m, Spawn-Versatz, Client-Uhr läuft (Tag 1, 06–07 Uhr, Morgen) | `LobbyService`, `LanLobbyBackend`, `NetSession`, Spieler-Sync, `TimeService` |
| 11 | Direktverbindung und fremder Build | `--host` / `--join=127.0.0.1` (wieder `check_netstate.py`); dritter Lauf mit `--build-hash=fremd` muss «NETSTATE ended reason=Anderer Build» melden | ENet-Transport, Build-Handshake |
| 12 | Sammeln im Netz | Beide `--bot-gather`. `check_gather.py`: Rucksack des Clients = Gutschriften im Host-Log («[Sammeln] Peer …»), Host hat gesammelt, gleiche Anzahl Stellen, Client sieht fremde geleerte Stellen | Host-Autorität oder Verteilung beim Sammeln |
| 13 | Schlafen im Netz | Host «schlaeft, 2/2» und «Alle wach, Tag 2»; Client `sleep=0/2 … time=running/2/06:…/morning` | Zeitraffer erst bei allen, Sync zum Client |
| 14 | Melden im Netz | Client markiert und funkt. Host-Log «[Brand] 1 gemeldet von Peer <id>: Stufe 0, +24 CR, +1 V»; Client `fires=1:s0mr… danger=… eco=1/84/candidate` | Anfrage Client → Host, Economy-Sync |

Die Schritte 10–14 entfallen mit `--skip-net`.

**Einzelnen Schritt wiederholen:** `tools/test/run_tests.sh --only=sleep` oder mehrere mit Komma (`--only=build,selftest`); sie laufen in der gewohnten Reihenfolge. Namen in der Reihenfolge der Tabelle: `lint`, `build`, `selftest`, `tower`, `forest`, `gather`, `sleep`, `fire`, `report`, `lobby`, `direct`, `net-gather`, `net-sleep`, `net-report` (`--list` gibt sie aus). Ein Teillauf endet mit «NUR … OK», **nicht** mit «ALLE TESTS OK»: Vor einem Commit zählt nur der volle Lauf. `--only` baut nicht von selbst; nach einer C#-Änderung `build` mit angeben. Unbekannte Namen und ein Netz-Schritt zusammen mit `--skip-net` enden mit Exit-Code 64, bevor etwas startet. (Am 21.12.2026 eingebaut, bisher nur die Syntax und die Argumentprüfung getestet, kein Lauf mit Godot.)

**Feste Erwartungen hängen an den Daten.** Wer diese Werte ändert, passt die Muster in `run_tests.sh` im selben Commit an: Belohnung und Startguthaben (`eco=2/84`, `+24 CR, +1 V`), Waldbrand-Strafe (`Vertrauen -12`), Brandstufen-Dauern (Schritt 8 rechnet mit 420 Spielminuten in 12 s), Schlaf- und Weckzeiten, Lage von Feldbett (`--tp=6,32.3,5,0`) und Feldfunkgerät (`--tp=3,32.3,6,0`), Turmhöhen, die Test-Tanne, Wortlaut der `GD.Print`-Zeilen, Reihenfolge der Felder in der NETSTATE-Zeile.

Nicht Teil von `run_tests.sh`: die Balancing-Sim, der Modell-Validator, Bilder (`capture.sh`), der Export, Steam. Sim und Validator setzen aber einen Exit-Code und lassen sich davor oder danach verketten:

```
python tools/balancing/sim.py && tools/blender/run_blender.sh tools/blender/validate_models.py --no-turntable && tools/test/run_tests.sh
```

Vorher/Nachher-Bilder setzt `python tools/test/compare.py <ausgabe.png> <bild.png=Beschriftung> …` zusammen (siehe `neues_modell.md`, Schritt 7).

## Einzelnen Schritt von Hand wiederholen

```
source tools/test/godot_env.sh
LOG="$(mktemp -d)"
```

Lint, Build:

```
"$PYTHON" tools/data/lint_data.py
dotnet build godot/SmokeSpotters.csproj -v q -nologo 2>&1 | tail -15
```

Selbsttest (zeigt die fehlgeschlagenen Prüfungen):

```
"$GODOT" --headless --path "$ROOT/godot" -- --selftest --no-steam --settings=user://selftest.cfg >"$LOG/selftest.log" 2>&1
grep -E "SELFTEST|SCRIPT ERROR|ERROR:" "$LOG/selftest.log"
```

Ein Solo-Schritt, hier Schlafen (die Zeile aus `run_tests.sh` kopieren, `$ROOT` und `$LOG` sind gesetzt):

```
"$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-sleep --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
  --settings=user://nettest_host.cfg >"$LOG/sleep.log" 2>&1
grep -E "NETSTATE|\[Schlaf\]|ERROR" "$LOG/sleep.log"
```

Ein Netz-Schritt, hier Sammeln (Host im Hintergrund, 4 s warten, dann der Client):

```
COMMON=(--headless --path "$ROOT/godot" -- --no-steam --bot)
"$GODOT" "${COMMON[@]}" --bot-gather --host --quit-after=24 --settings=user://nettest_host.cfg >"$LOG/host.log" 2>&1 &
HOST_PID=$!
sleep 4
"$GODOT" "${COMMON[@]}" --bot-gather --join=127.0.0.1 --quit-after=14 --settings=user://nettest_client.cfg >"$LOG/client.log" 2>&1
wait $HOST_PID
"$PYTHON" tools/test/check_gather.py "$LOG/host.log" "$LOG/client.log"
```

Lesehilfe NETSTATE:

```
NETSTATE role=Host me=1 build=0.1.0+abc123 players=1 1:6.0,32.1,5.2:Name trunks=… inv=wood=3 hostinv=1:wood=3 nodes=1/78 sleep=0/1 fires=1:s0mr danger=1 eco=2/84/candidate time=running/1/06:14/morning
```

`fires`: `<id>:s<stufe>`, `m` = markiert, `r` = gemeldet. `eco`: Vertrauen/Gutschriften/Rang. `nodes`: geleert/alle. `sleep`: schlafend/alle. Endet eine Sitzung vorzeitig, steht `NETSTATE ended reason=…` oder `NETSTATE failed reason=…` im Log.

## Export: `tools/build/export_build.sh`

```
tools/build/export_build.sh
tools/build/export_build.sh --debug
```

Ablauf:

1. Version aus `data/tuning.json` → `meta.version`, Hash = `git rev-parse --short HEAD`. Bei uncommitteten Änderungen wird `-dirty` angehängt.
2. `data/*.json` und `build_hash.txt` nach `godot/data/` kopieren (nur für die Dauer des Exports, steht in `.gitignore`, wird am Ende gelöscht). Im Export liest `GameData` aus `res://data`, im Dev-Lauf direkt aus `<repo>/data`.
3. Godot `--headless --export-release "Windows Desktop"` (bzw. `--export-debug`) nach `builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/SmokeSpotters.exe`.
4. Enthält das Export-Log `ERROR:`, «completed with warnings» oder `SCRIPT ERROR`, oder fehlt die `.exe`: Ordner wird in `….FEHLGESCHLAGEN` umbenannt, das Log bleibt darin, Exit-Code 1.
5. Sonst: `steam_appid.txt` (480) und `BUILD_INFO.txt` dazu, `builds/latest/` wird durch eine Kopie ersetzt. Letzte Zeile `Build: <ordner>`.

Regeln:

- Alte Builds bleiben liegen. `builds/` steht in `.gitignore`.
- Erst committen, dann exportieren. Ein `-dirty`-Build findet nur Builds mit genau demselben Hash; der Host lehnt andere beim Beitritt ab.
- Nur exakt gleicher Build ist in der Lobby sichtbar und joinbar (Tags `game=smsp`, `build=<version>+<hash>`).
- `--debug` für einen Build mit Dev-Konsole (F1), Debug-HUD und den Test-Argumenten.
- Einziges Preset in `godot/export_presets.cfg` ist «Windows Desktop». Das Skript kennt die Endung für ein Linux-Preset schon, das Preset selbst fehlt noch.
- Den Build prüft kein automatischer Test. Nach grösseren Änderungen `builds/latest/` von Hand bzw. vom User starten lassen (nie ein Fenster ohne Absprache öffnen).

## Stolpersteine

**Tests**

- **Übersetzungen fehlen** (Selbsttest «Text … vorhanden», «… hat einen uebersetzten Namen»): `python tools/data/gen_strings.py`, dann Godot `--headless --import`. Die `.translation`-Dateien sind nicht im Git; nach einem frischen Klon ist der Import immer nötig.
- **Unbekanntes Datenfeld = Ladefehler.** Neue Felder ausserhalb von `tuning.json` brauchen einen Record in `godot/src/Core/Defs.cs`. Fehlermeldung: `data/<datei>.json: …`.
- **Neuer Tuning-Pfad** fällt erst zur Laufzeit auf (`KeyNotFoundException`), darum in `SelfTest.cs` eintragen.
- Der Selbsttest scheitert an **jeder** `ERROR:`-Zeile im Log, auch wenn `SELFTEST OK` dasteht. Die übrigen Schritte werten nur `ERROR:` am Zeilenanfang.
- `tools/balancing/sim.py` endet mit **Exit-Code 1**, wenn ein Ziel verfehlt ist (Zeilen `FAIL …`, im Report «VERFEHLT», am Ende «N Ziel(e) verfehlt»), sonst 0. Der Report wird in beiden Fällen geschrieben.
- `tools/data/lint_data.py` gibt Fehlertexte aus dem Tageslicht- und Phasen-Teil nicht aus (sie zählen aber in «Lint: N Fehler» und im Exit-Code).
- **Nicht zwei Testläufe gleichzeitig** und keine zweite Spielinstanz daneben: fester ENet-Port (`net.enet_port`), eine LAN-Suche pro Rechner. Zwei suchende Instanzen auf demselben Rechner teilen sich den Discovery-Port nicht (die zweite sieht keine Liste).
- Beim ersten Start kann die **Windows-Firewall** nachfragen (LAN-Lobby). Das ist ein Dialog beim User.
- Test-Argumente `--tp`, `--time-scale`, `--fire-at`, `--build-hash` wirken nur in Debug-Builds (`OS.IsDebugBuild()`); im Release-Export sind sie wirkungslos. `--hour` wirkt immer.
- Tests und Bilder benutzen eigene Einstellungsdateien (`user://selftest.cfg`, `nettest_host.cfg`, `nettest_client.cfg`, `capture.cfg`), damit die Einstellungen des Users unberührt bleiben. Zwei Instanzen von Hand: die zweite mit `--lan --settings=user://zweite.cfg`.
- Laufzeit: `docs/gdd/12_architecture.md` nennt «rund 90 s». Das stammt aus der Zeit vor den Schritten 6–9 und 12–14; allein die `--quit-after`-Zeiten summieren sich inzwischen auf mehrere Minuten (nicht gemessen).
- Die Prüfungen laufen über den eigenen Selbsttest statt GdUnit4 (geplant).

**Fenster**

- Nie Godot oder Blender direkt starten. Blender nur über `tools/blender/run_blender.sh` (`--background` auf dem unsichtbaren Desktop). `capture.sh` weigert sich ausserhalb von Windows ohne `CAPTURE_ALLOW=1`. `hidden_run.py` startet nichts, wenn der unsichtbare Desktop nicht angelegt werden kann (Exit-Code 3).
- Sporadisch: Godot endet bei Nacht-Aufnahmen nach dem Speichern mit «Illegal instruction» (beobachten).

**Welt und Bake**

- `godot/tools/bake_world.gd` ohne Schalter backt nur Ressourcen (`godot/assets/map/*.res`). `--env` (Environment, Materialien) und `--scene` (dazu `KettleRidge.tscn`) sind ohne `--force` ein Vergleichslauf nach `user://bake_preview/` und fassen `res://` nicht an; erst `--force` überschreibt. Das Skript bildet den Handstand vom 21.12.2026 nach (Himmel-Shader, Tiefen-Nebel, `Backdrop`, `Scatter`); spätere Handänderungen müssen dort nachgetragen werden. Ablauf in `ambiente_und_bilder.md` («`evening.tres`»). Noch nie ausgeführt.
- Bildfolgen und Videos: `tools/test/capture_series.sh` (viele Godot-Starts hintereinander, nie parallel zu `run_tests.sh` oder dem Export).
- `tools/world/gen_map_source.py` erzeugt die Quelldaten der fixen Karte neu. **Nur bei Neuanlage**, die Karte ist ein User-Entscheid («komplett fix»).
- Widerspruch zum Bake-Aufruf (mit oder ohne `--headless`): siehe `neues_modell.md`, Schritt 5b.

**Git und CI**

- Git-Autor ist der User (lokale git config). Keine `Co-Authored-By`- oder `Claude-Session`-Zeilen. Commit-Meldungen Deutsch, kurz.
- CI ist **nicht aktiv**: `tools/ci/github_ci.yml` ist eine Vorlage (Lint, Strings aktuell, Sim, C#-Build mit `-warnaserror`). Sie müsste nach `.github/workflows/ci.yml`; dem Git-Token dieser Maschine fehlt der Scope `workflow` (offener User-Entscheid 8 in `NEXT_TODO.md`). Sobald sie läuft, gilt zusätzlich: `godot/locale/strings.csv` muss zum Stand von `gen_strings.py` passen, und Compiler-Warnungen sind Fehler (lokal baut `run_tests.sh` ohne `-warnaserror`).
- Arbeiten mehrere Agenten im selben Ordner: vor `git add` den Status lesen und nur die eigenen Dateien aufnehmen.

**Steam**

- Tests immer `--no-steam`. Steam-Lobbys sind live ungetestet (braucht zwei Accounts, offener User-Entscheid 1).
- AppID 480 nur in `SteamService.AppId` ändern; `steam_appid.txt` legt der Export neben die `.exe`.

## Checkliste vor dem Push

- [ ] Datenänderung: Lint grün, Sim mit Exit-Code 0 (kein `FAIL`), Report dabei
- [ ] Modelländerung: Validator `FAILS 0`, Report dabei
- [ ] Neue Texte: `gen_strings.py` und `--import` gelaufen, `godot/locale/strings.csv` dabei
- [ ] `tools/test/run_tests.sh` endet mit «ALLE TESTS OK» (ganzer Lauf, nicht `--skip-net`)
- [ ] `NEXT_TODO.md` und betroffene GDD-Kapitel nachgeführt
- [ ] Nur eigene Dateien im Commit, Meldung Deutsch, keine Zusatzzeilen
- [ ] Push
- [ ] `tools/build/export_build.sh` meldet `Build: …` (kein `.FEHLGESCHLAGEN`)
