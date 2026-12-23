# 11 · Art & Audio

## Art-Stil & Ambiente

**Leitbild (vom User vorgegeben):** gemütlich, warm, atmosphärisch. **Ambiente ist die wichtigste Zutat.** Die Formen bleiben simpel und leicht verspielt (Richtung RV There Yet?), die Stimmung kommt aus Licht, Dunst und Silhouetten (Richtung klassischer Feuerturm-Illustrationen).

### Turm-Architektur (Zielbild Turmstufe 4)
Schlanker, nach oben verjüngter Holzturm mit X-Streben pro Etage. Darauf eine quadratische Kabine mit **umlaufendem Fensterband**, ein **Zeltdach mit weitem Dachvorsprung**, ein kleiner Kamin und eine Spitze (Blitzableiter/Finial). Darunter ein **umlaufender Balkon** auf Kopfbändern mit **Staketengeländer**, dazu eine Funkantenne und eine Leitung zum Holzmast. Der Turm sieht aus jeder Entfernung als Silhouette sofort wie „Feuerturm“ aus. Das ist das Logo des Spiels.

### Formen
**Reich statt Low-Poly** (User-Auftrag 22.12.2026, Regeln in `docs/art/stil_reich.md`): leicht überzeichnete Formen aus vielen echten Einzelteilen (Bretter, Nägel, Bänder, Seile, Moos, Blumen am Fuss), selbst erzeugte Texturen und gebackene Verschattung in den Vertexfarben (`tools/blender/surfacekit.py`). Gebautes (Holz, Kisten, Blech, Fundamente) bleibt **kantig**: flach schattiert, höchstens 8 mm Fase (User-Feedback 21.12.2026: «alles so KI-mässig abgerundet»; `stylekit.MeshBuilder.box`, `CHAMFER_MAX`). Organisches ist weich: Bäume und Sträucher aus Zweigkarten in drei Entfernungsstufen, Felsen als Findlinge mit Bruchkanten, Fels und Moos zeichnet `boulder.gdshader` ohne Nähte. Werkzeuge und Möbel sind etwas klobiger als in echt (Lesbarkeit in First-Person).

### Licht & Dunst (das Ambiente)
| Tageszeit | Sonne | Himmel (Horizont → Zenit) | Dunst (Luftperspektive) | Stimmung |
|---|---|---|---|---|
| Morgen 06–09 | flach, kühl-gold | Pfirsich → Hellblau | dicht, Nebelbänke in Tälern (Fehl-Rauch!) | frisch, Vogelstimmen |
| Mittag 10–14 | hoch, neutral-warm | Hellblau | gering | aktiv, Sammeln |
| Nachmittag 14–17 | warm | Hellblau → Gelblich | mittel | Wache, Konzentration |
| **Goldene Stunde 17–20** | tief, orange (Farbtemp. ~3000 K) | Apricot → Lavendel | warm, schichtet die Waldkämme hintereinander | **Money Shot**, Wohlgefühl |
| Nacht | Mond kühl-blau, Laternen warm | Tiefblau mit Sternen | kühler Dunst | Ruhe, Glut von Bränden sichtbar |

