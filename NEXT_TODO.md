# NEXT_TODO · Smoke Spotters

**Stand:** 21.12.2026, 12:45 · Repo: github.com/ZerfleischtesTimo/WatchIt (Branch `main`) · GDD v0.2

## Übergabe (für Weiterarbeit auf einem anderen Account / in einer neuen Session)
1. Repo klonen oder das letzte ZIP entpacken. Alles Relevante ist committet.
2. Regeln: `CLAUDE.md`. Design: `docs/gdd/00_index.md`. Daten: `data/*.json`.
3. Werkzeuge im Linux-Workspace einrichten (alles hier verifiziert):
   - Python-Pakete: `pip install bpy numpy pillow scipy --break-system-packages` (bpy = Blender 5.3 als Modul)
   - Godot 4.8: `curl -L -o g.zip https://github.com/godotengine/godot/releases/download/4.8-stable/Godot_v4.8-stable_linux.x86_64.zip && unzip g.zip`
   - Software-Grafik für Screenshots: `apt-get update && apt-get install -y xvfb mesa-vulkan-drivers libvulkan1`
   - Import: `godot --headless --path godot --import`
   - Screenshot: `xvfb-run -a godot --path godot res://scenes/world/KettleRidge.tscn -- --capture=res://scenes/world/KettleRidge.tscn --cams=Cam_Hero --out=/tmp/{cam}.png --frames=3 --size=1280x720` (ca. 1 min pro Lauf)
   - **Bake immer mit Xvfb (nicht `--headless`)**, sonst bleiben die MultiMesh-Transformationen leer.
4. Weiter mit „Nächste Arbeitspakete“ unten.

## Entscheide
| Thema | Entscheid | Quelle |
|---|---|---|
| Spieler / Kamera | 1–4 Coop, First-Person | User |
| Rückschläge | Ohnmacht + Item-Verlust, Turmschaden + Materialverlust; Rang sinkt nie | User |
| Karte | **Komplett fix** (Terrain, Wege, Wald, POIs, Rohstoffe, Kassetten). Zufall nur für Brände, Wetter, Ereignisse | User |
| Welt als Szenen | `KettleRidge.tscn` ist die Quelle der Wahrheit, im Editor bearbeitbar; Bake-Tool nur für Ressourcen | User |
| Turm | Auf Kuppe (+32 m), klassischer Lookout, Start heruntergekommen (nicht zerstört) | User |
| Vibe | Cozy, Ambiente zuerst | User |
| Hauptmenü | Reduziert: Szene + Wortmarke + 4 Textknöpfe (Fraunces), keine Zettel/Stempel | User-Feedback |
| Rauch | Shader-Säule (deterministisch, 4 Stufen), eigener Dunst für Lesbarkeit | Claude, nach Feedback |
| Fahrzeug | Abes Pickup, reparierbar ab Rang 1, feste Forstwege (max. 11 %) | User-Idee |
| Engine | Godot 4.8 stable (.NET 10 für C#) | Standard |
| Arbeitstitel | Smoke Spotters (Repo heisst WatchIt) | offen |

## Fertig
- GDD 00–14 (v0.2), Daten + Lint + Lokalisierung, Balancing-Sim (alle Ziele OK)
- Blender-Pipeline: Stylekit, Assets (Turm-Zustände, Tannen, Felsen, Büsche, Grasbüschel, Pickup, Kiste, Masten), Validator grün
- **Godot-Projekt:** MainMenu.tscn, KettleRidge.tscn (Terrain 640 m + Fernkulisse 6 km, Kollision, Serpentine, ~25 800 Tannen, Gras, Büsche, Felsen, 9 Strommasten + Leitungen, Turm, Pickup, Kisten, Rauch-Demos, 5 Kameras, POI-Marker), Turm-Szenen, Rauch-Szenen (4 Stufen), Shader (Terrain, Fern, Weg, Rauch), Environment „Abend“
- Engine-Screenshots: `art/engine/`

## Offene Entscheide des Users
1. Engine-Screenshots abnehmen (`art/engine/MainMenu.png`, `Cam_Hero.png`, `Cam_Game_Clearing.png`, `Cam_Balcony_View.png`, `Cam_Game_Road.png`, `SmokeStages.png`).
2. Titel: „Smoke Spotters“ behalten oder an den Repo-Namen „WatchIt“ anlehnen?
3. Vegetations-Stil: facettiert (aktuell) beibehalten?
4. 2–3 Referenzbilder für die Spielfigur.
5. Pickup schadensfrei (aktuell) oder mit Pannen?

## Bekannte Schwächen (ehrlich)
- Fernberge: noch eine Dunst-Silhouette ohne Wald/Fels-Detail. Nächster Schritt: Fernwald-Impostors + 2. Kammschicht.
- Weg: Fahrspuren gut, aber noch ohne Steine/Pfützen am Rand. Die Kurven der Kehren könnten weiter ausholen.
- Turmholz ist zu hell/orange im Engine-Licht → Holzfarben für Godot nachkalibrieren (AgX).
- Kein Wasser (See im Osten fehlt noch), keine Tiere, keine Wind-Animation für Bäume/Gras.
- Rauch: in der Nähe (< 150 m) noch ohne Funken/Partikel. Säulenform könnte sich oben mehr zum Schirm verbreitern.
- Software-Rendering: ca. 1 min pro Screenshot-Lauf. Performance auf echter Hardware noch nicht gemessen (25 k Tannen-Instanzen).

## Neu (12:30–13:00)
- Menü mit Kamerafahrten: `src/UI/MainMenu.cs` (C#, Tween-Bogenflug, Esc = zurück), Ziele `Targets/Cam_Saves|Cam_Settings|Cam_Credits` in `MainMenu.tscn`, Wanderkarten-Tafel mit Spielstand-Pins (`SaveBoard`, Textur `assets/textures/trail_map.png`), Credits als aufsteigender `Label3D`.
- **C#-Skript nicht kompiliert/getestet** (im Workspace nur Standard-Godot). Erster Schritt in M0: mit Godot 4.8 .NET öffnen, bauen, testen.
- Boden-/Weg-Shader v2 (ruhige Flächen), Wald dichter (~45 000 Tannen, Abstand 2.55 m).
- Offen: Credits-Text höher und direkt vor eine grössere Rauchsäule setzen (verschwindet aktuell teils hinter Baumkronen); Einstellungen noch als Panel statt diegetisch (z. B. am Funkgerät).

## Nächste Arbeitspakete
1. Feedback zu den Engine-Screenshots einarbeiten (Holzfarben, Fernberge, Wind-Shader für Tannen/Gras).
2. **M0 Fundament:** C#-Setup (.NET 10), GameData-Loader, ENet/Steam-Transport, Menü-Logik (Buttons → Untermenüs), Dev-Konsole.
3. Spieler-Controller (First-Person) auf der Welt-Kollision, Turm begehbar (Treppen-Kollision).
4. Fernwald-Impostors, See, Wind, Tageszeit-Kurve (Environment pro Phase).
