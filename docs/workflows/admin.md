# Admin-Panel und Konsole

Stand: 22.12.2026. Zum Testen im laufenden Spiel. Beides ist aktiv im Debug-Build und, solange `debug.console_in_release` in `data/tuning.json` wahr ist, auch im normalen Build (`builds/latest`). Zum Release wird der Schalter auf `false` gestellt.

## Hinkommen

| Was | Wie |
|---|---|
| Admin-Panel | Im Spiel **F2** drücken. Oder **Esc** → Knopf «Admin» im Pausenmenü. **F2** oder **Esc** schliesst es wieder. |
| Konsole | **F1**. `help` zeigt alle Befehle, oben steht «F1 Konsole · F2 Admin». Pfeil hoch/runter blättert in der Eingabe-Geschichte. |
| Daten neu laden | **F5** (liest `data/*.json` neu). |

Das Panel öffnet sich nur im laufenden Spiel (Solo oder Lobby), nicht im Hauptmenü. Solange es offen ist, ist die Maus frei und die Spielfigur steht still, wie im Inventar. Die Tasten stehen in `tuning.json` → `debug.console_key`, `debug.admin.admin_key`.

## Wer darf was

Nur der **Host** (auch Solo) ändert den Spielzustand. Bei Mitspielern sind diese Knöpfe grau, oben steht der Hinweis «Nur der Host kann den Spielzustand ändern». Immer erlaubt, weil es nur den eigenen Bildschirm oder die eigene Figur betrifft: Teleport und die Gruppe «Ansicht».

## Knöpfe

Jeder Knopf führt einen Konsolenbefehl aus. Die Antwort steht unten im Fenster und im Log (`[Admin] …`).

| Gruppe | Knopf | Befehl | Wirkung |
|---|---|---|---|
| Zeit | Schieber 0–24 | `time <stunde>` | Uhrzeit setzen (beim Loslassen). Über den Morgen hinweg zählt der Tag weiter |
| | Morgen / Mittag / Abend / Nacht | `time 7` … | Feste Uhrzeiten aus `debug.admin.hours` |
| | ×1 / ×10 / ×60 | `timescale <n>` | Zeitraffer (`debug.admin.time_scales`, höchstens `debug.max_time_scale`) |
| | Nächster Tag | `nextday` | Springt zur Weckzeit des nächsten Tages (Lieferungen, Gefahrenstufe usw. laufen wie beim Schlafen) |
| Material | Von allem 10 | `giveall [menge]` | Jedes Material und jede Nahrung in den Rucksack. Der Rucksack ist nach Gewicht begrenzt: Was nicht passt, wird nicht angenommen (die Antwort nennt die Zahl) |
| | Rucksack leeren | `clearinv` | Eigenen Rucksack leeren |
| | Auswahl + Menge + Geben | `give <id> <n>` | Ein Material gezielt |
| | Alle Werkzeuge | `tools` | Alle tragbaren Werkzeuge (einzeln: `tool <id>`) |
| Turm | Alles reparieren | `repair all` | Alle Reparaturstellen erledigt |
| | Turmstufe +1 | `repair stage [n]` | Setzt den Beispiel-Turm der nächsten (oder n-ten) Stufe: ersetzt **alle** gesetzten Teile (Hülle und nötige Möbel) und hebt das Vertrauen auf den nötigen Rang. Gleich beim Start: `--stage-demo=N`, Teile weglassen mit `--stage-demo-without=<id|Knoten,…>` |
| | Zum Turmfuss | `tp foot` | Eigene Figur neben den Treppenantritt |
| | In die Kabine | `tp cabin` | Eigene Figur auf den Kabinenboden (auch `tp <x> <y> <z>`) |
| Welt | Brand auslösen | `fire [peilung distanz]` | Neuer Brand in Blickrichtung, `debug.admin.fire_distance_m` vom Turm |
| | Brände löschen | `nofires` | Alle Brände weg (ohne Belohnung, ohne Strafe) |
| | Gefahrenstufe 1–5 | `danger <n>` | Gilt bis zum nächsten Tageswechsel |
| | Vertrauen − / + | `trust <±n>` | Schritt `debug.admin.trust_step` |
| | Gutschriften − / + | `credits <±n>` | Schritt `debug.admin.credits_step` |
| | Rang − / + | `rank +1`, `rank -1`, `rank <id>` | Setzt das Vertrauen auf die Schwelle des Rangs. Der angezeigte Rang fällt nie unter den besten erreichten |
| Ansicht | HUD | `show hud [on\|off]` | Ganzes HUD aus (für Bilder) |
| | Debug-Zeile (fps) | `show debug` | Rolle, Build, fps, Position unter der Uhr. Sonst aus; beim Start an mit `--debug-hud` |
| | Vögel / Gras / Laub | `show birds\|grass\|leaves` | Blendet die Knoten aus (nur Darstellung, nur lokal) |
| Aufträge | Aktuellen Auftrag erledigen | `quest done` | Nächster Auftrag wird aktiv, die Belohnung wird gutgeschrieben |
| | Einführung überspringen | `quest skip` | Weiter hinter den Einführungs-Aufträgen (ohne Belohnungen) |

