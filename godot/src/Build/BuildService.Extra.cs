using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Daecher, Zaeune, Wege und Anbauteile (Regeln: <see cref="BuildRules"/>), Teile zum Bedienen (Tuer, Glocke) und Leitern.
/// </summary>
public partial class BuildService
{
    /// <summary>Hoehe des Gelaendes; ohne Gelaende (Testszene) der Turmfuss.</summary>
    private float GroundY(float x, float z) => _terrain?.HeightAt(x, z) ?? Grid.Origin.Y;

    /// <summary>Scherung eines Teils, das der Neigung des Gelaendes folgt; alle anderen stehen gerade. Rechnet jeder Peer selbst.</summary>
    public Basis ShearOf(Placed piece) =>
        GameData.Db.PartById.TryGetValue(piece.Id, out var part) && BuildCatalog.GroundLike(part.Slot)
            ? BuildRules.Shear(BuildRules.Slope(Grid.Cell, piece.Pos, piece.YawDeg, GroundY))
            : Basis.Identity;

    /// <summary>Stand, mit dem ein neues Teil beginnt: Tueren, Tore und Falltueren sind zu, ein Hochbeet ist heute bepflanzt, ein Huehnerstall heute bezogen.</summary>
    private static int StartFlag(BuildEntry entry) => FurnitureRules.UseOf(GameData.Db, GameData.Tuning, entry.Id) switch
    {
        FurnitureUse.Door => PartFlag.Closed,
        FurnitureUse.Garden or FurnitureUse.Coop => TimeService.Instance.Day,
        _ => PartFlag.Open,
    };

    // ------------------------------------------------------------------ Lage, Regeln, Statik

    private (Vector3, float)? NormalizeExtra(BuildPartDef part, Vector3 pos, float yawDeg)
    {
        var t = GameData.Tuning;
        var yaw = BuildCatalog.SnapYaw(yawDeg, t.F("build.place.part_rot_snap_deg"));
        if (BuildCatalog.GroundLike(part.Slot))
        {
            var at = Grid.Snap(pos);
            return (at with { Y = GroundY(at.X, at.Z) }, yaw);
        }
        if (part.Slot == BuildCatalog.SlotDeco && part.Mount == BuildCatalog.MountTop)
        {
            // Mitte der Zelle, Hoehe = was dort oben liegt (Dach, Boden, Gelaende)
            var (cx, cz) = Grid.CellOf(pos);
            var cell = Grid.World(2 * cx, 2 * cz, 0) with { Y = pos.Y };
            var up = t.F("build.place.range_m") / 2f;
            return (ProbeDown(cell + Vector3.Up * up, 2f * up) is { } y ? cell with { Y = y } : cell, yaw);
        }
        if (!BuildCatalog.RoofLike(part.Slot)) return null;
        // Dach: genau auf die Wandkrone (Teile des Turms liegen neben der Hoehenstufe), sonst buendig zum Nachbardach.
        var snapped = Grid.Snap(pos);
        var (_, _, h) = Grid.Key(snapped);
        var (nx, nz) = BuildRules.RoofSize(part, BuildGrid.Quarter(yaw));
        var reach = Mathf.Max(nx, nz);
        Placed? wall = null;
        foreach (var p in _pieces.Values.OrderBy(p => p.Uid))
        {
            if (!GameData.Db.PartById.TryGetValue(p.Id, out var def) || def.Slot != BuildCatalog.SlotWall) continue;
            var (k, s) = (Grid.Key(p.Pos), Grid.Key(snapped));
            if (System.Math.Abs(k.X2 - s.X2) > reach || System.Math.Abs(k.Z2 - s.Z2) > reach || Grid.HeightIndex(BuildRules.CrownY(t, p, def)) != h) continue;
            wall = p;
            break;
        }
        return wall is not null
            ? (snapped with { Y = BuildRules.CrownY(t, wall, GameData.Db.PartById[wall.Id]) }, yaw)
            : (BuildRules.Dock(GameData.Db, Grid, snapped, _pieces.Values, reach + 1), yaw);
    }

