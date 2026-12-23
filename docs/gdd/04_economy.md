# 04 · Wirtschaft & Progression

Werte: `tuning.economy, report, deliveries, penalties, survival, orders, cook`, `progression.ranks/quests`, `quests.json` (Aufträge im Spiel), `equipment.json` (Preise), `materials.json`.

**Stand der Umsetzung (21.12.2026):** Umgesetzt sind Vertrauen, Gutschriften und Rang (`EconomyService`), Meldebelohnung, Tagesdienst und Morgenmeldung (`DutyService`), Aufträge (`QuestService`), Bestellen und Lieferung (`OrderService`), Hunger und Essen (`SurvivalService`), Kochen mit Kochzeit (`CraftService`), Lager (`Stockpile`), Werkzeuge (`ToolService`), eine Angelstelle am Weiher. Gebaut, aber abgeschaltet: Ohnmacht (`survival.faint_enabled` false). Nicht umgesetzt: Basislieferung, Fehlmeldungen, Waldbrand-Folgen ausser dem Vertrauensverlust, Tragen und Seilzug. Abweichungen zwischen Spiel und Sim: `docs/balancing/sim_vs_spiel.md`.

## Drei Ressourcen-Ebenen

| Ebene | Was | Herkunft | Senke |
|---|---|---|---|
| **Material** | Holz, Stein, Altmetall (Glas, Farbe, Stoff, Elektronik nur per Bestellung/Fund) | Sammeln (Nodes, `world.resource_nodes`), Lieferkisten | Bauen, Möbel, Anmalen, Reparaturen |
| **Gutschriften (CR)** | Funkkatalog-Währung | Meldungen, Aufträge, Tagesdienst (+10 ohne Waldbrand) | Werkzeug, Bestellware, Technik, Extra-Abwurf |
| **Vertrauen (V)** | Ruf → Rang | Meldungen, Aufträge, Tagesdienst (+2), Morgenmeldung (+1), Turmstufen-Aufträge | Waldbrand −12, Ohnmacht −2, Fehlmeldung −2 |

## Formeln

```
Meldung:   CR = 40 × stage_factor[s] × acc          stage_factor = [1.0, 0.8, 0.5, 0.25]
           V  = max(1, round(3 × stage_factor[s] × acc / (1 + 0.35 × (n−1))))
           acc = 1.0 (Feuerpeiler) | 0.6 (Kompass) | 0.35 (Kompass, Ring Fern)
Tagesende: wenn kein Waldbrand heute → V += 2, CR += 10
Morgenmeldung: V += 1
Rang:      Rang = max{ r | V ≥ trust_min[r] },  trust_min = [0, 10, 60, 180];  Rang sinkt nie
Lieferung: Rationen = n × (3 + extra(Rang)),  extra = 0 / 0 / +1 / +2
Sättigung: −4 pro Spielstunde wach, −1.5 im Schlaf  → ~74 pro Tag
           Ration +35, Gebratener Fisch +28, Pilzpfanne +20, Abes Pfannkuchen +45, Beeren +6
```
**Coop-Skalierung:** Die Brandrate steigt pro Zusatzspieler um 35 %. Vertrauen pro Meldung sinkt im selben Verhältnis, damit der Rang-Fortschritt (= Story-Tempo) in Solo und Coop gleich bleibt. Gutschriften skalieren nicht herunter: Mehr Spieler heisst mehr Brände, mehr Gutschriften, aber auch mehr Rationsbedarf.

**Nahrungsdruck:** 3 Rationen pro 2 Tage decken ~105 von ~148 Sättigung. Den Rest (≈ 2 min Sammeln/Angeln pro 2 Tage) holt man aus dem Wald oder bestellt ihn (30 CR / 4 Rationen). Hunger soll ein kleiner Taktgeber sein und kein Stressfaktor.

### Hunger und Essen (Stand)

`Player/SurvivalService.cs`, Knoten `Survival`, Werte `tuning.json → survival`. Der Host führt die Sättigung je Spieler und schickt jedem nur den eigenen Stand (bei jedem ganzen Punkt und jeder neuen Stufe).

