# 05 · Kernmechanik: Bauen, Anmalen, Einrichten

Werte: `data/buildparts.json`, `data/furniture.json`, `data/tower.json`, `tuning.build`, `tuning.repair`, `tuning.craft`, `tuning.cook`, `tuning.storage`, `materials.json → crafting, food`, `palette.paint_sets`.

**Stand der Umsetzung (21.12.2026):** Das freie Bausystem (Raster, Baubuch, Varianten, Anmalen, Möbel, Gemütlichkeit) ist nicht umgesetzt. Bis dahin laufen **feste Stellen** am Turm:

- **Reparatur** (`Build/TowerRepair.cs`, `RepairSpot.cs`, `TowerRules.cs`, Knoten `Repair`): elf Stellen aus `tuning.repair.spots` (Treppenläufe 2 und 3, Strebe, 3 Böden, 3 Wände, Dach, Funkstation in der Kabine). E halten; der Hammer muss im Besitz sein (Startwerkzeug). Bezahlt wird aus dem Rucksack, dann aus dem Lager im Umkreis `build.storage_pull_radius_m`. Eine erledigte Stelle tauscht die Bauteile gegen die des ausgebauten Turms und baut die Kollision neu. Turmstufe 1 ist erreichbar (`tower=1:7/11`), höhere Stufen noch nicht.
- **Lager** (`Items/Stockpile.cs`, `StorageCrate.cs`, Knoten `Storage`): eine gemeinsame Lagerkiste am Turmfuss, 8 Plätze; «[E] Einlagern» legt alles ausser Nahrung ab.
- **Werkplatz und Kochstelle** (`Build/CraftService.cs`, `CraftStation.cs`, Knoten `Craft`): Abschnitt «Werkplatz» unten.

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

Die alte Farbe (Margits Scheunenrot mit Creme) ist verblasst (Verwitterung 0.8). Die erste Entscheidung „neu streichen oder Abes Farben auffrischen?“ ist ein kleiner Story-Moment. Reparieren nutzt dasselbe Werkzeug wie Bauen (Hammer, `Rechtsklick` auf beschädigtes Teil, zeigt Kosten; Stand: E halten an einer festen Reparaturstelle, siehe oben). Danach geht es mit dem **Ausbau** weiter: Podest-Räume auf L1/L2, Balkon erweitern, Dachausguck, Varianten tauschen.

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

**Baufluss (Stand, User-Entscheid 21.12.2026: «Baumenü im Inventar, nicht über eine Station»):**
`Inventar (Tab/I)` → Reiter **Bauen** → Kategorie links (Herstellen, Möbel, dann die Kategorien aus `buildparts.json`) → Kachel mit Icon, Name und Kosten (`vorhanden/nötig`, fehlendes Material rot). Gesperrtes bleibt sichtbar, blass mit **Schloss** und Grund («ab Rang …», «ab Turmstufe …», «am Brett bestellen: …», «Bauplan finden (Alte Kiste)», «kommt später»).

**Freischalten (Stand 22.12.2026, `Build/UnlockService.cs`, Kurve in `docs/plan_intro_freischalten.md`):** Frei sind von Anfang an die Grundteile aus Holz (Dielen, Bretter- und Blockwand, Tür, einfache Fenster, Holzgeländer, gerade Treppe, Feldbett, Lagerkiste, Stuhl, Tisch). Alles andere geht über einen von vier Wegen auf, der am Teil steht (`unlock`): Rang (Schindeln und Wohnliches, dann Blech, dann Steinplatten und Glastür), Turmstufe 1 (Seilgeländer, erste Deko), Musterbücher vom Anschlagbrett (Fischgratparkett, Bullauge, Panoramawand, Schiebefenster, Hängematte) und vier alte Baupläne aus alten Kisten (Teppich, Stalltür, Gittergeländer, Blitzhocker). Der Host entscheidet, alle sehen dasselbe; beim Freischalten kommt eine Hinweis-Einblendung, und `BuildCatalog.RecentUnlocks` führt die Liste für eine «Neu»-Markierung (im HUD noch nicht gezeigt). Regel für die Daten: keine Sperre ohne Weg, den es heute gibt, sonst `later: true` («kommt später»); Lint und Selbsttest prüfen das. Turmstufe 2 und höher sind heute nicht erreichbar und sperren deshalb nichts Setzbares.