Weitere Befehle nur in der Konsole: `inv`, `hunger <wert>`, `save`, `set`, `tuning <pfad>`, `reload`, `players`, `build`.

## Bilder vom HUD (für Prüfbilder)

Immer über `tools/test/capture.sh` (unsichtbarer Desktop), nie mit Fenster:

```
tools/test/capture.sh res://scenes/game/Game.tscn out.png --solo --bot --bot-walk-s=0 --bot-turn=0 --no-save --no-intro --frames=60 <Schalter>
```

| Ansicht | Schalter |
|---|---|
| Spiel-HUD mit Hotbar | `--give=wood:7,scrap:4,berries:3` |
| Inventar, Reiter Rucksack | `--hud-inventory --give=wood:7,scrap:4,berries:3,stone:2 --tools=axe,pickaxe` |
| Inventar, Reiter Bauen | `--hud-inventory=HUD_TAB_BUILD --give=wood:7,stone:3` |
| Inventar, Reiter Aufträge | `--hud-inventory=HUD_TAB_QUESTS` |
| Bauplanphase mit Hilfe-Tafel | `--hud-place=floor_planks` (rot ohne Material: `--hud-place=crate_storage`) |
| Kochliste am Lagerfeuer | `--hud-menu=cook --tp=-1.2,32.6,11.5,0 --give=fish_raw:2` (nah am Feuer, sonst schliesst sie) |
| Bestellkatalog | `--hud-menu=orders --tp=4.5,32.6,6.5,0` |
| «Neu» im Baumenü | `--stage-demo=2 --stage-demo-without=bed_cot --tp=0.5,41.2,-1.5,90 --bot --bot-build=bed_cot --give=wood:6,cloth:2 --hud-inventory=HUD_TAB_BUILD --frames=400` |
| Turm einer Stufe | `--stage-demo=5 --tp=-1.0,41.2,1.5,180` (Kabine) |
| Spielerfigur sitzend | `--avatar-preview --avatar-seated` |
| Rehe und Hasen vor dem Spieler | `--wildlife-debug` (zahm) oder `--wildlife-debug=shy` (laufen weg), ganz ohne `--no-wildlife` |
| Gebauter Raum, Wandecken | `--wall-demo --tp=3.4,33.6,1.4,225` (ohne Eckleisten: `--perf-off=corners`) |
| Beispiel-Station mit allen Teilen | `--base-demo --tp=4,34,0,0` (Konsole: `base`, `base open`, `base close`) |
| Wetter | `--weather=clear|haze|rain|fog|storm` (gilt für alle Tage), z. B. `--weather=storm --stage-demo=3 --tp=-1,44.5,0,200` |
| Karte am Kartentisch | `--stage-demo=3 --hud-inventory=HUD_TAB_MAP` (mit `--bot-report --fire-at=120,900` für eine Peilung) |
| Admin-Panel | `--admin` |
| Debug-Zeile | `--debug-hud` |

Beide Grössen prüfen: `SIZE=1280x720` (Vorgabe) und `SIZE=1920x1080`.

## Technik

- `godot/src/Debug/AdminPanel.cs` (Fenster, hängt als Kind an der `DevConsole`), `godot/src/Debug/AdminCommands.cs` (Befehle), `godot/src/Debug/DevConsole.cs` (Konsole).
- Werte: `tuning.json` → `debug.admin`. Texte: `ADMIN_*` in `locale/strings_manual.csv`. Selbsttest: `SelfTest.Admin.cs`.
- Neuer Knopf: Befehl in `AdminCommands.Register` anmelden, im Panel `Cmd(gruppe, "ADMIN_…", "befehl")` einfügen, Text in die CSV, Befehl in die Liste in `SelfTest.Admin.cs`.
- `fire`, `nofires` und `danger` rufen Methoden des `FireSystem` per Namen (`Spawn`, `FireGone`, `DangerState`), weil es dafür keine öffentliche Methode gibt. Der Selbsttest meldet, wenn eine davon umbenannt wird.
