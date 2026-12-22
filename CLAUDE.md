# Regeln für dieses Repo (Watch It, vorher Smoke Spotters)

## Allgemein
- Sprache: Deutsch (Schweizer Schreibweise, kein „ß“). Code-Bezeichner Englisch. Code im Chat ohne Sprach-Tag in Code-Blöcken.
- **Nach jeder Änderung committen und pushen**, auch Pläne und Doku. Commit-Messages Deutsch, kurz.
- Git-Autor = User: `ZerfleischtesTimo <74823364+ZerfleischtesTimo@users.noreply.github.com>` (lokale git config). **Keine** `Co-Authored-By`- oder `Claude-Session`-Zeilen.
- Abläufe stehen in `docs/workflows/` (neues System, neues Modell, Ambiente und Bilder, Test und Release). Vergleichsbilder mit `tools/test/compare.py`.
- `NEXT_TODO.md` immer aktuell halten (Stand, Entscheide, Fertig, offene User-Entscheide, nächste Pakete).

## Stack (fix)
- Godot **4.8** stable .NET, C# mit **.NET 10**, Nullable an, Forward+.
- GodotSteam GDExtension (Codeberg, `godot/addons/godotsteam`), **ohne** die Community-C#-Bindings: Zugriff direkt über das Singleton (`SteamService`, `SteamLobbyBackend`). **AppID 480** bis zur eigenen App, nur in `SteamService.AppId` ändern. `steam_appid.txt` (480) neben der .exe.
- **Multiplayer läuft über Lobbys**, nicht über Adresseingabe: `LobbyService` mit Backend Steam (wenn Steam läuft) oder LAN (UDP-Broadcast). Lobby-Tags `game=smsp`, `build=<version>+<hash>`, Suche filtert beide + Worldwide. Nur exakt gleicher Build sichtbar und joinbar (Host prüft zusätzlich beim Beitritt). Achievements/Stats nur loggen.
- Dev-Netz: ENet `--host` / `--join=127.0.0.1`, Abstraktion `INetworkTransport`. Nur als Startargument, nicht im Menü.
- Host-autoritativ; Bewegung (Spieler, Pickup-Fahrer) client-autoritativ; Interaktionen = RPC-Request an Host.

## Daten
- `data/*.json` = Single Source of Truth. Keine Magic Numbers im Code. `tuning.json` gilt für Spiel **und** Sim.
- Nach Datenänderung: `python3 tools/data/lint_data.py` und `python3 tools/balancing/sim.py` (Zielprüfung muss OK bleiben), Report committen.

## Tests
- Vor jedem Commit am Spiel: `tools/test/run_tests.sh --parallel` (ca. 6 min statt 20; ohne Schalter nacheinander) (Lint, C#-Build, Selbsttest, Turm-Kollision, Lobby- und Netztest). Muss «ALLE TESTS OK» melden.
- Neue Tuning-Pfade, die der Code liest, in `src/Debug/SelfTest.cs` eintragen. Neue Datenfelder auch in `src/Core/Defs.cs` (unbekannte Felder sind ein Ladefehler).
- **Der User darf nie ein Fenster von Godot oder Blender sehen** (er arbeitet nebenher). Tests, Import, Export: `--headless`. Bilder aus der Engine: `tools/test/capture.sh`, mehrere auf einmal `tools/test/shots.sh` (Blicke in `tools/test/views.txt`), das Godot über `tools/test/hidden_run.py` auf einem eigenen, unsichtbaren Windows-Desktop startet (echter Renderer, kein Fenster, kein Fokuswechsel; vom User am 21.12.2026 so freigegeben). Blender nur mit `--background`, ebenfalls über `hidden_run.py`. Nie Godot oder Blender direkt mit Fenster starten. In Tests immer `--no-steam`. **Der User darf auch nichts hören:** jeder Godot-Lauf mit echtem Renderer bekommt `--audio-driver Dummy` (macht `capture.sh` selbst); Klänge nie abspielen, nur über Zahlen prüfen (`tools/audio/gen_audio.py --check`).
- UI-Texte als Schlüssel in `locale/strings_manual.csv`, danach `python tools/data/gen_strings.py` und Godot headless mit `--import` (sonst fehlen die Übersetzungen im Selbsttest).

## Builds
- Nach jeder Änderung am Spiel: `tools/build/export_build.sh` → `builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/` + `builds/latest/`. Alte Builds bleiben. `builds/` ist in `.gitignore`.

## Art
- Modelle prozedural (`tools/blender/stylekit.py`, `assets_style.py`, `assets_nature.py`, `assets_camp.py`; Export `export_godot_assets.py`, `export_nature.py`, `export_camp.py`), nur Palettenmaterial `PAL_*` bzw. Anmal-Slots `PAINT_A`/`PAINT_B`.
- Konventionen: Meter, Z-up, Front −Y, Pivot Boden-Mitte (Wände: Kantenmitte unten, Böden: Oberkante Mitte), Namen `SM_<Kat>_<Name>`.
- `tools/blender/run_blender.sh tools/blender/validate_models.py --no-turntable` muss grün sein (T1–T7, prüft die `.glb` in `godot/assets/models/`). Detail-Regeln D1–D8 vor Abgabe selbst prüfen:
  D1 keine Durchdringungen sichtbarer Teile · D2 Vertiefungen wirklich vertieft · D3 Bänder folgen der Oberfläche · D4 modulare Teile mit definierten Volumen · D5 nichts schwebt · D6 konsistente Massstäbe · D7 Silhouette aus der Spielkamera zuerst · D8 jede Form hat einen Grund.
- **Harte Kanten (User-Feedback 21.12.2026: «alles so KI-mässig abgerundet»):** Gebautes (Holz, Kisten, Blech, Fundamente) flach schattiert mit höchstens 8 mm Fase, keine weichen Rundungen. Das regelt `stylekit.MeshBuilder.box` (`CHAMFER_MAX`); `flat=False` nur für Organisches. Blender läuft mit `--background` über `tools/blender/run_blender.sh <skript.py>` (nutzt `tools/test/hidden_run.py`).
- **Ambiente zuerst:** warmes Licht, Luftperspektive, geschichtete Tannen-Silhouetten. Eigene Palette. Keine bestehende Key-Art kopieren.
- Spielerfigur: `SM_Char_Ranger` (prozedural, `assets_character.py`), vom User am 21.12.2026 ohne Referenzbilder freigegeben. Weitere Figuren im selben Stil.

## Lizenzen
- Fonts/Icons/Sounds nur mit Steam-tauglicher Lizenz (OFL, CC0, MIT). Lizenzdatei ins Repo, Eintrag in `CREDITS.md`.
- Nicht verwenden: „Firewatch“ (Spieletitel), „Smokey“ (Smokey Bear) im Namen.
- Titel aktuell **„Watch It“** (temporär, User-Entscheid 21.12.2026). Code-Namen (`SmokeSpotters`-Namespace, .exe, Spiel-Code `smsp`) bleiben bis zum endgültigen Titel.