- **Herstellen:** Klick stellt sofort her, ohne Station und ohne Ladebalken. Zutaten erst aus dem Rucksack, dann aus dem Lager (in Reichweite `build.storage_pull_radius_m`). Was nicht geht, steht vorher auf der Kachel und als Meldung beim Klick.
- **Bauplanphase:** Klick auf ein Möbel oder Bauteil schliesst das Inventar. Halbtransparente Vorschau am Blickpunkt, grün = setzbar, rot = nicht (Meldung nennt den Grund, auch fehlendes Material). `Mausrad` oder `R` dreht (Möbel 15°, Bauteile 90°), `Linksklick` setzt und zieht das Material sofort ab, `Rechtsklick` oder `Esc` bricht ab. Bei Bauteilen bleibt die Vorschau für das nächste gleiche Teil stehen (Wand an Wand), bei Möbeln endet sie nach dem Setzen.
- **Abbauen:** Teil ansehen, `X` 0.6 s halten. 100 % des Materials zurück (Rucksack, Rest ins Lager in Reichweite). Kein Platz = es wird nichts abgebaut. Eine Wand mit Tür oder Fenster: zuerst den Einsatz ausbauen. Trägt das Teil noch andere (Boden unter Wand oder Geländer, Wand unter einer Decke, Boden in einer Auskragung), bleibt es stehen, mit Meldung. Ein kaputtes Teil gibt nur zurück, was die Reparatur nicht gekostet hätte.
- **Turm umbauen (User-Vorgabe 21.12.2026: «Wände, Böden, Türen, Fenster selber wegmachen oder ergänzen, die Treppe woanders bauen»):** Die Hülle des Turms (Dielen, Kabinenwände, Fenster, Geländer, Treppenläufe) besteht aus gewöhnlichen Bauteilen, die beim Start schon stehen (`data/tower_parts.json`), teils kaputt oder vernagelt. Alles davon lässt sich abbauen und woanders neu setzen. Fest bleibt nur der Kern: Stützgerüst mit Podesten, Kabinenpfosten, Dachstuhl und Dach.
- **Reparieren:** Kaputtes Teil ansehen, `E` halten (Hammer): Kosten = Bauteilkosten × `tower.ruin_start.repair_cost_share`, das Teil wird heil. Die Reparaturstellen des Turms (Treppenläufe, Kabinenwände, fehlende Dielen) zeigen auf diese Teile und gelten als erledigt, sobald dort nichts Kaputtes mehr steht bzw. die Lücke einen Boden hat.
- **Aufheben (Möbel):** `X` halten nimmt das Möbel in die Bauplanphase, ohne Kosten und ohne Platz im Rucksack (Möbel ohne Bedienung auch `E` halten). Linksklick stellt es hin, Rechtsklick oder Abbruch stellt es an den alten Ort zurück, `X` zerlegt es (Material zurück). So trägt man z. B. den Holzofen in die Kabine hoch.
- **Möbel mit Funktion** (Stand 22.12.2026, Code; Details und Prüfliste in `docs/plan_bausystem.md`): `E` benutzt sie sofort. **Lagerkiste / feuerfeste Truhe:** jedes gesetzte Stück gibt dem gemeinsamen Lager `storage_slots` Plätze dazu und ist ein Punkt zum Einlagern; abbauen geht nur, wenn der Bestand danach noch Platz hat. **Feldbett / Holzbett / Hängematte:** Schlafplatz wie das Start-Feldbett. **Holzofen:** Kochliste wie am Lagerfeuer, auch oben im Turm (ein Kochvorgang für die Gruppe, egal an welcher Kochstelle). **Petroleumlampe:** leuchtet ab der Dämmerung (`tuning.build.function.light`). Stuhl und Sessel sind noch Deko.

Regeln der frei gesetzten Teile (`Build/BuildGrid.cs → BuildRules`, Raster 1 m ab Turmmitte, Höhenstufe 0.5 m; neben Teilen mit Versatz, etwa dem Kabinenboden auf 9.045 m, übernimmt ein neues Teil deren Höhe): Böden brauchen Auflage (Boden daneben auf gleicher Höhe, Wand darunter, fester Grund, die Träger des Turmkerns unter Kabine und Umgang, oder fremde Geometrie wie die Turmplattform daneben). Wände, Geländer und Treppen brauchen einen Boden an der Kante oder festen Grund. Türen und Fenster passen nur in eine Wand mit passender Öffnung. Möbel stehen frei auf jeder begehbaren Fläche. Details, Netz, Spielstand und offene Punkte: `docs/plan_bausystem.md`.

