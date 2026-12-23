using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Reihe bauen und aufwerten. Das gewaehlte Teil bleibt nach dem Setzen in der Hand; mit gehaltener linker Maustaste setzt die Vorschau
/// auf jedem neuen gueltigen Feld derselben Linie bzw. Hoehe (<c>build.place.repeat_s</c>), jedes Teil prueft der Host einzeln.
/// Zeigt die Vorschau auf ein gesetztes Teil derselben Art (<see cref="BuildRules.ReplaceClass"/>), tauscht der Klick es gegen den
/// Kostenunterschied aus: alt zurueck wie beim Abbauen, neu bezahlt, Einsaetze in der Wand bleiben.
/// </summary>
public partial class BuildService
{
    private readonly HashSet<(int, int, int)> _dragKeys = new();
    private bool _dragging, _dragUpgrade;
    private float _dragWait;
    private int _dragQuarter, _aimQuarter;
    private (int X2, int Z2, int H) _dragStart;
    private int _upgradeUid;
    private BuiltPiece? _hiddenByGhost;
    private (int Uid, string Id, float Yaw, string Problem)? _upgradeChecked;

    /// <summary>Die Vorschau wertet ein gesetztes Teil auf: Text dazu mit dem Kostenunterschied, sonst leer. Fuers HUD.</summary>
    public string UpgradeText { get; private set; } = "";

    // ------------------------------------------------------------------ Reihe

    /// <summary>Slots, die sich mit gehaltener Maustaste als Reihe setzen lassen.</summary>
    private static bool RowSlot(BuildEntry entry) =>
        entry.Kind == BuildKind.Part && (entry.Slot is BuildCatalog.SlotFloor or BuildCatalog.SlotBalcony or BuildCatalog.SlotWall or BuildCatalog.SlotRailing || BuildCatalog.GroundLike(entry.Slot) ||
                                         (BuildCatalog.RoofLike(entry.Slot) && BuildRules.RoofSize(GameData.Db.PartById[entry.Id], 0) == (1, 1)));

    /// <summary>Was in der Hand ist, laesst sich als Reihe setzen (Hinweis im HUD).</summary>
    public bool PlacingRow => _movedUid == 0 && _ghostEntry is { } entry && RowSlot(entry);

    private void StartDrag(BuildEntry entry)
    {
        if (!RowSlot(entry)) return;
        _dragging = true;
        _dragUpgrade = _upgradeUid != 0;
        _dragQuarter = _aimQuarter; // nicht aus der Vorschau: eine Wand dreht sich selbst nach aussen
        _dragStart = Grid.Key(_ghostPos);
        _dragWait = GameData.Tuning.F("build.place.repeat_s");
        _dragKeys.Clear();
        _dragKeys.Add(_dragStart);
    }

    private void StopDrag()
    {
        _dragging = false;
        _dragKeys.Clear();
    }

    /// <summary>Gehaltene Maustaste: auf jedem neuen Feld der Reihe setzen. Laeuft nach der Vorschau, also mit deren Pruefung.</summary>
    private void UpdateDrag(float dt)
    {
        if (!_dragging) return;
        if (_ghostEntry is not { } entry || !(_botHolds || (Input.IsMouseButtonPressed(MouseButton.Left) && Input.MouseMode == Input.MouseModeEnum.Captured)))
        {
            StopDrag();
            return;
        }
        _dragWait -= dt;
        var key = Grid.Key(_ghostPos);
        if (_dragWait > 0f || !_ghostValid || _dragUpgrade != (_upgradeUid != 0) || _dragKeys.Contains(key) || !BuildRules.InRow(GameData.Db.PartById[entry.Id], _dragStart, key, _dragQuarter)) return;
        _dragWait = GameData.Tuning.F("build.place.repeat_s");
        _dragKeys.Add(key);
        SendPlace(entry);
    }

    /// <summary>Anfrage an den Host fuer die aktuelle Vorschau: neu setzen oder aufwerten.</summary>
    private void SendPlace(BuildEntry entry)
    {
        if (_upgradeUid != 0) RequestReplace(_upgradeUid, entry.Id, _ghostYaw);
        else RequestPlace(entry.Id, _ghostPos, _ghostYaw, _ghostPaint);
    }

    // ------------------------------------------------------------------ Aufwerten: Vorschau

