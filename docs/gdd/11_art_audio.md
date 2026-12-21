# 11 · Art & Audio

## Art-Stil & Ambiente

**Leitbild (vom User vorgegeben):** gemütlich, warm, atmosphärisch. **Ambiente ist die wichtigste Zutat.** Die Formen bleiben simpel und leicht verspielt (Richtung RV There Yet?), die Stimmung kommt aus Licht, Dunst und Silhouetten (Richtung klassischer Feuerturm-Illustrationen).

### Turm-Architektur (Zielbild Turmstufe 4)
Schlanker, nach oben verjüngter Holzturm mit X-Streben pro Etage. Darauf eine quadratische Kabine mit **umlaufendem Fensterband**, ein **Zeltdach mit weitem Dachvorsprung**, ein kleiner Kamin und eine Spitze (Blitzableiter/Finial). Darunter ein **umlaufender Balkon** auf Kopfbändern mit **Staketengeländer**, dazu eine Funkantenne und eine Leitung zum Holzmast. Der Turm sieht aus jeder Entfernung als Silhouette sofort wie „Feuerturm“ aus. Das ist das Logo des Spiels.

### Formen
Gerundete, leicht überzeichnete Grundkörper (Fasen 1–4 cm). Tannen als **gestufte Kegel**. Felsen als facettierte Klumpen, Büsche als weiche Klumpen. Werkzeuge und Möbel sind etwas klobiger als in echt (Lesbarkeit in First-Person). Vergleich der Vegetations-Stile: `art/style_scene/variants/` (facettiert, weich, rundlich). **Entscheid offen beim User.**

### Licht & Dunst (das Ambiente)
| Tageszeit | Sonne | Himmel (Horizont → Zenit) | Dunst (Luftperspektive) | Stimmung |
|---|---|---|---|---|
| Morgen 06–09 | flach, kühl-gold | Pfirsich → Hellblau | dicht, Nebelbänke in Tälern (Fehl-Rauch!) | frisch, Vogelstimmen |
| Mittag 10–14 | hoch, neutral-warm | Hellblau | gering | aktiv, Sammeln |
| Nachmittag 14–17 | warm | Hellblau → Gelblich | mittel | Wache, Konzentration |
| **Goldene Stunde 17–20** | tief, orange (Farbtemp. ~3000 K) | Apricot → Lavendel | warm, schichtet die Waldkämme hintereinander | **Money Shot**, Wohlgefühl |
| Nacht | Mond kühl-blau, Laternen warm | Tiefblau mit Sternen | kühler Dunst | Ruhe, Glut von Bränden sichtbar |

- **Luftperspektive** ist Pflicht: Jeder Waldkamm wird mit der Entfernung heller und wärmer (Godot: Depth-Fog + Height-Fog, Farbe aus Tageszeit-Kurve). Das ergibt die geschichteten Silhouetten, die das Spiel ausmachen.
- Tannen im Vordergrund werden im Gegenlicht fast zu Silhouetten. Das ist bewusst so gewählt und rahmt den Blick.
- Warmes Innenlicht in der Kabine (Laternen, Ofen-Glühen) ab der Dämmerung, von aussen durch das Fensterband sichtbar. Das ist das „Zuhause“-Gefühl.
- Wetter verändert die Stimmung stark (Regen auf dem Dach, Gewitter-Wetterleuchten am Horizont, Morgennebel).
- Postprocessing: AgX, sanfter Bloom (Glut, Laternen, Sonne), leichte Vignette, Farbkurve pro Tageszeit (`data/palette.json` erhält in M2 `time_of_day`-Kurven).

### Eigenständigkeit
Wir lassen uns von der klassischen Feuerturm-Bildsprache inspirieren, die viele Illustrationen und Spiele teilen. Wir übernehmen aber **keine bestehende Key-Art, Komposition oder Markenpalette**. Eigene Palette: Scheunenrot und Creme am Turm, Tannengrün, Apricot-Himmel, Lavendel. Das ist wichtig für die Rechte und für die Wiedererkennung auf Social Media.

### Lesbarkeit
Rauch ist das wichtigste Objekt. Kein anderes Element darf so aussehen (keine grauen Wolkenbänder in Horizonthöhe, keine weissen Vogelschwärme in Fernhöhe). Ausnahme: Morgennebel und Staub als absichtlicher Fehl-Rauch (Kap. 03).

