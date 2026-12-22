# Modell-Durchsicht 22.12.2026: Sammelstellen, Blumen, Ufer, Stämme

Anlass: Der Hauptagent hat den Stand f281a08 durchgespielt. Befunde: abbaubare Brocken und Stämme sehen aus wie Deko, Blumen wie weisse Papier-Rauten, das Weiherufer ist kahl, die Tannenstämme wirken im Wald wie glatte, orange-braune Säulen.

Bilder in `art/review/2026-12-22/` (Blender, EEVEE, neutrales Licht; **nichts davon in der Engine geprüft**):
`Bogen_vorher_*.png`, `Bogen_d1_*.png` bis `Bogen_d3_*.png` (Durchgänge), `Bogen_nachher_*.png`, `Vergleich_Sammelstellen.png`, `Vergleich_Blumen.png`, `Vergleich_Stammfuss.png`. Neu in `render_review.py`: Ansicht `_e` bei Bäumen (Stammfuss aus Augenhöhe, 3 m Abstand).

## Neu

| Modell | Dreiecke / Budget | Masse (m) | Inhalt |
|---|---|---|---|
| `SM_Res_Boulder` | 518 / 640 | 1.30 × 1.20 × 0.90 | Brocken mit zwei hellen Quarzadern, ein Teil an der Ader verrutscht, niedriger Block daneben, sechs lose Stücke (zwei aus Quarz) |
| `SM_Res_FallenTree` | 436 / 520 | 2.46 × 0.86 × 0.75 | Wurzelteller mit abgerissenen Wurzeln, Axtkerbe mit Spänen, gesägtes Ende mit Jahresringen, drei Aststummel, Moos |
| `SM_Env_ReedClump` | 172 / 200 | 1.66 × 1.08 × 2.32 (0.4 unter Wasser) | Schilfinsel aus drei Büschen, Pivot = Wasserspiegel |
| `SM_Env_ShoreStonesA` / `B` | 234 / 260, 206 / 230 | 1.34 × 0.68 × 0.29, 0.97 × 0.80 × 0.26 | flache, runde Kiesel, reichen 0.12 m unter den Pivot |
| `SM_Env_MushroomRing` | 140 / 150 | 0.92 × 0.84 × 0.13 | Hexenring aus neun hellen Pilzen |
| `SM_Env_FlowersC` | 160 / 170 | 0.46 × 0.45 × 0.49 | Mohn-Gruppe |

Quelle: `tools/blender/assets_deco.py`, Export `tools/blender/export_deco.py` (`--dry`, `--only=`). `SM_Env_FlowersC` steht in `assets_under.py`.
`data/tuning.json`: `interact.node_placeholder.boulder.model` = `SM_Res_Boulder` (Grösse unverändert 1.3 × 0.9 × 1.2), `fallen_tree.model` = `SM_Res_FallenTree`, Grösse 2.4 × 0.6 × 0.7.

## Überarbeitet

| Modell | Dreiecke vorher → nachher (Budget) | Was |
|---|---|---|
| `SM_Env_FlowerPatchA/B/C` | 58 / 56 / 58 → 154 / 120 / 130 (160 / 130 / 160) | Blüten mit einzelnen, gefalteten Blättern und farbiger Mitte (`assets_nature._bloom`), Blattrosette. A Margeriten und Hahnenfuss, B Mohn, C Storchschnabel und Hahnenfuss |
| `SM_Env_FlowersA/B` | 70 / 68 → 192 / 176 (200) | dasselbe, grösser. A weiss/gelb, B violett/gelb |
| `SM_Env_FernA/B` | 120 → 168 (170) | neun statt sechs Wedel, zweite Reihe füllt die Mitte; A jetzt 0.54 m hoch |
| `SM_Env_StumpA` | 170 → 284 (300) | Jahresringe (vier Ringe hell/dunkel), drei Moospolster |
| `SM_Env_LilyPads` | 80 → 134 (140) | Blüte aus zwei Blattkränzen mit gelber Mitte, Knospe mit Kelch |
| `SM_Env_FirA/B/C` | 542 / 638 / 346 → 640 / 732 / 428 (800 / 900 / 700) | Stamm: Wurzelanlauf mit drei Wurzeln, Knick auf halber Höhe, dunkle Borkenstreifen (`PAL_WoodCharred`), Aststummel mit Knick und stumpfem Ende (A 4, B 4, C 3). Krone, Höhe und Pivot unverändert |

