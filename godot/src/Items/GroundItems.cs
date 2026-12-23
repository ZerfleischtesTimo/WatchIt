using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Items;

/// <summary>
/// Abgelegtes in der Welt: Taste <c>drop</c> (G) legt den gewaehlten Stapel aus dem Rucksack vor die Fuesse, E hebt ihn wieder
/// auf (soweit er in den Rucksack passt, der Rest bleibt liegen). Liegt in <c>ground.merge_m</c> schon ein Haufen derselben
/// Sache, kommt es dazu. Host-autoritativ: Clients fragen an, der Host nimmt und gibt und schickt allen die Haufen
/// (auch Nachzueglern). Die Haufen stehen im Spielstand. Werkzeuge und Handgeraete legt man nicht ab.
/// Kind von <see cref="InventoryService"/>, darum auf allen Peers unter demselben Pfad.
/// </summary>
public partial class GroundItems : Node3D
{
    private const uint WorldLayer = 1;

    public static GroundItems? Current { get; private set; }

    /// <summary>Ein Haufen: was, wie viel, wo.</summary>
    public readonly record struct Pile(string Id, int Count, Vector3 Pos);

    private readonly Dictionary<int, Pile> _piles = new();
    private readonly Dictionary<int, GroundPile> _nodes = new();
    private int _nextUid = 1;
    private InventoryService _inventory = null!;
    private double _botWait = -1;

    public IReadOnlyDictionary<int, Pile> Piles => _piles;

    public override void _EnterTree() => Current = this;

    public override void _ExitTree()
    {
        if (Current == this) Current = null;
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
    }

    public override void _Ready()
    {
        Name = "GroundItems";
        _inventory = GetParent<InventoryService>();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        // Test-Bot: --bot-drop=<id> legt den Stapel nach --bot-drop-s ab und hebt ihn eine Sekunde spaeter wieder auf (--bot-drop-keep: liegen lassen, fuer Bilder).
        if (OS.IsDebugBuild() && CmdArgs.Has("bot-drop")) _botWait = CmdArgs.GetFloat("bot-drop-s", 2f);
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (!e.IsActionPressed(InputSetup.Drop) || SleepService.Current?.LocalSleeping == true) return;
        // Im Spiel: der gewaehlte Hotbar-Stapel. Im offenen Rucksack-Reiter: was die Detailzeile zeigt (ueberfahrener Platz).
        if (Input.MouseMode == Input.MouseModeEnum.Captured) RequestDrop(ToolService.Current?.Selected ?? "");
        else if (UI.Hud.ActiveTab == UI.HudBackpackTab.Key) RequestDrop(UI.HudBackpackTab.Shown);
    }

    public override void _Process(double delta)
    {
        if (_botWait < 0) return;
        _botWait -= delta;
        if (_botWait > 0) return;
        var id = CmdArgs.Get("bot-drop");
        if (_piles.Values.All(p => p.Id != id))
        {
            RequestDrop(id);
            _botWait = 1.0;
        }
        else
        {
            if (!CmdArgs.Has("bot-drop-keep") && _piles.FirstOrDefault(kv => kv.Value.Id == id) is { Value.Count: > 0 } pile) RequestPickup(pile.Key);
            _botWait = -1;
        }
    }

    /// <summary>Darf <paramref name="id"/> abgelegt werden? Nur Rucksack-Dinge, keine Werkzeuge oder Handgeraete.</summary>
    public static bool Droppable(GameDb db, string id) =>
        id.Length > 0 && id != ToolService.Hands && Inventory.IsKnown(db, id) && !ToolService.IsCarried(db, id);

    // ------------------------------------------------------------------ Anfragen