## Pipeline (Standard, übernommen)

- Modelle prozedural in Blender via Python (`bpy` 5.3.x): `tools/blender/stylekit.py` (gerundete Boxen, Lathe, Kegel-Etagen, facettierte Klumpen, Bretter-Strips, Rahmen, Boolean-Öffnungen) + `data/palette.json` → Material `PAL_<Name>`. Pro Asset `.blend` + `.glb` im Repo.
- Konventionen: Meter, Z-up, Front −Y (Godot +Z), Pivot Boden-Mitte (Bauteile: Pivot = Slot-Ursprung, Wände: Kantenmitte unten), Namen `SM_<Kat>_<Name>` / `SK_<Kat>_<Name>`, Kollision `-colonly`.
- **Validator** `tools/blender/validate_models.py`: T1–T7, S1, S2 (siehe Standard) + Turntable (4 Ansichten) + Kontaktbogen + Report.
- **Detail-Regeln D1–D8** vor jeder Abgabe.
- **Anmal-Slots:** Jedes anmalbare Teil hat die Materialslots `PAINT_A` / `PAINT_B` (Basisfarbe aus Palette, im Spiel per `ShaderMaterial`-Parameter überschrieben). Die restlichen Slots sind feste Palettenmaterialien (Metallbeschläge, Glas).

### Tri-Budgets

| Klasse | Tris (max) | Beispiele |
|---|---|---|
| Bauteil (Wand, Boden, Geländer) | 300 | viele Instanzen, MultiMesh wo möglich |
| Bauteil komplex (Treppe, Dach, Fenster) | 1 200 | |
| Möbel | 800 | |
| Werkzeug (First-Person) | 1 500 | nah an der Kamera |
| Requisite (Kiste, Funk) | 1 000 | |
| Baum (LOD0 / LOD1 / Impostor) | 600 / 150 / 2 | tausende Instanzen |
| Fels | 300 | |
| Figur | 6 000 | |
| Helikopter | 4 000 | |

## Asset-Liste (★ = für Playtest M2 nötig, ○ = später)

**Umgebung:** ★ Tanne (3 Varianten, dicht) · ★ Kiefer (2) · ★ Busch/Unterholz (3) · ★ Farn · ★ Baum-Impostor-Karten · ★ Strommast + Leitung · ★ Kuppen-Felsnasen · ○ Laubbaum (2) · ★ Felsen (4) · ★ Asthaufen · ★ umgestürzter Baum · ★ Lose Steine · ★ Felsbrocken · ★ Beerenstrauch · ○ Pilze · ★ Gras-Büschel (MultiMesh) · ○ Blumen · ★ verbrannter Baum · ○ Riesenbaum (Hain) · ○ Leuchtpilz.
**Turm (Kernteile):** ★ Turmgerüst (intakt/heruntergekommen) · ★ Stützstrebe (intakt/kaputt) · ★ Treppenlauf (intakt/heruntergekommen, 2 Varianten) · ★ Zeltdach (intakt/mit Löchern) · ★ Fensterband-Wand (intakt/beschädigt) · ★ Sprossenfenster (intakt/zerbrochen) · ★ Vernagelte Bretter · ★ Plattformträger · ★ Kabinenpfosten · ★ Dachstuhl · ★ Antennenmast · ★ Schutt-Set (5).
**Bauteile:** ★ alle Varianten Wände/Böden/Geländer/Treppen aus `buildparts.json` mit Status M2 = Basisvariante pro Kategorie, ○ übrige Varianten.
**Möbel:** ★ Feldbett · ★ Funkstation (kaputt/repariert) · ★ Kartentisch · ★ Feuerpeiler + Sockel · ★ Holzofen · ★ Lagerkiste · ★ Sägebock · ★ Werkbank · ★ Kassettenrekorder · ○ Rest gemäss `furniture.json`.
**Requisiten:** ★ Lieferkiste (Oliv mit Stencil) · ★ Lastnetz · ★ Abes Fernglas · ★ Hammer · ★ Axt · ★ Pinsel · ★ Taschenlampe · ★ Kassette · ○ Spektiv · ○ Kamera (Wald) · ○ Solarpanel.
**Fahrzeuge:** ★ Helikopter (simpel, Rotor animiert) · ○ Abes Pickup (Zustände: kaputt unter Plane / repariert, Lack PAINT_A/B, M3) · ○ Patrouillenflugzeug · ○ Löschflugzeug · ○ Lasterwrack.
**Figuren:** ★ Spielfigur-Platzhalter (Kapsel + Hut). Erst nach **2–3 Referenzbildern vom User** wird **eine** Figur (Subdivision-Cage) modelliert und abgenommen. ○ Nachbar (gross, zottelig, freundlich, eigene Formsprache, **kein** Abbild bekannter Kryptid-Figuren aus Film/Spiel) · ○ Reh, Vögel, Bär, Eichhörnchen.
**Effekte:** ★ Rauch (4 Stufen, GPU-Partikel + Billboard-Impostor für Ring Fern) · ★ Glut · ○ Funkenflug · ○ Löschflugzeug-Wasser · ★ Hammer-Staub · ★ Farbspritzer.