| | Wert |
|---|---|
| Start / Maximum | 80 / 100 |
| Verbrauch wach | −4 pro Spielstunde |
| Verbrauch im Schlaf | −1.5 pro Spielstunde, nicht unter 10 (`sleep_satiety_floor`) |
| Hungrig (< 30) | Ausdauer erholt sich × 0.6 |
| Schwach (< 15) | Ausdauer × 0.4, Tempo × 0.7 |
| Leer (0) | Ausdauer × 0.2, Tempo × 0.7; **kein Tod**; Ohnmacht nur mit `survival.faint_enabled` (heute false, siehe unten) |

- **Essen:** Nahrung in der Hotbar wählen (Kap. 08), Linksklick (`use`). Der Host prüft den Besitz, nimmt ein Stück und schreibt den Nährwert gut (gedeckelt auf 100). Wer satt ist (Anzeige 100), isst nicht («HUD_EAT_FULL»).
- **Rohes:** Nahrung mit `cook_to` (Pilze, roher Fisch) ist roh nicht essbar; sie wird am Lagerfeuer gekocht (Kap. 05).
- Nährwerte im Spiel: Beeren +6, Gebratener Fisch +28, Pilzpfanne +20 (aus 3 Pilzen), Spiegeleier +24 (aus 3 Eiern vom eigenen Hühnerstall), Ration +35. Pfannkuchen (+45) fehlen, bis es Freischaltungen gibt (`unlock: tape_04`).
- Quellen im Spiel: Beerenstrauch und Pilzstelle (Sammelstellen), Rationen nur über das Anschlagbrett (30 CR für 4). Roher Fisch von der Angelstelle am Weiher (`interact.node_fixed.fishing_spot`, Steg bei −35.5 / 51.0, rund 63 m vom Turm): E halten 6 s, 1 Fisch, nur mit Angelrute (Anschlagbrett, `gather_mult.fish_raw` in `equipment.json`), ohne Minispiel. Die Stelle hat in `world.json` `respawn_days` 0 und gilt damit wie die einmaligen Stellen: Nach dem ersten Fang bleibt sie leer und ihr Modell ausgeblendet (`ResourceNodes.OnDayChanged` füllt nur Stellen mit `respawn_days` > 0 nach).
- HUD: Anzeige unten links über dem Rucksack, unter 30 warm-rot; Meldung beim Erreichen einer schlechteren Stufe. Gespeichert je Spieler (`players.<name>.satiety`), `food=` in NETSTATE, Konsole `hunger <wert>`, Dev-Schalter `--hunger=<wert>`.
- Verderb (`spoil_days`) wirkt nicht.
- **Ohnmacht (gebaut, abgeschaltet):** `Player/SurvivalService.Faint.cs`. Mit `survival.faint_enabled` true zählt der Host je Spieler, wie lange die Sättigung auf 0 steht (Echtsekunden bei normalem Tempo, mit dem Zeitraffer schneller; im Schlaf steht der Zähler). Nach `survival.zero_to_faint_s` (60 s) gilt `penalties.faint`: die Hälfte jedes Materialstapels im Rucksack weg (abgerundet; Nahrung und Werkzeuge bleiben), Vertrauen −2, Uhr +3 h für alle, Sättigung 30. Der Spieler steht danach am Feldbett (ohne Bett am Startpunkt), sein HUD blendet kurz schwarz (`DebugHud.Faint.cs`, `survival.faint_fade_s`, `faint_dark_s`). Nicht gebaut: Füttern durch Mitspieler (`survival.revive_window_s` liest niemand). Der Zähler steht nicht im Spielstand. Dev-Schalter `--faint-s=<sekunden>` (Debug) schaltet die Ohnmacht ein und setzt die Frist; Testschritt `faint`.

> **Offen (User):** (1) **Ohnmacht:** Das GDD (Kap. 01) sieht bei Sättigung 0 nach 60 s die Ohnmacht vor (halber Rucksack weg, +3 h, −2 V); `survival.zero_to_faint_s`, `revive_window_s` und `penalties.faint` stehen in den Daten, der Code liest sie erst mit `survival.faint_enabled` (heute false; `revive_window_s` liest er nie). Ohnmacht einschalten oder bei den milden Stufen bleiben? (2) **Basislieferung:** Im Spiel gibt es weder Startrationen noch die 3 Rationen pro Spieler alle 2 Tage; die Rechnung «Nahrungsdruck» oben und die Sim gehen davon aus. (3) **Pilze roh:** In den Daten haben Pilze einen eigenen Nährwert (+5), sind aber wegen `cook_to` roh gesperrt. Roh essbar machen oder den Wert streichen? (4) Verderb der Nahrung einbauen oder streichen? **Nachtrag 21.12.2026 abends:** Die Ohnmacht ist gebaut (`SurvivalService.Faint.cs`) und per `survival.faint_enabled` abgeschaltet, bis der User entscheidet. Die Kochstelle wartet jetzt `cook.time_s`.

