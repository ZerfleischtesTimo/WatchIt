# 05 · Kernmechanik: Bauen, Anmalen, Einrichten

Werte: `data/buildparts.json`, `data/furniture.json`, `data/tower.json`, `tuning.build`, `tuning.repair`, `tuning.cook`, `tuning.storage`, `materials.json → food`, `palette.paint_sets`.

**Stand der Umsetzung (21.12.2026):** Das freie Bausystem (Raster, Baubuch, Varianten, Anmalen, Möbel, Gemütlichkeit) war damals nicht umgesetzt (heute gebaut, siehe Abschnitte unten). Bis dahin laufen **feste Stellen** am Turm:

- **Reparatur** (`Build/TowerRepair.cs`, `RepairSpot.cs`, `TowerRules.cs`, Knoten `Repair`): elf Stellen aus `tuning.repair.spots` (Treppenläufe 2 und 3, Strebe, 3 Böden, 3 Wände, Dach, Funkstation in der Kabine). E halten; der Hammer muss im Besitz sein (Startwerkzeug). Bezahlt wird aus dem Rucksack, dann aus dem Lager, überall auf dem Stationsgelände (waagrecht höchstens `build.station_radius_m` = 16 m vom Turm), egal wie weit die Kiste weg ist. Eine erledigte Stelle tauscht die Bauteile gegen die des ausgebauten Turms und baut die Kollision neu. Turmstufe 1 ist erreichbar (`tower=1:7/11`), höhere Stufen noch nicht.
- **Lager** (`Items/Stockpile.cs`, `StorageCrate.cs`, Knoten `Storage`): eine gemeinsame Lagerkiste am Turmfuss, 8 Plätze; «[E] Einlagern» legt alles ausser Nahrung ab.
- **Kochstelle** (`Build/CraftService.cs`, `CookSpot.cs`, Knoten `Craft`): Abschnitt «Material, Werkzeuge, Kochstelle» unten.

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

**Vernageln vs. Verglasen** ist eine typische frühe Abwägung: Bretter sind billig und machen die Kabine wetterfest (Turmstufe 2), blockieren aber die Sicht. Glas kostet Gutschriften, verbessert aber das Entdecken und zählt für Turmstufe 3 (10 verglaste Fenster) und 5 (16).

## Grundprinzip

Der Turm ist ein **Raster-Gerüst** mit festen Ebenen. Auf diesem Gerüst setzen die Spieler **Teile mit Varianten**. Struktur-Teile rasten ins Raster ein (Ordnung, sauberer Netz-Sync), Möbel werden frei platziert (Ausdruck). Alles lässt sich mit zwei Farbslots anmalen.

## Raster & Ebenen

| Ebene | Höhe | Startraster | Ausbaubar bis | Zweck |
|---|---|---|---|---|
| L0 Boden | 0 m | 9×9 | – | Aussenlager, Garten, Seilzug-Fuss |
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
`Inventar (Tab/I)` → Reiter **Bauen** → Kategorie links (Möbel, dann die Kategorien aus `buildparts.json`) → Kachel mit Icon, Name und Kosten (`vorhanden/nötig`, fehlendes Material rot). Gesperrtes bleibt sichtbar, blass mit **Schloss** und Grund («ab Rang …», «ab Turmstufe …», «am Brett bestellen: …», «Bauplan finden (Alte Kiste)», «kommt später»).

**Freischalten (Stand 22.12.2026, `Build/UnlockService.cs`, Kurve in `docs/plan_intro_freischalten.md`):** Frei sind von Anfang an die Grundteile aus Holz (Dielen, Bretter- und Blockwand, Tür, einfache Fenster, Holzgeländer, gerade Treppe, Feldbett, Lagerkiste, Stuhl, Tisch). Alles andere geht über einen von vier Wegen auf, der am Teil steht (`unlock`): Rang (Schindeln, Holzbett und Holzofen, dann Gitterrost, dann Steinplatten), Turmstufe (1: Seilgeländer und erste Deko, 2: Blechwand und Metallgeländer, 3: Glastür, 4: Ohrensessel, 5: feuerfeste Truhe; es zählt die höchste je erreichte Stufe), Musterbücher vom Anschlagbrett (Fischgratparkett, Bullauge, Panoramawand, Schiebefenster, Hängematte) und vier alte Baupläne aus alten Kisten (Teppich, Stalltür, Gittergeländer, Blitzhocker). Der Host entscheidet, alle sehen dasselbe; beim Freischalten kommt eine Hinweis-Einblendung, und `BuildCatalog.RecentUnlocks` führt die Liste für eine «Neu»-Markierung (im HUD noch nicht gezeigt). Regel für die Daten: keine Sperre ohne Weg, den es heute gibt, sonst `later: true` («kommt später»); Lint und Selbsttest prüfen das. Alle fünf Turmstufen sind erreichbar (Abschnitt «Turmstufen»); keine verlangt ein Teil, das erst sie selbst öffnet.