    /// <summary>Hindernisse, die nur der Dienst kennt (Gelaende, Himmel); null = <see cref="BuildRules.PartProblem"/> entscheidet.</summary>
    private string? ProblemExtra(BuildPartDef part, Vector3 pos, float yawDeg)
    {
        if (BuildCatalog.GroundLike(part.Slot))
            return BuildRules.GroundProblem(GameData.Db, GameData.Tuning, Grid, part, pos, yawDeg, _pieces.Values, GroundY, (from, length) => ProbeDown(from, length));
        if (part.Slot == BuildCatalog.SlotDeco && part.Mount == BuildCatalog.MountTop && Sheltered(pos)) return BuildRules.BadSky;
        return null;
    }

    /// <summary>Liegt ueber diesem Punkt etwas Festes (Dach, Decke, Fels)? Dann ist es dort trocken.</summary>
    public bool Sheltered(Vector3 pos)
    {
        var from = pos + Vector3.Up * GameData.Tuning.F("build.place.probe_up_m");
        var query = PhysicsRayQueryParameters3D.Create(from, from + Vector3.Up * GameData.Tuning.F("build.place.sky_m"), WorldLayer);
        return GetWorld3D().DirectSpaceState.IntersectRay(query).Count > 0;
    }

    private bool? AnchoredExtra(Placed piece, BuildPartDef part, Godot.Collections.Array<Rid> pieces)
    {
        if (BuildCatalog.GroundLike(part.Slot)) return true;
        if (BuildCatalog.RoofLike(part.Slot)) return false;
        if (part.Slot != BuildCatalog.SlotDeco) return null;
        if (part.Mount == BuildCatalog.MountEdge) return false;
        var up = GameData.Tuning.F("build.place.probe_up_m");
        return ProbeWorld(piece.Pos + Vector3.Up * up, up + GameData.Tuning.F("build.place.support_tolerance_m"), pieces) is not null;
    }

    // ------------------------------------------------------------------ Vorschau

    /// <summary>Wohin die Vorschau eines Dachs, Zauns, Wegs oder Anbauteils zeigt; null = wie die Grundteile.</summary>
    private (Vector3 Pos, float YawDeg, bool Aimed)? AimExtra(PlayerController me, BuildPartDef part, Vector3 from, Vector3 dir, Vector3 flat,
        bool hasHit, Vector3 point, Vector3 normal, BuiltPiece? piece)
    {
        var quarter = _dragging ? _dragQuarter : Mathf.PosMod(BuildGrid.Quarter(Mathf.RadToDeg(me.Rotation.Y)) + _yawSteps, 4);
        var yaw = quarter * 90f;
        var (fx, fz) = BuildGrid.Forward(quarter);
        if (BuildCatalog.RoofLike(part.Slot)) return (AimRoof(part, from, dir, flat, hasHit, point, quarter), yaw, true);
        if (BuildCatalog.GroundLike(part.Slot))
        {
            var (cx, cz) = Grid.CellOf(hasHit && normal.Y < UpNormal ? point - flat * Nudge : point);
            return part.Slot == BuildCatalog.SlotPath ? (Grid.World(2 * cx, 2 * cz, 0), yaw, true) : (Grid.World(2 * cx + fx, 2 * cz + fz, 0), yaw, true);
        }
        if (part.Slot != BuildCatalog.SlotDeco) return null;
        if (part.Mount == BuildCatalog.MountTop) return (point, yaw, hasHit && normal.Y > 0.3f);
        // An Wand oder Gelaender: die angeschaute Kante, sonst die in Blickrichtung (wie eine Wand). Aussen = Blickrichtung.
        if (piece is not null && GameData.Db.PartById.TryGetValue(piece.Data.Id, out var hit) && hit.Slot is BuildCatalog.SlotWall or BuildCatalog.SlotRailing)
        {
            var along = Mathf.PosMod(BuildGrid.Quarter(piece.Data.YawDeg), 2);
            var look = along == 0 ? (flat.Z <= 0f ? 0 : 2) : flat.X <= 0f ? 1 : 3;
            return (piece.Data.Pos, Mathf.PosMod(look + 2 * _yawSteps, 4) * 90f, true);
        }
        return null;
    }

