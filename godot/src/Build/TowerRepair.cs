using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Turm-Reparatur an festen Stellen (GDD Kap. 04/05, Paket 1 in docs/plan_kernloop.md), bis das freie Bausystem steht.
/// Reparieren = den Knoten des Ruinenmodells durch den gleichnamigen Knoten des ausgebauten Modells ersetzen und
/// die Turm-Kollision neu bauen. Host-autoritativ: Clients fragen an, der Host prueft Reichweite, Voraussetzung und
/// Material (Rucksack, dann Lager) und schickt die Liste der erledigten Stellen an alle (und an Nachzuegler).
/// Die Stellen stehen in <c>tuning.repair.spots</c>; der Index in dieser Liste ist die Netz-Kennung.
/// </summary>
public partial class TowerRepair : Node3D
{
    public static TowerRepair? Current { get; private set; }

    [Export] public NodePath TowerPath = "../World/Tower";
    /// <summary>Das importierte Ruinenmodell, relativ zum Turm.</summary>
    [Export] public NodePath ModelPath = "Model";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";

    public event Action? Changed;
    /// <summary>Host: Eine Turmstufe wurde durch eine Reparatur erreicht (nicht beim Laden oder Setzen des Stands).</summary>
    public event Action<int>? StageReached;

    /// <summary>Ein getauschter Knoten: das Ruinenteil (null = fehlte) liegt ausgehaengt bereit, falls der Stand zurueckgesetzt wird.</summary>
    private sealed record Swapped(Node3D? Ruin, Node? RuinParent, Node3D Fresh);

    private readonly List<RepairSpot> _spots = new();
    private readonly Dictionary<int, List<Swapped>> _swaps = new();
    /// <summary>Aufgestellte Geraete (mode place): Stellen-Index -> sichtbares Modell.</summary>
    private readonly Dictionary<int, Node3D> _placed = new();
    private IReadOnlyList<RepairSpotDef> _defs = Array.Empty<RepairSpotDef>();
    private InventoryService _inventory = null!;
    private Node _players = null!;
    private TowerCollision? _tower;
    private Node3D? _model;
    private Node3D? _restored;

    public IReadOnlyList<RepairSpot> Spots => _spots;
    public int DoneCount => _spots.Count(s => s.Done);
    public int Total => _spots.Count;
    /// <summary>Turmstufe aus <c>tower.stages</c>, auf allen Peers aus demselben Stand gerechnet.</summary>
    public int Stage { get; private set; }

    /// <summary>Ids der erledigten Stellen (fuer den Spielstand).</summary>
    public IReadOnlyCollection<string> DoneIds => _spots.Where(s => s.Done).Select(s => s.Def.Id).ToList();

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;