- **Luftperspektive** ist Pflicht: Jeder Waldkamm wird mit der Entfernung heller und wärmer. Das ergibt die geschichteten Silhouetten, die das Spiel ausmachen. Umgesetzt als **Tiefen-Nebel mit Obergrenze** (Environment `fog_mode` Depth, Beginn und Ende in `assets/env/evening.tres`): `fog_density` ist die grösste Deckkraft am Ende der Sichtweite, damit ferne Ketten ihre Farbe behalten. Farbe und Dichte kommen je Uhrzeit aus `data/daylight.json`. Kein Height-Fog.
- Tannen im Vordergrund werden im Gegenlicht fast zu Silhouetten. Das ist bewusst so gewählt und rahmt den Blick.
- Warmes Innenlicht in der Kabine (Laternen, Ofen-Glühen) ab der Dämmerung, von aussen durch das Fensterband sichtbar. Das ist das „Zuhause“-Gefühl. Umgesetzt ist eine **Petrollampe** in der Kabine (`daylight.json → lamp`, Modell `SM_Prop_OilLantern`): Sie blendet abends ein und morgens aus. Ofen-Glühen und weitere Laternen: noch nicht umgesetzt.
- Wetter verändert die Stimmung stark (Regen auf dem Dach, Gewitter-Wetterleuchten am Horizont, Morgennebel). Stand: umgesetzt (`tuning.weather_look`): Regen mit Ringen und Spritzern am Boden (unter Dächern bleibt es trocken), Nässe, Wind, verzweigte Blitze, Nebel; bei trübem Wetter gehen Lampen und Fenster schon am Tag an.
- **Nasses Holz (23.12.2026, `World/WetSheen.cs`, `weather_look.sheen`):** Solange es draussen nass ist, liegt auf Dächern, Aussenseiten der Wände, Zäunen, Wegen, Türstufen und dem Turmgerüst ein dunkler, glänzender Überzug mit Rinnsalen. Was unter einem Dach oder drinnen ist, bleibt trocken.
- Postprocessing: AgX, sanfter Bloom (Glut, Laternen, Sonne), leichte Vignette. Die Farben pro Tageszeit stehen als Stützstellen in `data/daylight.json` (nicht als Kurven in `palette.json`).

**Umsetzung (Stand 21.12.2026):** `World/DayLight.cs` mischt die Stützstellen aus `data/daylight.json` linear über die Uhrzeit (zyklisch über Mitternacht) und führt Sonne, Umgebungslicht, Nebel, Himmel, Bergketten, Lampe und Glühwürmchen nach. Die Stützstelle 19:00 entspricht dem abgenommenen Abend-Look (`evening.tres`, gilt auch fürs Menü).
- **Himmel:** Shader `assets/shaders/sky_stylized.gdshader` mit Verlauf Horizont → Zenit, Wolken (Decke, Massstab und Drift je Spielstunde aus `daylight.json → clouds`), Sonnen- bzw. Mondscheibe und Sternen.
- **Backdrop:** drei gestaffelte ferne Bergketten als Ringe rund um die Karte (`World/Backdrop.cs`, Shader `backdrop.gdshader`, Form in `daylight.json → backdrop`). Jede Kette weiter hinten ist höher und nimmt mehr Horizontfarbe an.
- **Streuung (Scatter):** `World/Scatter.cs` streut als MultiMesh billige Fern-Tannen über das Gelände ausserhalb der Kernkarte sowie Bodenbewuchs im Kern (Farne, Blumen, Pilze, Stümpfe, liegende Stämme, Birken, tote Stämme, Kiefern, Eichen) und seit dem Abend des 21.12.2026 den Unterwuchs (Jungtannen, Wiesen- und Waldblumen, Reisig, bemooste Findlinge, Beerensträucher als Dekor). Schichten in `tuning.json → scatter`, Bodenart aus der Splat-Karte, fester Startwert. Kollision haben nur Schichten mit `collide` (Kap. 12).
- **Glühwürmchen:** kleine Schwärme über der Lichtung, solange die Lampe brennt (`daylight.json → fireflies`); dicht vor der Kamera ausgeblendet (`firefly.gdshader`).
- **Tageslicht durch Fenster** (23.12.2026, `Build/BuildService.Daylight.cs`, `build.daylight`): Jedes verglaste Fenster hellt seinen geschlossenen Raum von der Scheibe her auf, wärmer und stärker bei direkter Sonne. Steht die Sonne auf dieser Seite, sieht man den Strahl im Raum (`sun_shaft.gdshader`), auch in der Turmkabine. Nachts und bei trübem Wetter schwach oder aus. Kosten in der Kabine unter 0.1 ms (`--perf-off=daylight`).
- **Schatten:** Umgebungslicht mit weniger Himmelsanteil (`ambient_sky_contribution` 0.12, `ambient_cool` 0.42), damit Stein und Holz im Schatten ihre Farbe behalten. Matte Oberflächen spiegeln den Himmel kaum (`metallic_specular` nach Rauheit in `tools/textures/gen_materials.py`), sonst liegt auf allem ein graublauer Schleier.
- **Lagerplatz:** Feuerstelle mit Flammen, Funken, flackerndem Licht und drei Sitzstämmen beim Turm (`World/Camp.cs`, Werte in `tuning.json → camp`). Das Feuer brennt, solange die Lampe brennt. Reine Stimmung, noch ohne Spielfunktion.
- **Rauch und Tageslicht:** `DayLight` setzt die globalen Shader-Werte `day_tint`, `day_haze`, `day_sun_dir`; der Rauch-Shader färbt sich damit nachts bläulich-dunkel (`daylight.json → unlit_night_tint`).
- **Wind:** Tannen, Kiefer, Eiche, Birke, Busch, Gras, Farne, Jungtannen, Blumen, Beerenstrauch und Schilf wiegen sich (`World/Wind.cs`, Shader `vegetation_wind.gdshader`, Werte `tuning.json → wind`). Der Fuss steht, die Auslenkung wächst zur Spitze; Böen wandern in Windrichtung. Felsen, Stümpfe und Pilze bleiben still. Stärke und Tempo sind geschätzt und nur über zwei Standbilder geprüft.
- **Weiher:** kleine Wasserfläche in der Mulde der Strassenkehre (`World/Pond.cs`, Shader `pond_water.gdshader`, Werte `tuning.json → pond`): Farbe nach Tiefe, heller Ufersaum, Glanzflecken; Schilf, Seerosen und Ufersteine am Rand. Ohne Kollision und ohne Wasserton.
- Bach und See aus Kap. 06 stehen (`World/Brook.cs`, `World/FarLand.cs`), der Bach hat einen eigenen Ton.
- Offen: Tiere, Wolkenschatten, Abnahme der Klänge durch den User (siehe `NEXT_TODO.md`).