    /// <summary>
    /// Dach zielen: Auf jeder Hoehe, auf der in Reichweite eine Wandkrone oder ein Dach liegt, schneidet der Blick eine waagrechte Ebene.
    /// Dort zaehlt das naechste Feld, auf dem das Dach liegen darf; sonst das angeschaute (rot, mit Grund).
    /// </summary>
    private Vector3 AimRoof(BuildPartDef part, Vector3 from, Vector3 dir, Vector3 flat, bool hasHit, Vector3 point, int quarter)
    {
        var t = GameData.Tuning;
        var db = GameData.Db;
        var range = t.F("build.place.range_m");
        var (nx, nz) = BuildRules.RoofSize(part, quarter);
        var near = _pieces.Values.Where(p => new Vector2(p.Pos.X - from.X, p.Pos.Z - from.Z).Length() < range + Mathf.Max(nx, nz) + 1f).ToList();
        var levels = new HashSet<int>();
        // Ein Dachfeld gehoert eher ueber einen Boden als davor (von aussen auf die Wand geschaut)
        var rooms = near.Where(p => db.PartById.TryGetValue(p.Id, out var def) && BuildCatalog.FloorLike(def.Slot)).Select(p => Grid.CellOf(p.Pos)).ToHashSet();
        var open = nx == 1 && nz == 1 ? t.F("build.place.roof_open_m") : 0f;
        foreach (var p in near)
        {
            if (!db.PartById.TryGetValue(p.Id, out var def)) continue;
            if (def.Slot == BuildCatalog.SlotWall) levels.Add(Grid.HeightIndex(BuildRules.CrownY(t, p, def)));
            else if (BuildCatalog.RoofLike(def.Slot)) levels.Add(Grid.Key(p.Pos).H);
        }
        var (best, bestScore) = ((Vector3?)null, float.MaxValue);
        (Vector3 Pos, float Score)? fallback = null;
        foreach (var h in levels.OrderBy(h => h))
        {
            var y = Grid.World(0, 0, h).Y;
            if (Mathf.Abs(y - from.Y) > range) continue;
            // Schnitt des Blicks mit der Dachebene; flacher Blick: so weit, wie man schaut
            var along = Mathf.Abs(dir.Y) > 0.05f ? (y - from.Y) / dir.Y : -1f;
            var seen = along > 0f && along < range ? from + dir * along : hasHit ? point + flat * Nudge : from + flat * t.F("build.place.distance_m");
            // Steht eine Wand im Blick, liegt der Schnitt evtl. weit dahinter: hoechstens ein Feld hinter dem Treffer
            if (hasHit && new Vector2(seen.X - point.X, seen.Z - point.Z).Length() > Grid.Cell) seen = point with { Y = y } + flat * (Grid.Cell / 2f);
            var (cx, cz) = Grid.CellOf(seen);
            var penalty = along > 0f ? 0f : 2f;
            if (fallback is null || penalty < fallback.Value.Score) fallback = (Grid.World(2 * cx, 2 * cz, h), penalty);
            for (var dx = -2; dx <= 2; dx++)
            for (var dz = -2; dz <= 2; dz++)
            {
                var at = Grid.World(2 * (cx + dx), 2 * (cz + dz), h);
                var score = penalty + new Vector2(at.X - seen.X, at.Z - seen.Z).Length() + (rooms.Contains((cx + dx, cz + dz)) ? 0f : open);
                if (score >= bestScore || at.DistanceTo(from) > range + t.F("build.place.host_slack_m")) continue;
                if (BuildRules.PartProblem(db, t, Grid, part, at, quarter * 90f, near, (_, _) => null).Length > 0) continue;
                (best, bestScore) = (at, score);
            }
        }
        if (best is { } pos) return pos;
        if (fallback is { } f) return f.Pos;
        var (fcx, fcz) = Grid.CellOf(point);
        return Grid.World(2 * fcx, 2 * fcz, Grid.HeightIndex(from.Y + 1f));
    }

