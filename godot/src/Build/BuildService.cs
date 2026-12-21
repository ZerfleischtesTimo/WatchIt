using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Freies Bausystem (GDD Kap. 05, docs/plan_bausystem.md): Das Baumenue ist ein Reiter im Inventar (<c>UI/BuildTab.cs</c>).
/// <list type="bullet">
/// <item><b>Herstellen</b> (<c>BuildService.Make.cs</c>): alle Rezepte aus <c>materials.crafting</c>, sofort und ohne Station.</item>
/// <item><b>Bauplanphase</b> (<c>BuildService.Placement.cs</c>): Auswahl zeigt eine Vorschau vor dem Spieler (gruen/rot), Linksklick setzt.
/// Moebel stehen frei auf Boden und Plattformen, Bauteile rasten ins Raster (<see cref="BuildGrid"/>, Regeln <see cref="BuildRules"/>).</item>
/// <item><b>Abbauen</b>: Teil anschauen und die Taste <c>dismantle</c> halten, das Material kommt zurueck. Moebel lassen sich
/// aufheben (Interagieren halten) und neu stellen.</item>
/// </list>
/// Host-autoritativ: Clients fragen an, der Host prueft Sperre, Reichweite, Regeln und Kosten (erst Rucksack, dann Lager in
/// <c>build.storage_pull_radius_m</c> um den Spieler) und schickt das Ergebnis an alle und an Nachzuegler. Im Spielstand als Liste <c>built</c>.
/// Der Dienst haengt sich selbst unter <see cref="CraftService"/> ein (Knoten <c>Craft/Build</c>), <c>Game.tscn</c> bleibt unveraendert.
/// </summary>
public partial class BuildService : Node3D
{
    private const uint WorldLayer = 1;

    public static BuildService? Current { get; private set; }

    [Export] public NodePath PlayersPath = "../../Players";
    [Export] public NodePath InventoryPath = "../../Inventory";
    [Export] public NodePath EconomyPath = "../../Economy";
    [Export] public NodePath TowerPath = "../../World/Tower";
    [Export] public NodePath WorldPath = "../../World";

    /// <summary>Gesetzte Teile, Sperren oder die Bauplanphase haben sich geaendert (alle Peers).</summary>
    public event Action? Changed;
    /// <summary>Host: Ein Rezept wurde einmal hergestellt (Rezept-Id). Fuer Auftraege.</summary>
    public event Action<string>? Crafted;
    /// <summary>Host: Ein Teil wurde neu gesetzt (Moebel- oder Bauteil-Id). Fuer Auftraege.</summary>
    public event Action<string>? Built;

    private readonly Dictionary<int, Placed> _pieces = new();
    private readonly Dictionary<int, BuiltPiece> _nodes = new();
    private IReadOnlyList<BuildEntry> _entries = Array.Empty<BuildEntry>();
    private InventoryService _inventory = null!;
    private Node _players = null!;
    private EconomyService? _economy;
    private int _nextUid = 1; // nur Host

