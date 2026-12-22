using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;

namespace SmokeSpotters.World;

/// <summary>
/// Schlafen (GDD Kap. 02): ab <c>time.sleep_allowed_from_hour</c> im Bett. Der Zeitraffer <c>time.sleep_time_scale</c>
/// laeuft nur, wenn alle Spieler schlafen; um <c>time.sleep_wake_hour</c> wachen alle auf.
/// Host-autoritativ: Clients fragen an, der Host verteilt die Liste der Schlafenden.
/// Schlafplaetze sind das feste Start-Feldbett und jedes gesetzte Bett (<see cref="Build.FurnitureUse.Sleep"/>: <c>bed_cot</c>,
/// <c>bed_wood</c>, <c>hammock</c>). Am gesetzten Bett prueft der Host, dass es steht und der Spieler in Reichweite ist; die Betten
/// werden nicht gezaehlt (mehrere Spieler duerfen dasselbe Bett nehmen, das Spiel soll hier nicht bremsen).
/// </summary>
public partial class SleepService : Node3D
{
    public static SleepService? Current { get; private set; }

    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath InventoryPath = "../Inventory";

    private readonly HashSet<long> _sleepers = new();
    private bool _lapse;

    public int Sleeping => _sleepers.Count;
    /// <summary>Spielerzahl, wie sie der Host zuletzt gemeldet hat.</summary>
    public int Total { get; private set; } = 1;
    public bool LocalSleeping => _sleepers.Contains(Multiplayer.GetUniqueId());
    /// <summary>Host: Dieser Spieler schlaeft gerade (fuer den Hunger).</summary>
    public bool IsSleeping(long peer) => _sleepers.Contains(peer);
    public Bed? StartCot { get; private set; }

    public event Action? Changed;
    /// <summary>Host: Die Gruppe hat bis zum Wecken geschlafen (Tag, der beginnt). Fuer Auftraege.</summary>
    public event Action<int>? NightSlept;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        PlaceStartCot();
        NetSession.Instance.PlayerJoined += OnPlayersChanged;
        NetSession.Instance.PlayerLeft += OnPlayerLeft;
        TimeService.Instance.DayChanged += OnDayChanged;
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayersChanged;
        NetSession.Instance.PlayerLeft -= OnPlayerLeft;
        TimeService.Instance.DayChanged -= OnDayChanged;
        if (Current == this) Current = null;
    }

    /// <summary>Schlafen ist von der erlaubten Stunde bis zur Weckzeit moeglich (ueber Mitternacht hinweg).</summary>
    public static bool CanSleepAt(float hour, float allowedFrom, float wake) => hour >= allowedFrom || hour < wake;

    private void PlaceStartCot()
    {
        var t = GameData.Tuning;
        var terrain = TerrainSampler.Find(GetNode(WorldPath));
        if (terrain is null || !GameData.Db.FurnitureById.TryGetValue("bed_cot", out var def)) return;
        var xz = t.FArr("sleep.start_cot_position_xz");
        var rgb = t.FArr("sleep.start_cot_color");
        StartCot = new Bed();
        StartCot.Setup(this, def.Id, new Vector3(def.Footprint[0], t.F("sleep.start_cot_height_m"), def.Footprint[1]),
            new Color(rgb[0], rgb[1], rgb[2]), t.S("sleep.start_cot_model"));
        StartCot.Position = new Vector3(xz[0], terrain.HeightAt(xz[0], xz[1]), xz[1]);
        StartCot.Rotation = new Vector3(0, Mathf.DegToRad(t.F("sleep.start_cot_yaw_deg")), 0);
        AddChild(StartCot);
    }

    /// <summary>Lokaler Spieler legt sich hin oder steht auf. <paramref name="bedUid"/> = gesetztes Bett (0 = das Start-Feldbett).</summary>
    public void RequestToggle(int bedUid = 0)
    {
        var sleep = !LocalSleeping;
        if (NetSession.Instance.IsHost) Handle(Multiplayer.GetUniqueId(), sleep, bedUid);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.SleepRequest, sleep, bedUid);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void SleepRequest(bool sleep, int bedUid)
    {
        if (NetSession.Instance.IsHost) Handle(Multiplayer.GetRemoteSenderId(), sleep, bedUid);
    }

    private void Handle(long peer, bool sleep, int bedUid)
    {
        var t = GameData.Tuning;
        // Hinlegen an einem gesetzten Bett: Es muss stehen und in Reichweite sein (das Bausystem meldet «zu weit weg» selbst). Aufstehen geht immer.
        if (sleep && bedUid != 0 && Build.BuildService.Current?.CanUse(peer, bedUid, Build.FurnitureUse.Sleep) != true) return;
        if (sleep && !CanSleepAt(TimeService.Instance.Hour, t.F("time.sleep_allowed_from_hour"), t.F("time.sleep_wake_hour")))
        {
            if (peer == Multiplayer.GetUniqueId()) Refused();
            else RpcId(peer, MethodName.Refused);
            return;
        }
        if (!(sleep ? _sleepers.Add(peer) : _sleepers.Remove(peer))) return;
        if (sleep && bedUid != 0) GD.Print($"[Schlaf] Peer {peer} liegt im gesetzten Bett {Build.BuildService.Current?.NodeOf(bedUid)?.Data.Id} (Teil {bedUid})");
        GD.Print($"[Schlaf] Peer {peer} {(sleep ? "schlaeft" : "ist wach")}, {_sleepers.Count}/{NetSession.Instance.Players.Count}");
        Publish();
    }

    /// <summary>Host: Zeitraffer nachfuehren und allen den Stand schicken.</summary>
    private void Publish()
    {
        var total = NetSession.Instance.Players.Count;
        var all = total > 0 && _sleepers.Count >= total;
        if (all != _lapse)
        {
            _lapse = all;
            TimeService.Instance.SetTimeScale(all ? GameData.Tuning.F("time.sleep_time_scale") : 1f);
        }
        Apply(_sleepers.Select(p => (int)p).ToArray(), total);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Apply, _sleepers.Select(p => (int)p).ToArray(), total);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(int[] sleepers, int total)
    {
        if (!NetSession.Instance.IsHost)
        {
            _sleepers.Clear();
            foreach (var p in sleepers) _sleepers.Add(p);
        }
        Total = total;
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Refused() =>
        GetNode<InventoryService>(InventoryPath).ShowLocal(
            string.Format(Tr("HUD_SLEEP_TOO_EARLY"), (int)GameData.Tuning.F("time.sleep_allowed_from_hour")));

    private void OnPlayersChanged(long peer)
    {
        if (NetSession.Instance.IsHost) Publish();
    }

    private void OnPlayerLeft(long peer)
    {
        if (!NetSession.Instance.IsHost) return;
        _sleepers.Remove(peer);
        // Die Spielerliste des Hosts ist erst nach diesem Signal sicher nachgefuehrt.
        Callable.From(Publish).CallDeferred();
    }

    /// <summary>Host: Der neue Tag beginnt zur Weckzeit, alle stehen auf.</summary>
    private void OnDayChanged(int day)
    {
        if (!NetSession.Instance.IsHost || (_sleepers.Count == 0 && !_lapse)) return;
        _sleepers.Clear();
        GD.Print($"[Schlaf] Alle wach, Tag {day}");
        Publish();
        NightSlept?.Invoke(day);
    }

    public string Describe() => $"{Sleeping}/{Total}";
}