- **Kein Herstellen:** Man baut direkt mit dem Material, das man findet. Bezahlt wird erst aus dem Rucksack, dann aus dem Lager, überall auf dem Stationsgelände (`build.station_radius_m` um den Turm, dazu `station_reach_m` um jeden eigenen Boden und jedes Lagermöbel bis `station_max_m`). Was fehlt, steht vorher auf der Kachel und als Meldung beim Klick.
- **Bauplanphase:** Klick auf ein Möbel oder Bauteil schliesst das Inventar. Halbtransparente Vorschau am Blickpunkt, grün = setzbar, rot = nicht (Meldung nennt den Grund, auch fehlendes Material). `Mausrad` oder `R` dreht (Möbel 15°, Bauteile 90°), `Linksklick` setzt und zieht das Material sofort ab, `Rechtsklick` oder `Esc` bricht ab. Bei Bauteilen bleibt die Vorschau für das nächste gleiche Teil stehen (Wand an Wand), bei Möbeln endet sie nach dem Setzen.
- **Zügig weiterbauen (23.12.2026, `BuildService.Again.cs`):** `B` nimmt das angeschaute Teil samt Anstrich in die Hand, auch ohne Baumenü; ohne Ziel das zuletzt gebaute. Neue Teile sind gleich gestrichen, solange Farbe da ist. `Z` nimmt während des Bauens das zuletzt selbst gesetzte Teil zurück (volle Rückgabe, gleiche Regeln wie Abbauen).
- **Abbauen:** Teil ansehen, `X` 0.6 s halten. 100 % des Materials zurück (Rucksack, Rest ins Lager in Reichweite). Kein Platz = es wird nichts abgebaut. Eine Wand mit Tür oder Fenster: zuerst den Einsatz ausbauen. Trägt das Teil noch andere (Boden unter Wand oder Geländer, Wand unter einer Decke, Boden in einer Auskragung), bleibt es stehen, mit Meldung. Ein kaputtes Teil gibt nur zurück, was die Reparatur nicht gekostet hätte.
- **Turm umbauen (User-Vorgabe 21.12.2026: «Wände, Böden, Türen, Fenster selber wegmachen oder ergänzen, die Treppe woanders bauen»):** Die Hülle des Turms (Dielen, Kabinenwände, Fenster, Geländer, Treppenläufe) besteht aus gewöhnlichen Bauteilen, die beim Start schon stehen (`data/tower_parts.json`), teils kaputt oder vernagelt. Alles davon lässt sich abbauen und woanders neu setzen. Fest bleibt nur der Kern: Stützgerüst mit Podesten, Kabinenpfosten, Dachstuhl und Dach.
- **Reparieren:** Kaputtes Teil ansehen, `E` halten (Hammer): Kosten = Bauteilkosten × `tower.ruin_start.repair_cost_share`, das Teil wird heil. Die Reparaturstellen des Turms (Treppenläufe, Kabinenwände, fehlende Dielen) zeigen auf diese Teile und gelten als erledigt, sobald dort nichts Kaputtes mehr steht bzw. die Lücke einen Boden hat.
- **Aufheben (Möbel):** `X` halten nimmt das Möbel in die Bauplanphase, ohne Kosten und ohne Platz im Rucksack (Möbel ohne Bedienung auch `E` halten). Linksklick stellt es hin, Rechtsklick oder Abbruch stellt es an den alten Ort zurück, `X` zerlegt es (Material zurück). So trägt man z. B. den Holzofen in die Kabine hoch.
- **Möbel mit Funktion** (Stand 22.12.2026, Code; Details und Prüfliste in `docs/plan_bausystem.md`): `E` benutzt sie sofort. **Lagerkiste / feuerfeste Truhe:** jedes gesetzte Stück gibt dem gemeinsamen Lager `storage_slots` Plätze dazu und ist ein Punkt zum Einlagern; abbauen geht nur, wenn der Bestand danach noch Platz hat. **Feldbett / Holzbett / Hängematte:** Schlafplatz wie das Start-Feldbett. **Holzofen:** Kochliste wie am Lagerfeuer, auch oben im Turm (ein Kochvorgang für die Gruppe, egal an welcher Kochstelle). **Petroleumlampe:** leuchtet ab der Dämmerung (`tuning.build.function.light`). **Stuhl, Sessel, Hocker** (Tag `seat`, seit 22.12.2026): `E` setzt sich hin, Blick in die Vorderseite des Möbels, Kamera tiefer; Bewegen, Springen oder `E` steht auf (vor dem Möbel). Rein darstellend: die Haltung geht über den Spieler-Sync (`NetSeated`), der Host prüft nichts (`tuning.build.function.sit`). **Möbel stehen ganz auf:** neben der Mitte müssen auch die vier Ecken aufliegen (höchstens `build.place.furniture_overhang_m` tiefer), sonst «Hängt über die Kante».

**Platz schaffen (23.12.2026, `World/TreeFelling.cs`, `tuning.felling`):** Mit der Axt in der Hand lassen sich Bäume bis 60 m um den Turm fällen (Schläge je Art, Holz in den Rucksack, Rest auf den Boden). Der Baum kippt vom Spieler weg, zurück bleibt ein Strunk, bis man darüber baut. Der Host führt die gefällten Bäume (Kennung = Lage in Dezimetern), sie stehen im Spielstand (`felled`) und Nachzügler bekommen die Liste. Gebaut wird nicht mehr durch Bäume hindurch: Wege und Zäune dürfen bis 0.2 m an den Stamm, Möbel 0.4 m, alles andere 1.3 m (`BUILD_BAD_TREE`). Büsche, Gras und Blumen verschwinden unter Böden und Wegen von selbst. **Felsen** stehen beim Bauen im Weg, wo sie ins Teil ragen («Ein Fels steht im Weg»); mit einer Spitzhacke im Besitz zerlegt man sie (8 Schläge, 6 Stein; bemooste Findlinge 4 und 2). Sie bleiben weg wie gefällte Bäume, gleicher Weg über Host und Spielstand.

**Hühnerstall (23.12.2026, `function: coop`, `build.coop`):** steht im Baumenü bei «Platz und Wege», 16 Holz, 2 Stein, 2 Schrott. Er legt je Tag 3 Eier in den offenen Legekasten, höchstens 6; `E` nimmt sie heraus, aus 3 Eiern werden an jeder Kochstelle Spiegeleier (+24). Der Host zählt über den Tag des letzten Leerens (`Placed.Flag`), wie beim Hochbeet. Die Hennen dazu stehen in Kap. 06.

