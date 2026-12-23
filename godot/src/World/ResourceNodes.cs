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
/// Stellen mit <c>hits</c> &gt; 1 (Baum, Fels) werden geschlagen: Der Host wuerfelt beim ersten Schlag den Ertrag,
/// verteilt ihn ueber die Schlaege und fuehrt je Stelle, wie viele schon sitzen; nach dem letzten ist sie leer.
/// Stellen mit <c>loot</c> (alte Kiste) geben gemischte Beute, siehe <see cref="RollLoot"/>.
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
    /// <summary>Host: Zeitpunkt des letzten angenommenen Schlags je Spieler (ms), fuer die Abklingzeit.</summary>
    private readonly Dictionary<long, ulong> _lastHit = new();
    private InventoryService _inventory = null!;
    private Node _players = null!;

    public IReadOnlyList<ResourceNode> Nodes => _nodes;
    /// <summary>Host: An einer Sammelstelle wurde gesammelt (Material, Menge). Fuer Auftraege.</summary>
    public event System.Action<string, int>? Gathered;
    /// <summary>Host: Eine Sammelstelle wurde geleert (Art aus <c>world.resource_nodes</c>). Fuer Fundstuecke.</summary>
    public event System.Action<string>? Emptied;

    /// <summary>Host: anderswo gesammelt (gefaellter Baum), zaehlt fuer Auftraege gleich.</summary>
    public void NoteGathered(string material, int count) => Gathered?.Invoke(material, count);

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        Place();
        _yieldRng.Randomize();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        NetSession.Instance.PlayerLeft += OnPlayerLeft;
        TimeService.Instance.DayChanged += OnDayChanged;
    }

    private Build.BuildService? _build;
    private bool _coverDirty;

    /// <summary>Wo gebaut ist, liegt kein Felsbrocken mehr im Zimmer: Stellen unter einem Boden oder Weg verschwinden (feste und endlose bleiben).</summary>
    public override void _Process(double delta)
    {
        if (!ReferenceEquals(_build, Build.BuildService.Current))
        {
            _build = Build.BuildService.Current;
            if (_build is not null) _build.CoverChanged += _ => _coverDirty = true;
            _coverDirty = true;
        }
        if (!_coverDirty) return;
        _coverDirty = false;
        var t = GameData.Tuning;
        foreach (var node in _nodes)
            if (!t.Has($"interact.node_fixed.{node.Def.Id}") && !IsEndless(t, node.Def.Id))
                node.SetCovered(_build?.CoversGround(node.Position.X, node.Position.Z, node.Radius) == true);
        if (CmdArgs.Has("list-nodes")) GD.Print($"[Welt] {_nodes.Count(n => n.Covered)} Sammelstellen ueberbaut");
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        NetSession.Instance.PlayerLeft -= OnPlayerLeft;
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

    /// <summary>
    /// Schlaege, die eine Stelle mit diesem Ertragsfaktor braucht: Ein besseres Werkzeug (<c>gather_mult</c> &gt; 1,
    /// z. B. die Buegelsaege) braucht weniger, mindestens einen.
    /// </summary>
    public static int HitsFor(ResourceNodeDef def, float mult) =>
        Mathf.Max(1, Mathf.CeilToInt(def.Hits / Mathf.Max(mult, 1f) - 0.001f));

    /// <summary>Anteil des Ertrags fuer Schlag <paramref name="hit"/> (1..<paramref name="hits"/>): gleichmaessig verteilt, die Summe ist genau der Ertrag.</summary>
    public static int HitShare(int amount, int hits, int hit) => amount * hit / hits - amount * (hit - 1) / hits;

    /// <summary>Host: Nimmt er einen Schlag an? Seit dem letzten muss die Abklingzeit mal Toleranz vergangen sein.</summary>
    public static bool HitAllowed(Tuning t, ulong nowMs, ulong lastMs) =>
        nowMs - lastMs >= (ulong)(t.F("interact.hit_cooldown_s") * t.F("interact.hit_host_tolerance") * 1000f);

    /// <summary>
    /// Gemischte Beute einer Stelle mit <c>loot</c>: Jeder Eintrag faellt mit seiner <c>chance</c> an, die Menge aus <c>yield</c>. Trifft
    /// keiner, gibt es <c>material</c> und <c>yield</c> der Stelle, leer ist sie also nie. <paramref name="roll"/> = 0 bis unter 1,
    /// <paramref name="range"/> = Ganzzahl von bis (beide eingeschlossen).
    /// </summary>
    public static Dictionary<string, int> RollLoot(ResourceNodeDef def, System.Func<float> roll, System.Func<int, int, int> range)
    {
        var got = new Dictionary<string, int>();
        foreach (var l in def.Loot)
            if (roll() < l.Chance) got[l.Material] = got.GetValueOrDefault(l.Material) + range(l.Yield[0], l.Yield[1]);
        if (got.Count == 0) got[def.Material] = range(def.Yield[0], def.Yield[1]);
        return got;
    }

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
        // Feste Standorte zuletzt, damit die Nummern der gewuerfelten Stellen gleich bleiben. Hoehe: Wasserspiegel am Weiher oder im Bach.
        foreach (var def in FixedTypes(GameData.Db, t))
            for (var i = 0; i < t.Count($"interact.node_fixed.{def.Id}"); i++)
            {
                var at = t.FArr($"interact.node_fixed.{def.Id}.{i}");
                var rgb = t.FArr($"interact.node_placeholder.{def.Id}.color");
                var y = Mathf.Max(terrain.HeightAt(at[0], at[1]), Pond.InClear(t, at[0], at[1]) ? Pond.Level(t, terrain) : Brook.InBed(at[0], at[1], 0f) ? Brook.LevelAt(at[0], at[1]) : float.MinValue);
                var node = new ResourceNode();
                node.Setup(this, _nodes.Count, def, Vec(t.FArr($"interact.node_placeholder.{def.Id}.size")), new Color(rgb[0], rgb[1], rgb[2]), t.S($"interact.node_placeholder.{def.Id}.model"));
                node.Position = new Vector3(at[0], y, at[1]);
                node.Rotation = new Vector3(0, Mathf.DegToRad(at[2]), 0);
                AddChild(node);
                _nodes.Add(node);
            }
        GD.Print($"[Welt] {_nodes.Count} Sammelstellen gesetzt");
        if (CmdArgs.Has("list-nodes"))
            foreach (var n in _nodes.Where(n => n.Def.Tool is not null || CmdArgs.Get("list-nodes") == "all"))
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
        if (!node.Available) return; // jemand war schneller, oder es liegt ein Boden darueber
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
        if (node.Def.Loot.Count > 0)
        {
            GatherLoot(peer, node);
            return;
        }
        // Schlagen: Abklingzeit je Spieler (mit Toleranz fuer das Netz). Zu schnelle Schlaege fallen still weg.
        var strike = node.Def.Hits > 1;
        var now = Time.GetTicksMsec();
        if (strike && _lastHit.TryGetValue(peer, out var last) && !HitAllowed(t, now, last)) return;

        // Erster Schlag (oder Stelle ohne Schlaege): Ertrag wuerfeln und festlegen, wie viele Schlaege es braucht.
        if (node.HitsTotal == 0)
        {
            node.PlannedYield = Mathf.RoundToInt(_yieldRng.RandiRange(node.Def.Yield[0], node.Def.Yield[1]) * mult);
            node.SetHits(0, HitsFor(node.Def, mult));
        }
        var (hit, total) = (node.HitsDone + 1, node.HitsTotal);
        var share = HitShare(node.PlannedYield, total, hit);
        var given = share > 0 ? _inventory.Give(peer, node.Def.Material, share) : 0;
        DutyService.Current?.NoteCollected(given);
        if (share > 0 && given == 0)
        {
            // Nichts passt mehr in den Rucksack: Der Schlag zaehlt nicht, eine unberuehrte Stelle bleibt unberuehrt.
            if (node.HitsDone == 0) { node.SetHits(0, 0); node.PlannedYield = 0; }
            _inventory.Tell(peer, "HUD_INV_FULL");
            return;
        }
        if (strike) _lastHit[peer] = now;
        if (given > 0)
        {
            GD.Print($"[Sammeln] Peer {peer} +{given} {node.Def.Material} Stelle {index}");
            Gathered?.Invoke(node.Def.Material, given);
        }
        if (hit < total)
        {
            SetHits(index, hit, total);
            return;
        }
        // Unerschoepfliche Stellen (interact.node_endless, z. B. die Angelstelle) bleiben stehen und geben jedes Mal wieder.
        // respawn_days 0 allein heisst dagegen: einmalig (Holzstapel, Schrott, Kiste).
        if (IsEndless(GameData.Tuning, node.Def.Id))
        {
            node.PlannedYield = 0;
            if (strike) SetHits(index, 0, 0);
            else node.SetHits(0, 0);
            return;
        }
        Empty(node);
    }

    /// <summary>Host: eine Stelle mit gemischter Beute in einem Griff leeren. Passt gar nichts in den Rucksack, bleibt sie zu.</summary>
    private void GatherLoot(long peer, ResourceNode node)
    {
        var total = 0;
        foreach (var (material, count) in RollLoot(node.Def, _yieldRng.Randf, _yieldRng.RandiRange))
        {
            var given = _inventory.Give(peer, material, count);
            if (given <= 0) continue;
            total += given;
            GD.Print($"[Sammeln] Peer {peer} +{given} {material} Stelle {node.Index}");
            Gathered?.Invoke(material, given);
        }
        if (total == 0)
        {
            _inventory.Tell(peer, "HUD_INV_FULL");
            return;
        }
        DutyService.Current?.NoteCollected(total);
        Empty(node);
    }

    private void Empty(ResourceNode node)
    {
        node.DepletedDay = TimeService.Instance.Day;
        SetState(node.Index, true);
        Emptied?.Invoke(node.Def.Id);
    }

    /// <summary>Host: Stand der Schlaege setzen und verteilen (bei allen wackelt das Modell).</summary>
    private void SetHits(int index, int done, int total)
    {
        ApplyHit(index, done, total);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyHit, index, done, total);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyHit(int index, int done, int total)
    {
        if (index < 0 || index >= _nodes.Count) return;
        _nodes[index].SetHits(done, total);
        if (done > 0) _nodes[index].PlayHit();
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
        // Angeschlagene Stellen: je drei Zahlen (Index, Schlaege bisher, Schlaege gesamt).
        var hit = _nodes.Where(n => n.HitsDone > 0).SelectMany(n => new[] { n.Index, n.HitsDone, n.HitsTotal }).ToArray();
        if (hit.Length > 0) RpcId(peer, MethodName.ApplyHitList, hit);
    }

    private void OnPlayerLeft(long peer) => _lastHit.Remove(peer);

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyHitList(int[] flat)
    {
        for (var i = 0; i + 2 < flat.Length; i += 3)
            if (flat[i] >= 0 && flat[i] < _nodes.Count) _nodes[flat[i]].SetHits(flat[i + 1], flat[i + 2]);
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

    /// <summary>
    /// Host: angeschlagene Stellen fuer den Spielstand (Index -> Schlaege bisher, Schlaege gesamt, gewuerfelter Ertrag).
    /// Noch nicht im Spielstand: siehe <see cref="RestoreHits"/>.
    /// </summary>
    public Dictionary<int, int[]> HitStates() =>
        _nodes.Where(n => n.HitsDone > 0).ToDictionary(n => n.Index, n => new[] { n.HitsDone, n.HitsTotal, n.PlannedYield });

    /// <summary>Host: Stand aus einem Spielstand uebernehmen und verteilen. Angeschlagene Stellen beginnen wieder vorne.</summary>
    public void Restore(IReadOnlyDictionary<int, int> depleted)
    {
        if (!NetSession.Instance.IsHost) return;
        foreach (var node in _nodes)
        {
            var was = depleted.TryGetValue(node.Index, out var day);
            if (was) node.DepletedDay = day;
            if (node.Depleted != was) SetState(node.Index, was);
            else if (node.HitsTotal > 0) { node.PlannedYield = 0; SetHits(node.Index, 0, 0); }
        }
    }

    /// <summary>Host: angeschlagene Stellen aus einem Spielstand uebernehmen (nach <see cref="Restore"/> aufrufen).</summary>
    public void RestoreHits(IReadOnlyDictionary<int, int[]> hits)
    {
        if (!NetSession.Instance.IsHost) return;
        foreach (var (index, v) in hits)
        {
            if (index < 0 || index >= _nodes.Count || v.Length != 3 || _nodes[index].Depleted) continue;
            if (v[1] <= 1 || v[0] <= 0 || v[0] >= v[1] || v[2] < 0) continue;
            _nodes[index].PlannedYield = v[2];
            _nodes[index].SetHits(v[0], v[1]);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyHitList, new[] { index, v[0], v[1] });
        }
    }

    public string Describe() => $"{_nodes.Count(n => n.Depleted)}/{_nodes.Count}";
}
