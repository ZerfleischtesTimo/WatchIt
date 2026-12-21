# 05 · Kernmechanik: Bauen, Anmalen, Einrichten

Werte: `data/buildparts.json`, `data/furniture.json`, `data/tower.json`, `tuning.build`, `palette.paint_sets`.

## Startzustand: heruntergekommen, nicht zerstört

Der Turm steht. Gerüst, Kabine, Dach und Treppen sind da, aber jahrelang vernachlässigt (`tower.json → ruin_start`):

| Schaden | Anzahl | Reparatur (Bauteil) |
|---|---|---|
| Treppenläufe mit fehlenden/schiefen Stufen, fehlender Handlauf | 2 von 3 | `core_stair_flight` (50 % der Kosten) |
| Fehlende X-Strebe | 1 von 12 | `core_leg_brace` |
| Durchgesackter Kabinenträger | 1 von 6 | `core_platform_beam` (50 %) |
| Löcher im Dach | 6 | `roof_patch` |
| Kaputte Fenster (Glas gebrochen) | 13 von 16 | Glas (`window_cross`) **oder** billig vernageln (`window_boards_large`, blockiert Sicht 0.9) |
| Wände mit losen/fehlenden Brettern | 3 | `wall_window_large` (50 %) |
| Tür fehlt (Rahmen steht) | 1 | `door_plank` |
| Morsche Dielen | 6 von 21 | `floor_planks` |
| Fehlende Balkonzellen / Geländer | 10 von 24 / 16 von 28 | `util_balcony_cell` / `railing_wood` |
| Antenne umgekippt | 1 | `core_antenna_mast` (50 %) |

Die alte Farbe (Margits Scheunenrot mit Creme) ist verblasst (Verwitterung 0.8). Die erste Entscheidung „neu streichen oder Abes Farben auffrischen?“ ist ein kleiner Story-Moment. Reparieren nutzt dasselbe Werkzeug wie Bauen (Hammer, `Rechtsklick` auf beschädigtes Teil, zeigt Kosten). Danach geht es mit dem **Ausbau** weiter: Podest-Räume auf L1/L2, Balkon erweitern, Dachausguck, Varianten tauschen.

**Vernageln vs. Verglasen** ist eine typische frühe Abwägung: Bretter sind billig und machen die Kabine wetterfest (Turmstufe 2), blockieren aber die Sicht. Glas kostet Gutschriften, verbessert aber das Entdecken.

## Grundprinzip

Der Turm ist ein **Raster-Gerüst** mit festen Ebenen. Auf diesem Gerüst setzen die Spieler **Teile mit Varianten**. Struktur-Teile rasten ins Raster ein (Ordnung, sauberer Netz-Sync), Möbel werden frei platziert (Ausdruck). Alles lässt sich mit zwei Farbslots anmalen.

## Raster & Ebenen

| Ebene | Höhe | Startraster | Ausbaubar bis | Zweck |
|---|---|---|---|---|
| L0 Boden | 0 m | 9×9 | – | Sägebock, Aussenlager, Garten, Seilzug-Fuss |
| L1 Unteres Podest | 3 m | 3×3 | 5×5 | Werkstatt, Lager |
| L2 Oberes Podest | 6 m | 3×3 | 5×5 | Lager, Hängematte, Zwischenbalkon |
| L3 Kabine | 9 m | 5×5 innen | 9×9 mit Balkonring | Wache, Wohnen, Funk, Peiler |
| L4 Dachausguck | 12 m | 5×5 | – | ab `roof_deck`: Spektiv, Solar, Kameramast |

- Zelle = 1 m, Wandhöhe 2.4 m, Ebenenabstand 3 m.
- **Slots:** `floor` (Zelle) · `wall` (Zellkante) · `insert` (in Wandöffnung: Tür/Fenster) · `floor_insert` (Falltür) · `stair` (1×1 bis 2×2, verbindet Ebenen) · `railing` (Aussenkante) · `roof`/`roof_cabin` · `beam` (Kernteile) · `deco_ext` (an Wand/Kante) · `floor_ext` (Balkonzelle ausserhalb des Startrasters, braucht Nachbarzelle).
- Limits: max. 81 Zellen pro Ebene, max. 4 Ebenen über Boden (Performance, Kap. 12).

## Platzierungsregeln

