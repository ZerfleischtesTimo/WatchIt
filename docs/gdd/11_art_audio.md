# 11 · Art & Audio

## Art-Stil

**Referenz:** Gefühl wie RV There Yet?: simpel, farbig, warm, leicht comichaft. Wir kopieren keine Assets oder Formen. Konkret für Smoke Spotters:
- **Formen:** Gerundete, leicht überzeichnete Grundkörper (gefaste Kanten 2–4 cm, keine messerscharfen Kanten). Bäume als **gestufte, facettierte Kegel** (3–4 Etagen), Felsen als facettierte Klumpen. Werkzeuge und Möbel etwas grösser und klobiger als real (Lesbarkeit aus First-Person).
- **Material:** Nur Palettenfarben (`PAL_*`), keine Texturen für Grundfarben. Variation durch Vertex-Farbe (±6 % Helligkeit) und Shader-Parameter (Verwitterung, verkohlt, nass).
- **Licht:** Starke Tageszeit-Stimmung (goldene Stunde 17–20 Uhr ist der „Money Shot“ für Clips), weiches Ambient-Occlusion (SSAO), Nebel mit Höhenabfall für die Tiefe (Ringe Fern werden blau-dunstig). Rauch hebt sich in hellem Grau ab.
- **Lesbarkeit:** Rauch ist das wichtigste Objekt im Spiel. Kein anderes Element darf so aussehen (keine grauen Wolkenbänder in Horizonthöhe, keine weissen Vogelschwärme in Fernhöhe).
- **Postprocessing:** Tonemapping AgX (Godot 4.8), leichte Sättigung +5 %, sanfter Bloom nur für Glut/Laternen.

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

**Umgebung:** ★ Kiefer (3 Varianten) · ★ Tanne (2) · ○ Laubbaum (2) · ★ Felsen (4) · ★ Asthaufen · ★ umgestürzter Baum · ★ Lose Steine · ★ Felsbrocken · ★ Beerenstrauch · ○ Pilze · ★ Gras-Büschel (MultiMesh) · ○ Blumen · ★ verbrannter Baum · ○ Riesenbaum (Hain) · ○ Leuchtpilz.
**Turm (Kernteile):** ★ Turmbein (4 Stützen, fest) · ★ Stützstrebe (intakt/kaputt) · ★ Treppenlauf (intakt/kaputt) · ★ Plattformträger · ★ Kabinenpfosten · ★ Dachstuhl · ★ Antennenmast · ★ Schutt-Set (5).
**Bauteile:** ★ alle Varianten Wände/Böden/Geländer/Treppen aus `buildparts.json` mit Status M2 = Basisvariante pro Kategorie, ○ übrige Varianten.
**Möbel:** ★ Feldbett · ★ Funkstation (kaputt/repariert) · ★ Kartentisch · ★ Feuerpeiler + Sockel · ★ Holzofen · ★ Lagerkiste · ★ Sägebock · ★ Werkbank · ★ Kassettenrekorder · ○ Rest gemäss `furniture.json`.
**Requisiten:** ★ Lieferkiste (Oliv mit Stencil) · ★ Lastnetz · ★ Abes Fernglas · ★ Hammer · ★ Axt · ★ Pinsel · ★ Taschenlampe · ★ Kassette · ○ Spektiv · ○ Kamera (Wald) · ○ Solarpanel.
**Fahrzeuge:** ★ Helikopter (simpel, Rotor animiert) · ○ Patrouillenflugzeug · ○ Löschflugzeug · ○ Lasterwrack.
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
