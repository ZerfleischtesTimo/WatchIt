# Neues Gameplay-System: von der Idee bis zum Commit

Vorlagen im Code (zuerst lesen, dann nachbauen):

| Vorlage | Zeigt |
|---|---|
| `godot/src/World/SleepService.cs` + `Bed.cs` | Kleinster vollständiger Dienst: Anfrage, Host-Prüfung, Stand an alle, Ablehnung an einen Peer, Interaktionsobjekt |
| `godot/src/World/ResourceNodes.cs` + `ResourceNode.cs` | Viele gleichartige Objekte mit Index als Netz-Kennung, Liste für Nachzügler |
| `godot/src/Fires/FireSystem.cs` + `FireRules.cs` + `Radio.cs` | Host-Simulation pro Frame, reine Formeln getrennt vom Node, Start-Argument für Tests |
| `godot/src/Fires/EconomyService.cs` | Gemeinsamer Zustand (Vertrauen, Gutschriften), den andere Dienste über `Add` ändern |
| `godot/src/Items/InventoryService.cs` + `Inventory.cs` | Zustand pro Spieler, HUD-Meldungen an einen Peer |
| `godot/src/Player/SurvivalService.cs` | Zustand pro Spieler, der nur dem Besitzer geschickt wird und nur bei spürbarer Änderung; Verbrauch in Spielstunden; Start-Schalter für Tests (`--hunger`) |
| `godot/src/Build/CraftService.cs` + `CraftStation.cs`, `godot/src/Items/OrderService.cs` | Station mit Liste im HUD (öffnen, wählen, schliessen beim Weggehen), Test-Bot mit Wiederholung |
| `godot/src/Core/QuestService.cs` | Dienst, der nur auf Ereignisse anderer Dienste hört; reine Regeln (`QuestRules`) im selben File |
| `godot/src/Fires/FireSystem.Danger.cs` + `FireRules.Danger.cs` | Erweiterung eines bestehenden Dienstes als `partial`-Datei statt eines neuen Knotens |

## 1. Entwurf festhalten

- Passendes GDD-Kapitel lesen (`docs/gdd/00_index.md` listet sie). Was das Kapitel offen lässt, als Annahme in `NEXT_TODO.md` unter «Bekannte Schwächen» notieren, nicht still entscheiden.
- Umfang klein schneiden: erste Fassung mit Platzhalter-Quadern (wie Feldbett, Feldfunkgerät, Sammelstellen), Modelle später über `neues_modell.md`.

## 2. Daten

Alle Werte kommen aus `data/*.json`. Zwei Fälle:

**a) Werte in `data/tuning.json`** (Regelfall). Neuer Abschnitt oder neue Schlüssel in einem bestehenden Abschnitt, mit `_doc`-Text. Beispiel im Bestand: Abschnitt `sleep` (`start_cot_position_xz`, `start_cot_yaw_deg`, …), die Regeln dazu unter `time.sleep_*`.

- `tuning.json` wird als freier Baum geladen (`Tuning`, Punkt-Pfade). Kein Record in `Defs.cs` nötig.
- Zugriff: `GameData.Tuning.F("pfad")`, `.I`, `.B`, `.S`, `.FArr`, `.Count("liste")`, `.Has`. Listen-Elemente per Index im Pfad: `time.phases.0.id`.
- Szenen, Bilder, Klänge, Shader immer mit `Res.Load<T>(pfad)` laden (`Core/Res.cs`), nie mit `GD.Load`: Sonst räumt .NET die Hülle weg, während Godot sie noch benutzt («Handle is not initialized», selten und zufällig).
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
- Sim: In der Ausgabe darf keine Zeile mit `FAIL` stehen, im Report `docs/balancing/sim_report.md` unter «Zielprüfung» kein «VERFEHLT». Exit-Code 1, wenn ein Ziel verfehlt ist. Report mit committen.
- Betrifft das System die Balance (Raten, Belohnungen, Kosten), gehört die Formel auch in `tools/balancing/sim.py`. Vorlage: `FireRules.cs` rechnet nach denselben Werten wie die Sim. **Kommt die Formel nicht in die Sim, die Abweichung in `docs/balancing/sim_vs_spiel.md` eintragen** (Sim-Stelle, Spiel-Stelle, Auswirkung, Vorschlag). Am 21.12.2026 sind so Hunger, Aufträge, Werkbank, Kochen und Bestellen neben der Sim entstanden.

