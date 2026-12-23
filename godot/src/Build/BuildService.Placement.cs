using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Bauplanphase des lokalen Spielers: Vorschau vor dem Spieler (gruen = geht, rot = geht nicht), Mausrad oder die Taste
/// <c>rotate</c> dreht, Linksklick setzt, Rechtsklick oder Pause bricht ab. Dazu Abbauen (Taste <c>dismantle</c> halten) und der Test-Bot.
/// <para><b>Moebel</b> baut <c>dismantle</c> halten nicht sofort ab, sondern hebt sie auf (<see cref="BeginMove"/>): So traegt man Ofen, Bett
/// oder Lagerkiste ohne Kosten und ohne Platz im Rucksack in den Turm. Getragen: Linksklick stellt hin, Rechtsklick stellt zurueck,
/// <c>dismantle</c> zerlegt das Moebel an seinem alten Ort (Material zurueck; der Host prueft Reichweite und Platz wie immer).</para>
/// <para>Wohin die Vorschau zeigt:</para>
/// <list type="bullet">
/// <item>Moebel: Treffer des Blickstrahls auf einer Flaeche, die nach oben zeigt; xz auf <c>build.furniture_snap_m</c> gerundet.</item>
/// <item>Boden: auf Gelaende oder fremder Geometrie die Hoehenstufe auf oder ueber dem Treffer; an einer gebauten Wand deren Oberkante
/// (Decke); ohne Treffer die Hoehe, auf der man steht. Ist die Zelle belegt, rueckt die Vorschau in Blickrichtung weiter (Plattform verlaengern).</item>
/// <item>Wand, Gelaender: die Kante der angeschauten Zelle, die in Blickrichtung liegt (Drehen waehlt eine andere Kante).</item>
/// <item>Tuer, Fenster: wie die Wand; steht dort ein passender Rahmen, uebernimmt der Einsatz dessen Drehung.</item>
/// <item>Treppe: Antritt an der nahen Kante der angeschauten Zelle, Lauf in Blickrichtung.</item>
/// </list>
/// </summary>
public partial class BuildService
{
    private const float UpNormal = 0.7f;
    /// <summary>So weit rueckt der Trefferpunkt vom Treffer weg, damit die richtige Zelle gewinnt (m).</summary>
    private const float Nudge = 0.05f;
    private const int ExtendSteps = 3;

    private World.TerrainSampler? _terrain;
    private BuildEntry? _ghostEntry;
    private Node3D? _ghost;
    private StandardMaterial3D? _ghostMaterial;
    private int _movedUid, _yawSteps;
    private Vector3 _ghostPos;
    private float _ghostYaw;
    private string _ghostProblem = "", _missingText = "";
    private bool _ghostValid;

    private BuiltPiece? _dismantleTarget;
    private float _dismantleHeld;
    private bool _dismantleFired;

    /// <summary>Der lokale Spieler ist in der Bauplanphase (Klicks und Mausrad gehoeren dann ihr).</summary>
    public bool Placing => _ghostEntry is not null;
    /// <summary>Was gerade gesetzt oder getragen wird.</summary>
    public BuildEntry? PlacingEntry => _ghostEntry;
    /// <summary>Die Vorschau ist gruen: Klick setzt.</summary>
    public bool PlacingOk => Placing && _ghostValid;
    /// <summary>Uebersetzter Grund, warum die Vorschau rot ist (Hindernis oder fehlendes Material); leer = gruen. Fuers HUD.</summary>
    public string PlacingProblem => !Placing || _ghostValid ? "" : _ghostSettled ? "" : _ghostProblem.Length > 0 ? Tr(_ghostProblem) : _missingText;

    /// <summary>An der Stelle steht schon genau dieses Teil (meist eben gesetzt): weder rote Vorschau noch Meldung.</summary>
    private bool _ghostSettled;
    /// <summary>Fortschritt beim Abbauen (0 bis 1) und das Teil dazu. Fuers HUD.</summary>
    public float DismantleProgress { get; private set; }
    public BuiltPiece? DismantleTarget => _dismantleTarget;

    // ------------------------------------------------------------------ Beginnen, beenden

    /// <summary>Auswahl im Baumenue: Bauplanphase fuer ein Moebel oder Bauteil beginnen. Gesperrtes sagt nur, warum nicht.</summary>
    public bool BeginPlace(string id)
    {
        if (BuildCatalog.Find(_entries, id) is not { } entry) return false;
        if (BuildCatalog.LockOf(GameData.Db, entry, Context()) is { Locked: true } block)
        {
            _inventory.ShowLocal(LockText(block));
            return false;
        }
        EndPlacement(restore: true);
        StartGhost(entry, 0);
        return true;
    }

