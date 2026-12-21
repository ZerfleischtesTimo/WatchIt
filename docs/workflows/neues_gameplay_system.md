# Neues Gameplay-System: von der Idee bis zum Commit

Vorlagen im Code (zuerst lesen, dann nachbauen):

| Vorlage | Zeigt |
|---|---|
| `godot/src/World/SleepService.cs` + `Bed.cs` | Kleinster vollständiger Dienst: Anfrage, Host-Prüfung, Stand an alle, Ablehnung an einen Peer, Interaktionsobjekt |
| `godot/src/World/ResourceNodes.cs` + `ResourceNode.cs` | Viele gleichartige Objekte mit Index als Netz-Kennung, Liste für Nachzügler |
| `godot/src/Fires/FireSystem.cs` + `FireRules.cs` + `Radio.cs` | Host-Simulation pro Frame, reine Formeln getrennt vom Node, Start-Argument für Tests |
| `godot/src/Fires/EconomyService.cs` | Gemeinsamer Zustand (Vertrauen, Gutschriften), den andere Dienste über `Add` ändern |
| `godot/src/Items/InventoryService.cs` + `Inventory.cs` | Zustand pro Spieler, HUD-Meldungen an einen Peer |

## 1. Entwurf festhalten

- Passendes GDD-Kapitel lesen (`docs/gdd/00_index.md` listet sie). Was das Kapitel offen lässt, als Annahme in `NEXT_TODO.md` unter «Bekannte Schwächen» notieren, nicht still entscheiden.
- Umfang klein schneiden: erste Fassung mit Platzhalter-Quadern (wie Feldbett, Feldfunkgerät, Sammelstellen), Modelle später über `neues_modell.md`.

## 2. Daten

Alle Werte kommen aus `data/*.json`. Zwei Fälle:

**a) Werte in `data/tuning.json`** (Regelfall). Neuer Abschnitt oder neue Schlüssel in einem bestehenden Abschnitt, mit `_doc`-Text. Beispiel im Bestand: Abschnitt `sleep` (`start_cot_position_xz`, `start_cot_yaw_deg`, …), die Regeln dazu unter `time.sleep_*`.

- `tuning.json` wird als freier Baum geladen (`Tuning`, Punkt-Pfade). Kein Record in `Defs.cs` nötig.
- Zugriff: `GameData.Tuning.F("pfad")`, `.I`, `.B`, `.S`, `.FArr`, `.Count("liste")`, `.Has`. Listen-Elemente per Index im Pfad: `time.phases.0.id`.
- Ein fehlender Pfad wirft `KeyNotFoundException`. Darum **jeden Pfad, den der Code liest, in `godot/src/Debug/SelfTest.cs` eintragen** (siehe Schritt 8).

**b) Eigene Datei oder neue Felder in einer anderen Datei** (`fires.json`, `world.json`, `daylight.json`, …). Diese Dateien werden streng in Records geladen: Ein unbekanntes Feld ist ein Ladefehler (`UnmappedMemberHandling.Disallow` in `godot/src/Core/GameDb.cs`).

- Neues Feld: Property im passenden Record in `godot/src/Core/Defs.cs`. JSON `snake_case` wird automatisch auf `PascalCase` abgebildet; Pflichtfelder mit `required`, Sonderfälle mit `[JsonPropertyName("…")]` (wie `_doc`).
- Neue Datei: zusätzlich in `GameDb.cs` den Namen in `FileNames`, eine Property und die `Parse<…>`-Zeile ergänzen (Vorlage: `daylight`).
- Prüfregeln in `tools/data/lint_data.py` ergänzen (Vorlage: Block `# --- daylight.json ---`).
- Anzeigenamen in den Daten (`label_de`, `label_en`) werden von `gen_strings.py` automatisch zu Schlüsseln: `name_key`, sonst `<DATEINAME>_<ID>` in Grossbuchstaben (z. B. `FURNITURE_BED_COT`, `WORLD_N`).

Danach:

```
python tools/data/lint_data.py
python tools/balancing/sim.py
```

