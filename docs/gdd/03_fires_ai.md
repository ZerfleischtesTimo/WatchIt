# 03 · Brände, Entdeckung & KI

Werte: `data/fires.json`, `data/tuning.json → fire, detection, report`, `data/world.json → sectors, ring_fire_weight`.

**Stand der Umsetzung (21.12.2026, `Fires/FireSystem.cs`, Formeln in `Fires/FireRules.cs`):** Entstehen, Wachsen über vier Stufen, Patrouillenfund, Waldbrand, Markieren und Melden laufen in einer ersten Fassung, solo und im Netz. Die Gefahrenstufe des Tages bestimmt die Brandrate (`Fires/FireRules.Danger.cs`, `Fires/FireSystem.Danger.cs`). **In Arbeit:** Fernglas (Zoom, Markieren nur oder weiter mit Fernglas, Testschritt `binoculars`). Noch nicht umgesetzt: Entdeckungs-Formel und Aufmerksamkeits-Hilfe, Feuerpeiler, Meldung mit Sektor und Peilung, Fehlmeldungen, Fehl-Rauch, Wetter als sichtbares System, alle NPC/KI-Akteure. Abweichungen stehen bei den Abschnitten.

## Brand-Spawn (nur Host)

```
pro Tick (1 s):  p = λ / 3600,  λ = base_rate[phase] × risk_mult[risk−1] × (1 + 0.35(n−1))
Ring  ~ ring_fire_weight {near .25, mid .45, far .30}
Sektor ~ sectors[].fire_weight  (× biome-Bonus: campground abends ×1.5, storm: lightning ×4)
Position = zufälliger Brandherd-Kandidat (vorgebakte Punkte pro Sektor×Ring, Seed) mit Mindestabstand 150 m zu aktivem Brand
Bedingungen: Tag ≥ no_fire_before_day, offene Brände < max_concurrent, seit letztem Spawn ≥ min_spawn_gap_s
```
`risk` = Gefahrenstufe des Tages (nächster Abschnitt).
**Tutorial-Brand:** Tag 1, 15:00, Ring Nah, Sektor mit freier Sicht vom Turm. Er wächst nicht über Stufe 1, bis die erste Meldung gemacht ist.

**Stand:** Rate, Ring- und Sektor-Gewichte, die drei Bedingungen und der Mindestabstand von 150 m (`fire.min_distance_m`) gelten wie oben. Abweichend: Die Position ist eine zufällige Peilung im Sektor und eine zufällige Distanz im Ring, mindestens 200 m vom Turm (`fire.min_tower_distance_m`), die Höhe kommt aus dem Gelände. Vorgebakte Brandherd-Kandidaten und ein Seed fehlen (Zufall je Sitzung neu), ebenso die Biome-Boni (Zeltplatz abends, Blitze bei Gewitter). Die Obergrenze `fire.max_concurrent` zählt nur **offene** Brände: Ein gemeldeter Brand, der noch 60 gmin bis zum Erlöschen steht, blockiert keinen neuen (`FireRules.SpawnChancePerHour`). Für den Mindestabstand von 150 m zählt er weiter mit; fällt ein gewürfelter Ort in diesen Abstand, entfällt der Brand ohne zweiten Versuch. Der Tutorial-Brand entsteht in zufälliger Richtung im Nah-Ring, ohne Prüfung der Sicht. Dev-Start: `--fire-at=peilung,distanz`.

## Gefahrenstufe des Tages

**Stand: umgesetzt.** Regeln in `FireRules.Danger.cs` (`DangerTable`, `BandBase`, `WeatherOf`, `DangerOf`, `SpawnChancePerHour`, `ExpectedFiresPerDay`), Ablauf in `FireSystem.Danger.cs`.

```
Stufe(Tag) = clamp(Band-Grundwert(Tag) + risk_mod[Wetter(Tag)], 1, 5)
Wetter(1)  = erster Eintrag von weather.types (clear)
Wetter(d)  = ein Schritt der Markov-Kette weather.transition, gewürfelt mit DayRoll(fire.danger_seed, d)
λ          = base_rate[phase] × risk_mult[Stufe−1] × Coop      risk_mult = [0.6, 0.8, 1.0, 1.35, 1.8]
```