## Ränge & Freischaltungen

| Rang | V | Titel | Schaltet frei (Auszug) |
|---|---|---|---|
| 0 | 0 | Anwärter | Grundkatalog (Farbroller, Angel, Fotokamera, Rationen, Farbe, Glas, Stoff, Altmetall). Axt und Spitzhacke kommen aus Aufträgen |
| 1 | 10 | Feuerwächter | Fernglas 8x, Grosser Rucksack, Handfunk, Bügelsäge, Feuerpeiler-Ersatzteile, Wetterstation, Schablonen, Blech und Elektronik am Brett, Musterbuch «Weitblick», Fehl-Rauch aktiv · Baumenü: Schindelwand, Holzbett, Sessel, Holzofen, Satteldach |
| 2 | 60 | Oberwächter | Spektiv, Kraxe, Solar, Batterie, Kameras, +1 Ration, Patrouille +0.5 h · Baumenü: Gitterrost, Blechwand, Metallgeländer, feuerfeste Truhe, Wellblechdach |
| 3 | 180 | Hauptwächter | IR-Modul, Rauchsensor, Drohne (nach Ende), +2 Rationen, Patrouille +1 h, **Ende 1 möglich** · Baumenü: Steinplatten, Glastür |

**Stand 22.12.2026 (Freischalten gebaut, `Build/UnlockService.cs`):** Schwellen gesenkt von 35 / 100 auf 10 / 60, damit der erste Aufstieg am zweiten Spieltag kommt (Einführung 4 V, Tagesdienst 2 V, Morgenmeldung 1 V, Meldung 2 V) und Rang 2 nicht erst nach der halben Saison (Sim: solo Tag 14 statt 21). Rang 3 bleibt bei 180 V, weil Ende 1 daran hängt. Das Baumenü hat vier Wege: Rang, Turmstufe, Musterbücher aus dem Bestellkatalog und Fundstücke aus alten Kisten. Die ganze Kurve steht in `docs/plan_intro_freischalten.md`, die Werte in `progression.json → ranks / unlocks`.

## Preise (Auszug, vollständig in `equipment.json`)

| Kategorie | Artikel | CR |
|---|---|---|
| Werkzeug | Axt 50 · Spitzhacke 60 · Bügelsäge 110 · Farbroller 40 · Schablonen 70 · Angel 35 · Fotokamera 30 |
| Optik | Fernglas 8x 160 · Spektiv 320 |
| Upgrades | Grosser Rucksack 120 · Kraxe 260 · Wanderschuhe 90 · Feuerpeiler-Ersatzteile 120 · Funkwecker 80 · Handfunk 140 |
| Technik | Wetterstation 180 · Solarpanel 200 · Batteriebank 140 · Kamera 300 · IR-Modul 150 · Rauchsensor 220 · Drohne 600 |
| Verbrauch | Rationen (4) 30 · Farbe (10) 18 · Glas (4) 40 · Stoff (6) 24 · Altmetall (8) 35 · Elektronik (3) 60 |
| Kosmetik | Musterbuch 50 · Farbmuster je 40 · Hängematte 45 |

### Bestellen (Stand)

`Items/OrderService.cs`, Knoten `Orders`, Werte `tuning.json → orders`. Ablauf der Lieferung: Kap. 02.

