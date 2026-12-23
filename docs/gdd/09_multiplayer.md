# 09 · Multiplayer & Steam

## Standard-Stack (Stand M0, umgesetzt)

- **Steam:** GodotSteam GDExtension 4.24 (`codeberg.org/godotsteam/godotsteam`, liegt in `godot/addons/godotsteam`, nur win64 + linux64). **Ohne** Community-C#-Bindings: `SteamService` und `SteamLobbyBackend` rufen das Singleton `Steam` direkt auf (rund 20 Aufrufe, per Introspektion gegen 4.24 geprüft). Transport `SteamMultiplayerPeer` (`host_with_lobby` / `connect_to_lobby`) → Godot High-Level-Multiplayer.
- **AppID 480 (Spacewar)** bis zur eigenen App. `steam_appid.txt` mit `480` neben der .exe. Umstellung nur in `SteamService.AppId`.
- **Multiplayer läuft über Lobbys** (User-Entscheid 21.12.2026), nie über Adresseingabe im Menü. `LobbyService` (Autoload) wählt das Backend:
  - **Steam** (wenn Steam läuft): Lobby-Daten `game=smsp`, `build=<version>+<commit>`, `name`. Suche filtert `game` und `build` (Equal) + `Worldwide`. Sichtbarkeit Öffentlich oder Nur Freunde.
  - **LAN** (ohne Steam oder mit `--lan`): Der Host meldet die Lobby jede Sekunde per UDP-Broadcast (Port `net.lan_discovery_port`), Verbindung über ENet. Gleicher Filter auf Spiel-Code und Build. Dient auch als Testweg auf einem Rechner.
- **Build-Prüfung doppelt:** Nur Lobbys mit exakt gleichem Build erscheinen in der Liste, und der Host prüft beim Beitritt nochmals (`NetSession.Hello` → `Welcome` / `Refused`).
- **Dev-Netz:** `ENetMultiplayerPeer`, Startargumente `--host` / `--join=127.0.0.1`. Abstraktion `INetworkTransport`. Nur für Entwicklung und Tests.
- **Modell:** Host-autoritativ (Listen-Server). Spielerbewegung client-autoritativ, alle Interaktionen als RPC-Request an den Host. NPCs/Brände/Wetter nur auf dem Host. Late-Join: Nachzügler bekommen den Stand vorerst je Dienst (siehe unten), der Snapshot ist geplant. Keine Host-Migration im MVP (Host verlässt → Clients zurück ins Menü mit Hinweis, Save gehört dem Host).
- **Max. Spieler:** 4 (`coop.max_players`).

**Risiko aus der Planung, erledigt:** GodotSteam lädt in Godot 4.8 (.NET 10). Die C#-Bindings werden nicht gebraucht.

**Noch offen (Steam):** Test mit zwei echten Accounts, Overlay-Einladungen (`join_requested`, `+connect_lobby <id>`), private Lobbys, Freunde-Liste, Persona-Namen der Mitspieler, Zeitlimit für Peers ohne `Hello`.

**Ablauf Beitritt:** Client lädt zuerst die Spielszene und verbindet erst dann (der Spawner des Hosts braucht die Knoten). `connected_to_server` → `Hello(build, name)` → Host nimmt an und spawnt die Figur über den `MultiplayerSpawner` (Spawn-Funktion mit Id, Name, Position, Blickrichtung).

## Sprachchat

Stand: noch nicht umgesetzt.

- **Proximity-Voice** ist für das Gefühl (Rufe vom Balkon, Funk) zentral. MVP: Steam Voice (`ISteamUser::StartVoiceRecording/GetVoice/DecompressVoice`) über unreliable Kanal 2 an alle → Wiedergabe als `AudioStreamPlayer3D` am Kopf des Sprechers (Reichweite 40 m, Dämpfung linear).
- **Funk-Kanal:** Wer eine Funkstation oder ein Handfunkgerät benutzt (Taste halten), wird für alle mit Funkgerät global hörbar, mit Bandpass-Filter + Rauschen. Das ist ein starker Coop- und Clip-Moment.
- ENet-Dev-Modus: Voice aus.

## Sync-Tabelle

Stand: Umgesetzt sind die Zeilen Spieler-Transform, Inventar und Sättigung, Uhrzeit, Brände, Markierungen, Ressourcen-Nodes, Schlafen, Vertrauen und Lager-Inhalte. Dazu kommen Zustände, die in der Tabelle noch fehlen, alle beim Host und als Reliable RPC bei Änderung: Gefahrenstufe des Tages (`FireSystem.DangerState`), Werkzeug-Besitz je Spieler (`ToolService`), erledigte Reparaturstellen (`TowerRepair`), aufgestellte Stationen (`CraftService`), Warteliste und Abwurfkiste (`OrderService`), aktiver Auftrag (`QuestService`), Tageszähler und Tagesbilanz (`DutyService`). Alle anderen Zeilen sind Plan.