    /// <summary>Moebel aufheben: es geht ohne Kosten wieder in die Bauplanphase. Abbruch stellt es an den alten Ort zurueck.</summary>
    public void BeginMove(int uid)
    {
        if (!_pieces.TryGetValue(uid, out var piece) || BuildCatalog.Find(_entries, piece.Id) is not { Kind: BuildKind.Furniture } entry) return;
        EndPlacement(restore: true);
        var riders = Riders(uid);
        if (_nodes.TryGetValue(uid, out var node)) node.SetCarried(true);
        StartGhost(entry, uid);
        CarryRiders(piece, riders);
        _inventory.ShowLocal(string.Format(Tr("HUD_BUILD_CARRY"), Tr(entry.NameKey), KeyName(InputSetup.Dismantle)));
    }

    private void StartGhost(BuildEntry entry, int movedUid)
    {
        var t = GameData.Tuning;
        var db = GameData.Db;
        EndPaint();
        _ghostEntry = entry;
        _movedUid = movedUid;
        _yawSteps = _ghostPaint = 0;
        _cladAt = null;
        _ghostCladding = "";
        _ghostProblem = _missingText = "";
        _ghostValid = false;
        _ghostMaterial = BuildVisual.GhostMaterial(t.F("build.place.ghost_alpha"));
        var shape = entry.Kind == BuildKind.Furniture ? BuildShapes.Furniture(t, db.FurnitureById[entry.Id]) : BuildShapes.Part(t, db.PartById[entry.Id]);
        _ghost = BuildVisual.Create(db, t, entry, shape, _ghostMaterial);
        _ghostRoof = null;
        _ghost.Name = "Ghost";
        _ghost.Visible = false;
        AddChild(_ghost);
        Changed?.Invoke();
    }

    /// <summary>Bauplanphase abbrechen (Rechtsklick, Pause, Menue).</summary>
    public void CancelPlace() => EndPlacement(restore: true);

    private void EndPlacement(bool restore)
    {
        if (!Placing) return;
        if (restore && _movedUid != 0 && _nodes.TryGetValue(_movedUid, out var node)) node.SetCarried(false);
        DropRiders();
        _ghost?.QueueFree();
        _ghost = null;
        _ghostEntry = null;
        _movedUid = 0;
        _ghostValid = false;
        StopDrag();
        EndUpgrade();
        Changed?.Invoke();
    }

    // ------------------------------------------------------------------ Eingabe

    public override void _Input(InputEvent e)
    {
        if (Input.MouseMode != Input.MouseModeEnum.Captured) return;
        if (!Busy)
        {
            if (!e.IsActionPressed(InputSetup.BuildAgain) || LocalPlayer is not { NetSeated: false } || World.SleepService.Current?.LocalSleeping == true) return;
            BuildAgain();
            GetViewport().SetInputAsHandled();
            return;
        }
        if (Painting)
        {
            if (PaintInput(e)) GetViewport().SetInputAsHandled();
            return;
        }
        if (e is InputEventMouseButton { Pressed: true } click)
        {
            switch (click.ButtonIndex)
            {
                case MouseButton.Left: Confirm(); break;
                case MouseButton.Right: CancelPlace(); break;
                case MouseButton.WheelUp: _yawSteps++; break;
                case MouseButton.WheelDown: _yawSteps--; break;
                default: return;
            }
        }
        else if (e.IsActionPressed(InputSetup.Rotate)) _yawSteps++;
        // Getragenes Moebel zerlegen: Es bleibt getragen, bis der Host antwortet (ApplyRemove beendet die Bauplanphase; lehnt er ab, sagt er warum).
        else if (_movedUid != 0 && e.IsActionPressed(InputSetup.Dismantle)) RequestDismantle(_movedUid);
        else if (e.IsActionPressed(InputSetup.BuildAgain)) BuildAgain();
        else if (_movedUid == 0 && e.IsActionPressed(InputSetup.BuildUndo)) Undo();
        else if (e.IsActionPressed(InputSetup.Pause)) CancelPlace();
        else return;
        GetViewport().SetInputAsHandled();
    }

    /// <summary>Linksklick: setzen, wenn die Vorschau gruen ist; sonst sagen, was fehlt. Das Teil bleibt in der Hand (mehrere setzen); einmalige Moebel nicht.</summary>
    private void Confirm()
    {
        if (_ghostEntry is not { } entry) return;
        if (!_ghostValid)
        {
            if (PlacingProblem is { Length: > 0 } why) _inventory.ShowLocal(why);
            return;
        }
        if (_movedUid != 0)
        {
            // Das Moebel bleibt versteckt, bis der Host antwortet (ApplyMove); lehnt er ab, kann man weiter zielen oder abbrechen.
            RequestMove(_movedUid, _ghostPos, _ghostYaw);
            return;
        }
        SendPlace(entry);
        StartDrag(entry);
        if (entry.Kind == BuildKind.Furniture && GameData.Db.FurnitureById[entry.Id].Unique) EndPlacement(restore: false);
    }