Tannen: Der Stammfuss reicht neu 0.18 m unter den Pivot (`assets_style.TRUNK_SINK`), damit am Hang die Talseite nicht schwebt. Der Validator führt die drei Tannen darum mit Pivot-Art «sunk». Die Tannen haben neu fünf statt vier Materialien.

Nicht angefasst: `SM_Env_BirchA` (Stamm mit Bändern und dunklem Fuss ist in Ordnung), `SM_Env_FirFar`, `SM_Env_LogA`, `SM_Env_RockA/B`, `SM_Env_ReedsA/B`, `SM_Env_PondStones`.

## Was noch schwach ist

- Alles nur in Blender gesehen. Offen in der Engine: Stammfarbe unter warmem Licht und `tint`, Blumen im dichten Gras, Kiesel und Schilfinsel am Ufer.
- Stammfarbe: Die Palette hat zwischen `Bark` und `WoodCharred` keinen Ton. Falls die Stämme im Spiel weiter orange wirken, hilft ein dunklerer, weniger gesättigter `Bark` in `palette.json` mehr als weitere Geometrie.
- Brocken: Die Adern sind flächenbündige Streifen; aus der Ferne trägt vor allem der Hell-Dunkel-Kontrast.
- Stumpf: Die Moospolster sind kantige Fünfecke und wirken aus der Nähe etwas aufgesetzt.
- Die Blumen im Gras-System (`GrassField.BuildFlowerMesh`) sind weiterhin flache Dreiecke; das ist C# und gehört nicht zu diesem Paket.
- Dreieckszahlen der gestreuten Blumen und Farne sind gestiegen (Blumen rund 2.5-fach, Farne 1.4-fach). Leistung im Spiel prüfen.

## Nachtrag 22.12.2026 (b): Tannenfuss, Borke, Strunk, Axtkerbe

Anlass: Engine-Bild des Hauptagenten (Kacheln «Wald», «Weiher», «Waldrand»). Die Wurzeln der Tannen lagen als lange, flache, spitze Zacken auf dem Boden, die dunklen Borkenstreifen wirkten als grosse schwarze Flächen am Stamm.

Bilder in `art/review/2026-12-22b/` (Blender, EEVEE, neutrales Licht; **nicht in der Engine geprüft**): `Vergleich_Stammfuss.png`, `Vergleich_Totholz.png`, `Bogen_vorher_*.png`, `Bogen_d1_*.png`, `Bogen_d2_*.png`, `Bogen_nachher_Tannen.png`. `render_review.py`: Ansicht `_e` jetzt aus 1.6 m Höhe und 3.5 m Abstand, neu `_f` (dasselbe von der anderen Seite).

| Modell | Dreiecke vorher → nachher (Budget) | Materialien | Was |
|---|---|---|---|
| `SM_Env_FirA` | 640 → 696 (800) | 5 → 4 | siehe unten |
| `SM_Env_FirB` | 732 → 774 (900) | 5 → 4 | |
| `SM_Env_FirC` | 428 → 458 (700) | 5 → 4 | |
| `SM_Env_StumpA` | 284 → 258 (300) | 4 | Moos läuft als dünne Haut von der Sägefläche über die Kante die Rinde hinunter (`assets_nature._moss_drape`, Rand 7 mm, Mitte 22 mm über der Oberfläche) statt drei aufgesetzter Kissen; Wurzelenden etwas stumpfer |
| `SM_Res_FallenTree` | 436 → 436 (520) | 6 | Axtkerbe als V aus zwei ebenen Schnittflächen (flach / steil), rund 45 % tief, von oben linsenförmig; vorher ein heller Block. Moospolster flacher. Aussenmasse unverändert 2.46 × 0.86 × 0.75 |