- Lint: letzte Zeile «Lint: 0 Fehler, …», Exit-Code 0.
- Sim: In der Ausgabe darf keine Zeile mit `FAIL` stehen, im Report `docs/balancing/sim_report.md` unter «Zielprüfung» kein «VERFEHLT». **Die Sim setzt keinen Exit-Code**, also die Ausgabe lesen. Report mit committen.
- Betrifft das System die Balance (Raten, Belohnungen, Kosten), gehört die Formel auch in `tools/balancing/sim.py`. Vorlage: `FireRules.cs` rechnet nach denselben Werten wie die Sim.

## 3. Reine Logik vom Node trennen

Formeln und Regeln als statische Methoden oder eigene Klasse ohne Szenenbaum, damit der Selbsttest sie prüfen kann:

- `FireRules` (Brandrate, Stufe nach Alter, Belohnung, Peilung, Sektor)
- `Inventory` (Gewicht, Stapel)
- `SleepService.CanSleepAt(hour, allowedFrom, wake)`, `DayLight.LampFactor`, `EconomyService.RankFor`

## 4. Dienst als Node in `Game.tscn`

Datei unter `godot/src/<Bereich>/<Name>.cs`, Namespace `SmokeSpotters.<Bereich>`, `public partial class <Name> : Node` (oder `Node3D`, wenn Kinder in der Welt stehen).

Muster wie im Bestand:

- `public static <Name>? Current { get; private set; }`, gesetzt in `_EnterTree`, in `_ExitTree` wieder auf `null` (nur wenn `Current == this`).
- Nachbarn über exportierte Pfade: `[Export] public NodePath WorldPath = "../World";`, `InventoryPath = "../Inventory"`, `PlayersPath = "../Players"`, `EconomyPath = "../Economy"`.
- Ereignisse in `_Ready` abonnieren und in `_ExitTree` wieder abmelden: `NetSession.Instance.PlayerJoined` / `PlayerLeft`, `TimeService.Instance.DayChanged` / `PhaseChanged`.
- `public event Action? Changed;` für das HUD, `public string Describe()` für die Testausgabe.
- XML-Kommentar über der Klasse: was der Dienst tut, welches GDD-Kapitel, wer autoritativ ist. Kommentare in ASCII (ae, oe, ue) wie im übrigen Code.
- Feste Objekte in der Welt (bis das Bausystem steht): Lage aus `tuning.json`, Höhe über `TerrainSampler.Find(GetNode(WorldPath))?.HeightAt(x, z)`.

Eintrag in `godot/scenes/game/Game.tscn` (Textdatei, von Hand):

```
[ext_resource type="Script" path="res://src/<Bereich>/<Name>.cs" id="12"]

[node name="<Kurzname>" type="Node3D" parent="."]
script = ExtResource("12")
```

- `load_steps` in der ersten Zeile um 1 erhöhen, `id` fortlaufend.
- Der Node-Name (`Sleep`, `Fires`, `Economy`, `Inventory`, `ResourceNodes`) ist Teil des RPC-Pfads und muss auf allen Peers gleich sein. Kurz halten, nicht mehr umbenennen.
- Reihenfolge im Bestand: `World`, `DayLight`, `ForestCollision`, `Inventory`, `ResourceNodes`, `Sleep`, `Economy`, `Fires`, dann `Players`, `Spawner`, `Hud`, `PauseMenu`. Ein Dienst steht unter denen, die er in `_Ready` benutzt.
- Autoloads (`project.godot`) nur für Dinge, die auch im Menü leben (`GameData`, `Settings`, `SteamService`, `NetSession`, `LobbyService`, `TimeService`, `DevConsole`, `SelfTest`, `DevCapture`). Spiel-Dienste gehören in `Game.tscn`.

## 5. Netz: Host-autoritativ, so wie es im Code steht

Grundsatz: Der Host entscheidet. Clients fragen an. Bewegung (Spieler) ist client-autoritativ und nicht Teil dieses Musters.

**Anfrage des lokalen Spielers** (Vorlage `SleepService.RequestToggle`, `ResourceNodes.RequestGather`, `FireSystem.RequestMark`):

```
public void RequestX(int arg)
{
    if (NetSession.Instance.IsHost) Handle(Multiplayer.GetUniqueId(), arg);
    else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.XRequest, arg);
}

[Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
private void XRequest(int arg)
{
    if (NetSession.Instance.IsHost) Handle(Multiplayer.GetRemoteSenderId(), arg);
}
```

**Prüfung beim Host** (`Handle`, `Gather`, `Mark`, `Report`):

