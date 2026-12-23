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

/// <summary>Reine Regeln der Fundstuecke (GDD Kap. 05 und 06; <c>world.json</c> → <c>curios</c>, <c>tuning.json</c> → <c>curios</c>), im Selbsttest geprueft.</summary>
public static class CurioRules
{
    /// <summary>Naechstes Fundstueck in der Reihenfolge der Daten, das noch im Wald liegt; null = alle gefunden.</summary>
    public static CurioDef? Next(IEnumerable<CurioDef> all, IReadOnlySet<string> found) => all.FirstOrDefault(c => !found.Contains(c.Id));

    /// <summary>Gemuetlichkeit, die die ausgestellten Stuecke geben: nur mit einem heilen Regal.</summary>
    public static int Comfort(GameDb db, Tuning t, int found, IReadOnlyDictionary<string, int> counts) =>
        counts.Any(kv => kv.Value > 0 && FurnitureRules.UseOf(db, t, kv.Key) == FurnitureUse.Finds) ? found * t.I("curios.comfort") : 0;

    /// <summary>Freigehaltene Kreise um die Baumstuempfe (x, z, Radius), fuer Streuung und Gras.</summary>
    public static IEnumerable<float[]> Clearings(GameDb db, Tuning t) => db.World.Curios.Select(c => new[] { c.AtXz[0], c.AtXz[1], t.F("curios.clear_m") });

    public static string NameKey(CurioDef c) => $"WORLD_{c.Id.ToUpperInvariant()}";
    public static string HintKey(CurioDef c) => $"CURIO_HINT_{c.Id.ToUpperInvariant()}";
}

/// <summary>
/// Margits Schatzsuche: Acht Fundstuecke liegen im Wald auf Baumstuempfen mit rotem Wollband. Wer eines mitnimmt, fuellt das
/// Fundstueck-Regal aller Spieler; das Regal (<see cref="FurnitureUse.Finds"/>) verraet mit <c>E</c>, wo das naechste liegt.
/// Host-autoritativ: Clients fragen an, der Host fuehrt die Liste und schickt sie allen (auch Nachzueglern). Steht im Spielstand.
/// Kind der Spielszene, darum auf allen Peers unter demselben Pfad. Tests: <c>--curios=&lt;n&gt;</c> (so viele schon gefunden), <c>--bot-curio=&lt;s&gt;</c>.
/// </summary>
public partial class Curios : Node3D
{
    public static Curios? Current { get; private set; }

    private readonly List<string> _found = new();
    private readonly Dictionary<string, CurioBody> _bodies = new();
    private float _bot;

