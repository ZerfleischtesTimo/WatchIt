# Kern-Loop: Ist, Lücken, Pakete

> **Überholt seit 23.12.2026:** Sägebock, Werkbank, Bretter und Werkzeug-Rezepte gibt es nicht mehr. Es gilt `docs/plan_basebuilding.md`. Dieses Dokument bleibt als Verlauf stehen.

Stand 21.12.2026, Abend. Die Durchsicht von GDD, Daten und Code stammt vom Morgen desselben Tages; seither sind die Pakete 1 bis 5 gebaut, 6 und 7 zum Teil. Nachgeführt am späten Abend (Fernglas, Weiher mit Angelstelle, Kochzeit, Ohnmacht gebaut und abgeschaltet). Zeit: 1 Spielstunde = 1 Echtminute, Start 06:00.

## Stand der Pakete (Kurzform)

| Paket | Stand | Offen |
|---|---|---|
| 1 Turm-Reparatur | **erledigt** | Klang, Markierung der Stellen nie im Bild geprüft |
| 2 Lager und Sägebock | **erledigt**, dazu die Werkbank (aus «Später» vorgezogen) | Kosten der Werkbank und der Rezepte nicht balanciert |
| 3 Tagesrahmen und Tagesabschluss | **erledigt** | Tafel und Uhr nie im Bild geprüft; Funk, Glocke, Stempel fehlen |
| 4 Bestellen und Lieferung | **erledigt**, anders als geplant (Anschlagbrett statt Funk, Lieferung jeden Morgen) | Basislieferung, Willkommenskiste, Helikopter |
| 5 Aufträge und Turmstufen 1–2 | **teilweise**: Aufträge und Stufe 1 ja, Stufe 2 nein | Reparaturstellen für Stufe 2 (Träger, Tür, Fenster, Bett), Funkaufträge der Zentrale |
| 6 Wachen schärfen | **teilweise**: Gefahrenstufe und Fernglas ja | Patrouillen-Bonus, Sichtlinie, Entdeckungs-Formel |
| 7 Hunger und Essen | **gebaut**: Sättigung, Essen, Kochen mit Kochzeit, Angelstelle am Weiher; Ohnmacht gebaut, aber abgeschaltet | Ohnmacht einschalten (User-Entscheid), Füttern, Pfannkuchen, Verderb; Angelstelle gibt nur einen Fisch je Spielstand |

Einzelheiten unter «Pakete». Was die Sim davon nicht oder anders rechnet: `docs/balancing/sim_vs_spiel.md`.

## Ein Spieltag heute (Abend des 21.12.2026)

| Uhr | Was geht |
|---|---|
| 06:00 | Start neben dem Turm. HUD: Zielzeile «Turm x/11», Uhr mit Tag, Phase und Gefahrenstufe, aktiver Auftrag, Rang · Vertrauen · Gutschriften, Rucksack, Sättigung 80, Hotbar. |
| Morgen | Aufträge führen: 8 Holz sammeln, 6 einlagern, Sägebock aufstellen, 4 Bretter sägen, Treppenlauf 2 reparieren. 08–10 Uhr Morgenmeldung am Funkgerät (+1 V). |
| 13:30 / 14:00 | Ansagen «Patrouille dreht ab» / «Der Wald gehört euch». |
| 15:00 (Tag 1) | Tutorial-Brand, Ansage «Irgendwo steigt Rauch auf». F markiert, am Feldfunkgerät 25 s halten. |
| Tagsüber | Gutschriften am Anschlagbrett ausgeben (Lieferung am nächsten Morgen), Werkbank aufstellen, Axt herstellen, Beeren essen, Pilze am Lagerfeuer kochen (3 s je Gericht), mit Angelrute am Weiher einen Fisch fangen und braten. |
| ab 20:00 | Feldbett, Zeitraffer × 6. |
| 06:00 | Tagesdienst (+2 V, +10 CR ohne Waldbrand), Tafel mit der Tagesbilanz, Abwurfkiste, neue Gefahrenstufe, Spielstand. |

Die drei Abrisse vom Morgen (Material ohne Verwendung, Gutschriften ohne Senke, Tag ohne Ziel) sind geschlossen. Neue Lücken: Nach Turmstufe 1 und Auftrag 11 gibt es kein nächstes Ziel; Nahrung ist knapper als geplant (keine Basislieferung); gesehen und von Hand gespielt hat den Ablauf noch niemand.