**Feierabend (23.12.2026, `BuiltPiece.Patio.cs`, `Sway.cs`):** Stücke für den Platz, die nichts produzieren ausser einem schönen Abend.
- **Feuerschale:** brennt immer, tagsüber kleiner, mit Licht, Rauch und Knistern (`fire_m` ohne `flue_m`). Unter einem Dach gibt es keine Rauchfahne.
- **Badezuber** (ab Rang 2): warmes Wasser, das dampft (`water_m`, `steam`, `build.water`), vier Plätze, `E` steigt ein, Aussteigen vor dem Tritt (`stand_m`). Die Laterne auf dem Rand leuchtet ab der Dämmerung.
- **Hollywoodschaukel** (ab Rang 1): zwei Plätze. Sie schwingt an, sobald jemand sitzt, und nimmt den Blick mit (`build.sway.swing`). Jeder Peer rechnet das Schwingen selbst, übertragen wird nur der ruhende Platz.
- **Windspiel:** pendelt und klingt nach dem Wind (`build.sway.chime`, Klanggruppe `chime`).
- **Regentonne:** steht sie höchstens 5 m vom Hochbeet, wachsen die Beeren einen Tag schneller (`build.garden.barrel_*`).
- **Vogeltränke:** Landeplatz für Vögel wie das Vogelhaus. **Rosenbogen:** mit Laterne, passt über einen Weg. **Trockenmauer:** Reihe wie der Zaun, 3 Stein je Meter.

**Lagerstücke (23.12.2026):** Was am Lagerplatz steht, kann man auch selbst bauen: Holzplatz mit Hackstock (4 Lagerplätze nur für Holz), Wäscheleine, Sitzstumpf (hinsetzen), Lagertisch (Laterne leuchtet abends) und Werkbank. Sie nutzen die vorhandenen Modelle (`model` in `furniture.json`).

**Blitzableiter (23.12.2026, `World/Lightning.cs`, `weather_look.bolt`):** Bei Gewitter zucken verzweigte Blitze in den Wald, der Donner kommt nach der Laufzeit des Schalls. Steht ein Blitzableiter in der Nähe, schlägt etwa jeder dritte dort ein und taucht die Station kurz in helles Licht. Schaden macht das nie.

**Steingrill:** Zwischen den Kohlen züngeln kleine Flammen, abends mit Licht im Umkreis von 4,5 m und einer dünnen Rauchfahne (`fire_m`, wie die Feuerschale).

**Katzenkorb (23.12.2026, `function: cat`, `tuning.cats`):** Möbel für 2 Stoff und 2 Holz, drinnen oder draussen. Zu jedem Korb gehört eine Katze (Kap. 06). Der Korb selbst hat keine Bedienung: `E` halten hebt ihn auf wie jedes Möbel, gestreichelt wird die Katze.

**Festgetretene Erde (`bare_m`, `build.bare`):** Stall, Grill, Picknicktisch, Sitzbank und Holzstapel bekommen einen ausgetretenen Fleck im Gras, sobald sie auf dem Boden stehen: Aufkleber auf dem Gelände, darauf wächst kein Gras.

**Wandmöbel (23.12.2026, `BuildService.Wall.cs`, `build.wall_items`):** Wandregal, Fundstück-Regal, Vorhang, Bilderrahmen, Wanduhr und Lichterkette hängt man an jede ebene Wand. Die Vorschau rastet auf 10 cm und rutscht an Ecken und Nachbarstücken an die nächste freie Stelle. Wandmöbel stehen niemandem im Weg. Ein Bauteil, an dem oder auf dem noch ein Möbel ist, lässt sich nicht abbauen.

**Anbauteile (23.12.2026):** Glocke und Seilzug stehen an einem Pfosten vor der Wand, der Blumenkasten hängt auf Brusthöhe, Blitzableiter (mit Fussplatte) und Solarpanel stehen frei auf Dach oder Terrasse. Ihr Ursprung ist der Fuss der Wandkante, Modell und Quader liegen beide auf der Aussenseite.

**Sockel und Ausrichtung (23.12.2026, `BuildService.Footings.cs`, `BuildRules.FaceOut`):** Unter den Aussenrändern bodennaher Böden steht von selbst eine Feldsteinmauer bis ins Gelände. Wände drehen ihre Vorderseite (runde Bohlen, Schindeln, Blech) vom Boden weg nach aussen; ohne Boden oder mit Boden auf beiden Seiten entscheidet die Blickrichtung.

**Türstufen (23.12.2026, `BuildService.DoorSteps.cs`, `build.door_step`):** Liegt der Boden hinter einer Haustür oder einem offenen Verandafeld höher als die Wiese, stehen davor von selbst so viele Steinstufen wie nötig (je höchstens 24 cm, bis sechs Stück). Man geht ohne Sprung hinein, die Katze auch. Steht dort schon ein Möbel oder eine eigene Treppe, bleibt der Platz, wie er ist. Bei grösseren Höhen baut man selbst eine Treppe.

**Bewohnte Häuser (23.12.2026, `BuildService.Hearth.cs`, `tuning.build.hearth`):** Ein Ofen bekommt von selbst ein Rohr durch alle Decken bis übers Dach, mit Haube und Rauch, der mit dem Wind zieht. Fenster neben einer Lampe oder einem Ofen leuchten abends und bei trübem Wetter warm. Licht unter einem Dach wirft Schatten und bleibt darum im Haus. Alles ist reines Bild und folgt aus dem, was steht.

**Einheitliche Wände (23.12.2026, `Build/WallCladding.cs`, `buildparts.json → cladding`):** Fenster- und Türwände übernehmen die Verkleidung der Nachbarwände (Rundholz, Schindeln, Blech, sonst Bretter), zuerst aus der gleichen Flucht, sonst über die Ecke. Es ist reine Darstellung: Teil, Kosten und Spielstand bleiben gleich, jeder Rechner wählt gleich. Modelle: `SM_Build_wall_{window_small,window_large,door_frame}_{Logs,Shingles,Metal}`. Schon die Vorschau zeigt die passende Verkleidung.