- **Katalog** (`OrderService.BuildCatalog`): tragbare Werkzeuge aus `equipment.tools` mit Preis, danach Verbrauchsgüter aus `consumables_catalog`, die bekanntes Material liefern (`gives`). Einträge ohne `gives` (Musterbuch, Farbmuster, Hängematte, Motorteile, Lackier-Set) fehlen, bis ihre Systeme stehen.
- **Nicht im Katalog:** Axt und Spitzhacke, sie sind Belohnungen der Einführung (`quests.json → reward.tool`) für jeden im Team.
- Heute bestellbar: Farbroller 40, Angelrute 35, Bügelsäge 110 (Rang 1), Fotokamera 30 (Rang 0); Fernglas 8x 160, Schablonen 70, Handfunk 140 (Rang 1); Spektiv 320 (Rang 2); Rationen (4) 30, Farbe (10) 18, Glas (4) 40, Stoff (6) 24, Altmetall (8) 35, Elektronik (3) 60, Benzin (20) 20. Fotokamera, Schablonen, Handfunk und Spektiv haben im Spiel noch keine Funktion; das Fernglas ist in Arbeit.
- Die Liste zeigt alles bis einen Rang über dem eigenen (`orders.preview_ranks`), Höheres gesperrt mit Grund. Gründe in dieser Reihenfolge: schon vorhanden, schon bestellt (beides nur Werkzeuge und Musterbücher), Rang, Warteliste voll (6), zu teuer.
- **Musterbücher und Sets** (Posten mit `unlocks`, seit 22.12.2026 bestellbar): Musterbuch «Hinterland» 50 (Fischgratparkett, Bullauge), Hängematten-Set 45 (Hängematte), Musterbuch «Weitblick» 80 ab Rang 1 (Panoramawand, Schiebefenster). Einmal für die ganze Gruppe; sie liegen nicht in der Abwurfkiste, sondern öffnen ihre Teile im Baumenü, sobald die Lieferung da ist. Farbmuster (`unlocks_palette`) folgen mit dem Farbsystem.
- Bezahlt wird beim Bestellen, geliefert beim nächsten Tageswechsel. Kein Storno.

> **Offen (User):** Bestellen am Anschlagbrett (Code) oder am Funkgerät mit Katalog (GDD Kap. 02, 10)?

**Pickup:** Benzin (Kanister 20 l = 20 CR, 0.8 l/km) ist eine kleine laufende Geldsenke. Das Lackier-Set (35 CR) ist Kosmetik.

**Geld-Senken:** Kosmetik (Farben, Muster), Komfort-Möbel, Reparaturen nach Waldbrand, Extra-Abwürfe, Lategame-Technik (Stufe 5 ≈ 1 900 CR). Damit hat Geld bis weit nach dem ersten Ende einen Zweck.

## Strafen (Details siehe Kap. 01)

| Strafe | Material | Zeit | Vertrauen | Dauerfolge |
|---|---|---|---|---|
| Waldbrand | Aussenlager −25 %, 3 Bauteile verkohlt (Reparatur 50 %) | – | −12 | Zone 3 Tage ×0.3 Ertrag, verbrannte Bäume als Deko (wachsen nach 10 Tagen nach) |
| Ohnmacht | Getragene Materialien −50 % | +3 h | −2 | – |
| Fehlmeldung | – | – | −2 | – |

**Leitplanken:** max. 1 Waldbrand-Strafe pro Tag · verkohlte Teile ≤ 25 % des verbauten Werts · Kernteile unzerstörbar · Rang sinkt nie · Indoor-Lager und feuerfeste Truhe sind sicher. Strafen machen also 1–2 Spieltage Arbeit zunichte, nie mehr.

## Sammel-Ökonomie

| Node | Ertrag | Zeit (`time_s` / `hits`, Kap. 08) | Werkzeug | Respawn |
|---|---|---|---|---|
| Asthaufen | 2–3 Holz | sofort | – | 1 Tag |
| Umgestürzter Baum | 6–8 Holz | 4 Schläge | Axt | 3 Tage |
| Stehender Baum (nur bis 60 m um den Turm) | Fichte 3, Kiefer 4, Birke 2, Eiche 6, Totholz 2, Strunk 1 Holz | 3–9 Schläge | Axt in der Hand | wächst nicht nach |
| Bretterstapel | 4–6 Holz | sofort | – | einmalig |
| Felsbrocken | 3–5 Stein | 3 Schläge | Spitzhacke | 4 Tage |
| Lose Steine | 1–2 Stein | sofort | – | 1 Tag |
| Schrotthaufen | 2–4 Altmetall | sofort | – | einmalig |
| Alte Kiste | Altmetall, Stoff, Glas gewürfelt, mindestens etwas; dazu alte Baupläne | sofort | – | einmalig |
| Beeren / Pilze | 2–4 / 1–3 | sofort | – | 2 Tage |
| Angelstelle | 1 Fisch | 6 s halten (Minispiel später) | Angel | – (unerschöpflich über `interact.node_endless`) |

