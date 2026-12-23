using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.World;

namespace SmokeSpotters.Core;

/// <summary>
/// Reine Regeln der Auftraege (<c>quests.json</c>), ohne Szenenbaum und damit im Selbsttest pruefbar:
/// Fortschritt eines Ziels aus Zaehlern und Zustand, und wie weit die feste Reihe damit kommt.
/// </summary>
public static class QuestRules
{
    public const string Gathered = "gathered", Stored = "stored", Repaired = "repaired", Reported = "reported", Checkin = "checkin", Slept = "slept", OwnsTool = "owns_tool", TowerStage = "tower_stage";
    /// <summary>Ein Moebel oder Bauteil frei gesetzt (BuildService; target = Id aus furniture.json oder buildparts.json, zaehlt seit Spielbeginn).</summary>
    public const string Built = "built";

    /// <summary>Jemand aus dem Team war an einem Ort (target = Id aus <c>quests.places</c>); der Host merkt es sich als Zaehler.</summary>
    public const string Reach = "reach";

    /// <summary>Gestrichene Flaechen (zaehlt seit Spielbeginn), geschlossene Raeume im eigenen Haus (Zustand), Gemuetlichkeit der Station (Zustand, Stufe).</summary>
    public const string Painted = "painted", Rooms = "rooms", Cozy = "cozy";

    public static readonly string[] Types = { Gathered, Stored, Built, Repaired, Reported, Checkin, Slept, OwnsTool, TowerStage, Reach, Painted, Rooms, Cozy };

    /// <summary>
    /// Was die Regeln von der Welt wissen muessen. <see cref="Counters"/> zaehlen Ereignisse seit Spielbeginn
    /// (Schluessel aus <see cref="CounterKey(string, string?)"/>), der Rest ist der Zustand jetzt.
    /// </summary>
    public sealed record State(
        IReadOnlyDictionary<string, int> Counters, Func<string, int> Stored,
        Func<string, bool> Repaired, Func<string, bool> OwnsTool, int TowerStage, int Rooms = 0, int Cozy = 0);

    /// <summary>Zaehlerschluessel eines Ereignis-Ziels («gathered:wood», «reported»); null = das Ziel liest einen Zustand.</summary>
    public static string? CounterKey(string type, string? target = null) => type switch
    {
        Gathered or Built or Reach => $"{type}:{target}",
        Reported or Checkin or Slept or Painted => type,
        _ => null,
    };

    /// <summary>Fortschritt eines Ziels, begrenzt auf 0 bis <c>count</c>. Unbekannte Arten bleiben bei 0.</summary>
    public static int Progress(QuestGoalDef goal, State s)
    {
        var target = goal.Target ?? "";
        var raw = goal.Type switch
        {
            Stored => s.Stored(target),
            Repaired => s.Repaired(target) ? goal.Count : 0,
            OwnsTool => s.OwnsTool(target) ? goal.Count : 0,
            // Die Stufe ist kein Zaehlwert: erreicht oder nicht.
            TowerStage => s.TowerStage >= goal.Count ? goal.Count : 0,
            Rooms => s.Rooms,
            Cozy => s.Cozy,
            _ => CounterKey(goal.Type, goal.Target) is { } key ? s.Counters.GetValueOrDefault(key) : 0,
        };
        return Math.Clamp(raw, 0, goal.Count);
    }

    public static bool Done(QuestGoalDef goal, State s) => Progress(goal, s) >= goal.Count;

    /// <summary>Erster Auftrag ab <paramref name="index"/>, der noch offen ist (Anzahl = alle erledigt). Schon Erfuelltes zaehlt sofort.</summary>
    public static int Advance(IReadOnlyList<QuestStepDef> quests, int index, State s)
    {
        while (index < quests.Count && Done(quests[index].Goal, s)) index++;
        return index;
    }

    public static string LabelKey(QuestStepDef quest) => $"QUESTS_{quest.Id}".ToUpperInvariant();

    /// <summary>Erster Auftrag hinter der Einfuehrung (Anzahl = alles ist Einfuehrung).</summary>
    public static int TutorialEnd(IReadOnlyList<QuestStepDef> quests)
    {
        var at = 0;
        while (at < quests.Count && quests[at].Tutorial) at++;
        return at;
    }