    public void RequestDrop(string id)
    {
        if (!Droppable(GameData.Db, id) || _inventory.Local.Count(id) < 1) return;
        if (NetSession.Instance.IsHost) Drop(Multiplayer.GetUniqueId(), id);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.DropRequest, id);
    }

    public void RequestPickup(int uid)
    {
        if (NetSession.Instance.IsHost) Pickup(Multiplayer.GetUniqueId(), uid);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.PickupRequest, uid);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void DropRequest(string id)
    {
        if (NetSession.Instance.IsHost) Drop(Multiplayer.GetRemoteSenderId(), id);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void PickupRequest(int uid)
    {
        if (NetSession.Instance.IsHost) Pickup(Multiplayer.GetRemoteSenderId(), uid);
    }

    // ------------------------------------------------------------------ Host

    private PlayerController? PlayerOf(long peer) =>
        GetTree().CurrentScene?.GetNodeOrNull("Players")?.GetNodeOrNull<PlayerController>(peer.ToString());

    private void Drop(long peer, string id)
    {
        var t = GameData.Tuning;
        if (!Droppable(GameData.Db, id) || PlayerOf(peer) is not { } player) return;
        var count = _inventory.Of(peer).Count(id);
        if (count < 1 || !_inventory.Take(peer, id, count)) return;
        var forward = -player.GlobalTransform.Basis.Z;
        forward = new Vector3(forward.X, 0f, forward.Z).Normalized();
        var at = Ground(player.GlobalPosition + forward * t.F("ground.drop_ahead_m"), player.GlobalPosition.Y);
        var merge = t.F("ground.merge_m");
        var near = _piles.Where(kv => kv.Value.Id == id && kv.Value.Pos.DistanceTo(at) <= merge).Select(kv => kv.Key).FirstOrDefault();
        var uid = near != 0 ? near : _nextUid++;
        var pile = near != 0 ? _piles[near] with { Count = _piles[near].Count + count } : new Pile(id, count, at);
        GD.Print(System.FormattableString.Invariant($"[Ablegen] Peer {peer} legt {id} x{count} ab bei {at.X:0.0},{at.Y:0.0},{at.Z:0.0}{(near != 0 ? $", dazu zu Haufen {near}" : "")}"));
        Set(uid, pile);
        _inventory.Tell(peer, "HUD_DROPPED");
    }

    /// <summary>Host: Material an einer Stelle auf den Boden legen (was nicht mehr in den Rucksack passt).</summary>
    public void HostPlace(string id, int count, Vector3 near)
    {
        if (count < 1 || !NetSession.Instance.IsHost) return;
        var at = Ground(near, near.Y);
        var merge = GameData.Tuning.F("ground.merge_m");
        var old = _piles.Where(kv => kv.Value.Id == id && kv.Value.Pos.DistanceTo(at) <= merge).Select(kv => kv.Key).FirstOrDefault();
        if (old != 0) Set(old, _piles[old] with { Count = _piles[old].Count + count });
        else Set(_nextUid++, new Pile(id, count, at));
    }

    private void Pickup(long peer, int uid)
    {
        var t = GameData.Tuning;
        if (!_piles.TryGetValue(uid, out var pile) || PlayerOf(peer) is not { } player) return;
        if (player.EyePosition.DistanceTo(pile.Pos) > t.F("interact.range_m") + t.F("interact.host_range_slack_m") + t.F("ground.reach_extra_m"))
        {
            _inventory.Tell(peer, "HUD_TOO_FAR");
            return;
        }
        var got = _inventory.Give(peer, pile.Id, pile.Count);
        if (got <= 0)
        {
            _inventory.Tell(peer, "HUD_INV_FULL");
            return;
        }
        GD.Print($"[Ablegen] Peer {peer} hebt {pile.Id} x{got} auf{(got < pile.Count ? $", {pile.Count - got} bleiben liegen" : "")}");
        Set(uid, pile with { Count = pile.Count - got });
    }

    /// <summary>Bodenhoehe unter <paramref name="at"/> (Strahl von oben, World-Layer: Gelaende, Turmboden, Gebautes).</summary>
    private Vector3 Ground(Vector3 at, float feetY)
    {
        var from = new Vector3(at.X, feetY + 1.2f, at.Z);
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(PhysicsRayQueryParameters3D.Create(from, from + Vector3.Down * 6f, WorldLayer));
        return hit.Count > 0 ? hit["position"].AsVector3() : new Vector3(at.X, feetY, at.Z);
    }

    /// <summary>Host: Haufen setzen (Anzahl 0 = weg) und allen schicken.</summary>
    private void Set(int uid, Pile pile)
    {
        Apply(uid, pile.Id, pile.Count, pile.Pos);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Apply, uid, pile.Id, pile.Count, pile.Pos);
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        foreach (var (uid, pile) in _piles) RpcId(peer, MethodName.Apply, uid, pile.Id, pile.Count, pile.Pos);
    }

    // ------------------------------------------------------------------ Alle

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Apply(int uid, string id, int count, Vector3 pos)
    {
        if (count <= 0)
        {
            _piles.Remove(uid);
            if (_nodes.Remove(uid, out var gone)) gone.QueueFree();
            return;
        }
        _piles[uid] = new Pile(id, count, pos);
        if (!_nodes.TryGetValue(uid, out var node))
        {
            node = new GroundPile();
            node.Setup(this, uid, id);
            AddChild(node);
            _nodes[uid] = node;
        }
        node.GlobalPosition = pos;
        node.Count = count;
    }

    // ------------------------------------------------------------------ Spielstand

    public List<Save.GroundSave> Snapshot() => _piles.OrderBy(kv => kv.Key)
        .Select(kv => new Save.GroundSave { Id = kv.Value.Id, Count = kv.Value.Count, Pos = new[] { kv.Value.Pos.X, kv.Value.Pos.Y, kv.Value.Pos.Z } }).ToList();

    public void Restore(IEnumerable<Save.GroundSave> saved)
    {
        if (!NetSession.Instance.IsHost) return;
        foreach (var uid in _piles.Keys.ToList()) Set(uid, _piles[uid] with { Count = 0 });
        foreach (var s in saved.Where(s => s.Count > 0 && s.Pos.Length == 3 && Inventory.IsKnown(GameData.Db, s.Id)))
            Set(_nextUid++, new Pile(s.Id, s.Count, new Vector3(s.Pos[0], s.Pos[1], s.Pos[2])));
    }

    /// <summary>Kurzer Stand fuer Tests: Anzahl Haufen und Summe der Dinge.</summary>
    public string Describe() => $"{_piles.Count}/{_piles.Values.Sum(p => p.Count)}";
}

