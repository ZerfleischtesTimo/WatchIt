using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Turm-Reparatur an festen Stellen (GDD Kap. 04/05, Paket 1 in docs/plan_kernloop.md). Die Stellen stehen in
/// <c>tuning.repair.spots</c>; der Index in dieser Liste ist die Netz-Kennung, die Id die Kennung fuer Auftraege, Spielstand und Tests.
/// Seit dem Umbau «Turm = Kern + Startteile» (docs/plan_bausystem.md) gibt es zwei Arten:
/// <list type="bullet">
/// <item><b>Kern</b> (Strebe, Dach, Funkstation): wie bisher. Reparieren = den Knoten des Kernmodells (<c>Tower_Core_Ruin</c>) durch
/// den gleichnamigen des ausgebauten Kerns (<c>repair.restored_model</c>) ersetzen und die Kern-Kollision neu bauen bzw. das Geraet
/// aufstellen. Der Host fuehrt die Liste der erledigten Kern-Stellen und schickt sie an alle (und an Nachzuegler).</item>
/// <item><b>Huelle</b> (Treppenlauf 2 und 3, Kabinenwaende, fehlende Dielen): Die Stelle zeigt auf ein Startteil des
/// <see cref="BuildService"/> (Zuordnung ueber den Knotennamen, <see cref="TowerRules.ShellPart"/>). Ihr Stand wird auf jedem Peer
/// aus den gesetzten Teilen gelesen (<see cref="TowerRules.ShellDone"/>): erledigt, sobald dort kein kaputtes Teil mehr steht
/// (repariert, oder abgebaut bzw. ersetzt) bzw. sobald in der Luecke ein Boden liegt (ueber die Stelle gesetzt oder frei gebaut).
/// Reparieren an der Stelle = das Startteil auf «heil» setzen bzw. das fehlende Teil setzen.</item>
/// </list>
/// Host-autoritativ: Clients fragen an, der Host prueft Reichweite, Voraussetzung und Material (Rucksack, dann Lager).
/// <para><b>Turmstufe</b> (<see cref="Stage"/>): reine Funktion (<see cref="TowerRules.Stage(GameDb, Tuning, IReadOnlyList{RepairSpotDef}, TowerState)"/>)
/// ueber die erledigten Kern-Stellen, die gesetzten Teile des <see cref="BuildService"/> und den Rang. Jeder Peer hat diesen Stand und
/// rechnet dieselbe Stufe; ueber das Netz geht dafuer nichts Eigenes. Die Stufe folgt dem Stand: Wer ein Fenster ausbaut oder das
/// Bett wegtraegt, kann sie senken. <see cref="BestStage"/> (hoechste je erreichte Stufe) sinkt nie; daran haengen die Freischaltungen.
/// Der Host meldet: <c>[Turm] Stufe N erreicht (id)</c> beim ersten Mal (dazu <see cref="StageReached"/>), <c>wieder erreicht</c>
/// danach, <c>[Turm] Stufe sinkt auf N (fehlt: …)</c> beim Abbau. Still bleibt es beim Laden, beim Setzen des Stands und in den
/// ersten Bildern nach dem Start. <see cref="Missing"/> liefert dem HUD, was zur naechsten Stufe fehlt.</para>
/// </summary>
public partial class TowerRepair : Node3D
{
    public static TowerRepair? Current { get; private set; }

    [Export] public NodePath TowerPath = "../World/Tower";
    /// <summary>Das importierte Ruinenmodell, relativ zum Turm.</summary>
    [Export] public NodePath ModelPath = "Model";
    [Export] public NodePath PlayersPath = "../Players";
    [Export] public NodePath InventoryPath = "../Inventory";
    [Export] public NodePath EconomyPath = "../Economy";

    /// <summary>So viele Bilder nach dem Start gilt jeder Stand als Ausgangslage (Dienste setzen ihren Zustand verzoegert).</summary>
    private const int SettleFrames = 3;