**Feldstein und Fachwerk (23.12.2026, `assets_wall.py`):** Zwei schwere Wandarten: Feldsteinwand (8 Stein, ab Rang Oberwächter, feuerfest) und Fachwerkwand (5 Holz, 2 Stein, ab Turmstufe 3), beide mit passenden Fenster- und Türwänden. Gestrichen wird der Putz (eigene Oberfläche ohne Holzmaserung, `build.paint.raw.*.paint`), der Stein bleibt. Wo zwei gleich verkleidete Wände eine Aussenecke bilden, steht ein Eckmodell statt der Leiste: verkämmte Stammköpfe, Eckquader oder Eckpfosten (`WallCorners.Model`).

**Kleinzeug (23.12.2026):** Zehn kleine Dinge zum Hinstellen, von Anfang an frei und billig: Wiesenblumen, Brotzeit, Kaffeekanne, Apfelschale, Bücherstapel, Kerzen (Licht), Kofferradio, Globus, Gedeck, Farnschale. Sie stehen auf jeder Tischplatte und rasten feiner ein (`build.furniture_small_snap_m`). Ess- und Picknicktisch kommen deshalb nur noch mit Tischtuch, gedeckt wird selbst. Wer einen Tisch versetzt, nimmt mit, was darauf steht; zerlegen geht erst, wenn er leer ist (`BuildService.Riders`).

**Sammelstellen unter Böden:** Liegt ein Boden oder Weg über einer Sammelstelle, ist sie weg, bis er wieder abgebaut ist. Im eigenen Zimmer wächst kein Felsbrocken nach.

**Kofferradio (23.12.2026):** `E` schaltet ein, von Sender zu Sender und wieder aus (`function: radio`, `Placed.Flag` = Sender). Alle in der Nähe hören dasselbe, der Stand wird gespeichert. Drei eigene Stücke aus `gen_audio.py`: Walzer, Abendlied, beschwingtes Stück.

**Treppenloch der Kabine (23.12.2026):** Neben dem dritten Lauf liegt ein Dielenstreifen, rundum steht ein Geländer (`stair_well` in `assets_style.py`, Knoten `StairWell` im Turmkern). In der Ruine fehlen Bretter und Latten, mit der Strebe wird auch das heil. Wer die Treppe woanders baut und das Loch mit Boden schliesst, hat freie Fläche: Streifen und Geländer verschwinden dann.

**Veranda (23.12.2026):** Zwei offene Wandfelder, von Anfang an frei: Verandapfosten (3 Holz, zum Durchgehen) und Veranda mit Brüstung (5 Holz, ausgesägte Bretter). Sie tragen Dächer wie jede Wand, das Satteldach läuft darüber weiter. Einen Raum schliessen sie nicht, einen Einsatz nehmen sie nicht auf (`BuildCatalog.OpenWork`, `build.place.porch_m`, `porch_rail_m`).

**Einrichtung für eigene Häuser (23.12.2026, `assets_home.py`):** Esstisch, Melkschemel, Bücherregal, Bauernschrank (4 Lagerplätze), Küchenzeile, Steinkamin, Schaukelstuhl, Stehlampe, Webläufer, Schreibtisch und Kommode (3 Lagerplätze). Im Steinkamin brennt ein offenes Feuer (`furniture.fire_m`, Flammen wie am Lagerfeuer), man kocht darauf und er bekommt wie der Holzofen ein Rohr durchs Dach. Der Schirm der Stehlampe scheint durch (`shade_mat`). Schrank, Küchenzeile und Schaukelstuhl ab Rang 1, der Kamin ab Rang 2, der Rest von Anfang an.

**Warme Räume (23.12.2026, `Build/HouseRooms.cs`, `tuning.build.rooms`):** Ein Raum gilt als geschlossen, wenn mindestens 80 % seiner Aussenkanten Wände haben und er gedeckt ist. Dort ersetzt eine Lichtsonde das blaue Himmelslicht durch das warme Licht der Kabine. Reine Darstellung, jeder Rechner rechnet selbst.

**Leiter:** steht mit 36 cm Abstand vor der Kante (Vorderseite), damit sie am Dachvorsprung vorbeiführt; Modell, Kollision und Kletterzone liegen auf derselben Seite.

**Grosse Dächer** (3×3 Zellen: Sattel, Zelt, Wellblech, Terrasse): Modell und Kollision nutzen dieselben Werte (`height_m` je Teil, `build.roof.overhang_m`, `build.roof.eave_m`). Der First des Satteldachs läuft entlang X, R dreht es. Die Dachterrasse ist nur Boden; Geländer setzt man selbst.

**Rückmeldung (23.12.2026, `BuildService.Feedback.cs`, `AudioService.Build.cs`):** Ein gesetztes Teil fällt die letzten 9 cm an seinen Platz, am Fuss staubt es, dazu ein Klang nach Material (Holz, Stein, Blech), eigene Klänge für Abbauen, Türen und Glocke. Werkzeuge holen sichtbar aus und schlagen zu (`tools.swing`), auch bei den Mitspielern.

Regeln der frei gesetzten Teile (`Build/BuildGrid.cs → BuildRules`, Raster 1 m ab Turmmitte, Höhenstufe 0.5 m; neben Teilen mit Versatz, etwa dem Kabinenboden auf 9.045 m, übernimmt ein neues Teil deren Höhe): Böden brauchen Auflage (Boden daneben auf gleicher Höhe, Wand darunter, fester Grund, die Träger des Turmkerns unter Kabine und Umgang, oder fremde Geometrie wie die Turmplattform daneben). Wände, Geländer und Treppen brauchen einen Boden an der Kante oder festen Grund. Türen und Fenster passen nur in eine Wand mit passender Öffnung. Möbel stehen frei auf jeder begehbaren Fläche. Details, Netz, Spielstand und offene Punkte: `docs/plan_bausystem.md`.

