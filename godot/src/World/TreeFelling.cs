using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Audio;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>
/// Baeume faellen und Felsen wegschlagen rund um die Station, damit Platz zum Bauen entsteht (<c>tuning.json</c> → <c>felling</c>). Die Baeume sind Teil der festen
/// Welt (gebackener Wald und Streuung); als Kennung dient ihre Lage in Dezimetern, die auf allen Rechnern gleich ist. Schlaege gehen als Anfrage
/// an den Host, er verteilt Ertrag und Zustand. Gefaellte Baeume bleiben weg (Spielstand), zurueck bleibt ein Stumpf, bis man darueber baut.
/// </summary>
public partial class TreeFelling : Node3D
{
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath ForestPath = "../ForestCollision";
    [Export] public NodePath NodesPath = "../ResourceNodes";

    public static TreeFelling? Current { get; private set; }

    private readonly record struct Instance(MultiMesh Mesh, int Index, Transform3D At);

    private const float Hidden = 0.0001f;
    private readonly Dictionary<Vector2I, List<Instance>> _shown = new();
    private readonly HashSet<Vector2I> _gone = new();
    private readonly Dictionary<Vector2I, (int Done, int Total)> _hits = new();
    private readonly Dictionary<Vector2I, float> _shaking = new();
    private readonly Dictionary<long, ulong> _lastHit = new();
    private ForestCollision _forest = null!;
    private InventoryService _inventory = null!;
    private Node _players = null!;
    private TreeSpot _spot = null!;
    private BuildService? _build;
    private MultiMesh? _stumps;
    private bool _stumpsDirty;