**c) Neue Streu-Schicht** (`tuning.json → scatter.layers`, `World/Scatter.cs`): immer **ans Ende** der Liste. Der Startwert einer Schicht ist `scatter.seed + Index × 7919`; eine eingeschobene Schicht verschiebt den Index aller folgenden und würfelt deren Lage neu. Das ändert das Bild der Welt und bricht den Schritt `forest` (Test-Kiefer aus der Schicht `pine`). Mit `collide: [Radius, Höhe]` wird der Stamm fest (`ForestCollision.AddTrunk`). Feste Objekte am Turm (neue Station, Brett, Kiste) bekommen einen Kreis in `scatter.clearings`. Einen Testbaum findet `--list-scatter=<schicht>`.

## 3. Reine Logik vom Node trennen

Formeln und Regeln als statische Methoden oder eigene Klasse ohne Szenenbaum, damit der Selbsttest sie prüfen kann:

- `FireRules` (Brandrate, Stufe nach Alter, Belohnung, Peilung, Sektor; Gefahrenstufe in `FireRules.Danger.cs`)
- `Inventory` (Gewicht, Stapel)
- `SleepService.CanSleepAt(hour, allowedFrom, wake)`, `DayLight.LampFactor`, `EconomyService.RankFor`
- `SurvivalService.Decayed`, `Eaten`, `StageOf` (statisch im Dienst), `QuestRules`, `CraftService.CookRecipes`, `OrderService.Check`

Wächst ein Dienst, den Zusatz in eine eigene `partial`-Datei legen (`FireSystem.Danger.cs`, `DebugHud.Survival.cs`, `SelfTest.Cook.cs`). Das hält die Änderung klein und vermeidet Konflikte, wenn mehrere Sessions gleichzeitig an `DebugHud.cs` oder `SelfTest.cs` arbeiten.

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
- Reihenfolge im Bestand: `World`, `VegetationTint`, `DayLight`, `ForestCollision`, `Inventory`, `Tools`, `ResourceNodes`, `Sleep`, `Camp`, `Economy`, `Fires`, `Repair`, `Storage`, `Craft`, `Audio`, `Duty`, `Survival`, `Orders`, `Quests`, `Save`, dann `Players`, `Spawner`, `Hud`, `PauseMenu`. Ein Dienst steht unter denen, die er in `_Ready` benutzt; `Save` steht zuletzt, weil es alle anderen liest.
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

Den Nachzügler-Stand prüft der Schritt `net-state`: neues NETSTATE-Feld dort in die Liste `("tower", "quest", "store", "craft", "orders")` aufnehmen und dem Host einen Startzustand per Schalter geben.

**Zustand pro Spieler** (Vorlage `SurvivalService`): Der Host hält ein Dictionary je Peer, legt den Eintrag in `OnPlayerJoined` an (auch für sich selbst: in `_Ready` über alle vorhandenen Spieler laufen) und schickt mit `RpcId(peer, …)` nur dem Besitzer. Bei Werten, die sich jedes Bild ändern, nur schicken, wenn sich die Anzeige ändert (ganzer Punkt, neue Stufe).