Noch nicht umgesetzt aus den Regeln oben: Dächer, Falltüren, Deko, Wandmöbel, Strom, Limits je Ebene, «Platz machen» für Bauteile, Hinsetzen, Komfort. Die Statik prüft nur beim Abbauen (Auflage, 2-Zellen-Auskragung), nicht beim Setzen von Treppen und ohne Lasten.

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

## Werkplatz: Sägebock, Werkbank, Kochstelle (Stand)

> **Stand 21.12.2026:** Sägebock und Werkbank sind als Stationen **abgeschaltet** (`craft.stations_enabled: false`). Alle Rezepte aus `materials.json → crafting` stellt man im Baumenü unter «Herstellen» her (siehe Baufluss oben), die Spalte «Station» der Tabelle gilt nur noch, falls der Schalter wieder an ist. Die **Kochstelle am Lagerfeuer bleibt** wie beschrieben. Der Holzofen (`stove_wood`) ist ein setzbares, tragbares Möbel und ein zweiter Zugang zur selben Kochstelle (Stand 22.12.2026, siehe «Möbel mit Funktion» im Baufluss).

`CraftService` führt feste Stationen, bis Möbel frei platziert werden können. Host-autoritativ: Der Client fragt an, der Host prüft die Reichweite, nimmt die Zutaten erst aus dem Rucksack, dann aus dem Lager (`Stockpile.TakeCombined`) und gibt Material in den Rucksack, sonst ins Lager. Werkzeuge gehen über `ToolService.Grant` an den Hersteller und belegen keinen Platz. Welche Stationen stehen, geht an alle, an Nachzügler und in den Spielstand; NETSTATE `craft=`.

| Station | Lage (x / z) | Aufstellen | Bedienung |
|---|---|---|---|
| Sägebock (`sawhorse`) | −6.5 / 5.5 | 6 Holz, E halten 2 s | ein Rezept: E halten 3 s |
| Werkbank (`workbench`) | −7.5 / −1.5 (westlich des Turms) | 4 Bretter, 2 Kleinteile, E halten 2 s | E öffnet die Liste, Zifferntaste oder Mausrad wählt, stellt sofort her |
| Kochstelle (`campfire`) | Lagerfeuer, −1.2 / 9.0 | steht immer, kostet nichts | «[E] Kochen» öffnet die Liste; ein Gericht braucht `cook.time_s` (3 s) |

Rezepte (`materials.json → crafting`, Feld `tool` = Ergebnis ist ein Werkzeug):

| Rezept | Station | Zutaten | Ergebnis |
|---|---|---|---|
| `saw_planks` | Sägebock | 2 Holz | 1 Brett |
| `make_axe` | Werkbank | 4 Holz, 2 Stein, 1 Kleinteile | Axt |
| `make_pickaxe` | Werkbank | 3 Holz, 4 Stein, 1 Kleinteile | Spitzhacke |
| `make_saw_bow` | Werkbank | 3 Holz, 4 Altmetall, 2 Kleinteile | Bügelsäge |
| `make_rod` | Werkbank | 2 Holz, 1 Stoff, 1 Kleinteile | Angelrute |
| `make_paint_roller` | Werkbank | 1 Holz, 2 Stoff, 1 Kleinteile | Farbroller |
| `press_sheet` | Werkbank | 3 Altmetall | 1 Blech |
| `salvage_parts` | Werkbank | 1 Altmetall | 1 Kleinteile |

Die Liste zeigt erst die Werkzeuge, dann das Material. Gesperrte Zeilen nennen den Grund: Material fehlt, kein Platz, Werkzeug schon vorhanden (ein zweites gibt es nicht). Die Zeiten `time_s` der Werkbank-Rezepte wirken nicht (nur der Sägebock hat eine Haltezeit).

**Kochen** (`tuning.json → cook`): Die Rezepte stehen nicht in `crafting`, sondern folgen aus `materials.json → food` (`CraftService.CookRecipes`): Nahrung mit `recipe` ergibt 1 Stück aus diesen Zutaten, Rohes mit `cook_to` ohne eigenes Rezept wird 1 zu 1.