    /// <summary>
    /// Schaut der Spieler auf ein Teil derselben Art? Dann liegt die Vorschau genau darauf (Drehen dreht das neue Teil), und das alte ist
    /// solange unsichtbar. Rueckgabe null = neu setzen.
    /// </summary>
    private (Vector3 Pos, float YawDeg, string Problem, Dictionary<string, int> Pay)? AimUpgrade(PlayerController me, BuildEntry entry)
    {
        if (_movedUid != 0 || entry.Kind != BuildKind.Part || (_dragging && !_dragUpgrade)) return null;
        var cam = me.Camera;
        var from = cam.GlobalPosition;
        var query = PhysicsRayQueryParameters3D.Create(from, from - cam.GlobalBasis.Z * GameData.Tuning.F("build.place.range_m"), WorldLayer | Interactor.InteractLayer);
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        if (hit.Count == 0 || hit["collider"].AsGodotObject() is not BuiltPiece node) return null;
        var db = GameData.Db;
        var part = db.PartById[entry.Id];
        if (part.Slot == BuildCatalog.SlotInsert) node = InsertAt(node, hit["position"].AsVector3());
        if (!db.PartById.TryGetValue(node.Data.Id, out var old) || !BuildRules.Replaces(part, old)) return null;
        var yaw = ReplaceYaw(part, node.Data.YawDeg + _yawSteps * 90f, node.Data.YawDeg);
        var fresh = node.Data with { Uid = 0, Id = entry.Id, YawDeg = yaw, State = PartState.Ok, Tag = "" };
        _upgradeUid = node.Data.Uid;
        // Die Statik tastet jedes Teil ab: nur rechnen, wenn sich Ziel, Drehung oder der Bestand aendert.
        if (_upgradeChecked is not { } seen || seen.Uid != _upgradeUid || seen.Id != entry.Id || seen.Yaw != yaw)
        {
            var bodies = new Godot.Collections.Array<Rid>(_nodes.Values.Select(n => n.GetRid()));
            _upgradeChecked = seen = (_upgradeUid, entry.Id, yaw, BuildRules.ReplaceProblem(db, GameData.Tuning, Grid, node.Data, fresh, _pieces.Values, p => Anchored(p, bodies)));
        }
        return (node.Data.Pos, yaw, seen.Problem, BuildRules.Difference(entry.Cost, RefundOf(node.Data)).Pay);
    }

    /// <summary>Drehung beim Tauschen: Kantenteile nur umdrehen, Boden und kleines Dach frei, Treppe, Einsatz und grosses Dach wie bisher.</summary>
    private static float ReplaceYaw(BuildPartDef part, float wanted, float old)
    {
        var steps = Mathf.PosMod(BuildGrid.Quarter(wanted) - BuildGrid.Quarter(old), 4);
        if (part.Slot is BuildCatalog.SlotInsert or BuildCatalog.SlotStair) steps = 0;
        else if (part.Slot is BuildCatalog.SlotWall or BuildCatalog.SlotRailing or BuildCatalog.SlotFence) steps = 2 * (steps % 2);
        return Mathf.PosMod(old + steps * 90f, 360f);
    }

    private void HideForGhost(BuiltPiece? node)
    {
        if (ReferenceEquals(node, _hiddenByGhost)) return;
        if (_hiddenByGhost is not null && IsInstanceValid(_hiddenByGhost)) _hiddenByGhost.ShowVisual(true);
        node?.ShowVisual(false);
        _hiddenByGhost = node;
    }

    private void EndUpgradeTarget() => _upgradeUid = 0;

    private void EndUpgrade()
    {
        EndUpgradeTarget();
        ShowUpgrade(null);
    }

    /// <summary>Hinweis und Bild zum Ziel der Vorschau nachfuehren (<paramref name="pay"/> null = kein Aufwerten).</summary>
    private void ShowUpgrade(IReadOnlyDictionary<string, int>? pay)
    {
        HideForGhost(pay is null ? null : NodeOf(_upgradeUid));
        UpgradeText = pay is null ? "" : string.Format(Tr("HUD_BUILD_UPGRADE"), pay.Count > 0 ? MaterialList(pay) : Tr("HUD_BUILD_FREE"));
    }

    // ------------------------------------------------------------------ Aufwerten: Host