- Spieler-Node holen: `_players.GetNodeOrNull<PlayerController>(peer.ToString())`, sonst abbrechen.
- Reichweite: `player.EyePosition.DistanceTo(ziel) > t.F("interact.range_m") + t.F("interact.host_range_slack_m")` → ablehnen.
- Zustand prüfen (schon geleert, Uhrzeit, Rucksack voll …).
- Ablehnung als HUD-Meldung nur an diesen Peer: `_inventory.Tell(peer, "HUD_TOO_FAR")` (Übersetzungsschlüssel, der Empfänger übersetzt selbst).
- Jede Entscheidung loggen: `GD.Print($"[Bereich] …")` mit festem Präfix (`[Schlaf]`, `[Sammeln]`, `[Brand]`). Die Tests suchen nach diesen Zeilen, Wortlaut also nicht nebenbei ändern.

**Stand an alle** (`Publish` / `SetState`):

```
private void Publish()
{
    Apply(stand);                                             // Host wendet lokal an
    if (!NetSession.Instance.IsSolo) Rpc(MethodName.Apply, stand);
}

[Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
private void Apply(int[] stand)
{
    if (!NetSession.Instance.IsHost) { /* eigene Kopie ersetzen */ }
    Changed?.Invoke();
}
```

- RPCs laufen nicht lokal mit (kein `CallLocal` im Bestand): Der Host ruft die Methode selbst auf und schickt sie dann. Im Solo-Spiel wird nichts geschickt (`IsSolo`).
- Antwort an genau einen Peer: `if (peer == Multiplayer.GetUniqueId()) Methode(…); else RpcId(peer, MethodName.Methode, …);` (so `SleepService.Refused`, `FireSystem.Rewarded`; `InventoryService.Send` kapselt dasselbe).
- Alles `Reliable`. `UnreliableOrdered` nur für laufende Abgleiche wie `TimeService.SyncTime`.
- Argumente: einfache Typen, `Vector3`, `int[]`, `Godot.Collections.Dictionary`. Als Kennung reicht ein Index oder eine Id, wenn alle Peers dieselbe Liste aus denselben Daten aufbauen (`ResourceNodes`: fester Startwert `interact.node_seed`).
- Zustand anderer Dienste nur über deren Host-Methoden ändern: `_inventory.Give(peer, id, n)`, `_inventory.Take(…)`, `_economy.Add(trust, credits)`.

**Simulation beim Host** (`FireSystem._Process`):

```
if (!NetSession.Instance.IsHost) return;
var minutes = TimeService.Instance.GameMinutesFor(delta);
if (minutes <= 0f) return;
```

Immer in Spielminuten rechnen, damit Zeitraffer (`--time-scale`, Schlafen) stimmt.

## 6. Nachzügler (Late-Join)

Es gibt keinen zentralen Snapshot. Jeder Dienst schickt seinen Stand selbst, sobald ein Spieler dazukommt:

```
private void OnPlayerJoined(long peer)
{
    if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
    RpcId(peer, MethodName.Apply, stand);
}
```

Vorlagen: `EconomyService.OnPlayerJoined` (ein Aufruf), `ResourceNodes.OnPlayerJoined` (Liste der geleerten Stellen), `FireSystem.OnPlayerJoined` (ein Aufruf pro Brand), `TimeService` (Uhr).

Wer geht: `NetSession.Instance.PlayerLeft`. Die Spielerliste des Hosts ist erst nach dem Signal nachgeführt, darum in `SleepService.OnPlayerLeft` `Callable.From(Publish).CallDeferred()`.

## 7. Interaktion, HUD und Texte

**Interaktionsobjekt** (Vorlage `Bed.cs`): `StaticBody3D`, das `IInteractable` (`godot/src/Player/IInteractable.cs`) umsetzt.

- `CollisionLayer = WorldLayer | Interactor.InteractLayer` (steht im Weg und ist bedienbar), `CollisionMask = 0`.
- `PromptText` (übersetzt), `HoldTimeS` (0 = sofort), `Available`, `Interact()` ruft nur `dienst.RequestX()` auf.
- Blickstrahl, Halten und Fortschritt macht `godot/src/Player/Interactor.cs`.

