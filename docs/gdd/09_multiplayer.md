# 09 · Multiplayer & Steam

## Standard-Stack (übernommen)

- **Steam:** GodotSteam GDExtension (Repo auf Codeberg: `codeberg.org/godotsteam/godotsteam`) + Community-C#-Bindings. Transport `SteamMultiplayerPeer` → Godot High-Level-Multiplayer (RPCs, `MultiplayerSpawner`, `MultiplayerSynchronizer`).
- **AppID 480 (Spacewar)** bis zur eigenen App. `steam_appid.txt` mit `480` neben der .exe. Umstellung nur in `SteamService.AppId`.
- **Spacewar-Pflichtregeln:** Lobby-Daten `game=smsp`, `build=<version>+<commit>`; Lobby-Suche filtert beide (Equal) + `Worldwide`. Nur exakt gleicher Build ist sichtbar/joinbar. Achievements/Stats nur loggen. Freunde-Liste via `GetFriendGamePlayed` + Lobby-Daten (Rich Presence bei 480 eingeschränkt).
- **Dev-Netz:** `ENetMultiplayerPeer` (localhost), Startargumente `--host` / `--join=127.0.0.1`. Abstraktion `INetworkTransport` (Steam/ENet).
- **Modell:** Host-autoritativ (Listen-Server). Spielerbewegung client-autoritativ, alle Interaktionen als RPC-Request an den Host. NPCs/Brände/Wetter nur auf dem Host. Late-Join per Snapshot. Keine Host-Migration im MVP (Host verlässt → Clients zurück ins Menü, Save gehört dem Host).
- **Lobby-Typen:** Privat (Invite), Freunde, Öffentlich (Browser). Overlay-Invites, `lobby_join_requested`, `+connect_lobby <id>`.
- **Max. Spieler:** 4.

**Risiko (zu prüfen in M0):** Die C#-Bindings hinken GodotSteam-Versionen hinterher. Laut Repo sind sie noch Open Beta und auf GodotSteam 4.6.1 / Godot 4.4+ ausgelegt. Mit Godot 4.8 + .NET 10 muss das im M0 verifiziert werden. Fallback: Die Bindings mit dem `CSharp-Wrapper-Generator-for-GDExtension` selbst neu generieren oder dünne eigene Wrapper nur für die benötigten ~30 Aufrufe schreiben (Lobby, Freunde, Overlay, Networking Messages).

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