Noch nicht umgesetzt aus den Regeln oben: Falltüren, Strom, Limits je Ebene. Die Statik prüft nur beim Abbauen (Auflage, 2-Zellen-Auskragung), nicht beim Setzen von Treppen und ohne Lasten.

**Satteldach Feld für Feld (23.12.2026, `RoofForm.cs`, `assets_roof.py`):** Das Dach passt sich jeder Hausgrösse an. Man setzt einzelne Felder (`roof_pitched`, 4 Holz, von Anfang an), die Form ergibt sich aus dem Grundriss: First entlang der längeren Seite, 0.5 m Steigung je Feld, Traufe mit Rinne, Giebel mit Überstand. Beim Quadrat dreht R den First. Ein Anbau an der Traufseite, der nicht breiter ist als das Haus, läuft mit einer verblechten Kehle ins grosse Dach; ist er breiter, endet er mit einem Giebel davor. Wo eine Wand oder ein anderes Dach anstösst, entfällt der Überstand. Innen ist der Dachstuhl offen (Sparren, Firstbalken, Zangen). Die Giebelwand übernimmt aussen und innen die Farbe der Wand darunter, das Feld selbst hat Dachfarbe und Rahmenfarbe. Die Vorschau zeigt das Feld schon in der Form, die es zwischen seinen Nachbarn bekommt. Jeder Spieler rechnet die Form selbst aus den gesetzten Teilen, übertragen und gespeichert wird nur das Feld. Werte: `build.roof.pitched_*`, `verge_m`, `overhang_m`.

**Zielen an der Bodenkante (23.12.2026):** Wände und Geländer springen an die nächste freie Aussenkante des Bodens, auf oder neben den man schaut, auf dessen Höhe und egal aus welcher Richtung (`BuildRules.SnapEdge`, `build.place.edge_snap_*`). In der Zellmitte gewinnt die Kante in Blickrichtung, beim Ziehen einer Reihe bleibt die Richtung. Mit R gedreht gilt die alte Regel (Kante in Blickrichtung), so setzt man Zwischenwände. Ein Dachfeld legt sich von aussen gezielt über den Boden hinter der Wand (`roof_open_m`). Liegt genug im Lager, das aber hier nicht gilt, sagt die Meldung das.

## Varianten (Auszug, vollständig in `buildparts.json`)

| Kategorie | Varianten |
|---|---|
| Böden | Dielen · Rundholz · Gitterrost (Rang 2) · Fischgrätparkett (Musterbuch) · Steinplatten (Rang 3, feuerfest) |
| Wände | Bretter · Blockbohlen · Schindeln (Rang 1) · Blech (Stufe 2, feuerfest) · Brüstung · kleine Öffnung · grosse Öffnung · Türrahmen · Panorama (Musterbuch) |
| Türen | Brettertür · Stalltür zweigeteilt (Fund) · Glastür (Stufe 3) · Falltür |
| Fenster | Fensterladen · Einfachfenster · Bullauge (Musterbuch) · Sprossenfenster · Schiebefenster (Musterbuch) |
| Treppen | Leiter · Haustreppe (2.5 m, endet auf eigenen Decken) · gerade Treppe (3 m, Turmebenen) · Podesttreppe · Wendeltreppe (Stufe 3) |
| Geländer | Holz · Seil (Stufe 1) · Gitter (Fund) · Metall (Stufe 2) |
| Dächer | Satteldach Feld für Feld · Zeltdach (klassisch) · Satteldach 3 × 3 (Rang 1) · Wellblech (Rang 2) · Flachdach mit Ausguck (Stufe 4, öffnet L4) · Vordach-Zelle |
| Technik/Deko aussen | Seilzug · Blitzableiter · Alarmglocke · Solarhalterung · Blumenkasten · Balkonzelle |

**Gameplay-Wirkung von Varianten:**
- `view_block` (Wand, durch die man blickt): Bretterwand 1.0, kleine Öffnung 0.6, grosse Öffnung 0.25, Panorama 0.05, Brüstung 0.0. Der Wert geht direkt in die Entdeckungsrate ein (Kap. 03). Turmstufe 4 verlangt einen Durchschnitt ≤ 0.3 über die Kabinenwände.
- `fireproof`: Diese Teile werden bei Waldbrand nie verkohlt.
- `carry_time_mult` (Treppen): Die Leiter ist billig, aber Tragen dauert länger.
- `attention_bonus` (Panorama): +0.1 Aufmerksamkeit beim Bauen in der Kabine.

## Anmalen

**Stand 23.12.2026: gebaut** (`Build/PaintKit.cs`, `BuildService.Paint.cs`, `UI/BuildTab.Paint.cs`, `UI/DebugHud.Paint.cs`, Werte `tuning.build.paint`).