Tannen (`assets_style._bark_trunk`, `_stub`):

- **Wurzelanlauf ist der Stamm selbst:** Radius im Boden 1.5-fach, an der Bodenlinie 1.36-fach, 0.22 m darüber 1.12-fach (`TRUNK_FLARE`), 7 Ecken (C: 6).
- **Wurzelrücken** (A und B vier, C drei, je 10 Dreiecke): Keil mit dreieckigem Querschnitt und Grat, setzt 0.4 bis 0.6 m hoch am Stamm an, reicht an der Bodenlinie 0.26 bis 0.36 m über den Stammfuss hinaus (`ROOT_REACH`) und taucht stumpf ab. Die Grundfläche liegt `TRUNK_SINK` unter dem Boden, der Rücken ist an der Bodenlinie also noch breit. Vorher: flache Dreiecke bis 1 m weit, Spitze auf Bodenhöhe.
- **Borke ohne zweites Material:** `PAL_WoodCharred` ist aus den Tannen ganz raus (auch an den Stummel-Enden). Dafür im kahlen Stamm etwa alle 0.85 m ein Ring (`TRUNK_STEP`), jeder um eine halbe Feldbreite gegen den vorigen verdreht, abwechselnd dicker und dünner und leicht versetzt. Die Felder werden zu gegenläufigen Dreiecken, das flache Shading gliedert den Stamm.
- **Aststummel:** höchstens 0.30 m ab Stammoberfläche (`STUB_MAX`; vorher bis 0.8 m ab Achse), steigen leicht an.
- Krone, Höhe, Pivot, `TRUNK_SINK` und Ausdehnung unverändert (Krone würfelt weiter mit eigenem Zufallsgenerator). `export_forest.py` prüft neu: Tannen höchstens 4 Materialien (`FIR_MATS`).

`export_nature.py` hat neu `--only=<Text,Text>` (schreibt nur diese Modelle, prüft alle).

Geprüft, nicht geändert: `SM_Env_BirchA`. Keine Wurzelzacken, die dunklen Bänder sind schmal; der dunkle Fuss (0 bis 0.34 m) ist ein geschlossener Sockel und wirkt im Review-Bild nicht als Fläche am Stamm.

Offen:

- Die Gliederung der Borke lebt nur vom Licht. Im Waldschatten (fast nur Umgebungslicht) kann der Stamm wieder einfarbig wirken. Dann hilft ein Ton in `palette.json` (`Bark` dunkler und weniger gesättigt), nicht ein zweites Material.
- `SM_Env_StumpA`: Die fünf Wurzeln sind weiterhin breite, eher flache Keile (nur bis etwa 0.25 m über den Fuss hinaus). Falls sie im Spiel wie bei den Tannen stören: auf Rücken mit versenkter Grundfläche wie in `_bark_trunk` umbauen.
- `SM_Env_FirFar` hat weiter die alte Stammfarbe ohne Wurzelanlauf (gewollt, nicht angefasst).

## Nachtrag 22.12.2026 (e): Strunk, Busch, Farn B, Eiche

Anlass: vier Naturmodelle wirkten im Spiel noch schwach (Strunk-Wurzeln als flache Keile, Busch aus der Nähe kantig und klobig, Farn B in der Mitte klobig, Eichenkrone wie ein Kugelhaufen).

Bilder in `art/review/2026-12-22e/` (Blender, EEVEE, neutrales Licht; **nicht in der Engine geprüft**): `SM_Env_<Modell>_vorher_*.png`, `SM_Env_<Modell>_nachher_*.png`, Übersicht `Uebersicht_Natur_vorher_nachher.png`.