        // Test: Startzustand vorgeben, z. B. --repaired=stair_2,stair_3
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("repaired"))
            Restore(CmdArgs.Get("repaired").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries));
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (Current == this) Current = null;
        // Ausgehaengte Knoten gehoeren niemandem mehr und muessen von Hand weg.
        foreach (var swap in _swaps.Values.SelectMany(l => l)) swap.Ruin?.QueueFree();
        _swaps.Clear();
        _restored?.QueueFree();
        _restored = null;
    }

    private void Place()
    {
        var t = GameData.Tuning;
        _tower = GetNodeOrNull<TowerCollision>(TowerPath);
        _model = _tower?.GetNodeOrNull<Node3D>(ModelPath);
        var scene = ModelLib.Exists(t.S("repair.restored_model")) ? GD.Load<PackedScene>(ModelLib.Path(t.S("repair.restored_model"))) : null;
        if (_tower is null || _model is null || scene is null)
        {
            GD.PushError("[Reparatur] Turm oder ausgebautes Modell fehlt, keine Reparaturstellen");
            return;
        }
        // Vorlage fuer die reparierten Teile; bleibt ausserhalb des Szenenbaums.
        _restored = scene.Instantiate<Node3D>();

        _defs = TowerRules.Spots(t);
        for (var i = 0; i < _defs.Count; i++)
        {
            var def = _defs[i];
            var spot = new RepairSpot();
            spot.Setup(this, i, def, TowerRules.Cost(GameData.Db, def));
            AddChild(spot);
            if (def.Nodes.Length > 0 && Source(def.Nodes[0]) is { } anchor)
                spot.GlobalTransform = _model.GlobalTransform * LocalTo(_restored, anchor) * new Transform3D(Basis.Identity, def.BoxCenter);
            else GD.PushError($"[Reparatur] Stelle {def.Id}: Knoten fehlt im ausgebauten Modell");
            _spots.Add(spot);
        }
        GD.Print($"[Reparatur] {_spots.Count} Reparaturstellen gesetzt");
    }

    private Node3D? Source(string name) => _restored?.FindChild(name, true, false) as Node3D;

    /// <summary>Lage eines Knotens relativ zur Wurzel seines Modells.</summary>
    private static Transform3D LocalTo(Node3D root, Node3D node)
    {
        var transform = node.Transform;
        for (var parent = node.GetParent(); parent is Node3D p && p != root; parent = p.GetParent()) transform = p.Transform * transform;
        return transform;
    }

    /// <summary>Naechste offene Stelle, deren Voraussetzung erfuellt ist und die der eigene Rucksack bezahlen kann (fuer den Test-Bot).</summary>
    public RepairSpot? NearestForBot(Vector3 from)
    {
        var done = DoneSet();
        return _spots
            .Where(s => !s.Done && TowerRules.RequiresMet(s.Def, done) && TowerRules.CanAfford(s.Cost, id => LocalAvailable(id, s.GlobalPosition)))
            .MinBy(s => s.GlobalPosition.DistanceSquaredTo(from));
    }

    /// <summary>Was der lokale Spieler an einer Stelle ausgeben kann: Rucksack plus Lager in Reichweite (Kopie des Host-Stands).</summary>
    private int LocalAvailable(string id, Vector3 at) =>
        _inventory.Local.Count(id) + (Stockpile.Current is { } storage && storage.InPullRange(at) ? storage.Stock.GetValueOrDefault(id) : 0);

    private HashSet<string> DoneSet() => _spots.Where(s => s.Done).Select(s => s.Def.Id).ToHashSet();

    /// <summary>Lokaler Spieler will reparieren: direkt pruefen (Host) oder beim Host anfragen (Client).</summary>
    public void RequestRepair(int spot)
    {
        if (NetSession.Instance.IsHost) Repair(Multiplayer.GetUniqueId(), spot);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.RepairRequest, spot);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void RepairRequest(int spot)
    {
        if (NetSession.Instance.IsHost) Repair(Multiplayer.GetRemoteSenderId(), spot);
    }

    private void Repair(long peer, int index)
    {
        if (index < 0 || index >= _spots.Count) return;
        var spot = _spots[index];
        if (spot.Done) return; // jemand war schneller
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;

        var t = GameData.Tuning;
        var reach = t.F("interact.range_m") + t.F("interact.host_range_slack_m");
        // Der Quader ist gross (Treppenlauf, Dach): Abstand zum naechsten Punkt des Quaders, nicht zur Mitte.
        if (DistanceToBox(spot, player.EyePosition) > reach)
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }
        if (!TowerRules.RequiresMet(spot.Def, DoneSet()))
        {
            _inventory.Tell(peer, "HUD_REPAIR_LOCKED");
            return;
        }
        // Erst der Rucksack, der Rest aus dem Lager, wenn die Stelle nah genug am Lager liegt (build.storage_pull_radius_m).
        var paid = Stockpile.Current is { } storage ? storage.TakeCombined(peer, spot.Cost, spot.GlobalPosition) : _inventory.TakeAll(peer, spot.Cost);
        if (!paid)
        {
            _inventory.Tell(peer, "HUD_REPAIR_MISSING");
            return;
        }

        var before = Stage;
        Publish(_spots.Where(s => s.Done).Select(s => s.Index).Append(index));
        _inventory.Tell(peer, "HUD_REPAIR_DONE");
        GD.Print($"[Reparatur] Peer {peer} repariert {spot.Def.Id}, Turmstufe {Stage}");
        // Jede neu erreichte Stufe einzeln melden (eine Reparatur kann theoretisch zwei Stufen schliessen).
        for (var stage = before + 1; stage <= Stage; stage++)
        {
            GD.Print($"[Turm] Stufe {stage} erreicht");
            AnnounceStage(stage);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.AnnounceStage, stage);
            StageReached?.Invoke(stage);
        }
    }

    /// <summary>HUD-Meldung an alle: «Turmstufe 1: Begehbar».</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void AnnounceStage(int stage) =>
        _inventory.ShowLocal(string.Format(Tr("HUD_TOWER_STAGE"), stage, Tr(TowerRules.StageKey(GameData.Db, stage))));

    private static float DistanceToBox(RepairSpot spot, Vector3 point)
    {
        var local = spot.GlobalTransform.AffineInverse() * point;
        var half = spot.Def.BoxSize / 2f;
        return local.DistanceTo(local.Clamp(-half, half));
    }

    /// <summary>
    /// Host: setzt den Stand (Spielstand laden, Test), verteilt ihn und baut die Kollision neu. Unbekannte Ids werden uebergangen.
    /// </summary>
    public void Restore(IEnumerable<string> ids)
    {
        if (!NetSession.Instance.IsHost) return;
        var wanted = ids.ToHashSet();
        foreach (var unknown in wanted.Where(id => _spots.All(s => s.Def.Id != id)))
            GD.PushWarning($"[Reparatur] Unbekannte Reparaturstelle '{unknown}' uebergangen");
        Publish(_spots.Where(s => wanted.Contains(s.Def.Id)).Select(s => s.Index));
        GD.Print($"[Reparatur] Stand gesetzt: {(DoneCount == 0 ? "-" : string.Join(",", DoneIds))}, Turmstufe {Stage}");
    }

    private void Publish(IEnumerable<int> done)
    {
        var list = done.Distinct().OrderBy(i => i).ToArray();
        ApplyDone(list);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyDone, list);
    }

    /// <summary>Vollstaendige Liste der erledigten Stellen; jeder Peer gleicht seine Turm-Darstellung damit ab.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyDone(int[] done)
    {
        var set = done.ToHashSet();
        var rebuilt = false;
        foreach (var spot in _spots)
        {
            var want = set.Contains(spot.Index);
            if (spot.Done == want) continue;
            Swap(spot, want);
            spot.SetDone(want);
            rebuilt = true;
        }
        if (rebuilt) _tower?.Rebuild();
        Stage = TowerRules.Stage(GameData.Db, _defs, DoneSet());
        Changed?.Invoke();
    }

    /// <summary>Tauscht die Knoten einer Stelle zwischen Ruine und ausgebautem Modell.</summary>
    private void Swap(RepairSpot spot, bool repaired)
    {
        if (spot.Def.Mode == TowerRules.ModePlace)
        {
            ShowPlaced(spot, repaired);
            return;
        }
        if (_model is null || _restored is null || repaired == _swaps.ContainsKey(spot.Index)) return;
        if (!repaired)
        {
            foreach (var swap in _swaps[spot.Index])
            {
                swap.Fresh.GetParent()?.RemoveChild(swap.Fresh);
                swap.Fresh.QueueFree();
                if (swap.Ruin is not null) (swap.RuinParent ?? _model).AddChild(swap.Ruin);
            }
            _swaps.Remove(spot.Index);
            return;
        }

        var list = new List<Swapped>();
        foreach (var name in spot.Def.Nodes)
        {
            if (Source(name) is not { } source) continue; // in Place() schon gemeldet oder vom Selbsttest abgefangen
            var ruin = _model.FindChild(name, true, false) as Node3D;
            var ruinParent = ruin?.GetParent();
            ruinParent?.RemoveChild(ruin);
            var fresh = (Node3D)source.Duplicate();
            fresh.Name = name;
            fresh.Transform = LocalTo(_restored, source);
            _model.AddChild(fresh);
            list.Add(new Swapped(ruin, ruinParent, fresh));
        }
        _swaps[spot.Index] = list;
    }

    /// <summary>
    /// Stelle mit <c>mode place</c>: nichts tauschen, nur das Geraet zeigen oder wegnehmen. Es steht nicht im Weg (keine Kollision).
    /// Die Lage rechnet vom Quader zurueck auf den Anker, damit sie auch stimmt, wenn der Turm verschoben wird.
    /// </summary>
    private void ShowPlaced(RepairSpot spot, bool show)
    {
        if (show == _placed.ContainsKey(spot.Index)) return;
        if (!show)
        {
            _placed.Remove(spot.Index, out var old);
            old?.QueueFree();
            return;
        }
        var def = spot.Def;
        if (!ModelLib.Exists(def.Model)) return; // vom Selbsttest abgefangen
        var visual = GD.Load<PackedScene>(ModelLib.Path(def.Model)).Instantiate<Node3D>();
        visual.Name = $"{def.Id}_placed";
        AddChild(visual);
        var anchor = spot.GlobalTransform * new Transform3D(Basis.Identity, -def.BoxCenter);
        visual.GlobalTransform = anchor * new Transform3D(new Basis(Vector3.Up, Mathf.DegToRad(def.ModelYawDeg)), def.ModelOffset);
        _placed[spot.Index] = visual;
    }

    /// <summary>Wer spaeter beitritt, bekommt die Liste der erledigten Stellen.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.ApplyDone, _spots.Where(s => s.Done).Select(s => s.Index).ToArray());
    }

    /// <summary>Testausgabe: <c>stufe:erledigt/alle</c>.</summary>
    public string Describe() => $"{Stage}:{DoneCount}/{Total}";
}