    /// <summary>Werkzeuge, die das Team hat, wenn die Reihe bei <paramref name="index"/> steht: die Belohnungen aller Auftraege davor.</summary>
    public static IReadOnlyList<string> RewardTools(IReadOnlyList<QuestStepDef> quests, int index) =>
        quests.Take(index).Select(q => q.Reward.Tool).OfType<string>().Distinct().ToList();

    /// <summary>Steht <paramref name="pos"/> am Ort? <paramref name="groundY"/> = Gelaendehoehe in der Mitte des Orts.</summary>
    public static bool Inside(QuestPlaceDef place, Vector3 pos, float groundY)
    {
        var (dx, dz) = (pos.X - place.CenterXz[0], pos.Z - place.CenterXz[1]);
        if (dx * dx + dz * dz > place.RadiusM * place.RadiusM) return false;
        return place.MinHeightM is not { } min || pos.Y - groundY >= min;
    }
}

/// <summary>
/// Auftraege (docs/plan_kernloop.md Paket 5, GDD Kap. 02/04): eine feste Reihe aus <c>quests.json</c>, die durch den
/// Kern-Loop fuehrt. Immer genau ein Auftrag ist aktiv, das Team teilt den Fortschritt. Host-autoritativ: Der Host hoert
/// auf die Ereignisse der Dienste, zaehlt, schreibt die Belohnung ueber <see cref="EconomyService"/> gut, gibt Werkzeuge
/// (<c>reward.tool</c>) jedem im Team, auch Nachzueglern (<see cref="GrantTools"/>), und schickt
/// den Stand (aktiver Auftrag, Fortschritt) an alle und an Nachzuegler.
/// Erzaehlt wird ueber Funk (<see cref="UI.RadioCaption"/>): Wird ein Auftrag im laufenden Spiel aktiv, sagt die Zentrale
/// seinen Satz (<c>radio</c>) und es folgt hoechstens ein Bedienhinweis (<c>hint</c>); nach dem Laden und fuer Nachzuegler bleibt es still.
/// Haengt ausserdem den Einstieg (<see cref="IntroService"/>) und die Funk-Tafel an.
/// </summary>
public partial class QuestService : Node
{
    public static QuestService? Current { get; private set; }

    /// <summary>Gruppe der Auftragssaetze in der Funk-Schlange (wartende eines ueberholten Auftrags fallen weg).</summary>
    private const string RadioGroup = "quest";

    [Export] public NodePath EconomyPath = "../Economy";
    [Export] public NodePath NodesPath = "../ResourceNodes";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath WorldPath = "../World";

    /// <summary>Stand hat sich geaendert (alle Peers).</summary>
    public event Action? Changed;
    /// <summary>Ein Auftrag wurde erledigt (alle Peers, nicht beim Laden). Fuer die Meldung im HUD.</summary>
    public event Action<QuestStepDef>? Completed;

    private IReadOnlyList<QuestStepDef> _quests = Array.Empty<QuestStepDef>();
    private EconomyService _economy = null!;
    private ResourceNodes? _nodes;
    // nur Host
    private readonly Dictionary<string, int> _counters = new();
    private bool _restored;
    private float _reachTimer;
    private TerrainSampler? _terrain;
    private List<QuestPlaceDef> _openPlaces = new();
    // jeder Peer: fuer diesen Auftrag ist der Funkspruch schon gesagt (-1 = noch keiner)
    private int _announced = -1;

    /// <summary>Index des aktiven Auftrags; gleich der Anzahl, wenn alle erledigt sind.</summary>
    public int Index { get; private set; }
    public int Progress { get; private set; }
    public QuestStepDef? Active => Index < _quests.Count ? _quests[Index] : null;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _quests = GameData.Db.QuestLine.Quests;
        _economy = GetNode<EconomyService>(EconomyPath);
        _nodes = GetNodeOrNull<ResourceNodes>(NodesPath);
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        UI.RadioCaption.Attach(this);
        AddChild(new IntroService { Name = "Intro" });
        if (!NetSession.Instance.IsHost)
        {
            SetProcess(false);
            return;
        }