| Tage | Grundwert | | Wetter | Zuschlag |
|---|---|---|---|---|
| 1–5 | 1 | | klar | 0 |
| 6–12 | 2 | | Dunst | +1 |
| 13–22 | 3 | | Regen | −2 |
| 23–32 | 4 | | Nebel | −1 |
| ab 33 | 3 | | Gewitter | +1 |

- Der Host bestimmt die Stufe beim Tageswechsel und schickt sie allen und Nachzüglern (`DangerState`). Sie steht nicht im Spielstand: Tag und `fire.danger_seed` (1907) legen sie fest.
- HUD: Anhang an die Uhrzeile («Tag 3 · 14:20 · Nachmittag · Gefahr: mässig», Texte `DANGER_1` bis `DANGER_5`), Ansage beim Tageswechsel (nicht am ersten Tag einer Sitzung und nicht nach dem Laden).
- `fire.risk_default` (3) gilt nur noch, wenn kein Band zum Tag passt.
- Test: Feld `danger=` in NETSTATE, Schritt `danger`, Selbsttest-Abschnitt «Gefahrenstufe» (Raten je Stufe). Dev-Schalter `--danger=<1-5>` setzt die Stufe für alle Tage fest.
- Das Wetter selbst ist im Spiel nicht sichtbar und wirkt sonst auf nichts (kein Regen, keine Sicht, kein Gewitter-Zuschlag nachts).

> **Offen (User):** (1) `fire.danger_seed` ist ein fester Wert in `tuning.json`: Jede Saison hat dieselbe Wetterfolge und dieselben Gefahrenstufen. Soll der Startwert je Spielstand gewürfelt und gespeichert werden (GDD Kap. 12 sieht `world.seed` und `weather_plan` vor)? (2) Die Sim erhöht die Brandrate in Gewitternächten um 50 % (21–03 Uhr) und kennt den Patrouillen-Bonus nach Rang und Turmstufe; das Spiel hat beides nicht. Was gilt? Siehe `docs/balancing/sim_vs_spiel.md`. (3) Soll das Wetter des Tages dem Spieler gezeigt werden, bevor es Wetter-Effekte gibt (heute sieht er nur die Stufe)?

## Brandstufen

| Stufe | Name | Dauer (gmin) | Rauchhöhe | Sicht Nah / Mittel / Fern | Meldewert |
|---|---|---|---|---|---|
| 0 | Glimmen | 90 | 15 m | 0.55 / 0.20 / 0.0 | 100 % |
| 1 | Rauchsäule | 120 | 45 m | 1.0 / 0.55 / 0.25 | 80 % |
| 2 | Brand | 120 | 90 m | 1.0 / 0.9 / 0.5 | 50 % |
| 3 | Grossbrand | 90 | 160 m | 1.0 / 1.0 / 0.9 | 25 % |
| → | **Waldbrand** | nach 420 gmin gesamt | – | – | Strafe (Kap. 01/04) |

Nachts (21–06) wachsen Brände halb so schnell.

Stand: Ein Waldbrand kostet 12 Vertrauen, jeder weitere am selben Tag 4 (`penalties.wildfire`); der Brand verschwindet danach. Die übrigen Folgen (verkohlte Bauteile, Lagerverlust, Zone) sind noch nicht umgesetzt.

**Rauch-Umsetzung** (`scenes/fx/Smoke_Stage0..3_*.tscn`, Shader `assets/shaders/smoke_plume.gdshader`): Eine Säule aus weichen Billboard-Ballen läuft wie ein **Förderband** ab. Jeder Ballen steigt in einer Schleife auf, wächst, driftet mit dem Wind ab und franst oben aus. Das braucht keine Partikel-Simulation: Die Säule ist ab dem ersten Frame vollständig da (wichtig beim Laden und bei Late-Join), ist billig (18–80 Quads) und deterministisch. Rauch hat einen **eigenen, schwächeren Dunst** (`haze_max` 0.4) statt des Szenen-Fogs, damit er auch über 1 km lesbar bleibt (Gameplay vor Atmosphäre). Ab Stufe 2 kommt eine Glut unten dazu (Shader + OmniLight).

