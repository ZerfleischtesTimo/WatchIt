# Watch It (temporärer Titel, vorher «Smoke Spotters»): Game Design Document

**Stand:** 21.12.2026 · **Version:** 0.1 · **Kürzel:** `smsp` · **Engine:** Godot 4.8 .NET (C#, .NET 10)

> Ein gemütliches 3D-Coop-Spiel (1–4 Spieler, First-Person): Ihr findet einen heruntergekommenen Feuerturm auf einer Kuppe im dichten Tannenwald, repariert ihn und baut ihn Stück für Stück aus, richtet ihn nach eurem Geschmack ein und haltet ab Nachmittag Ausschau nach Rauch.

## Kapitel

| # | Datei | Inhalt |
|---|---|---|
| 00 | `00_index.md` | Index, Datenquellen, Glossar |
| 01 | `01_vision.md` | Pitch, Säulen, Core Loop, Run-Struktur, Story, Enden |
| 02 | `02_day_cycle.md` | Tagesablauf, Phasen, Patrouille, Lieferungen |
| 03 | `03_fires_ai.md` | Brände, Entdeckung, Meldung, Helikopter-/Patrouillen-KI, Tiere |
| 04 | `04_economy.md` | Vertrauen, Gutschriften, Ränge, Strafen, Sim-Ergebnisse |
| 05 | `05_building.md` | Bausystem, Varianten, Anmalen, Möbel, Turmstufen |
| 06 | `06_world.md` | Karte Kettle Ridge, Sektoren, Seeds, Lobby-Raum |
| 07 | `07_lategame.md` | Strom, Kameras, Sensoren, nach dem Ende |
| 08 | `08_controls.md` | Kamera, Bewegung, InputMap, Interaktion |
| 09 | `09_multiplayer.md` | Steam, Netzwerk, Sync-Tabelle |
| 10 | `10_ui.md` | Menüs, UI-Stil „Ranger-Logbuch“, HUD-Wireframes |
| 11 | `11_art_audio.md` | Art-Stil, Pipeline, Asset-Liste, Animationen, Audio |
| 12 | `12_architecture.md` | Code-Architektur, Savegame, Performance, Tests, Builds |
| 13 | `13_milestones.md` | Meilensteine M0–M5, Definition of Done, Testplan |
| 14 | `14_title_marketing.md` | Titel, Steam-Seite, Social Media / Shorts-Plan |

## Datenquellen (Single Source of Truth)

| Datei | Inhalt | Genutzt von |
|---|---|---|
| `data/tuning.json` | Zeit, Patrouille, Feuer-Raten und Gefahrenstufe (`fire`), Entdeckung, Meldung, Hunger (`survival`), Strafen, Tragen, Bauen, Coop, Spieler, Netz, Interaktion, Schlafen, Streuung (`scatter`), Wald-Färbung (`tint`), Werkzeuge in der Hand (`tools`), Reparaturstellen (`repair`), Lager (`storage`), Werkplatz (`craft`), Kochen (`cook`), Bestellen (`orders`), Lagerplatz (`camp`), Ton (`audio`), Speichern (`save`) | Spiel + Sim (die Sim liest nur einen Teil, siehe `docs/balancing/sim_vs_spiel.md`) |
| `data/fires.json` | Brandstufen, Sichtbarkeit pro Ring, Ursachen, Fehl-Rauch | Spiel + Sim |
| `data/world.json` | Ringe, Sektoren, POIs, Ressourcen-Nodes, Wetter-Markov, Risiko-Bänder | Spiel + Sim |
| `data/materials.json` | Materialien, Nahrung, Rezepte | Spiel + Sim |
| `data/buildparts.json` | Bauteile + Varianten, Kosten, Freischaltungen, Effekte | Spiel + Sim |
| `data/tower.json` | Turmgeometrie, Startzustand der Ruine, Turmstufen 0–5 | Spiel + Sim |
| `data/furniture.json` | Möbel, Gemütlichkeit, Lager, Funktionen | Spiel + Sim |
| `data/equipment.json` | Werkzeuge, Optik, Upgrades, Technik, Funkkatalog | Spiel + Sim |
| `data/progression.json` | Ränge, Funkaufträge der Zentrale (noch nicht im Spiel), Ereignisse, Kassetten, Enden | Spiel (nur Ränge) + Sim |
| `data/quests.json` | Aufträge im Spiel: feste Reihe durch den Kern-Loop (`QuestService`) | Spiel |
| `data/palette.json` | Weltfarben `PAL_*`, Anstrichfarben, UI-Farben | Spiel + Blender + UI |
| `data/daylight.json` | Tageslicht: Stützstellen über die Uhrzeit (Sonne, Himmel, Wolken, Dunst, Sterne), Sonnenbahn und Mond, ferne Bergketten (`backdrop`), Petrollampe, Glühwürmchen | Spiel (`DayLight`, `Backdrop`) + Lint |
| `godot/locale/strings.csv` | EN/DE, generiert via `tools/data/gen_strings.py` aus den Daten-Labels und `locale/strings_manual.csv` (UI-Texte) | Spiel |

Prüfung: `python3 tools/data/lint_data.py` · Balancing: `python3 tools/balancing/sim.py` → `docs/balancing/sim_report.md` · Abweichungen zwischen Sim und Spiel: `docs/balancing/sim_vs_spiel.md` · Stand des Kern-Loops: `docs/plan_kernloop.md`.

## Glossar

| Begriff | Bedeutung |
|---|---|
| **gmin** | Spielminute. Wach: 1 gmin = 1 s Echtzeit. Im Schlaf × `sleep_time_scale` schneller. |
| **Ring** | Distanzband um den Turm: Nah (0–600 m), Mittel (600–1500 m), Fern (1500–3200 m, nicht begehbar). |
| **Sektor** | 8 Himmelsrichtungen (N, NO, …) à 45°. Meldungen = Sektor + Peilung (°). |
| **Patrouille** | Luftpatrouille der Zentrale; deckt morgens alles ab und blendet bis 14:00 aus. |
| **Turmstufe** | Ausbaustufe 0 (Ruine) bis 5 (Hauptwache), siehe `data/tower.json`. |
| **Vertrauen (V)** | Ruf bei der Zentrale → Ränge, Lieferumfang, Freischaltungen. |
| **Gutschriften (CR)** | Währung für den Funkkatalog. |
| **SE** | Sammel-Einheit, nur für die Balancing-Simulation (gewichtete Materialmenge). |
| **Feuerpeiler** | Osborne-Feuerpeiler: drehbares Visier über Kartenscheibe, liefert die exakte Peilung. |
| **Gemütlichkeit** | Summe `comfort` aller Möbel in der Kabine; Voraussetzung für Turmstufen 4/5, verbessert Schlaf. |
| **Kernteil** | Tragende Turmteile (`core=true`): können beschädigt, nie zerstört oder abgebaut werden. |
| **Waldbrand** | Ein ungemeldeter Brand, der über Stufe 3 hinauswächst → Strafe (Kap. 04). |
| **Abe** | Abe Lindqvist, der alte Wächter. Seine 12 Kassetten erzählen die Geschichte. |
| **Der Nachbar** | Das scheue Wesen aus dem Alten Hain (Geheimende). |
