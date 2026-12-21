# NEXT_TODO · Smoke Spotters

**Stand:** 21.12.2026 · GDD v0.1 komplett, Daten + Sim + Stil-Szene + UI-Stilprobe vorhanden. Noch kein Godot-Code.

## Entscheide

| Thema | Entscheid | Quelle |
|---|---|---|
| Spieler / Kamera | 1–4 Coop, First-Person | User |
| Rückschläge | Ohnmacht + Item-Verlust (Hunger), Turmschaden + Materialverlust (Waldbrand); Rang sinkt nie | User |
| UI-Stil | Ranger-Logbuch (Papier, Stempel, Courier Prime / Alfa Slab One / Caveat) | User |
| Arbeitstitel | Smoke Spotters (Kürzel `smsp`) | Claude (Vorschlag, User bestätigt noch) |
| Engine | Godot 4.8 stable .NET, .NET 10 | Standard + Recherche |
| Karte | **Fix, handgebaut** (Kettle Ridge), nur Inhalte per Seed | User-Frage → Claude-Empfehlung (Kap. 06) |
| Turm-Ort | Auf felsiger Kuppe (+32 m), dichter Tannenwald rundum | User |
| Startzustand Turm | Heruntergekommen, nicht zerstört (Fenster kaputt, Dachlöcher, Stufen fehlen) → erst reparieren, dann ausbauen | User |
| Turm-Stil | Klassischer Lookout: verjüngter Holzturm, Kabine mit Fensterband, Zeltdach mit Vorsprung, Rundum-Balkon | User (Referenzbild) |
| Vibe | Cozy, Ambiente zuerst (Abendlicht, Dunst, Silhouetten) | User |
| Fahrzeug | Abes Pickup, reparierbar ab Rang 1, fährt auf festen Forstwegen | User-Idee, ausgearbeitet |
| Erstes Ende | Ablösung per Helikopter (Rang 3 + Turmstufe 4), ~10 h, danach weiterspielen | User + Sim |

## Fertig
- GDD Kapitel 00–14 (`docs/gdd/`)
- Daten `data/*.json` + Lint + Lokalisierung (`locale/strings.csv`, EN/DE)
- Balancing-Sim (`tools/balancing/sim.py`), alle Ziele OK (`docs/balancing/sim_report.md`)
- Blender-Stylekit, 27 Stil-Assets (.blend + .glb), Validator, Stil-Szene (Spielkamera Ruine, Hero Ruine/Ausgebaut)
- UI-Stilprobe (`art/ui/ui_style_sample.png`), OFL-Fonts mit Lizenzen
- Build-Skript `tools/build/export_build.sh`

## Offene Entscheide des Users
1. **GitHub-Repo anlegen** (privat), Namen nennen → ich pushe alles (`add_repo` mit Push-Zugriff).
2. **Titel** bestätigen (Smoke Spotters) → danach Marken-/Handle-Prüfung (Kap. 14).
3. **Stil-Szene abnehmen:** Turm-Look, Licht/Dunst, Farbwahl (Scheunenrot/Creme).
4. **Vegetations-Stil** wählen: A facettiert / B weich / C rundlich (`art/style_scene/vegetation_style_variants.png`).
5. **UI-Stilprobe abnehmen.**
6. **Figur:** 2–3 Referenzbilder für die Spielfigur (Look/Proportionen).
7. Optional: Soll der Pickup auch kaputtgehen können (z. B. Reifenpanne) oder bewusst schadensfrei bleiben (aktuell: schadensfrei)?

## Risiken
- GodotSteam-C#-Bindings sind Open Beta und auf ältere GodotSteam-Versionen ausgelegt → in M0 mit Godot 4.8/.NET 10 prüfen, sonst eigener dünner Wrapper (Kap. 09).
- Dichter Wald (≈ 400 Bäume/ha) braucht frühe Performance-Arbeit (MultiMesh, Impostors) → M1-Prototyp mit 3 km Sichtweite messen.
- „Lookout“-Nische auf Steam ist voll von Horror-Spielen → Marketing klar „cozy coop builder“ positionieren.

## Nächste Arbeitspakete
1. **M0 Fundament** (Kap. 13): Godot-4.8-.NET-Projekt, GameData-Loader, Transport ENet/Steam, Menü-Gerüst, CI.
2. Stil nach User-Feedback nachziehen (Vegetation, Farben), Validator-Turntables + Kontaktbogen.
3. Terrain-Prototyp Kettle Ridge (Heightmap, Kuppe, Serpentine, Wald-Chunks) als Graubox.
4. Social: Kanal-Handles sichern, erster Short „Ich baue einen Feuerturm-Simulator“ mit Vorher/Nachher-Render (Kap. 14).
