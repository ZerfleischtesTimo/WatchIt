# Modell-Durchsicht Natur, 21.12.2026

Anlass: User-Feedback «Bäume ein bisschen mehr Qualität, wie das Gras und die ganzen einzelnen Sachen».
Geprüft an Einzelbildern der ausgelieferten `.glb` (EEVEE, neutraler Grund, 2 Ansichten, bei Bäumen zusätzlich Spielerblick in die Krone):
`tools/blender/render_review.py`, Bögen mit `tools/blender/rv.sh`. Bilder in `art/review/2026-12-21/`.

- Vorher: `Bogen_vorher_Tannen.png`, `Bogen_vorher_Baeume.png`, `Bogen_vorher_Klein.png`, `Bogen_vorher_Fels.png`, `Bogen_vorher_Res.png`
- Vorher/Nachher: `Vergleich_Tannen.png`, `Vergleich_Jungtannen_Birke.png`, `Vergleich_Felsen.png`, `Vergleich_Gruppe_Baeume.png`, `Bogen_d6_Spielerblick.png`

## Mängelliste (Stand vorher) und Urteil

| Modell | Silhouette | Detailgrad | Fehler D1–D8 | Urteil |
|---|---|---|---|---|
| SM_Env_FirA/B/C | gestapelte, gezackte Kegel; kein Stamm zwischen den Etagen, keine Lücken | je Etage ein geschlossener Kragen, 252–392 Dreiecke | D7: liest sich als Kegelstapel; D8: Kragen ohne Astlogik | überarbeitet |
| SM_Env_FirFar | 4 Kegel | 38 Dreiecke, für die Ferne in Ordnung | passte in Etagenzahl und Farbe nicht mehr zu den neuen Tannen | angepasst |
| SM_Env_FirYoungA/B | 2–3 Kegel, sehr grob | 68 / 110 Dreiecke | D7: aus der Nähe (Augenhöhe!) zu simpel | überarbeitet |
| SM_Env_BirchA | Klumpen aus 5 Kugeln | Ikosaeder-Lumps, Krone ohne Astbezug | D8: Krone ist eine Kugeltraube; Bänder als 6-Eck um einen 6-Eck-Stamm in Ordnung | überarbeitet |
| SM_Env_RockA/B | Kuppel bzw. Klumpen, RockA mit grosser, runder Bruchfläche | 170 / 154 Dreiecke | D8: Form ohne Gesteinslogik, «Klumpen» | überarbeitet |
| SM_Env_MossRock | Drechselform (Ringe) | 78 Dreiecke | D8 wie oben | überarbeitet |
| SM_Env_PineA | gut lesbare Schirmkrone, Äste sichtbar | 336 Dreiecke | keine | ok, unverändert |
| SM_Env_OakA | breite Krone aus Schollen, Astwerk sichtbar | 448 Dreiecke | keine | ok, unverändert |
| SM_Env_BushA | Etagen aus Schollen, Triebe ragen heraus | 292 Dreiecke | keine | ok, unverändert |
| SM_Env_FernA | flach, wenige dicke Wedel, von schräg oben etwas plump | 120 Dreiecke | D7 schwach | ok mit Vorbehalt, unverändert |
| SM_Env_FernB | Trichter, gut | 120 Dreiecke | keine | ok |
| SM_Env_LogA | gut (Schnitt, Bruch, Stummel, Moos) | 274 Dreiecke | keine | ok |
| SM_Env_StumpA | gut (Wurzeln, Sägefläche, Bruchleiste) | 170 Dreiecke | keine | ok |
| SM_Env_SnagA | schlicht, aber klar | 148 Dreiecke | keine | ok, unverändert |
| SM_Env_GrassTuft | nicht Teil dieses Pakets | 52 Dreiecke | – | nicht beurteilt |
| SM_Res_BerryBush | Ikosaeder-Kugeln mit Beeren | 260 Dreiecke | D8: Kugeltraube wie die alte Birke | **überarbeiten (offen)** |
| SM_Res_LooseStones | runde Klumpen | 100 Dreiecke | passt nicht mehr zu den kantigen Felsen | **überarbeiten (offen)** |
| SM_Res_BranchPile, LumberStack, MushroomSpot, ScrapPile, JunkCrate, FishingSpot | klar lesbar | 148–376 Dreiecke | keine auffälligen | ok |

## Was geändert wurde

- **Tannen FirA/B/C** (`assets_style.py`: `_bough`, `_fir_core`, `fir_whorls`, `fir`): Krone aus einzelnen, hängenden Ästen je Etage
  (ungleich lang, von Etage zu Etage versetzt, einzelne fehlen, Variante C mit Lücke über zwei Etagen, einseitig längere Äste),
  dunkler Kern dicht am Stamm, Stamm zwischen den Etagen sichtbar, Unterseiten dunkel, Astspitzen hell, Wipfel aus dichten Kragen.
  Höhe, Pivot, Stamm und Aststummel unverändert.