- **Bedienung:** Im Reiter «Bauen» steht zuunterst die Kategorie **Farbe**. Ein Klick nimmt die Farbe in die Hand, das angeschaute Teil zeigt sie sofort als Vorschau. Linksklick streicht, gehalten jedes weitere Teil im Blick. Mausrad wechselt die Farbe, R zwischen **Fläche** (`PAINT_A`) und **Rahmen** (`PAINT_B`: Fensterrahmen, Leisten, Pfosten) und **Stoff** (Möbel mit `fabric` in `furniture.json`: Teppiche, Polster, Decken, Vorhänge, Sonnensegel; helle Streifen bleiben hell, das Muster bleibt erhalten), Q nimmt die Farbe eines Teils auf, Rechtsklick hört auf. Teile mit nur einem Slot (Fenster, Sprossen) brauchen kein Umschalten.
- **Innen und aussen getrennt:** Bei Wänden zählt die Seite, auf der man steht. Eckleisten übernehmen die Aussenfarbe.
- **Was geht:** alle Bauteile und Möbel mit Anmal-Slots, auch die Startteile des Turms. Wege, Steinböden und einfache Treppen haben keine.
- **Ungestrichen** zeigen Bauteile ihre rohe Oberfläche (`build.paint.raw`): Holz, graue Schindeln, Zink. Möbel behalten die Farben ihres Modells. «Natur» nimmt Farbe wieder weg, kostenlos.
- **Farbroller** (40 CR) mit Umschalt: die ganze zusammenhängende Wand auf dieser Höhe, Zäune und Geländer über die Pfosten auch um die Ecke, Böden Zelle an Zelle.
- **Kosten:** 1 Farbe reicht für 4 Flächen (`strokes_per_unit`), der Rest bleibt in der offenen Dose der Gruppe (nicht im Spielstand). Gleiche Farbe nochmals kostet nichts. `paint_m2` der Bauteile bleibt für später.
- **Paletten:** 16 Grundfarben (`paint_sets.base`), Herbst und Retro-Parkdienst aus dem Katalog (gelten mit der Lieferung), Gold ab Turmstufe 5 (`set_stage`).
- Aufwerten und Versetzen behalten den Anstrich, Abbauen nicht. Im Netz prüft der Host Farbe, Reichweite und Vorrat; im Spielstand stehen Farbnamen.
- **Noch offen:** Schablonen (Rang 1: Streifen, Tannen, Sterne, Chevron, Punkte), eigene Farbe per HSV-Rad (ab Rang 2, ohne Neon, Sättigung ≤ 0.8).
- **Noch offen:** Verwitterung: Unbemalte Holzteile verblassen langsam von WoodFresh zu WoodWeathered (Shader-Parameter, 20 Tage). Ein Anstrich stoppt das. Das gibt einen sichtbaren Grund zum Streichen.
- Verkohlte Teile zeigen den Shader-Zustand „charred“ (Farbe → WoodCharred, Risse) bis zur Reparatur.

## Material, Werkzeuge, Kochstelle (Stand 23.12.2026)

Herstellen gibt es nicht mehr (`docs/plan_basebuilding.md`): keine Zwischenprodukte, keine Rezepte, kein Sägebock, keine Werkbank.

**Material:** Holz, Stein, Altmetall, Glas, Farbe, Stoff, Elektronik. Grundteile kosten nur Holz und wenig davon, sonst höchstens zwei Materialien, ausnahmsweise drei. Der Bretterstapel im Wald gibt Holz, die alte Kiste Altmetall, Stoff und Glas (`world.resource_nodes[].loot`: jeder Eintrag einzeln gewürfelt, mindestens etwas) und weiterhin die alten Baupläne.

**Werkzeuge** kommen auf drei Wegen, jedes nur auf einem: Start (Hammer, Pinsel, Taschenlampe), Aufträge (`quests.json → reward.tool`: Axt nach dem zweiten Treppenlauf, Spitzhacke nach der ersten Morgenmeldung) und Anschlagbrett (Bügelsäge, Angelrute, Farbroller, Optik). Ein Werkzeug aus einem Auftrag bekommt jeder im Team, auch wer später beitritt oder die Einführung überspringt.

**Alte Spielstände:** Beim Laden wird 1 Brett zu 1 Holz, 1 Blech zu 2 Altmetall, 1 Kleinteil zu 0.5 Altmetall, je Fundort aufgerundet (`materials.json → legacy`, `Save/SaveMigration.cs`).

**Kochstelle** (`CraftService`, `CookSpot`): am Lagerfeuer (−1.2 / 9.0), steht immer, kostet nichts. E öffnet die Liste, Zifferntaste oder Mausrad wählt. Host-autoritativ: Der Client fragt an, der Host prüft Reichweite und Zutaten im Rucksack. Der Holzofen (`stove_wood`) ist ein zweiter Zugang zur selben Kochstelle (siehe «Möbel mit Funktion» im Baufluss).

**Kochen** (`tuning.json → cook`): Die Rezepte folgen aus `materials.json → food` (`CraftService.CookRecipes`): Nahrung mit `recipe` ergibt 1 Stück aus diesen Zutaten, Rohes mit `cook_to` ohne eigenes Rezept wird 1 zu 1.

| Rezept | Zutaten | Ergebnis | Sättigung |
|---|---|---|---|
| `cook_fish_raw` | 1 roher Fisch | 1 gebratener Fisch | +28 |
| `cook_mushroom_pan` | 3 Pilze | 1 Pilzpfanne | +20 |

Kein Brennstoff, das Feuer muss nicht brennen; nach dem Kochen lodert es bei allen 8 s auf (`cook.flare_s`). Die Kochstelle steht nicht im Spielstand. Log `[Kochen]`. Pfannkuchen (1 Ration + 3 Beeren, `unlock: tape_04`) bleiben weg, bis es Freischaltungen gibt. **Kochzeit** (`CraftService.Cooking.cs`): Die Zutaten gehen beim Start weg, das Ergebnis kommt nach `cook.time_s` (3 s, Echtsekunden, ein Wert für alle Kochrezepte) in den Rucksack des Kochs. Solange gekocht wird oder etwas Fertiges wartet, nimmt die Kochstelle keine zweite Anfrage an; beim Anschauen zeigt sie Gericht und Restzeit. Der Koch muss nicht am Feuer bleiben. Ist er beim Abschluss nicht mehr im Spiel oder sein Rucksack voll, wartet das Gericht an der Kochstelle, und jeder Spieler kann es mit E nehmen. Beendet der Host das Spiel während der Kochzeit oder solange etwas wartet, ist das Gericht weg (nicht im Spielstand). Roher Fisch kommt von der Angelstelle am Weiher (Kap. 04).

> **Offen (User):** (1) Kochen am Lagerfeuer als Dauerlösung, oder nur bis der Holzofen (Möbel `stove_wood`, laut GDD die Kochstelle) gebaut werden kann? (2) Kochen kostet `cook.time_s`; offen bleiben ein Wert für alle Gerichte oder je Rezept, und ob der Koch am Feuer bleiben muss (heute nein). (3) Soll das Feuer zum Kochen brennen müssen oder Holz verbrauchen?