| Modell | Dreiecke vorher → nachher (Budget) | Masse vorher → nachher (m) | Was |
|---|---|---|---|
| `SM_Env_StumpA` | 258 → 278 (300) | 0.97 × 1.28 × 0.63 → 1.16 × 1.30 × 0.67 | Fünf kräftige, kurze Wurzelanläufe (`assets_nature._root_flare`, 14 Dreiecke): Querschnitt Trapez mit schmalem Rücken, treten bei etwa 0.25 m aus der Rinde, Knie 0.14 bis 0.18 m hoch, tauchen danach steil ab; Fuss und Nase `ROOT_SINK` = 0.055 m unter dem Boden. Vorher flache Keile mit spitzem Ende auf Bodenhöhe. Stammfuss ebenfalls auf −0.055 m |
| `SM_Env_BushA` | 292 → 276 (300) | 1.48 × 0.98 × 0.65 → 1.49 × 1.01 × 0.64 | Kuppel aus 12 ungleich grossen, verbeulten, **weich schattierten** Blattballen (`leaf_ball(..., smooth=True)`) in drei Etagen, unterer Kranz mit dem Bauch im Boden, drei Triebe mit Blättern ragen heraus. Vorher 12 flache, gezackte Schollen auf sichtbaren Ästchen. Weiter 3 Materialien, Mass über `BUSH_SIZE` |
| `SM_Env_FernB` | 168 → 168 (170) | 1.13 × 1.21 × 0.83 → 1.20 × 1.28 × 0.79 | Trichterwedel schlanker (Breite 0.21 statt 0.27 der Länge), neues Fiederschema `PINNAE_SLIM`: das erste Paar ist nur ein Stiel, Fiedern ab einem Sechstel der Länge; Ansatz 5 cm neben der Mitte, Wedel etwas weiter nach aussen. Die Mitte ist offen statt eines dunklen Klumpens. `SM_Env_FernA` unverändert |
| `SM_Env_OakA` | 448 → 416 (449) | 9.29 × 8.35 × 8.60 → 9.14 × 8.02 × 8.50 | Gerüst: Stamm gabelt sich bei etwa 2 m sichtbar (Y-Gabel aus zwei dicken Hauptästen und einem dünneren, schiefen Leittrieb), an jedem Knick zwei Nebenäste. Krone aus 9 bewusst ungleich grossen Laubmassen (Kuppe r 3.0 mit 8 Ecken, zwei Schultern, unten zwei grosse und vier kleinere mit Lücken, durch die man die Äste sieht) und 5 kleinen Büscheln, die den Umriss brechen; die Kuppe ist höher gewölbt (`OAK_DOME`). Vier Wurzelanläufe wie beim Strunk statt fünf flacher Keile. Vorher 11 fast gleich grosse Schollen + 8 Büschel |

Geprüft: `export_nature.py --only=StumpA,FernB,OakA` und `export_forest.py --only=BushA` ALLES OK (geschlossen, nur `PAL_*`, Unterkante innerhalb ±0.07 m); `validate_models.py --no-turntable`: 149 Modelle, FAILS 0, 7 Warnungen (vorher 8: Farn B hat jetzt kurze Kanten, S1 erfüllt). Pivot, Namen, Front und die Materialsätze unverändert (beim Busch nur andere Reihenfolge der Flächen).

Offen:

- Busch weich schattiert, alle anderen Pflanzen und Bäume facettiert. Im Spiel prüfen, ob das zwischen den Tannen passt; falls zu weich: `smooth=False` in `assets_style.bush` (gleiche Form, facettiert).
- Strunk und Eiche reichen 0.055 m unter den Pivot (die Pivot-Prüfung erlaubt 0.07). Am steilen Hang kann die Talseite trotzdem schweben; tiefer ginge nur mit Pivot-Art «sunk» wie bei den Tannen (Validator und `export_nature.py` anpassen).
- `SM_Env_BerryBush` nicht geändert: Budget 90, davon 26 Dreiecke für die Beeren; weiche Ballen wie beim Busch bräuchten etwa 110.
