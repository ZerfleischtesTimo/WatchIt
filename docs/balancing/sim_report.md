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

## Ergebnisse (Median, Anteil der Runs, die das Ziel erreichen)

| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Stufe 5 | Rang 1 | Rang 2 | Rang 3 | Ende 1 Tag | Ende 1 Echtzeit h | Waldbraende/Saison | gemeldet | Patrouille | Ohnmachten |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| solo_careful | 3.0 (100%) | 9.0 (100%) | 11.0 (100%) | 17.0 (100%) | - (0%) | 9.0 (100%) | 18.0 (100%) | 33.0 (72%) | 33.0 (72%) | 9.2 | 4.1 | 40.8 | 25.1 | 0.0 |
| solo_greedy | 2.0 (100%) | 6.0 (100%) | 10.0 (100%) | 18.0 (100%) | - (0%) | 6.0 (100%) | 20.0 (99%) | 34.0 (46%) | 34.0 (46%) | 9.4 | 4.9 | 39.8 | 25.0 | 0.0 |
| solo_idle | 3.0 (100%) | 9.0 (100%) | 11.0 (100%) | 19.0 (100%) | - (0%) | 9.0 (100%) | 21.0 (97%) | 37.0 (33%) | 37.0 (33%) | 10.3 | 6.2 | 39.2 | 25.3 | 0.0 |
| coop_2 | 2.0 (100%) | 4.0 (100%) | 7.0 (100%) | 13.0 (100%) | 38.0 (36%) | 5.0 (100%) | 14.0 (100%) | 30.0 (94%) | 30.0 (94%) | 8.4 | 3.3 | 58.6 | 33.2 | 0.0 |
| coop_4 | 1.0 (100%) | 2.0 (100%) | 6.0 (100%) | 10.0 (100%) | 30.0 (100%) | 4.0 (100%) | 13.0 (100%) | 32.0 (94%) | 32.0 (94%) | 8.8 | 2.4 | 99.7 | 40.8 | 0.0 |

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
