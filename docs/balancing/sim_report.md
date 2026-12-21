# Balancing-Report (automatisch erzeugt)

Quelle: `tools/balancing/sim.py`, 300 Runs pro Strategie, 40 Spieltage, Seed 1.

## Kosten pro Turmstufe (Referenz-Bauweg)

| Stufe | Sammel-Einheiten (SE) | Gutschriften (CR) |
|---|---|---|
| 1 | 180 | 0 |
| 2 | 442 | 8 |
| 3 | 161 | 224 |
| 4 | 402 | 314 |
| 5 | 170 | 1856 |

Pickup-Reparatur (Referenz): 85 SE + 148 CR, Sammel-Multiplikator x1.27, Benzin 3.2 CR/Tag.


## Ergebnisse (Median, Anteil der Runs, die das Ziel erreichen)

| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 | Rang 1 | Rang 2 | Rang 3 | Ende 1 Tag | Ende 1 Echtzeit h | Pickup Tag | Waldbraende/Saison | gemeldet | Patrouille | Ohnmachten |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| solo_careful | 3.0 (100%) | 9.0 (100%) | 16.0 (100%) | 23.0 (100%) | - (0%) | 9.0 (100%) | 21.0 (99%) | 34.0 (65%) | 34.0 (65%) | 9.5 | 10 | 4.3 | 41.3 | 24.7 | 0.0 |
| solo_greedy | 2.0 (100%) | 6.0 (100%) | 17.0 (100%) | 25.0 (100%) | - (0%) | 6.0 (100%) | 23.0 (97%) | 36.0 (43%) | 36.0 (43%) | 9.9 | 8 | 5.0 | 40.1 | 24.6 | 0.0 |
| solo_idle | 3.0 (100%) | 9.0 (100%) | 17.0 (100%) | 25.0 (99%) | - (0%) | 9.0 (100%) | 25.0 (95%) | 37.0 (19%) | 37.0 (19%) | 10.3 | 10 | 6.4 | 38.9 | 24.6 | 0.0 |
| coop_2 | 2.0 (100%) | 4.0 (100%) | 12.0 (100%) | 17.0 (100%) | 38.5 (3%) | 5.0 (100%) | 17.0 (100%) | 31.0 (90%) | 31.0 (90%) | 8.7 | 9 | 3.4 | 57.2 | 33.4 | 0.0 |
| coop_4 | 1.0 (100%) | 2.0 (100%) | 8.0 (100%) | 13.0 (100%) | 32.0 (98%) | 4.0 (100%) | 14.0 (100%) | 32.0 (92%) | 32.0 (92%) | 8.9 | 8 | 2.7 | 97.5 | 43.2 | 0.0 |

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
