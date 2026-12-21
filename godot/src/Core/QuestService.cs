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
    public const string Gathered = "gathered", Stored = "stored", StationBuilt = "station_built", Crafted = "crafted",
        Repaired = "repaired", Reported = "reported", Checkin = "checkin", Slept = "slept", OwnsTool = "owns_tool", TowerStage = "tower_stage";
    /// <summary>Ein Moebel oder Bauteil frei gesetzt (BuildService; target = Id aus furniture.json oder buildparts.json, zaehlt seit Spielbeginn).</summary>
    public const string Built = "built";

    public static readonly string[] Types = { Gathered, Stored, StationBuilt, Crafted, Built, Repaired, Reported, Checkin, Slept, OwnsTool, TowerStage };

    /// <summary>
    /// Was die Regeln von der Welt wissen muessen. <see cref="Counters"/> zaehlen Ereignisse seit Spielbeginn
    /// (Schluessel aus <see cref="CounterKey(string, string?)"/>), der Rest ist der Zustand jetzt.
    /// </summary>
    public sealed record State(
        IReadOnlyDictionary<string, int> Counters, Func<string, int> Stored, Func<string, bool> StationBuilt,
        Func<string, bool> Repaired, Func<string, bool> OwnsTool, int TowerStage);

    /// <summary>Zaehlerschluessel eines Ereignis-Ziels («gathered:wood», «reported»); null = das Ziel liest einen Zustand.</summary>
    public static string? CounterKey(string type, string? target = null) => type switch
    {
        Gathered or Crafted or Built => $"{type}:{target}",
        Reported or Checkin or Slept => type,
        _ => null,
    };

    /// <summary>Fortschritt eines Ziels, begrenzt auf 0 bis <c>count</c>. Unbekannte Arten bleiben bei 0.</summary>
    public static int Progress(QuestGoalDef goal, State s)
    {
        var target = goal.Target ?? "";
        var raw = goal.Type switch
        {
            Stored => s.Stored(target),
            StationBuilt => s.StationBuilt(target) ? goal.Count : 0,
            Repaired => s.Repaired(target) ? goal.Count : 0,
            OwnsTool => s.OwnsTool(target) ? goal.Count : 0,
            // Die Stufe ist kein Zaehlwert: erreicht oder nicht.
            TowerStage => s.TowerStage >= goal.Count ? goal.Count : 0,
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
}

/// <summary>
/// Auftraege (docs/plan_kernloop.md Paket 5, GDD Kap. 02/04): eine feste Reihe aus <c>quests.json</c>, die durch den
/// Kern-Loop fuehrt. Immer genau ein Auftrag ist aktiv, das Team teilt den Fortschritt. Host-autoritativ: Der Host hoert
/// auf die Ereignisse der Dienste, zaehlt, schreibt die Belohnung ueber <see cref="EconomyService"/> gut und schickt
/// den Stand (aktiver Auftrag, Fortschritt) an alle und an Nachzuegler.
/// </summary>
public partial class QuestService : Node
{
    public static QuestService? Current { get; private set; }

    [Export] public NodePath EconomyPath = "../Economy";
    [Export] public NodePath NodesPath = "../ResourceNodes";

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
        if (!NetSession.Instance.IsHost) return;

        // Zaehler: Ereignisse der Dienste. Zustand: deren Changed, danach wird neu gerechnet.
        if (_nodes is not null) _nodes.Gathered += OnGathered;
        if (CraftService.Current is { } craft) { craft.Crafted += OnCrafted; craft.Changed += Evaluate; }
        if (BuildService.Current is { } build) { build.Crafted += OnCrafted; build.Built += OnBuilt; }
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
        // Erst rechnen, wenn alle Dienste ihren Startzustand haben (--repaired, --stock ...); ein Spielstand kommt ueber Restore.
        if (!LoadPending) Callable.From(Evaluate).CallDeferred();
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (_nodes is not null) _nodes.Gathered -= OnGathered;
        if (CraftService.Current is { } craft) { craft.Crafted -= OnCrafted; craft.Changed -= Evaluate; }
        if (BuildService.Current is { } build) { build.Crafted -= OnCrafted; build.Built -= OnBuilt; }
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

    // ------------------------------------------------------------------ Host: Zaehlen

    private void OnGathered(string material, int amount) => Count(QuestRules.CounterKey(QuestRules.Gathered, material), amount);
    private void OnCrafted(string recipe) => Count(QuestRules.CounterKey(QuestRules.Crafted, recipe), 1);
    private void OnBuilt(string id) => Count(QuestRules.CounterKey(QuestRules.Built, id), 1);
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
        station => CraftService.Current?.IsBuilt(station) == true,
        spot => TowerRepair.Current?.DoneIds.Contains(spot) ?? false,
        tool => ToolService.Current is { } tools && NetSession.Instance.Players.Keys.Any(peer => tools.Owns(peer, tool)),
        TowerRepair.Current?.Stage ?? 0);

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
            GD.Print($"[Auftrag] {quest.Id} erledigt: +{quest.Reward.Trust} V, +{quest.Reward.Credits} CR");
            Finished(i);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.Finished, i);
        }
        var progress = next < _quests.Count ? QuestRules.Progress(_quests[next].Goal, state) : 0;
        if (next == Index && progress == Progress) return;
        Publish(next, progress);
    }

    // ------------------------------------------------------------------ Verteilen

    private void Publish(int index, int progress)
    {
        Apply(index, progress);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Apply, index, progress);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(int index, int progress)
    {
        Index = Math.Clamp(index, 0, _quests.Count);
        Progress = progress;
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Finished(int index)
    {
        if (index >= 0 && index < _quests.Count) Completed?.Invoke(_quests[index]);
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost) return;
        if (peer != Multiplayer.GetUniqueId()) RpcId(peer, MethodName.Apply, Index, Progress);
        // Ein neuer Spieler kann ein Werkzeug mitbringen (owns_tool); seine Liste steht erst nach diesem Signal sicher.
        Callable.From(Evaluate).CallDeferred();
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
    /// Host: Stand aus einem Spielstand uebernehmen (nach Turm, Lager und Werkplatz). Belohnungen stecken schon in der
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
        Publish(at, 0);
        Evaluate();
        GD.Print($"[Auftrag] Stand gesetzt: {Describe()}");
    }

    /// <summary>Testausgabe: <c>id:fortschritt/ziel</c>, <c>done</c> wenn alle erledigt sind.</summary>
    public string Describe() => Active is { } quest ? $"{quest.Id}:{Progress}/{quest.Goal.Count}" : "done";
}