/// <summary>Ein abgelegter Haufen in der Welt: Modell der Sache, nicht im Weg, mit E aufheben.</summary>
public partial class GroundPile : StaticBody3D, IInteractable
{
    private GroundItems _owner = null!;
    private int _uid;
    private string _id = "";

    public int Count { get; set; }

    public string PromptText => string.Format(Tr("GROUND_PICKUP"), UI.HudIcons.NameOf(GameData.Db, _id), Count);
    public float HoldTimeS => 0f;
    public bool Available => Count > 0;
    public void Interact() => _owner.RequestPickup(_uid);

    public void Setup(GroundItems owner, int uid, string id)
    {
        var t = GameData.Tuning;
        _owner = owner;
        _uid = uid;
        _id = id;
        Name = $"Pile{uid}";
        CollisionLayer = Interactor.InteractLayer;
        CollisionMask = 0;
        var box = t.FArr("ground.box_m");
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new Vector3(box[0], box[1], box[2]) }, Position = Vector3.Up * (box[1] / 2f) });
        var size = t.FArr("tools.placeholder_size_m");
        var visual = ModelLib.Visual(ToolService.HeldModel(GameData.Db, id), new Vector3(size[0], size[1], size[2]), new Color(0.5f, 0.4f, 0.3f));
        var holder = new Node3D { Scale = Vector3.One * t.F("ground.model_scale"), RotationDegrees = new Vector3(0f, (uid * 47) % 360, 0f) };
        holder.AddChild(visual);
        AddChild(holder);
    }
}