    public event Action? Changed;
    /// <summary>Host: Eine Turmstufe wurde zum ersten Mal erreicht (nicht beim Laden oder Setzen des Stands).</summary>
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
    private BuildService? _build;
    private EconomyService? _economy;
    /// <summary>Host: groesser 0 = der Stand wird gerade gesetzt (Laden, Test, Dev), Stufen werden nicht gemeldet.</summary>
    private int _quiet;
    private ulong _settleUntil;
    private bool _stateRestored, _demoStarted;
    /// <summary>Stellen der Huelle: Stellen-Index -> Startteil aus <c>tower_parts.json</c>.</summary>
    private readonly Dictionary<int, TowerPartDef> _shell = new();
    /// <summary>Erledigte Kern-Stellen (Liste des Hosts).</summary>
    private readonly HashSet<int> _coreDone = new();
    /// <summary>Host: Stellen der Huelle, die auf «erledigt» zu setzen sind, sobald der <see cref="BuildService"/> seine Startteile hat.</summary>
    private readonly HashSet<int> _pendingShell = new();
    /// <summary>Host: Spieler hinter der Kern-Reparatur, die gerade angewendet wird (0 = Laden, Test).</summary>
    private long _actor;

    public IReadOnlyList<RepairSpot> Spots => _spots;
    public int DoneCount => _spots.Count(s => s.Done);
    public int Total => _spots.Count;
    /// <summary>Turmstufe aus <c>tower.stages</c>, auf allen Peers aus demselben Stand gerechnet.</summary>
    public int Stage { get; private set; }
    /// <summary>
    /// Hoechste Stufe, die der Turm je hatte. Sinkt nie: Was eine Stufe im Baumenue geoeffnet hat, bleibt offen, auch wenn die
    /// Stufe durch Abbauen wieder faellt. Nachzuegler bekommen den Wert vom Host; im Spielstand: <see cref="RestoreBest"/>.
    /// </summary>
    public int BestStage { get; private set; }

    /// <summary>Der Stand, aus dem die Stufe folgt (Kern-Stellen, gesetzte Teile, Lage des Turms, Rang).</summary>
    public TowerState State() => new(DoneSet(), _build?.Pieces ?? Array.Empty<Placed>(),
        _build?.TowerTransform ?? _tower?.GlobalTransform ?? Transform3D.Identity, _economy?.Rank.Rank ?? 0);

    /// <summary>Die Stufe ueber der heutigen (fuers HUD); 0 = der Turm ist ganz oben.</summary>
    public int NextStage => GameData.Db.Tower.Stages.Any(s => s.Stage == Stage + 1) ? Stage + 1 : 0;

    /// <summary>Was zur naechsten Stufe fehlt (Textschluessel, ist/soll). Leer = nichts mehr, oder ganz oben. Auf jedem Peer.</summary>
    public IReadOnlyList<TowerNeed> Missing() => TowerRules.Missing(GameData.Db, GameData.Tuning, _defs, State());

    /// <summary>Alle Bedingungen einer Stufe mit ihrem Stand, erfuellte eingeschlossen (Liste mit Haken). Auf jedem Peer.</summary>
    public IReadOnlyList<TowerNeed> Needs(int stage) => TowerRules.Needs(GameData.Db, GameData.Tuning, _defs, State(), stage);

    /// <summary>Ids der erledigten Stellen (fuer den Spielstand).</summary>
    public IReadOnlyCollection<string> DoneIds => _spots.Where(s => s.Done).Select(s => s.Def.Id).ToList();

    public override void _EnterTree() => Current = this;