| Stufe | Säulenhöhe | Ballen | Farbe | Glut |
|---|---|---|---|---|
| 0 Glimmen | 22 m | 18 | hellgrau, transparent | – |
| 1 Rauchsäule | ~100 m | 40 | grau → weiss | – |
| 2 Brand | ~170 m | 60 | dunkler Fuss | mittel |
| 3 Grossbrand | ~270 m | 80 | braungrau, dicht | stark |
Für die Nähe (< 150 m, Löschflugzeug, Lagerfeuer) kommen später zusätzlich GPU-Partikel (Funken, Glutnester). Brände sind **reine Fernobjekte**. Löschen tun NPC-Trupps (unsichtbar) bzw. Löschflugzeug als Fly-by nach der Meldung.

## Entdeckung (Formel)

Pro Sekunde und Beobachter `i`:
```
r_i = base_rate_per_s (0.04)
    × vis[stage][ring]
    × optic_mult (Hände 1.0 · Abes Fernglas 1.5 · 8x 2.0 · Spektiv 2.8)
    × tower_view_factor[turmstufe] (0.6, 0.8, 0.95, 1.05, 1.15, 1.25)
    × light (Tag 1.0 · Dämmerung 19–21 0.75 · Nacht Rauch 0.3 · Nacht Glut ab Stufe 1: 1.6)
    × weather (klar 1.0 · Dunst .75 · Regen .6 · Nebel .4 · Gewitter .7)
    × attention (scannen 1.0 · im Turm bauen .45 · Balkon .8 · am Boden nahe Turm .15)
    × (1 − view_block der Wand in Blickrichtung)        ← nur im Spiel, nicht in der Sim
r_i = min(r_i, 0.12)
Mehrere Beobachter: R = Σ r_(k) × 0.8^k (absteigend sortiert)
Kameras: + 0.6 × Basiswerte pro Kamera, die den Sektor abdeckt
P(entdeckt in dt) = 1 − e^(−R·dt)
```

**Wichtig: Im Spiel ist das keine Würfelei.** Die Formel steuert nur, *wann* der Rauch sichtbar und gut erkennbar wird (Partikeldichte, Kontrast). Der Spieler entdeckt ihn selbst. Damit die Erfahrung der Sim entspricht, gibt es eine **Aufmerksamkeits-Hilfe**: Hat ein Brand im Sichtfeld eines Spielers kumuliert `P ≥ 0.6` erreicht, ohne dass er markiert wurde, bekommt der Spieler einen dezenten Hinweis: ein kurzes Rauch-Flimmern am Bildschirmrand in Richtung des Brands und ein leiser Glocken-Ton. Die Barrierefreiheits-Option „Rauch-Hinweise“ (Aus / Dezent / Deutlich) steuert das.

### Markieren
Fernglas → Rauch ins Fadenkreuz → **Markieren** (Taste) → Markierung (Stecknadel im HUD-Kompass mit grober Richtung ± 15°). Die Markierung wird an alle Spieler synchronisiert.

**Stand:** Markieren geht mit F oder der mittleren Maustaste, mit blossem Auge oder durchs Fernglas (`FireRules.Binoculars.cs`): Durchs Glas reicht es weiter (Abes Fernglas × 1.5, Fernglas 8x × 2.0) bei engerem Kegel (±4°); der Host glaubt das nur, wenn der Spieler das Glas besitzt. Ob Markieren später nur noch mit Fernglas gehen soll, steht in `NEXT_TODO.md`, Design-Frage 4. Der Host nimmt den Rauch, der am nächsten an der Blickrichtung liegt, höchstens ±8° daneben (`fire.mark_cone_deg`), und nur, wenn die Stufe im Ring laut `fires.json` überhaupt sichtbar ist (Wert > 0). Sichtlinie, Wetter und Licht zählen noch nicht. Statt der Stecknadel im Kompass zeigt das HUD oben rechts je markiertem Rauch Sektor und Peilung vom Turm in ganzen Grad.

## Melden (Kernritual)

1. **Peilen.** *Ohne Feuerpeiler:* Kompassrichtung der Markierung (± 15°) → Genauigkeit 0.6 (Ring Fern: 0.35), Meldedauer 25 s. *Mit Feuerpeiler (Turmstufe 3):* Am Peiler das Visier drehen (Maus/Stick), bis Kimme und Faden auf dem Rauch liegen. Die Gradzahl wird auf der Scheibe abgelesen → Genauigkeit 1.0, Meldedauer 10 s.
2. **Funken.** An der Funkstation Sektor + Peilung (+ optional Entfernungsring per Strichplatte des 8x-Fernglases) eintragen und „Senden“ halten. Gesprochen wird automatisch ein kurzer Funk-Dialog.
3. **Ergebnis.** `CR = 40 × stage_factor × accuracy`, `V = max(1, round(3 × stage_factor × accuracy / (1 + 0.35(n−1))))`. Liegt die Peilung mehr als 10° neben einem echten Brand, ist es eine Fehlmeldung (−2 V).