## Ausgangslage: ein Spieltag am Morgen des 21.12.2026 (vor den Paketen)

| Minute (Uhr) | Was geht | Wo es abreisst |
|---|---|---|
| 0 (06:00) | Start neben dem Turm. HUD: Rang, Vertrauen 0, Gutschriften 60, Rucksack 0/40. | Kein Ziel, kein Auftrag. Im Release-Build fehlen Uhr und Tag (hängen an der Debug-Zeile). |
| 0–5 | 78 Sammelstellen im Umkreis von 120 m. | Nach 4–5 Minuten ist der Rucksack voll. Kein Ablegen, kein Lager, keine Verwendung (`InventoryService.Take` ruft niemand auf). |
| 5–9 | Turm: Lauf 1 begehbar, Lauf 2 und 3 gesperrt, Kabine unerreichbar. | Nichts zu tun. |
| 9 (15:00) | Tutorial-Brand, 200–600 m, zufällige Richtung. | Keine Ankündigung. Taste F wird erst am Funkgerät erklärt. |
| 9–14 | F markiert, am Feldfunkgerät 25 s halten: +24 CR / +2 V. | Gutschriften haben keine Senke. Auftragsbonus fehlt. |
| ab 20:00 | Feldbett, Zeitraffer ×6. | Ohne Uhr weiss man nicht, wann 20:00 ist. Kein Tagesabschluss. |
| Tag 2 | Asthaufen und Steine wachsen nach, Zufallsbrände beginnen. | Kein Grund für Tag 2. |

Drei Abrisse: **Material** hat keine Verwendung, **Gutschriften** kaufen nichts, der **Tag** hat kein Ziel und keine Rückmeldung. (Stand heute: siehe oben.)

## Soll (Zahlen aus den Daten)

- Reparatur kostet 50 % des Bauteils (`tower.ruin_start.repair_cost_share`), aufgerundet. Treppenlauf 4 Bretter + 2 Kleinteile (zwei Läufe kaputt). Stützstrebe 8 Holz + 3 Kleinteile. Diele 4 Bretter + 1 Kleinteil. Funkstation 6 Kleinteile + 2 Altmetall.
- Turmstufe 1 laut Sim: 8 Holz, 20 Bretter, 16 Kleinteile, 2 Altmetall, Ziel Tag 1–2. Stufe 2: rund 73 Bretter, 29 Kleinteile, 2 Stoff, Ziel Tag 2–5.
- Sägebock (6 Holz): 2 Holz → 1 Brett in 3 s.
- Melden: 40 CR × Stufenfaktor [1.0, 0.8, 0.5, 0.25] × Ring. Tagesdienst +2 V / +10 CR ohne Waldbrand, Morgenmeldung 08:00 +1 V, Aufträge (`q_first_report` +5 V / +20 CR).
- Bestellen: Kleinteilbox (12) 30 CR, Rationen 30, Glas 40, Stoff 24, Axt 50, Spitzhacke 60, Angel 35. Lieferung alle 2 Tage um 10:00. (Im Spiel heute: Axt, Spitzhacke und Angel nur über die Werkbank, Lieferung jeden Morgen um 06:00.)
- In der Nähe liegen einmalig 12–24 Kleinteile, Stufe 1 und 2 brauchen rund 45: das ist der eingebaute Grund für Bestellungen.

## Pakete (Reihenfolge)

Muster für alle: Dienst als Knoten in `Game.tscn`, Anfrage per `AnyPeer`-RPC, Host prüft, Stand per `Authority`-RPC an alle und an Nachzügler, Log mit festem Präfix. Neue NETSTATE-Felder zwischen `eco=` und `time=`.

1. **Turm-Reparatur aus gesammeltem Material.** Feste Reparaturstellen am Turm verbrauchen Rucksack-Material. Ruinen- und ausgebautes Modell tragen dieselben Knotennamen (`Flight1–3`, `Deck_x_y`, `Wall0–19`, `Roof`, `TowerFrame`): reparieren = Knoten tauschen, Kollision neu bauen. Neu `src/Build/TowerRepair.cs`, `RepairSpot.cs`, `TowerRules.cs`; `tuning.json` → `repair`. Test: `--bot-repair`, `--give=`, `--repaired=`, NETSTATE `tower=<stufe>:<erledigt>/<alle>`.
   - **Stand: erledigt.** Elf Stellen (Treppenläufe 2 und 3, Strebe, 3 Böden, 3 Wände, Dach, Funkstation), Hammer als Bedingung (Startwerkzeug), HUD-Zielzeile, im Spielstand. Tests `repair`, `net-repair`. Offen: Klang; Markierung der Stellen nie im Bild geprüft.