**HUD** ist vorläufig `godot/src/UI/DebugHud.cs`: abonniert `Changed` der Dienste, zeigt Meldungen über `InventoryService.Notice`. Meldung für den lokalen Spieler: `_inventory.ShowLocal(text)`, für einen bestimmten Peer vom Host aus: `_inventory.Tell(peer, "SCHLUESSEL")`.

**Texte** nie fest im Code:

1. Zeile in `locale/strings_manual.csv` anhängen, Format `SCHLUESSEL,englisch,deutsch`. Platzhalter `{0}`, `{1}` für `string.Format`. Enthält ein Text ein Komma, das Feld in Anführungszeichen setzen.
2. Erzeugen und importieren (headless):

```
python tools/data/gen_strings.py
source tools/test/godot_env.sh
"$GODOT" --headless --path "$ROOT/godot" --import
```

3. Im Code `Tr("SCHLUESSEL")`.

`godot/locale/strings.csv` ist generiert und wird committet. Die `.translation`-Dateien stehen in `.gitignore`: Ohne `--import` fehlen die Übersetzungen, und der Selbsttest meldet «Text … vorhanden» als Fehler.

**Dev-Konsole** (optional, nur Debug-Builds): `DevConsole.Instance.Register("name", "name <arg>", "Hilfetext", args => "Antwort");` in `_Ready` (Vorlage `InventoryService`: `give`, `inv`).

## 8. Selbsttest ergänzen (`godot/src/Debug/SelfTest.cs`)

- Jeden neuen Tuning-Pfad: `Check(t.Has(path) && t.F(path) is var _, $"tuning '{path}' vorhanden")` (Listen in `TestTuning`, `TestFires`, `TestInventory`).
- Jeden neuen Textschlüssel: `Check(Tr(key) != key, $"Text {key} vorhanden")`.
- Die reinen Formeln aus Schritt 3 mit festen Erwartungen (Vorlage: `FireRules.Reward(t, 0, "near", 1)` ergibt 24 CR und 2 V).
- Neue Abschnitte mit `Section("Name", TestName);` in `Run()` anmelden.
- Neue Szenen in `TestScenes`.

## 9. Bot, Startargumente und NETSTATE für headless Tests

Die Engine-Tests steuern das Spiel nur über Startargumente (nach `--`) und lesen die Log-Ausgabe.

- **Argumente lesen:** `CmdArgs.Has("name")`, `CmdArgs.Get("name")`, `CmdArgs.GetFloat("name", vorgabe)` (`godot/src/Core/CmdArgs.cs`).
- **Bot-Verhalten:** neues Flag `--bot-<x>` (zusätzlich zu `--bot`).
  - Bewegung in `PlayerController.BotInput` (`godot/src/Player/PlayerController.cs`): Ziel anlaufen mit `BotApproach(position)` (so `--bot-gather`, `--bot-sleep`, `--bot-report`).
  - Auslösen in `Interactor._PhysicsProcess`: Das Flag in die Bedingung `holding` aufnehmen. Lange Haltezeiten kürzt `--bot-hold-scale=0.2` ab.
- **Startzustand für Tests** im Dienst selbst, nur im Debug-Build und nur beim Host (Vorlage `--fire-at=peilung,distanz`): `if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("…"))`.
- Vorhandene Helfer: `--hour=5.6` (Startzeit), `--time-scale=60`, `--tp=x,y,z,gier` (Startpunkt), `--quit-after=14` (Sekunden, dann NETSTATE ausgeben und beenden), `--settings=user://x.cfg`, `--build-hash=…`. `--tp`, `--time-scale`, `--fire-at`, `--build-hash` wirken nur in Debug-Builds.
- **NETSTATE:** `GameWorld.ReportAndQuit` (`godot/src/World/GameWorld.cs`) gibt beim Ablauf von `--quit-after` eine Zeile aus. Aktuell:

```
NETSTATE role=… me=… build=… players=N <id>:<x>,<y>,<z>:<name> … trunks=… inv=… hostinv=… nodes=<leer>/<alle> sleep=<schlafend>/<alle> fires=<id>:s<stufe>[m][r],… eco=<vertrauen>/<gutschriften>/<rang> time=running/<tag>/<hh:mm>/<phase>
```

  Den neuen Dienst als `schluessel={GetNode<…>("Knoten").Describe()}` einfügen. `Describe()` ohne Leerzeichen, «-» für leer. Neue Felder **vor** `time=` einfügen oder die Muster in `run_tests.sh` mitprüfen: Mehrere Tests greifen mit regulären Ausdrücken auf die Reihenfolge zu (z. B. `sleep=0/1 .*time=running/2/06:…`, `fires=… eco=…`).