    /// <summary>Test-Bot: Zaun und Weg auf dem Grund der Zelle vor ihm, Dach eine Wandhoehe ueber dem Boden dort.</summary>
    private (Vector3, float)? BotTargetExtra(BuildPartDef part, int cx, int cz, int h, int quarter)
    {
        var t = GameData.Tuning;
        var (fx, fz) = BuildGrid.Forward(quarter);
        if (part.Slot == BuildCatalog.SlotPath || (part.Slot == BuildCatalog.SlotDeco && part.Mount == BuildCatalog.MountTop)) return (Grid.World(2 * cx, 2 * cz, h), quarter * 90f);
        if (part.Slot == BuildCatalog.SlotFence) return (Grid.World(2 * cx + fx, 2 * cz + fz, h), quarter * 90f);
        if (!BuildCatalog.RoofLike(part.Slot)) return null;
        var wall = Mathf.RoundToInt((t.F("build.wall_height_m") + t.F("build.place.floor_thickness_m")) / Grid.Step);
        return (Grid.World(2 * cx, 2 * cz, h + wall), quarter * 90f);
    }

    // ------------------------------------------------------------------ Bedienen

    /// <summary>Host: eine Alarmglocke wurde gelaeutet (alle Peers, Ort der Glocke).</summary>
    public event System.Action<Vector3>? BellRung;

    /// <summary>Lokaler Spieler bedient ein Teil (Tuer oeffnen und schliessen, Glocke laeuten).</summary>
    public void RequestUse(int uid)
    {
        if (NetSession.Instance.IsHost) Use(Multiplayer.GetUniqueId(), uid);
        else RpcId(MultiplayerPeer.TargetPeerServer, MethodName.UseRequest, uid);
    }

