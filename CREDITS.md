# Credits & Lizenzen

## Schriften (SIL Open Font License 1.1)
| Schrift | Quelle | Lizenzdatei |
|---|---|---|
| Alfa Slab One (JM Solé, nicht mehr im UI-Konzept) | github.com/google/fonts/tree/main/ofl/alfaslabone | `assets/fonts/licenses/OFL_AlfaSlabOne.txt` |
| Courier Prime (Alan Dague-Greene / Quote-Unquote Apps) | github.com/google/fonts/tree/main/ofl/courierprime | `assets/fonts/licenses/OFL_CourierPrime.txt` |
| Caveat (Impallari Type) | github.com/google/fonts/tree/main/ofl/caveat | `assets/fonts/licenses/OFL_Caveat.txt` |
| Fraunces (Undercase Type) | github.com/google/fonts/tree/main/ofl/fraunces | `assets/fonts/licenses/OFL_Fraunces.txt` |

## Bibliotheken
| Bibliothek | Lizenz | Quelle | Lizenzdatei |
|---|---|---|---|
| GodotSteam GDExtension 4.24 (win64, linux64) | MIT | codeberg.org/godotsteam/godotsteam | `godot/addons/godotsteam/license.md` |
| Steamworks SDK Redistributable (`steam_api64.dll`, `libsteam_api.so`) | Valve Steamworks SDK Access Agreement | Teil von GodotSteam | – |

Die Community-C#-Bindings für GodotSteam werden nicht verwendet: `src/Steam/SteamService.cs` und `src/Net/Lobby/SteamLobbyBackend.cs` sprechen das GodotSteam-Singleton direkt an.

## Geplant (noch nicht im Repo)
| Asset | Lizenz | Quelle |
|---|---|---|
| Kenney Input Prompts | CC0 | github.com/tanuki-billie/kenney-input-prompts |
| GdUnit4 | MIT | github.com/MikeSchulze/gdUnit4 |

## Eigene Inhalte
Alle 3D-Modelle in `art/` sind prozedural mit den Skripten in `tools/blender/` erzeugt.
Alle Texturen in `godot/assets/textures/surf/` sind mit `tools/textures/` rein rechnerisch gezeichnet (keine Fotos, keine fremden Dateien).

Alle Klänge in `godot/assets/audio/` sind mit `tools/audio/gen_audio.py` rein rechnerisch erzeugt (keine Aufnahmen, keine fremden Dateien).
