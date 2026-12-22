# Balancing-Report (automatisch erzeugt)

Quelle: `tools/balancing/sim.py`, 300 Runs pro Strategie, 40 Spieltage, Seed 1.

## Kosten pro Turmstufe (Referenz-Bauweg)

| Stufe | Sammel-Einheiten (SE) | Gutschriften (CR) |
|---|---|---|
| 1 | 92 | 0 |
| 2 | 229 | 8 |
| 3 | 141 | 274 |
| 4 | 346 | 314 |
| 5 | 170 | 1856 |

Pickup-Reparatur (Referenz): 85 SE + 148 CR, Sammel-Multiplikator x1.27, Benzin 3.2 CR/Tag.


## Ergebnisse (Median, Anteil der Runs, die das Ziel erreichen)

| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 | Rang 1 | Rang 2 | Rang 3 | Ende 1 Tag | Ende 1 Echtzeit h | Pickup Tag | Waldbraende/Saison | gemeldet | Patrouille | Ohnmachten |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| solo_careful | 2.0 (100%) | 5.0 (100%) | 19.0 (100%) | 26.0 (100%) | - (0%) | 2.0 (100%) | 14.0 (100%) | 35.0 (68%) | 35.0 (68%) | 9.7 | 7 | 4.0 | 43.0 | 22.9 | 0.0 |
| solo_greedy | 2.0 (100%) | 4.0 (100%) | 20.0 (100%) | 27.0 (100%) | - (0%) | 2.0 (100%) | 15.0 (100%) | 35.0 (37%) | 35.0 (37%) | 10.0 | 6 | 4.9 | 41.0 | 23.7 | 0.0 |
| solo_idle | 2.0 (100%) | 5.0 (100%) | 20.0 (100%) | 27.0 (100%) | - (0%) | 2.0 (100%) | 16.0 (100%) | 36.0 (30%) | 36.0 (30%) | 10.3 | 8 | 5.8 | 40.4 | 23.2 | 0.0 |
| coop_2 | 1.0 (100%) | 2.0 (100%) | 14.0 (100%) | 19.0 (100%) | 37.5 (2%) | 2.0 (100%) | 12.0 (100%) | 32.0 (87%) | 32.0 (87%) | 8.8 | 4 | 3.5 | 57.6 | 34.1 | 0.0 |
| coop_4 | 1.0 (100%) | 2.0 (100%) | 10.0 (100%) | 14.0 (100%) | 34.0 (96%) | 2.0 (100%) | 10.0 (100%) | 32.0 (92%) | 32.0 (92%) | 8.9 | 3 | 2.7 | 94.6 | 45.3 | 0.0 |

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