**Spielstand:** Ein Dienst mit Zustand braucht ein Feld in `godot/src/Save/SaveData.cs` (mit Vorgabe, damit ältere Stände laden), eine Methode zum Auslesen und ein `Restore(…)`, das `SaveService` in der richtigen Reihenfolge aufruft (nach den Diensten, von denen er abhängt). Was aus anderem Zustand folgt (Gefahrenstufe aus dem Tag), wird nicht gespeichert. Der Schritt `save` vergleicht die NETSTATE-Felder vor und nach dem Laden.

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
  - **Anfragen wiederholen.** Ein Bot, der selbst eine Anfrage stellt (nicht über das Halten von E), fragt alle 2 s erneut, bis das Ziel erreicht ist. Grund: Als frisch beigetretener Client kann die erste Anfrage beim Host ankommen, bevor dieser die Lage des Spielers kennt; er lehnt sie ab, und ohne Wiederholung scheitert der Netz-Schritt sporadisch. Vorlage `CraftService` (`--bot-craft`) und `OrderService` (`--bot-order`):

```
if (!CmdArgs.Has("bot-x")) return;
_botRetry -= (float)delta;
if (_botRetry > 0f) return;
_botRetry = 2f;
RequestX(CmdArgs.Get("bot-x"));
```

    Der Host muss die doppelte Anfrage vertragen (schon bestellt, schon vorhanden, Material fehlt → ablehnen ohne Nebenwirkung). Bei Halte-Aktionen macht dasselbe `Interactor` (`--bot-store`: nach 2 s ohne Erfolg neu ansetzen), beim Essen `SurvivalService.BotEat` (`--bot-eat-s`).
  - Ein Bot-Schalter mit Wert (`--bot-craft=<rezept>`, `--bot-order=<id>`, `--bot-eat=<nahrung>`) deckt mehrere Fälle mit einem Schalter ab: `--bot-craft` gilt für jede Station des `CraftService`, auch für die Kochrezepte.
- **Startzustand für Tests** im Dienst selbst, nur im Debug-Build und nur beim Host (Vorlage `--fire-at=peilung,distanz`): `if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("…"))`. Jeder Dienst mit Zustand braucht so einen Schalter, sonst lassen sich `save` und `net-state` nicht prüfen (Vorlagen: `--stock`, `--sawhorse`, `--repaired`, `--quest`, `--order`, `--delivered`, `--tools`, `--hunger`, `--danger`).
- Vorhandene Helfer: `--hour=5.6` (Startzeit), `--time-scale=60`, `--tp=x,y,z,gier` (Startpunkt), `--quit-after=14` (Sekunden, dann NETSTATE ausgeben und beenden), `--settings=user://x.cfg`, `--build-hash=…`, `--give=`, `--give-all=`, `--no-save`. Vollständige Liste mit Wirkung: `test_und_release.md`, Abschnitt «Startargumente für Tests und Entwicklung».
- **NETSTATE:** `GameWorld.ReportAndQuit` (`godot/src/World/GameWorld.cs`) gibt beim Ablauf von `--quit-after` eine Zeile aus. Aktuell:

```
NETSTATE role=… me=… build=… players=N <id>:<x>,<y>,<z>:<name> … trunks=… inv=… hostinv=… nodes=<leer>/<alle> sleep=<schlafend>/<alle> fires=<id>:s<stufe>[m][r],… danger=<1-5> eco=<vertrauen>/<gutschriften>/<rang> tool=<hand>:<besitz> tower=<stufe>:<erledigt>/<alle> quest=<id>:<n>/<ziel> store=… craft=… orders=<wartend>/<geliefert> duty=<meldung>/<meldungen>/<waldbraende> food=<saettigung> time=running/<tag>/<hh:mm>/<phase>
```

  Den neuen Dienst als `schluessel={GetNode<…>("Knoten").Describe()}` einfügen (bei Diensten mit `Current`: `{X.Current?.Describe() ?? "?"}`). `Describe()` ohne Leerzeichen, «-» für leer. Neue Felder **direkt vor** `time=` einfügen. Wer ein Feld weiter vorn einfügt, muss diese Muster in `run_tests.sh` im selben Commit anpassen, weil sie zwei Felder als direkte Nachbarn erwarten:

| Muster | Schritt | Bricht, wenn |
|---|---|---|
| `fires=… danger=[0-9] eco=…` | `fire`, `report`, `net-report`, `danger` | zwischen `fires=`, `danger=` und `eco=` etwas eingefügt wird (so geschehen beim Einbau von `danger=`: alle Muster `fires=… eco=` mussten nachgezogen werden) |
| `inv=… hostinv=… nodes=…` | `gather` | zwischen diesen dreien etwas eingefügt wird |
| `tower=… quest=…` | `quests` | zwischen `tower=` und `quest=` etwas eingefügt wird |
| `orders=… duty=` | `orders`, `net-order` | zwischen `orders=` und `duty=` etwas eingefügt wird |
| `food=… time=` | `food`, `cook`, `net-food` | nach `food=` ein Feld vor `time=` kommt: dann diese Muster auf `food=… .*time=` umstellen |
| `craft=workbench ` / `store=… ` (mit Leerzeichen am Ende) | `craft`, `cook`, `store`, `net-store`, `net-craft` | das Feld ans Zeilenende rückt |
| eine Regex über die ganze Zeile (`inv … nodes … fires danger eco tool tower quest store craft orders duty food time`) | `save` (Python im Skript) | **jedes** neue Feld zwischen `fires=` und `time=`. Dort als Gruppe aufnehmen, wenn das Feld gespeichert wird, sonst als optionalen Teil (Vorlage: `(?:aim=\S+ )?` für das Fernglas) |
| Liste `("tower", "quest", "store", "craft", "orders")` | `net-state` (Python im Skript) | nie durch die Reihenfolge; neues Feld von Hand in die Liste |

  Muster mit `.*` zwischen zwei Feldern (`sleep=0/1 .*time=`, `inv=- .*craft=workbench`, `eco=… .*duty=…`) vertragen neue Felder. Beim Schreiben neuer Muster darum `.*` zwischen nicht benachbarten Feldern setzen und direkte Nachbarschaft nur dort verlangen, wo sie etwas aussagt. `tools/test/check_netstate.py` und `check_gather.py` lesen einzelne Felder und hängen nicht an der Reihenfolge.
- Neue Argumente in `README.md` (Abschnitt «Spielen und Testen») nachtragen.

## 10. Eintrag in `tools/test/run_tests.sh`

Zwei Blöcke nach dem Muster der vorhandenen: einer solo, einer im Netz (innerhalb von `if [[ $SKIP_NET -eq 0 ]]`). Der Schrittname kommt an **vier** Stellen: Feld `STEPS_SOLO` bzw. `STEPS_NET` (daraus entstehen `--list` und die Prüfung von `--only`), die Namensliste im Kopfkommentar, eine Zeile im Kopfkommentar, was der Schritt prüft, und der Block selbst.

Solo (Vorlage «Schlafen (Solo, headless)»):

```
if step mein "Mein System (Solo, headless)"; then
  "$GODOT" --headless --path "$ROOT/godot" -- --no-steam --no-save --solo --bot --bot-mein --quit-after=14 \
    --settings=user://nettest_host.cfg >"$LOG/mein.log" 2>&1 || true
  if grep -q -E "SCRIPT ERROR|^ERROR:" "$LOG/mein.log"; then echo "Fehler im Log: $LOG/mein.log"; exit 1; fi
  grep -o -E "mein=<erwartung>" "$LOG/mein.log" || { echo "Beschreibung des Fehlers, Log: $LOG/mein.log"; exit 1; }
fi
```

- Mehrere Läufe mit denselben Grundargumenten: eine kleine Funktion im Block (`run_craft`, `run_cook`, `run_tool`), die auch die Fehlerprüfung des Logs macht.
- Erwartungen, die aus den Daten gerechnet und nicht in der Engine gemessen sind, mit `# TODO Erwartung ungemessen: …` kennzeichnen und nach dem ersten grünen Lauf den Vermerk entfernen. Zahlen mit Spielraum prüfen (`food=5[0-8]`), weil die Uhr während des Laufs weiterläuft.
- Auch den Gegenfall prüfen (ohne Material keine Axt, Rohes nicht essbar): `if grep -q -F "…" …; then exit 1; fi`.