    // ------------------------------------------------------------------ Vorschau

    public override void _PhysicsProcess(double delta)
    {
        var dt = (float)delta;
        if (CmdArgs.Has("bot")) BotTick(dt);
        UpdateChains(dt);
        UpdateHearths(dt);
        if (LocalPlayer is not { } me) return;
        if (CmdArgs.Has("bot-row")) BotRowTick(me, dt);
        if (Placing) UpdateGhost(me);
        UpdateDrag(dt);
        UpdatePaint(me, dt);
        UpdateDismantle(me, dt);
    }

    private void UpdateGhost(PlayerController me)
    {
        if (_ghostEntry is not { } entry || _ghost is null || _ghostMaterial is null) return;
        // Schlafen oder Ohnmacht beendet die Bauplanphase.
        if (World.SleepService.Current?.LocalSleeping == true)
        {
            CancelPlace();
            return;
        }
        var t = GameData.Tuning;
        EndUpgradeTarget();
        var upgrade = AimUpgrade(me, entry);
        var (pos, yaw, aimed) = upgrade is { } u ? (u.Pos, u.YawDeg, true) : Aim(me, entry);
        // Bauteile: wie der Host sie annimmt (Raster, Hoehe vom Nachbarn uebernommen), damit Vorschau und Ergebnis gleich liegen.
        if (entry.Kind == BuildKind.Part && upgrade is null) (pos, yaw) = Normalize(entry, pos, yaw);
        (_ghostPos, _ghostYaw) = (pos, yaw);
        _ghostProblem = upgrade is { } up ? up.Problem : aimed ? Problem(entry, pos, yaw, _movedUid) : entry.OnWall ? "BUILD_BAD_WALL" : "BUILD_BAD_GROUND";
        var cost = upgrade?.Pay ?? entry.Cost;
        var missing = _movedUid != 0 ? new Dictionary<string, int>() : BuildCatalog.Missing(cost, LocalHave);
        ShowUpgrade(upgrade?.Pay);
        var text = missing.Count > 0 ? string.Format(Tr(StockTooFar(me, cost) ? "HUD_BUILD_FAR" : "HUD_BUILD_MISSING"), MaterialList(missing)) : "";
        // Fehlendes Material meldet sich einmal von selbst, sobald es auffaellt (vor dem Klick, nicht danach).
        if (text.Length > 0 && text != _missingText) _inventory.ShowLocal(text);
        _missingText = text;
        _ghostValid = _ghostProblem.Length == 0 && missing.Count == 0;

        _ghostSettled = _ghostProblem == BuildRules.BadOccupied && SamePieceAt(entry, pos);
        ShowGhostCladding(entry, pos, yaw);
        ShowGhostRoof(entry, pos, yaw);
        _ghost.Visible = !_ghostSettled;
        _ghost.GlobalPosition = pos;
        _ghost.GlobalBasis = new Basis(Vector3.Up, Mathf.DegToRad(yaw)) * (entry.Kind == BuildKind.Part ? ShearOf(new Placed(0, entry.Id, pos, yaw)) : Basis.Identity);
        var color = BuildShapes.Rgb(t.FArr(_ghostValid ? "build.place.ghost_ok" : "build.place.ghost_bad"));
        _ghostMaterial.AlbedoColor = new Color(color, t.F("build.place.ghost_alpha"));
    }

    /// <summary>Im Lager laege genug, aber es gilt hier nicht (ausserhalb der Station).</summary>
    private static bool StockTooFar(PlayerController me, IReadOnlyDictionary<string, int> cost) =>
        Stockpile.Current is { } storage && !Stockpile.OnStation(me.GlobalPosition) && BuildCatalog.Missing(cost, id => storage.Stock.GetValueOrDefault(id)).Count == 0;

    private (Vector3 Pos, float Yaw)? _cladAt;
    private string _ghostCladding = "";

    /// <summary>Vorschau einer Wand mit Oeffnung schon in der Verkleidung der Nachbarn, wie sie nach dem Setzen aussieht.</summary>
    private void ShowGhostCladding(BuildEntry entry, Vector3 pos, float yaw)
    {
        if (entry.Kind != BuildKind.Part || _cladAt == (pos, yaw) || GameData.Db.PartById[entry.Id] is not { Slot: BuildCatalog.SlotWall, Opening: not null } part) return;
        _cladAt = (pos, yaw);
        var cladding = WallCladding.Choose(GameData.Db, Grid, _pieces.Values.Where(p => p.Uid != _movedUid).Append(new Placed(0, entry.Id, pos, yaw))).GetValueOrDefault(0, "");
        if (cladding == _ghostCladding) return;
        _ghostCladding = cladding;
        foreach (var child in _ghost!.GetChildren()) child.QueueFree();
        _ghost.AddChild(BuildVisual.Create(GameData.Db, GameData.Tuning, entry, BuildShapes.Part(GameData.Tuning, part), _ghostMaterial, cladding: cladding));
    }