    /// <summary>Gefaellte Baeume (Kennungen).</summary>
    public IReadOnlyCollection<Vector2I> Gone => _gone;

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _players = GetNode(PlayersPath);
        _inventory = GetNode<InventoryService>(InventoryPath);
        _forest = GetNode<ForestCollision>(ForestPath);
        _spot = new TreeSpot { Name = "Spot" };
        _spot.Setup(this);
        AddChild(_spot);
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        NetSession.Instance.PlayerLeft += OnPlayerLeft;
    }

    public override void _ExitTree()
    {
        if (Current == this) Current = null;
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        NetSession.Instance.PlayerLeft -= OnPlayerLeft;
    }

    // ------------------------------------------------------------------ Kennung und Regeln (rein)

    /// <summary>Kennung eines Baums: seine Lage in Dezimetern.</summary>
    public static Vector2I KeyOf(Vector3 at) => new(Mathf.RoundToInt(at.X * 10f), Mathf.RoundToInt(at.Z * 10f));

    /// <summary>Darf hier gefaellt werden? Nur im Umkreis der Station, der Wald dahinter bleibt stehen.</summary>
    public static bool InReach(Tuning t, float x, float z)
    {
        var tower = GameData.Db.World.TowerPosition;
        var r = t.F("felling.radius_m");
        return (x - tower[0]) * (x - tower[0]) + (z - tower[2]) * (z - tower[2]) <= r * r;
    }

    /// <summary>Ertrag einer Art: Baeume geben Holz, Felsen Stein (und brauchen dafuer die Spitzhacke).</summary>
    public static string MaterialOf(Tuning t, string kind) => t.Has($"felling.kinds.{kind}.stone") ? "stone" : "wood";

    private static bool IsRock(string kind) => MaterialOf(GameData.Tuning, kind) == "stone";

    public static int HitsFor(Tuning t, string kind, float mult) => Mathf.Max(1, Mathf.CeilToInt(t.F($"felling.kinds.{kind}.hits") / Mathf.Max(mult, 1f) - 0.001f));

    /// <summary>Waagrechter Abstand eines Punkts vom Grundriss eines Teils (Umriss <paramref name="min"/>..<paramref name="max"/>, gedreht um <paramref name="yawDeg"/>), 0 = darin.</summary>
    public static float DistanceToBox(Vector3 min, Vector3 max, Vector3 pos, float yawDeg, Vector3 point)
    {
        var q = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg)).Inverse() * (point - pos);
        var dx = Mathf.Max(Mathf.Max(min.X - q.X, q.X - max.X), 0f);
        var dz = Mathf.Max(Mathf.Max(min.Z - q.Z, q.Z - max.Z), 0f);
        return Mathf.Sqrt(dx * dx + dz * dz);
    }

    // ------------------------------------------------------------------ Bauen

    /// <summary>Stehende Baeume, die einem Teil im Weg sind: Stamm naeher als <paramref name="clear"/> am Grundriss und auf seiner Hoehe; Felsen, wo sie mit <paramref name="rockShare"/> ihres Radius hineinragen.</summary>
    public IEnumerable<ForestCollision.Tree> InWay(Vector3 min, Vector3 max, Vector3 pos, float yawDeg, float clear, float rockShare)
    {
        var reach = Mathf.Max(new Vector2(min.X, min.Z).Length(), new Vector2(max.X, max.Z).Length()) + clear + 1f;
        var tall = GameData.Tuning.F("felling.tree_height_m");
        return _forest.Around(pos, reach).Where(tree => pos.Y + max.Y > tree.Position.Y && pos.Y + min.Y < tree.Position.Y + (tree.Kind == "stump" || IsRock(tree.Kind) ? tree.Height : tall)
                                                        && DistanceToBox(min, max, pos, yawDeg, tree.Position) < (IsRock(tree.Kind) ? tree.Radius * rockShare : tree.Radius + clear));
    }

    // ------------------------------------------------------------------ Darstellung

    /// <summary>Ein gezeichnetes Exemplar anmelden (Wald-Kacheln, Streuung), damit es verschwinden und wackeln kann.</summary>
    public void Show(Vector3 world, MultiMesh mesh, int index, Transform3D at)
    {
        if (!InReach(GameData.Tuning, world.X, world.Z)) return;
        var key = KeyOf(world);
        if (!_shown.TryGetValue(key, out var list)) _shown[key] = list = new List<Instance>();
        list.Add(new Instance(mesh, index, at));
        if (_gone.Contains(key)) Hide(list[^1]);
    }

    private static void Hide(Instance i) => i.Mesh.SetInstanceTransform(i.Index, new Transform3D(i.At.Basis.Scaled(Vector3.One * Hidden), i.At.Origin));

    public override void _Process(double delta)
    {
        if (!ReferenceEquals(_build, BuildService.Current))
        {
            _build = BuildService.Current;
            if (_build is not null) _build.CoverChanged += _ => _stumpsDirty = true;
        }
        if (_stumpsDirty) ShowStumps();
        if (_shaking.Count == 0) return;
        var t = GameData.Tuning;
        var length = t.F("felling.shake_s");
        foreach (var key in _shaking.Keys.ToList())
        {
            var left = _shaking[key] - (float)delta;
            if (left <= 0f || _gone.Contains(key)) _shaking.Remove(key);
            else _shaking[key] = left;
            if (_gone.Contains(key) || !_shown.TryGetValue(key, out var list)) continue;
            var angle = left <= 0f ? 0f : Mathf.DegToRad(t.F("felling.shake_deg")) * (left / length) * Mathf.Sin(left / length * Mathf.Tau * 2.5f);
            foreach (var i in list) i.Mesh.SetInstanceTransform(i.Index, new Transform3D(new Basis(Vector3.Right, angle) * i.At.Basis, i.At.Origin));
        }
    }

    /// <summary>Stuempfe der gefaellten Baeume neu setzen; unter Boeden und Wegen steht keiner.</summary>
    private void ShowStumps()
    {
        _stumpsDirty = false;
        if (DisplayServer.GetName() == "headless") return;
        var t = GameData.Tuning;
        if (_stumps is null)
        {
            var (mesh, _) = Scatter.LoadMesh(t.S("felling.stump_model"));
            if (mesh is null) return;
            _stumps = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh };
            var node = new MultiMeshInstance3D { Name = "Stumps", Multimesh = _stumps, CastShadow = GeometryInstance3D.ShadowCastingSetting.On };
            AddChild(node);
        }
        var trees = _gone.Select(k => _forest.Find(k)).OfType<ForestCollision.Tree>()
            .Where(tree => tree.Kind != "stump" && !IsRock(tree.Kind) && _build?.CoversGround(tree.Position.X, tree.Position.Z, tree.Radius) != true).ToList();
        _stumps.InstanceCount = trees.Count;
        for (var i = 0; i < trees.Count; i++)
        {
            var scale = trees[i].Radius / t.F("felling.stump_radius_m");
            _stumps.SetInstanceTransform(i, new Transform3D(new Basis(Vector3.Up, trees[i].Key.X * 0.7f).Scaled(new Vector3(scale, t.F("felling.stump_height"), scale)), trees[i].Position));
        }
    }

    /// <summary>Der Baum kippt von <paramref name="yaw"/> weg, schlaegt auf, liegt kurz und vergeht.</summary>
    private void PlayFall(ForestCollision.Tree tree, float yaw)
    {
        var t = GameData.Tuning;
        var (fall, lie, fade) = (t.F("felling.fall_s"), t.F("felling.lie_s"), t.F("felling.fade_s"));
        AudioService.Current?.PlayWorld("crack", tree.Position + Vector3.Up);
        if (DisplayServer.GetName() == "headless") return;
        var axis = new Vector3(Mathf.Cos(yaw), 0f, -Mathf.Sin(yaw)); // quer zur Fallrichtung (-sin, -cos)
        var dir = new Vector3(-Mathf.Sin(yaw), 0f, -Mathf.Cos(yaw));
        var pivot = new Node3D { Name = "Falling", Position = tree.Position };
        AddChild(pivot);
        var (mesh, _) = Scatter.LoadMesh(tree.Model);
        if (mesh is not null)
            pivot.AddChild(new MeshInstance3D { Mesh = Wind.For(tree.Model, mesh), Transform = new Transform3D(tree.At.Basis, tree.At.Origin - tree.Position) });
        var end = Mathf.DegToRad(t.F("felling.fall_deg"));
        var tween = pivot.CreateTween();
        tween.TweenMethod(Callable.From((float a) => pivot.Basis = new Basis(axis, -a)), 0f, end, fall).SetTrans(Tween.TransitionType.Expo).SetEase(Tween.EaseType.In);
        tween.TweenCallback(Callable.From(() =>
        {
            AudioService.Current?.PlayWorld("thud", tree.Position + dir * 3f);
            for (var i = 1; i <= 4; i++) BuildService.Current?.Puff(tree.Position + dir * (i * 1.6f), 1.1f);
        }));
        tween.TweenMethod(Callable.From((float a) => pivot.Basis = new Basis(axis, -a)), end, end - 0.035f, 0.12f).SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.Out);
        tween.TweenMethod(Callable.From((float a) => pivot.Basis = new Basis(axis, -a)), end - 0.035f, end, 0.16f).SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.In);
        tween.TweenInterval(lie);
        tween.TweenProperty(pivot, "position", tree.Position + Vector3.Down * t.F("felling.sink_m"), fade).SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.In);
        tween.TweenCallback(Callable.From(pivot.QueueFree));
    }

    // ------------------------------------------------------------------ Lokaler Spieler

    private PlayerController? Local => _players.GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal);

    /// <summary>Haelt der lokale Spieler etwas, womit man Holz schlaegt?</summary>
    private static bool AxeInHand => ToolService.Current is { Selected: { Length: > 0 } tool } && ToolService.GatherMult(GameData.Db, tool, "wood") > 0f;

    public override void _PhysicsProcess(double delta)
    {
        var tree = BuildService.Current is not { Placing: true } && Local is { } me ? Aimed(me, AxeInHand, ToolService.Current?.LocalBest("stone") is { Length: > 0 }) : null;
        _spot.Aim(tree);
    }

    /// <summary>Der Baum (<paramref name="axe"/>: Axt in der Hand) oder Fels (<paramref name="pick"/>: Spitzhacke dabei) vor dem Spieler: in Reichweite und am naechsten an der Blickrichtung.</summary>
    private ForestCollision.Tree? Aimed(PlayerController me, bool axe, bool pick)
    {
        var t = GameData.Tuning;
        var look = -me.GlobalBasis.Z;
        var flat = new Vector2(look.X, look.Z).Normalized();
        ForestCollision.Tree? best = null;
        var most = Mathf.Cos(Mathf.DegToRad(t.F("felling.aim_deg")));
        foreach (var tree in _forest.Around(me.GlobalPosition, t.F("interact.range_m") + 1f))
        {
            if (!InReach(t, tree.Position.X, tree.Position.Z) || !(IsRock(tree.Kind) ? pick : axe)) continue;
            var to = new Vector2(tree.Position.X - me.GlobalPosition.X, tree.Position.Z - me.GlobalPosition.Z);
            if (to.Length() > t.F("interact.range_m") + tree.Radius) continue;
            var dot = to.Normalized().Dot(flat);
            if (dot <= most) continue;
            (most, best) = (dot, tree);
        }
        return best;
    }

    /// <summary>Der Blickstrahl traf einen grossen Felsen: gemeint ist die Stelle darin, sofern er das Ziel ist.</summary>
    public IInteractable? RockHit(GodotObject collider) => _spot.OnRock && _forest.IsRockBody(collider) ? _spot : null;

    /// <summary>Naechster Baum zum Faellen (Test-Bot).</summary>
    public Vector3? NearestForBot(Vector3 from) =>
        _forest.Around(from, 30f).Where(tree => !IsRock(tree.Kind) && InReach(GameData.Tuning, tree.Position.X, tree.Position.Z)).OrderBy(tree => tree.Position.DistanceSquaredTo(from))
            .Select(tree => (Vector3?)(tree.Position + Vector3.Up * GameData.Tuning.F("felling.spot_height_m"))).FirstOrDefault();

    public (int Done, int Total) HitsOn(Vector2I key) => _hits.GetValueOrDefault(key);

    /// <summary>Lokaler Spieler schlaegt zu: direkt pruefen (Host) oder beim Host anfragen (Client).</summary>
    public void RequestHit(Vector2I key)
    {
        if (NetSession.Instance.IsHost) Hit(Multiplayer.GetUniqueId(), key);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.HitRequest, key);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void HitRequest(Vector2I key)
    {
        if (NetSession.Instance.IsHost) Hit(Multiplayer.GetRemoteSenderId(), key);
    }

    // ------------------------------------------------------------------ Host

    private void Hit(long peer, Vector2I key)
    {
        var t = GameData.Tuning;
        if (_gone.Contains(key) || _forest.Find(key) is not { } tree || !InReach(t, tree.Position.X, tree.Position.Z)) return;
        if (_players.GetNodeOrNull<PlayerController>(peer.ToString()) is not { } player) return;
        var off = new Vector2(player.GlobalPosition.X - tree.Position.X, player.GlobalPosition.Z - tree.Position.Z);
        if (off.Length() > t.F("interact.range_m") + t.F("interact.host_range_slack_m") + tree.Radius)
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }
        var material = MaterialOf(t, tree.Kind);
        var mult = ToolService.Current?.BestMult(peer, material) ?? 0f;
        if (mult <= 0f) return;
        var now = Time.GetTicksMsec();
        if (_lastHit.TryGetValue(peer, out var last) && !ResourceNodes.HitAllowed(t, now, last)) return;
        _lastHit[peer] = now;
        var (done, total) = _hits.GetValueOrDefault(key);
        if (total == 0) total = HitsFor(t, tree.Kind, mult);
        done++;
        if (done < total)
        {
            Send(MethodName.ApplyHit, key, done, total);
            return;
        }
        var yaw = Mathf.Atan2(off.X, off.Y); // faellt vom Spieler weg
        var amount = Mathf.RoundToInt(t.I($"felling.kinds.{tree.Kind}.{material}") * mult);
        var given = _inventory.Give(peer, material, amount);
        if (given < amount) GroundItems.Current?.HostPlace(material, amount - given, player.GlobalPosition);
        DutyService.Current?.NoteCollected(amount);
        GetNodeOrNull<ResourceNodes>(NodesPath)?.NoteGathered(material, amount);
        GD.Print($"[Faellen] Peer {peer} faellt {tree.Kind} {key.X},{key.Y} (+{given} {material}{(given < amount ? $", {amount - given} am Boden" : "")})");
        Send(MethodName.ApplyFell, key, yaw);
    }

    private void Send(StringName method, params Variant[] args)
    {
        Call(method, args);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(method, args);
    }

    /// <summary>Host: einen Baum ohne Schlaege, Ertrag und Schauspiel entfernen (Beispiel-Station, Tests).</summary>
    public void HostClear(Vector2I key)
    {
        if (NetSession.Instance.IsHost && !_gone.Contains(key)) Send(MethodName.ApplyList, new Godot.Collections.Array<Vector2I> { key }, false);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyHit(Vector2I key, int done, int total)
    {
        _hits[key] = (done, total);
        _shaking[key] = GameData.Tuning.F("felling.shake_s");
        if (_forest.Find(key) is { } tree) AudioService.Current?.PlayWorld(IsRock(tree.Kind) ? "pick" : "chop", tree.Position + Vector3.Up * Mathf.Min(1f, tree.Height), GameData.Tuning.F("tools.swing.hit_s"));
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyFell(Vector2I key, float yaw)
    {
        if (_forest.Find(key) is not { } tree) return;
        Remove(key);
        if (IsRock(tree.Kind))
        {
            AudioService.Current?.PlayWorld("thud", tree.Position);
            BuildService.Current?.Puff(tree.Position + Vector3.Up * (tree.Height / 2f), tree.Radius);
        }
        else if (tree.Kind == "stump") BuildService.Current?.Puff(tree.Position, 0.5f);
        else PlayFall(tree, yaw);
    }

    /// <summary>Liste gefaellter Baeume uebernehmen (Beitritt, Spielstand). <paramref name="replace"/>: alles andere steht wieder.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyList(Godot.Collections.Array<Vector2I> keys, bool replace)
    {
        if (replace)
        {
            foreach (var key in _gone.ToList())
            {
                _forest.SetGone(key, false);
                if (_shown.TryGetValue(key, out var list)) foreach (var i in list) i.Mesh.SetInstanceTransform(i.Index, i.At);
            }
            _gone.Clear();
            _hits.Clear();
        }
        foreach (var key in keys) Remove(key);
        _stumpsDirty = true;
    }

    private void Remove(Vector2I key)
    {
        if (!_gone.Add(key)) return;
        _hits.Remove(key);
        _forest.SetGone(key, true);
        if (_shown.TryGetValue(key, out var list)) list.ForEach(Hide);
        _stumpsDirty = true;
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId() || _gone.Count == 0) return;
        RpcId(peer, MethodName.ApplyList, new Godot.Collections.Array<Vector2I>(_gone), true);
    }

    private void OnPlayerLeft(long peer) => _lastHit.Remove(peer);

    // ------------------------------------------------------------------ Spielstand

    public List<int[]> Snapshot() => _gone.OrderBy(k => k.X).ThenBy(k => k.Y).Select(k => new[] { k.X, k.Y }).ToList();

    public void Restore(IEnumerable<int[]> saved)
    {
        if (!NetSession.Instance.IsHost) return;
        Send(MethodName.ApplyList, new Godot.Collections.Array<Vector2I>(saved.Where(k => k.Length == 2).Select(k => new Vector2I(k[0], k[1]))), true);
    }
}

