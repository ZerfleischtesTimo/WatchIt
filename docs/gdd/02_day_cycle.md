# 02 · Tagesablauf & Phasen

Alle Werte: `data/tuning.json → time, patrol, deliveries`, Licht je Uhrzeit: `data/daylight.json`. Zeit läuft wach mit **1 gmin = 1 s** Echtzeit.

**Stand der Umsetzung (21.12.2026):** `TimeService` zählt Tag und Uhrzeit (Start Tag 1, 06:00; der Host zählt, Clients bekommen jede Sekunde den Stand), kennt die fünf Phasen und wechselt den Tag um 06:00. `DayLight` führt Sonne, Himmel und Dunst nach (Sonnenbahn 06:00 bis 21:00, danach Mond). Schlafen, Brandrate, Abdeckung der Patrouille und Wachstum nachts sind umgesetzt. Dazu seit 21.12.2026: Gefahrenstufe des Tages (`FireRules.Danger.cs`, Kap. 03), Tagesrahmen mit Ansagen, Morgenmeldung, Tagesdienst und Tagesbilanz (`Core/DutyService.cs`), Bestellen mit Lieferung beim Tageswechsel (`Items/OrderService.cs`), Aufträge (`Core/QuestService.cs`, Kap. 04), Hunger (`Player/SurvivalService.cs`, Kap. 04). Noch nicht umgesetzt: Funk und Glocke beim Übergabe-Ritual, Helikopter und Basislieferung, Wetter als sichtbares System (es wirkt nur über die Gefahrenstufe), Lobby-Raum und die Inszenierung der Übergänge. Stand je Abschnitt unten.

## Erster Tag (Stand 22.12.2026)

Ein neues Spiel beginnt mit dem Einstieg (`Core/IntroService.cs`, Werte `tuning.intro`): knapp 3 s schwarz mit der Zeile «Kettle Ridge, erster Tag der Saison.», Aufblende am Landeplatz mit Blick zum Turm, dann drei Sätze der Zentrale als Funk-Einblendung. Esc oder Leertaste überspringen. Danach führen elf Aufträge durch den ersten Tag (Kap. 04): Turm, Holz, Bretter, Treppe, Kiste, Kabine, erster Rauch (der Tutorial-Brand um 15:00), Schlafen ab 20:00, Morgenmeldung am zweiten Tag. Die Morgenmeldung steht bewusst hinter dem Schlafen: Ihr Fenster (08:00 bis 10:00) ist vier Minuten nach Spielbeginn vorbei. Nach dem Laden gibt es keinen Einstieg. Die Ansagen zur Uhrzeit (13:30, 14:00, 20:00) und «Irgendwo steigt Rauch auf» laufen über dieselbe Funk-Tafel.

## Phasen

| Phase | Uhrzeit | Echtzeit | Patrouille (Abdeckung) | Feuer-Grundrate / Spielstunde | Spielerfokus |
|---|---|---|---|---|---|
| Morgen | 06–10 | 4 min | 100 % | 0.04 | Sammeln, Lieferung holen, Morgenmeldung 08:00 |
| Mittag | 10–14 | 4 min | 100 % bis 12:00, dann linear → 0 % um 14:00 | 0.10 | Sammeln, Rückweg planen; ab 12 Uhr wird es knapp |
| Nachmittag | 14–18 | 4 min | 0 % | **0.17** (Spitze) | Im Turm: bauen, streichen, scannen |
| Abend | 18–21 | 3 min | 0 % | 0.08 | Bauen, kochen, Abendrunde mit Fernglas |
| Nacht | 21–06 | 9 min wach / 1,5 min schlafend | 0 % | 0.025 | Schlafen (Zeitraffer ×6) oder Nachtwache |

Effektive Brandrate: `λ = base_rate[phase] × risk_mult[risk−1] × (1 + 0.35 × (n−1))`, Spawn-Abstand ≥ 60 gmin (`fire.min_spawn_gap_s`), höchstens 3 offene Brände gleichzeitig (`fire.max_concurrent`; gemeldete, noch nicht erloschene zählen nicht mit). `risk` ist die Gefahrenstufe des Tages.

### Gefahrenstufe des Tages