| Rezept | Zutaten | Ergebnis | Sättigung |
|---|---|---|---|
| `cook_fish_raw` | 1 roher Fisch | 1 gebratener Fisch | +28 |
| `cook_mushroom_pan` | 3 Pilze | 1 Pilzpfanne | +20 |

Kein Brennstoff, das Feuer muss nicht brennen; nach dem Kochen lodert es bei allen 8 s auf (`cook.flare_s`). Die Kochstelle steht nicht im Spielstand und nicht in `craft=`. Log `[Kochen]`. Pfannkuchen (1 Ration + 3 Beeren, `unlock: tape_04`) bleiben weg, bis es Freischaltungen gibt. **Kochzeit** (`CraftService.Cooking.cs`): Die Zutaten gehen beim Start weg, das Ergebnis kommt nach `cook.time_s` (3 s, Echtsekunden, ein Wert für alle Kochrezepte) in den Rucksack des Kochs. Solange gekocht wird oder etwas Fertiges wartet, nimmt die Kochstelle keine zweite Anfrage an; beim Anschauen zeigt sie Gericht und Restzeit. Der Koch muss nicht am Feuer bleiben. Ist er beim Abschluss nicht mehr im Spiel oder sein Rucksack voll, wartet das Gericht an der Kochstelle, und jeder Spieler kann es mit E nehmen. Beendet der Host das Spiel während der Kochzeit oder solange etwas wartet, ist das Gericht weg (nicht im Spielstand). Roher Fisch kommt von der Angelstelle am Weiher (Kap. 04).

> **Offen (User):** (1) Kochen am Lagerfeuer als Dauerlösung, oder nur bis der Holzofen (Möbel `stove_wood`, laut GDD die Kochstelle) gebaut werden kann? (2) Soll Kochen und Herstellen Zeit kosten (`time_s` steht in den Daten, die Listen stellen sofort her)? Nachtrag 21.12.2026 abends: Kochen kostet jetzt `cook.time_s`; offen bleiben die Werkbank-Rezepte, ein Wert für alle Gerichte oder je Rezept, und ob der Koch am Feuer bleiben muss (heute nein). (3) Soll das Feuer zum Kochen brennen müssen oder Holz verbrauchen? (4) Die Kosten der Werkbank (4 Bretter, 2 Kleinteile) und der Werkzeug-Rezepte sind gesetzt, nicht balanciert. (5) Feste Lage der Stationen bleibt, bis das Bausystem Möbel setzen kann: einverstanden?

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

Stand (`Items/ToolService.cs`, Knoten `Tools`): Der Host führt den Besitz je Spieler. **Arbeitswerkzeuge** (Axt, Spitzhacke, Bügelsäge, Hammer, Pinsel, Farbroller, Angelrute) belegen keinen Platz und werden an der passenden Stelle von selbst benutzt; bei mehreren zählt das beste. Die **Hotbar** hat 5 Plätze (`equipment.json → hotbar_slots`): zuerst die Handgeräte (`hand: true`: Taschenlampe, Abes Fernglas, Fernglas 8x, Handfunk, Fotokamera), dann die Dinge im Rucksack nach Kennung. Das Gewählte liegt als Modell in der Hand (`SM_Tool_…`, `SM_Item_…`), andere Spieler sehen es. Start: Hammer, Pinsel, Taschenlampe. Weitere Werkzeuge über Werkbank, Lieferung, Konsole `tool <id>` oder `--tools=`. Funktion in der Hand haben bisher Nahrung (essen, Kap. 04) und die Ferngläser (Rechtsklick halten, Kap. 03 und 08). Steuerung: Kap. 08.

> **Offen (User):** Hotbar mit 5 Plätzen (Code, User-Feedback vom 21.12.2026) oder 6 (dieses Kapitel, Kap. 08 und Wireframe in Kap. 10)? Reicht ein Platz nicht, fällt der Rest des Rucksacks aus der Hotbar (Reihenfolge nach Kennung, nicht wählbar).

Zielbild: Hotbar mit 6 Slots. Optik: Hände → Abes Fernglas (Fund, 4x) → Fernglas 8x mit Strichplatte (Entfernungsring ablesbar) → Spektiv 20x (stationär auf Stativ, auch auf L4). Tragen: 40 → 70 → 100. Bewegung: Wanderschuhe +12 %. Komfort: Handfunk (Alarme unterwegs, Meldung von unterwegs, wenn markiert und Peilung per Kompass), Funkwecker.