/// <summary>Der eine Interaktionspunkt fuer Baeume: sitzt am Stamm, den der lokale Spieler mit der Axt in der Hand anschaut.</summary>
public partial class TreeSpot : StaticBody3D, IInteractable, IToolUser
{
    private TreeFelling _owner = null!;
    private CollisionShape3D _shape = null!;
    private ForestCollision.Tree? _tree;

    public string PromptText
    {
        get
        {
            if (_tree is not { } tree) return "";
            var name = Tr($"TREE_{tree.Kind}".ToUpperInvariant());
            var (done, total) = _owner.HitsOn(tree.Key);
            return total > 0 ? string.Format(Tr(OnRock ? "NODE_HIT_PROGRESS" : "TREE_FELL_PROGRESS"), name, done, total) : string.Format(Tr(OnRock ? "NODE_HIT" : "TREE_FELL"), name);
        }
    }
    public float HoldTimeS => 0f;
    public bool Available => _tree is not null;
    public bool OnRock => _tree is { } tree && TreeFelling.MaterialOf(GameData.Tuning, tree.Kind) == "stone";
    public bool Repeat => true;
    public string? ToolId => OnRock ? ToolService.Current?.LocalBest("stone") : ToolService.Current?.Selected;
    public void Interact()
    {
        if (_tree is { } tree) _owner.RequestHit(tree.Key);
    }

    public void Setup(TreeFelling owner)
    {
        _owner = owner;
        CollisionLayer = Interactor.InteractLayer;
        CollisionMask = 0;
        _shape = new CollisionShape3D { Shape = new CylinderShape3D { Radius = 0.4f, Height = 2.4f }, Disabled = true };
        AddChild(_shape);
    }

    public void Aim(ForestCollision.Tree? tree)
    {
        if (tree?.Key == _tree?.Key && (tree is null) == (_tree is null)) return;
        _tree = tree;
        _shape.Disabled = tree is null;
        if (tree is not { } t) return;
        ((CylinderShape3D)_shape.Shape).Radius = t.Radius + GameData.Tuning.F("felling.spot_margin_m");
        GlobalPosition = t.Position + Vector3.Up * Mathf.Min(GameData.Tuning.F("felling.spot_height_m"), OnRock ? t.Height / 2f : float.MaxValue);
    }
}