### Eigenständigkeit
Wir lassen uns von der klassischen Feuerturm-Bildsprache inspirieren, die viele Illustrationen und Spiele teilen. Wir übernehmen aber **keine bestehende Key-Art, Komposition oder Markenpalette**. Eigene Palette: Scheunenrot und Creme am Turm, Tannengrün, Apricot-Himmel, Lavendel. Das ist wichtig für die Rechte und für die Wiedererkennung auf Social Media.

### Lesbarkeit
Rauch ist das wichtigste Objekt. Kein anderes Element darf so aussehen (keine grauen Wolkenbänder in Horizonthöhe, keine weissen Vogelschwärme in Fernhöhe). Ausnahme: Morgennebel und Staub als absichtlicher Fehl-Rauch (Kap. 03).

## Pipeline (Standard, übernommen)

- Modelle prozedural in Blender via Python: `tools/blender/stylekit.py` (kantige Boxen mit schmaler Fase, Kegel, facettierte Klumpen, Balken) + `data/palette.json` → Material `PAL_<Name>`. Modellfunktionen in `assets_style.py` (Turm, Kiste, Pickup, Tannen, Felsen), `assets_nature.py` (Natur-Kleinmodelle) und `assets_camp.py` (Lager-Requisiten, Sammelstellen); Export als `.glb` nach `godot/assets/models/` über `export_godot_assets.py`, `export_nature.py`, `export_camp.py`.
- **Blender auf dem Windows-Rechner:** installiert und benutzt ist Blender 5.2, immer als `blender.exe --background --python <skript>` über `tools/test/hidden_run.py` (kein Fenster); das Skript `tools/blender/run_blender.sh <skript.py> [argumente]` erledigt beides und gibt das Log aus. Das Python-Modul `bpy` per pip ist dort nicht eingerichtet (frühere Linux-Sessions liefen damit). Ablauf: `docs/workflows/neues_modell.md`.
- Konventionen: Meter, Z-up, Front −Y (Godot +Z), Pivot Boden-Mitte (Bauteile: Pivot = Slot-Ursprung, Wände: Kantenmitte unten), Namen `SM_<Kat>_<Name>` / `SK_<Kat>_<Name>`, Kollision `-colonly`.
- **Validator** `tools/blender/validate_models.py`: T1–T7, S1, S2 (siehe Standard) + Turntable (4 Ansichten) + Kontaktbogen + Report. Er prüft die ausgelieferten `.glb` in `godot/assets/models/`; Aufruf `tools/blender/run_blender.sh tools/blender/validate_models.py`, Report in `art/style_scene/validation/report.md`.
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
**Startlager (23.12.2026, `Camp.cs`, `Camp.Tent.cs`, `assets_tent.py`):** Das Feldbett steht in einem Wandzelt aus Segeltuch auf Birkenstangen, Eingang zum Feuer. Dazu Tisch mit Karotuch, Holzplatz mit Scheiterbeige und Hackklotz, Laternenpfosten. Alle Stücke stehen in `tuning.camp` (`tent`, `gear`: Lage, Kollision, Licht). Die Laternen brennen wie die übrigen Lampen abends und bei trübem Wetter, das Zelttuch glimmt dann schwach mit. Die festgetretene Erde sind Aufkleber (Decals, `camp.ground`), die nur die Gelände-Ebene treffen. Büsche und Grasbüschel weichen den Kreisen in `scatter.clearings` (`tint.low_growth`).