    /// <summary>Ziel der Vorschau aus dem Blick des Spielers. <c>Aimed</c> falsch = Moebel ohne Flaeche im Blick.</summary>
    private (Vector3 Pos, float YawDeg, bool Aimed) Aim(PlayerController me, BuildEntry entry)
    {
        var t = GameData.Tuning;
        var cam = me.Camera;
        var from = cam.GlobalPosition;
        var dir = -cam.GlobalBasis.Z;
        var flat = new Vector3(dir.X, 0, dir.Z);
        flat = flat.LengthSquared() > 0.0001f ? flat.Normalized() : -me.GlobalBasis.Z;
        var playerYaw = Mathf.RadToDeg(me.Rotation.Y);

        var query = PhysicsRayQueryParameters3D.Create(from, from + dir * t.F("build.place.range_m"), WorldLayer);
        if (_movedUid != 0 && _nodes.TryGetValue(_movedUid, out var carried)) query.Exclude = new Godot.Collections.Array<Rid> { carried.GetRid() };
        var hit = GetWorld3D().DirectSpaceState.IntersectRay(query);
        var hasHit = hit.Count > 0;
        var point = hasHit ? hit["position"].AsVector3() : from + flat * t.F("build.place.distance_m");
        var normal = hasHit ? hit["normal"].AsVector3() : Vector3.Up;
        var piece = hasHit ? hit["collider"].AsGodotObject() as BuiltPiece : null;

        if (entry.Kind == BuildKind.Furniture && GameData.Db.FurnitureById[entry.Id] is { WallMounted: true } hung) return AimWall(hung, hasHit, point, normal, piece, playerYaw);
        if (entry.Kind == BuildKind.Furniture)
        {
            var yaw = BuildCatalog.SnapYaw(playerYaw, t.F("build.furniture_rot_snap_deg")) + _yawSteps * t.F("build.furniture_rot_snap_deg");
            if (!hasHit || normal.Y < UpNormal)
            {
                // An eine Wand oder ins Leere geschaut: auf den Boden davor stellen, um die halbe Tiefe des Moebels zurueckgesetzt.
                var size = GameData.Db.FurnitureById[entry.Id].Footprint is var f ? new Vector3(f[0], 0f, f[1]) : Vector3.Zero;
                var local = new Basis(Vector3.Up, Mathf.DegToRad(yaw)).Inverse() * flat;
                var back = hasHit ? point - flat * (Mathf.Abs(local.X) * size.X / 2f + Mathf.Abs(local.Z) * size.Z / 2f + Nudge) : point;
                if (ProbeDown(back, t.F("build.place.range_m"), _movedUid) is not { } floor) return (point, yaw, false);
                point = back with { Y = floor };
            }
            // Kleinzeug fein, damit es neben den Teller passt
            var foot = GameData.Db.FurnitureById[entry.Id].Footprint;
            var snap = t.F(Mathf.Max(foot[0], foot[1]) <= t.F("build.furniture_small_m") ? "build.furniture_small_snap_m" : "build.furniture_snap_m");
            var at = new Vector3(Mathf.Round(point.X / snap) * snap, point.Y, Mathf.Round(point.Z / snap) * snap);
            // Nach dem Runden noch einmal auf den Grund setzen (Gefaelle, Kante einer Plattform).
            var up = t.F("build.place.probe_up_m");
            if (ProbeDown(at + Vector3.Up * up, 2f * up, _movedUid) is { } y) at.Y = y;
            return (at, yaw, true);
        }

        var db = GameData.Db;
        var part = db.PartById[entry.Id];
        var quarter = _dragging ? _dragQuarter : BuildGrid.Quarter(playerYaw) + _yawSteps;
        _aimQuarter = Mathf.PosMod(quarter, 4);
        var (fx, fz) = BuildGrid.Forward(quarter);
        if (AimExtra(me, part, from, dir, flat, hasHit, point, normal, piece) is { } special) return special;
        var hitPart = piece is not null && db.PartById.TryGetValue(piece.Data.Id, out var found) ? found : null;
        var feet = Grid.HeightIndex(me.GlobalPosition.Y);
        var top = hasHit && normal.Y >= UpNormal;
        int h;
        Vector3 cellPoint;

        if (BuildCatalog.FloorLike(part.Slot))
        {
            if (top)
            {
                // Auf einem gebauten Boden: dessen Hoehe. Auf dem Gelaende: die Stufe klar ueber dem Grund in der Zellmitte.
                // Auf fremder Geometrie (Turmplattform): die naechste Stufe, damit man buendig anbauen kann.
                h = BuildCatalog.FloorLike(hitPart?.Slot) ? Grid.Key(piece!.Data.Pos).H
                    : OnTerrain(point) ? JoinFloor(Grid.CellOf(point), GroundIndex(Grid.CellOf(point)))
                    : Grid.HeightIndex(point.Y);
                cellPoint = point;
            }
            else if (hitPart?.Slot == BuildCatalog.SlotWall)
            {
                // An eine Wand geschaut: Decke auf ihrer Oberkante, ueber der Zelle auf der eigenen Seite.
                h = Grid.HeightIndex(piece!.Data.Pos.Y + BuildRules.WallHeight(t, hitPart) + t.F("build.place.floor_thickness_m"));
                cellPoint = point - flat * Nudge;
            }
            else if (BuildCatalog.FloorLike(hitPart?.Slot))
            {
                h = Grid.Key(piece!.Data.Pos).H; // Kante oder Unterseite eines Bodens: auf seiner Hoehe weiterbauen
                cellPoint = point + flat * Nudge;
            }
            else
            {
                cellPoint = hasHit ? point - flat * Nudge : point;
                var (fcx, fcz) = Grid.CellOf(cellPoint);
                h = FreeLevel(entry, feet, level => Grid.World(2 * fcx, 2 * fcz, level), Mathf.PosMod(quarter, 4) * 90f);
            }
            var (cx, cz) = Grid.CellOf(cellPoint);
            // Belegt? Dann in Blickrichtung weiterruecken, bis eine freie Zelle kommt: so verlaengert man eine Plattform.
            var (lx, lz) = BuildGrid.Forward(BuildGrid.Quarter(playerYaw));
            for (var i = 0; i < ExtendSteps && !_dragging && FloorTaken(cx, cz, h); i++) (cx, cz) = (cx + lx, cz + lz);
            return (Grid.World(2 * cx, 2 * cz, h), Mathf.PosMod(quarter, 4) * 90f, true);
        }

        // Kantenteile: Wand, Gelaender, Einsatz, Treppe
        cellPoint = hasHit && !top ? point - flat * Nudge : point;
        var cell = Grid.CellOf(cellPoint);
        // Wand und Gelaender: neben einem Boden an dessen naechste freie Aussenkante, egal wie man steht (R schaltet es aus).
        if (part.Slot is BuildCatalog.SlotWall or BuildCatalog.SlotRailing && hasHit && hitPart?.Slot is not (BuildCatalog.SlotWall or BuildCatalog.SlotRailing) && _yawSteps % 4 == 0 &&
            BuildRules.SnapEdge(db, Grid, point, flat, _pieces.Values, new Vector3(t.F("build.place.edge_snap_m"), t.F("build.place.edge_snap_up_m"), t.F("build.place.edge_snap_view")), _dragging ? _dragQuarter : null) is { } edge)
        {
            if (!_dragging) _aimQuarter = edge.Quarter;
            return (Grid.World(edge.X2, edge.Z2, edge.H), edge.Quarter * 90f, true);
        }
        // Treppe: Antritt an der nahen Kante; alles andere an der Kante in Blickrichtung.
        var side = part.Slot == BuildCatalog.SlotStair && part.Shape != "ladder" ? -1 : 1;
        var yawDeg = Mathf.PosMod(quarter, 4) * 90f;
        if (top) h = BuildCatalog.FloorLike(hitPart?.Slot) ? Grid.Key(piece!.Data.Pos).H : Grid.HeightIndex(point.Y);
        else if (hitPart is not null) h = Grid.Key(piece!.Data.Pos).H;
        else h = FreeLevel(entry, feet, level => Grid.World(2 * cell.X + side * fx, 2 * cell.Z + side * fz, level), yawDeg);
        // Steht an der Kante ein Boden auf aehnlicher Hoehe, gilt seine Stufe: sonst steckt die Wand eine halbe Stufe im Boden.
        if (hitPart is null) h = BuildRules.JoinEdge(db, Grid, (2 * cell.X + side * fx, 2 * cell.Z + side * fz), h, t.I("build.place.join_steps"), _pieces.Values);
        var pos = Grid.World(2 * cell.X + side * fx, 2 * cell.Z + side * fz, h);
        if (part.Slot == BuildCatalog.SlotInsert)
        {
            // Direkt auf einen passenden Rahmen geschaut: dessen Kante, egal wie man steht.
            if (hitPart?.Slot == BuildCatalog.SlotWall && hitPart.Opening is { } o && o == part.Fits) pos = piece!.Data.Pos;
            if (BuildRules.FrameFor(db, Grid, part, pos, _pieces.Values) is { } frame) yawDeg = frame.YawDeg;
        }
        return (pos, yawDeg, true);
    }