        // Zaehler: Ereignisse der Dienste. Zustand: deren Changed, danach wird neu gerechnet.
        if (_nodes is not null) _nodes.Gathered += OnGathered;
        if (BuildService.Current is { } build) 
        {
            build.Built += OnBuilt;
            build.Painted += OnPainted;
            build.RoomsChanged += Evaluate;
        }
        if (CozyService.Current is { } cozy) cozy.StageChanged += Evaluate;
        if (FireSystem.Current is { } fires) fires.Reported += OnReported;
        if (DutyService.Current is { } duty) duty.CheckinMade += OnCheckin;
        if (SleepService.Current is { } sleep) sleep.NightSlept += OnNightSlept;
        if (Stockpile.Current is { } storage) storage.Changed += Evaluate;
        if (TowerRepair.Current is { } repair) repair.Changed += Evaluate;
        if (ToolService.Current is { } tools) tools.OwnedChanged += Evaluate;

        // Test: --quest=<id> springt zu diesem Auftrag (die davor gelten als erledigt, ohne Belohnung).
        if (OS.IsDebugBuild() && CmdArgs.Has("quest"))
        {
            var want = CmdArgs.Get("quest");
            var at = _quests.ToList().FindIndex(q => q.Id == want);
            if (at < 0) GD.PushWarning($"[Auftrag] Unbekannter Auftrag '{want}' uebergangen");
            else
            {
                Index = at;
                GD.Print($"[Auftrag] Sprung zu {want}");
            }
        }
        // Wer die Einfuehrung kennt (Einstellung) oder sie im Test ueberspringt, beginnt hinter ihr. Nicht nach dem Laden.
        else if (Save.SaveService.Loaded is null && (Settings.Instance.GetBool(Settings.SkipIntro) || (OS.IsDebugBuild() && CmdArgs.Has("tutorial-done"))))
        {
            Index = QuestRules.TutorialEnd(_quests);
            GD.Print($"[Auftrag] Einfuehrung uebersprungen, weiter bei {Active?.Id ?? "done"}");
        }
        // Orte fuer «reach», die in der Reihe vorkommen
        var wanted = _quests.Where(q => q.Goal.Type == QuestRules.Reach).Select(q => q.Goal.Target).ToHashSet();
        _openPlaces = GameData.Db.QuestLine.Places.Where(p => wanted.Contains(p.Id)).ToList();
        // Erst rechnen, wenn alle Dienste ihren Startzustand haben (--repaired, --stock ...); ein Spielstand kommt ueber Restore.
        // Wer hinter Auftraegen mit Werkzeug beginnt (Einfuehrung uebersprungen), hat diese Werkzeuge schon.
        if (!LoadPending) Callable.From(() => { GrantAll(notify: false); Evaluate(); }).CallDeferred();
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (_nodes is not null) _nodes.Gathered -= OnGathered;
        if (BuildService.Current is { } build) 
        {
            build.Built -= OnBuilt;
            build.Painted -= OnPainted;
            build.RoomsChanged -= Evaluate;
        }
        if (CozyService.Current is { } cozy) cozy.StageChanged -= Evaluate;
        if (FireSystem.Current is { } fires) fires.Reported -= OnReported;
        if (DutyService.Current is { } duty) duty.CheckinMade -= OnCheckin;
        if (SleepService.Current is { } sleep) sleep.NightSlept -= OnNightSlept;
        if (Stockpile.Current is { } storage) storage.Changed -= Evaluate;
        if (TowerRepair.Current is { } repair) repair.Changed -= Evaluate;
        if (ToolService.Current is { } tools) tools.OwnedChanged -= Evaluate;
        if (Current == this) Current = null;
    }

    /// <summary>Ein Spielstand wird geladen, <see cref="Restore"/> kommt noch: bis dahin nichts abschliessen.</summary>
    private bool LoadPending => Save.SaveService.Loaded is not null && !_restored;

    // ------------------------------------------------------------------ Host: Orte (reach)

    public override void _Process(double delta)
    {
        if (_openPlaces.Count == 0 || LoadPending) return;
        _reachTimer -= (float)delta;
        if (_reachTimer > 0f) return;
        _reachTimer = GameData.Db.QuestLine.ReachCheckS;
        if (GetNodeOrNull(PlayersPath) is not { } players) return;
        _terrain ??= GetNodeOrNull(WorldPath) is { } world ? TerrainSampler.Find(world) : null;
        for (var i = _openPlaces.Count - 1; i >= 0; i--)
        {
            var place = _openPlaces[i];
            var key = QuestRules.CounterKey(QuestRules.Reach, place.Id)!;
            var ground = _terrain?.HeightAt(place.CenterXz[0], place.CenterXz[1]) ?? 0f;
            var reached = _counters.GetValueOrDefault(key) > 0;
            if (!reached && !players.GetChildren().OfType<Node3D>().Any(p => QuestRules.Inside(place, p.GlobalPosition, ground))) continue;
            _openPlaces.RemoveAt(i);
            if (reached) continue;
            GD.Print($"[Auftrag] Ort erreicht: {place.Id}");
            Count(key, 1);
        }
    }

    // ------------------------------------------------------------------ Host: Zaehlen

    private void OnGathered(string material, int amount) => Count(QuestRules.CounterKey(QuestRules.Gathered, material), amount);
    private void OnBuilt(string id) => Count(QuestRules.CounterKey(QuestRules.Built, id), 1);
    private void OnPainted(int faces) => Count(QuestRules.CounterKey(QuestRules.Painted), faces);
    private void OnReported() => Count(QuestRules.CounterKey(QuestRules.Reported), 1);
    private void OnCheckin() => Count(QuestRules.CounterKey(QuestRules.Checkin), 1);
    private void OnNightSlept(int day) => Count(QuestRules.CounterKey(QuestRules.Slept), 1);

    private void Count(string? key, int amount)
    {
        if (key is null || amount <= 0 || !NetSession.Instance.IsHost) return;
        _counters[key] = _counters.GetValueOrDefault(key) + amount;
        Evaluate();
    }

    /// <summary>Der Zustand der Welt, wie ihn die Regeln sehen (Host).</summary>
    private QuestRules.State WorldState() => new(
        _counters,
        material => Stockpile.Current?.Stock.GetValueOrDefault(material) ?? 0,
        spot => TowerRepair.Current?.DoneIds.Contains(spot) ?? false,
        tool => ToolService.Current is { } tools && NetSession.Instance.Players.Keys.Any(peer => tools.Owns(peer, tool)),
        TowerRepair.Current?.Stage ?? 0, BuildService.Current?.RoomCount ?? 0, CozyService.Current?.Stage ?? 0);

    /// <summary>Host: Erfuellte Auftraege abschliessen (auch mehrere hintereinander), Fortschritt nachfuehren, Stand verteilen.</summary>
    private void Evaluate()
    {
        if (!NetSession.Instance.IsHost || LoadPending) return;
        var state = WorldState();
        var next = QuestRules.Advance(_quests, Index, state);
        for (var i = Index; i < next; i++)
        {
            var quest = _quests[i];
            _economy.Add(quest.Reward.Trust, quest.Reward.Credits);
            GD.Print($"[Auftrag] {quest.Id} erledigt: +{quest.Reward.Trust} V, +{quest.Reward.Credits} CR{(quest.Reward.Tool is { } tool ? $", {tool}" : "")}{(quest.Reward.Items.Count > 0 ? $", {Stockpile.Describe(quest.Reward.Items)}" : "")}");
            // Faellt eine ganze Kette auf einmal, spricht die Zentrale nur zum letzten.
            Finished(i, i == next - 1);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.Finished, i, i == next - 1);
        }
        var progress = next < _quests.Count ? QuestRules.Progress(_quests[next].Goal, state) : 0;
        var finished = next > Index;
        var goods = _quests.Skip(Index).Take(next - Index).SelectMany(q => q.Reward.Items).ToList();
        if (next == Index && progress == Progress)
        {
            Announce(); // erster Auftrag eines neuen Spiels: aktiv, ohne dass sich der Stand aendert
            return;
        }
        Publish(next, progress);
        // Erst jetzt: Jedes Werkzeug loest OwnedChanged und damit diese Pruefung wieder aus, der Stand muss dann schon stimmen.
        if (finished) GrantAll(notify: true);
        foreach (var (id, count) in goods) Send(id, count);
    }

    /// <summary>Host: Material der Zentrale ins Lager legen; ist es voll, in den eigenen Rucksack.</summary>
    private static void Send(string id, int count)
    {
        var stored = Stockpile.Current?.Give(id, count) ?? 0;
        if (stored < count && InventoryService.Current is { } bag) bag.Give(NetSession.Instance.Multiplayer.GetUniqueId(), id, count - stored);
    }

    /// <summary>Host: einem Spieler die Werkzeuge aller erledigten Auftraege geben (was er schon hat, bleibt).</summary>
    private void GrantTools(long peer, bool notify)
    {
        if (LoadPending || ToolService.Current is not { } tools) return;
        foreach (var id in QuestRules.RewardTools(_quests, Index)) tools.Grant(peer, id, notify);
    }

    private void GrantAll(bool notify)
    {
        if (!NetSession.Instance.IsHost) return;
        foreach (var peer in NetSession.Instance.Players.Keys.ToList()) GrantTools(peer, notify);
    }

    // ------------------------------------------------------------------ Verteilen

    private void Publish(int index, int progress, bool quiet = false)
    {
        Apply(index, progress, quiet);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Apply, index, progress, quiet);
    }

    /// <summary><paramref name="quiet"/> = Stand nur uebernehmen (Laden, Nachzuegler), kein Funkspruch.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(int index, int progress, bool quiet)
    {
        Index = Math.Clamp(index, 0, _quests.Count);
        Progress = progress;
        if (quiet) _announced = Index;
        else Announce();
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Finished(int index, bool say)
    {
        if (index < 0 || index >= _quests.Count) return;
        if (say && _quests[index].RadioDone is { } done) UI.RadioCaption.Say(UI.RadioCaption.Dispatch, done);
        Completed?.Invoke(_quests[index]);
    }

    /// <summary>Funkspruch und Bedienhinweis des aktiven Auftrags, einmal je Auftrag (jeder Peer).</summary>
    private void Announce()
    {
        if (_announced == Index) return;
        _announced = Index;
        // Wer schneller ist als der Funk, hoert nur den Satz zum Auftrag, der jetzt gilt.
        UI.RadioCaption.Drop(RadioGroup);
        if (Active is not { } quest) return;
        UI.RadioCaption.SayIn(RadioGroup, UI.RadioCaption.Dispatch, quest.Radio);
        if (quest.Hint is { } hint)
            UI.RadioCaption.SayIn(RadioGroup, UI.RadioCaption.Hint, hint, quest.HintActions.Select(a => (object)UI.RadioCaption.KeyName(a)).ToArray());
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost) return;
        if (peer != Multiplayer.GetUniqueId()) RpcId(peer, MethodName.Apply, Index, Progress, true);
        // Werkzeuge aus erledigten Auftraegen bekommt auch, wer spaeter dazukommt. Umgekehrt kann er eines mitbringen (owns_tool).
        // Beides erst nach diesem Signal: Dann steht seine Liste (Startwerkzeuge, Spielstand).
        Callable.From(() =>
        {
            if (NetSession.Instance.Players.ContainsKey(peer)) GrantTools(peer, notify: false);
            Evaluate();
        }).CallDeferred();
    }

    // ------------------------------------------------------------------ Spielstand

    /// <summary>Host: aktiver Auftrag, erledigte und Zaehler fuer den Spielstand.</summary>
    public Save.QuestSave Snapshot() => new()
    {
        Active = Active?.Id ?? "", Progress = Progress,
        Done = _quests.Take(Index).Select(q => q.Id).ToList(),
        Counters = new Dictionary<string, int>(_counters),
    };

    /// <summary>
    /// Host: Stand aus einem Spielstand uebernehmen (nach Turm und Lager). Belohnungen stecken schon in der
    /// Wirtschaft des Spielstands. Ein Stand ohne Auftraege beginnt vorne; was dort schon erfuellt ist, zaehlt sofort.
    /// </summary>
    public void Restore(Save.QuestSave save)
    {
        if (!NetSession.Instance.IsHost) return;
        _restored = true;
        _counters.Clear();
        foreach (var (key, value) in save.Counters) _counters[key] = value;
        var list = _quests.ToList();
        var at = list.FindIndex(q => q.Id == save.Active);
        // Aktiver Auftrag unbekannt (Daten geaendert) oder alle erledigt: hinter dem letzten bekannten erledigten weitermachen.
        if (at < 0) at = save.Done.Count == 0 ? 0 : list.FindLastIndex(q => save.Done.Contains(q.Id)) + 1;
        Publish(at, 0, quiet: true);
        GrantAll(notify: false);
        Evaluate();
        GD.Print($"[Auftrag] Stand gesetzt: {Describe()}");
    }

    /// <summary>Testausgabe: <c>id:fortschritt/ziel</c>, <c>done</c> wenn alle erledigt sind.</summary>
    public string Describe() => Active is { } quest ? $"{quest.Id}:{Progress}/{quest.Goal.Count}" : "done";
}