Stand: umgesetzt (`FireRules.DangerOf`, `FireSystem.Danger.cs`). Beim Tageswechsel legt der Host die Stufe 1–5 fest: Grundwert des Tagesbands (`world.json → weather.risk_by_day_band`: Tag 1–5 = 1, 6–12 = 2, 13–22 = 3, 23–32 = 4, ab 33 = 3) plus Zuschlag des Tageswetters (`risk_mod`: klar 0, Dunst +1, Regen −2, Nebel −1, Gewitter +1), geklemmt auf 1–5. Die Uhrzeile im HUD zeigt «Gefahr: mässig», beim Tageswechsel kommt eine Ansage. Regel, Startwert und offene Punkte: Kap. 03.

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
Stand: teilweise. `DutyService.Announcements` zeigt drei HUD-Ansagen, jeder Peer rechnet sie aus der eigenen Uhr: 13:30 (`time.handover_warning_hour`, «Patrouille dreht in 30 Minuten ab»), 14:00 (`patrol.fade_to_hour`, «Der Wald gehört euch») und 20:00 (`time.sleep_allowed_from_hour`, Schlafen möglich). Dazu «Irgendwo steigt Rauch auf» bei jedem neuen Brand (ohne Richtung, nicht für geladene Brände und Nachzügler). Noch nicht umgesetzt: Funkspruch mit Reichweite, Alarmglocke, Stempel «DIENST», Kompass-Pfeil zum Turm.

Um 13:30 meldet sich die Zentrale per Funk: „Patrouille dreht in 30 Minuten ab.“ Um 14:00 heisst es „Der Wald gehört euch“, die Alarmglocke läutet automatisch (falls gebaut, Radius 600 m) und ein HUD-Stempel „DIENST“ erscheint. Wer weiter als 600 m vom Turm entfernt ist, bekommt einen sanften Hinweis (Kompass-Pfeil zum Turm). Funk hört man nur in Turmnähe (30 m um die Funkstation) oder mit Handfunkgerät.

## Nacht & Schlaf

- Schlafen ist ab 20:00 in einem Bett möglich (Feldbett ab Start platzierbar; sicher geschützt erst ab Turmstufe 2).
- **Coop:** Der Zeitraffer läuft nur, wenn **alle** Spieler schlafen. Wachende Spieler sehen dann eine Anzeige „2/3 schlafen“.
- Brände wachsen nachts mit `night_growth_mult = 0.5`. Glut ist nachts ab Stufe 1 weit sichtbar (×1.6), Rauch nur schwach (×0.3).
- Entsteht ein Brand im Schlaf, wacht der Spieler mit 35 % Chance auf („Rauchgeruch“, Bildschirm hellt sich auf, Herzschlag-Sound). Mit Funkwecker sind es 100 %.
- Aufwachen 06:00 (bzw. beim Ereignis). Gemütlichkeit ≥ 40: +20 % Ausdauer-Regeneration am nächsten Morgen (rein Komfort).

**Stand (`SleepService`, `Bed`):** Hinlegen mit E am Bett von 20:00 bis 06:00 (`time.sleep_allowed_from_hour`, `time.sleep_wake_hour`), vorher lehnt der Host ab. Zeitraffer ×6 (`time.sleep_time_scale`) nur, wenn alle schlafen; um 06:00 stehen alle auf und der neue Tag beginnt. E am Bett = aufstehen. Wer schläft, kann sich nicht bewegen, der Bildschirm dunkelt ab. Die Anzeige «1/2 schlafen» sehen alle, sobald jemand schläft. Vorläufig steht **ein** Feldbett fest im Freien beim Turm (`tuning.json → sleep`), ohne Belegung, für alle Spieler. Im Schlaf sinkt die Sättigung mit 1.5 statt 4 pro Spielstunde und nicht unter 10 (`survival.sleep_satiety_floor`); wer schon tiefer liegt, bleibt, wo er ist. Beim Aufwachen schreibt der Host den Tagesdienst gut, liefert Bestellungen aus, bestimmt die Gefahrenstufe und speichert. Noch nicht umgesetzt: Betten platzieren, Schutz ab Turmstufe 2, Aufwachen bei einem Brand, Funkwecker, Gemütlichkeits-Bonus, stärkere Sicht der Glut nachts.

## Morgenmeldung (08:00)