| Objekt / Zustand | Autorität | Methode | Rate |
|---|---|---|---|
| Spieler-Transform + Blick | Client (Eigentümer) | `MultiplayerSynchronizer` unreliable, Interpolation 100 ms | 20 Hz |
| Spieler-Animation (Laufen, Werkzeug, Hände) | Client | Sync-Eigenschaften (enum + float) | 20 Hz |
| Spieler-Inventar, Sättigung, Ausdauer | Host | Reliable RPC bei Änderung, jeder Spieler bekommt nur den eigenen Rucksack. Stand: Die Ausdauer rechnet vorerst der Client selbst (Teil der Bewegung). Die Sättigung führt der Host (`SurvivalService`) und schickt jedem Spieler den eigenen Wert bei jedem ganzen Punkt und jeder neuen Stufe | Event |
| Uhrzeit, Tag, Zeitraffer (später Wetter, Risiko) | Host | `TimeService.SyncTime`, unreliable-ordered, dazu sofort bei Änderung (Uhr stellen, Zeitraffer) und an Nachzügler; Clients rechnen dazwischen selbst weiter | 1 Hz (`net.time_sync_interval_s`) |
| Brände (Liste, Stufe) | Host | Reliable RPC `FireState` (Id, Position, Stufe, markiert, gemeldet) und `FireGone`; jeder Peer stellt die Rauch-Szene der Stufe selbst hin. Kein `MultiplayerSpawner`, das Alter bleibt auf dem Host | Entstehen, Stufenwechsel, Markieren, Melden, Ende |
| Brand-Markierungen | Host (Request vom Client) | Reliable RPC | Event |
| Schlafende (Liste, Spielerzahl) | Host (Request vom Client) | Reliable RPC | Event |
| Vertrauen, Gutschriften, Rang | Host | Reliable RPC an alle | Event |
| Meldungen / Funk-Dialoge | Host | Reliable RPC an alle | Event |
| Bauteile (Platzieren/Abbauen/Reparieren/Anmalen) | Host (Request) | Reliable RPC mit `BuildOp`-Record; Host vergibt `part_uid` | Event |
| Möbel (frei platziert) | Host (Request) | Reliable RPC, Transform quantisiert (1 cm, 1°) | Event |
| Ressourcen-Nodes (Abbau, Respawn) | Host (Request vom Client) | Reliable RPC, Index der Stelle + leer/voll; die Lage ist auf allen Peers gleich (fester Startwert) | Event |
| Lose Physik-Objekte (Kisten, Holzstapel) | Host | `MultiplayerSynchronizer`, nur bei Bewegung | 10 Hz |
| Helikopter, Tiere, Nachbar | Host | Transform-Sync | 10 Hz (nur < 300 m vom Spieler) |
| Pickup | Fahrer-Client simuliert (wie Spielerbewegung), Host prüft Plausibilität (Tempo/Teleport); ohne Fahrer Host | `MultiplayerSynchronizer` Transform + Räder, Interpolation 100 ms | 20 Hz |
| Pickup-Zustand (Reparatur, Benzin, Ladung, Lack) | Host | Reliable bei Änderung | Event |
| Lager-Inhalte | Host | Reliable bei Änderung | Event |
| Fotos für Bilderrahmen | Host verteilt | Reliable, JPG 512×384 (höchstens 240 KB), Client holt ein Bild erst, wenn ein Rahmen es zeigt | Event |
| Voice | Client | Steam Voice, unreliable | 20 Hz Pakete |

**Bandbreite-Ziel:** < 16 KB/s pro Client im Normalbetrieb, < 64 KB/s Spitze (Late-Join-Snapshot ausgenommen).

## Late-Join-Snapshot

**Stand:** Der Snapshot ist noch nicht umgesetzt (das Savegame-Format gibt es seit `src/Save/`, es wird dafür noch nicht benutzt). Beitreten während der Sitzung funktioniert trotzdem: Sobald der Host einen Spieler annimmt (`NetSession.PlayerJoined`), schickt jeder Dienst ihm seinen Stand per RPC: Zeit (`TimeService`), Brände und Gefahrenstufe (`FireSystem`), Vertrauen und Gutschriften (`EconomyService`), geleerte Sammelstellen (`ResourceNodes`), Schlafende (`SleepService`), Werkzeuge (`ToolService`), Turm (`TowerRepair`), Lager (`Stockpile`), Stationen (`CraftService`), Bestellungen (`OrderService`), Auftrag (`QuestService`), Tageszähler (`DutyService`), Sättigung (`SurvivalService`). Der Testschritt `net-state` prüft Turm, Auftrag, Lager, Stationen und Bestellungen an einem Nachzügler. Die Figuren verteilt der `MultiplayerSpawner`.

Host serialisiert `WorldSnapshot` (identisch zum Savegame-Format, Kap. 12, ohne Host-lokale Dinge), komprimiert mit Zstd und sendet in 16-KB-Chunks reliable. Der Client baut die Welt auf, während er im Ladebildschirm „Funkverbindung wird hergestellt…“ wartet. Danach stellen sich die Live-Events in die Warteschlange. Zielgrösse: < 300 KB bei voll ausgebautem Turm.

## Disconnect & Persistenz

- Client trennt → seine Figur wird entfernt, Inventar bleibt auf dem Host unter `steam_id` gespeichert und wird beim Rejoin wiederhergestellt. Stand: Die Figur wird entfernt. Lage, Rucksack, Werkzeuge und Sättigung stehen je **Spielername** im Spielstand (`SaveService`, Kennung über Steam-ID offen); wer wieder beitritt, bekommt sie zurück.
- Host speichert alle 5 Echtzeit-Minuten (Autosave, rotierend 3 Slots) + beim Schlafen. Stand: ein Platz (`slot1`), der Host speichert beim Aufwachen, alle 300 s (`save.autosave_interval_s`), beim Verlassen und beim Schliessen des Fensters; Vorgänger als `save.bak`. Rotierende Plätze fehlen.
- Verbindungsaufbau: Hat der Host den Client nach `net.connect_timeout_s` (8 s) nicht angenommen, kehrt der Client mit Hinweis ins Menü zurück.
