# 09 · Multiplayer & Steam

## Standard-Stack (Stand M0, umgesetzt)

- **Steam:** GodotSteam GDExtension 4.24 (`codeberg.org/godotsteam/godotsteam`, liegt in `godot/addons/godotsteam`, nur win64 + linux64). **Ohne** Community-C#-Bindings: `SteamService` und `SteamLobbyBackend` rufen das Singleton `Steam` direkt auf (rund 20 Aufrufe, per Introspektion gegen 4.24 geprüft). Transport `SteamMultiplayerPeer` (`host_with_lobby` / `connect_to_lobby`) → Godot High-Level-Multiplayer.
- **AppID 480 (Spacewar)** bis zur eigenen App. `steam_appid.txt` mit `480` neben der .exe. Umstellung nur in `SteamService.AppId`.
- **Multiplayer läuft über Lobbys** (User-Entscheid 21.12.2026), nie über Adresseingabe im Menü. `LobbyService` (Autoload) wählt das Backend:
  - **Steam** (wenn Steam läuft): Lobby-Daten `game=smsp`, `build=<version>+<commit>`, `name`. Suche filtert `game` und `build` (Equal) + `Worldwide`. Sichtbarkeit Öffentlich oder Nur Freunde.
  - **LAN** (ohne Steam oder mit `--lan`): Der Host meldet die Lobby jede Sekunde per UDP-Broadcast (Port `net.lan_discovery_port`), Verbindung über ENet. Gleicher Filter auf Spiel-Code und Build. Dient auch als Testweg auf einem Rechner.
- **Build-Prüfung doppelt:** Nur Lobbys mit exakt gleichem Build erscheinen in der Liste, und der Host prüft beim Beitritt nochmals (`NetSession.Hello` → `Welcome` / `Refused`).
- **Dev-Netz:** `ENetMultiplayerPeer`, Startargumente `--host` / `--join=127.0.0.1`. Abstraktion `INetworkTransport`. Nur für Entwicklung und Tests.
- **Modell:** Host-autoritativ (Listen-Server). Spielerbewegung client-autoritativ, alle Interaktionen als RPC-Request an den Host. NPCs/Brände/Wetter nur auf dem Host. Late-Join per Snapshot. Keine Host-Migration im MVP (Host verlässt → Clients zurück ins Menü mit Hinweis, Save gehört dem Host).
- **Max. Spieler:** 4 (`coop.max_players`).

**Risiko aus der Planung, erledigt:** GodotSteam lädt in Godot 4.8 (.NET 10). Die C#-Bindings werden nicht gebraucht.

**Noch offen (Steam):** Test mit zwei echten Accounts, Overlay-Einladungen (`join_requested`, `+connect_lobby <id>`), private Lobbys, Freunde-Liste, Persona-Namen der Mitspieler, Zeitlimit für Peers ohne `Hello`.

**Ablauf Beitritt:** Client lädt zuerst die Spielszene und verbindet erst dann (der Spawner des Hosts braucht die Knoten). `connected_to_server` → `Hello(build, name)` → Host nimmt an und spawnt die Figur über den `MultiplayerSpawner` (Spawn-Funktion mit Id, Name, Position, Blickrichtung).

## Sprachchat

- **Proximity-Voice** ist für das Gefühl (Rufe vom Balkon, Funk) zentral. MVP: Steam Voice (`ISteamUser::StartVoiceRecording/GetVoice/DecompressVoice`) über unreliable Kanal 2 an alle → Wiedergabe als `AudioStreamPlayer3D` am Kopf des Sprechers (Reichweite 40 m, Dämpfung linear).
- **Funk-Kanal:** Wer eine Funkstation oder ein Handfunkgerät benutzt (Taste halten), wird für alle mit Funkgerät global hörbar, mit Bandpass-Filter + Rauschen. Das ist ein starker Coop- und Clip-Moment.
- ENet-Dev-Modus: Voice aus.

## Sync-Tabelle

| Objekt / Zustand | Autorität | Methode | Rate |
|---|---|---|---|
| Spieler-Transform + Blick | Client (Eigentümer) | `MultiplayerSynchronizer` unreliable, Interpolation 100 ms | 20 Hz |
| Spieler-Animation (Laufen, Werkzeug, Hände) | Client | Sync-Eigenschaften (enum + float) | 20 Hz |
| Spieler-Inventar, Sättigung, Ausdauer | Host | Reliable RPC bei Änderung | Event |
| Uhrzeit, Tag, Wetter, Risiko | Host | Reliable bei Änderung + Uhrzeit-Sync | 1 Hz |
| Brände (Liste, Stufe, Alter) | Host | Spawn per `MultiplayerSpawner`, Zustand reliable | Stufenwechsel + 1 Hz Alter |
| Brand-Markierungen | Host (Request vom Client) | Reliable RPC | Event |
| Meldungen / Funk-Dialoge | Host | Reliable RPC an alle | Event |
| Bauteile (Platzieren/Abbauen/Reparieren/Anmalen) | Host (Request) | Reliable RPC mit `BuildOp`-Record; Host vergibt `part_uid` | Event |
| Möbel (frei platziert) | Host (Request) | Reliable RPC, Transform quantisiert (1 cm, 1°) | Event |
| Ressourcen-Nodes (Abbau, Respawn) | Host | Reliable RPC, Node-ID + Menge | Event |
| Lose Physik-Objekte (Kisten, Holzstapel) | Host | `MultiplayerSynchronizer`, nur bei Bewegung | 10 Hz |
| Helikopter, Tiere, Nachbar | Host | Transform-Sync | 10 Hz (nur < 300 m vom Spieler) |
| Pickup | Fahrer-Client simuliert (wie Spielerbewegung), Host prüft Plausibilität (Tempo/Teleport); ohne Fahrer Host | `MultiplayerSynchronizer` Transform + Räder, Interpolation 100 ms | 20 Hz |
| Pickup-Zustand (Reparatur, Benzin, Ladung, Lack) | Host | Reliable bei Änderung | Event |
| Lager-Inhalte | Host | Reliable bei Änderung | Event |
| Fotos für Bilderrahmen | Host verteilt | Reliable, chunked (8 KB), JPEG 256×256 | Event |
| Voice | Client | Steam Voice, unreliable | 20 Hz Pakete |

**Bandbreite-Ziel:** < 16 KB/s pro Client im Normalbetrieb, < 64 KB/s Spitze (Late-Join-Snapshot ausgenommen).

## Late-Join-Snapshot

Host serialisiert `WorldSnapshot` (identisch zum Savegame-Format, Kap. 12, ohne Host-lokale Dinge), komprimiert mit Zstd und sendet in 16-KB-Chunks reliable. Der Client baut die Welt auf, während er im Ladebildschirm „Funkverbindung wird hergestellt…“ wartet. Danach stellen sich die Live-Events in die Warteschlange. Zielgrösse: < 300 KB bei voll ausgebautem Turm.

## Disconnect & Persistenz

- Client trennt → seine Figur wird entfernt, Inventar bleibt auf dem Host unter `steam_id` gespeichert und wird beim Rejoin wiederhergestellt.
- Host speichert alle 5 Echtzeit-Minuten (Autosave, rotierend 3 Slots) + beim Schlafen.
