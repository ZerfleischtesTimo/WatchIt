# Regeln für dieses Repo (Smoke Spotters)

## Allgemein
- Sprache: Deutsch (Schweizer Schreibweise, kein „ß“). Code-Bezeichner Englisch. Code im Chat ohne Sprach-Tag in Code-Blöcken.
- **Nach jeder Änderung committen und pushen**, auch Pläne und Doku. Commit-Messages Deutsch, kurz.
- Git-Autor = User: `ZerfleischtesTimo <74823364+ZerfleischtesTimo@users.noreply.github.com>` (lokale git config). **Keine** `Co-Authored-By`- oder `Claude-Session`-Zeilen.
- `NEXT_TODO.md` immer aktuell halten (Stand, Entscheide, Fertig, offene User-Entscheide, nächste Pakete).

## Stack (fix)
- Godot **4.8** stable .NET, C# mit **.NET 10**, Nullable an, Forward+.
- GodotSteam GDExtension (Codeberg) + C#-Bindings. **AppID 480** bis zur eigenen App, nur in `SteamService.AppId` ändern. `steam_appid.txt` (480) neben der .exe.
- Lobby-Tags `game=smsp`, `build=<version>+<hash>`, Suche filtert beide + Worldwide. Nur exakt gleicher Build joinbar. Achievements/Stats nur loggen.
- Dev-Netz: ENet `--host` / `--join=127.0.0.1`, Abstraktion `INetworkTransport`.
- Host-autoritativ; Bewegung (Spieler, Pickup-Fahrer) client-autoritativ; Interaktionen = RPC-Request an Host.

## Daten
- `data/*.json` = Single Source of Truth. Keine Magic Numbers im Code. `tuning.json` gilt für Spiel **und** Sim.
- Nach Datenänderung: `python3 tools/data/lint_data.py` und `python3 tools/balancing/sim.py` (Zielprüfung muss OK bleiben), Report committen.

## Builds
- Nach jeder Änderung am Spiel: `tools/build/export_build.sh` → `builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/` + `builds/latest/`. Alte Builds bleiben. `builds/` ist in `.gitignore`.

## Art
- Modelle prozedural (`tools/blender/stylekit.py`, `assets_style.py`), nur Palettenmaterial `PAL_*` bzw. Anmal-Slots `PAINT_A`/`PAINT_B`.
- Konventionen: Meter, Z-up, Front −Y, Pivot Boden-Mitte (Wände: Kantenmitte unten, Böden: Oberkante Mitte), Namen `SM_<Kat>_<Name>`.
- `validate_models.py` muss grün sein (T1–T7). Detail-Regeln D1–D8 vor Abgabe selbst prüfen:
  D1 keine Durchdringungen sichtbarer Teile · D2 Vertiefungen wirklich vertieft · D3 Bänder folgen der Oberfläche · D4 modulare Teile mit definierten Volumen · D5 nichts schwebt · D6 konsistente Massstäbe · D7 Silhouette aus der Spielkamera zuerst · D8 jede Form hat einen Grund.
- **Ambiente zuerst:** warmes Licht, Luftperspektive, geschichtete Tannen-Silhouetten. Eigene Palette. Keine bestehende Key-Art kopieren.
- Figuren erst nach 2–3 Referenzbildern vom User.

## Lizenzen
- Fonts/Icons/Sounds nur mit Steam-tauglicher Lizenz (OFL, CC0, MIT). Lizenzdatei ins Repo, Eintrag in `CREDITS.md`.
- Nicht verwenden: „Firewatch“ (Spieletitel), „Smokey“ (Smokey Bear) im Namen.