- Neue Argumente in `README.md` (Abschnitt «Spielen und Testen») nachtragen.

## 10. Eintrag in `tools/test/run_tests.sh`

Zwei Blöcke nach dem Muster der vorhandenen: einer solo, einer im Netz (innerhalb von `if [[ "${1:-}" != "--skip-net" ]]`).

Solo (Vorlage «Schlafen (Solo, headless)»):

```
step "Mein System (Solo, headless)"
"$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-mein --quit-after=14 \
  --settings=user://nettest_host.cfg >"$LOG/mein.log" 2>&1 || true
if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/mein.log"; then echo "Fehler im Log: $LOG/mein.log"; exit 1; fi
grep -o -E "mein=<erwartung>" "$LOG/mein.log" || { echo "Beschreibung des Fehlers, Log: $LOG/mein.log"; exit 1; }
```

Netz (Vorlage «Schlafen im Netz»): Host im Hintergrund mit längerem `--quit-after`, `sleep 4`, dann der Client mit `--join=127.0.0.1` und kürzerem `--quit-after`, `wait $HOST_PID`. Host benutzt `user://nettest_host.cfg`, Client `user://nettest_client.cfg`. Geprüft wird:

- beim Host die Log-Zeile der Entscheidung (`[Bereich] …`),
- beim Client die NETSTATE-Zeile (er muss den Stand des Hosts haben).

Wird der Vergleich zwischen Host und Client aufwendiger, ein eigenes Skript `tools/test/check_<x>.py <host.log> <client.log>` schreiben (Vorlagen: `check_netstate.py`, `check_gather.py`, `check_pos.py`).

Den Schritt zuerst von Hand laufen lassen (siehe `test_und_release.md`, «Einzelnen Schritt wiederholen»), dann den ganzen Lauf.

## 11. Doku

- GDD-Kapitel des Systems: Stand und Abweichungen vom Entwurf nachtragen.
- `docs/gdd/12_architecture.md`: Ordnerliste (`src/…`) und die Testliste unter «Tests & CI».
- `docs/gdd/13_milestones.md`: Stand-Vermerk am Meilenstein.
- `README.md`: neue Startargumente, neue Werkzeuge.
- `NEXT_TODO.md`: «Fertig» (was es kann), «Bekannte Schwächen» (ehrlich: was nur per Bot geprüft ist, was fehlt), «Nächste Arbeitspakete».

## 12. Abschluss

```
tools/test/run_tests.sh
git add <eigene Dateien>
git commit -m "Kurze deutsche Meldung"
git push
tools/build/export_build.sh
```

## Checkliste

- [ ] Werte stehen in `data/*.json` (mit `_doc`), keine Zahl im Code
- [ ] Neue Felder ausserhalb von `tuning.json`: Record in `Defs.cs`, neue Datei auch in `GameDb.cs`
- [ ] `lint_data.py` ergänzt und grün; `sim.py` ohne `FAIL`, Report committet
- [ ] Formeln als statische Methoden, vom Selbsttest geprüft
- [ ] Dienst-Node in `Game.tscn` (`load_steps`, `ext_resource`, Node), `Current`, Ereignisse in `_ExitTree` abgemeldet
- [ ] Anfrage → Host prüft (Spieler, Reichweite, Zustand) → Stand an alle; im Solo kein RPC
- [ ] Nachzügler bekommen den Stand (`PlayerJoined`), Abgang ist behandelt (`PlayerLeft`)
- [ ] Texte in `locale/strings_manual.csv`, `gen_strings.py` und `--import` gelaufen
- [ ] `SelfTest.cs`: alle neuen Tuning-Pfade und Textschlüssel
- [ ] Bot-Flag, `Describe()`, NETSTATE-Feld; README-Argumentliste
- [ ] `run_tests.sh`: Schritt solo und im Netz; «ALLE TESTS OK»
- [ ] GDD, `12_architecture.md`, `NEXT_TODO.md` nachgeführt (inklusive Schwächen)
- [ ] Commit, Push, `export_build.sh`