## Möbel & Gemütlichkeit

- Frei platzierbar: Snap 0.25 m (Shift = frei), Rotation 15°-Schritte (Mausrad), Wandmöbel rasten an Wänden.
- Funktionsmöbel: Funkstation (einmalig, reparierbar), Feuerpeiler-Sockel, Kartentisch, Holzofen (kochen), Lagerkisten, Kamerapult.
- **Gemütlichkeit (Wohnlichkeit)** = Σ `comfort` aller Möbel im Turm (Kabinenebene und höher), gedeckelt pro Möbeltyp auf 3 Exemplare (Spam-Schutz). Wirkung: Voraussetzung für Turmstufe 4 (≥ 30) und 5 (≥ 50); die früheren Werte 40 und 80 rechneten mit Wandmöbeln, die noch «kommt später» sind. Ab 40 gibt es +20 % Ausdauer-Regeneration am Morgen, ab 80 +1 Schlaf-Zeitraffer (×7).
- **Eigene Fotos (Stand 23.12.2026, `Photo/PhotoService.cs`, `tuning.photo`):** Fotokamera in der Hand, rechte Maustaste = Sucher, Mausrad = Zoom, linke = Auslösen. Das Bild (ohne HUD, 4:3, 512×384, JPG) geht an den Host in ein **gemeinsames Album** mit 24 Plätzen; ist es voll, fällt das älteste weg, das nirgends hängt. Der Fotograf sieht es kurz als Polaroid und findet es in voller Grösse in `user://photos/`. **Bilderrahmen** und **Grosses Bild** blättern mit `E` durch das Album (neuestes zuerst); ohne eigenes Foto zeigen sie alte, ausgeblichene Abzüge (`tools/textures/gen_old_photos.py`). Das Album liegt beim Spielstand (`photos/`). Das ist ein Social-Media-Hook (Kap. 14).
- **Briefkasten (Stand 23.12.2026, `BuiltPiece.Mail.cs`, `UI/DebugHud.Mail.cs`, `world.json` → `letters`):** Der erste Brief liegt am ersten Tag darin, danach kommt alle zwei Tage einer (`mail.every_days`), zwölf insgesamt. Ist Post da, steht das rote Fähnchen und die Umschläge schauen heraus. `E` öffnet den nächsten Brief auf Papier, weggehen legt ihn zurück; ist alles gelesen, blättert `E` durch die alten. Es schreiben Leute aus dem Tal: das Lager der Zentrale, eine Schulklasse, Wanderer, der Posten gegenüber, die Pöstlerin. Die Briefe geben kein Material, sie erzählen nur, dass man den Turm von unten sieht. Der Host zählt, wie viele gelesen sind (`Flag` des Teils, steht im Spielstand).
- **Fundstück-Regal (Stand 23.12.2026, `World/Curios.cs`, `BuiltPiece.Finds.cs`, `world.json` → `curios`):** hängt anfangs fast leer (Bücher, Kerze, Zapfen, Geweih im Giebel). Acht Fundstücke liegen im Wald: Abes Tasse, Eulenfedern, Schneekugel, Ammonit, Dose mit alten Münzen, Bergkristall, Taschenkompass, geschnitzter Bär. Jedes hat sein eigenes Fach; was die Gruppe findet, steht sofort in jedem Regal. `E` am Regal liest Margits Zettel mit dem Hinweis auf das nächste Stück. Jedes Fundstück gibt 1 Punkt Gemütlichkeit, solange ein Regal steht (`tuning.curios.comfort`).

## Turmstufen (Ziele für den Ausbau)

Stand 22.12.2026 (`Build/TowerRules.cs`, `Build/TowerRepair.cs`, Daten `tower.json → stages` und `cabin`): Alle fünf Stufen sind im Spiel erreichbar. Die Stufe ist eine reine Funktion über das, was steht: erledigte Kern-Stellen (Treppe, Strebe, Dach, Funkstation), die gesetzten Teile (Startteile des Turms, frei Gebautes, Möbel) und der Rang. Jeder Peer rechnet sie aus demselben Stand, über das Netz geht dafür nichts Eigenes.

| Stufe | Name | Bedingungen (vollständig `tower.json`) | Öffnet im Baumenü | Wirkung (Zielbild) |
|---|---|---|---|---|
| 0 | Ruine | – | – | Sicht ×0.6 |
| 1 | Begehbar | Treppenläufe 2 und 3, Stützstrebe, 3 Dielen in der Kabine, Funkstation | Seilgeländer, Hutständer, Topfpflanze | Sicht ×0.8 |
| 2 | Unterschlupf | Dach geflickt · Kabine dicht (rundum Wände, keine kaputt, jedes Fenster verglast oder vernagelt) · 1 Bett im Turm | Blechwand, Metallgeländer | Schlafen im Turm, Sicht ×0.95 |
| 3 | Wachstation | Rang Feuerwächter · 10 verglaste Fenster · Kartentisch · Feuerpeiler-Sockel | Glastür | Sicht ×1.05 |
| 4 | Ausgebaut | Boden von Kabine und Umgang vollständig (43 Zellen) · Geländer rundum · Wohnlichkeit ≥ 30 | Ohrensessel | Sicht ×1.15 |
| 5 | Hauptwache | Rang Oberwächter · 16 verglaste Fenster · Holzofen · 3 Lagermöbel · Wohnlichkeit ≥ 50 | Feuerfeste Truhe | Sicht ×1.25 |

Die Regeln, je Bedingung eine (alle in `TowerRules.NeedOf`, im Selbsttest `SelfTest.Stages.cs` geprüft):