    /// <summary>Rueckgabe beim Abbauen oder Tauschen dieses Teils (kaputt: weniger).</summary>
    private static Dictionary<string, int> RefundOf(Placed piece)
    {
        var db = GameData.Db;
        var cost = db.PartById.TryGetValue(piece.Id, out var part) ? part.Cost : db.FurnitureById[piece.Id].Cost;
        return BuildCatalog.Refund(cost, GameData.Tuning.F("build.deconstruct_refund"), piece.State, db.PartById.ContainsKey(piece.Id) ? TowerRules.RepairShare(db) : 0f);
    }

    /// <summary>Lokaler Spieler will ein gesetztes Teil gegen eines derselben Art tauschen.</summary>
    public void RequestReplace(int uid, string id, float yawDeg)
    {
        if (NetSession.Instance.IsHost) Replace(Multiplayer.GetUniqueId(), uid, id, yawDeg);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.ReplaceRequest, uid, id, yawDeg);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ReplaceRequest(int uid, string id, float yawDeg)
    {
        if (NetSession.Instance.IsHost) Replace(Multiplayer.GetRemoteSenderId(), uid, id, yawDeg);
    }

    private void Replace(long peer, int uid, string id, float yawDeg)
    {
        var db = GameData.Db;
        if (!_pieces.TryGetValue(uid, out var old) || PlayerOf(peer) is not { } player || !db.PartById.TryGetValue(id, out var part) ||
            BuildCatalog.Find(_entries, id) is not { Kind: BuildKind.Part } entry) return;
        if (BuildCatalog.LockOf(db, entry, Context()).Locked)
        {
            _inventory.Tell(peer, "HUD_BUILD_LOCKED");
            return;
        }
        if (!InReach(peer, player, _nodes.TryGetValue(uid, out var node) ? node.AimPoint : old.Pos)) return;
        var usesDoor = FurnitureRules.UseOf(db, GameData.Tuning, old.Id) == FurnitureUse.Door;
        var fresh = new Placed(_nextUid, id, old.Pos, ReplaceYaw(part, yawDeg, old.YawDeg), Flag: usesDoor ? old.Flag : StartFlag(entry), Paint: old.Paint);
        var bodies = new Godot.Collections.Array<Rid>(_nodes.Values.Select(n => n.GetRid()));
        if (BuildRules.ReplaceProblem(db, GameData.Tuning, Grid, old, fresh, _pieces.Values, p => Anchored(p, bodies)) is { Length: > 0 } problem)
        {
            GD.Print($"[Bau] Peer {peer} kann {old.Id} nicht durch {id} ersetzen: {problem}");
            _inventory.Tell(peer, problem);
            return;
        }
        var (pay, back) = BuildRules.Difference(entry.Cost, RefundOf(old));
        var storage = Stockpile.Current;
        if (storage is null) return;
        if (!BuildCatalog.RefundFits(db, back, _inventory.Of(peer), _inventory.Capacity, storage.Stock, storage.Slots, Stockpile.OnStation(player.GlobalPosition), storage.Only))
        {
            _inventory.Tell(peer, "HUD_BUILD_NO_ROOM");
            return;
        }
        if (!storage.TakeCombined(peer, pay, player.GlobalPosition))
        {
            _inventory.TellMissing(peer, storage.Missing(peer, pay, player.GlobalPosition));
            return;
        }
        foreach (var (material, count) in back)
        {
            var rest = count - _inventory.Give(peer, material, count);
            if (rest > 0) storage.Give(material, rest);
        }
        _nextUid++;
        GD.Print($"[Bau] Peer {peer} wertet auf: {old.Id} -> {id} bei {Fmt(old.Pos)} (kostet {Stockpile.Describe(pay)}, zurueck {Stockpile.Describe(back)})");
        LastActor = peer;
        try
        {
            ApplyReplace(uid, fresh.Uid, fresh.Id, fresh.Pos, fresh.YawDeg, fresh.Flag, fresh.Paint);
            if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyReplace, uid, fresh.Uid, fresh.Id, fresh.Pos, fresh.YawDeg, fresh.Flag, fresh.Paint);
        }
        finally { LastActor = 0; }
        Built?.Invoke(id);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyReplace(int oldUid, int uid, string id, Vector3 pos, float yawDeg, int flag, int paint)
    {
        Remove(oldUid);
        Add(new Placed(uid, id, pos, yawDeg, Flag: flag, Paint: paint));
        Act(BuildAct.Placed, id, uid, pos);
        Changed?.Invoke();
    }
}