- **FirFar**: 5 statt 4 Kragen, Farben wie die neuen Tannen (Oberseiten mittel, Wipfel hell), Höhe 11 m unverändert.
- **Jungtannen**: gleiche Äste wie die grossen Tannen in 4 bzw. 5 Etagen, dunkler Körper, Wipfelkragen.
- **Birke**: geschwungener Stamm aus einem Stück, dunkler Fuss, Rindenbänder aus dem Stammquerschnitt (liegen 6 mm auf), 12 Laubschollen
  in vier Etagen, sichtbare Äste, hängende Zweigspitzen.
- **RockA/B, MossRock** (`_slab`): geschichtete, kantige Gesteinsbänke mit gemeinsamer Schichtneigung, eingezogener Fuss der oberen Bänke,
  abgebrochener Block daneben, Moos auf Kopf und Stufe. Aussenmasse von RockA/B wie bisher (ROCK_BOX).

## Dreieckszahlen

| Modell | alt | neu | Budget neu |
|---|---|---|---|
| SM_Env_FirA | 328 | 542 | 800 |
| SM_Env_FirB | 392 | 638 | 900 |
| SM_Env_FirC | 252 | 346 | 700 |
| SM_Env_FirFar | 38 | 50 | 60 |
| SM_Env_FirYoungA | 68 | 148 | 150 |
| SM_Env_FirYoungB | 110 | 208 | 215 |
| SM_Env_BirchA | 224 | 408 | 460 |
| SM_Env_RockA | 170 | 196 | 300 |
| SM_Env_RockB | 154 | 150 | 300 |
| SM_Env_MossRock | 78 | 114 | 120 |

Masse: Tannen, Felsen, FirFar unverändert hoch. Birke 6.76 m (vorher 6.81), Breite 3.2 × 3.1 m (vorher 3.2 × 2.5).
MossRock 1.31 × 0.88 × 0.71 m (vorher 1.45 × 0.92 × 0.73), reicht weiter 0.15 m unter den Pivot.

## Was noch schwach ist

- Felsen: kantig und geschichtet, wirken aber noch etwas wie gestapelte Platten mit grosser, ebener Oberfläche; ein dritter Durchgang
  (gebrochene Oberkanten, Keile statt Platten) wäre sinnvoll.
- Tannen: benachbarte Äste einer Etage überlappen sich und durchdringen sich stellenweise leicht (D1, bei Nadelbehang kaum sichtbar).
  Unterseiten sind einheitlich dunkel; aus der Froschperspektive etwas flächig.