**Materialplatz (23.12.2026, `Items/StockPiles.cs`, `assets_store.py`):** Die feste Lagerkiste steht in einem offenen Schuppen. Je angefangene `per` Stück eines Materials erscheint dort der nächste Stapel (`storage.piles`), jeder Peer rechnet das aus dem gemeinsamen Bestand. Eingelagert wird überall am Schuppen, der Host prüft die Reichweite (`storage.shed_reach_m`).

**Möbel:** ★ Feldbett · ★ Funkstation (kaputt/repariert) · ★ Kartentisch · ★ Feuerpeiler + Sockel · ★ Holzofen · ★ Lagerkiste · ★ Werkbank · ★ Kassettenrekorder · ○ Rest gemäss `furniture.json`.
**Requisiten:** ★ Lieferkiste (Oliv mit Stencil) · ★ Lastnetz · ★ Abes Fernglas · ★ Hammer · ★ Axt · ★ Pinsel · ★ Taschenlampe · ★ Kassette · ○ Spektiv · ○ Kamera (Wald) · ○ Solarpanel.
**Fahrzeuge:** ★ Helikopter (simpel, Rotor animiert) · ○ Abes Pickup (Zustände: kaputt unter Plane / repariert, Lack PAINT_A/B, M3) · ○ Patrouillenflugzeug · ○ Löschflugzeug · ○ Lasterwrack.
**Figuren:** ★ Spielfigur `SM_Char_Ranger` (Stand 21.12.2026, User-Entscheid: jetzt und ohne Referenzbilder; ersetzt die Kapsel): Waldbrand-Wächter, 1.75 m mit Hut, leicht gedrungen mit etwas grossem Kopf, flach schattiert, Gesicht nur zwei Punkte. Feldhemd (`PAINT_A`), Halstuch und Hutband (`PAINT_B`), Hose, Stiefel, Krempenhut, Rucksack mit Deckenrolle; frei erfunden, kein fremdes Abzeichen. Darüber eine Weste mit Taschen (Stand 23.12.2026). **Keine Armature:** dreizehn starre Teile in einer `.glb` (Hips, Torso, Head, Hat, Backpack, je Seite Arm, Forearm, Leg, Shin; Pivot am Gelenk, leerer Knoten `HandR` = Griffpunkt), rund 26 000 Dreiecke. `PlayerAvatar.cs` bewegt sie per Code (Schritt aus dem Tempo, Arme gegengleich, Hüfte senkt sich bis die Füsse aufsetzen, Atmen im Stehen, Kopf folgt dem Blick, Werkzeug in der rechten Hand) und färbt je Spieler nach `player.avatar_colors`; Werte in `tuning.json` → `avatar`. Der eigene Spieler sieht nur seinen Schatten. Quelle `tools/blender/assets_character.py`, Export und Prüfbilder `export_character.py --shots=…`, im Spiel ansehen mit `--avatar-preview`. Knie und Ellbogen beugen sich beim Gehen, Sitzen und Zuschlagen. ★ Reh `SM_Fauna_Deer` und Feldhase `SM_Fauna_Hare` nach demselben Prinzip (`assets_wildlife.py`), mit eigener Felltextur `fur`. ○ Nachbar (gross, zottelig, freundlich, eigene Formsprache, **kein** Abbild bekannter Kryptid-Figuren aus Film/Spiel) · ○ Bär, Eichhörnchen.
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
