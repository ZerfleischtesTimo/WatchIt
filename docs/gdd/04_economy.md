# 04 · Wirtschaft & Progression

Werte: `tuning.economy, report, deliveries, penalties`, `progression.ranks/quests`, `equipment.json` (Preise), `materials.json`.

## Drei Ressourcen-Ebenen

| Ebene | Was | Herkunft | Senke |
|---|---|---|---|
| **Material** | Holz, Bretter, Stein, Altmetall, Blech, Kleinteile (Glas, Farbe, Stoff, Elektronik nur per Bestellung/Fund) | Sammeln (Nodes, `world.resource_nodes`), Werkbank/Sägebock, Lieferkisten | Bauen, Möbel, Anmalen, Reparaturen |
| **Gutschriften (CR)** | Funkkatalog-Währung | Meldungen, Aufträge, Tagesdienst (+10 ohne Waldbrand) | Werkzeug, Bestellware, Technik, Extra-Abwurf |
| **Vertrauen (V)** | Ruf → Rang | Meldungen, Aufträge, Tagesdienst (+2), Morgenmeldung (+1), Turmstufen-Aufträge | Waldbrand −12, Ohnmacht −2, Fehlmeldung −2 |

## Formeln

```
Meldung:   CR = 40 × stage_factor[s] × acc          stage_factor = [1.0, 0.8, 0.5, 0.25]
           V  = max(1, round(3 × stage_factor[s] × acc / (1 + 0.35 × (n−1))))
           acc = 1.0 (Feuerpeiler) | 0.6 (Kompass) | 0.35 (Kompass, Ring Fern)
Tagesende: wenn kein Waldbrand heute → V += 2, CR += 10
Morgenmeldung: V += 1
Rang:      Rang = max{ r | V ≥ trust_min[r] },  trust_min = [0, 35, 100, 180];  Rang sinkt nie
Lieferung: Rationen = n × (3 + extra(Rang)),  extra = 0 / 0 / +1 / +2
Sättigung: −4 pro Spielstunde wach, −1.5 im Schlaf  → ~74 pro Tag
           Ration +35, Gebratener Fisch +28, Pilzpfanne +20, Abes Pfannkuchen +45, Beeren +6
```
**Coop-Skalierung:** Die Brandrate steigt pro Zusatzspieler um 35 %. Vertrauen pro Meldung sinkt im selben Verhältnis, damit der Rang-Fortschritt (= Story-Tempo) in Solo und Coop gleich bleibt. Gutschriften skalieren nicht herunter: Mehr Spieler heisst mehr Brände, mehr Gutschriften, aber auch mehr Rationsbedarf.

**Nahrungsdruck:** 3 Rationen pro 2 Tage decken ~105 von ~148 Sättigung. Den Rest (≈ 2 min Sammeln/Angeln pro 2 Tage) holt man aus dem Wald oder bestellt ihn (30 CR / 4 Rationen). Hunger soll ein kleiner Taktgeber sein und kein Stressfaktor.

## Ränge & Freischaltungen

| Rang | V | Titel | Schaltet frei (Auszug) |
|---|---|---|---|
| 0 | 0 | Anwärter | Grundkatalog (Axt, Spitzhacke, Farbroller, Angel, Fotokamera, Rationen, Farbe, Glas, Stoff, Kleinteile) |
| 1 | 35 | Feuerwächter | Fernglas 8x, Grosser Rucksack, Handfunk, Bügelsäge, Feuerpeiler-Ersatzteile, Wetterstation, Schablonen, Schindeln, Stalltür, Gittergeländer, Holzbett, Sessel, Satteldach, Fehl-Rauch aktiv |
| 2 | 100 | Oberwächter | Spektiv, Kraxe, Solar, Batterie, Kameras, Schiebefenster, +1 Ration, Patrouille +0.5 h |
| 3 | 180 | Hauptwächter | IR-Modul, Rauchsensor, Drohne (nach Ende), +2 Rationen, Patrouille +1 h, **Ende 1 möglich** |

## Preise (Auszug, vollständig in `equipment.json`)

| Kategorie | Artikel | CR |
|---|---|---|
| Werkzeug | Axt 50 · Spitzhacke 60 · Bügelsäge 110 · Farbroller 40 · Schablonen 70 · Angel 35 · Fotokamera 30 |
| Optik | Fernglas 8x 160 · Spektiv 320 |
| Upgrades | Grosser Rucksack 120 · Kraxe 260 · Wanderschuhe 90 · Feuerpeiler-Ersatzteile 120 · Funkwecker 80 · Handfunk 140 |
| Technik | Wetterstation 180 · Solarpanel 200 · Batteriebank 140 · Kamera 300 · IR-Modul 150 · Rauchsensor 220 · Drohne 600 |
| Verbrauch | Rationen (4) 30 · Farbe (10) 18 · Glas (4) 40 · Stoff (6) 24 · Kleinteile (12) 30 · Blech (5) 45 · Elektronik (3) 60 |
| Kosmetik | Musterbuch 50 · Farbmuster je 40 · Hängematte 45 |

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