2. **Lager am Turm und Sägebock.** Gemeinsamer Bestand (`Stockpile`), `CraftService` liest `materials.crafting`. Reparaturen ziehen erst aus dem Rucksack, dann aus dem Lager. NETSTATE `store=`.
   - **Stand: erledigt.** Lagerkiste mit 8 Plätzen, Sägebock (6 Holz, dann 2 Holz → 1 Brett). Dazu vorgezogen: **Werkbank** bei (−7.5 / −1.5) für 4 Bretter und 2 Kleinteile, mit Liste und acht Rezepten (fünf Werkzeuge, Blech, Kleinteile). NETSTATE `store=`, `craft=`. Tests `store`, `craft`, `net-store`, `net-craft`. Offen: Kosten gesetzt, nicht balanciert; Rezeptzeiten der Werkbank wirken nicht.
3. **Tagesrahmen und Tagesabschluss.** Uhr und Tag im HUD auch im Release, Hinweise 13:30 / 14:00 / 20:00, Ansage bei neuem Brand, Tagesdienst, Tagesbilanz beim Aufwachen, Morgenmeldung. Neu `DutyService`. NETSTATE `duty=`.
   - **Stand: erledigt** (`src/Core/DutyService.cs`). Test `duty`; ein Netz-Schritt dafür fehlt. Offen: Tafel und Uhr nie im Bild geprüft; die Sim schreibt die Morgenmeldung weiter automatisch gut.
4. **Bestellen per Funk und Lieferung.** `DeliveryService`, `SupplyCrate`, Katalog-Tafel; `EconomyService.TrySpend`. Am Funkgerät: Brand melden > Morgenmeldung > Katalog. NETSTATE `orders=`.
   - **Stand: erledigt, mit Abweichungen.** Gebaut als `OrderService` mit `NoticeBoard` (Anschlagbrett beim Turm statt Katalog am Funkgerät) und `DropCrate` (Abwurfkiste an fester Stelle). Lieferung beim nächsten Tageswechsel statt alle 2 Tage um 10:00. Am Funkgerät gilt nur Brand melden > Morgenmeldung. Tests `orders`, `net-order`. Offen: Basislieferung (Rationen, Farbe, Kleinteile), Willkommenskiste an Tag 1, Extra-Abwurf, Helikopter.
5. **Aufträge und Turmstufen 1–2.** `QuestService` (`repair`, `report_fire`, `tower_stage`), Funkstation in der Kabine, restliche Reparaturstellen. Aufträge brauchen `label_en`.
   - **Stand: teilweise.** `QuestService` mit elf Aufträgen aus `data/quests.json` (Zielarten `gathered`, `stored`, `station_built`, `crafted`, `repaired`, `reported`, `checkin`, `slept`, `owns_tool`, `tower_stage`; zusammen 4 V / 20 CR), HUD-Zeile, Spielstand, NETSTATE `quest=`, Test `quests`. Reparaturstelle `radio_station` in der Kabine, Turmstufe 1 erreichbar (`tower=1:7/11`). **Offen:** Turmstufe 2 (es fehlen Stellen für Kabinenträger, Tür, vernagelte oder verglaste Fenster und das Bett im Turm), die Funkaufträge der Zentrale aus `progression.json`, ein Ziel nach Auftrag 11.
6. **Wachen schärfen.** Gefahrenstufe aus `risk_by_day_band` statt fest 3, Patrouillen-Bonus nach Rang und Turmstufe, Markieren mit Sichtlinie, Fernglas.
   - **Stand: teilweise.** Gefahrenstufe des Tages erledigt (`FireRules.Danger.cs`, `FireSystem.Danger.cs`, Uhrzeile, Ansage, NETSTATE `danger=`, `--danger=`, Test `danger`); die Obergrenze zählt nur ungemeldete Brände. Fernglas erledigt (`FireRules.Binoculars.cs`, `PlayerController.Binoculars.cs`: Zoom, Maske, weiter markieren; NETSTATE `aim=`, Test `binoculars`). **Offen:** Patrouillen-Bonus (`FireRules.PatrolCoverage` hat den Parameter, `FireSystem` übergibt ihn nicht), Sichtlinie, Entdeckungs-Formel, Startwert der Wetterfolge je Spielstand.
