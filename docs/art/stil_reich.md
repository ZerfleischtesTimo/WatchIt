# Stil ab 22.12.2026: reich statt low poly

User: «es ist noch zu low poly und langweilig und kein ambiente». Dieses Dokument gilt vor älteren Stilangaben.

## Was der Baukasten von selbst macht

`stylekit.MeshBuilder.build_object` ruft `surfacekit.finish` auf. Jedes Modell bekommt ohne Zutun:

- **UVs** in Metern: Maserung längs der längsten Achse jedes Teils, eigener Versatz je Teil. Rinde und Seil laufen um die Achse.
- **Texturen** nach Material: `data/palette.json` → `surface` (`wood`, `wood_old`, `paint`, `bark`, `rock`, `metal`, `rust`, `cloth`, `rope`, `shingle`, `ends`, `moss`, `soil`, `plain`). Quelle: `tools/textures/`.
- **Vertexfarben**: Tönung je Teil, Verschattung in Ecken, hellere Fasen, dunkleres Stirnholz.

Darum zählt jetzt: **viele echte Einzelteile**. Ein Brett = eine Box. Eine grosse Box statt fünf Brettern wirkt sofort billig, weil sie nur eine Tönung und eine Maserung hat.

## Was ein Modell braucht

1. **Konstruktion zeigen:** Bretter mit Fugen (4–8 mm) und leicht ungleichen Längen, Breiten und Winkeln (±0.5°), Leisten, Zapfen, Schrauben- und Nagelköpfe, Winkel, Scharniere, Griffe, Nähte, Riemen mit Schnallen.
2. **Gebrauch zeigen:** ein fehlendes Stück, ein Flickbrett, eine Kerbe, eine Decke mit Falten, Tasse, Buch, Seilrolle, Zettel. Jede Form hat einen Grund (D8).
3. **Silhouette:** ungleiche Höhen, Überstände, etwas Hängendes. Kein reiner Quader von aussen.
4. **Farbe:** 3–5 Materialien, ein Akzent (Rot, Messing, Wolle).
   Stein: `assets_forest.boulder` (Klüfte, Schichtbänke, Bruchkanten) für Brocken, `field_stone` für lose Steine; keine eigenen Knollen bauen.
5. **Rundes ist rund:** Töpfe, Lampen, Rohre, Fässer 14–20 Segmente und `smooth`; Stoff und Kissen weich verformt. Gebautes bleibt kantig mit höchstens 8 mm Fase (User-Feedback «KI-mässig abgerundet»).

Neue Materialien: `WoodEnd` (Schnittfläche mit Jahrringen, als dünne runde Scheibe), `Shingle`, `ShingleGreen`, `CanvasGreen`, `WoolRed`, `WoolBlue`, `WoolCream`, `Leather`, `Paper`, `Brick`, `LampWarm` (leuchtet).
Laub: `mb.strip(...)` und `mb.card(...)` mit `PAL_LeafBush`, `PAL_LeafOak`, `PAL_LeafBirchCard`, `PAL_LeafAutumn`, `PAL_FirBough`, `PAL_PineTuft`, `PAL_FernFrond`, `PAL_GrassBlades`. Beispiel: `assets_trees.py`.

## Dreiecke

Obergrenzen, nicht Ziel: Möbel, Requisiten, Sammelstellen 3000; Werkzeuge 2500; Gegenstände 1500; Bauteile (Wand, Boden, Fenster, stehen zu Hunderten) 1400; Treppen 3000; Turmgerüst 24000; Pickup 12000; Figur 9000. Abweichung in `tools/blender/budgets.py`.

## Prüfen

- Export je Familie: `bash tools/blender/run_blender.sh tools/blender/export_<familie>.py`, alle: `tools/blender/export_all.sh`.
- Bild mit Texturen: `bash tools/blender/run_blender.sh tools/blender/render_review.py --out=<ordner> --tag=neu --models=SM_Furn_table_small --res=700`.
- `bash tools/blender/run_blender.sh tools/blender/validate_models.py --no-turntable --only=<Text>` muss grün sein (T1–T7).
- D1–D8 aus `CLAUDE.md` gelten weiter.