Einmalige Nodes (Bretter, Schrott, Kisten) sind bewusst endlich. Sie füllen den Start, danach übernehmen Äste, Bäume, Steine und Lieferungen.

Stand: Alle zehn Typen stehen in der Welt (die mit Werkzeug, umgestürzter Baum und Felsbrocken, an 14 gewürfelten Stellen; die Angelstelle an einem festen Standort am Weiher, `interact.node_fixed`, ohne Minispiel). Arbeitswerkzeuge belegen keinen Platz: Wer eines besitzt, benutzt es an der passenden Stelle von selbst, der Host rechnet mit dem besten im Besitz (`ToolService.BestFor`; Bügelsäge am Baum × 1.35). Rezepte und Stationen: Kap. 05.

**Tragen:** Rucksack 40 / 70 / 100 Einheiten (Gewicht pro Material siehe `materials.json`). Auf der Treppe kostet Tragen 8 s pro Ebene (Leiter ×1.6). Der **Seilzug** hebt eine volle Ladung in 6 s nach oben und ist damit das erste grosse Komfort-Upgrade.

## Aufträge (Stand)

`Core/QuestService.cs` (Regeln `QuestRules`), Knoten `Quests`, Daten `data/quests.json`. Eine feste Reihe führt durch den Kern-Loop. Immer genau ein Auftrag ist aktiv, das Team teilt den Fortschritt, der Host zählt und schreibt die Belohnung über `EconomyService` gut. Was beim Aktivieren schon erfüllt ist, zählt sofort. HUD: eine Zeile oben rechts, nach dem Abschluss 4 s lang die Belohnung. Stand im Spielstand (`quests`), an Nachzügler und als `quest=` in NETSTATE. Dev-Schalter `--quest=<id>` springt zu einem Auftrag, `--tutorial-done` hinter die Einführung.

Seit 22.12.2026 sind die ersten elf Aufträge die Einführung (`tutorial: true`), erzählt über Funk: Wird ein Auftrag aktiv, sagt die Zentrale einen Satz (`radio`, Funk-Einblendung, Kap. 10), bei manchen folgt ein Bedienhinweis (`hint`). Begründung von Reihenfolge und Mengen: `docs/plan_intro_freischalten.md`. Neue Zielart `reach` (jemand aus dem Team war an einem Ort aus `quests.places`; der Host prüft zweimal pro Sekunde). Die Einstellung «Einführung überspringen» (`game/skip_intro`) beginnt ein neues Spiel bei Auftrag 12.

| # | Id | Ziel (`goal.type`) | Belohnung |
|---|---|---|---|
| 1 | `reach_tower` | zum Turm gehen, 24 m (`reach`) | keine |
| 2 | `gather_wood` | 8 Holz sammeln (`gathered`) | 1 CR |
| 3 | `repair_stair` | Treppenlauf 2 reparieren (`repaired`) | 1 V, 2 CR, Axt |
| 4 | `build_floor` | 3 Bretterböden bauen (`built`) | 1 CR |
| 5 | `build_wall` | eine Bretterwand bauen (`built`) | 1 CR |
| 6 | `build_crate` | Lagerkiste bauen (`built`) | 1 CR |
| 7 | `repair_stair_3` | Treppenlauf 3 reparieren (`repaired`) | 1 CR |
| 8 | `reach_cabin` | in die Kabine steigen (`reach`) | keine |
| 9 | `first_report` | einen Rauch melden (`reported`) | 1 V, 2 CR |
| 10 | `sleep` | eine Nacht durchschlafen (`slept`) | 1 CR |
| 11 | `checkin` | Morgenmeldung (`checkin`) | 1 CR, Spitzhacke |
| 12 | `build_chair` | Holzstuhl bauen (`built`) | 1 CR |
| 13 | `store_wood` | 6 Holz im Lager (`stored`) | 1 CR |
| 14 | `house_room` | ein geschlossener Raum mit Dach im eigenen Haus (`rooms`) | 2 Glas |
| 15 | `house_window` | ein Fenster einsetzen (`built`) | 4 Farbe |
| 16 | `paint_house` | 4 Flächen streichen (`painted`) | keine |
| 17 | `radio_station` | Funkstation im Turm aufstellen (`repaired`) | 2 CR |
| 18 | `tower_stage_1` | Turmstufe 1 (`tower_stage`) | 2 V, 4 CR |
| 19 | `yard_fence` | 6 Zaunstücke (`built`) | 3 Altmetall |
| 20 | `yard_mailbox` | Briefkasten bauen (`built`) | 4 Stein |
| 21 | `cozy_2` | Station gemütlich, Stufe 2 (`cozy`) | 3 Stoff |
| 22 | `tower_stage_2` | Turmstufe 2 | keine |
| 23 | `yard_coop` | Hühnerstall bauen (`built`) | 2 Stoff |
| 24 | `cozy_3` | Gemütlichkeit Stufe 3 | 4 Glas |
| 25 | `yard_fire_bowl` | Feuerschale bauen (`built`) | 8 Holz |
| 26 | `tower_stage_3` | Turmstufe 3 | keine |
| 27 | `house_cat` | Katzenkorb bauen (`built`) | 2 Stoff |
| 28 | `tower_stage_4` | Turmstufe 4 | keine |
| 29 | `cozy_4` | Gemütlichkeit Stufe 4 | 8 Farbe |
| 30 | `tower_stage_5` | Turmstufe 5 | keine |

