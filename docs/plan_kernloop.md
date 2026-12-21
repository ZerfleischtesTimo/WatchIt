# Kern-Loop: Ist, Lücken, Pakete

Stand 21.12.2026. Ergebnis einer Durchsicht von GDD, Daten und Code. Zeit: 1 Spielstunde = 1 Echtminute, Start 06:00.

## Ist: ein Spieltag heute

| Minute (Uhr) | Was geht | Wo es abreisst |
|---|---|---|
| 0 (06:00) | Start neben dem Turm. HUD: Rang, Vertrauen 0, Gutschriften 60, Rucksack 0/40. | Kein Ziel, kein Auftrag. Im Release-Build fehlen Uhr und Tag (hängen an der Debug-Zeile). |
| 0–5 | 78 Sammelstellen im Umkreis von 120 m. | Nach 4–5 Minuten ist der Rucksack voll. Kein Ablegen, kein Lager, keine Verwendung (`InventoryService.Take` ruft niemand auf). |
| 5–9 | Turm: Lauf 1 begehbar, Lauf 2 und 3 gesperrt, Kabine unerreichbar. | Nichts zu tun. |
| 9 (15:00) | Tutorial-Brand, 200–600 m, zufällige Richtung. | Keine Ankündigung. Taste F wird erst am Funkgerät erklärt. |
| 9–14 | F markiert, am Feldfunkgerät 25 s halten: +24 CR / +2 V. | Gutschriften haben keine Senke. Auftragsbonus fehlt. |
| ab 20:00 | Feldbett, Zeitraffer ×6. | Ohne Uhr weiss man nicht, wann 20:00 ist. Kein Tagesabschluss. |
| Tag 2 | Asthaufen und Steine wachsen nach, Zufallsbrände beginnen. | Kein Grund für Tag 2. |

Drei Abrisse: **Material** hat keine Verwendung, **Gutschriften** kaufen nichts, der **Tag** hat kein Ziel und keine Rückmeldung.

## Soll (Zahlen aus den Daten)

- Reparatur kostet 50 % des Bauteils (`tower.ruin_start.repair_cost_share`), aufgerundet. Treppenlauf 4 Bretter + 2 Kleinteile (zwei Läufe kaputt). Stützstrebe 8 Holz + 3 Kleinteile. Diele 4 Bretter + 1 Kleinteil. Funkstation 6 Kleinteile + 2 Altmetall.
- Turmstufe 1 laut Sim: 8 Holz, 20 Bretter, 16 Kleinteile, 2 Altmetall, Ziel Tag 1–2. Stufe 2: rund 73 Bretter, 29 Kleinteile, 2 Stoff, Ziel Tag 2–5.
- Sägebock (6 Holz): 2 Holz → 1 Brett in 3 s.
- Melden: 40 CR × Stufenfaktor [1.0, 0.8, 0.5, 0.25] × Ring. Tagesdienst +2 V / +10 CR ohne Waldbrand, Morgenmeldung 08:00 +1 V, Aufträge (`q_first_report` +5 V / +20 CR).
- Bestellen: Kleinteilbox (12) 30 CR, Rationen 30, Glas 40, Stoff 24, Axt 50, Spitzhacke 60, Angel 35. Lieferung alle 2 Tage um 10:00.
- In der Nähe liegen einmalig 12–24 Kleinteile, Stufe 1 und 2 brauchen rund 45: das ist der eingebaute Grund für Bestellungen.

## Pakete (Reihenfolge)

Muster für alle: Dienst als Knoten in `Game.tscn`, Anfrage per `AnyPeer`-RPC, Host prüft, Stand per `Authority`-RPC an alle und an Nachzügler, Log mit festem Präfix. Neue NETSTATE-Felder zwischen `eco=` und `time=`.

