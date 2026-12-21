# 02 · Tagesablauf & Phasen

Alle Werte: `data/tuning.json → time, patrol, deliveries`, Licht je Uhrzeit: `data/daylight.json`. Zeit läuft wach mit **1 gmin = 1 s** Echtzeit.

**Stand der Umsetzung (21.12.2026):** `TimeService` zählt Tag und Uhrzeit (Start Tag 1, 06:00; der Host zählt, Clients bekommen jede Sekunde den Stand), kennt die fünf Phasen und wechselt den Tag um 06:00. `DayLight` führt Sonne, Himmel und Dunst nach (Sonnenbahn 06:00 bis 21:00, danach Mond). Schlafen, Brandrate, Abdeckung der Patrouille und Wachstum nachts sind umgesetzt. Noch nicht umgesetzt: Übergabe-Ritual, Morgenmeldung, Lieferungen, Wetter und Gefahrenstufe (fest 3, `fire.risk_default`), Lobby-Raum und die Inszenierung der Übergänge.

## Phasen

| Phase | Uhrzeit | Echtzeit | Patrouille (Abdeckung) | Feuer-Grundrate / Spielstunde | Spielerfokus |
|---|---|---|---|---|---|
| Morgen | 06–10 | 4 min | 100 % | 0.04 | Sammeln, Lieferung holen, Morgenmeldung 08:00 |
| Mittag | 10–14 | 4 min | 100 % bis 12:00, dann linear → 0 % um 14:00 | 0.10 | Sammeln, Rückweg planen; ab 12 Uhr wird es knapp |
| Nachmittag | 14–18 | 4 min | 0 % | **0.17** (Spitze) | Im Turm: bauen, streichen, scannen |
| Abend | 18–21 | 3 min | 0 % | 0.08 | Bauen, kochen, Abendrunde mit Fernglas |
| Nacht | 21–06 | 9 min wach / 1,5 min schlafend | 0 % | 0.025 | Schlafen (Zeitraffer ×6) oder Nachtwache |

Effektive Brandrate: `λ = base_rate[phase] × risk_mult[risk−1] × (1 + 0.35 × (n−1))`, Spawn-Abstand ≥ 60 s, max. 3 gleichzeitig.

### Abdeckung der Patrouille (Formel)

```
coverage(h) = 1                                  für full_from ≤ h < full_to + bonus
            = 1 − (h − (full_to+bonus)) / 2       für full_to+bonus ≤ h < fade_to+bonus
            = 0                                  sonst
bonus = bonus_hours_per_rank[rang] + (0.5 wenn Turmstufe ≥ 4)
```
Ein Brand unter Abdeckung wird mit der Rate `coverage / detect_delay_s` (90 s) pro Sekunde von der Patrouille gefunden. **Patrouillenfunde geben weder Belohnung noch Strafe.** Im Funk heisst es dann: „Patrouille meldet Rauch in Sektor SO, Trupp ist unterwegs.“ Das ist Atmosphäre und erinnert daran, dass der Nachmittag euch gehört.

Stand: Die Abdeckung rechnet `FireRules.PatrolCoverage`, der Bonus (Rang, Turmstufe) ist noch nicht angeschlossen (immer 0). Die Patrouille findet nur Brände, die noch kein Spieler markiert hat, und nie den Tutorial-Brand. Statt des Funkspruchs erscheint eine HUD-Meldung mit dem Sektor.

### Übergabe-Ritual (14:00)
Stand: noch nicht umgesetzt.

Um 13:30 meldet sich die Zentrale per Funk: „Patrouille dreht in 30 Minuten ab.“ Um 14:00 heisst es „Der Wald gehört euch“, die Alarmglocke läutet automatisch (falls gebaut, Radius 600 m) und ein HUD-Stempel „DIENST“ erscheint. Wer weiter als 600 m vom Turm entfernt ist, bekommt einen sanften Hinweis (Kompass-Pfeil zum Turm). Funk hört man nur in Turmnähe (30 m um die Funkstation) oder mit Handfunkgerät.

## Nacht & Schlaf

- Schlafen ist ab 20:00 in einem Bett möglich (Feldbett ab Start platzierbar; sicher geschützt erst ab Turmstufe 2).
- **Coop:** Der Zeitraffer läuft nur, wenn **alle** Spieler schlafen. Wachende Spieler sehen dann eine Anzeige „2/3 schlafen“.
- Brände wachsen nachts mit `night_growth_mult = 0.5`. Glut ist nachts ab Stufe 1 weit sichtbar (×1.6), Rauch nur schwach (×0.3).
- Entsteht ein Brand im Schlaf, wacht der Spieler mit 35 % Chance auf („Rauchgeruch“, Bildschirm hellt sich auf, Herzschlag-Sound). Mit Funkwecker sind es 100 %.
- Aufwachen 06:00 (bzw. beim Ereignis). Gemütlichkeit ≥ 40: +20 % Ausdauer-Regeneration am nächsten Morgen (rein Komfort).