**Stand:** Gemeldet wird an einem Feldfunkgerät am Boden beim Turm (`report.field_radio_*`), bis die Funkstation in der Kabine erreichbar ist: E halten, 25 s. Es gibt keine Eingabe von Sektor und Peilung; gemeldet wird immer der älteste markierte Brand. Darum gibt es noch keine Fehlmeldungen. Im Fenster 08–10 Uhr dient dasselbe Gerät der Morgenmeldung (Kap. 02); ein markierter Rauch hat Vorrang. Belohnung nach der Formel oben mit der Genauigkeit ohne Feuerpeiler (0.6, Ring Fern 0.35). Der gemeldete Brand erlischt 60 gmin später (`fire.extinguish_after_report_s`). Die Haltedauer prüft der Host noch nicht, die Distanz zum Funkgerät schon. Kein Funk-Dialog.

**Coop-Arbeitsteilung:** Einer späht mit dem Fernglas auf dem Balkon, einer steht am Peiler, einer funkt. Alle Rollen kann man auch allein erledigen.

## Fehl-Rauch (ab Rang 1)

Stand: noch nicht umgesetzt.

`false_smoke.rate_per_game_hour = 0.03`: Nebelschwaden über dem See, Staub vom Holzlaster, Kamin einer Jagdhütte. Er sieht ähnlich aus, ist aber unterscheidbar: Nebel ist weiss und flach, Staub zieht seitlich, der Kamin steht an fester Stelle. Das lehrt Hinschauen.

## NPC/KI

Es gibt keine bewaffneten Gegner. KI-Akteure (Stand: noch keiner umgesetzt; die Patrouille wirkt nur als Formel, ohne Flugzeug):

| Akteur | Logik | Netz |
|---|---|---|
| **Helikopter** | Spline-Anflug (Süd) → Schwebe am Abwurfpunkt → Netz absenken (physikalisch) → Abflug. Zustände: `Inbound, Hover, Drop, Outbound`. | Host simuliert, Clients interpolieren Transform |
| **Patrouillenflugzeug** | Kreist 06–14 Uhr auf einem Spline in grosser Höhe, rein visuell und Audio | Host-Zeit, Clients deterministisch aus Zeit |
| **Löschflugzeug** | Fly-by zum gemeldeten Brand, Wasserabwurf-Effekt, Brand-Partikel klingen über 60 s ab | Host-Event, Client-Effekt |
| **Tiere** (Rehe, Vögel, Bär, Eichhörnchen) | Boids/Wander-Steering mit NavMesh. Der Bär besucht nachts das Aussenlager (Ereignis `ev_bear_visit`) und flieht vor Glocke oder Taschenlampe. | Host, Transform-Sync 10 Hz, nur im Umkreis 150 m |
| **Der Nachbar** | Selten (nur nach Kassette 7, nachts, Neumond-Tage): erscheint am Hainrand, verschwindet bei Annäherung < 40 m. Fotos zählen nur bei Sichtbarkeit > 30 % des Bildes. | Host |
| **Zentrale (Funk)** | Dialog-Director: Warteschlange von Funksprüchen mit Prioritäten (Brand > Auftrag > Smalltalk), nie zwei gleichzeitig | Host → RPC an alle |

### Helikopter-Zustandsmaschine
```
Idle ──(09:57 am Liefertag)──▶ Inbound (Spline 90 s)
Inbound ──(am Ziel)──▶ Hover (20 s, Abwind-Partikel, Bäume schwanken)
Hover ──▶ Drop (Netz senkt sich 8 s, Kisten werden Rigidbodies)
Drop ──▶ Outbound (Spline 60 s) ──▶ Idle
Sonderfall: Ablösung (Ende 1) → Hover wird Landing, Cutscene-Trigger
```

### Navigation
Tiere nutzen eine gebackene NavigationMesh pro Terrain-Chunk (Godot NavigationRegion3D, Agent-Radius 0.4 m). Spieler laufen frei (CharacterBody3D). Der Helikopter nutzt Splines (Path3D) und kein NavMesh.