    public IReadOnlyList<string> Found => _found;
    public static IReadOnlyList<CurioDef> All => GameData.Db.World.Curios;
    public CurioDef? Next => CurioRules.Next(All, _found.ToHashSet());

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        _bot = CmdArgs.GetFloat("bot-curio", 0f);
        if (TerrainSampler.Find(GetNode("../World")) is { } ground)
            foreach (var def in All)
            {
                var body = new CurioBody();
                body.Setup(this, def, ground);
                _bodies[def.Id] = body;
                AddChild(body);
            }
        if (NetSession.Instance.IsHost && CmdArgs.Has("curios")) Restore(All.Take((int)CmdArgs.GetFloat("curios", 0f)).Select(c => c.Id));
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (Current == this) Current = null;
    }

    public override void _Process(double delta)
    {
        if (_bot <= 0f || (_bot -= (float)delta) > 0f || GetNodeOrNull<Node3D>($"../Players/{Multiplayer.GetUniqueId()}") is not { } me) return;
        var near = _bodies.Where(b => !IsFound(b.Key)).OrderBy(b => b.Value.GlobalPosition.DistanceSquaredTo(me.GlobalPosition)).Select(b => b.Value).FirstOrDefault();
        near?.Interact();
    }

    public bool IsFound(string id) => _found.Contains(id);

    /// <summary>Lage eines Fundstuecks in der Welt (Tests, Admin).</summary>
    public Vector3 PlaceOf(string id) => _bodies[id].GlobalPosition;

    // ------------------------------------------------------------------ Mitnehmen

    public void RequestTake(string id)
    {
        if (NetSession.Instance.IsHost) Take(Multiplayer.GetUniqueId(), id);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.TakeRequest, id);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void TakeRequest(string id)
    {
        if (NetSession.Instance.IsHost) Take(Multiplayer.GetRemoteSenderId(), id);
    }

    private void Take(long peer, string id)
    {
        if (IsFound(id) || !_bodies.TryGetValue(id, out var body) || GetNodeOrNull<PlayerController>($"../Players/{peer}") is not { } player) return;
        if (player.GlobalPosition.DistanceTo(body.GlobalPosition) > GameData.Tuning.F("interact.range_m") + GameData.Tuning.F("interact.host_range_slack_m")) return;
        _found.Add(id);
        GD.Print($"[Fundstueck] Peer {peer} findet {id} ({_found.Count}/{All.Count})");
        Announce(id, player.DisplayName, _found.ToArray());
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Announce, id, player.DisplayName, _found.ToArray());
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Announce(string id, string who, string[] found)
    {
        Apply(found);
        if (_bodies.TryGetValue(id, out var body)) AudioService.Current?.PlayWorld("curio", body.GlobalPosition);
        if (All.FirstOrDefault(c => c.Id == id) is not { } def) return;
        var shelf = BuildService.Current?.PiecesWith(FurnitureUse.Finds).Any() == true;
        var text = NetSession.Instance.IsSolo
            ? string.Format(Tr("HUD_CURIO_FOUND"), Tr(CurioRules.NameKey(def)), _found.Count, All.Count)
            : string.Format(Tr("HUD_CURIO_FOUND_BY"), who, Tr(CurioRules.NameKey(def)), _found.Count, All.Count);
        InventoryService.Current?.ShowLocal($"{text} {Tr(shelf ? "HUD_CURIO_ON_SHELF" : "HUD_CURIO_NEEDS_SHELF")}");
    }

    // ------------------------------------------------------------------ Regal

    /// <summary>Hinweis neben dem Fadenkreuz am Regal.</summary>
    public string ShelfPrompt(string name) =>
        $"{name} ({_found.Count}/{All.Count}): {Tr(Next is null ? "CURIO_ALL" : "CURIO_READ")}";

    /// <summary>Margits Zettel am Regal: wo das naechste Stueck liegt. Nur fuer den, der ihn liest.</summary>
    public void ReadNote() =>
        InventoryService.Current?.ShowLocal(Next is { } next ? string.Format(Tr("CURIO_NOTE"), Tr(CurioRules.HintKey(next))) : Tr("CURIO_NOTE_DONE"));

    // ------------------------------------------------------------------ Abgleich und Spielstand

    private void OnPlayerJoined(long peer)
    {
        if (NetSession.Instance.IsHost && peer != Multiplayer.GetUniqueId() && _found.Count > 0) RpcId(peer, MethodName.Sync, _found.ToArray());
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void Sync(string[] found) => Apply(found);

    private void Apply(IEnumerable<string> found)
    {
        var known = found.Where(id => All.Any(c => c.Id == id)).Distinct().ToList();
        _found.Clear();
        _found.AddRange(known);
        foreach (var (id, body) in _bodies) body.Show(!IsFound(id));
        foreach (var piece in BuildService.Current?.PiecesWith(FurnitureUse.Finds) ?? Enumerable.Empty<BuiltPiece>()) piece.ShowFinds();
        CozyService.Current?.Recount();
    }

    public List<string> Snapshot() => _found.ToList();

    public void Restore(IEnumerable<string> found)
    {
        Apply(found);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.Sync, _found.ToArray());
    }

    /// <summary>Fuer NETSTATE: gefunden / davon in einem Regal zu sehen.</summary>
    public string Describe() => $"{_found.Count}/{BuildService.Current?.PiecesWith(FurnitureUse.Finds).Sum(p => p.FindsVisible) ?? 0}";
}

/// <summary>Baumstumpf mit rotem Wollband (bleibt stehen) und das Fundstueck darauf, das man mitnehmen kann.</summary>
public partial class CurioBody : StaticBody3D, IInteractable
{
    private Curios _owner = null!;
    private CurioDef _def = null!;
    private Node3D? _item;

    public string PromptText => string.Format(Tr("CURIO_TAKE"), Tr(CurioRules.NameKey(_def)));
    public float HoldTimeS => 0f;
    public bool Available => !_owner.IsFound(_def.Id);
    public void Interact() => _owner.RequestTake(_def.Id);

    public void Setup(Curios owner, CurioDef def, TerrainSampler ground)
    {
        (_owner, _def, Name) = (owner, def, $"Curio_{def.Id}");
        var t = GameData.Tuning;
        var (x, z) = (def.AtXz[0], def.AtXz[1]);
        var top = t.F("curios.stump_top_m");
        Position = new Vector3(x, ground.HeightAt(x, z) + top, z);
        Rotation = new Vector3(0f, Mathf.DegToRad(def.YawDeg), 0f);
        (CollisionLayer, CollisionMask) = (Interactor.InteractLayer, 0);
        var box = t.FArr("curios.box_m");
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new Vector3(box[0], box[1], box[2]) }, Position = Vector3.Up * (box[1] / 2f) });

        var solid = new StaticBody3D { Name = "Stump", CollisionLayer = 1, CollisionMask = 0, Position = Vector3.Down * top };
        solid.AddChild(new CollisionShape3D { Shape = new CylinderShape3D { Radius = t.F("curios.stump_radius_m"), Height = top }, Position = Vector3.Up * (top / 2f) });
        AddChild(solid);
        if (DisplayServer.GetName() == "headless") return;
        solid.AddChild(Res.Load<PackedScene>(t.S("curios.stump")).Instantiate<Node3D>());
        AddChild(_item = Res.Load<PackedScene>(CurioModel(def)).Instantiate<Node3D>());
    }

    public static string CurioModel(CurioDef def) => $"res://assets/models/{def.Model}.glb";

    public void Show(bool there)
    {
        if (_item is not null) _item.Visible = there;
    }
}