**Stand (`DutyService.RequestCheckin`):** Am Feldfunkgerät beim Turm von 08:00 bis 10:00 (`time.radio_checkin_hour`, `time.radio_checkin_window_h`), E halten 3 s (`report.checkin_time_s`). Einmal pro Tag für die ganze Gruppe, +1 Vertrauen (`economy.checkin_trust`). Ist ein Rauch markiert, hat das Melden des Brands am Funkgerät Vorrang. Der Host prüft Distanz, Fenster und «heute schon gemacht». Die Antwort der Zentrale (Wetter, Aufträge, Lieferung) gibt es noch nicht; die Gefahrenstufe steht stattdessen in der Uhrzeile, der aktive Auftrag in der Zeile darunter. Auftrag `checkin` in `data/quests.json` führt einmal hin.

> **Offen (User):** Die Balancing-Sim schreibt die Morgenmeldung jeden Tag automatisch gut (40 V pro Saison, Rang 1 liegt seit dem 22.12. bei 10 V). Im Spiel muss man im Fenster 08–10 Uhr am Funkgerät stehen. Entweder rechnet die Sim mit einer Quote verpasster Meldungen, oder das Fenster im Spiel wird grosszügiger. Siehe `docs/balancing/sim_vs_spiel.md`.

Zielbild:

Am Funkgerät (in Reichweite der Funkstation oder per Handfunk) wird die Taste „Melden“ gehalten. Die Zentrale antwortet mit:
1. Wetter + Waldbrandgefahr heute (mit Wetterstation zusätzlich Prognose für 2 Tage).
2. Aufträge (neue oder fortlaufende, `progression.quests`).
3. Ob heute oder morgen eine Lieferung kommt, plus Bestätigung der Bestellungen.
Belohnung: +1 Vertrauen (`economy.checkin_trust`). Wer verpasst, verliert nichts ausser dem Bonus.

## Lieferungen (Helikopter)

**Stand (`OrderService`, `NoticeBoard`, `DropCrate`, Werte `tuning.json → orders`):** Bestellt wird am Anschlagbrett beim Turm (E öffnet die Liste, Zifferntasten oder Mausrad wählen). Der Host prüft Reichweite, Rang, Gutschriften und die Warteliste (höchstens 6 offene Bestellungen der Gruppe, `orders.max_pending`) und zieht den Preis sofort ab. Beim **nächsten Tageswechsel (06:00)** liegt alles in einer Abwurfkiste an fester Stelle beim Turm (`orders.drop_position_xz`). Öffnen: E halten, 2 s. Material geht in den Rucksack des Öffnenden, der Rest ins Lager; Werkzeuge gehen an den Besteller, wenn er da ist, sonst an den, der öffnet. Katalog, Warteliste und Kiste: Kap. 04. Warteliste und ungeöffnete Kiste stehen im Spielstand und gehen an Nachzügler.

Nicht umgesetzt: Intervall von 2 Tagen und Uhrzeit 10:00 (`time.delivery_interval_days`, `time.delivery_hour` liest nur die Sim), Basisinhalt (Rationen, Farbe, Kleinteile), Extra-Abwurf, Helikopter, Abwurf auf Wiese oder Landeplatz, Kisten als tragbare Objekte, Aufhebeln mit dem Hammer.

> **Offen (User):** (1) Lieferung jeden Morgen beim Tageswechsel (Code) oder alle 2 Tage um 10:00 (GDD, Sim)? (2) Die Basislieferung mit 3 Rationen pro Spieler fehlt im Spiel, die Sim rechnet fest mit ihr (dazu 4 Rationen pro Spieler als Startvorrat). Ohne sie ist Nahrung im Spiel deutlich knapper als geplant. (3) Abwurfkiste direkt am Turm (Code) oder 420 m entfernt auf der Wiese, bis der Landeplatz geräumt ist (GDD)?

Zielbild:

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
| Nacht → Tag | Schlaf/06:00 | Kurze Zeitraffer-Blende (Sonnenaufgang), Logbuch-Seite „Tag N“ blättert um (Tagesbilanz: Meldungen, Material, Vertrauen). Stand: schwarzer Schleier beim Schlafen; beim Aufwachen zeigt das HUD eine Tafel mit der Tagesbilanz (Gesammeltes, Meldungen, Waldbrände, Vertrauen und Gutschriften des Tages, `DutyService`). Blende und Logbuch-Seite fehlen. |
| Ende 1 | Bedingung erfüllt | Funkspruch am Morgen, Liefertermin wird zum Ablöse-Termin |