    public override void _Ready()
    {
        _inventory = GetNode<InventoryService>(InventoryPath);
        _players = GetNode(PlayersPath);
        _economy = GetNodeOrNull<EconomyService>(EconomyPath);
        if (_economy is not null) _economy.Changed += OnBuildChanged; // der Rang zaehlt fuer die Stufe
        _settleUntil = Engine.GetProcessFrames() + SettleFrames;
        Place();
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        Hook(); // der BuildService haengt spaeter im Baum und meldet sich dann selbst (BuildService._Ready)

        // Test: Startzustand vorgeben, z. B. --repaired=stair_2,stair_3
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("repaired"))
            Restore(CmdArgs.Get("repaired").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries));
    }

    public override void _ExitTree()
    {
        NetSession.Instance.PlayerJoined -= OnPlayerJoined;
        if (_economy is not null && IsInstanceValid(_economy)) _economy.Changed -= OnBuildChanged;
        if (_build is not null && IsInstanceValid(_build)) _build.Changed -= OnBuildChanged;
        _build = null;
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
        var scene = ModelLib.Exists(t.S("repair.restored_model")) ? Res.Load<PackedScene>(ModelLib.Path(t.S("repair.restored_model"))) : null;
        if (_tower is null || _model is null || scene is null)
        {
            GD.PushError("[Reparatur] Turm oder ausgebautes Modell fehlt, keine Reparaturstellen");
            return;
        }
        // Vorlage fuer die reparierten Teile; bleibt ausserhalb des Szenenbaums.
        _restored = scene.Instantiate<Node3D>();

        _defs = TowerRules.Spots(t);
        var parts = GameData.Db.TowerParts.Ruin;
        for (var i = 0; i < _defs.Count; i++)
        {
            var def = _defs[i];
            var spot = new RepairSpot();
            spot.Setup(this, i, def, TowerRules.Cost(GameData.Db, def));
            AddChild(spot);
            // Anker: Knoten der Huelle stehen in tower_parts.json (relativ zum Turmfuss), Knoten des Kerns im ausgebauten Kernmodell.
            if (TowerRules.AnchorPart(parts, def) is { } part)
                spot.GlobalTransform = _tower.GlobalTransform * TowerRules.Anchor(GameData.Db, part) * new Transform3D(Basis.Identity, def.BoxCenter);
            else if (def.Nodes.Length > 0 && Source(def.Nodes[0]) is { } anchor)
                spot.GlobalTransform = _model.GlobalTransform * LocalTo(_restored, anchor) * new Transform3D(Basis.Identity, def.BoxCenter);
            else GD.PushError($"[Reparatur] Stelle {def.Id}: Knoten fehlt im ausgebauten Kern und in tower_parts.json");
            if (TowerRules.ShellPart(parts, def) is { } shell) _shell[i] = shell;
            _spots.Add(spot);
        }
        GD.Print($"[Reparatur] {_spots.Count} Reparaturstellen gesetzt");
    }

    /// <summary>
    /// Verbindet sich mit dem <see cref="BuildService"/>, sobald es ihn gibt (er haengt nach diesem Knoten im Baum und ruft das
    /// in seinem <c>_Ready</c> auf): ab dann folgen die Stellen der Huelle den gesetzten Teilen.
    /// </summary>
    public void Hook()
    {
        // Erst, wenn der BuildService seine Startteile gesetzt hat (er ruft Hook am Ende seines _Ready selbst auf).
        if (_build is not null || BuildService.Current is not { } build || !build.StartSet) return;
        _build = build;
        build.Changed += OnBuildChanged;
        ApplyPendingShell();
        Refresh();
        // Test/Dev: --stage-demo=N setzt den Beispiel-Turm fuer Stufe N (nach dem Start aller Dienste).
        if (NetSession.Instance.IsHost && OS.IsDebugBuild() && CmdArgs.Has("stage-demo") && !_demoStarted)
        {
            _demoStarted = true;
            Callable.From(() => Demo((int)CmdArgs.GetFloat("stage-demo", 1f), CmdArgs.Get("stage-demo-without"))).CallDeferred();
        }
    }

    private void OnBuildChanged() => Refresh();

    /// <summary>Host: still, solange der Stand gesetzt wird (Laden, Test, Dev) und in den ersten Bildern nach dem Start.</summary>
    private bool Quiet => _quiet > 0 || Engine.GetProcessFrames() < _settleUntil || (Save.SaveService.Loaded is not null && !_stateRestored);

    /// <summary>
    /// Host (Dev, Test): setzt den Beispiel-Turm fuer eine Stufe (<see cref="TowerRules.DemoPieces"/>): ersetzt ALLE gesetzten Teile
    /// (auch frei Gebautes) durch die Huelle samt den noetigen Moebeln, erledigt die noetigen Kern-Stellen und hebt das Vertrauen
    /// auf den verlangten Rang. <paramref name="without"/> = Kennungen (Moebel, Bauteil) oder Knotennamen (<c>Win3</c>), die fehlen
    /// sollen, mit Komma getrennt: So bleibt der letzte Schritt fuer den Test-Bot. Meldet nichts ausser der eigenen Log-Zeile.
    /// </summary>
    public bool Demo(int stage, string without = "")
    {
        if (!NetSession.Instance.IsHost || _build is null) return false;
        var db = GameData.Db;
        stage = Math.Clamp(stage, 1, db.Tower.Stages.Max(s => s.Stage));
        var skip = without.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).ToHashSet();
        _quiet++;
        try
        {
            var pieces = TowerRules.DemoPieces(db, GameData.Tuning, _build.TowerTransform, stage).Where(p => !skip.Contains(p.Id) && !skip.Contains(p.Tag));
            _build.Restore(pieces.Select(p => new Save.BuiltSave { Id = p.Id, Pos = new[] { p.Pos.X, p.Pos.Y, p.Pos.Z }, YawDeg = p.YawDeg, State = p.State, Node = p.Tag }));
            // Bis Stufe 1 steht die Ruine: Dort erledigen die Stellen der Huelle ihre Startteile selbst.
            Restore(TowerRules.SpotsFor(db, _defs, stage), shell: stage <= 1);
            var rank = db.Progression.Ranks.FirstOrDefault(r => r.Rank == TowerRules.RankFor(db, stage));
            if (_economy is not null && rank is not null && _economy.Trust < rank.TrustMin) _economy.Add(rank.TrustMin - _economy.Trust, 0);
            Refresh();
        }
        finally { _quiet--; }
        GD.Print($"[Turm] Demo Stufe {stage} gesetzt: Turmstufe {Stage}, {_build.Count} Teile{(skip.Count > 0 ? $", ohne {string.Join(",", skip.OrderBy(x => x))}" : "")}");
        return Stage >= stage;
    }

    /// <summary>Host: hoechste erreichte Stufe aus dem Spielstand uebernehmen (nach <see cref="Restore"/>); nie unter der heutigen Stufe.</summary>
    public void RestoreBest(int best)
    {
        if (!NetSession.Instance.IsHost) return;
        BestStage = Math.Max(Stage, Math.Clamp(best, 0, GameData.Db.Tower.Stages.Max(s => s.Stage)));
        Publish(_coreDone);
        Changed?.Invoke();
    }

    /// <summary>Die offene Reparaturstelle zu einem Startteil (Knotenname); null = keine, oder schon erledigt.</summary>
    public RepairSpot? SpotOfTag(string tag) =>
        tag.Length == 0 ? null : _spots.FirstOrDefault(s => !s.Done && _shell.TryGetValue(s.Index, out var part) && part.Node == tag);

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

    /// <summary>Was der lokale Spieler an einer Stelle ausgeben kann: Rucksack plus Lager auf dem Stationsgelaende (Kopie des Host-Stands).</summary>
    private int LocalAvailable(string id, Vector3 at) =>
        _inventory.Local.Count(id) + (Stockpile.Current is { } storage && Stockpile.OnStation(at) ? storage.Stock.GetValueOrDefault(id) : 0);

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

    /// <summary>Host: Reparatur einer Stelle im Namen eines Spielers (der <see cref="BuildService"/> leitet kaputte Startteile hierher).</summary>
    public void RepairFor(long peer, int index)
    {
        if (NetSession.Instance.IsHost) Repair(peer, index);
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
        // Erst der Rucksack, der Rest aus dem Lager, wenn die Stelle auf dem Stationsgelaende liegt (build.station_radius_m).
        if (_shell.ContainsKey(index) && _build is null) return;
        var paid = Stockpile.Current is { } storage ? storage.TakeCombined(peer, spot.Cost, spot.GlobalPosition) : _inventory.TakeAll(peer, spot.Cost);
        if (!paid)
        {
            _inventory.TellMissing(peer, Stockpile.Current?.Missing(peer, spot.Cost, spot.GlobalPosition));
            return;
        }

        // Meldung, Log-Zeile und Turmstufe folgen in Refresh(), sobald die Stelle als erledigt gilt.
        if (_shell.TryGetValue(index, out var part))
        {
            // Huelle: das Startteil flicken bzw. das fehlende setzen; der Stand der Stelle folgt aus den Teilen.
            var done = spot.Def.Mode == TowerRules.ModeBuild ? _build?.PlaceStartPart(part.Node, peer) : _build?.RepairStartPart(part.Node, peer);
            if (done != true) GD.PushError($"[Reparatur] Stelle {spot.Def.Id}: Startteil {part.Node} liess sich nicht setzen");
            return;
        }
        _actor = peer;
        try { Publish(_coreDone.Append(index)); }
        finally { _actor = 0; }
    }

    /// <summary>HUD-Meldung an alle: «Turmstufe 1: Begehbar».</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void AnnounceStage(int stage) =>
        _inventory.ShowLocal(string.Format(Tr("HUD_TOWER_STAGE"), stage, Tr(TowerRules.StageKey(GameData.Db, stage))));

    /// <summary>HUD-Meldung an alle: «Turm ist wieder auf Stufe 1: Begehbar» (etwas wurde abgebaut).</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void AnnounceStageDown(int stage) =>
        _inventory.ShowLocal(string.Format(Tr("HUD_TOWER_STAGE_DOWN"), stage, Tr(TowerRules.StageKey(GameData.Db, stage))));

    private static float DistanceToBox(RepairSpot spot, Vector3 point)
    {
        var local = spot.GlobalTransform.AffineInverse() * point;
        var half = spot.Def.BoxSize / 2f;
        return local.DistanceTo(local.Clamp(-half, half));
    }

    /// <summary>
    /// Host: setzt den Stand (Spielstand laden, Test <c>--repaired</c>) und verteilt ihn. Unbekannte Ids werden uebergangen.
    /// Kern-Stellen: genau die genannten gelten als erledigt. Stellen der Huelle (nur mit <paramref name="shell"/>): Das Startteil
    /// wird auf «heil» gesetzt bzw. die fehlende Diele gesetzt; nicht genannte bleiben, wie die Teile sind. Spielstaende mit
    /// Startteilen (<c>tower.parts</c>) laden mit <paramref name="shell"/> falsch: Dort tragen die Teile ihren Zustand selbst.
    /// </summary>
    public void Restore(IEnumerable<string> ids, bool shell = true)
    {
        if (!NetSession.Instance.IsHost) return;
        var wanted = ids.ToHashSet();
        foreach (var unknown in wanted.Where(id => _spots.All(s => s.Def.Id != id)))
            GD.PushWarning($"[Reparatur] Unbekannte Reparaturstelle '{unknown}' uebergangen");
        _pendingShell.Clear();
        if (shell)
            foreach (var s in _spots.Where(s => wanted.Contains(s.Def.Id) && _shell.ContainsKey(s.Index))) _pendingShell.Add(s.Index);
        _quiet++;
        try
        {
            Publish(_spots.Where(s => wanted.Contains(s.Def.Id) && !_shell.ContainsKey(s.Index)).Select(s => s.Index));
            // Mit Stellen der Huelle folgt die Zeile, sobald die Startteile gesetzt sind (ApplyPendingShell).
            if (_pendingShell.Count == 0) GD.Print($"[Reparatur] Stand gesetzt: {DescribeDone()}, Turmstufe {Stage}");
            ApplyPendingShell();
        }
        finally { _quiet--; }
        _stateRestored = true;
    }

    /// <summary>Host: vorgemerkte Stellen der Huelle auf die Startteile uebertragen, sobald es sie gibt.</summary>
    private void ApplyPendingShell()
    {
        if (_build is null || _pendingShell.Count == 0 || !NetSession.Instance.IsHost) return;
        _quiet++;
        try
        {
            foreach (var index in _pendingShell.OrderBy(i => i).ToList())
            {
                var (def, part) = (_spots[index].Def, _shell[index]);
                if (def.Mode == TowerRules.ModeBuild) _build.PlaceStartPart(part.Node, 0);
                else _build.RepairStartPart(part.Node, 0);
            }
            _pendingShell.Clear();
            Refresh();
        }
        finally { _quiet--; }
        GD.Print($"[Reparatur] Stand gesetzt: {DescribeDone()}, Turmstufe {Stage}");
    }

    private string DescribeDone() => DoneCount == 0 ? "-" : string.Join(",", DoneIds);

    private void Publish(IEnumerable<int> done)
    {
        var list = done.Distinct().OrderBy(i => i).ToArray();
        ApplyDone(list, BestStage);
        if (NetSession.Instance.IsHost && !NetSession.Instance.IsSolo) Rpc(MethodName.ApplyDone, list, BestStage);
    }

    /// <summary>
    /// Vollstaendige Liste der erledigten Kern-Stellen; jeder Peer gleicht seine Turm-Darstellung damit ab. <paramref name="best"/> =
    /// hoechste je erreichte Stufe beim Host (fuer Nachzuegler, die den Weg dahin nicht gesehen haben).
    /// </summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyDone(int[] done, int best)
    {
        var raised = best > BestStage;
        if (raised) BestStage = best;
        _coreDone.Clear();
        foreach (var index in done)
            if (index >= 0 && index < _spots.Count && !_shell.ContainsKey(index)) _coreDone.Add(index);
        if (!Refresh() && raised) Changed?.Invoke();
    }

    /// <summary>Ist diese Stelle der Huelle nach dem Stand der gesetzten Teile erledigt? Ohne Teile (Client vor dem ersten Stand): nein.</summary>
    private bool ShellDoneNow(RepairSpot spot, TowerPartDef part) =>
        _build is { Count: > 0 } build && TowerRules.ShellDone(spot.Def, build.ByTag(part.Node), build.FloorAt(build.TowerToWorld(part)));

    /// <summary>
    /// Gleicht jede Stelle mit dem Stand ab (Kern: Liste des Hosts; Huelle: gesetzte Teile), tauscht die Kern-Knoten, rechnet die
    /// Turmstufe aus Stellen, Teilen und Rang und meldet Aenderungen. Der Host schreibt die Log-Zeile einer Reparatur, wenn ein
    /// Spieler dahintersteht, und meldet Stufen (erreicht, wieder erreicht, gesunken), solange nicht gerade ein Stand gesetzt
    /// wird (<see cref="Quiet"/>). Wahr = es hat sich etwas geaendert (<see cref="Changed"/> ist gemeldet).
    /// </summary>
    private bool Refresh()
    {
        var actor = _actor != 0 ? _actor : _build?.LastActor ?? 0;
        var (any, rebuilt) = (false, false);
        var fresh = new List<RepairSpot>();
        foreach (var spot in _spots)
        {
            var isShell = _shell.TryGetValue(spot.Index, out var part);
            var want = isShell ? ShellDoneNow(spot, part!) : _coreDone.Contains(spot.Index);
            if (spot.Done == want) continue;
            if (!isShell)
            {
                Swap(spot, want);
                rebuilt |= spot.Def.Mode != TowerRules.ModePlace;
            }
            spot.SetDone(want);
            any = true;
            if (want) fresh.Add(spot);
        }
        if (rebuilt) _tower?.Rebuild();
        var (before, bestBefore) = (Stage, BestStage);
        Stage = TowerRules.Stage(GameData.Db, GameData.Tuning, _defs, State());
        BestStage = Math.Max(BestStage, Stage);
        if (!any && before == Stage && bestBefore == BestStage) return false;
        if (NetSession.Instance.IsHost)
        {
            if (actor != 0)
                foreach (var spot in fresh)
                {
                    _inventory.Tell(actor, "HUD_REPAIR_DONE");
                    GD.Print($"[Reparatur] Peer {actor} repariert {spot.Def.Id}, Turmstufe {Stage}");
                }
            if (!Quiet) ReportStage(before, bestBefore);
        }
        Changed?.Invoke();
        return true;
    }

    /// <summary>Host: jede neu erreichte Stufe einzeln melden (ein Schritt kann zwei Stufen schliessen), ebenso eine gesunkene.</summary>
    private void ReportStage(int before, int bestBefore)
    {
        var db = GameData.Db;
        string Id(int stage) => db.Tower.Stages.FirstOrDefault(s => s.Stage == stage)?.Id ?? "?";
        for (var stage = before + 1; stage <= Stage; stage++)
        {
            var first = stage > bestBefore;
            GD.Print($"[Turm] Stufe {stage} {(first ? "erreicht" : "wieder erreicht")} ({Id(stage)})");
            AnnounceStage(stage);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.AnnounceStage, stage);
            if (first) StageReached?.Invoke(stage);
        }
        if (Stage >= before) return;
        var missing = TowerRules.Needs(db, GameData.Tuning, _defs, State(), Stage + 1).Where(n => !n.Met).Select(n => $"{n.Type} {n.Have}/{n.Need}");
        GD.Print($"[Turm] Stufe sinkt auf {Stage} (fehlt: {string.Join(", ", missing)})");
        AnnounceStageDown(Stage);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.AnnounceStageDown, Stage);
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
        var visual = Res.Load<PackedScene>(ModelLib.Path(def.Model)).Instantiate<Node3D>();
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
        RpcId(peer, MethodName.ApplyDone, _coreDone.OrderBy(i => i).ToArray(), BestStage);
    }

    /// <summary>Testausgabe: <c>stufe:erledigt/alle</c>.</summary>
    public string Describe() => $"{Stage}:{DoneCount}/{Total}";
}