    [Rpc(MultiplayerApi.RpcMode.AnyPeer, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void UseRequest(int uid)
    {
        if (NetSession.Instance.IsHost) Use(Multiplayer.GetRemoteSenderId(), uid);
    }

    private void Use(long peer, int uid)
    {
        if (NodeOf(uid) is not { } node || !CanUse(peer, uid, node.Function)) return;
        switch (node.Function)
        {
            case FurnitureUse.Door:
                PublishFlag(uid, node.Closed ? PartFlag.Open : PartFlag.Closed);
                GD.Print($"[Bau] Peer {peer} {(node.Closed ? "schliesst" : "oeffnet")} {node.Data.Id} (Teil {uid})");
                break;
            case FurnitureUse.Garden: Harvest(peer, node.Data); break;
            case FurnitureUse.Coop: CollectEggs(peer, node.Data); break;
            case FurnitureUse.Radio:
                var station = FurnitureRules.NextStation(node.Data.Flag, GameData.Tuning.Count("audio.sources.table_radio.stations"));
                PublishFlag(uid, station);
                GD.Print($"[Bau] Peer {peer} schaltet das Radio auf {station} (Teil {uid})");
                break;
            case FurnitureUse.Photo:
                var album = Photo.PhotoService.Current?.Album ?? System.Array.Empty<int>();
                if (album.Count == 0 && node.Data.Flag == 0)
                {
                    _inventory.Tell(peer, "HUD_PHOTO_NONE");
                    break;
                }
                var photo = Photo.PhotoRules.Next(node.Data.Flag, album);
                PublishFlag(uid, photo);
                GD.Print($"[Foto] Peer {peer} haengt Foto {photo} in den Rahmen (Teil {uid})");
                break;
            case FurnitureUse.Mail when node.MailNow > 0:
                var letter = node.Data.Flag;
                PublishFlag(uid, letter + 1);
                GD.Print($"[Post] Peer {peer} oeffnet Brief {letter} (Teil {uid})");
                if (peer == Multiplayer.GetUniqueId()) ShowLetter(uid, letter);
                else RpcId(peer, MethodName.ShowLetter, uid, letter);
                break;
            case FurnitureUse.Bell:
                GD.Print($"[Bau] Peer {peer} laeutet die Glocke (Teil {uid})");
                ApplyBell(uid, peer);
                if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyBell, uid, peer);
                break;
        }
    }

    /// <summary>Ein Brief wird hier gelesen: laufende Nummer (<c>world.json</c> → <c>letters</c>) und Ort des Kastens.</summary>
    public event System.Action<int, Vector3>? LetterOpened;

    /// <summary>Brief zeigen, nur fuer den, der ihn geoeffnet hat (Host an ihn; alte Briefe blaettert jeder selbst).</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    public void ShowLetter(int uid, int index)
    {
        if (!_pieces.TryGetValue(uid, out var piece)) return;
        Audio.AudioService.Current?.PlayWorld("page", piece.Pos + Vector3.Up);
        LetterOpened?.Invoke(index, piece.Pos);
    }

    /// <summary>Host: eigenen Stand eines Teils setzen und verteilen.</summary>
    private void PublishFlag(int uid, int flag)
    {
        ApplyFlag(uid, flag);
        if (!NetSession.Instance.IsSolo) Rpc(MethodName.ApplyFlag, uid, flag);
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyFlag(int uid, int flag)
    {
        if (!_pieces.TryGetValue(uid, out var piece)) return;
        _pieces[uid] = piece with { Flag = flag };
        if (_nodes.TryGetValue(uid, out var node)) node.SetFlag(flag);
        if (node?.Function == FurnitureUse.Door) Act(BuildAct.Moved, piece.Id, uid, piece.Pos);
        Changed?.Invoke();
    }

    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void ApplyBell(int uid, long peer)
    {
        if (!_pieces.TryGetValue(uid, out var piece)) return;
        BellRung?.Invoke(piece.Pos);
        if (LocalPlayer is not { } me || !GameData.Db.PartById.TryGetValue(piece.Id, out var part)) return;
        var radius = part.Effects?.TryGetValue("coop_ping_radius_m", out var value) == true ? value.GetSingle() : 0f;
        if (me.GlobalPosition.DistanceTo(piece.Pos) <= radius)
            _inventory.ShowLocal(string.Format(Tr("HUD_BELL"), PlayerOf(peer)?.DisplayName ?? ""));
    }

    // ------------------------------------------------------------------ Leiter

    private readonly HashSet<int> _ladders = new();

    /// <summary>
    /// Steht der Punkt (Fuesse) an einer gesetzten Leiter? Rueckgabe = Richtung zur Leiter (waagrecht) und Fusshoehe samt Laenge.
    /// </summary>
    public (Vector3 Toward, float Bottom, float Top)? LadderAt(Vector3 feet)
    {
        if (_ladders.Count == 0) return null;
        var t = GameData.Tuning;
        var ladder = BuildShapes.LadderOf(t);
        foreach (var uid in _ladders)
        {
            if (!_pieces.TryGetValue(uid, out var piece)) continue;
            var turn = new Basis(Vector3.Up, Mathf.DegToRad(piece.YawDeg));
            var local = turn.Inverse() * (feet - piece.Pos);
            if (LadderRules.Holds(ladder, local, t.F("build.ladder.reach_up_m"), t.F("build.ladder.reach_down_m"))) return (-turn.Z, piece.Pos.Y, piece.Pos.Y + ladder.Height);
        }
        return null;
    }
}

/// <summary>Klettern als reine Regel (im Selbsttest geprueft).</summary>
public static class LadderRules
{
    /// <summary>Ist der Punkt (Fuesse, im Koordinatensystem der Leiter) im Kletterbereich?</summary>
    public static bool Holds(BuildLadder ladder, Vector3 local, float reachUp, float reachDown) =>
        Mathf.Abs(local.X) <= ladder.HalfWidth && local.Z >= -ladder.Depth * 0.25f && local.Z <= ladder.Depth && local.Y >= -reachDown && local.Y <= ladder.Height + reachUp;

    /// <summary>
    /// Senkrechtes Tempo auf der Leiter: auf sie zu = hoch, von ihr weg = hinunter, sonst festhalten. Am Boden von der Leiter weg:
    /// null (normal gehen).
    /// </summary>
    public static float? Speed(Vector3 wish, Vector3 toward, bool onFloor, float climb)
    {
        var push = wish.LengthSquared() < 0.0001f ? 0f : wish.Normalized().Dot(toward);
        if (push > 0.3f) return climb;
        if (push < -0.3f) return onFloor ? null : -climb;
        return onFloor ? null : 0f;
    }
}