1. **Stütze:** Böden brauchen einen Träger (Kernträger oder benachbarte Bodenzelle mit Stütze ≤ 2 Zellen entfernt). Balkonzellen kragen höchstens 2 Zellen aus.
2. **Wände** brauchen eine Bodenzelle auf mindestens einer Seite.
3. **Inserts** passen nur in die passende Öffnung (`fits`: `door`, `window_small`, `window_large`).
4. **Treppen** brauchen freie Zellen (Footprint) auf beiden Ebenen und dürfen keinen Kernträger schneiden.
5. **Dach** (`roof_cabin`) braucht den Dachstuhl. Es gibt genau ein Kabinendach. Ein Wechsel tauscht das alte Dach gegen 75 % Rückerstattung.
6. **Kernteile** (`core=true`) haben feste Plätze (Geister-Umriss der Ruine). Man kann sie reparieren und anmalen, aber nicht entfernen.
7. **Kollision mit Spielern:** Platzieren wird blockiert, wenn ein Spieler im Volumen steht (Hinweis „Platz machen“).

**Werkzeugfluss (Hammer + Baubuch):**
`Baubuch öffnen (Tab)` → Kategorie → Variante (Karussell mit Vorschau + Kosten + fehlende Materialien rot) → Geist erscheint am Blickpunkt, rastet am nächsten gültigen Slot ein (grün/rot) → `R` dreht (bei Wänden: Aussen/Innen tauschen) → `Linksklick` setzt → Hammer-Animation 0.6 s, Material wird abgezogen (Inventar zuerst, dann Lager im Radius 8 m).
`Hammer + Rechtsklick` auf ein Teil = **Abbauen** (75 % zurück), auf ein verkohltes Teil = **Reparieren** (50 % der Kosten).

## Varianten (Auszug, vollständig in `buildparts.json`)

| Kategorie | Varianten |
|---|---|
| Böden | Dielen · Rundholz · Gitterrost (Stufe 2) · Fischgrätparkett (Musterbuch) · Steinplatten (Stufe 3, feuerfest) |
| Wände | Bretter · Blockbohlen · Schindeln (Rang 1) · Blech (Stufe 2, feuerfest) · Brüstung · kleine Öffnung · grosse Öffnung · Türrahmen · Panorama (Stufe 3) |
| Türen | Brettertür · Stalltür zweigeteilt (Rang 1) · Glastür (Stufe 3) · Falltür |
| Fenster | Fensterladen · Einfachfenster · Bullauge (Musterbuch) · Sprossenfenster · Schiebefenster (Rang 2) |
| Treppen | Leiter · gerade Treppe · Podesttreppe · Wendeltreppe (Stufe 3) |
| Geländer | Holz · Seil · Gitter (Rang 1) · Metall (Stufe 2) |
| Dächer | Zeltdach (klassisch) · Satteldach (Rang 1) · Wellblech (Stufe 2) · Flachdach mit Ausguck (Stufe 4, öffnet L4) · Vordach-Zelle |
| Technik/Deko aussen | Seilzug · Blitzableiter · Alarmglocke · Solarhalterung · Blumenkasten · Balkonzelle |

**Gameplay-Wirkung von Varianten:**
- `view_block` (Wand, durch die man blickt): Bretterwand 1.0, kleine Öffnung 0.6, grosse Öffnung 0.25, Panorama 0.05, Brüstung 0.0. Der Wert geht direkt in die Entdeckungsrate ein (Kap. 03). Turmstufe 4 verlangt einen Durchschnitt ≤ 0.3 über die Kabinenwände.
- `fireproof`: Diese Teile werden bei Waldbrand nie verkohlt.
- `carry_time_mult` (Treppen): Die Leiter ist billig, aber Tragen dauert länger.
- `attention_bonus` (Panorama): +0.1 Aufmerksamkeit beim Bauen in der Kabine.

## Anmalen