- FernA, SnagA, PineA, OakA, BushA, LogA, StumpA nicht angefasst. SM_Res_BerryBush und SM_Res_LooseStones sind offen.
- Nur in Blender geprüft, nicht in der Engine (Wind, Tönung, Leistung mit rund 45'000 Tannen).

---

# Props, Werkzeuge, Sammelstellen (zweiter Durchgang, 21.12.2026)

Geprüft: alle `SM_Res_*`, `SM_Prop_*`, `SM_Tool_*`, `SM_Item_*`, Weiher, Unterwuchs, Grasbüschel, Farne, dazu die Felsen `SM_Env_RockA/B` und `SM_Env_MossRock`. Bilder in `art/review/p2_2026-12-21/`: `Bogen_vorher_*.png` (13 Bögen, Stand vorher), `Bogen_d1_*.png` / `Bogen_d2_*.png` (Durchgänge), `Bogen_nachher_*.png` und `Vergleich_{Sammelstellen,Lager,Felsen,Werkzeuge}.png` (vorher | nachher nebeneinander). Alles in Blender gerendert (EEVEE, neutrales Licht), **nichts davon in der Engine geprüft**.

## Urteil je Modell (Stand vorher)

| Modell | Urteil | Grund |
|---|---|---|
| `SM_Res_BerryBush` | überarbeiten | Laub aus Ikosaeder-Kugeln, Beeren kaum sichtbar, wirkte wie ein grüner Klumpen |
| `SM_Res_LooseStones` | überarbeiten | runde Klumpen ohne Bruchflächen |
| `SM_Res_BranchPile` | überarbeiten | gerade, gleich dicke Stäbe; keine Schnittflächen, keine Gabeln |
| `SM_Res_MushroomSpot` | überarbeiten | Stamm ein gerades Prisma, Pilze ohne Unterseite |
| `SM_Res_ScrapPile` | überarbeiten | Rad und Rohrbogen nicht als solche lesbar |
| `SM_Res_JunkCrate` | ok | klar lesbar, saubere Kanten; unverändert |
| `SM_Res_LumberStack` | ok | einheitlich, aber eindeutig; unverändert |
| `SM_Res_FishingSpot` | ok | |
| `SM_Prop_Campfire` | überarbeiten | Steinkranz aus Klumpen, Scheite gleichförmig |
| `SM_Prop_LogSeat` | überarbeiten | kahler Zylinder |
| `SM_Prop_GrillGrate` | überarbeiten (nur Steine) | Auflagesteine als Klumpen; Rost und Pfanne gut |
| `SM_Prop_OilLantern` | ok | im ersten Bild unsichtbar (Pivot oben, Grundebene verdeckte sie); mit `REVIEW_FLOOR=min` neu gerendert (`Bogen_vorher2_Lantern.png`): gut |
| `SM_Prop_FieldCot`, `FieldRadio`, `CookTripod`, `SupplyCrate`, `Backpack`, `ToolRack` | ok | |
| Arbeits-Props (`Sawhorse`, `StorageCrate`/`Full`, `Workbench`, `DropCrate`, `RepairMarker`, `NoticeBoard`, `WashLine`) | ok | |
| `SM_Tool_Axe`, `Pickaxe`, `Hammer` | überarbeiten | kein Keil, keine Wicklung, Kopf ohne Gliederung |
| `SM_Tool_Flashlight` | ok, kleine Aufwertung | Griffrippen ergänzt |
| `SM_Tool_Binoculars` | ok mit Vorbehalt | blockig, aber lesbar; unverändert |
| übrige Werkzeuge (`SawBow`, `Rod`, `SpottingScope`, `HandheldRadio`, `CameraPhoto`, `PaintBrush`, `PaintRoller`, `StencilSet`) | ok | |
| `SM_Item_Stone` | überarbeiten | Klumpen |
| übrige `SM_Item_*` | ok | |
| `SM_Env_RockA`, `RockB`, `MossRock` | überarbeiten | Plattenstapel, wirkten geschichtet statt gebrochen |
| `SM_Env_PondStones` | überarbeiten | flache n-Eck-Platten |
| `SM_Env_GrassTuft`, `FernB`, `FlowersA/B`, `ReedsA/B`, `LilyPads` | ok | |
| `SM_Env_FernA` | ok mit Vorbehalt | Wedel etwas steif |
| `SM_Env_BranchPile`, `SM_Env_BerryBush` (Dekor) | ok mit Vorbehalt | dünn bzw. unruhig; unverändert |

## Was geändert wurde

- **Neuer Baustein `tools/blender/assets_stone.py`:** `chip_stone` baut einen Stein als verjüngten Quader, von dem ebene Stücke abgeschlagen werden (Schnitt + Füllen, jede Insel bleibt geschlossen). `world_cuts` gibt mehreren Blöcken dieselbe Kluft-Ebene: sie liegen mit Fuge nebeneinander, ohne sich zu durchdringen (D1). Dazu `moss_pad` (Moospolster auf einer Bruchfläche), `fit_box` / `fit_size` (Modell auf feste Aussenmasse bringen).
- **Felsen:** RockA = zwei Blöcke an einer Kluft, zwei Trümmer, zwei Moospolster. RockB = drei Blöcke an zwei Klüften, zwei Trümmer. MossRock = zwei Blöcke, Moos. Ufersteine = sechs Bruchsteine. Aussenmasse unverändert (`ROCK_BOX`, `MOSS_ROCK_BOX`, `POND_STONES_BOX`).
- **Sammelstellen:** Beerenstrauch aus Blattschollen mit Trieben, neun Beerentrauben an Stielen; lose Steine = gespaltener Stein plus vier kleine; Reisig aus krummen Ästen mit hellen Schnittflächen, Gabeln und dürrem Laub; Pilzstelle mit krummem Stamm, Moos, Pilzen mit Stiel, Manschette, heller Unterseite; Schrott mit Fass (eingezogene Deckel, Sicken), Rad mit Felge und Nabe, gebogenem Rohr, Zahnrad, Wellblech.
- **Lager:** Lagerfeuer mit neun Bruchsteinen, Aschebett, verkohlten Scheiten und einem frischen Spaltscheit; Sitzstamm mit Wurzelrippen, Splint und Kern, Aststummel; Kochstelle mit kantigen Auflagesteinen.
- **Werkzeuge:** Axt mit Haus, Nackenplatte, Keil und Griffwicklung; Spitzhacke mit Bund und Wicklung; Hammer mit Keil und Wicklung; Taschenlampe mit Griffrippen. `SM_Item_Stone` = zwei Bruchsteine.
- **Export:** `tools/blender/export_props.py` (alle Modelle aus `assets_camp.py` und `assets_tools.py`, dazu Felsen, Findling, Ufersteine, Unterwuchs-Dekor; `--dry`, `--only=`), mit Budget je Modellname. `render_review.py` / `rv.sh`: neu `--floor=min` bzw. `REVIEW_FLOOR=min` für Modelle mit Pivot oben oder am Griff.

## Dreieckszahlen und Masse

| Modell | vorher | nachher | Budget | Masse nachher (vorher, wenn anders) |
|---|---|---|---|---|
| `SM_Res_BerryBush` | 260 | 516 | 520 | 0.98 × 0.78 × 0.73 (0.99 × 0.80 × 0.71) |
| `SM_Res_LooseStones` | 100 | 256 | 280 | 0.47 × 0.40 × 0.19 (0.49 × 0.44 × 0.19) |
| `SM_Res_BranchPile` | 148 | 220 | 320 | 0.82 × 0.65 × 0.31 (0.80 × 0.66 × 0.30) |
| `SM_Res_MushroomSpot` | 260 | 454 | 460 | 0.39 × 0.34 × 0.15 (0.38 × 0.34 × 0.15) |
| `SM_Res_ScrapPile` | 288 | 532 | 560 | 0.73 × 0.60 × 0.36 (0.73 × 0.58 × 0.36) |
| `SM_Prop_Campfire` | 300 | 560 | 600 | 1.05 × 1.04 × 0.19 (1.07 × 1.04 × 0.19) |
| `SM_Prop_LogSeat` | 98 | 182 | 220 | 0.52 × 0.49 × 0.45 (0.49 × 0.44 × 0.45), Sitzhöhe gleich |
| `SM_Prop_GrillGrate` | 412 | 514 | 600 | 0.65 × 0.49 × 0.18 (0.62 × 0.45 × 0.18), Rost unverändert |
| `SM_Item_Stone` | 40 | 96 | 200 | 0.34 × 0.22 × 0.12 (0.33 × 0.21 × 0.13) |
| `SM_Tool_Axe` | 126 | 234 | 450 | gleich |
| `SM_Tool_Pickaxe` | 152 | 248 | 450 | 0.06 × 0.53 × 0.91 (0.05 breit, Bund) |
| `SM_Tool_Hammer` | 192 | 288 | 450 | gleich |
| `SM_Tool_Flashlight` | 232 | 316 | 450 | gleich |
| `SM_Env_RockA` | 196 | 256 | 340 | gleich (1.70 × 1.11 × 0.67) |
| `SM_Env_RockB` | 150 | 198 | 340 | gleich (2.87 × 2.02 × 1.15) |
| `SM_Env_MossRock` | 114 | 172 | 200 | gleich (1.31 × 0.88 × 0.71, 0.15 im Boden) |
| `SM_Env_PondStones` | 114 | 264 | 300 | gleich (2.03 × 0.76 × 0.48) |

Die Abweichungen der Sammelstellen und Lager-Props liegen bei höchstens 5 cm; Pivots und Namen sind unverändert. Validator nach dem Export: 98 Modelle, 0 harte Fehler, 8 Warnungen (S*).

## Was noch schwach ist

- **Nicht in der Engine gesehen.** Nach dem Export fehlt der Godot-Import; `SM_Env_RockA/B` stecken zusätzlich als gebackenes Mesh in den MultiMeshes (neu backen oder in `tint.models` eintragen), sonst bleiben im Spiel die alten Felsen.
- Felsen: RockA Ansicht b zeigt eine sehr grosse, glatte dunkle Fläche; RockB ist für 2.9 m mit 198 Dreiecken eher grob. Die Formen sind kantig-gebrochen, aber ohne Schichtung oder Risse.
- Lagerfeuer: Steine und Scheite gut, aber ohne Glut im Modell (die kommt aus dem Spiel); aus flachem Winkel wirkt der Kranz niedrig.
- Sitzstamm: die Wurzelrippen sind einfache Dreikante, von der Seite etwas angesetzt.
- Schrott: das Zahnrad ist klein und im Spiel kaum als Zahnrad zu lesen; das Wellblech verdeckt von hinten fast alles.
- Kochstelle: die Auflagesteine sind 3–4 cm breiter als vorher.
- Unverändert mit Vorbehalt: `SM_Tool_Binoculars` (blockig), `SM_Env_FernA`, `SM_Env_BranchPile` und `SM_Env_BerryBush` (Dekor-Fassungen aus `assets_under.py`; der neue Sammel-Beerenstrauch sieht jetzt besser aus als das Dekor), `SM_Res_LumberStack` (alle Bretter gleich).