7. **Hunger und Essen.** Sättigung beim Host, Essen aus dem Rucksack, Ohnmacht.
   - **Stand: gebaut, Ohnmacht abgeschaltet.** `SurvivalService`: Sättigung je Spieler beim Host, drei Hungerstufen mit Faktoren auf Ausdauer und Tempo, Essen aus der Hotbar per Linksklick, Schlafdeckel 10, HUD, Spielstand, NETSTATE `food=`. Kochen am Lagerfeuer (Kochstelle im `CraftService`, zwei Rezepte) mit Kochzeit `cook.time_s` (3 s, `CraftService.Cooking.cs`). Angelstelle am Weiher (`interact.node_fixed.fishing_spot`, 1 Fisch in 25 s, nur mit Angelrute). Ohnmacht in `SurvivalService.Faint.cs` nach `penalties.faint`, per `survival.faint_enabled` false aus. Tests `food`, `faint`, `cook`, `tools` (Angelstelle), `net-food`, `net-cook`. **Offen:** Ohnmacht einschalten (User-Entscheid), Füttern durch Mitspieler, Pfannkuchen (Freischaltung), Verderb, Modelle für Nahrung in der Hand; die Angelstelle bleibt nach einem Fang leer (`respawn_days` 0).

Später: Fehlmeldungen, Waldbrand-Folgen, freies Bausystem mit Raster, Anmalen, Möbel, Helikopter, Wetter, Pickup, Kassetten. (Die Werkbank ist vorgezogen und steht.)

## Fragen an den User (mit Empfehlung)

Die Pakete sind nach den Empfehlungen gebaut. Eine Antwort des Users ist zu keiner der Fragen vermerkt (weder hier noch in `NEXT_TODO.md`); sie bleiben darum stehen, mit dem Vermerk, was der Code heute tut.

1. Reparatur über feste Stellen, bevor das Raster-Bausystem kommt? Empfehlung: ja. *Code: so gebaut.*
2. Feldfunkgerät bleibt als Notfunk, bis die Station in der Kabine repariert ist? Empfehlung: ja. *Code: Das Feldfunkgerät bleibt auch nach der Reparatur der Funkstation das einzige Funkgerät; die Station in der Kabine ist nur eine Reparaturstelle.*
3. Lager gemeinsam oder pro Spieler? Empfehlung: gemeinsam. *Code: gemeinsam.*
4. Uhr: Armbanduhr (GDD) oder HUD? Empfehlung: jetzt klein im HUD. *Code: HUD.*
5. Lieferung an Tag 1? Empfehlung: Willkommenskiste beim Turm, reguläre Abwürfe ab Tag 3. *Code: keine Willkommenskiste, keine regulären Abwürfe; nur Bestelltes, am nächsten Morgen.*
6. Tagesbilanz: 6 s sichtbar, wegklickbar. *Code: Tafel beim Aufwachen.*
7. Hammer als Pflicht für Reparaturen? Empfehlung: ja, als Start-Werkzeug. *Code: so gebaut.*
8. Hunger früh oder später? Empfehlung: später. *Code: schon gebaut (Ohnmacht gebaut, aber abgeschaltet).*

Neu dazugekommen (als Kasten «Offen (User)» in den GDD-Kapiteln 02, 03, 04, 05, 08, 10): Lieferrhythmus und Basislieferung, Morgenmeldung in der Sim, Startwert der Wetterfolge, Sturm-Faktor und Patrouillen-Bonus, Ohnmacht, rohe Pilze, Verderb, Werkzeuge herstellen statt kaufen, Belohnung der Aufträge, Kochen am Lagerfeuer oder Holzofen, Kochzeit, Hotbar mit 5 oder 6 Plätzen, Tastenbelegung Q und Linksklick, dauernd sichtbares HUD.

## Widersprüche zwischen Daten, GDD, Modell und Code

