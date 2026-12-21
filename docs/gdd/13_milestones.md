# 13 · Milestones

Grundregel: Nach jeder Änderung wird committet, gepusht und ein Build exportiert. Jede Phase endet mit einem spielbaren Build in `builds/` und einem Eintrag in `NEXT_TODO.md`.

## M0 · Fundament (Stand 21.12.2026: bis auf den Steam-Zweitaccount-Test erledigt)
- [x] Godot 4.8 .NET-Projekt, .NET 10, Nullable, Ordnerstruktur (Kap. 12), `GameData` lädt alle JSONs (+ Test, dass alle Records parsen).
- [x] GodotSteam GDExtension mit Godot 4.8 verifiziert. C#-Bindings nicht nötig (eigener dünner Wrapper).
- [x] `INetworkTransport` (ENet), `--host/--join`, 2 Kapseln laufen synchron (automatischer Test).
- [x] Lobbysystem: `LobbyService` mit Steam- und LAN-Backend, Lobby-Liste im Menü.
- [x] Hauptmenü angebunden, Einstellungen (Persistenz), Pausenmenü, Dev-Konsole F1, Hot-Reload F5, Lokalisierung DE/EN.
- [x] `export_build.sh`, `run_tests.sh`. CI-Vorlage für Lint/Sim/C#-Build liegt bereit (`tools/ci/github_ci.yml`, noch nicht aktiviert).
- [ ] Steam-Lobby mit zwei echten Accounts (480) testen. CI: Godot-Export headless, GdUnit4.
**DoD:** Zwei Instanzen (ENet/LAN) ✔ und zwei Steam-Accounts (480) treffen sich in einer Lobby (offen). Der Build-Ordner entsteht automatisch ✔.

Vorgezogen aus M1: First-Person-Controller auf der fertigen Welt, Turm-Kollision mit Treppenrampe.

## M1 · Graubox-Loop (Stand 21.12.2026: in Arbeit)
- Graubox-Terrain (Heightmap 6×6 km, Ringe markiert), Turm-Ruine aus Graubox-Kernteilen, 3 POIs. *(Stand: Statt Graubox steht bereits die fixe Welt `KettleRidge.tscn` mit Turm-Ruine als Modell; als POI-Marker gibt es Turm, Pickup-Wrack, Landeplatz.)*
- Spieler-Controller, Interaktion, Inventar, Sammeln (3 Node-Typen), Tragen, Treppe. *(Stand: Controller, Treppe, Interaktion, Inventar, Sammeln (10 Typen, davon 3 mit Werkzeug; die Angelstelle an einem festen Standort am Weiher), Werkzeuge ohne Platz mit Hotbar und das gemeinsame Lager am Turm fertig; Tragen und Ablegen offen.)*
- Bausystem: Raster L3, Slots floor/wall/insert/stair, Platzieren/Abbauen, Host-Validierung, Sync. *(Stand: Raster-Bausystem noch nicht umgesetzt. Ersatz bis dahin: elf feste Reparaturstellen am Turm, Sägebock, Werkbank und Kochstelle an festen Plätzen, Kap. 05.)*
- TimeService + Phasen, Patrouille, FireSystem (Spawn/Wachstum/Waldbrand), Fernglas, Markieren, Funkmeldung (ohne Peiler). *(Stand: alles in einer ersten Fassung fertig, Schlafen ebenfalls. Markiert wird mit blossem Auge oder weiter durchs Fernglas, gemeldet am Feldfunkgerät beim Turm ohne Eingabe von Sektor und Peilung. Die Gefahrenstufe des Tages und das Fernglas (Zoom, Maske, grössere Markier-Reichweite) sind umgesetzt. Offen: Sichtlinie, Entdeckungs-Formel, Fehlmeldungen, Patrouillen-Bonus nach Rang, Wetter als sichtbares System, Folgen des Waldbrands ausser dem Vertrauensverlust.)*
- Economy: Vertrauen, Gutschriften, Rang, Lieferung (Kisten fallen vom Himmel, ohne Helikopter). *(Stand: Vertrauen, Gutschriften und Rang (`EconomyService`), Tagesdienst und Morgenmeldung (`DutyService`), Aufträge (`QuestService`), Bestellen mit Lieferung als Abwurfkiste beim Tageswechsel (`OrderService`) fertig und synchron; Basislieferung offen.)*
**DoD:** Ein kompletter Tag ist spielbar (sammeln → bauen → Brand melden → schlafen), solo und zu zweit. *(Stand: sammeln, einlagern, sägen, reparieren, herstellen, kochen, essen, bestellen, Brand melden und schlafen laufen solo und zu zweit in den automatischen Tests; freies Bauen fehlt. Geprüft per Bot, nicht von Hand.)*

Vorgezogen aus M2: Licht und Tageszeit (`DayLight`, `data/daylight.json`), Rauch je Brandstufe, Tutorial-Brand, Ambiente (Himmel mit Wolken und Sternen, ferne Bergketten, Streuung mit Fern-Tannen und Bodenbewuchs, Petrollampe, Glühwürmchen, Lagerplatz mit Feuerstelle), Modelle für Feldbett, Feldfunkgerät, Lampe und Sammelstellen. Ebenfalls vorgezogen: Speichern und Laden (ein Platz, `src/Save/`), Hunger und Essen (Ohnmacht gebaut, aber abgeschaltet), Kochen am Lagerfeuer mit Kochzeit, Weiher mit Angelstelle, Wind in der Vegetation, Morgenmeldung, Tagesbilanz, Aufträge für den Einstieg, Ton (19 erzeugte Klänge).