    public IReadOnlyList<BuildEntry> Entries => _entries;
    public IReadOnlyCollection<Placed> Pieces => _pieces.Values;
    public int Count => _pieces.Count;
    public BuildGrid Grid { get; private set; }

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        _entries = BuildCatalog.Entries(GameData.Db, t);
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        _economy = GetNodeOrNull<EconomyService>(EconomyPath);
        // Raster: Zellmitten ab Turmmitte, Hoehenstufen ab Turmfuss (ohne Turm: Weltursprung).
        Grid = BuildGrid.From(t, GetNodeOrNull<Node3D>(TowerPath)?.GlobalPosition ?? Vector3.Zero);
        _terrain = World.TerrainSampler.Find(GetNode(WorldPath));
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        _inventory.Changed += OnOutsideChanged;
        if (_economy is not null) _economy.Changed += OnOutsideChanged;
        // Lager und Turm stehen in der Szene vor diesem Knoten nicht sicher bereit: erst nach dem Start anhaengen.
        Callable.From(Subscribe).CallDeferred();
        UI.Hud.RegisterTab(new UI.BuildTab());
    }

    private void Subscribe()
    {
        if (Stockpile.Current is { } storage) storage.Changed += OnOutsideChanged;
        if (TowerRepair.Current is { } repair) repair.Changed += OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.OwnedChanged += OnOutsideChanged;
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        _inventory.Changed -= OnOutsideChanged;
        if (_economy is not null) _economy.Changed -= OnOutsideChanged;
        if (Stockpile.Current is { } storage) storage.Changed -= OnOutsideChanged;
        if (TowerRepair.Current is { } repair) repair.Changed -= OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.OwnedChanged -= OnOutsideChanged;
        if (Current == this) Current = null;
    }

    private void OnOutsideChanged() => Changed?.Invoke();

    private PlayerController? PlayerOf(long peer) => _players.GetNodeOrNull<PlayerController>(peer.ToString());
    private PlayerController? LocalPlayer => PlayerOf(Multiplayer.GetUniqueId());

    /// <summary>Taste einer Aktion fuer Hinweise («E», «X»).</summary>
    public static string KeyName(string action) =>
        InputMap.HasAction(action)
            ? InputMap.ActionGetEvents(action).OfType<InputEventKey>().Select(k => OS.GetKeycodeString(k.PhysicalKeycode)).FirstOrDefault() ?? "?"
            : "?";

    // ------------------------------------------------------------------ Katalog (lokaler Spieler)

    /// <summary>Eine Kachel des Baumenues, wie sie der lokale Spieler jetzt sieht.</summary>
    public readonly record struct Row(BuildEntry Entry, BuildState State, BuildLock Lock, IReadOnlyDictionary<string, int> Missing, bool Owned);

    /// <summary>Rang und Turmstufe fuer die Sperren. Katalogposten und Tonbaender schalten noch nichts frei (kein System dafuer).</summary>
    public UnlockContext Context() => new(_economy?.Rank.Rank ?? 0, TowerRepair.Current?.Stage ?? 0, _ => false, _ => false);

    /// <summary>Was der lokale Spieler ausgeben kann: Rucksack plus Lager, wenn er in dessen Reichweite steht.</summary>
    public int LocalHave(string id)
    {
        var have = _inventory.Local.Count(id);
        if (Stockpile.Current is { } storage && LocalPlayer is { } me && storage.InPullRange(me.GlobalPosition)) have += storage.Stock.GetValueOrDefault(id);
        return have;
    }

    public IReadOnlyList<string> Categories() => BuildCatalog.Categories(GameData.Db, _entries);

    /// <summary>Kacheln einer Kategorie mit Zustand: frei, Material fehlt (welches), gesperrt (Grund), Werkzeug schon vorhanden.</summary>
    public IReadOnlyList<Row> Rows(string category)
    {
        var ctx = Context();
        var mine = ToolService.Current?.Local;
        return _entries.Where(e => e.Category == category).Select(e =>
        {
            var block = BuildCatalog.LockOf(GameData.Db, e, ctx);
            var missing = BuildCatalog.Missing(e.Cost, LocalHave);
            var owned = e.Tool is { } tool && mine?.Contains(tool) == true;
            return new Row(e, block.Locked ? BuildState.Locked : missing.Count > 0 ? BuildState.Missing : BuildState.Ok, block, missing, owned);
        }).ToList();
    }

    /// <summary>Uebersetzter Grund einer Sperre («ab Rang Ranger», «ab Turmstufe 2»); leer = frei.</summary>
    public string LockText(BuildLock block) =>
        block.Locked ? string.Format(Tr(block.Key), block.ArgIsKey ? Tr(block.Arg) : block.Arg) : "";

    /// <summary>«2 Bretter, 1 Kleinteile».</summary>
    public string MaterialList(IReadOnlyDictionary<string, int> items) =>
        string.Join(", ", items.Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}"));

    // ------------------------------------------------------------------ Regeln mit der Welt (jeder Peer)

    /// <summary>Taststrahl senkrecht nach unten auf dem World-Layer; Hoehe des Treffers oder null.</summary>
    private float? ProbeDown(Vector3 from, float length, int ignoreUid = 0)
    {
        var query = PhysicsRayQueryParameters3D.Create(from, from + Vector3.Down * length, WorldLayer);
        if (ignoreUid != 0 && _nodes.TryGetValue(ignoreUid, out var skip)) query.Exclude = new Godot.Collections.Array<Rid> { skip.GetRid() };
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        return hit.Count == 0 ? null : hit["position"].AsVector3().Y;
    }

    /// <summary>Lage und Drehung, wie der Host sie annimmt: Bauteile auf dem Raster, Moebel auf ihrem Dreh-Raster.</summary>
    public (Vector3 Pos, float YawDeg) Normalize(BuildEntry entry, Vector3 pos, float yawDeg)
    {
        var t = GameData.Tuning;
        return entry.Kind == BuildKind.Part
            ? (Grid.Snap(pos), BuildCatalog.SnapYaw(yawDeg, t.F("build.place.part_rot_snap_deg")))
            : (pos, BuildCatalog.SnapYaw(yawDeg, t.F("build.furniture_rot_snap_deg")));
    }

    /// <summary>
    /// Darf dieser Eintrag hier stehen? Textschluessel des Hindernisses, leer = geht. <paramref name="ignoreUid"/> = das Moebel,
    /// das gerade versetzt wird (zaehlt nicht als Hindernis).
    /// </summary>
    public string Problem(BuildEntry entry, Vector3 pos, float yawDeg, int ignoreUid = 0)
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        if (entry.Kind == BuildKind.Part)
            return BuildRules.PartProblem(db, t, Grid, db.PartById[entry.Id], pos, yawDeg, _pieces.Values, (from, length) => ProbeDown(from, length));
        if (entry.Kind != BuildKind.Furniture) return BuildCatalog.LockLater;

        // Moebel: braucht festen Grund direkt darunter und einen freien Raum in seiner Groesse.
        var up = t.F("build.place.probe_up_m");
        var tolerance = t.F("build.place.support_tolerance_m");
        if (ProbeDown(pos + Vector3.Up * up, up + tolerance, ignoreUid) is null) return "BUILD_BAD_GROUND";
        var box = BuildShapes.Furniture(t, db.FurnitureById[entry.Id]).Solid[0];
        // Knapp ueber dem Grund und etwas schmaler pruefen, damit Boden und Nachbarn auf Stoss nicht als Hindernis zaehlen.
        var size = new Vector3(box.Size.X - tolerance, Mathf.Max(box.Size.Y - 2f * tolerance, tolerance), box.Size.Z - tolerance);
        var basis = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg));
        var query = new PhysicsShapeQueryParameters3D
        {
            Shape = new BoxShape3D { Size = size }, CollisionMask = WorldLayer,
            Transform = new Transform3D(basis, pos + Vector3.Up * (box.Size.Y / 2f + tolerance)),
        };
        if (ignoreUid != 0 && _nodes.TryGetValue(ignoreUid, out var skip)) query.Exclude = new Godot.Collections.Array<Rid> { skip.GetRid() };
        return GetWorld3D().DirectSpaceState.IntersectShape(query, 1).Count > 0 ? "BUILD_BAD_BLOCKED" : "";
    }

    // ------------------------------------------------------------------ Anfragen

    /// <summary>Lokaler Spieler will ein Teil setzen.</summary>
    public void RequestPlace(string id, Vector3 pos, float yawDeg)
    {
        if (NetSession.Instance.IsHost) Place(Multiplayer.GetUniqueId(), id, pos, yawDeg);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.PlaceRequest, id, pos, yawDeg);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void PlaceRequest(string id, Vector3 pos, float yawDeg)
    {
        if (NetSession.Instance.IsHost) Place(Multiplayer.GetRemoteSenderId(), id, pos, yawDeg);
    }

    /// <summary>Lokaler Spieler will ein aufgehobenes Moebel an einen neuen Ort stellen (ohne Kosten).</summary>
    public void RequestMove(int uid, Vector3 pos, float yawDeg)
    {
        if (NetSession.Instance.IsHost) Move(Multiplayer.GetUniqueId(), uid, pos, yawDeg);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.MoveRequest, uid, pos, yawDeg);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void MoveRequest(int uid, Vector3 pos, float yawDeg)
    {
        if (NetSession.Instance.IsHost) Move(Multiplayer.GetRemoteSenderId(), uid, pos, yawDeg);
    }

    /// <summary>Lokaler Spieler will ein Teil abbauen.</summary>
    public void RequestDismantle(int uid)
    {
        if (NetSession.Instance.IsHost) Dismantle(Multiplayer.GetUniqueId(), uid);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.DismantleRequest, uid);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void DismantleRequest(int uid)
    {
        if (NetSession.Instance.IsHost) Dismantle(Multiplayer.GetRemoteSenderId(), uid);
    }

    // ------------------------------------------------------------------ Host

    /// <summary>Host: steht der Spieler nah genug an diesem Punkt? Sonst Meldung an ihn.</summary>
    private bool InReach(long peer, PlayerController player, Vector3 at)
    {
        var t = GameData.Tuning;
        if (player.EyePosition.DistanceTo(at) <= t.F("build.place.range_m") + t.F("build.place.host_slack_m")) return true;
        _inventory.Tell(peer, "HUD_TOO_FAR");
        return false;
    }

    private void Place(long peer, string id, Vector3 pos, float yawDeg)
    {
        if (BuildCatalog.Find(_entries, id) is not { Kind: not BuildKind.Recipe } entry || PlayerOf(peer) is not { } player) return;
        if (BuildCatalog.LockOf(GameData.Db, entry, Context()).Locked)
        {
            _inventory.Tell(peer, "HUD_BUILD_LOCKED");
            return;
        }
        if (_pieces.Count >= GameData.Tuning.I("build.place.max_pieces"))
        {
            _inventory.Tell(peer, "HUD_BUILD_LIMIT");
            return;
        }
        (pos, yawDeg) = Normalize(entry, pos, yawDeg);
        if (!InReach(peer, player, pos)) return;
        if (Problem(entry, pos, yawDeg) is { Length: > 0 } problem)
        {
            _inventory.Tell(peer, problem);
            return;
        }
        if (Stockpile.Current is not { } storage || !storage.TakeCombined(peer, entry.Cost, player.GlobalPosition))
        {
            _inventory.Tell(peer, "HUD_REPAIR_MISSING");
            return;
        }
        var piece = new Placed(_nextUid++, id, pos, yawDeg);
        ApplyPlace(piece.Uid, piece.Id, piece.Pos, piece.YawDeg);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyPlace, piece.Uid, piece.Id, piece.Pos, piece.YawDeg);
        GD.Print($"[Bau] Peer {peer} setzt {id} bei {Fmt(pos)} ({Stockpile.Describe(entry.Cost)})");
        Built?.Invoke(id);
    }

    private void Move(long peer, int uid, Vector3 pos, float yawDeg)
    {
        if (!_pieces.TryGetValue(uid, out var piece) || PlayerOf(peer) is not { } player) return; // schon abgebaut: jemand war schneller
        if (BuildCatalog.Find(_entries, piece.Id) is not { Kind: BuildKind.Furniture } entry) return;
        (pos, yawDeg) = Normalize(entry, pos, yawDeg);
        if (!InReach(peer, player, pos)) return;
        if (Problem(entry, pos, yawDeg, uid) is { Length: > 0 } problem)
        {
            _inventory.Tell(peer, problem);
            return;
        }
        ApplyMove(uid, pos, yawDeg);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyMove, uid, pos, yawDeg);
        GD.Print($"[Bau] Peer {peer} versetzt {piece.Id} nach {Fmt(pos)}");
    }

    private void Dismantle(long peer, int uid)
    {
        if (!_pieces.TryGetValue(uid, out var piece) || PlayerOf(peer) is not { } player) return;
        if (!InReach(peer, player, _nodes.TryGetValue(uid, out var node) ? node.AimPoint : piece.Pos)) return;
        if (BuildRules.DismantleProblem(GameData.Db, Grid, piece, _pieces.Values) is { Length: > 0 } problem)
        {
            _inventory.Tell(peer, problem);
            return;
        }
        // Nichts faellt weg: passt die Rueckgabe nicht in Rucksack und Lager, bleibt das Teil stehen.
        var cost = BuildCatalog.Find(_entries, piece.Id)?.Cost ?? new Dictionary<string, int>();
        var refund = BuildCatalog.Refund(cost, GameData.Tuning.F("build.deconstruct_refund"));
        var storage = Stockpile.Current;
        var pull = storage?.InPullRange(player.GlobalPosition) == true;
        if (!BuildCatalog.RefundFits(GameData.Db, refund, _inventory.Of(peer), _inventory.Capacity,
                storage?.Stock ?? new Dictionary<string, int>(), storage?.Slots ?? 0, pull))
        {
            _inventory.Tell(peer, "HUD_BUILD_NO_ROOM");
            return;
        }
        foreach (var (id, count) in refund)
        {
            var rest = count - _inventory.Give(peer, id, count);
            if (rest > 0) storage?.Give(id, rest);
        }
        ApplyRemove(uid);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyRemove, uid);
        GD.Print($"[Bau] Peer {peer} baut ab {piece.Id} bei {Fmt(piece.Pos)} ({Stockpile.Describe(refund)} zurueck)");
    }

    private static string Fmt(Vector3 p) => FormattableString.Invariant($"{p.X:0.##},{p.Y:0.##},{p.Z:0.##}");

    // ------------------------------------------------------------------ Stand verteilen (alle Peers)

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyPlace(int uid, string id, Vector3 pos, float yawDeg)
    {
        Add(new Placed(uid, id, pos, yawDeg));
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyMove(int uid, Vector3 pos, float yawDeg)
    {
        if (!_pieces.TryGetValue(uid, out var piece)) return;
        if (_movedUid == uid) EndPlacement(restore: false);
        Remove(uid);
        Add(piece with { Pos = pos, YawDeg = yawDeg });
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyRemove(int uid)
    {
        if (_movedUid == uid) EndPlacement(restore: false); // jemand hat das Moebel abgebaut, das ich gerade trage
        Remove(uid);
        Changed?.Invoke();
    }

    /// <summary>Vollstaendiger Stand (Nachzuegler, Spielstand): jeder Peer ersetzt seine Kopie.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyAll(Godot.Collections.Array data)
    {
        EndPlacement(restore: false);
        foreach (var uid in _pieces.Keys.ToList()) Remove(uid);
        for (var i = 0; i + 3 < data.Count; i += 4)
            Add(new Placed(data[i].AsInt32(), data[i + 1].AsString(), data[i + 2].AsVector3(), data[i + 3].AsSingle()));
        Changed?.Invoke();
    }

    private Godot.Collections.Array ToVariant()
    {
        var data = new Godot.Collections.Array();
        foreach (var p in _pieces.Values.OrderBy(p => p.Uid))
        {
            data.Add(p.Uid);
            data.Add(p.Id);
            data.Add(p.Pos);
            data.Add(p.YawDeg);
        }
        return data;
    }

    private void Add(Placed piece)
    {
        if (_pieces.ContainsKey(piece.Uid) || BuildCatalog.Find(_entries, piece.Id) is not { Kind: not BuildKind.Recipe } entry) return;
        var db = GameData.Db;
        var shape = entry.Kind == BuildKind.Furniture
            ? BuildShapes.Furniture(GameData.Tuning, db.FurnitureById[piece.Id])
            : BuildShapes.Part(GameData.Tuning, db.PartById[piece.Id]);
        var node = new BuiltPiece();
        node.Setup(this, piece, entry, shape);
        AddChild(node);
        _pieces[piece.Uid] = piece;
        _nodes[piece.Uid] = node;
    }

    private void Remove(int uid)
    {
        _pieces.Remove(uid);
        if (!_nodes.Remove(uid, out var node)) return;
        // Sofort aushaengen: ein Nachfolger am selben Ort (versetzt) soll den alten Koerper nicht mehr treffen.
        RemoveChild(node);
        node.QueueFree();
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.ApplyAll, ToVariant());
    }

    // ------------------------------------------------------------------ Spielstand

    /// <summary>Host: gesetzte Teile fuer den Spielstand.</summary>
    public List<Save.BuiltSave> Snapshot() => _pieces.Values.OrderBy(p => p.Uid)
        .Select(p => new Save.BuiltSave { Id = p.Id, Pos = new[] { p.Pos.X, p.Pos.Y, p.Pos.Z }, YawDeg = p.YawDeg }).ToList();

    /// <summary>Host: Stand aus einem Spielstand uebernehmen. Unbekannte Ids (Daten geaendert) fallen weg.</summary>
    public void Restore(IEnumerable<Save.BuiltSave> saved)
    {
        if (!NetSession.Instance.IsHost) return;
        var data = new Godot.Collections.Array();
        _nextUid = 1;
        foreach (var s in FromSave(_entries, saved))
        {
            data.Add(_nextUid++);
            data.Add(s.Id);
            data.Add(new Vector3(s.Pos[0], s.Pos[1], s.Pos[2]));
            data.Add(s.YawDeg);
        }
        ApplyAll(data);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyAll, data);
        GD.Print($"[Bau] Stand gesetzt: {Describe()} Teile");
    }

    /// <summary>Eintraege eines Spielstands, die es noch gibt und die eine gueltige Lage haben (reine Funktion, im Selbsttest geprueft).</summary>
    public static IEnumerable<Save.BuiltSave> FromSave(IReadOnlyList<BuildEntry> entries, IEnumerable<Save.BuiltSave>? saved) =>
        (saved ?? Enumerable.Empty<Save.BuiltSave>())
        .Where(s => s.Pos.Length == 3 && BuildCatalog.Find(entries, s.Id) is { Kind: not BuildKind.Recipe });

    /// <summary>Testausgabe: Anzahl gesetzter Teile.</summary>
    public string Describe() => BuildCatalog.Describe(_pieces.Count);
}
