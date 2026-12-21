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
    [Export] public NodePath ToolsPath = "../Tools";

    private readonly List<ResourceNode> _nodes = new();
    private readonly RandomNumberGenerator _yieldRng = new();
    private InventoryService _inventory = null!;
    private Node _players = null!;

    public IReadOnlyList<ResourceNode> Nodes => _nodes;
    /// <summary>Host: An einer Sammelstelle wurde gesammelt (Material, Menge). Fuer Auftraege.</summary>
    public event System.Action<string, int>? Gathered;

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

    /// <summary>
    /// Typen, die ein Werkzeug brauchen und schon eine Darstellung haben (<c>interact.node_placeholder</c>).
    /// Sie werden nach den anderen und mit eigenem Startwert gesetzt, damit deren Lage gleich bleibt.
    /// </summary>
    public static IEnumerable<ResourceNodeDef> ToolTypes(GameDb db, Tuning t) =>
        db.World.ResourceNodes.Where(d => d.Tool is not null && Inventory.IsKnown(db, d.Material) && t.Has($"interact.node_placeholder.{d.Id}.model") && !t.Has($"interact.node_fixed.{d.Id}"));

    /// <summary>Typen mit festen Standorten (<c>interact.node_fixed.&lt;typ&gt;</c>: x, z, Drehung in Grad), z. B. die Angelstelle am Weiher.</summary>
    public static IEnumerable<ResourceNodeDef> FixedTypes(GameDb db, Tuning t) =>
        db.World.ResourceNodes.Where(d => Inventory.IsKnown(db, d.Material) && t.Has($"interact.node_fixed.{d.Id}") && t.Has($"interact.node_placeholder.{d.Id}.model"));

    /// <summary>Steht der Typ in <c>interact.node_endless</c>? Solche Stellen erschoepfen sich nie.</summary>
    public static bool IsEndless(Tuning t, string type) =>
        Enumerable.Range(0, t.Count("interact.node_endless")).Any(i => t.S($"interact.node_endless.{i}") == type);

    /// <summary>Taugt das Werkzeug fuer diese Stelle? Stellen ohne Werkzeug gehen immer.</summary>
    public static bool ToolFits(GameDb db, ResourceNodeDef def, string tool) =>
        def.Tool is null || ToolService.GatherMult(db, tool, def.Material) > 0f;

    /// <summary>Bestes Werkzeug des lokalen Spielers fuer diese Stelle (leer = keines).</summary>
    public string LocalBestTool(ResourceNodeDef def) => GetNodeOrNull<ToolService>(ToolsPath)?.LocalBest(def.Material) ?? "";

    /// <summary>Besitzt der lokale Spieler ein passendes Werkzeug? Stellen ohne Werkzeug gehen immer.</summary>
    public bool LocalToolFits(ResourceNodeDef def) => def.Tool is null || LocalBestTool(def).Length > 0;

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
        var plainRng = new RandomNumberGenerator { Seed = (ulong)t.I("interact.node_seed") };
        var area = t.F("interact.node_area_radius_m");
        var clear = t.F("interact.node_tower_clear_m");
        var spacing = t.F("interact.node_min_spacing_m");
        var trunkClear = t.F("interact.node_trunk_clear_m");
        var attempts = t.I("interact.node_place_attempts");
        var tower = GameData.Db.World.TowerPosition;
        var center = new Vector2(tower[0], tower[2]);

        var toolRng = new RandomNumberGenerator { Seed = (ulong)t.I("interact.node_seed") + 1 };
        foreach (var (def, dice) in PlacedTypes(GameData.Db).Select(d => (d, plainRng)).Concat(ToolTypes(GameData.Db, t).Select(d => (d, toolRng))))
        {
            var rng = dice;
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
        // Feste Standorte zuletzt, damit die Nummern der gewuerfelten Stellen gleich bleiben. Hoehe: Wasserspiegel am Weiher.
        foreach (var def in FixedTypes(GameData.Db, t))
            for (var i = 0; i < t.Count($"interact.node_fixed.{def.Id}"); i++)
            {
                var at = t.FArr($"interact.node_fixed.{def.Id}.{i}");
                var rgb = t.FArr($"interact.node_placeholder.{def.Id}.color");
                var y = Mathf.Max(terrain.HeightAt(at[0], at[1]), Pond.InClear(t, at[0], at[1]) ? Pond.Level(t, terrain) : float.MinValue);
                var node = new ResourceNode();
                node.Setup(this, _nodes.Count, def, Vec(t.FArr($"interact.node_placeholder.{def.Id}.size")), new Color(rgb[0], rgb[1], rgb[2]), t.S($"interact.node_placeholder.{def.Id}.model"));
                node.Position = new Vector3(at[0], y, at[1]);
                node.Rotation = new Vector3(0, Mathf.DegToRad(at[2]), 0);
                AddChild(node);
                _nodes.Add(node);
            }
        GD.Print($"[Welt] {_nodes.Count} Sammelstellen gesetzt");
        if (CmdArgs.Has("list-nodes"))
            foreach (var n in _nodes.Where(n => n.Def.Tool is not null))
                GD.Print($"[Welt] Stelle {n.Index} {n.Def.Id} {n.Position.X:0.0},{n.Position.Y:0.0},{n.Position.Z:0.0}");
    }

    private static Vector3 Vec(float[] v) => new(v[0], v[1], v[2]);

    /// <summary>Liegt eine Sammelstelle im Umkreis (waagrecht)? Fuer die Streuung fester Baeume.</summary>
    public bool NodeNear(Vector3 p, float radius) =>
        _nodes.Any(n => new Vector2(n.Position.X - p.X, n.Position.Z - p.Z).Length() < radius);

    /// <summary>Naechste nicht geleerte Sammelstelle (fuer den Test-Bot).</summary>
    public ResourceNode? Nearest(Vector3 from) =>
        _nodes.Where(n => n.Available && (CmdArgs.Has("bot-gather-type") ? n.Def.Id == CmdArgs.Get("bot-gather-type") : LocalToolFits(n.Def)))
            .MinBy(n => n.GlobalPosition.DistanceSquaredTo(from));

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

        // Stellen mit Werkzeug: Der Host rechnet mit dem besten Werkzeug, das der Spieler besitzt; es bestimmt den Ertrag.
        var mult = 1f;
        if (node.Def.Tool is not null)
        {
            mult = GetNodeOrNull<ToolService>(ToolsPath)?.BestMult(peer, node.Def.Material) ?? 0f;
            if (mult <= 0f)
            {
                _inventory.Tell(peer, $"HUD_NEED_{node.Def.Tool}".ToUpperInvariant());
                return;
            }
        }
        var amount = Mathf.RoundToInt(_yieldRng.RandiRange(node.Def.Yield[0], node.Def.Yield[1]) * mult);
        var given = _inventory.Give(peer, node.Def.Material, amount);
        DutyService.Current?.NoteCollected(given);
        if (given == 0)
        {
            _inventory.Tell(peer, "HUD_INV_FULL");
            return;
        }
        GD.Print($"[Sammeln] Peer {peer} +{given} {node.Def.Material} Stelle {index}");
        Gathered?.Invoke(node.Def.Material, given);
        // Unerschoepfliche Stellen (interact.node_endless, z. B. die Angelstelle) bleiben stehen und geben jedes Mal wieder.
        // respawn_days 0 allein heisst dagegen: einmalig (Bretterstapel, Schrott, Kiste).
        if (IsEndless(GameData.Tuning, node.Def.Id)) return;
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