**Haus, Hof und Turm wechseln sich ab** (23.12.2026, Richtung Basebuilding). Der Lohn dafür ist Material (`reward.items`): Es liegt sofort im Lager und ist genau das, was der nächste Schritt braucht (Glas vor dem Fenster, Farbe vor dem Streichen). Beim Häuschen zeigt das HUD unter dem Auftrag, was fehlt: «Wände 3/4 · Dach 0/1» (`HouseRooms.Best`).

Summe 4 V und 19 CR, bewusst höchstens etwa zwei Tagesdienste. Die Funkaufträge der Zentrale aus `progression.json → quests` (`q_first_report` +5 V / +20 CR, `q_shelter`, `q_firefinder` …, zusammen 69 V und 375 CR) sind **nicht** im Spiel.

> **Offen (User):** Die Sim schreibt je Turmstufe die Auftrags-Belohnungen aus `progression.json` gut (Stufe 1: 5 V, Stufe 2: 14 V, Stufe 3: 14 V, Stufe 4: 15 V, dazu je 30 CR). Im Spiel bringen die Aufträge zusammen 4 V. Bis Turmstufe 4 fehlen dem Spiel damit rund 44 V gegenüber der Sim (Rang 1 lag bei 35 V, seit 22.12.2026 bei 10 V). Entweder kommen die Funkaufträge der Zentrale ins Spiel, oder die Sim rechnet mit den Werten aus `quests.json`.

## Balancing-Simulation (Stand 22.12.2026)

`tools/balancing/sim.py` (300 Runs je Strategie, 40 Tage), Modell: Sammelrate 11 SE/min (Start), Ausrüstung/Rucksack skalieren, 25 % der Materialien fliessen in freie Gestaltung, Brände nach Formeln oben. Massgebend ist `docs/balancing/sim_report.md`; die Tabelle ist ein Auszug daraus.

| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Rang 3 | Ende 1 (Tag / Echtzeit) | Waldbrände/Saison |
|---|---|---|---|---|---|---|---|
| Solo vorsichtig (sammelt bis 14:00) | Tag 2 | 5 | 19 | 26 | 35 (68 %) | 35 / 9.7 h | 4.0 |
| Solo gierig (bis 17:00) | 2 | 4 | 20 | 27 | 35 (37 %) | 35 / 10.0 h | 4.9 |
| Solo unaufmerksam (baut nur, scannt kaum) | 2 | 5 | 20 | 27 | 36 (30 %) | 36 / 10.3 h | 5.8 |
| Coop 2 | 1 | 2 | 14 | 19 | 32 (87 %) | 32 / 8.8 h | 3.5 |
| Coop 4 | 1 | 2 | 10 | 14 | 32 (92 %) | 32 / 8.9 h | 2.7 |