    /// <summary>
    /// Ins Leere geschaut: Die Hoehenstufe der Fuesse passt nicht immer (wer auf einer Treppe steht, steht zwischen zwei Stufen).
    /// Darum gilt die erste Stufe, auf der das Teil gesetzt werden darf: Fuesse, eine darueber, eine darunter.
    /// </summary>
    private int FreeLevel(BuildEntry entry, int feet, System.Func<int, Vector3> at, float yawDeg)
    {
        foreach (var level in new[] { feet, feet + 1, feet - 1 })
        {
            var (pos, yaw) = Normalize(entry, at(level), yawDeg);
            if (Problem(entry, pos, yaw, _movedUid).Length == 0) return level;
        }
        return feet;
    }

    /// <summary>Liegt der Punkt auf dem Gelaende (und nicht auf dem Turm, einem Fels oder einem Bauteil)?</summary>
    private bool OnTerrain(Vector3 point) =>
        _terrain is not null && Mathf.Abs(_terrain.HeightAt(point.X, point.Z) - point.Y) <= GameData.Tuning.F("build.place.support_tolerance_m");

    /// <summary>Boden neben gebauten Boeden: deren Hoehe, solange dort gesetzt werden darf (der Hang darunter faellt sanft); sonst <paramref name="ground"/>.</summary>
    private int JoinFloor((int X, int Z) cell, int ground)
    {
        var joined = BuildRules.JoinFloor(GameData.Db, Grid, (2 * cell.X, 2 * cell.Z), ground, GameData.Tuning.I("build.place.join_steps"), _pieces.Values);
        if (joined == ground || _ghostEntry is not { } entry) return ground;
        var (pos, yaw) = Normalize(entry, Grid.World(2 * cell.X, 2 * cell.Z, joined), 0f);
        return Problem(entry, pos, yaw, _movedUid) is "" or BuildRules.BadOccupied ? joined : ground;
    }

