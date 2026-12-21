using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>
/// Sammelstellen der Welt (<c>world.resource_nodes</c>). Die Lage ist fest: Alle Peers wuerfeln mit demselben
/// Startwert und lesen die Hoehe aus der Hoehenkarte, darum reicht ein Index als Netz-Kennung.
/// Sammeln = Anfrage an den Host, der Distanz, Zustand und Rucksack prueft und das Ergebnis verteilt.
/// </summary>
public partial class ResourceNodes : Node3D
{
    [Export] public NodePath WorldPath = "../World";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath ForestPath = "../ForestCollision";

    private readonly List<ResourceNode> _nodes = new();
    private readonly RandomNumberGenerator _yieldRng = new();
    private InventoryService _inventory = null!;
    private Node _players = null!;

    public IReadOnlyList<ResourceNode> Nodes => _nodes;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        Place();
        _yieldRng.Randomize();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        TimeService.Instance.DayChanged += OnDayChanged;
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        TimeService.Instance.DayChanged -= OnDayChanged;
    }

    /// <summary>Welche Typen schon in der Welt stehen: ohne Werkzeug sammelbar und mit bekanntem Material.</summary>
    public static IEnumerable<ResourceNodeDef> PlacedTypes(GameDb db) =>
        db.World.ResourceNodes.Where(d => d.Tool is null && Inventory.IsKnown(db, d.Material));

    private void Place()
    {
        var t = GameData.Tuning;
        var terrain = TerrainSampler.Find(GetNode(WorldPath));
        if (terrain is null)
        {
            GD.PushError("[Welt] Keine Hoehenkarte gefunden, Sammelstellen fehlen");
            return;
        }
        var forest = GetNodeOrNull<ForestCollision>(ForestPath);
        var rng = new RandomNumberGenerator { Seed = (ulong)t.I("interact.node_seed") };
        var area = t.F("interact.node_area_radius_m");
        var clear = t.F("interact.node_tower_clear_m");
        var spacing = t.F("interact.node_min_spacing_m");
        var trunkClear = t.F("interact.node_trunk_clear_m");
        var attempts = t.I("interact.node_place_attempts");
        var tower = GameData.Db.World.TowerPosition;
        var center = new Vector2(tower[0], tower[2]);

        foreach (var def in PlacedTypes(GameData.Db))
        {
            var size = Vec(t.FArr($"interact.node_placeholder.{def.Id}.size"));
            var rgb = t.FArr($"interact.node_placeholder.{def.Id}.color");
            for (var n = 0; n < def.DensityNear; n++)
            for (var a = 0; a < attempts; a++)
            {
                // Wurzel aus der Zufallszahl = gleichmaessig ueber die Flaeche statt gehaeuft in der Mitte
                var p = center + Vector2.FromAngle(rng.Randf() * Mathf.Tau) * Mathf.Sqrt(rng.Randf()) * area;
                var yaw = rng.Randf() * Mathf.Tau;
                if (p.DistanceTo(center) < clear) continue;
                var pos = new Vector3(p.X, terrain.HeightAt(p.X, p.Y), p.Y);
                if (_nodes.Any(o => o.Position.DistanceTo(pos) < spacing)) continue;
                if (forest is not null && forest.TrunkNear(pos, trunkClear)) continue;

                var node = new ResourceNode();
                node.Setup(this, _nodes.Count, def, size, new Color(rgb[0], rgb[1], rgb[2]), t.S($"interact.node_placeholder.{def.Id}.model"));
                node.Position = pos;
                node.Rotation = new Vector3(0, yaw, 0);
                AddChild(node);
                _nodes.Add(node);
                break;
            }
        }
        GD.Print($"[Welt] {_nodes.Count} Sammelstellen gesetzt");
    }

    private static Vector3 Vec(float[] v) => new(v[0], v[1], v[2]);

    /// <summary>Naechste nicht geleerte Sammelstelle (fuer den Test-Bot).</summary>
    public ResourceNode? Nearest(Vector3 from) =>
        _nodes.Where(n => n.Available).MinBy(n => n.GlobalPosition.DistanceSquaredTo(from));

    /// <summary>Lokaler Spieler will sammeln: direkt pruefen (Host) oder beim Host anfragen (Client).</summary>
    public void RequestGather(int index)
    {
        if (NetSession.Instance.IsHost) Gather(Multiplayer.GetUniqueId(), index);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.GatherRequest, index);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void GatherRequest(int index)
    {
        if (NetSession.Instance.IsHost) Gather(Multiplayer.GetRemoteSenderId(), index);
    }

    private void Gather(long peer, int index)
    {
        if (index < 0 || index >= _nodes.Count) return;
        var node = _nodes[index];
        if (node.Depleted) return; // jemand war schneller
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;

        var t = GameData.Tuning;
        var reach = t.F("interact.range_m") + t.F("interact.host_range_slack_m");
        if (player.EyePosition.DistanceTo(node.GlobalPosition) > reach)
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }

        var amount = _yieldRng.RandiRange(node.Def.Yield[0], node.Def.Yield[1]);
        var given = _inventory.Give(peer, node.Def.Material, amount);
        if (given == 0)
        {
            _inventory.Tell(peer, "HUD_INV_FULL");
            return;
        }
        GD.Print($"[Sammeln] Peer {peer} +{given} {node.Def.Material} Stelle {index}");
        node.DepletedDay = TimeService.Instance.Day;
        SetState(index, true);
    }

    private void SetState(int index, bool depleted)
    {
        _nodes[index].SetDepleted(depleted);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyState, index, depleted);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyState(int index, bool depleted)
    {
        if (index >= 0 && index < _nodes.Count) _nodes[index].SetDepleted(depleted);
    }

    /// <summary>Wer spaeter beitritt, bekommt die Liste der geleerten Stellen.</summary>
    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.ApplyDepletedList, _nodes.Where(n => n.Depleted).Select(n => n.Index).ToArray());
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyDepletedList(int[] indices)
    {
        var set = indices.ToHashSet();
        foreach (var node in _nodes) node.SetDepleted(set.Contains(node.Index));
    }

    /// <summary>Host: Stellen mit <c>respawn_days</c> &gt; 0 wachsen nach, einmalige (0) bleiben leer.</summary>
    private void OnDayChanged(int day)
    {
        if (!NetSession.Instance.IsHost) return;
        foreach (var node in _nodes.Where(n => n.Depleted && n.Def.RespawnDays > 0 && day - n.DepletedDay >= n.Def.RespawnDays))
            SetState(node.Index, false);
    }

    /// <summary>Host: geleerte Stellen fuer den Spielstand (Index -> Tag der Leerung).</summary>
    public Dictionary<int, int> DepletedDays() => _nodes.Where(n => n.Depleted).ToDictionary(n => n.Index, n => n.DepletedDay);

    /// <summary>Host: Stand aus einem Spielstand uebernehmen und verteilen.</summary>
    public void Restore(IReadOnlyDictionary<int, int> depleted)
    {
        if (!NetSession.Instance.IsHost) return;
        foreach (var node in _nodes)
        {
            var was = depleted.TryGetValue(node.Index, out var day);
            if (was) node.DepletedDay = day;
            if (node.Depleted != was) SetState(node.Index, was);
        }
    }

    public string Describe() => $"{_nodes.Count(n => n.Depleted)}/{_nodes.Count}";
}
