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
/// <item><b>Bauplanphase</b> (<c>BuildService.Placement.cs</c>): Auswahl zeigt eine Vorschau vor dem Spieler (gruen/rot), Linksklick setzt.
/// Moebel stehen frei auf Boden und Plattformen, Bauteile rasten ins Raster (<see cref="BuildGrid"/>, Regeln <see cref="BuildRules"/>).</item>
/// <item><b>Abbauen</b>: Teil anschauen und die Taste <c>dismantle</c> halten, das Material kommt zurueck. Moebel hebt dieselbe Taste
/// auf (tragen, neu stellen oder getragen zerlegen); Moebel ohne Bedienung auch Interagieren halten.</item>
/// <item><b>Moebel mit Funktion</b> (<c>BuildService.Furniture.cs</c>): Lagerkiste, Bett, Ofen, Lampe. Interagieren benutzt sie.</item>
/// </list>
/// Host-autoritativ: Clients fragen an, der Host prueft Sperre, Reichweite, Regeln und Kosten (erst Rucksack, dann Lager, solange
/// der Spieler auf dem Stationsgelaende steht, <see cref="Stockpile.OnStation"/>) und schickt das Ergebnis an alle und an Nachzuegler. Im Spielstand als Liste <c>built</c>.
/// Der Dienst haengt sich selbst unter <see cref="CraftService"/> ein (Knoten <c>Craft/Build</c>), <c>Game.tscn</c> bleibt unveraendert.
/// <para><b>Turm = Kern + Startteile:</b> Die Huelle des Turms (Boeden, Waende, Fenster, Gelaender, Treppenlaeufe aus
/// <c>data/tower_parts.json → ruin</c>) setzt der Host bei neuem Spiel als gewoehnliche Teile (<see cref="StartPieces"/>): gleiche
/// Verwaltung, gleicher Spielstand, gleicher Weg zu Nachzueglern. Sie tragen ihren Knotennamen als <see cref="Placed.Tag"/> und einen
/// Zustand (<see cref="PartState"/>). Kaputtes repariert man mit Interagieren (<see cref="RequestRepair"/>), alles laesst sich abbauen
/// und woanders neu setzen. Neue Teile docken an Teile mit Versatz an (<see cref="BuildRules.Dock"/>). Beim Abbauen prueft eine
/// einfache Statik, dass nichts die Auflage verliert (<see cref="BuildRules.SupportProblem"/>).</para>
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
    /// <summary>Host: Ein Teil wurde neu gesetzt (Moebel- oder Bauteil-Id). Fuer Auftraege.</summary>
    public event Action<string>? Built;

    private readonly Dictionary<int, Placed> _pieces = new();
    private readonly Dictionary<int, BuiltPiece> _nodes = new();
    private IReadOnlyList<BuildEntry> _entries = Array.Empty<BuildEntry>();
    private InventoryService _inventory = null!;
    private Node _players = null!;
    private EconomyService? _economy;
    private int _nextUid = 1; // nur Host
    private Transform3D _tower = Transform3D.Identity;

    /// <summary>
    /// Host: Spieler, dessen Anfrage gerade angewendet wird (0 = Laden, Startzustand, Test). <see cref="TowerRepair"/> liest das,
    /// wenn eine Reparaturstelle durch eine Aenderung an den Teilen erledigt wird.
    /// </summary>
    public long LastActor { get; private set; }

    public IReadOnlyList<BuildEntry> Entries => _entries;
    public IReadOnlyCollection<Placed> Pieces => _pieces.Values;
    public int Count => _pieces.Count;
    public BuildGrid Grid { get; private set; }

    public override void _EnterTree() => Current = this;

    /// <summary>Die Startteile des Turms sind gesetzt (Ende von <c>_Ready</c>): ab dann darf <see cref="TowerRepair"/> andocken.</summary>
    public bool StartSet { get; private set; }

    public override void _Ready()
    {
        var t = GameData.Tuning;
        _entries = BuildCatalog.Entries(GameData.Db, t);
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        _economy = GetNodeOrNull<EconomyService>(EconomyPath);
        // Raster: Zellmitten ab Turmmitte, Hoehenstufen ab Turmfuss (ohne Turm: Weltursprung).
        _tower = GetNodeOrNull<Node3D>(TowerPath)?.GlobalTransform ?? Transform3D.Identity;
        Grid = BuildGrid.From(t, _tower.Origin);
        _terrain = World.TerrainSampler.Find(GetNode(WorldPath));
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        _inventory.Changed += OnOutsideChanged;
        if (_economy is not null) _economy.Changed += OnOutsideChanged;
        // Lager und Turm stehen in der Szene vor diesem Knoten nicht sicher bereit: erst nach dem Start anhaengen.
        Callable.From(Subscribe).CallDeferred();
        UI.Hud.RegisterTab(new UI.BuildTab());
        UI.Hud.RegisterTab(new UI.MapTab());
        // Neues Spiel: die Huelle des Turms als Startteile. Ein Spielstand ersetzt sie spaeter (Restore).
        if (NetSession.Instance.IsHost) Restore(null, towerParts: false);
        StartSet = true;
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("wall-demo")) Callable.From(WallDemo).CallDeferred();
        AddChild(new CozyService { Name = "Cozy" });
        StartDemo();
        TowerRepair.Current?.Hook();
    }

    private void Subscribe()
    {
        if (Stockpile.Current is { } storage) storage.Changed += OnOutsideChanged;
        if (TowerRepair.Current is { } repair) repair.Changed += OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.OwnedChanged += OnOutsideChanged;
        BuildCatalog.UnlocksChanged += OnOutsideChanged; // offenes Baumenue zeichnet beim Freischalten sofort neu
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        _inventory.Changed -= OnOutsideChanged;
        if (_economy is not null) _economy.Changed -= OnOutsideChanged;
        if (Stockpile.Current is { } storage) storage.Changed -= OnOutsideChanged;
        if (TowerRepair.Current is { } repair) repair.Changed -= OnOutsideChanged;
        if (ToolService.Current is { } tools) tools.OwnedChanged -= OnOutsideChanged;
        BuildCatalog.UnlocksChanged -= OnOutsideChanged;
        if (Current == this) Current = null;
    }

    private void OnOutsideChanged() => Changed?.Invoke();

    private PlayerController? PlayerOf(long peer) => _players.GetNodeOrNull<PlayerController>(peer.ToString());
    public PlayerController? LocalPlayer => PlayerOf(Multiplayer.GetUniqueId());

    /// <summary>Taste einer Aktion fuer Hinweise («E», «X»).</summary>
    public static string KeyName(string action) => InputSetup.KeyName(action);

    // ------------------------------------------------------------------ Katalog (lokaler Spieler)

    /// <summary>Eine Kachel des Baumenues, wie sie der lokale Spieler jetzt sieht.</summary>
    public readonly record struct Row(BuildEntry Entry, BuildState State, BuildLock Lock, IReadOnlyDictionary<string, int> Missing);

    /// <summary>
    /// Rang und Turmstufe fuer die Sperren. Es zaehlt die hoechste je erreichte Stufe (<see cref="TowerRepair.BestStage"/>): Sinkt die
    /// Stufe durch Abbauen, bleibt offen, was sie geoeffnet hat. Katalogposten und Fundstuecke fuehrt der <see cref="UnlockService"/>.
    /// </summary>
    public UnlockContext Context() => new(_economy?.Rank.Rank ?? 0, TowerRepair.Current?.BestStage ?? 0, _ => false, _ => false);

    /// <summary>Was der lokale Spieler ausgeben kann: Rucksack plus Lager, wenn er auf dem Stationsgelaende steht.</summary>
    public int LocalHave(string id)
    {
        var have = _inventory.Local.Count(id);
        if (Stockpile.Current is { } storage && LocalPlayer is { } me && Stockpile.OnStation(me.GlobalPosition)) have += storage.Stock.GetValueOrDefault(id);
        return have;
    }

    public IReadOnlyList<string> Categories() => BuildCatalog.Categories(GameData.Db, _entries);

    /// <summary>Kacheln einer Kategorie mit Zustand: frei, Material fehlt (welches), gesperrt (Grund).</summary>
    public IReadOnlyList<Row> Rows(string category)
    {
        var ctx = Context();
        return _entries.Where(e => e.Category == category).Select(e =>
        {
            var block = BuildCatalog.LockOf(GameData.Db, e, ctx);
            var missing = BuildCatalog.Missing(e.Cost, LocalHave);
            return new Row(e, block.Locked ? BuildState.Locked : missing.Count > 0 ? BuildState.Missing : BuildState.Ok, block, missing);
        }).ToList();
    }

    /// <summary>Uebersetzter Grund einer Sperre («ab Rang Ranger», «ab Turmstufe 2»); leer = frei.</summary>
    public string LockText(BuildLock block) =>
        block.Locked ? string.Format(Tr(block.Key), block.ArgIsKey ? Tr(block.Arg) : block.Arg) : "";

    /// <summary>«2 Holz, 1 Altmetall».</summary>
    public string MaterialList(IReadOnlyDictionary<string, int> items) =>
        string.Join(", ", items.Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}"));

    // ------------------------------------------------------------------ Regeln mit der Welt (jeder Peer)

    /// <summary>Taststrahl senkrecht nach unten auf dem World-Layer; Hoehe des Treffers oder null.</summary>
    private float? ProbeDown(Vector3 from, float length, int ignoreUid = 0)
    {
        // Genau auf einer Kante des Gelaendenetzes (ganze Rasterpunkte) kann ein senkrechter Strahl hindurchfallen: dann knapp daneben.
        const float aside = 0.003f;
        return Probe(from) ?? Probe(from + new Vector3(aside, 0f, aside * 2f));

        float? Probe(Vector3 at)
        {
            var query = PhysicsRayQueryParameters3D.Create(at, at + Vector3.Down * length, WorldLayer);
            if (ignoreUid != 0 && _nodes.TryGetValue(ignoreUid, out var skip)) query.Exclude = new Godot.Collections.Array<Rid> { skip.GetRid() };
            var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
            return hit.Count == 0 ? null : hit["position"].AsVector3().Y;
        }
    }

    /// <summary>
    /// Lage und Drehung, wie der Host sie annimmt: Bauteile auf dem Raster (die Hoehe vom Kernfeld, <see cref="BuildRules.CoreHeight"/>,
    /// sonst vom naechsten gesetzten Teil derselben Hoehenstufe, <see cref="BuildRules.Dock"/>), Moebel auf ihrem Dreh-Raster.
    /// </summary>
    public (Vector3 Pos, float YawDeg) Normalize(BuildEntry entry, Vector3 pos, float yawDeg)
    {
        var t = GameData.Tuning;
        if (entry.OnWall) return (pos, Mathf.PosMod(Mathf.Round(yawDeg), 360f)); // Wandmoebel folgen der Wand, nicht dem Winkelraster
        if (entry.Kind != BuildKind.Part) return (pos, BuildCatalog.SnapYaw(yawDeg, t.F("build.furniture_rot_snap_deg")));
        if (NormalizeExtra(GameData.Db.PartById[entry.Id], pos, yawDeg) is { } extra) return extra;
        var snapped = Grid.Snap(pos);
        // Treppen docken nicht am Kernfeld an (sie enden dort, beginnen aber eine Ebene tiefer), wohl aber an Nachbarteilen.
        var docked = entry.Slot != BuildCatalog.SlotStair && BuildRules.CoreHeight(t, Grid, snapped) is { } core
            ? snapped with { Y = core }
            : BuildRules.Dock(GameData.Db, Grid, snapped, _pieces.Values, t.I("build.place.dock_cells"));
        var yaw = BuildCatalog.SnapYaw(yawDeg, t.F("build.place.part_rot_snap_deg"));
        if (entry.Slot == BuildCatalog.SlotWall) yaw = BuildRules.FaceOut(GameData.Db, Grid, docked, yaw, _pieces.Values);
        else if (entry.Slot == BuildCatalog.SlotInsert && BuildRules.FrameFor(GameData.Db, Grid, GameData.Db.PartById[entry.Id], docked, _pieces.Values) is { } frame) yaw = frame.YawDeg;
        return (docked, yaw);
    }

    /// <summary>Taststrahl nach unten, der gesetzte Teile uebergeht: trifft nur Kern, Gelaende und andere feste Welt.</summary>
    private float? ProbeWorld(Vector3 from, float length, Godot.Collections.Array<Rid> pieces)
    {
        var query = PhysicsRayQueryParameters3D.Create(from, from + Vector3.Down * length, WorldLayer);
        query.Exclude = pieces;
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        return hit.Count == 0 ? null : hit["position"].AsVector3().Y;
    }

    /// <summary>
    /// Statik: Liegt dieses Bauteil direkt auf Kern oder Gelaende? Boden: tragende Kernzelle (<see cref="BuildRules.CoreBears"/>),
    /// etwas Festes knapp darunter oder fremde Geometrie daneben (Podest). Wand, Gelaender, Treppe: etwas Festes unter der Kante.
    /// </summary>
    private bool Anchored(Placed piece, Godot.Collections.Array<Rid> pieces)
    {
        var t = GameData.Tuning;
        if (!GameData.Db.PartById.TryGetValue(piece.Id, out var part) || part.Slot == BuildCatalog.SlotInsert) return false;
        if (AnchoredExtra(piece, part, pieces) is { } extra) return extra;
        var up = Vector3.Up * t.F("build.place.probe_up_m");
        var (ground, support, cell) = (t.F("build.place.ground_tolerance_m"), t.F("build.place.support_tolerance_m"), t.F("build.grid_cell_m"));
        if (BuildCatalog.FloorLike(part.Slot))
        {
            if (BuildRules.CoreBears(t, Grid, piece.Pos) || ProbeWorld(piece.Pos + up, up.Y + ground, pieces) is not null) return true;
            foreach (var side in new[] { Vector3.Forward, Vector3.Left, Vector3.Back, Vector3.Right })
                if (ProbeWorld(piece.Pos + side * cell + up, up.Y + support, pieces) is not null) return true;
            return false;
        }
        if (part.Slot != BuildCatalog.SlotStair && BuildRules.CoreBears(t, Grid, piece.Pos)) return true;
        var quarter = new Basis(Vector3.Up, Mathf.DegToRad(piece.YawDeg)).X * (cell / 4f);
        foreach (var p in new[] { piece.Pos, piece.Pos - quarter, piece.Pos + quarter })
            if (ProbeWorld(p + up, up.Y + ground, pieces) is not null) return true;
        return false;
    }

    /// <summary>Was die Reparatur dieses Teils kostet: die Kosten seiner Reparaturstelle, sonst Bauteilkosten mal <c>tower.ruin_start.repair_cost_share</c>.</summary>
    public IReadOnlyDictionary<string, int> RepairCost(Placed piece)
    {
        if (TowerRepair.Current?.SpotOfTag(piece.Tag) is { } spot) return spot.Cost;
        var cost = BuildCatalog.Find(_entries, piece.Id)?.Cost ?? new Dictionary<string, int>();
        return TowerRules.Cost(cost, TowerRules.ModeRepair, TowerRules.RepairShare(GameData.Db));
    }

    /// <summary>Das Startteil mit diesem Knotennamen (null = abgebaut oder nie gesetzt).</summary>
    public Placed? ByTag(string tag) => tag.Length == 0 ? null : _pieces.Values.FirstOrDefault(p => p.Tag == tag);

    /// <summary>Liegt an dieser Stelle (Rasterschluessel) ein Boden?</summary>
    public bool FloorAt(Vector3 pos)
    {
        var key = Grid.Key(pos);
        return _pieces.Values.Any(p => GameData.Db.PartById.TryGetValue(p.Id, out var part) && BuildCatalog.FloorLike(part.Slot) && Grid.Key(p.Pos) == key);
    }

    /// <summary>Lage eines Eintrags aus <c>tower_parts.json</c> in der Welt.</summary>
    public Vector3 TowerToWorld(TowerPartDef def) => _tower * new Vector3(def.Pos[0], def.Pos[1], def.Pos[2]);
    /// <summary>Lage und Drehung des Turms (Ursprung des Rasters und der Startteile).</summary>
    public Transform3D TowerTransform => _tower;

    /// <summary>
    /// Darf dieser Eintrag hier stehen? Textschluessel des Hindernisses, leer = geht. <paramref name="ignoreUid"/> = das Moebel,
    /// das gerade versetzt wird (zaehlt nicht als Hindernis).
    /// </summary>
    public string Problem(BuildEntry entry, Vector3 pos, float yawDeg, int ignoreUid = 0)
    {
        var why = ProblemHere(entry, pos, yawDeg, ignoreUid);
        bool Rock(float share) => TreesInWay(entry, pos, yawDeg, share).Any(tree => World.TreeFelling.MaterialOf(GameData.Tuning, tree.Kind) == "stone");
        // Ein Fels ist selbst fest: ohne eigene Meldung hiesse es nur «hier steht schon etwas»
        if (why is BuildRules.BadOccupied or BuildRules.BadBlocked) return Rock(1f) ? BuildRules.BadRock : why;
        if (why.Length > 0) return why;
        var share = GameData.Tuning.F("felling.rock_share");
        return Rock(share) ? BuildRules.BadRock : TreesInWay(entry, pos, yawDeg, share).Any() ? BuildRules.BadTree : "";
    }

    private string ProblemHere(BuildEntry entry, Vector3 pos, float yawDeg, int ignoreUid)
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        if (entry.Kind == BuildKind.Part)
            return ProblemExtra(db.PartById[entry.Id], pos, yawDeg) ??
                   BuildRules.PartProblem(db, t, Grid, db.PartById[entry.Id], pos, yawDeg, _pieces.Values, (from, length) => ProbeDown(from, length));
        if (entry.Kind != BuildKind.Furniture) return BuildCatalog.LockLater;

        if (db.FurnitureById[entry.Id] is { WallMounted: true } hung) return WallProblem(hung, pos, yawDeg, ignoreUid);

        // Moebel: braucht festen Grund direkt darunter und einen freien Raum in seiner Groesse.
        var up = t.F("build.place.probe_up_m");
        var tolerance = t.F("build.place.support_tolerance_m");
        if (ProbeDown(pos + Vector3.Up * up, up + tolerance, ignoreUid) is null) return "BUILD_BAD_GROUND";
        var def = db.FurnitureById[entry.Id];
        // Auf einem Moebel nur, wo die Platte frei ist: Herd, Kuechenzeile oder Regal sind oben schon belegt
        var here = new Placed(0, entry.Id, pos, yawDeg);
        if (_pieces.Values.Any(p => p.Uid != ignoreUid && db.FurnitureById.TryGetValue(p.Id, out var below) && !below.TopFree && FurnitureRules.RestsOn(t, below, p, here))) return "BUILD_BAD_BLOCKED";
        // Auch die vier Ecken der Grundflaeche (um die Toleranz eingerueckt) muessen aufliegen, hoechstens furniture_overhang_m
        // tiefer: sonst stuende ein Bett auf der Gelaenderkante oder ein Schrank halb in der Luft. Was in den Platz gehoert, hat
        // Beine bis unter den Grund und darf unebener stehen (ground_slack_m), nach oben wie nach unten.
        var slack = def.GroundSlackM ?? 0f;
        var drop = Mathf.Max(slack, t.F("build.place.furniture_overhang_m"));
        var rise = Mathf.Max(slack + tolerance, up);
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg));
        var (hx, hz) = (Mathf.Max(def.Footprint[0] / 2f - tolerance, 0f), Mathf.Max(def.Footprint[1] / 2f - tolerance, 0f));
        foreach (var corner in new[] { new Vector3(hx, 0, hz), new Vector3(-hx, 0, hz), new Vector3(hx, 0, -hz), new Vector3(-hx, 0, -hz) })
            if (ProbeDown(pos + turn * corner + Vector3.Up * rise, rise + drop, ignoreUid) is null) return "BUILD_OVERHANG";
        // Jeden festen Quader pruefen, knapp ueber dem Grund und etwas schmaler, damit Boden und Nachbarn auf Stoss nicht als Hindernis zaehlen.
        var exclude = ignoreUid != 0 && _nodes.TryGetValue(ignoreUid, out var skip) ? new Godot.Collections.Array<Rid> { skip.GetRid() } : new Godot.Collections.Array<Rid>();
        foreach (var box in BuildShapes.Furniture(t, def).Solid)
        {
            var bottom = Mathf.Max(box.Center.Y - box.Size.Y / 2f, slack) + tolerance;
            var top = box.Center.Y + box.Size.Y / 2f - tolerance;
            if (top - bottom < tolerance)
            {
                bottom = Mathf.Max(top - tolerance, Mathf.Max(slack, tolerance)); // niedriges Stueck: nicht am erlaubten Buckel haengen bleiben
                top = bottom + tolerance;
            }
            var size = new Vector3(Mathf.Max(box.Size.X - tolerance, 0.01f), top - bottom, Mathf.Max(box.Size.Z - tolerance, 0.01f));
            var query = new PhysicsShapeQueryParameters3D
            {
                Shape = new BoxShape3D { Size = size }, CollisionMask = WorldLayer, Exclude = exclude,
                Transform = new Transform3D(turn, pos + turn * new Vector3(box.Center.X, (bottom + top) / 2f, box.Center.Z)),
            };
            if (GetWorld3D().DirectSpaceState.IntersectShape(query, 1).Count > 0) return "BUILD_BAD_BLOCKED";
        }
        return "";
    }

    // ------------------------------------------------------------------ Anfragen

    /// <summary>Lokaler Spieler will ein Teil setzen.</summary>
    public void RequestPlace(string id, Vector3 pos, float yawDeg, int paint = 0)
    {
        Expect(id, pos, paint);
        if (NetSession.Instance.IsHost) Place(Multiplayer.GetUniqueId(), id, pos, yawDeg, paint);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.PlaceRequest, id, pos, yawDeg, paint);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void PlaceRequest(string id, Vector3 pos, float yawDeg, int paint)
    {
        if (NetSession.Instance.IsHost) Place(Multiplayer.GetRemoteSenderId(), id, pos, yawDeg, paint);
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

    /// <summary>Lokaler Spieler will ein kaputtes Teil reparieren.</summary>
    public void RequestRepair(int uid)
    {
        if (NetSession.Instance.IsHost) Repair(Multiplayer.GetUniqueId(), uid);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.RepairRequest, uid);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void RepairRequest(int uid)
    {
        if (NetSession.Instance.IsHost) Repair(Multiplayer.GetRemoteSenderId(), uid);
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

    private void Place(long peer, string id, Vector3 pos, float yawDeg, int paint)
    {
        if (BuildCatalog.Find(_entries, id) is not { } entry || PlayerOf(peer) is not { } player) return;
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
            GD.Print($"[Bau] Peer {peer} kann {id} nicht setzen bei {Fmt(pos)}: {problem}");
            _inventory.Tell(peer, problem);
            return;
        }
        if (Stockpile.Current is not { } storage || !storage.TakeCombined(peer, entry.Cost, player.GlobalPosition))
        {
            _inventory.TellMissing(peer, Stockpile.Current?.Missing(peer, entry.Cost, player.GlobalPosition));
            return;
        }
        var piece = new Placed(_nextUid++, id, pos, yawDeg, Flag: StartFlag(entry));
        // Erst die Zeile, dann der Stand: Eine Reparaturstelle, die damit erledigt ist, meldet sich danach.
        GD.Print($"[Bau] Peer {peer} setzt {id} bei {Fmt(pos)} ({Stockpile.Describe(entry.Cost)})");
        Publish(peer, piece);
        PaintFresh(peer, player, piece.Uid, paint);
        Built?.Invoke(id);
    }

    /// <summary>Host: ein neues Teil an alle verteilen. <paramref name="actor"/> = der Spieler dahinter (0 = keiner).</summary>
    private void Publish(long actor, Placed piece)
    {
        LastActor = actor;
        try
        {
            ApplyPlace(piece.Uid, piece.Id, piece.Pos, piece.YawDeg, piece.State, piece.Tag, piece.Flag, piece.Paint);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyPlace, piece.Uid, piece.Id, piece.Pos, piece.YawDeg, piece.State, piece.Tag, piece.Flag, piece.Paint);
        }
        finally { LastActor = 0; }
    }

    /// <summary>Host: Zustand eines Teils setzen und verteilen.</summary>
    private void PublishState(long actor, int uid, string state)
    {
        LastActor = actor;
        try
        {
            ApplyState(uid, state);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyState, uid, state);
        }
        finally { LastActor = 0; }
    }

    /// <summary>
    /// Host: kaputtes Teil reparieren. Gehoert das Teil zu einer Reparaturstelle des Turms (Treppenlauf, Kabinenwand), laeuft die
    /// Anfrage ueber <see cref="TowerRepair"/> (deren Kosten und Reihenfolge); sonst kostet es den Reparatur-Anteil der Bauteilkosten.
    /// </summary>
    private void Repair(long peer, int uid)
    {
        if (!_pieces.TryGetValue(uid, out var piece) || !PartState.Repairable(piece.State) || PlayerOf(peer) is not { } player) return;
        if (TowerRepair.Current is { } tower && tower.SpotOfTag(piece.Tag) is { } spot)
        {
            tower.RepairFor(peer, spot.Index);
            return;
        }
        if (!InReach(peer, player, _nodes.TryGetValue(uid, out var node) ? node.AimPoint : piece.Pos)) return;
        var cost = RepairCost(piece);
        if (Stockpile.Current is not { } storage || !storage.TakeCombined(peer, cost, player.GlobalPosition))
        {
            _inventory.TellMissing(peer, Stockpile.Current?.Missing(peer, cost, player.GlobalPosition));
            return;
        }
        GD.Print($"[Bau] Peer {peer} repariert {piece.Id} bei {Fmt(piece.Pos)} ({Stockpile.Describe(cost)})");
        PublishState(peer, uid, PartState.Ok);
        _inventory.Tell(peer, "HUD_REPAIR_DONE");
    }

    /// <summary>
    /// Host, fuer <see cref="TowerRepair"/>: Startteil auf «heil» setzen (Reparaturstelle erledigt, <c>--repaired</c>, alter Spielstand).
    /// Falsch = das Teil steht nicht mehr oder ist schon heil.
    /// </summary>
    public bool RepairStartPart(string tag, long actor)
    {
        if (!NetSession.Instance.IsHost || ByTag(tag) is not { } piece || piece.State == PartState.Ok) return false;
        PublishState(actor, piece.Uid, PartState.Ok);
        return true;
    }

    /// <summary>
    /// Host, fuer <see cref="TowerRepair"/>: fehlendes Startteil (Luecke im Kabinenboden) an seiner Stelle aus <c>tower_parts.json</c>
    /// setzen. Falsch = unbekannt, oder dort liegt schon ein Boden.
    /// </summary>
    public bool PlaceStartPart(string tag, long actor)
    {
        if (!NetSession.Instance.IsHost || ByTag(tag) is not null) return false;
        if (GameData.Db.TowerParts.Ruin.FirstOrDefault(d => d.Node == tag) is not { } def) return false;
        if (BuildCatalog.Find(_entries, def.Part) is not { Kind: BuildKind.Part } entry) return false;
        var pos = TowerToWorld(def);
        if (BuildCatalog.FloorLike(entry.Slot) && FloorAt(pos)) return false;
        Publish(actor, new Placed(_nextUid++, def.Part, pos, Mathf.PosMod(def.YawDeg + TowerYawDeg(_tower), 360f), PartState.Ok, tag));
        return true;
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
        // Was darauf steht, kommt mit: erst die Lage aller merken, dann versetzen
        var riders = Riders(uid).Select(r => _pieces[r]).ToList();
        PublishMove(uid, pos, yawDeg);
        foreach (var rider in riders)
        {
            var (at, yaw) = FurnitureRules.Ride(piece, pos, yawDeg, rider);
            PublishMove(rider.Uid, at, yaw);
        }
        GD.Print($"[Bau] Peer {peer} versetzt {piece.Id} nach {Fmt(pos)}{(riders.Count > 0 ? $" mit {string.Join(", ", riders.Select(r => r.Id))}" : "")}");
    }

    private void PublishMove(int uid, Vector3 pos, float yawDeg)
    {
        ApplyMove(uid, pos, yawDeg);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyMove, uid, pos, yawDeg);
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
        // Statik: nichts darf danach ohne Auflage sein (Boden unter Wand oder Gelaender, Wand unter einer Decke ...).
        var bodies = new Godot.Collections.Array<Rid>(_nodes.Values.Select(n => n.GetRid()));
        if (BuildRules.SupportProblem(GameData.Db, GameData.Tuning, Grid, piece, _pieces.Values, p => Anchored(p, bodies)) is { Length: > 0 } carries)
        {
            _inventory.Tell(peer, carries);
            return;
        }
        if (BearsFurniture(uid) || Riders(uid).Count > 0)
        {
            _inventory.Tell(peer, "BUILD_BAD_FURNISHED");
            return;
        }
        // Lagermoebel: Seine Plaetze gehen dem gemeinsamen Lager verloren. Nur abbauen, wenn der Bestand danach noch Platz hat.
        var storage = Stockpile.Current;
        var lostSlots = FurnitureRules.StorageSlots(GameData.Db, piece.Id);
        var only = FurnitureRules.StorageOnly(GameData.Db, _pieces.Values.Where(p => p.Uid != uid).Select(p => p.Id));
        var losesStorage = lostSlots > 0 || FurnitureRules.StorageOnly(GameData.Db, new[] { piece.Id }).Count > 0;
        if (losesStorage && storage is not null && !Stockpile.FitsWithout(GameData.Db, storage.Stock, storage.Slots, lostSlots, only))
        {
            _inventory.Tell(peer, "HUD_BUILD_STORAGE_NEEDED");
            GD.Print($"[Bau] Peer {peer} baut {piece.Id} nicht ab: Lager braucht die Plaetze ({storage.UsedSlots}/{storage.Slots} belegt, {lostSlots} fielen weg)");
            return;
        }
        // Nichts faellt weg: passt die Rueckgabe nicht in Rucksack und Lager, bleibt das Teil stehen.
        // Ein kaputtes Teil gibt nur zurueck, was die Reparatur nicht gekostet haette.
        var cost = BuildCatalog.Find(_entries, piece.Id)?.Cost ?? new Dictionary<string, int>();
        var refund = BuildCatalog.Refund(cost, GameData.Tuning.F("build.deconstruct_refund"), piece.State,
            GameData.Db.PartById.ContainsKey(piece.Id) ? TowerRules.RepairShare(GameData.Db) : 0f);
        var pull = Stockpile.OnStation(player.GlobalPosition);
        if (!BuildCatalog.RefundFits(GameData.Db, refund, _inventory.Of(peer), _inventory.Capacity,
                storage?.Stock ?? new Dictionary<string, int>(), (storage?.Slots ?? 0) - lostSlots, pull, only))
        {
            _inventory.Tell(peer, "HUD_BUILD_NO_ROOM");
            return;
        }
        foreach (var (id, count) in refund)
        {
            var rest = count - _inventory.Give(peer, id, count);
            if (rest > 0) storage?.Give(id, rest);
        }
        GD.Print($"[Bau] Peer {peer} baut ab {piece.Id}{(piece.Tag.Length > 0 ? $" ({piece.Tag})" : "")} bei {Fmt(piece.Pos)} ({Stockpile.Describe(refund)} zurueck)");
        LastActor = peer;
        try
        {
            ApplyRemove(uid);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyRemove, uid);
        }
        finally { LastActor = 0; }
    }

    private static string Fmt(Vector3 p) => FormattableString.Invariant($"{p.X:0.##},{p.Y:0.##},{p.Z:0.##}");

    // ------------------------------------------------------------------ Stand verteilen (alle Peers)

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyPlace(int uid, string id, Vector3 pos, float yawDeg, string state, string tag, int flag, int paint)
    {
        Add(new Placed(uid, id, pos, yawDeg, PartState.Placeable(state) ? state : PartState.Ok, tag, flag, paint));
        Arrived(uid, id, pos);
        Act(BuildAct.Placed, id, uid, pos);
        Changed?.Invoke();
    }

    /// <summary>Zustand eines Teils (repariert): Der Knoten wird neu gebaut, damit Modell und Kollision passen.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyState(int uid, string state)
    {
        if (!_pieces.TryGetValue(uid, out var piece) || piece.State == state || !PartState.Placeable(state)) return;
        Remove(uid);
        Add(piece with { State = state });
        Act(BuildAct.Placed, piece.Id, uid, piece.Pos);
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyMove(int uid, Vector3 pos, float yawDeg)
    {
        if (!_pieces.TryGetValue(uid, out var piece)) return;
        if (_movedUid == uid) EndPlacement(restore: false);
        Remove(uid);
        Add(piece with { Pos = pos, YawDeg = yawDeg });
        Act(BuildAct.Placed, piece.Id, uid, pos);
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyRemove(int uid)
    {
        if (_movedUid == uid) EndPlacement(restore: false); // jemand hat das Moebel abgebaut, das ich gerade trage
        var gone = _pieces.GetValueOrDefault(uid);
        Remove(uid);
        if (gone is not null) Act(BuildAct.Removed, gone.Id, uid, gone.Pos);
        Changed?.Invoke();
    }

    /// <summary>Vollstaendiger Stand (Nachzuegler, Spielstand): jeder Peer ersetzt seine Kopie.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyAll(Godot.Collections.Array data)
    {
        EndPlacement(restore: false);
        ClearPaintPreview();
        foreach (var uid in _pieces.Keys.ToList()) Remove(uid);
        for (var i = 0; i + Stride - 1 < data.Count; i += Stride)
            Add(new Placed(data[i].AsInt32(), data[i + 1].AsString(), data[i + 2].AsVector3(), data[i + 3].AsSingle(),
                data[i + 4].AsString() is var state && PartState.Placeable(state) ? state : PartState.Ok, data[i + 5].AsString(), data[i + 6].AsInt32(), data[i + 7].AsInt32()));
        CozyService.Current?.Baseline();
        Changed?.Invoke();
    }

    /// <summary>Felder je Teil in der Liste von <see cref="ApplyAll"/>: Kennung, Id, Lage, Drehung, Zustand, Knotenname, eigener Stand, Anstrich.</summary>
    private const int Stride = 8;

    private Godot.Collections.Array ToVariant() => ToVariant(_pieces.Values.OrderBy(p => p.Uid));

    private static Godot.Collections.Array ToVariant(IEnumerable<Placed> pieces)
    {
        var data = new Godot.Collections.Array();
        foreach (var p in pieces)
        {
            data.Add(p.Uid);
            data.Add(p.Id);
            data.Add(p.Pos);
            data.Add(p.YawDeg);
            data.Add(p.State);
            data.Add(p.Tag);
            data.Add(p.Flag);
            data.Add(p.Paint);
        }
        return data;
    }

    private void Add(Placed piece)
    {
        _upgradeChecked = null;
        if (_pieces.ContainsKey(piece.Uid) || BuildCatalog.Find(_entries, piece.Id) is not { } entry) return;
        var db = GameData.Db;
        var shape = entry.Kind == BuildKind.Furniture
            ? BuildShapes.Furniture(GameData.Tuning, db.FurnitureById[piece.Id])
            : BuildShapes.Part(GameData.Tuning, db.PartById[piece.Id]);
        var node = new BuiltPiece();
        node.Setup(this, piece, entry, shape);
        AddChild(node);
        _pieces[piece.Uid] = piece;
        _nodes[piece.Uid] = node;
        if (entry.Kind == BuildKind.Part && db.PartById[piece.Id].Shape == "ladder") _ladders.Add(piece.Uid);
        Cover(piece, 1);
        QueueCorners();
    }

    private void Remove(int uid)
    {
        _upgradeChecked = null;
        if (_pieces.TryGetValue(uid, out var gone)) Cover(gone, -1);
        _pieces.Remove(uid);
        _ladders.Remove(uid);
        QueueCorners();
        if (!_nodes.Remove(uid, out var node)) return;
        // Sofort aushaengen: ein Nachfolger am selben Ort (versetzt) soll den alten Koerper nicht mehr treffen.
        RemoveChild(node);
        node.QueueFree();
    }

    // ------------------------------------------------------------------ Eckleisten (WallCorners)

    private Node3D? _corners;
    private bool _cornersQueued;

    private void QueueCorners()
    {
        if (_cornersQueued) return;
        _cornersQueued = true;
        Callable.From(RebuildCorners).CallDeferred();
    }

    /// <summary>Waende mit Oeffnung in der Verkleidung ihrer Nachbarn, Fenster in der Blockwand weiter aussen.</summary>
    private void RebuildCladding(Tuning t)
    {
        var chosen = WallCladding.Choose(GameData.Db, Grid, _pieces.Values);
        var shifts = new Dictionary<(int, int, int), Vector3>();
        foreach (var (uid, node) in _nodes)
        {
            if (!GameData.Db.PartById.TryGetValue(node.Data.Id, out var part) || part.Slot != BuildCatalog.SlotWall || part.Opening is null) continue;
            var cladding = chosen.GetValueOrDefault(uid, "");
            node.SetCladding(cladding);
            if (node.Data.State == PartState.Ok && part.Opening != "door" && cladding.Length > 0)
                shifts[Grid.Key(node.Data.Pos)] = new Basis(Vector3.Up, Mathf.DegToRad(node.Data.YawDeg)).Z * t.F($"build.cladding.insert_out_m.{cladding}");
        }
        foreach (var node in _nodes.Values)
            if (GameData.Db.PartById.TryGetValue(node.Data.Id, out var part) && part.Slot == BuildCatalog.SlotInsert && part.Fits != "door")
                node.ShiftVisual(shifts.GetValueOrDefault(Grid.Key(node.Data.Pos)));
        var count = chosen.Count(c => c.Value != "planks");
        if (CmdArgs.Has("list-corners")) GD.Print($"[Bau] Verkleidung: {count} Waende mit Oeffnung passen sich an");
    }

    /// <summary>Eckleisten neu setzen (nach jeder Aenderung, gesammelt einmal je Bild). Rein lokal, jeder Peer rechnet selbst.</summary>
    private void RebuildCorners()
    {
        _cornersQueued = false;
        if (!IsInsideTree()) return;
        RebuildFootings();
        RebuildCladding(GameData.Tuning);
        RebuildRoofs(GameData.Tuning);
        QueueHearths();
        RebuildPosts();
    }

    private bool _postsQueued;

    /// <summary>Nur die Leisten neu (ein Anstrich hat gewechselt).</summary>
    private void QueuePosts()
    {
        if (_postsQueued) return;
        _postsQueued = true;
        Callable.From(RebuildPosts).CallDeferred();
    }

    private void RebuildPosts()
    {
        _postsQueued = false;
        if (!IsInsideTree()) return;
        var t = GameData.Tuning;
        if (GetTree().GetFirstNodeInGroup(World.TowerCollision.Group) is World.TowerCollision core)
            core.StairWell = !TowerRules.HatchCovered(GameData.Db, t, _tower, _pieces.Values);
        ShareGables(t);
        if (_corners is null) AddChild(_corners = new Node3D { Name = "WallCorners" });
        foreach (var child in _corners.GetChildren()) child.QueueFree();
        var walls = new List<(Vector3 Pos, float Height, int Uid)>();
        foreach (var piece in _pieces.Values)
            if (GameData.Db.PartById.TryGetValue(piece.Id, out var part) && part.Slot == BuildCatalog.SlotWall)
                walls.Add((piece.Pos, BuildRules.WallHeight(t, part), piece.Uid));
        var c = "build.corner_post.tower_skip";
        var inv = _tower.AffineInverse();
        bool InCabin(Vector3 p)
        {
            var local = inv * p;
            var corner = t.F($"{c}.corner_m");
            return Mathf.Abs(Mathf.Abs(local.X) - corner) < t.F($"{c}.tol_m") + t.F("build.corner_post.width_m")
                && Mathf.Abs(Mathf.Abs(local.Z) - corner) < t.F($"{c}.tol_m") + t.F("build.corner_post.width_m")
                && local.Y > t.F($"{c}.y_min_m") && local.Y < t.F($"{c}.y_max_m");
        }
        var posts = WallCorners.Posts(Grid, walls, t.F("build.corner_post.width_m"), InCabin, t.F("build.corner_post.top_inset_m"));
        if (CmdArgs.Has("list-corners")) GD.Print($"[Bau] Eckleisten: {posts.Count} bei {walls.Count} Waenden");
        var full = t.F("build.wall_height_m");
        foreach (var post in posts)
        {
            if (_nodes.GetValueOrDefault(post.Uid) is { } one && _nodes.GetValueOrDefault(post.Other) is { } two
                && WallCorners.Model(post, Side(one), Side(two), full) is { Length: > 0 } model && World.ModelLib.Exists(model))
            {
                var corner = World.ModelLib.Visual(model, post.Size, Colors.White);
                corner.Position = post.Foot;
                corner.RotationDegrees = new Vector3(0f, WallCorners.YawDeg(post.Sx, post.Sz), 0f);
                PaintMaterials.Apply(corner, one.Data.Paint, false, PaintMaterials.Raw(t, model), PaintMaterials.Raw(t, model, PaintSlot.Trim), null, PaintMaterials.Ground(t, model));
                _corners.AddChild(corner);
                continue;
            }
            _corners.AddChild(new MeshInstance3D
            {
                Mesh = new BoxMesh { Size = post.Size }, Position = post.Center, MaterialOverride = MainMaterial(_nodes.GetValueOrDefault(post.Uid)),
            });
        }
        (string, float, float) Side(BuiltPiece wall)
        {
            var part = GameData.Db.PartById[wall.Data.Id];
            return (BuildCatalog.OpenWork(part.Opening) ? "timber" : wall.Cladding, wall.Data.YawDeg, BuildRules.WallHeight(t, part)); // Veranda: Eckpfosten
        }
    }

    /// <summary>
    /// Dev (<c>--wall-demo=x,z</c>, Zellen, Vorgabe 6,4): ein Raum aus 2 x 2 Zellen mit Boden und gemischten Waenden, Fenster und Tuer,
    /// direkt gesetzt (ohne Regeln und Kosten). Fuer Bilder der Eckleisten und der Wandstoesse.
    /// </summary>
    private void WallDemo()
    {
        var at = CmdArgs.Get("wall-demo").Split(',');
        var (a, b) = at.Length == 2 && int.TryParse(at[0], out var ax) && int.TryParse(at[1], out var bz) ? (ax, bz) : (6, 4);
        var cell = Grid.Cell;
        var ground = float.MinValue;
        for (var dx = 0; dx <= 2; dx++)
        for (var dz = 0; dz <= 2; dz++)
        {
            var p = Grid.World(2 * a - 1 + 2 * dx, 2 * b - 1 + 2 * dz, 0);
            ground = Mathf.Max(ground, _terrain?.HeightAt(p.X, p.Z) ?? p.Y);
        }
        var h = Grid.HeightIndexAbove(ground, cell * 0.1f);
        var list = Snapshot();
        void Put(string id, int x2, int z2, float yaw) =>
            list.Add(new Save.BuiltSave { Id = id, Pos = new[] { Grid.World(x2, z2, h).X, Grid.World(x2, z2, h).Y, Grid.World(x2, z2, h).Z }, YawDeg = yaw, State = PartState.Ok, Node = "" });
        for (var i = 0; i < 2; i++)
        for (var k = 0; k < 2; k++) Put("floor_planks", 2 * (a + i), 2 * (b + k), 0f);
        var (x0, x1, z0, z1) = (2 * a - 1, 2 * a + 3, 2 * b - 1, 2 * b + 3);
        Put("wall_planks", 2 * a, z0, 0f); Put("wall_window_small", 2 * a + 2, z0, 0f); Put("window_single", 2 * a + 2, z0, 0f);
        Put("wall_logs", 2 * a, z1, 0f); Put("wall_door_frame", 2 * a + 2, z1, 0f); Put("door_plank", 2 * a + 2, z1, 0f);
        Put("wall_planks", x0, 2 * b, 90f); Put("wall_metal", x0, 2 * b + 2, 90f);
        Put("wall_shingles", x1, 2 * b, 90f); Put("wall_window_large", x1, 2 * b + 2, 90f);
        Restore(list);
        GD.Print($"[Bau] Wand-Demo bei Zelle {a},{b}, Hoehenstufe {h}");
    }

    /// <summary>Hauptmaterial einer Wand (die Flaeche mit den meisten Ecken: Bretter, Stamm, Blech), damit die Leiste dazu passt.</summary>
    private static Material? MainMaterial(Node? node)
    {
        var (best, count) = ((Material?)null, -1);
        Walk(node);
        return best is null ? null : World.Surfaces.ForPlainBody(PaintMaterials.Outer(best));

        void Walk(Node? n)
        {
            if (n is null) return;
            if (n is MeshInstance3D { Mesh: ArrayMesh mesh } instance)
                for (var i = 0; i < mesh.GetSurfaceCount(); i++)
                {
                    // Die Flaeche zaehlt vor allem anderen: Bei Bretterwaenden haben die Naegel mehr Punkte als die Bretter.
                    var size = mesh.SurfaceGetMaterial(i)?.ResourceName.EndsWith(BuildVisual.PaintA) == true ? int.MaxValue : mesh.SurfaceGetArrayLen(i);
                    if (size > count && instance.GetActiveMaterial(i) is { } m) (best, count) = (m, size);
                }
            foreach (var child in n.GetChildren()) Walk(child);
        }
    }

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || peer == Multiplayer.GetUniqueId()) return;
        RpcId(peer, MethodName.ApplyAll, ToVariant());
        RpcId(peer, MethodName.ApplyPaintOpen, _paintOpen);
    }

    // ------------------------------------------------------------------ Startteile und Spielstand

    private static float TowerYawDeg(Transform3D tower) => Mathf.RadToDeg(tower.Basis.GetEuler().Y);

    /// <summary>
    /// Die Huelle des Turms als gesetzte Teile (reine Funktion, im Selbsttest geprueft): jeder Eintrag aus <c>tower_parts.json → ruin</c>
    /// ausser den Luecken (<c>missing</c> = freier Bauplatz), Lage ueber <paramref name="tower"/> in die Welt gerechnet, der
    /// Knotenname als <see cref="Placed.Tag"/>. Unbekannte Teile fallen weg (der Selbsttest und der Daten-Lint melden sie).
    /// </summary>
    public static List<Placed> StartPieces(GameDb db, IReadOnlyList<BuildEntry> entries, Transform3D tower, int firstUid)
    {
        var yaw = TowerYawDeg(tower);
        var list = new List<Placed>();
        foreach (var def in db.TowerParts.Ruin)
        {
            if (!PartState.Placeable(def.State) || def.Pos.Length != 3 || BuildCatalog.Find(entries, def.Part) is not { Kind: BuildKind.Part }) continue;
            list.Add(new Placed(firstUid + list.Count, def.Part, tower * new Vector3(def.Pos[0], def.Pos[1], def.Pos[2]),
                Mathf.PosMod(def.YawDeg + yaw, 360f), def.State, def.Node));
        }
        return list;
    }

    /// <summary>Host: gesetzte Teile fuer den Spielstand (Startteile des Turms eingeschlossen, mit Zustand und Knotenname).</summary>
    public List<Save.BuiltSave> Snapshot() => _pieces.Values.OrderBy(p => p.Uid)
        .Select(p => new Save.BuiltSave { Id = p.Id, Pos = new[] { p.Pos.X, p.Pos.Y, p.Pos.Z }, YawDeg = p.YawDeg, State = p.State, Node = p.Tag, Flag = p.Flag, Paint = PaintRules.ToKeys(GameData.Db, p.Paint) }).ToList();

    /// <summary>
    /// Host: Stand aus einem Spielstand uebernehmen. Unbekannte Ids (Daten geaendert) fallen weg.
    /// <paramref name="towerParts"/> falsch = der Stand kennt die Startteile des Turms noch nicht (neues Spiel oder Spielstand
    /// von vor dem Umbau): Dann kommt zuerst die Huelle aus <c>tower_parts.json</c>, danach das Gespeicherte.
    /// </summary>
    public void Restore(IEnumerable<Save.BuiltSave>? saved, bool towerParts = true)
    {
        if (!NetSession.Instance.IsHost) return;
        var pieces = towerParts ? new List<Placed>() : StartPieces(GameData.Db, _entries, _tower, 1);
        var start = pieces.Count;
        foreach (var s in FromSave(_entries, saved))
            pieces.Add(new Placed(pieces.Count + 1, s.Id, new Vector3(s.Pos[0], s.Pos[1], s.Pos[2]), s.YawDeg,
                PartState.Placeable(s.State) ? s.State : PartState.Ok, s.Node ?? "", s.Flag, PaintRules.FromKeys(GameData.Db, s.Paint)));
        _nextUid = pieces.Count + 1;
        var data = ToVariant(pieces);
        ApplyAll(data);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyAll, data);
        GD.Print($"[Bau] Stand gesetzt: {Describe()} Teile{(start > 0 ? $" (davon {start} Startteile des Turms)" : "")}");
    }

    /// <summary>Eintraege eines Spielstands, die es noch gibt und die eine gueltige Lage haben (reine Funktion, im Selbsttest geprueft).</summary>
    public static IEnumerable<Save.BuiltSave> FromSave(IReadOnlyList<BuildEntry> entries, IEnumerable<Save.BuiltSave>? saved) =>
        (saved ?? Enumerable.Empty<Save.BuiltSave>())
        .Where(s => s.Pos.Length == 3 && BuildCatalog.Find(entries, s.Id) is not null);

    /// <summary>Testausgabe: Anzahl gesetzter Teile.</summary>
    public string Describe() => BuildCatalog.Describe(_pieces.Count);
}