    /// <summary>Steht genau hier schon dasselbe Teil? Dann zeigt die Vorschau nichts: ein eben gesetztes Teil soll nicht rot aufleuchten.</summary>
    private bool SamePieceAt(BuildEntry entry, Vector3 pos)
    {
        var key = Grid.Key(pos);
        return entry.Kind == BuildKind.Part && _pieces.Values.Any(p => p.Id == entry.Id && Grid.Key(p.Pos) == key);
    }

    /// <summary>Hoehenstufe eines Bodens auf dem Gelaende: klar ueber dem Grund in der Zellmitte (sonst gaelte die Zelle als belegt).</summary>
    private int GroundIndex((int X, int Z) cell)
    {
        var center = Grid.World(2 * cell.X, 2 * cell.Z, 0);
        var ground = _terrain?.HeightAt(center.X, center.Z) ?? center.Y;
        return Grid.HeightIndexAbove(ground, 2f * GameData.Tuning.F("build.place.occupied_tolerance_m"));
    }

    /// <summary>Liegt in dieser Zelle auf dieser Hoehe schon ein Boden (gebaut oder fremde Geometrie)?</summary>
    private bool FloorTaken(int cx, int cz, int h)
    {
        var db = GameData.Db;
        var key = (2 * cx, 2 * cz, h);
        if (_pieces.Values.Any(p => db.PartById.TryGetValue(p.Id, out var part) && BuildCatalog.FloorLike(part.Slot) && Grid.Key(p.Pos) == key)) return true;
        var t = GameData.Tuning;
        var up = t.F("build.place.probe_up_m");
        var at = Grid.World(2 * cx, 2 * cz, h);
        return ProbeDown(at + Vector3.Up * up, up + t.F("build.place.occupied_tolerance_m")) is not null;
    }

    // ------------------------------------------------------------------ Abbauen

    /// <summary>
    /// Der Kasten einer Fensterwand ist voll (man soll nicht durchs Fenster steigen) und liegt darum vor dem Einsatz. Wer in die
    /// Oeffnung schaut, meint aber das Fenster: Liegt der Treffer in der Oeffnung und sitzt dort ein Einsatz, gilt der Einsatz.
    /// </summary>
    public BuiltPiece InsertAt(BuiltPiece hit, Vector3 point)
    {
        var db = GameData.Db;
        if (!db.PartById.TryGetValue(hit.Data.Id, out var wall) || wall.Slot != BuildCatalog.SlotWall) return hit;
        if (BuildShapes.Opening(GameData.Tuning, wall.Opening) is not var (width, height, sill)) return hit;
        var local = hit.GlobalTransform.AffineInverse() * point;
        if (Mathf.Abs(local.X) > width / 2f || local.Y < sill || local.Y > sill + height) return hit;
        var key = Grid.Key(hit.Data.Pos);
        foreach (var piece in _pieces.Values)
            if (db.PartById.TryGetValue(piece.Id, out var part) && part.Slot == BuildCatalog.SlotInsert && part.Fits == wall.Opening &&
                Grid.Key(piece.Pos) == key && _nodes.TryGetValue(piece.Uid, out var node))
                return node;
        return hit;
    }