- **Pinsel** (Start) malt ein Teil komplett mit der gewählten Farbe in **Slot A (Haupt)** oder **Slot B (Akzent)**. Welche Bereiche B sind, legt das Modell über die Material-Slots `PAINT_A`/`PAINT_B` fest (z. B. Fensterrahmen, Türfüllung, Geländerknäufe).
- **Farbroller** (40 CR) füllt alle zusammenhängenden Teile gleicher Kategorie auf einer Ebene, etwa die ganze Aussenwand.
- **Schablonen** (Rang 1): Streifen, Tannen, Sterne, Chevron und Punkte als Decal-Overlay (Decal3D) in einer dritten Farbe.
- **Kosten:** `Farbe = paint_m2 × 0.5` pro Slot und Anstrich (Bretterwand ≈ 1.2 Farbe). Neu anmalen kostet erneut Farbe. Die Pipette (Q) übernimmt Farbe und Slot eines Teils.
- **Paletten:** 16 Grundfarben (`paint_sets.base`), dazu kaufbare Sets Herbst und Retro-Parkdienst sowie Gold nach Ende 1. Zusätzlich gibt es eine **eigene Farbe** per HSV-Rad. Sie ist ab Rang 2 freigeschaltet und auf den Bereich zwischen den Palettenfarben begrenzt (kein Neon, Sättigung ≤ 0.8), damit der Stil zusammenhält.
- Verwitterung: Unbemalte Holzteile verblassen langsam von WoodFresh zu WoodWeathered (Shader-Parameter, 20 Tage). Ein Anstrich stoppt das. Das gibt einen sichtbaren Grund zum Streichen.
- Verkohlte Teile zeigen den Shader-Zustand „charred“ (Farbe → WoodCharred, Risse) bis zur Reparatur.

## Möbel & Gemütlichkeit

- Frei platzierbar: Snap 0.25 m (Shift = frei), Rotation 15°-Schritte (Mausrad), Wandmöbel rasten an Wänden.
- Funktionsmöbel: Funkstation (einmalig, reparierbar), Feuerpeiler-Sockel, Kartentisch, Holzofen (kochen), Werkbank, Sägebock, Lagerkisten, Kamerapult.
- **Gemütlichkeit** = Σ `comfort` aller Möbel in L3 (Kabine), gedeckelt pro Möbeltyp auf 3 Exemplare (Spam-Schutz). Wirkung: Voraussetzung für Turmstufe 4 (≥ 40) und 5 (≥ 80). Ab 40 gibt es +20 % Ausdauer-Regeneration am Morgen, ab 80 +1 Schlaf-Zeitraffer (×7).
- **Eigene Fotos:** Die Fotokamera speichert Bilder (`user://photos/`). Bilderrahmen zeigen ein gewähltes Foto als Textur im Spiel (Host verteilt es komprimiert, max. 256×256, an Clients). Das ist ein Social-Media-Hook (Kap. 14).
- **Fundstück-Regal:** Gefundene Kuriositäten (Abes Tasse, Margits Pinsel, Tannenzapfen des Nachbarn, Kassettenhüllen) stellen sich automatisch aus.

## Turmstufen (Ziele für den Ausbau)

| Stufe | Name | Kernanforderungen (vollständig `tower.json`) | Wirkung |
|---|---|---|---|
| 0 | Ruine | – | Sicht ×0.6 |
| 1 | Begehbar | Treppenläufe + Stützstreben repariert, höchstens 3 morsche Dielen, Funkstation repariert | Sicht ×0.8, Auftrag „Landeplatz räumen“ |
| 2 | Unterschlupf | Träger repariert, keine Dachlöcher, keine kaputten Wände, Tür, alle 16 Öffnungen wetterfest (Glas oder Bretter), 1 Bett | Schlafen im Turm, 6 Innenlagerplätze, Sicht ×0.95 |
| 3 | Wachstation | Antenne aufgerichtet, Feuerpeiler repariert, Kartentisch, 10 verglaste Öffnungen, Rang ≥ 1 | Peilgenauigkeit 1.0, Ring Fern meldbar, 10 Innenlager, Sicht ×1.05 |
| 4 | Ausgebaut | Balkon + Geländer komplett, Seilzug, Sichtblock ∅ ≤ 0.3 (Bretter wieder durch Glas ersetzt), Gemütlichkeit ≥ 40 | Patrouille +0.5 h, 16 Innenlager, Sicht ×1.15 |
| 5 | Hauptwache | Dachausguck, 2 Solar, 1 Batterie, 4 Kameras, Gemütlichkeit ≥ 80 | 24 Innenlager, Sicht ×1.25 |

Der Fortschritt ist im Logbuch (Taste J) als Checkliste mit Haken sichtbar. Ausserdem zeigt die Ruine Geister-Umrisse für fehlende Kernteile.

## Ausrüstungs-Upgrades (Spieler)

Hotbar mit 6 Slots. Optik: Hände → Abes Fernglas (Fund, 4x) → Fernglas 8x mit Strichplatte (Entfernungsring ablesbar) → Spektiv 20x (stationär auf Stativ, auch auf L4). Tragen: 40 → 70 → 100. Bewegung: Wanderschuhe +12 %. Komfort: Handfunk (Alarme unterwegs, Meldung von unterwegs, wenn markiert und Peilung per Kompass), Funkwecker.