Stand 22.12.2026 mit den Rang-Schwellen 10 / 60 / 180: Rang 1 an Tag 2 (vorher 5), Rang 2 solo an Tag 14 bis 16 (vorher 21 bis 25), coop Tag 10 bis 12. Turmstufe 3 und 4 kommen solo ein bis zwei Tage später (früher bestellte Ausrüstung bindet Gutschriften), Ende 1 bleibt im Ziel.

Pickup repariert (Median): solo Tag 6–12, coop Tag 8–10. Reparatur ≈ 85 SE + 148 CR, danach Sammeln ×1.27 (Fahrten in den Ring Mittel), Benzin ≈ 3 CR/Tag.

**Zielprüfung (alle OK):**
- Turm ist an Tag 1–2 begehbar, Unterschlupf ab Tag 2–5 (die erste Session endet mit spürbarem Fortschritt).
- Ende 1 nach ca. 9–10 h Echtzeit. Mit Overhead (Kassetten, Erkundung, Einrichten) entspricht das dem 10-h-Ziel.
- Waldbrände solo 2–6 pro Saison: Das tut weh, passiert aber selten. Gieriges Sammeln und unaufmerksames Wachen erhöhen sie messbar.
- Solo erreicht Turmstufe 5 (Kameras) in Saison 1 nicht. Das Lategame braucht neue Systeme bzw. Coop.
- Coop ist nicht trivial (> 1.5 Waldbrände/Saison bei 4 Spielern), baut aber deutlich schneller. Der Rang begrenzt das Story-Tempo.

Kosten pro Turmstufe (Referenz-Bauweg ab heruntergekommenem Turm): 92 SE / 229 SE + 8 CR / 141 SE + 274 CR / 346 SE + 314 CR / 170 SE + 1856 CR. Der Start ist bewusst schnell (Reparieren statt Neubau: Stufe 1 an Tag 1–2, Stufe 2 an Tag 2–5). Danach bremsen Glas und Feuerpeiler (Gutschriften) und der Rang.

**Bekannte Sim-Grenzen:** Die Sim kennt die am 21.12.2026 gebauten Systeme nur teilweise oder anders (Hunger, Aufträge, Kochen, Bestellen, Morgenmeldung). Die vollständige Liste mit Vorschlägen steht in `docs/balancing/sim_vs_spiel.md`. Hunger wird von der Sim-Strategie immer gemanagt (0 Ohnmachten). Im Spiel ist die Ohnmacht gebaut, aber abgeschaltet. Die Wege beim Sammeln sind pauschal. Ob Wände die Sicht blockieren, wird nicht simuliert. Im M2-Playtest wird das alles mit echten Telemetrie-Werten nachgezogen (Kap. 13).

## Debug-Hilfen (Dev-Konsole F1)

Stand: Die Tabelle ist das Zielbild. Im Code angemeldet sind `help`, `clear`, `quit`, `tuning [pfad]`, `set [schlüssel wert]`, `reload`, `data`, `build`, `solo`, `host`, `join [adresse]`, `leave`, `players`, `time [stunde]`, `timescale <faktor>`, `give <material> [menge]`, `inv`, `tool <id>`, `hunger <wert>`, `save`. Für Brände, Gefahrenstufe, Aufträge, Lager, Bestellungen und die Ohnmacht gibt es Startargumente statt Befehlen (`--fire-at`, `--danger`, `--quest`, `--stock`, `--order`, `--faint-s`; Liste in `docs/workflows/test_und_release.md`).

| Befehl | Wirkung |
|---|---|
| `time <hh:mm>` / `day <n>` / `timescale <x>` | Zeit setzen / Tag springen / Geschwindigkeit |
| `fire spawn <ring> <sector> [stage]` · `fire clear` · `fire grow` | Brände testen |
| `give <material> <n>` · `credits <n>` · `trust <n>` · `rank <r>` | Ökonomie |
| `stage <0-5>` | Turm auf Stufe setzen (baut Referenzteile) |
| `weather <type>` · `risk <1-5>` | Wetter |
| `delivery now` | Lieferung sofort |
| `tape give <1-12>` · `ending <id>` | Story/Enden |
| `patrol off` · `godeye` | Patrouille aus · alle Brände im HUD anzeigen |
| `sim_stats` | Telemetrie-Zähler (Meldungen, Waldbrände, Spotting-Zeiten) als JSON in `user://telemetry/` |
F5 lädt `data/tuning.json` neu (Hot-Reload, nur Host).