    /// <summary>
    /// Taste <c>dismantle</c> halten und ein gesetztes Teil anschauen: nach <c>build.place.dismantle_hold_s</c> geht bei Bauteilen die
    /// Anfrage an den Host; Moebel werden aufgehoben (getragen zerlegt dieselbe Taste sie, siehe <see cref="_Input"/>).
    /// </summary>
    private void UpdateDismantle(PlayerController me, float dt)
    {
        var holding = !Busy && !CmdArgs.Has("bot") && Input.MouseMode == Input.MouseModeEnum.Captured && Input.IsActionPressed(InputSetup.Dismantle);
        BuiltPiece? target = null;
        if (holding)
        {
            target = LookedAt(me);
        }
        if (!holding) _dismantleFired = false;
        if (target is null || !ReferenceEquals(target, _dismantleTarget))
        {
            _dismantleTarget = target;
            _dismantleHeld = 0f;
            DismantleProgress = 0f;
            if (target is null) return;
        }
        if (_dismantleFired) return;
        var need = GameData.Tuning.F("build.place.dismantle_hold_s");
        _dismantleHeld += dt;
        DismantleProgress = need > 0f ? Mathf.Clamp(_dismantleHeld / need, 0f, 1f) : 1f;
        if (_dismantleHeld < need) return;
        _dismantleFired = true; // erst loslassen, dann das naechste Teil
        DismantleProgress = 0f;
        if (target.IsFurniture) BeginMove(target.Data.Uid);
        else RequestDismantle(target.Data.Uid);
    }

    // ------------------------------------------------------------------ Test-Bot

    private float _botTime, _botWait;
    private int _botBuildIndex, _botTries, _botCountBefore = -1, _botDismantleTries, _botNodeTries, _botReplaceTries, _botUndoTries;

    /// <summary>
    /// Test-Bot (Startargumente, nur mit <c>--bot</c>):
    /// <c>--bot-build=a,b,c</c> setzt die Teile der Reihe nach <c>build.place.bot_distance_m</c> vor sich (Boden in die Zelle dort,
    /// Kantenteile an deren ferne Kante, Treppe an die nahe); <c>--bot-dismantle</c> baut danach das zuletzt gesetzte Teil ab;
    /// <c>--bot-replace=alt:neu,…</c> wertet danach das zuletzt gesetzte Teil <c>alt</c> auf;
    /// <c>--bot-undo=N</c> nimmt danach N-mal das zuletzt selbst Gesetzte zurueck;
    /// <c>--bot-dismantle-node=Wall3,Win3</c> baut Startteile des Turms ueber ihren Knotennamen ab (der Reihe nach, je Durchgang
    /// alle noch stehenden; der Bot muss in Reichweite stehen); <c>--bot-repair-node=Win1</c> repariert kaputte Startteile ebenso;
    /// <c>--bot-use=&lt;moebel&gt;</c> und <c>--bot-cook=&lt;rezept&gt;</c> benutzen gesetzte Moebel (<see cref="BotUseTick"/>).
    /// </summary>
    private void BotTick(float dt)
    {
        if (LocalPlayer is not { } me) return;
        _botTime += dt;
        _botWait -= dt;
        if (_botWait > 0f || _botTime < 2f) return;
        _botWait = 2f;

        var builds = CmdArgs.Get("bot-build").Split(',', System.StringSplitOptions.RemoveEmptyEntries | System.StringSplitOptions.TrimEntries);
        if (_botBuildIndex < builds.Length)
        {
            // Erfolg = es steht ein Teil mehr als vor dem Versuch; nach drei Versuchen geht es mit dem naechsten weiter.
            if (_botCountBefore >= 0 && (_pieces.Count > _botCountBefore || _botTries >= 3))
            {
                _botBuildIndex++;
                _botTries = 0;
                _botCountBefore = -1;
            }
            if (_botBuildIndex < builds.Length && BuildCatalog.Find(_entries, builds[_botBuildIndex].Split(':')[0]) is { } entry)
            {
                _botCountBefore = _pieces.Count;
                _botTries++;
                var (pos, yaw) = BotTarget(me, entry);
                var color = PaintRules.Find(GameData.Db, builds[_botBuildIndex].Split(':')[^1])?.Index ?? 0;
                RequestPlace(entry.Id, pos, yaw, color); // <id>:<PAINT_KEY> = gleich gestrichen
            }
            else if (_botBuildIndex < builds.Length)
            {
                GD.PushWarning($"[Bau] --bot-build: unbekanntes Teil '{builds[_botBuildIndex]}' uebergangen");
                _botBuildIndex++;
            }
            return;
        }
        if (BotPaintTick()) return;
        if (CmdArgs.Has("bot-undo") && _botUndoTries++ < CmdArgs.Get("bot-undo").ToInt())
        {
            Undo();
            return;
        }
        if (CmdArgs.Has("bot-replace") && _botReplaceTries < 3)
        {
            // Je Paar das zuletzt selbst gesetzte Teil <alt> durch <neu> ersetzen
            foreach (var pair in CmdArgs.Get("bot-replace").Split(',').Select(x => x.Split(':')).Where(x => x.Length == 2))
                if (_pieces.Values.Where(p => p.Tag.Length == 0 && p.Id == pair[0]).OrderBy(p => p.Uid).LastOrDefault() is { } old) RequestReplace(old.Uid, pair[1], old.YawDeg);
            _botReplaceTries++;
            return;
        }
        // Nur selbst Gesetztes: Startteile des Turms (mit Knotennamen) baut --bot-dismantle-node ab.
        // Mit --bot-use / --bot-cook erst einen Takt nach dem ersten Benutzen (so laesst sich «Kiste abbauen, Lager zu voll» pruefen).
        var used = (!CmdArgs.Has("bot-use") && !CmdArgs.Has("bot-cook")) || _botUseTries + _botCookTries > 0;
        BotUseTick();
        if (used && CmdArgs.Has("bot-dismantle") && _botDismantleTries < 3 && _pieces.Values.Where(p => p.Tag.Length == 0).Select(p => p.Uid).DefaultIfEmpty(0).Max() is > 0 and var last)
        {
            _botDismantleTries++;
            RequestDismantle(last);
        }
        if ((CmdArgs.Has("bot-dismantle-node") || CmdArgs.Has("bot-repair-node")) && _botNodeTries < 3)
        {
            _botNodeTries++;
            const System.StringSplitOptions clean = System.StringSplitOptions.RemoveEmptyEntries | System.StringSplitOptions.TrimEntries;
            foreach (var tag in CmdArgs.Get("bot-repair-node").Split(',', clean))
                if (ByTag(tag) is { } broken && PartState.Repairable(broken.State)) RequestRepair(broken.Uid);
            foreach (var tag in CmdArgs.Get("bot-dismantle-node").Split(',', clean))
                if (ByTag(tag) is { } piece) RequestDismantle(piece.Uid);
        }
    }

