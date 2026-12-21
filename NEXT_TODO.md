# NEXT_TODO · Watch It (vorher Smoke Spotters)

**Stand:** 21.12.2026, Nachmittag · Repo: github.com/ZerfleischtesTimo/WatchIt (Branch `main`) · GDD v0.2 · Meilenstein **M0 erledigt** bis auf den Steam-Test mit zwei Accounts

## Übergabe (für eine neue Session)
1. Regeln: `CLAUDE.md`. Design: `docs/gdd/00_index.md`. Daten: `data/*.json`. Architektur-Iststand: `docs/gdd/12_architecture.md`.
2. Werkzeuge auf diesem Windows-Rechner (alles eingerichtet und geprüft):
   - Godot 4.8 .NET: `Desktop\Godot App\Godot_v4.8-stable_mono_win64\` (self-contained per `._sc_`, Export-Vorlagen in `editor_data\export_templates\4.8.stable.mono`)
   - .NET 10 SDK, Python 3.13, Git Bash. `git remote origin` zeigt auf GitHub, lokaler Branch heisst `main`.
   - Die Skripte finden Godot über `tools/test/godot_env.sh` (sonst `GODOT=<pfad>` setzen).
3. Nach jeder Änderung: `tools/test/run_tests.sh` (nach neuen Texten zuerst `python tools/data/gen_strings.py` und Godot headless mit `--import`, sonst fehlen die Übersetzungen) → committen → pushen → `tools/build/export_build.sh`.
4. **Der User darf nie ein Godot- oder Blender-Fenster sehen.** Tests, Import und Export laufen headless. Bilder: `tools/test/capture.sh` (startet Godot über `tools/test/hidden_run.py` auf einem unsichtbaren Windows-Desktop; echter Renderer, geprüft am 21.12.2026). Blender: `--background` über `hidden_run.py`.
5. Linux-Workspace (frühere Sessions): `pip install bpy numpy pillow scipy`, Godot 4.8 Linux, `xvfb-run` für Screenshots. Bake immer mit Fenster/Xvfb, nicht `--headless`.

## Entscheide
| Thema | Entscheid | Quelle |
|---|---|---|
| Spieler / Kamera | 1–4 Coop, First-Person | User |
| Rückschläge | Ohnmacht + Item-Verlust, Turmschaden + Materialverlust; Rang sinkt nie | User |
| Karte | **Komplett fix** (Terrain, Wege, Wald, POIs, Rohstoffe, Kassetten). Zufall nur für Brände, Wetter, Ereignisse | User |
| Welt als Szenen | `KettleRidge.tscn` ist die Quelle der Wahrheit, im Editor bearbeitbar; Bake-Tool nur für Ressourcen | User |
| Turm | Auf Kuppe (+32 m), klassischer Lookout, Start heruntergekommen (nicht zerstört) | User |
| Vibe | Cozy, Ambiente zuerst | User |
| Hauptmenü | Reduziert: Szene + Wortmarke + 4 Textknöpfe (Fraunces), keine Zettel/Stempel | User-Feedback |
| **Titel** | **„Watch It“ (temporär)**. Code-Namen (`SmokeSpotters`, `smsp`, .exe) bleiben bis zum endgültigen Titel | User, 21.12.2026 |
| **Multiplayer** | **Über Lobbysystem, nicht über Adresseingabe.** Steam-Lobbys, ohne Steam LAN-Lobbys | User, 21.12.2026 |
| **Spielen-Ansicht** | Kartentafel bleibt frei sichtbar, UI steht daneben (rechte Spalte) | User, 21.12.2026 |
| Steam-Anbindung | GodotSteam GDExtension direkt über das Singleton, keine C#-Bindings | Claude (Risiko aus Kap. 09 gelöst) |
| Daten im Export | `data/` bleibt im Repo-Wurzelordner; das Export-Skript kopiert nach `res://data` | Claude |
| Treppen | Intakte Läufe = Rampe als Kollision, kaputte Läufe sperren bis zur Reparatur | Claude |
| Rauch | Shader-Säule (deterministisch, 4 Stufen), eigener Dunst für Lesbarkeit | Claude, nach Feedback |
| Fahrzeug | Abes Pickup, reparierbar ab Rang 1, feste Forstwege (max. 11 %) | User-Idee |
| Engine | Godot 4.8 stable (.NET 10 für C#) | Standard |

## Fertig
**Vor dieser Session:** GDD 00–14, Daten + Lint, Balancing-Sim (alle Ziele OK), Blender-Pipeline + Validator, Welt `KettleRidge.tscn` (Terrain, Wald ~45 000 Tannen, Weg, Turm, Rauch-Szenen, Shader, Environment „Abend“), Menü-Szene mit Kamerafahrten.

**Diese Session (21.12.2026, M0):**
- C#-Projekt baut und läuft in Godot 4.8 .NET (Assembly-Name, Solution-Datei, Export-Preset Windows).
- `GameData`: alle `data/*.json` als typisierte Records (streng: unbekannte Felder = Fehler), `Tuning` mit Punkt-Pfaden, Hot-Reload F5.
- `Settings` (`user://settings.cfg`): Sichtfeld, Maus, Lautstärke, Vollbild, VSync, Y umkehren, Sprache, Name. Standard-Tastenbelegung in `InputSetup`.
- Netz: `INetworkTransport` + ENet, `NetSession` (Solo, Host, Client, Build-Handshake, Ablehnung fremder Builds, Rückkehr ins Menü mit Hinweis).
- **Lobbysystem:** `LobbyService` mit `SteamLobbyBackend` (GodotSteam 4.24, AppID 480, Filter `game`/`build`) und `LanLobbyBackend` (UDP-Broadcast + ENet). Menü: Lobby-Liste, Lobby erstellen, Beitreten per Klick.
- Spieler: First-Person-Controller (Gehen, Sprint mit Ausdauer, Sprung, Maus), Synchronisation mit Interpolation, Namensschild, Spawn am Landeplatz mit Blick zum Turm.
- Turm begehbar: Kollision aus den Modellen, Treppenrampe + Geländer, kaputte Läufe sperren.
- Wald-Kollision (`ForestCollision.cs`): Tannenstämme als Zylinder-Pool um den lokalen Spieler (Werte in `tuning.json` → `world_collision`), 162 Felsen dauerhaft fest (konvexe Hülle). Positionen aus dem Rohpuffer der MultiMeshes, läuft darum auch headless.
- Menü: Spielen (Solo, Lobbys) neben der Kartentafel, echte Einstellungen, Pausenmenü (Esc), Titel „Watch It“, Lokalisierung DE/EN (`godot/locale/strings.csv`).
- **Zeit & Tag (M1):** `TimeService` (Host zählt, Clients per Sync), Phasen, Tageswechsel um 06:00, Zeitraffer. `DayLight` fährt Sonne, Himmel und Dunst nach `data/daylight.json` (11 Stützstellen, 19:00 = abgenommener Abend-Look). Uhr im HUD. Übersicht: `art/engine/Game_DayCycle.png`.
- Dev: Konsole F1 (`help`, `tuning`, `set`, `solo`, `host`, `join`, `leave`, `players`, `reload`, `data`, `build`, `time`, `timescale`), Debug-HUD. Startargument `--hour=13`.
- **Turm-Reparatur (Kern-Loop Paket 1, `src/Build/`):** `TowerRepair` (Knoten `Repair`), `RepairSpot`, `TowerRules`. Zehn Stellen in `tuning.json` → `repair` (Treppenläufe 2 und 3, Strebe, 3 Böden, 3 Wände, Dach), bezahlt aus Rucksack und Lager, HUD-Zielzeile «Turm x/10», wird gespeichert. Tests `repair`, `net-repair`. Offen: Stufe 1 ist erst erreichbar, wenn es eine Stelle `radio_station` gibt; Markierung der Stellen in der Welt; Klang beim Reparieren.
- **Werkzeuge (`src/Items/ToolService.cs`):** Host führt den Besitz, der Spieler veröffentlicht, was er in der Hand hat (`PlayerController.NetTool`). Tasten 1–6, Q und Mausrad; Hotbar-Zeile unten rechts; Modell in der Hand (Lage in `tuning.json` → `tools`). Umgestürzter Baum (Axt oder Bügelsäge, Säge ×1.35) und Felsbrocken (Spitzhacke) stehen in der Welt (14 Stellen, eigener Startwert, alte Stellen unverändert). Start: Hammer, Pinsel, Taschenlampe. Weitere nur über `--tools=` / Konsole `tool <id>`, bis das Bestellen steht. Test `tools`. Offen: Hammer als Bedingung für Reparaturen, Lage des Modells vor der Kamera nie im Bild geprüft, Schwung-Animation.
- **Lager und Sägebock (Paket 2, `Stockpile`, `StorageCrate`, `CraftService`, `CraftStation`):** Lagerkiste am Turmfuss (8 Plätze, «[E] Einlagern» legt alles ausser Nahrung ab), Sägebock erst für 6 Holz aufstellen, dann 2 Holz → 1 Brett. Reparaturen ziehen im Umkreis `build.storage_pull_radius_m` auch aus dem Lager. Tests `store`, `net-store`.
- **Tagesrahmen (Paket 3, `src/Core/DutyService.cs`):** Uhr und Tag im HUD auch im Release, Ansagen 13:30 / 14:00 / 20:00 und «Irgendwo steigt Rauch auf», Morgenmeldung am Funkgerät 08:00–10:00 (+1 V), Tagesdienst beim Aufwachen (+2 V, +10 CR ohne Waldbrand), Tafel mit der Tagesbilanz. Test `duty`. Offen: Sim schreibt die Morgenmeldung automatisch gut (Abweichung), Tafel und Uhr nie im Bild geprüft.
- **Modelle Werkzeuge, Gegenstände, Werkplatz:** 14 `SM_Tool_*`, 18 `SM_Item_*`, Rucksack, Werkzeugwand (`assets_tools.py`), dazu Sägebock, Lagerkiste leer/voll, Werkbank, Abwurfkiste, Reparatur-Markierung, Anschlagbrett, Wäscheleine (`assets_work.py`). Validator: 79 Modelle, 0 harte Fehler. Im Spiel benutzt: Werkzeuge in der Hand, Lagerkiste, Sägebock, Markierung. Noch nicht: Gegenstände als Modell in der Welt, Werkbank, Abwurfkiste, Anschlagbrett, Wäscheleine.
- **User-Feedback 21.12.2026 umgesetzt:** (1) Turm-Einstieg: Auf der Westseite stand das Strebenkreuz vor dem Treppenantritt; dort sind jetzt nur zwei Kopfbänder oben in den Ecken (`tower_frame`, `ENTRY`), Lauf-Test «Einstieg von aussen». (2) Werkzeuge belegen keinen Platz mehr: Wer eines besitzt, benutzt es von selbst (Axt am Baum, Spitzhacke am Fels, Hammer an der Reparatur), der Host rechnet mit dem besten Werkzeug im Besitz. (3) Hotbar 1–5 (Mausrad, Q) zeigt Handgeräte (`hand: true` in `equipment.json`) und die Dinge im Rucksack; das Gewählte liegt als Modell in der Hand. (4) Darstellung in der Hand grösser (`tools.view_scale` 1.8). Offen: Werkzeuge an der Werkbank herstellen (in Arbeit), Gegenstände in der Hand haben noch keine Funktion (essen, ablegen).
- **Bestellen und Lieferung (Paket 4, `OrderService`, `NoticeBoard`, `DropCrate`):** Anschlagbrett beim Turm, Liste mit Preisen, Lieferung am nächsten Morgen als Abwurfkiste. Test `orders`.
- **Aufträge und Funkstation (Paket 5, `QuestService`, `data/quests.json`):** zehn Aufträge führen durch den Kern-Loop (zusammen 4 V / 20 CR), HUD-Zeile unter der Uhr. Reparaturstelle `radio_station` in der Kabine, damit ist Turmstufe 1 erreichbar (`tower=1:7/11`). Test `quests`.
- **Speichern und Laden (`src/Save/`):** Ein Spielstand `user://saves/slot1/save.json` (Schema GDD Kap. 12, Version 1): Tag und Uhrzeit, Vertrauen/Gutschriften/Rang, geleerte Sammelstellen, Brände mit Alter und Zählern, erledigte Reparaturen, je Spielername Lage und Rucksack. Nur der Host schreibt, atomar (`save.tmp` → `save.json`, Vorgänger `save.bak`): beim Aufwachen, alle 300 s, beim Verlassen, beim Schliessen des Fensters, Konsole `save`. Ein neues Spiel behält den alten Stand einmal als `save_prev.json`. Wer wieder beitritt, bekommt Lage und Rucksack zurück. Testläufe (`--quit-after`) schreiben nur mit `--save-dir=`; laden mit `--load`. Headless geprüft: Lage, Rucksack, 4 geleerte Stellen, 2 Brände, Uhrzeit kommen zurück.
- **Ton (`src/Audio/AudioService.cs`, `tools/audio/gen_audio.py`):** 19 selbst erzeugte Klänge (Wind, Vögel, Grillen, Eule, Feuerknistern, Lampe, Schritte Gras/Holz, Sammeln, Markieren, Funk, Hinweis, Weckmotiv), Busse Ambience/SFX/UI, Werte in `tuning.json` → `audio`. **Niemand hat es gehört**: Pegel und Klangfarbe sind nur nach Zahlen eingestellt, der User muss reinhören.
- **Lagerfeuer neu:** kantige Flammenzungen mit eigenem Shader (`fire_flame.gdshader`) statt Partikel-Wolke; Lagerplatz an eine freie Stelle bei (−1.2 / 9.0) verlegt (stand vorher mitten in Büschen); `scatter.clearings` hält Streu-Objekte von Lager, Feldbett und Funkgerät fern.
- **Kern-Loop-Plan:** `docs/plan_kernloop.md` (Ist-Ablauf eines Tages, drei Abrisse, sieben Pakete, Fragen an den User, Widersprüche in den Daten).
- **Lagerplatz und Rauch:** `Camp.cs` (Feuerstelle mit Flammen, Funken, flackerndem Licht und drei Sitzstämmen; brennt abends und nachts, Werte in `tuning.json` → `camp`). Rauch folgt dem Tageslicht über globale Shader-Werte (`day_tint`, `day_haze`, `day_sun_dir` in `project.godot`, gesetzt von `DayLight`): nachts bläulich-dunkel statt hell. In der Rauch-Testszene geprüft; **im Spiel bei Nacht noch nicht im Bild gesehen** (Rauch war in drei Aufnahmen aus der Kabine nicht im Blickfeld; die Peilung 0° gegen die Blickrichtung ist weiter ungeklärt). Haltebalken im HUD grösser.
- **Ambiente, zweiter Durchgang:** Streu-System `Scatter.cs` (Schichten in `tuning.json` → `scatter`, Bodenart aus der Splat-Karte): 46 000 billige Fern-Tannen führen den Wald über die Kernkarte hinaus, dazu Farne, Blumen, Pilze, Stümpfe, liegende Stämme, Birken, tote Stämme (Modelle: `tools/blender/assets_nature.py`, Export `export_nature.py`). Glühwürmchen nachts über der Lichtung. Platzhalter-Quader (Sammelstellen, Feldbett, Funkgerät) laufen über `ModelLib.Visual`: Modell, falls vorhanden, sonst Quader (Modelle: `tools/blender/assets_camp.py`). Menü-Titel «Watch It» auf einer Zeile.
- **Social Media:** Ablauf und die ersten zwölf Shorts in `docs/marketing/shorts_plan.md` (Format: kurze Entwicklungs-Clips, Ziel Wishlist). Offen für den User: Sprache, Stimme, Umgang mit dem KI-Anteil, Steam-Seite.
- **Abläufe:** `docs/workflows/` (neues System, neues Modell, Ambiente und Bilder, Test und Release).
- **Ambiente, erster Durchgang (User: «cozy», Natur und Backdrop noch nicht fertig):** Himmel mit Wolkenbänken, Sonnen-/Mondscheibe und Sternen (`sky_stylized.gdshader`), drei gestaffelte ferne Bergketten rund um die Karte (`Backdrop.cs`, Form in `daylight.json`), Tiefen-Nebel mit Obergrenze statt Exponential-Nebel (ferne Berge behalten Farbe), Fernwald dunkler und körnig, wärmere Stützstellen, lesbare blaue Nacht, Petrollampe in der Kabine (abends an, morgens aus). Gilt auch fürs Menü. Vergleich: `art/engine/Compare_Ambiente_2026-12-21.png`.
- **Modelle kantiger (User-Feedback «KI-mässig abgerundet»):** Ursache war das Stylekit: jede Box rundum breit gefast und weich schattiert. Jetzt flach schattiert mit schmaler Fase (≤ 8 mm). Turm (Ruine + ausgebaut), Versorgungskiste, Pickup und Strommast neu exportiert (Blender 5.2 im Hintergrund). Vergleich: `art/engine/Compare_Edges_2026-12-21.png`. **Die Form selbst (Aufbau von Turm und Kiste) ist unverändert**, dazu braucht es die Rückmeldung des Users.
- **Bilder ohne Fenster:** `tools/test/capture.sh` rendert über `tools/test/hidden_run.py` auf einem unsichtbaren Windows-Desktop.
- **Interaktion & Inventar (M1, erster Teil):** `Interactor` (Blickstrahl 2.5 m, E halten, Haltebalken), `IInteractable`, `InventoryService` + `Inventory` (Host-autoritativ, Traggewicht 40, Stapelgrössen aus `materials.json`), 78 Sammelstellen in 7 Typen ohne Werkzeug (`ResourceNodes`, feste Lage aus Startwert + Höhenkarte, Platzhalter-Quader). Sammeln = Anfrage an den Host (Distanz, Zustand, Rucksack), Leeren/Nachwachsen wird verteilt, Nachzügler bekommen die Liste. HUD: Hinweis «[E] Asthaufen», Rucksack unten links, Meldungen («+3 Holz», «Der Rucksack ist voll»). Konsole: `give <material> [menge]`, `inv`. Werte in `tuning.json` → `interact`.
- **Schlafen:** `SleepService` + `Bed` (Feldbett als Platzhalter-Quader beim Turm, Lage in `tuning.json` → `sleep`). Ab 20:00 mit E hinlegen, Zeitraffer ×6 nur wenn alle schlafen, um 06:00 wachen alle auf (neuer Tag). Host-autoritativ; HUD dunkelt ab und zeigt «1/2 schlafen». Wer schläft, kann sich nicht bewegen; E am Bett = aufstehen.
- **Brände (M1, erster Teil):** `FireSystem` (Host): Entstehen nach den Sim-Formeln (Phase × Gefahrenstufe × Coop, Ring und Sektor gewichtet, ab Tag 2, höchstens 3, Mindestabstand), Tutorial-Brand an Tag 1 um 15:00 (bleibt bis zur ersten Meldung auf Stufe 1), Wachstum über 4 Stufen (nachts halb so schnell), Luftpatrouille am Morgen, Waldbrand nach 420 Spielminuten (−12 Vertrauen, weitere am selben Tag −4). Alle Peers sehen die Rauchsäule der Stufe (`scenes/fx/Smoke_Stage*.tscn`), Nachzügler bekommen den Stand. **Markieren** mit F / mittlerer Maustaste (Rauch im Blickkegel ±8°), **Melden** am Feldfunkgerät (E halten, 25 s): Gutschriften und Vertrauen nach `report.*`, Brand erlischt 60 Spielminuten später. `EconomyService`: Vertrauen, Gutschriften, Rang (sinkt nie), für alle synchron. HUD oben rechts: Rang · Vertrauen · Gutschriften, markierte Räuche mit Sektor und Peilung. `FireRules` = reine Formeln, im Selbsttest gegen die Daten geprüft. Startargumente `--fire-at=peilung,distanz`, `--time-scale=`.
- Tests: `tools/test/run_tests.sh` (Lint, Build, Selbsttest mit 301 Prüfungen, Turm- und Wald-Kollision, Sammeln und Schlafen solo und im Netz, Brand bis Waldbrand, Markieren und Melden solo und im Netz, Lobbytest, Netztest, Build-Ablehnung), `capture.sh`, CI-Vorlage (`tools/ci/github_ci.yml`).
- Build: `tools/build/export_build.sh` packt Daten + Hash ein, Build in `builds/latest/` geprüft (Host + Client über Lobby).
- Screenshots: `art/engine/MainMenu.png`, `MainMenu_Play.png`, `MainMenu_Settings.png`, `Game_FirstPerson.png`.

## Offene Entscheide des Users
1. **Steam-Lobby testen:** Steam starten, Spiel starten (Lobby-Titel zeigt dann „Lobbys · Steam“), Lobby erstellen, mit zweitem Account/Rechner beitreten. Bisher nur gegen die API geprüft, nicht live (Steam lief nicht, und es braucht zwei Accounts).
2. Endgültiger Titel („Watch It“ ist temporär). Danach Code-Namen, .exe und Spiel-Code umbenennen?
3. Engine-Screenshots abnehmen (`art/engine/*.png`), insbesondere das neue Layout der Spielen-Ansicht und den Tagesverlauf (`Game_DayCycle.png`).
4. Vegetations-Stil: facettiert (aktuell) beibehalten?
5. 2–3 Referenzbilder für die Spielfigur (aktuell grüne Kapsel).
6. Pickup schadensfrei (aktuell) oder mit Pannen?
7. Einstellungen als Panel (aktuell) oder diegetisch am Funkgerät?
8. **CI aktivieren:** `tools/ci/github_ci.yml` nach `.github/workflows/ci.yml` kopieren. Mein Push wurde abgelehnt, weil dem Git-Token der Scope `workflow` fehlt (`gh auth refresh -s workflow` oder Datei im GitHub-Webinterface anlegen).

### Design-Fragen aus dem GDD-Abgleich (21.12.2026): GDD und Code weichen ab, Entscheid offen
1. Brand-Position: GDD will vorgebakte Kandidaten je Sektor×Ring mit Seed; der Code würfelt Peilung und Distanz frei.
2. Tutorial-Brand: GDD «freie Sicht vom Turm»; der Code nimmt eine zufällige Richtung im Nah-Ring ohne Sichtprüfung.
3. Markierung im HUD: GDD will nur eine grobe Richtung (±15°), der Code zeigt Sektor und exakte Peilung. Das nimmt dem späteren Feuerpeiler den Nutzen.
4. Markieren ohne Fernglas (F, ±8°): Übergangslösung oder bleibt das blosse Auge im Nah-Ring erlaubt?
5. Patrouille findet markierte Brände und den Tutorial-Brand nie: gewollt?
6. Uhr: GDD will sie an der Armbanduhr; im Release-Build gibt es derzeit gar keine Uhr.
7. Ausdauer rechnet der Client (GDD: Host).
8. Late-Join: «jeder Dienst schickt seinen Stand» als Dauerlösung oder Snapshot nach Savegame-Schema?
9. Schlafen: ein festes gemeinsames Bett ohne Belegung (GDD: platzierbares Feldbett).
10. Spielen-Menü: «Beitreten per Code» aus dem GDD gegen den Entscheid «nur Lobbys».
11. Titel in GDD 01/14 auf «Watch It» umstellen oder bis zum endgültigen Titel lassen?

## Bekannte Schwächen (ehrlich)
- **Ambiente ist laut User noch nicht gut (Feedback 21.12.2026 nach dem ersten Anspielen).** Eigener Durchgang nötig; was genau stört (Licht, Farben, Wald, Himmel), ist noch offen. Bis dahin gilt das Ambiente als nicht abgenommen.
- **Steam live ungetestet** (siehe oben). Overlay-Einladungen, private Lobbys, Freunde-Liste fehlen. Ein Peer, der nie `Hello` schickt, wird noch nicht nach Zeitlimit getrennt.
- LAN-Suche: Zwei suchende Instanzen auf demselben Rechner teilen sich den Discovery-Port nicht (die zweite sieht keine Liste). Über mehrere Rechner unkritisch. Beim ersten Start kann die Windows-Firewall nachfragen.
- Wald-Kollision nur per Bot geprüft (eine Tanne), nicht von Hand: Stammradius 0.25 m × Instanz-Skalierung ist geschätzt, Fels-Hüllen sind konvex (Mulden zu). Büsche bleiben absichtlich durchlässig. Kollision gilt nur für den lokalen Spieler; spätere Host-Objekte (Tiere, Pickup) brauchen eine eigene Quelle.
- Sammeln nur per Bot geprüft, nie von Hand gespielt und nie gesehen (keine Screenshots, Godot läuft nur headless): Lage der Stellen, Grösse der Quader, Lesbarkeit des HUD sind ungeprüft. Sammelstellen sind Platzhalter-Quader ohne Modell, Ton und Animation.
- Sammeln, Lücken: `density_near` wird vorläufig als Anzahl im Umkreis von 120 m um den Turm gelesen (nicht als Dichte im ganzen Nah-Ring). Typen mit Werkzeug (umgestürzter Baum, Felsbrocken, Angelstelle) stehen noch nicht. Der Host prüft die Haltedauer nicht (ein manipulierter Client könnte sofort sammeln). Passt nur ein Teil des Ertrags in den Rucksack, verfällt der Rest. Stellen können auf dem Weg oder in Felsen liegen (nur Stämme und Turmlichtung werden gemieden). Rucksack geht beim Verlassen verloren (kein Speichern), Ablegen/Wegwerfen fehlt.
- Schlafen, Lücken: nur per Bot geprüft. Ein Bett für alle (keine Belegung), keine Liege-Pose und keine Kamerafahrt, keine Tagesbilanz-Blende, kein Speichern beim Schlafen, Sättigung im Schlaf noch nicht (Hunger fehlt). Das Feldbett steht fest im Freien bei (6 / 9), bis das Bausystem Möbel setzen kann. Das Abdunkeln ist ein schwarzer Schleier im vorläufigen HUD.
- Brände, Lücken: nie gesehen (nur headless per Bot und Log geprüft): Ob die Rauchsäulen an der richtigen Stelle stehen, auf dem Gelände aufsitzen und vom Turm aus lesbar sind, muss der User anschauen. Himmelsrichtung ist angenommen (Nord = −Z, Ost = +X). Höhe ausserhalb des Kerngebiets (±320 m) kommt vom groben Fern-Gelände. Kein Fernglas: Markieren geht mit blossem Auge, sobald die Stufe im Ring laut `fires.json` überhaupt sichtbar ist (Sichtlinie, Wetter, Licht und die Entdeckungs-Formel fehlen). Gemeldet wird immer der älteste markierte Brand, ohne Peilung/Sektor-Eingabe, darum gibt es noch keine Fehlmeldungen und keinen Fehl-Rauch. Gefahrenstufe fest 3 (kein Wetter). Waldbrand kostet erst Vertrauen (keine Bauteil-Schäden, kein Lagerverlust, keine verbrannte Zone). Tagesdienst (+2 V / +10 CR) und Morgenmeldung fehlen. Kein Funk-Dialog, kein Löschflugzeug, kein Ton. Feldfunkgerät und Feldbett sind Quader bei (3 / 9.5) und (6 / 9).
- Aus den ersten Bildern der neuen Systeme (`art/engine/Game_Fire_Night.png`, `Game_Gather.png`): Rauch leuchtet nachts hell (Material ohne Tageslicht-Bezug) und steht vom Turm aus rund 15° neben der gesetzten Peilung (Windversatz der Säule oder Himmelsrichtung, noch nicht geklärt). Der Haltebalken unter dem Hinweis ist kaum zu sehen. Im Tannen-Geäst ist die Sicht fast schwarz (Kamera steckt in den Ästen); Sammelstellen halten darum jetzt 3 m Abstand zu Stämmen.
- Tageslicht nur an einem Standort geprüft; Schatten zeigen mittags Moiré auf Tannen, Nacht ist sehr dunkel (noch keine Lampe).
- Spieler: kein Ducken, keine Stufen-Logik (Schritthöhe 0.35 m aus Kap. 08 fehlt; Treppen gehen über Rampen), kein Gamepad, kein Rebinding-Menü, Figur ist eine Kapsel.
- Kartentafel: Die Pins zeigen noch Beispiel-Spielstände. Es gibt kein Speichern/Laden.
- Menü: Lobby-Einträge und Eingabefelder nutzen noch das Standard-Aussehen von Godot (kein Logbuch-Stil).
- Tests laufen über einen eigenen Selbsttest statt GdUnit4. Die CI-Vorlage ist noch nicht aktiv und startet die Engine nicht.
- Performance: 59 fps (VSync) auf RTX 2070 bei 1280×720 in der Spielszene. Auf Zielhardware (GTX 1060 / Steam Deck) nicht gemessen, Tannen ohne LOD/Chunks.
- Grafik (unverändert): Fernberge ohne Detail, Weg ohne Steine/Pfützen, Turmholz zu hell/orange (AgX), kein Wasser, keine Tiere, kein Wind, Rauch ohne Nah-Partikel.
- Credits im Menü verschwinden teils hinter Baumkronen.

## Nächste Arbeitspakete
0b. **Werkzeuge, Rest:** `bake_world.gd` reproduziert laut Umbau den heutigen Stand (Himmel-Shader, Tiefen-Nebel, Backdrop, Scatter) und schreibt ohne `--force` nur nach `user://bake_preview/`: **nie gelaufen**, vor dem ersten echten Bake den Vergleichslauf machen (Ablauf in `docs/workflows/ambiente_und_bilder.md`). `capture_series.sh` (Zeitraffer, Kamerafahrt, MP4 über ffmpeg) ist nur im Trockenlauf geprüft. Turntables im Validator brauchen Pillow in Blenders Python; `evening.tres` und Stützstelle 19.0 weichen leicht ab. Erledigt: `capture.sh --portrait --hide-hud` (1080×1920 in voller Auflösung über eigenen Viewport, ohne 2D), blankes `--solo`, `run_tests.sh --only=<schritt>` und `--list`, Budgets und Grössen im Validator.
0c. **Modelle nachziehen:** Kiefer und Eiche stehen als Modell, aber noch nicht in der Welt; Farn B wirkt in der Mitte klobig; Eichenkrone wie ein Kugelhaufen; `PAL_BerryBlue` ungenutzt.
0a. **Ambiente weiter** (offen nach dem ersten Durchgang): zwischen Kern- und Fernwald bleibt stellenweise ein schmaler kahler Streifen; Farne wirken einzeln eher wie Blattbüschel (gezackte Wedel bräuchten ~100 Dreiecke); Palette um Birkenrinde, Laub, Farn, Blütenfarben, Pilzhut, Moos erweitern (Wünsche des Modell-Laufs, bisher nächstliegende Farben); Stumpf, Stamm, Birke haben keine Kollision; Bach oder See als Blickpunkt; Vögel, Glühwürmchen, Staub im Gegenlicht; Lagerfeuer beim Turm; Lampe ist ein Platzhalter-Zylinder (Modell fehlt); Wolken werfen keine Schatten; Ton fehlt ganz (Wind, Vögel, Grillen, Knistern). Sporadisch: Godot endete bei zwei Nacht-Aufnahmen mit «Illegal instruction» nach dem Speichern des Bildes, danach dreimal nicht mehr; beobachten.
0. **Modell-Feedback des Users abwarten** (`art/engine/Compare_Edges_2026-12-21.png`): Reichen die harten Kanten, oder sollen Turm und Kisten neu gestaltet werden (Bretter-Struktur, Beschläge, Proportionen)? `validate_models.py` nach dem Umbau noch nicht gelaufen (braucht Pillow in Blenders Python).
1. **Steam-Lobby live prüfen** (User, 2 Accounts) und Fehler daraus beheben. Danach Overlay-Einladungen (`join_requested`), Freunde-Lobbys, Zeitlimit für stumme Peers.
2. **M1 Zeit & Tag, Rest:** Tageslicht vom User abnehmen lassen und Werte in `data/daylight.json` nachziehen, Nachtlicht im Turm (Lampe).
3. **M1 Interaktion & Inventar, Rest:** Werkzeuge (Axt, Spitzhacke, Angel) und die Sammelstellen dazu, Tragen von 2-Hand-Objekten, Ablegen, Lager im Turm, Modelle für die Sammelstellen (Blender-Pipeline), Haltedauer beim Host prüfen, Rucksack-Ansicht im Logbuch.
4. **M1 Bausystem:** Raster auf Ebene L3, Slots floor/wall/insert/stair, `BuildOp`-RPC, Host-Validierung, Reparatur der kaputten Treppenläufe.
5. **M1 Brände, Rest:** Fernglas (FOV/Zoom, Kap. 08) und Markieren nur damit, Sichtlinie und Entdeckungs-Formel (Aufmerksamkeits-Hilfe), Funkmeldung mit Sektor/Peilung und Fehlmeldungen, Waldbrand-Folgen, Tagesdienst, Wetter → Gefahrenstufe, Löschflugzeug. **User: Rauch im Spiel anschauen** (Lage, Grösse, Himmelsrichtung).
6. **Speichern, Rest:** Kartentafel-Pins = echte Spielstände (heute ein Platz `slot1`, Knopf «Solo fortsetzen» und Schalter «Mit Spielstand hosten»), mehrere Plätze, Kennung über Steam-ID statt Spielername, Steam Cloud, Migrationen, Schlafende und Zeitraffer werden nicht gespeichert (alle wachen beim Laden). Das Menü mit dem Fortsetzen-Knopf ist nicht im Bild geprüft.
7. **Spieler-Feinschliff:** Stufen-Logik, Ducken, Gamepad, Rebinding, Kopfwippen (abschaltbar).
8. **Grafik-Feedback:** Holzfarben für AgX, Fernwald-Impostors + 2. Kammschicht, Wind-Shader, See im Osten, LOD/Chunks für die Tannen.
9. **Technik:** GdUnit4 einbinden und Selbsttest migrieren, CI mit Godot-Export (Windows + Linux), Linux-Preset.