Netz (Vorlage «Schlafen im Netz»): Host im Hintergrund mit längerem `--quit-after`, `sleep 4`, dann der Client mit `--join=127.0.0.1` und kürzerem `--quit-after`, `wait $HOST_PID`. Host benutzt `user://nettest_host.cfg`, Client `user://nettest_client.cfg`. Für den Regelfall «Host mit Startzustand, Client-Bot stellt eine Anfrage» gibt es `net_pair <kennung> "<Host-Argumente>" "<Client-Argumente>"` (Vorlagen `net-food`, `net-order`, `net-craft`, `net-cook`); die Logs heissen dann `host_<kennung>.log` und `client_<kennung>.log`. Material für den Client gibt der Host mit `--give-all=` (ein `--give=` beim Client wirkt nicht, nur der Host setzt Startzustände). Anfragen des Clients erkennt man im Host-Log an `Peer [0-9]{2,}`. Geprüft wird:

- beim Host die Log-Zeile der Entscheidung (`[Bereich] …`),
- beim Client die NETSTATE-Zeile (er muss den Stand des Hosts haben).

Wird der Vergleich zwischen Host und Client aufwendiger, ein eigenes Skript `tools/test/check_<x>.py <host.log> <client.log>` schreiben (Vorlagen: `check_netstate.py`, `check_gather.py`, `check_pos.py`).

Den Schritt zuerst von Hand laufen lassen (siehe `test_und_release.md`, «Einzelnen Schritt wiederholen»), dann den ganzen Lauf.

## 11. Doku

- GDD-Kapitel des Systems: Stand und Abweichungen vom Entwurf nachtragen.
- `docs/gdd/12_architecture.md`: Ordnerliste (`src/…`), Knotenliste von `Game.tscn`, Zeile in der Dienst-Tabelle, NETSTATE-Tabelle und die Testliste unter «Tests & CI».
- `docs/workflows/test_und_release.md`: Zeile in der Schritt-Tabelle, neue Schalter in «Startargumente», neue feste Erwartungen im Absatz «Feste Erwartungen hängen an den Daten».
- `docs/balancing/sim_vs_spiel.md`: neue oder behobene Abweichung zur Sim.
- `docs/plan_kernloop.md`: Stand des Pakets, falls das System dort geführt ist.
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
- [ ] `lint_data.py` ergänzt und grün; `sim.py` ohne `FAIL`, Report committet; Abweichung zur Sim in `sim_vs_spiel.md`
- [ ] Neue Streu-Schicht am Ende von `scatter.layers`; festes Objekt am Turm hat einen Kreis in `scatter.clearings`
- [ ] Formeln als statische Methoden, vom Selbsttest geprüft
- [ ] Dienst-Node in `Game.tscn` (`load_steps`, `ext_resource`, Node), `Current`, Ereignisse in `_ExitTree` abgemeldet
- [ ] Anfrage → Host prüft (Spieler, Reichweite, Zustand) → Stand an alle; im Solo kein RPC
- [ ] Nachzügler bekommen den Stand (`PlayerJoined`), Abgang ist behandelt (`PlayerLeft`)
- [ ] Texte in `locale/strings_manual.csv`, `gen_strings.py` und `--import` gelaufen
- [ ] `SelfTest.cs`: alle neuen Tuning-Pfade und Textschlüssel
- [ ] Bot-Flag (eigene Anfragen alle 2 s wiederholt), Start-Schalter für den Zustand, `Describe()`, NETSTATE-Feld direkt vor `time=`; Schalter in `test_und_release.md` und README
- [ ] Zustand im Spielstand (`SaveData.cs`, `Restore`), Schritte `save` und `net-state` um das Feld ergänzt
- [ ] `run_tests.sh`: Schritt solo und im Netz, Name in `STEPS_*` und im Kopfkommentar; «ALLE TESTS OK»
- [ ] GDD, `12_architecture.md`, `NEXT_TODO.md` nachgeführt (inklusive Schwächen)
- [ ] Commit, Push, `export_build.sh`