    /// <summary>Ziel des Test-Bots: die Stelle <c>build.place.bot_distance_m</c> vor dem Spieler, auf dem Grund dort.</summary>
    private (Vector3 Pos, float YawDeg) BotTarget(PlayerController me, BuildEntry entry)
    {
        var t = GameData.Tuning;
        var forward = -me.GlobalBasis.Z;
        var point = me.GlobalPosition + new Vector3(forward.X, 0, forward.Z).Normalized() * t.F("build.place.bot_distance_m");
        var range = t.F("build.place.range_m");
        var playerYaw = Mathf.RadToDeg(me.Rotation.Y);
        if (entry.Kind == BuildKind.Furniture)
        {
            var ground = ProbeDown(point + Vector3.Up * range / 2f, range) ?? me.GlobalPosition.Y;
            return (new Vector3(point.X, ground, point.Z), BuildCatalog.SnapYaw(playerYaw, t.F("build.furniture_rot_snap_deg")));
        }

        var part = GameData.Db.PartById[entry.Id];
        var quarter = BuildGrid.Quarter(playerYaw);
        var (fx, fz) = BuildGrid.Forward(quarter);
        var (cx, cz) = Grid.CellOf(point);
        // Alle Teile eines Laufs auf derselben Hoehenstufe (klar ueber dem Grund in der Zellmitte), damit Wand und Tuer zum Boden passen.
        // Liegt dort schon ein gebauter Boden, gilt dessen Hoehe.
        var center = Grid.World(2 * cx, 2 * cz, 0);
        var floor = _pieces.Values.FirstOrDefault(p => GameData.Db.PartById.TryGetValue(p.Id, out var f) && BuildCatalog.FloorLike(f.Slot) &&
                                                       Grid.Key(p.Pos) is var k && k.X2 == 2 * cx && k.Z2 == 2 * cz);
        var below = ProbeDown(new Vector3(center.X, me.GlobalPosition.Y + range / 2f, center.Z), range, floor?.Uid ?? 0) ?? me.GlobalPosition.Y;
        var h = floor is not null ? Grid.Key(floor.Pos).H : Grid.HeightIndexAbove(below, 2f * t.F("build.place.occupied_tolerance_m"));
        if (BuildCatalog.FloorLike(part.Slot)) return (Grid.World(2 * cx, 2 * cz, h), quarter * 90f);
        if (BotTargetExtra(part, cx, cz, h, quarter) is { } special) return special;
        var side = part.Slot == BuildCatalog.SlotStair && part.Shape != "ladder" ? -1 : 1;
        return (Grid.World(2 * cx + side * fx, 2 * cz + side * fz, h), quarter * 90f);
    }
}