## M2 · Erster Playtest ★
- Stil-Szene abgenommen → Kuppe + dichter Wald (Impostors) + Serpentine, ★-Assets aus Kap. 11 (Basisvariante je Kategorie), Rauch-VFX, Licht/Tageszeit.
- Turmstufen 0–3 komplett (Kernteile, Feuerpeiler-Minispiel, Kartentisch, Funkstation-Reparatur).
- Anmalen (Pinsel, 2 Slots, Grundpalette), 12 Möbel, Gemütlichkeit.
- Helikopter-Lieferung, Funkkatalog (Grundsortiment), Morgenmeldung, Tutorial-Brand, Aufträge bis Stufe 3.
- Hunger + Ohnmacht, Waldbrand-Strafe (verkohlt-Shader, Lagerverlust), Tagesbilanz.
- Kassetten 1–4 (Platzhalter-Stimme/TTS mit Untertitel), Logbuch (Heute, Turm, Karte).
- UI-Stil Ranger-Logbuch (nach Abnahme der Stilprobe), Proximity-Voice + Funk-Kanal.
- Telemetrie an.
**DoD:** 4 externe Tester spielen 2 Sessions à 90 min (solo + coop). Keine Blocker-Bugs, Save/Load funktioniert, Rejoin funktioniert.

### Testplan M2 (Messgrössen, Vergleich mit Sim)

| Messgrösse | Ziel (aus Sim/Design) | Quelle |
|---|---|---|
| Tag, an dem Turmstufe 1 erreicht wird | ≤ 3 (solo), ≤ 2 (coop) | Telemetrie |
| Mittlere Zeit Brand-Spawn → Markierung (Stufe 1, Ring Mittel, Turmstufe 2) | 40–90 s | Telemetrie |
| Waldbrände pro 10 Spieltage | 0.5–2 | Telemetrie |
| Anteil Brände, die mit Stufe 0/1 gemeldet werden | ≥ 50 % | Telemetrie |
| Ohnmachten pro 10 Tage | ≤ 1 | Telemetrie |
| Echtzeit pro Spieltag | 15–19 min | Telemetrie |
| „Wie stark hat der Waldbrand wehgetan?“ (1–5) | 3–4 (spürbar, nicht frustrierend) | Fragebogen |
| „Ich wollte meinen Turm schöner machen“ (1–5) | ≥ 4 | Fragebogen |
| „Ich wusste, was ich als Nächstes tun soll“ (1–5) | ≥ 4 | Fragebogen |
| Anteil Tester, die freiwillig Screenshots/Fotos machen | ≥ 50 % | Beobachtung |
Abweichungen > 30 % zur Sim → `tuning.json` anpassen, Sim neu kalibrieren (Sammelrate, Aufmerksamkeit).

## M3 · Inhalt
Abes Pickup (Reparatur, Fahren, Ladefläche, Wege), alle Varianten aus `buildparts.json` und `furniture.json`, Turmstufe 4, Schablonen, Farbsets, Fotokamera + Bilderrahmen, alle 12 Kassetten (finale Sprecher), Ende 1 + Ende 2, Ereignisse (Bär, Wanderer, Gewitter), Fehl-Rauch, Wetterstation, Figur-Anpassung (nach Referenzbildern), Tiere, Audio-Pass 1, Lokalisierung EN/DE komplett.
**DoD:** Ende 1 ist in einem kompletten Durchlauf von 9–11 h erreichbar (2 interne Durchläufe).

## M4 · Lategame
Strom, Kameras + Pult, IR, Rauchsensor, Spektiv, Dachausguck (L4), Turmstufe 5, Ende 3, Ende 4 (Nachbar), Drohne, Prestige/Neue Saison, Spätsaison-Aufträge, Turm-Postkarte.
**DoD:** Alle 4 Enden erreichbar, Sim-Ziele weiter OK, Performance-Budget eingehalten.

## M5 · Polish & Release-Vorbereitung
Audio-Pass 2, Musik final, Barrierefreiheit komplett, Steam-Deck-Verifizierung, Controller-Feinschliff, Achievements (sobald eigene AppID), Steam Cloud, Trailer-Szenen-Tool (Kap. 14), Demo-Build (Tag 1–5) für Steam Next Fest, Bugfix-Runden.
**DoD:** 0 bekannte Blocker/Kritisch, Crash-Rate < 0.5 % Sessions, Demo-Build steht.

## Definition of Done (für jedes Feature)
1. Werte kommen aus `data/*.json` (keine Magic Numbers im Code). Lint ist grün.
2. Host-autoritativ und im Coop mit 2 Instanzen getestet (ENet).
3. Unit-Test für Logik/Formeln, falls vorhanden.
4. Save/Load-Roundtrip deckt das Feature ab.
5. EN/DE-Strings vorhanden, Platz für +30 %.
6. Assets: Validator grün, D1–D8 geprüft.
7. Build exportiert, `NEXT_TODO.md` aktualisiert, committet und gepusht.