## Animationen (gemeinsames Rig `SK_Char_Ranger`)

| Animation | Länge | Loop | Notiz |
|---|---|---|---|
| Idle | 2.0 s | ja | Atmen, leichtes Gewicht-Verlagern |
| Walk / Run / Crouch-Walk | 1.0 / 0.7 / 1.2 s | ja | In-Place, Fusskontakt-Marker |
| Jump (Start/Loop/Land) | 0.25/0.5/0.3 s | Loop nur Mitte | |
| Carry Idle / Carry Walk | 2.0 / 1.1 s | ja | 2-Hand-Pose |
| Ladder Climb | 1.0 s | ja | |
| Hammer Strike | 0.6 s | nein | First-Person-Arme separat |
| Chop / Pick | 0.8 s | nein | |
| Paint Stroke | 0.9 s | ja | |
| Binoculars Raise / Hold | 0.4 s / 2 s | Hold ja | |
| Radio Talk | 1.5 s | ja | Hand am Ohr / Funk vor Mund |
| Sleep (Lie) | 3.0 s | ja | |
| Faint (Collapse) | 1.2 s | nein | sanft, kein Schmerz |
| Wave / Point / Cheer | 1.0 s | nein | Emotes (Clip-Material) |
First-Person-Arme (`SK_Char_Arms`) haben eigene Clips für alle Werkzeug-Aktionen. Validator: Loop-Schluss, In-Place-Root, Fusskontakt, Namen/Längen, Preview-Render.

## Audio

| Bereich | Inhalt |
|---|---|
| **Musik** | Akustisch-folkig: Fingerpicking-Gitarre, Banjo leise, Mundharmonika-Akzent, Pump-Orgel am Abend. Adaptiv: Morgen (leicht), Nachmittag (ruhig, wach), Brand entdeckt (Spannungsschicht: tiefe Streicher + Puls, bis gemeldet), Nacht (Stille + einzelne Gitarrentöne). Kein Dauerloop, Musik in Phrasen mit Pausen (Ambience trägt). |
| **Ambience** | Wind in Kiefern (Höhe abhängig: oben stärker), Vögel (Tag), Grillen/Eule (Nacht), Bach, Regen auf Dach (je nach Dachmaterial anders: Blech laut, Schindel weich). |
| **Funk** | Bandpass 300–3000 Hz, Rauschen, Squelch-Klick am Anfang/Ende. Zentrale-Stimme (1 Sprecherin, EN, DE untertitelt), ca. 250 Zeilen. |
| **Kassetten** | Abe (1 älterer Sprecher, EN), Bandrauschen, Klick beim Einlegen, Bandsalat-Gag bei Kassette 10 (repariert sich nach Bleistift-Drehen). |
| **SFX** | Hämmern (Holz/Metall), Sägen, Pinsel (nass), Schritte (Erde, Holz, Gitter, Stein), Glocke, Helikopter (Doppler), Stempel-„Klonk“, Papier (UI), Feuerpeiler-Ring (Klickrastung jede 1°). |
| **Lizenzen** | Nur CC0 / eigene Aufnahmen / gekaufte Lizenzen mit Steam-Verkaufsrecht. Jede Datei in `CREDITS.md`. |
