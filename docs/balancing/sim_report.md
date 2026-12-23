# Balancing-Report (automatisch erzeugt)

Quelle: `tools/balancing/sim.py`, 300 Runs pro Strategie, 40 Spieltage, Seed 1.

## Kosten pro Turmstufe (Referenz-Bauweg)

| Stufe | Sammel-Einheiten (SE) | Gutschriften (CR) |
|---|---|---|
| 1 | 39 | 0 |
| 2 | 84 | 8 |
| 3 | 58 | 274 |
| 4 | 167 | 314 |
| 5 | 78 | 1856 |

Pickup-Reparatur (Referenz): 52 SE + 148 CR, Sammel-Multiplikator x1.27, Benzin 3.2 CR/Tag.


## Ergebnisse (Median, Anteil der Runs, die das Ziel erreichen)

| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 | Rang 1 | Rang 2 | Rang 3 | Ende 1 Tag | Ende 1 Echtzeit h | Pickup Tag | Waldbraende/Saison | gemeldet | Patrouille | Ohnmachten |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| solo_careful | 1.0 (100%) | 2.0 (100%) | 15.0 (100%) | 22.0 (100%) | - (0%) | 1.0 (100%) | 13.0 (100%) | 34.0 (69%) | 34.0 (69%) | 9.5 | 3 | 4.1 | 40.9 | 25.4 | 0.0 |
| solo_greedy | 1.0 (100%) | 2.0 (100%) | 17.0 (100%) | 25.0 (100%) | - (0%) | 2.0 (100%) | 15.0 (100%) | 36.0 (34%) | 36.0 (34%) | 10.0 | 3 | 5.2 | 39.7 | 24.9 | 0.0 |
| solo_idle | 1.0 (100%) | 2.0 (100%) | 16.0 (100%) | 25.0 (100%) | - (0%) | 2.0 (100%) | 15.5 (100%) | 35.0 (20%) | 35.0 (20%) | 9.8 | 3 | 6.3 | 38.4 | 25.5 | 0.0 |
| coop_2 | 1.0 (100%) | 2.0 (100%) | 12.0 (100%) | 17.0 (100%) | 39.0 (8%) | 2.0 (100%) | 11.0 (100%) | 31.0 (89%) | 31.0 (89%) | 8.6 | 3 | 3.3 | 58.5 | 34.0 | 0.0 |
| coop_4 | 1.0 (100%) | 2.0 (100%) | 9.0 (100%) | 14.0 (100%) | 32.0 (98%) | 2.0 (100%) | 10.0 (100%) | 32.0 (93%) | 32.0 (93%) | 8.9 | 3 | 2.6 | 97.0 | 43.3 | 0.0 |

## Zielpruefung

| Ziel | Ergebnis |
|---|---|
| Turmstufe 1 (begehbar) solo spaetestens Tag 3 | OK |
| Ende 1 solo vorsichtig: Median 8-11 h Echtzeit (ohne Menue-/Erkundungs-Overhead) | OK |
| Ende 1 coop 4: Median 7-11 h | OK |
| Waldbraende solo vorsichtig 2-6 pro Saison (tut weh, aber selten) | OK |
| Gierig sammeln oder untaetig wachen erhoeht Waldbraende | OK |
| Solo erreicht Stufe 5 (Kameras) nicht in Saison 1 -> Lategame braucht neue Systeme | OK |
| Coop nicht trivial: coop_4 hat > 1.5 Waldbraende/Saison | OK |

Lesehilfe: 'Stufe k' = Spieltag, an dem Turmstufe k fertig ist. Ende 1 = Abloesung (Rang 3 + Stufe 4).

## Heutige Stufen-Bedingungen

Alter Weg = `STAGE_BUNDLES` (Referenz-Bauweg mit Seilzug, Balkon, Panorama, Strom und Kameras; daran haengt die Zielpruefung). Heutiger Weg = `STAGE_BUNDLES_NOW`: guenstigster plausibler Weg, der genau `tower.json` `stages[].requirements` erfuellt, ab der Ruine aus `tower_parts.json` und den Reparaturstellen (`tuning.repair.spots`); Annahmen bei `NowPlan` in `sim.py`. Vergleichskurs fuer «guenstig»: 1 SE = 2.19 CR (Katalog `scrap_bundle`).

| Stufe | alt SE | alt CR | heute SE | heute CR | Inhalt heute |
|---|---|---|---|---|---|
| 1 | 39 | 0 | 39 | 0 | Stelle stair_2, Stelle stair_3, Stelle brace_1, Stelle floor_1, Stelle floor_2, Stelle floor_3, Stelle radio_station |
| 2 | 84 | 8 | 41 | 8 | Stelle roof, Stelle wall_3, 11x window_boards_large statt window_cross (broken), Stelle wall_1, Stelle wall_2, bed_cot |
| 3 | 58 | 274 | 18 | 4 | 6x window_cross statt window_cross (boarded), window_cross statt window_boards_large (ok), map_table, firefinder_stand |
| 4 | 167 | 314 | 74 | 0 | 8x floor_planks, 4x Gelaender railing_wood flicken, 12x railing_wood, 3x vase_flowers, 3x plant_pot, 3x chair_wood |
| 5 | 78 | 1856 | 46 | 90 | 6x window_cross statt window_boards_large (ok), stove_wood, 3x crate_storage, 3x bread_board, 3x fruit_bowl, 3x stool |
| Summe | 426 | 2451 | 218 | 102 | |

Tag, an dem die Stufe fertig ist (Median, Anteil der Runs), alt / heute (`--stages=now`). Mit dem heutigen Weg wirken Seilzug (Sammeln ab Stufe 4) und Kameras (ab Stufe 5) nicht, weil sie nicht dazugehoeren.

| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 |
|---|---|---|---|---|---|
| solo_careful | 1.0 (100%) / 1.0 (100%) | 2.0 (100%) / 2.0 (100%) | 15.0 (100%) / 5.0 (100%) | 22.0 (100%) / 6.0 (100%) | - (0%) / 8.0 (100%) |
| solo_greedy | 1.0 (100%) / 1.0 (100%) | 2.0 (100%) / 2.0 (100%) | 17.0 (100%) / 3.0 (100%) | 25.0 (100%) / 4.0 (100%) | - (0%) / 5.0 (100%) |
| solo_idle | 1.0 (100%) / 1.0 (100%) | 2.0 (100%) / 2.0 (100%) | 16.0 (100%) / 3.0 (100%) | 25.0 (100%) / 4.0 (100%) | - (0%) / 8.0 (100%) |
| coop_2 | 1.0 (100%) / 1.0 (100%) | 2.0 (100%) / 2.0 (100%) | 12.0 (100%) / 3.0 (100%) | 17.0 (100%) / 4.0 (100%) | 39.0 (8%) / 5.0 (100%) |
| coop_4 | 1.0 (100%) / 1.0 (100%) | 2.0 (100%) / 2.0 (100%) | 9.0 (100%) / 3.0 (100%) | 14.0 (100%) / 4.0 (100%) | 32.0 (98%) / 5.0 (100%) |

Hinweise: Der heutige Weg baut kaputte Fenster aus (Rueckgabe nach `build.deconstruct_refund`, kaputt nur der Rest nach Reparaturkosten, hier je 1 Glas) und vernagelt sie; dieses Glas wird in den spaeteren Stufen verbaut. Die Pickup-Reparatur hat in der Sim ab Stufe 2 Vorrang vor dem naechsten Ausbau, darum kommt Stufe 3 spaeter, als ihre Kosten vermuten lassen.