1. **Turm-Reparatur aus gesammeltem Material.** Feste Reparaturstellen am Turm verbrauchen Rucksack-Material. Ruinen- und ausgebautes Modell tragen dieselben Knotennamen (`Flight1–3`, `Deck_x_y`, `Wall0–19`, `Roof`, `TowerFrame`): reparieren = Knoten tauschen, Kollision neu bauen. Neu `src/Build/TowerRepair.cs`, `RepairSpot.cs`, `TowerRules.cs`; `tuning.json` → `repair`. Test: `--bot-repair`, `--give=`, `--repaired=`, NETSTATE `tower=<stufe>:<erledigt>/<alle>`.
2. **Lager am Turm und Sägebock.** Gemeinsamer Bestand (`Stockpile`), `CraftService` liest `materials.crafting`. Reparaturen ziehen erst aus dem Rucksack, dann aus dem Lager. NETSTATE `store=`.
3. **Tagesrahmen und Tagesabschluss.** Uhr und Tag im HUD auch im Release, Hinweise 13:30 / 14:00 / 20:00, Ansage bei neuem Brand, Tagesdienst, Tagesbilanz beim Aufwachen, Morgenmeldung. Neu `DutyService`. NETSTATE `duty=`.
4. **Bestellen per Funk und Lieferung.** `DeliveryService`, `SupplyCrate`, Katalog-Tafel; `EconomyService.TrySpend`. Am Funkgerät: Brand melden > Morgenmeldung > Katalog. NETSTATE `orders=`.
5. **Aufträge und Turmstufen 1–2.** `QuestService` (`repair`, `report_fire`, `tower_stage`), Funkstation in der Kabine, restliche Reparaturstellen. Aufträge brauchen `label_en`.
6. **Wachen schärfen.** Gefahrenstufe aus `risk_by_day_band` statt fest 3, Patrouillen-Bonus nach Rang und Turmstufe, Markieren mit Sichtlinie, Fernglas.
7. **Hunger und Essen.** Sättigung beim Host, Essen aus dem Rucksack, Ohnmacht.

Später: Fehlmeldungen, Waldbrand-Folgen, freies Bausystem mit Raster, Anmalen, Möbel, Helikopter, Wetter, Werkbank, Pickup, Kassetten.

## Fragen an den User (mit Empfehlung)

1. Reparatur über feste Stellen, bevor das Raster-Bausystem kommt? Empfehlung: ja.
2. Feldfunkgerät bleibt als Notfunk, bis die Station in der Kabine repariert ist? Empfehlung: ja.
3. Lager gemeinsam oder pro Spieler? Empfehlung: gemeinsam.
4. Uhr: Armbanduhr (GDD) oder HUD? Empfehlung: jetzt klein im HUD.
5. Lieferung an Tag 1? Empfehlung: Willkommenskiste beim Turm, reguläre Abwürfe ab Tag 3.
6. Tagesbilanz: 6 s sichtbar, wegklickbar.
7. Hammer als Pflicht für Reparaturen? Empfehlung: ja, als Start-Werkzeug.
8. Hunger früh oder später? Empfehlung: später.

## Widersprüche zwischen Daten, GDD, Modell und Code

- Landeplatz: `world.json` sagt 70 m südlich, der Marker liegt rund 10 m vom Turm im Nordosten. Die «Grosse Wiese» fehlt in der Szene.
- Fenster: `tower.json` 13 von 16 kaputt; das Modell hat 20 Öffnungen (3 intakt, 6 vernagelt, 11 kaputt).
- Dielen und Balkon: Daten 6 morsche Dielen und 10 fehlende Balkonzellen, Modell 3 und 8.
- Tür: `missing_door` in den Daten, das Modell hat keine Türöffnung (Einstieg über die Bodenluke).
- Gefahrenstufe: Code fest 3, Daten für Tag 1–5 Basis 1. Früh rund 1.7-mal so viele Brände wie geplant.
- Kleinteile an Tag 1: Stufe 1 braucht 13–16, in der Nähe liegen im schlechtesten Fall 12.
- Bretter: Stufe 1 braucht 20, einmalig vorhanden 8–12: der Sägebock ist schon an Tag 1 nötig.
- Coop-Zuschlag doppelt: `fire.coop_rate_per_extra_player` und `coop.fire_rate_bonus_per_extra_player`.
- Sim schreibt Morgenmeldung und Tag-1-Lieferung automatisch gut; im Spiel gibt es beides noch nicht.