| Node | Ertrag | Zeit | Werkzeug | Respawn |
|---|---|---|---|---|
| Asthaufen | 2–3 Holz | 2 s | – | 1 Tag |
| Umgestürzter Baum | 6–8 Holz | 8 s | Axt | 3 Tage |
| Bretterstapel | 4–6 Bretter | 4 s | – | einmalig |
| Felsbrocken | 3–5 Stein | 6 s | Spitzhacke | 4 Tage |
| Lose Steine | 1–2 Stein | 2 s | – | 1 Tag |
| Schrotthaufen | 2–4 Altmetall | 5 s | – | einmalig |
| Alte Kiste | 2–4 Kleinteile | 3 s | – | einmalig |
| Beeren / Pilze | 2–4 / 1–3 | 3 / 2 s | – | 2 Tage |
| Angelstelle | 1 Fisch | 25 s (Minispiel) | Angel | – |

Einmalige Nodes (Bretter, Schrott, Kisten) sind bewusst endlich. Sie füllen den Start, danach übernehmen Sägebock (2 Holz → 1 Brett), Werkbank (3 Altmetall → 1 Blech, 1 Altmetall → 1 Kleinteil) und Lieferungen.

**Tragen:** Rucksack 40 / 70 / 100 Einheiten (Gewicht pro Material siehe `materials.json`). Auf der Treppe kostet Tragen 8 s pro Ebene (Leiter ×1.6). Der **Seilzug** hebt eine volle Ladung in 6 s nach oben und ist damit das erste grosse Komfort-Upgrade.

## Balancing-Simulation (Stand v0.1)

`tools/balancing/sim.py` (300 Runs je Strategie, 40 Tage), Modell: Sammelrate 11 SE/min (Start), Ausrüstung/Rucksack skalieren, 25 % der Materialien fliessen in freie Gestaltung, Brände nach Formeln oben.

| Strategie | Stufe 1 | Stufe 2 | Stufe 3 | Stufe 4 | Rang 3 | Ende 1 (Tag / Echtzeit) | Waldbrände/Saison |
|---|---|---|---|---|---|---|---|
| Solo vorsichtig (sammelt bis 14:00) | Tag 2 | 5 | 16 | 24 | 34 (65 %) | 34 / 9.5 h | 4.2 |
| Solo gierig (bis 17:00) | 2 | 4 | 18 | 26 | 36 (42 %) | 36 / 10.2 h | 4.9 |
| Solo unaufmerksam (baut nur, scannt kaum) | 2 | 5 | 18 | 26 | 37 (20 %) | 37 / 10.4 h | 6.3 |
| Coop 2 | 1 | 2 | 13 | 19 | 32 (90 %) | 32 / 8.8 h | 3.4 |
| Coop 4 | 1 | 2 | 10 | 14 | 32 (95 %) | 32 / 9.1 h | 2.6 |

Pickup repariert (Median): solo Tag 6–12, coop Tag 8–10. Reparatur ≈ 85 SE + 148 CR, danach Sammeln ×1.27 (Fahrten in den Ring Mittel), Benzin ≈ 3 CR/Tag.

**Zielprüfung (alle OK):**
- Turm ist an Tag 1–2 begehbar, Unterschlupf ab Tag 2–5 (die erste Session endet mit spürbarem Fortschritt).
- Ende 1 nach ca. 9–10 h Echtzeit. Mit Overhead (Kassetten, Erkundung, Einrichten) entspricht das dem 10-h-Ziel.
- Waldbrände solo 2–6 pro Saison: Das tut weh, passiert aber selten. Gieriges Sammeln und unaufmerksames Wachen erhöhen sie messbar.
- Solo erreicht Turmstufe 5 (Kameras) in Saison 1 nicht. Das Lategame braucht neue Systeme bzw. Coop.
- Coop ist nicht trivial (> 1.5 Waldbrände/Saison bei 4 Spielern), baut aber deutlich schneller. Der Rang begrenzt das Story-Tempo.

Kosten pro Turmstufe (Referenz-Bauweg ab heruntergekommenem Turm): 92 / 229 SE / 166 SE + 274 CR / 346 SE + 314 CR / 170 SE + 1856 CR. Der Start ist bewusst schnell (Reparieren statt Neubau: Stufe 1 an Tag 1–2, Stufe 2 an Tag 2–5). Danach bremsen Glas und Feuerpeiler (Gutschriften) und der Rang.

**Bekannte Sim-Grenzen:** Hunger wird von der Sim-Strategie immer gemanagt (0 Ohnmachten). Ohnmachten entstehen im Spiel nur durch Vernachlässigung. Die Wege beim Sammeln sind pauschal. Ob Wände die Sicht blockieren, wird nicht simuliert. Im M2-Playtest wird das alles mit echten Telemetrie-Werten nachgezogen (Kap. 13).

## Debug-Hilfen (Dev-Konsole F1)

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