**Stand (`SleepService`, `Bed`):** Hinlegen mit E am Bett von 20:00 bis 06:00 (`time.sleep_allowed_from_hour`, `time.sleep_wake_hour`), vorher lehnt der Host ab. Zeitraffer ×6 (`time.sleep_time_scale`) nur, wenn alle schlafen; um 06:00 stehen alle auf und der neue Tag beginnt. E am Bett = aufstehen. Wer schläft, kann sich nicht bewegen, der Bildschirm dunkelt ab. Die Anzeige «1/2 schlafen» sehen alle, sobald jemand schläft. Vorläufig steht **ein** Feldbett fest im Freien beim Turm (`tuning.json → sleep`), ohne Belegung, für alle Spieler. Noch nicht umgesetzt: Betten platzieren, Schutz ab Turmstufe 2, Aufwachen bei einem Brand, Funkwecker, Gemütlichkeits-Bonus, stärkere Sicht der Glut nachts.

## Morgenmeldung (08:00)

Stand: noch nicht umgesetzt.

Am Funkgerät (in Reichweite der Funkstation oder per Handfunk) wird die Taste „Melden“ gehalten. Die Zentrale antwortet mit:
1. Wetter + Waldbrandgefahr heute (mit Wetterstation zusätzlich Prognose für 2 Tage).
2. Aufträge (neue oder fortlaufende, `progression.quests`).
3. Ob heute oder morgen eine Lieferung kommt, plus Bestätigung der Bestellungen.
Belohnung: +1 Vertrauen (`economy.checkin_trust`). Wer verpasst, verliert nichts ausser dem Bonus.

## Lieferungen (Helikopter)

Stand: noch nicht umgesetzt.

| Parameter | Wert |
|---|---|
| Intervall | alle 2 Tage (Tag 1, 3, 5, …) um 10:00 |
| Inhalt Basis | 3 Rationen pro Spieler (+1 ab Rang 2, +2 ab Rang 3), 4 Farbe, 4 Kleinteile |
| Bestellungen | alles, was bis zur Morgenmeldung des Liefertags im Funkkatalog bestellt wurde |
| Extra-Abwurf | per Funk jederzeit tagsüber für 40 CR, kommt nach 30 gmin |
| Abwurfort | Bis der Landeplatz geräumt ist (Auftrag `q_clear_landing_zone`), werfen sie auf die Grosse Wiese, 420 m südlich. Danach am Landeplatz, 70 m vom Turm. |

**Ablauf:** Rotorgeräusch ab 09:57 hörbar → Helikopter-Anflug aus Süden → Schwebeflug 20 s → Netz mit 1–4 Kisten wird abgesetzt → Abflug. Kisten sind physische Objekte (Tragen 2 Hände, langsamer; im Coop zu zweit schneller). Aufhebeln mit Hammer → Inhalt fällt als Stapel heraus.

## Pflicht-Entscheidungen pro Tag

1. **Wie lange sammle ich?** Jede Minute nach 12:00 bringt Material, aber auch Risiko.
2. **Was bestelle ich?** Rationen, Glas, Farbe oder sparen für Werkzeug.
3. **Wer wacht?** (Coop) Einer im Turm ab 14:00, die anderen bis spätestens 18:00 draussen.
4. **Schlafen oder Nachtwache?** Wer schläft, spart Echtzeit, riskiert aber selten einen Nachtbrand.

## Übergänge

| Von → Nach | Auslöser | Inszenierung |
|---|---|---|
| Lobby → Saison | alle „Bereit“ | Kamerafahrt aus dem Lobby-Raum (Ranger-Blockhütte) durch die Tür und über die Serpentine hinauf. Die Spieler stehen am Rand der Lichtung, der Turm ragt über die Tannen (Tag 1). Beim Fortsetzen stehen sie im Turm. |
| Tag → Nacht | 21:00 | Grillen-Ambience, Laternen wichtig, Sterne. Stand: Sterne, Petrollampe in der Kabine (blendet ab 19:18 ein) und Glühwürmchen sind da, Ton fehlt. |
| Nacht → Tag | Schlaf/06:00 | Kurze Zeitraffer-Blende (Sonnenaufgang), Logbuch-Seite „Tag N“ blättert um (Tagesbilanz: Meldungen, Material, Vertrauen). Stand: nur schwarzer Schleier beim Schlafen, keine Tagesbilanz. |
| Ende 1 | Bedingung erfüllt | Funkspruch am Morgen, Liefertermin wird zum Ablöse-Termin |