- Landeplatz: `world.json` sagt 70 m südlich, der Marker liegt rund 10 m vom Turm im Nordosten. Die «Grosse Wiese» fehlt in der Szene.
- Fenster: `tower.json` 13 von 16 kaputt; das Modell hat 20 Öffnungen (3 intakt, 6 vernagelt, 11 kaputt).
- Dielen und Balkon: Daten 6 morsche Dielen und 10 fehlende Balkonzellen, Modell 3 und 8.
- Tür: `missing_door` in den Daten, das Modell hat keine Türöffnung (Einstieg über die Bodenluke).
- ~~Gefahrenstufe: Code fest 3, Daten für Tag 1–5 Basis 1.~~ **Behoben am 21.12.2026:** Der Code rechnet die Stufe je Tag aus Tagesband und Wetter wie die Sim (`FireRules.DangerOf`); `fire.risk_default` gilt nur noch ohne passendes Band. Rest: Die Wetterfolge kommt aus dem festen `fire.danger_seed` (jede Saison gleich), die Sim würfelt sie je Lauf.
- Kleinteile an Tag 1: Stufe 1 braucht 13–16, in der Nähe liegen im schlechtesten Fall 12. Seit der Werkbank kommen 2 (aufstellen) und 1 je Werkzeug dazu.
- Bretter: Stufe 1 braucht 20, einmalig vorhanden 8–12: der Sägebock ist schon an Tag 1 nötig. Die Werkbank braucht weitere 4.
- Coop-Zuschlag doppelt: `fire.coop_rate_per_extra_player` (Brandrate) und `coop.fire_rate_bonus_per_extra_player` (Vertrauen pro Meldung). Beide stehen auf 0.35; Spiel und Sim lesen sie gleich, aber wer nur einen ändert, verschiebt das Rang-Tempo im Coop.
- Morgenmeldung: Im Spiel muss man sie im Fenster 08–10 Uhr machen, die Sim schreibt sie jeden Tag gut.
- Lieferung: Die Sim liefert an Tag 1 und danach alle 2 Tage 3 Rationen pro Spieler und startet mit 4 Rationen pro Spieler. Im Spiel gibt es keine Basislieferung und keinen Startvorrat. `time.delivery_hour`, `time.delivery_interval_days` und `deliveries.*` liest nur die Sim.
- Aufträge: zwei Quellen. `data/quests.json` (im Spiel, 4 V / 20 CR) und `progression.json → quests` (nicht im Spiel, 69 V / 375 CR). Die Sim rechnet mit festen Zahlen nach der zweiten (`quests_trust` in `sim.py`).
- Werkzeuge: `equipment.json` führt Preise für Axt, Spitzhacke, Bügelsäge (Rang 1), Angel und Farbroller; im Spiel sind sie nicht bestellbar, sondern Rezepte der Werkbank ohne Rang. Die Sim kauft Axt und Bügelsäge für Gutschriften.
- Hunger: `survival.zero_to_faint_s` und `penalties.faint` liest das Spiel seit dem Abend des 21.12.2026 (`SurvivalService.Faint.cs`), sie wirken aber nur mit `survival.faint_enabled` true oder `--faint-s`; die Sim rechnet die Ohnmacht anders (sofort, ohne Zeitsprung, `sim_vs_spiel.md` H3). `survival.revive_window_s`, `penalties.faint.wake_location` und `spoil_days` der Nahrung liest niemand.
- Kochen: `cook.time_s` wirkt seit dem Abend des 21.12.2026; die `time_s` der Werkbank-Rezepte wirken weiter nicht.
- Angelstelle: `world.json` gibt ihr `respawn_days` 0 (die Tabelle in GDD Kap. 04 nennt keinen Respawn) und `density_near` 3 / `density_mid` 6. Im Spiel steht eine Stelle am Weiher, und der Code behandelt `respawn_days` 0 wie bei den einmaligen Stellen: nach einem Fang bleibt sie leer. Das Minispiel aus dem GDD fehlt. **Nachtrag 21.12.2026 nachts: behoben, die Angelstelle ist jetzt unerschöpflich (`interact.node_endless`); `respawn_days` 0 allein bleibt «einmalig» (Bretterstapel, Schrott, Kiste).**
- Hotbar: `equipment.json → hotbar_slots` = 5, GDD Kap. 05 und 08 nennen 6.
- Pilze: eigener Nährwert +5 in `materials.json`, wegen `cook_to` roh nicht essbar.
- Kommentar in `tools/test/run_tests.sh`, Schritt `craft`: nennt für die Werkbank noch 10 Bretter, 4 Altmetall, 4 Kleinteile; die Daten und der Test selbst rechnen mit 4 Bretter, 2 Kleinteile.