- **Kabine dicht** (`weather_tight_openings`): Vom Treppenloch aus (dort kommt man an, `cabin.hatch_cells`) wird der Raum abgelaufen: alle Zellen, die ohne Wand dazwischen erreichbar sind. Kommt man so bis hinter die Grenze der Ebene (9×9), ist die Kabine offen: Das HUD sagt «Kabine rundum schliessen», ohne Zähler. Sonst zählen die Wandfelder, die den Raum begrenzen: dicht ist eine volle Wand (keine Brüstung), die nicht kaputt ist und in deren Öffnung ein Einsatz sitzt, der nicht kaputt ist. **Vernagelt zählt als dicht.** Böden spielen keine Rolle, Geländer halten nichts ab. Die Regel folgt dem Umbau: Wer eine Wand versetzt (Erker, grössere Kabine), bleibt dicht, solange der Raum wieder geschlossen ist. Die einfachere Regel «jede Aussenkante des 5×5-Felds hat eine Wand» hätte jeden Umbau der Kabine mit einer tieferen Stufe bestraft.
- **Verglast** (`glass_inserts_or_panorama`, `min`): Wandfelder der Kabinenebene mit heiler Wand und heilem Einsatz, in dessen Kosten Glas steht (`cabin.glass_material`), oder eine Wand, die selbst aus Glas ist (Panorama). Vernagelt und kaputt zählen nicht. Start: 3 von 20.
- **Möbel im Turm** (`furniture_tag`, `tag`, `min`): Möbel mit dem Tag über dem Turmfeld (bis zur Grenze der Ebene) und auf Kabinenhöhe oder höher (`cabin.height_slack_m`). Umgang und ein selbst gebautes Obergeschoss zählen mit, das Lager am Turmfuss nicht.
- **Wohnlichkeit** (`comfort`, `min`): Summe `comfort` der Möbel im Turm, je Möbelart höchstens `cabin.comfort_max_per_kind` (3) Exemplare.
- **Boden vollständig** (`deck_floor`): jede Zelle des Kernfelds (7×7) ausser dem Treppenloch hat einen Boden, egal welchen.
- **Geländer rundum** (`railing_closed`): jede Kante eines Bodens der Kabinenebene, hinter der es hinuntergeht (kein Boden, nicht das Treppenloch), hat ein heiles Geländer oder eine Wand. Wer den Umgang erweitert, braucht das Geländer aussen.
- **Rang** (`rank`, `min`): Rang der Gruppe (`EconomyService`), sinkt nie.
- **Kern, Schäden, Geräte** (`core_complete`, `damage_max`, `item_repaired`): wie bisher aus den Reparaturstellen.

**Die Stufe kann wieder sinken.** Wer ein Fenster ausbaut oder das Bett aus dem Turm trägt, senkt sie; das HUD meldet «Turm ist wieder auf Stufe 1: Begehbar», das Log `[Turm] Stufe sinkt auf 1 (fehlt: …)`. Stellt man es wieder hin, steigt sie («wieder erreicht»). **Nichts wird zurückgenommen:** Was eine Stufe im Baumenü geöffnet hat, bleibt offen (es zählt die höchste je erreichte Stufe, `TowerRepair.BestStage`), erledigte Aufträge bleiben erledigt. Ein Auftrag mit dem Ziel «Turmstufe N», der erst später an die Reihe kommt, verlangt die Stufe dann aber wirklich.

Kein Zirkel: Eine Stufe verlangt nur, was vor ihr setzbar ist, ohne Bestellung und ohne Fund (Lint und Selbsttest bauen dafür einen Beispiel-Turm, `TowerRules.DemoPieces`).

Fürs HUD: `TowerRepair.Missing()` (was zur nächsten Stufe fehlt), `TowerRepair.Needs(stufe)` (alle Bedingungen einer Stufe mit Haken), `TowerRepair.NextStage`. Je Eintrag ein Textschlüssel `TOWER_NEED_…` (mit `{0}`, wenn `Arg` gesetzt ist) und `Have`/`Need`; `Need == 1` ist ein Ja/Nein. Überschrift `TOWER_NEED_TITLE`, ganz oben `TOWER_NEED_TOP`.

Noch nicht gebaut: die Wirkungen der Stufen ausser der Sicht (Schlafen im Turm ist schon mit jedem Bett möglich, Innenlager, Patrouille), Seilzug, Dachausguck, Strom und Kameras (alles «kommt später» und darum nicht mehr Bedingung einer Stufe), die Geister-Umrisse.

## Ausrüstungs-Upgrades (Spieler)

Stand (`Items/ToolService.cs`, Knoten `Tools`): Der Host führt den Besitz je Spieler. **Arbeitswerkzeuge** (Spitzhacke, Bügelsäge, Hammer, Pinsel, Farbroller, Angelrute) belegen keinen Platz und werden an der passenden Stelle von selbst benutzt; bei mehreren zählt das beste. Die **Hotbar** hat 6 Plätze (`equipment.json → hotbar_slots`): zuerst die Handgeräte (`hand: true`: Axt, Taschenlampe, Abes Fernglas, Fernglas 8x, Handfunk, Fotokamera), dann die Dinge im Rucksack nach Kennung. Das Gewählte liegt als Modell in der Hand (`SM_Tool_…`, `SM_Item_…`), andere Spieler sehen es. Start: Hammer, Pinsel, Taschenlampe. Weitere Werkzeuge über Aufträge, Lieferung, Konsole `tool <id>` oder `--tools=`. Funktion in der Hand haben bisher Nahrung (essen, Kap. 04) und die Ferngläser (Rechtsklick halten, Kap. 03 und 08). Steuerung: Kap. 08.

Zielbild: Hotbar mit 6 Slots. Optik: Hände → Abes Fernglas (Fund, 4x) → Fernglas 8x mit Strichplatte (Entfernungsring ablesbar) → Spektiv 20x (stationär auf Stativ, auch auf L4). Tragen: 40 → 70 → 100. Bewegung: Wanderschuhe +12 %. Komfort: Handfunk (Alarme unterwegs, Meldung von unterwegs, wenn markiert und Peilung per Kompass), Funkwecker.
