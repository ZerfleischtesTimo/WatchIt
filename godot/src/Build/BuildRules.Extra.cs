using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>Werte von <see cref="Placed.Flag"/>.</summary>
public static class PartFlag
{
    /// <summary>Tuer, Tor, Falltuer: offen (auch alle Staende von frueher) bzw. zu.</summary>
    public const int Open = 0, Closed = 1;
}

/// <summary>
/// Regeln fuer Daecher, Zaeune, Wege und Anbauteile, als reine Funktionen (im Selbsttest geprueft).
/// <list type="bullet">
/// <item>Dach: Mitte auf einer Zellmitte, <c>footprint</c> Zellen gross, Lage = Oberkante der Dachplatte auf den Wandkronen. Eine Zelle
/// braucht eine Wandkrone unter einer Kante oder ein Dach bzw. einen Boden daneben; ein grosses Dach Auflage an zwei Seiten.</item>
/// <item>Zaun (Kante) und Weg (Zelle): direkt im Gelaende, nicht steiler als <c>build.ground.max_slope</c>, frei von anderem.</item>
/// <item>Anbauteil <c>edge</c>: an einer Wand oder einem Gelaender derselben Kante. <c>top</c>: auf etwas Festem, darueber offener Himmel.</item>
/// </list>
/// </summary>
public static partial class BuildRules
{
    public const string BadRoof = "BUILD_BAD_SUPPORT_ROOF", BadRoofWide = "BUILD_BAD_SUPPORT_ROOF_WIDE", BadTerrain = "BUILD_BAD_TERRAIN",
        BadSteep = "BUILD_BAD_STEEP", BadMount = "BUILD_BAD_MOUNT", BadSky = "BUILD_BAD_SKY", BadTree = "BUILD_BAD_TREE", BadRock = "BUILD_BAD_ROCK", BadGround = "BUILD_BAD_GROUND", BadBlocked = "BUILD_BAD_BLOCKED";

    /// <summary>Hoehe des Gelaendes an einer Stelle (Welt x, z).</summary>
    public delegate float Height(float x, float z);

    /// <summary>Ausdehnung eines Dachs in Zellen entlang X und Z, nach seiner Drehung.</summary>
    public static (int X, int Z) RoofSize(BuildPartDef part, int quarter)
    {
        var f = part.Footprint is { Length: > 1 } fp ? (fp[0], fp[1]) : (1, 1);
        return (quarter & 1) == 0 ? f : (f.Item2, f.Item1);
    }

    /// <summary>Zellen (Rasterschluessel), die ein Teil auf seiner Hoehe bedeckt: Boden eine, Dach seine Grundflaeche, alles andere keine.</summary>
    public static IEnumerable<(int X2, int Z2, int H)> CoveredCells(BuildPartDef part, (int X2, int Z2, int H) key, int quarter)
    {
        if (BuildCatalog.FloorLike(part.Slot)) yield return key;
        if (!BuildCatalog.RoofLike(part.Slot)) yield break;
        var (nx, nz) = RoofSize(part, quarter);
        for (var x = -(nx / 2); x <= nx / 2; x++)
        for (var z = -(nz / 2); z <= nz / 2; z++)
            yield return (key.X2 + 2 * x, key.Z2 + 2 * z, key.H);
    }

    /// <summary>
    /// Hoehenstufe fuer einen Boden in der Zelle <paramref name="cell"/>: die eines Bodens gleich daneben, wenn sie hoechstens
    /// <paramref name="steps"/> Stufen neben <paramref name="h"/> liegt (die naechste gewinnt, bei Gleichstand die hoehere). Sonst <paramref name="h"/>.
    /// </summary>
    public static int JoinFloor(GameDb db, BuildGrid g, (int X2, int Z2) cell, int h, int steps, IEnumerable<Placed> pieces) =>
        JoinLevel(db, g, Sides.Select(s => (cell.X2 + 2 * s.X, cell.Z2 + 2 * s.Z)).ToArray(), h, steps, pieces);

    /// <summary>Wie <see cref="JoinFloor"/>, fuer ein Kantenteil (Wand, Gelaender, Treppe): es richtet sich nach den Boeden beidseits der Kante.</summary>
    public static int JoinEdge(GameDb db, BuildGrid g, (int X2, int Z2) edge, int h, int steps, IEnumerable<Placed> pieces)
    {
        var (ax, az) = (edge.X2 & 1) != 0 ? (1, 0) : (0, 1);
        return JoinLevel(db, g, new[] { (edge.X2 - ax, edge.Z2 - az), (edge.X2 + ax, edge.Z2 + az) }, h, steps, pieces);
    }

    private static int JoinLevel(GameDb db, BuildGrid g, (int X2, int Z2)[] cells, int h, int steps, IEnumerable<Placed> pieces)
    {
        int? best = null;
        foreach (var p in pieces)
        {
            if (!db.PartById.TryGetValue(p.Id, out var part) || !BuildCatalog.FloorLike(part.Slot)) continue;
            var key = g.Key(p.Pos);
            var off = Math.Abs(key.H - h);
            if (off > steps || !cells.Contains((key.X2, key.Z2))) continue;
            if (best is not { } b || off < Math.Abs(b - h) || (off == Math.Abs(b - h) && key.H > b)) best = key.H;
        }
        return best ?? h;
    }

    /// <summary>
    /// Naechste freie Aussenkante eines Bodens zum angeschauten Punkt, fuer Waende und Gelaender (<c>build.place.edge_snap_*</c>). Quarter = Richtung nach aussen.
    /// </summary>
    /// <param name="view">Waagrechte Blickrichtung (Laenge 1); die Kante dorthin bekommt einen kleinen Vorsprung.</param>
    /// <param name="snap">X = Abstand waagrecht, Y = senkrecht, Z = Vorsprung in Blickrichtung (Meter).</param>
    /// <param name="line">Beim Ziehen einer Reihe: nur Kanten in dieser Richtung.</param>
    public static (int X2, int Z2, int H, int Quarter)? SnapEdge(GameDb db, BuildGrid g, Vector3 point, Vector3 view, IEnumerable<Placed> pieces, Vector3 snap, int? line = null)
    {
        var (floors, taken) = (new HashSet<(int X2, int Z2, int H)>(), new HashSet<(int, int, int)>());
        var near = snap.X + 2f * g.Cell;
        foreach (var p in pieces)
        {
            if (Math.Abs(p.Pos.X - point.X) > near || Math.Abs(p.Pos.Z - point.Z) > near || Math.Abs(p.Pos.Y - point.Y) > snap.Y + g.Step || !db.PartById.TryGetValue(p.Id, out var part)) continue;
            if (BuildCatalog.FloorLike(part.Slot)) floors.Add(g.Key(p.Pos));
            else if (EdgeClass(part.Slot)) taken.Add(g.Key(p.Pos));
        }
        ((int, int, int, int) Edge, float Score)? best = null;
        foreach (var (x2, z2, h) in floors.OrderBy(f => f))
            for (var quarter = 0; quarter < 4; quarter++)
            {
                if (line is { } l && (l - quarter) % 2 != 0) continue;
                var (dx, dz) = BuildGrid.Forward(quarter);
                if (floors.Contains((x2 + 2 * dx, z2 + 2 * dz, h)) || taken.Contains((x2 + dx, z2 + dz, h))) continue;
                var away = point - g.World(x2 + dx, z2 + dz, h);
                var half = g.Cell / 2f;
                // Abstand zur Kante als Strecke von einer Zelle Laenge
                var (along, across) = dx != 0 ? (away.Z, away.X) : (away.X, away.Z);
                var gap = new Vector2(Math.Max(0f, Math.Abs(along) - half), across).Length();
                if (gap > snap.X || Math.Abs(away.Y) > snap.Y) continue;
                var score = gap - snap.Z * (view.X * dx + view.Z * dz);
                if (best is null || score < best.Value.Score - 0.0001f) best = ((x2 + dx, z2 + dz, h, quarter), score);
            }
        return best?.Edge;
    }

    private static bool Covers(BuildPartDef part, (int X2, int Z2, int H) key, int quarter, (int X2, int Z2, int H) cell)
    {
        if (key.H != cell.H) return false;
        if (BuildCatalog.FloorLike(part.Slot)) return key == cell;
        if (!BuildCatalog.RoofLike(part.Slot)) return false;
        var (nx, nz) = RoofSize(part, quarter);
        return Math.Abs(cell.X2 - key.X2) <= nx - 1 && Math.Abs(cell.Z2 - key.Z2) <= nz - 1;
    }

    /// <summary>Steht auf dieser Kante ein Zaun (Hoehe folgt dem Gelaende, darum zwei Stufen Spielraum)?</summary>
    private static bool FenceAt(IEnumerable<(BuildPartDef Part, (int X2, int Z2, int H) Key, int Quarter)> all, (int X2, int Z2, int H) key) =>
        all.Any(p => p.Part.Slot == BuildCatalog.SlotFence && p.Key.X2 == key.X2 && p.Key.Z2 == key.Z2 && Math.Abs(p.Key.H - key.H) <= 2);

    /// <summary>Hoehe (Welt) der Decke ueber einem gesetzten Wandteil: Krone plus Bodenstaerke.</summary>
    public static float CrownY(Tuning t, Placed wall, BuildPartDef part) => wall.Pos.Y + WallHeight(t, part) + t.F("build.place.floor_thickness_m");

    /// <summary>Seiten (0 bis 3) eines Dachfelds, an denen eine Wandkrone unter dem Rand liegt.</summary>
    private static int RoofSides((int X2, int Z2, int H) key, (int X, int Z) size, IEnumerable<(int X2, int Z2, int Top)> walls)
    {
        var sides = 0;
        foreach (var w in walls)
        {
            if (w.Top != key.H) continue;
            var (dx, dz) = (w.X2 - key.X2, w.Z2 - key.Z2);
            if (Math.Abs(dz) == size.Z && Math.Abs(dx) < size.X) sides |= dz < 0 ? 1 : 2;
            else if (Math.Abs(dx) == size.X && Math.Abs(dz) < size.Z) sides |= dx < 0 ? 4 : 8;
        }
        return sides;
    }

    /// <summary>
    /// Gehoert ein Feld zur Reihe, die bei <paramref name="start"/> begann (Maustaste gehalten)? Kantenteile laufen auf derselben Linie
    /// (<paramref name="quarter"/> = Drehung), Boeden und Daecher auf derselben Hoehe, Zaun und Weg folgen dem Gelaende.
    /// </summary>
    public static bool InRow(BuildPartDef part, (int X2, int Z2, int H) start, (int X2, int Z2, int H) key, int quarter)
    {
        if (!BuildCatalog.GroundLike(part.Slot) && key.H != start.H) return false;
        if (!EdgeClass(part.Slot) && part.Slot != BuildCatalog.SlotFence) return true;
        return (quarter & 1) == 0 ? key.Z2 == start.Z2 && (key.X2 & 1) == (start.X2 & 1) : key.X2 == start.X2 && (key.Z2 & 1) == (start.Z2 & 1);
    }

    private static int Bits(int v) => System.Numerics.BitOperations.PopCount((uint)v);

    /// <summary>Zellen auf den vier Seiten ausserhalb eines Dachfelds, mit dem Bit ihrer Seite.</summary>
    private static IEnumerable<((int X2, int Z2, int H) Cell, int Side)> Around((int X2, int Z2, int H) key, (int X, int Z) size)
    {
        for (var x = -(size.X / 2); x <= size.X / 2; x++)
        {
            yield return ((key.X2 + 2 * x, key.Z2 - size.Z - 1, key.H), 1);
            yield return ((key.X2 + 2 * x, key.Z2 + size.Z + 1, key.H), 2);
        }
        for (var z = -(size.Z / 2); z <= size.Z / 2; z++)
        {
            yield return ((key.X2 - size.X - 1, key.Z2 + 2 * z, key.H), 4);
            yield return ((key.X2 + size.X + 1, key.Z2 + 2 * z, key.H), 8);
        }
    }

    /// <summary>
    /// Statik eines Dachs: Zellen bis zur naechsten Auflage (0 = liegt auf Wandkronen), null = keine. Grosse Daecher brauchen
    /// zwei Seiten (Wandkronen oder tragende Nachbarn), sie kragen nie allein aus.
    /// </summary>
    private static int? RoofReach(BuildPartDef part, (int X2, int Z2, int H) key, int quarter, IEnumerable<(int X2, int Z2, int Top)> walls,
        IReadOnlyDictionary<(int, int, int), List<int>> floorAt, IReadOnlyDictionary<int, int> reach, int self)
    {
        var size = RoofSize(part, quarter);
        var need = size is (1, 1) ? 1 : 2;
        var sides = RoofSides(key, size, walls);
        if (Bits(sides) >= need) return 0;
        var best = int.MaxValue;
        foreach (var (cell, side) in Around(key, size))
            if (floorAt.TryGetValue(cell, out var near))
                foreach (var n in near)
                    if (n != self && reach.TryGetValue(n, out var r))
                    {
                        sides |= side;
                        best = Math.Min(best, r + 1);
                    }
        return Bits(sides) >= need && best < int.MaxValue ? best : null;
    }

    /// <summary>Haelt etwas Tragendes dieses Anbauteil: Wand oder Gelaender derselben Kante, bzw. ein Dach oder Boden darunter?</summary>
    private static bool DecoHeld(Tuning t, BuildGrid g, Placed piece, BuildPartDef part, (int X2, int Z2, int H) key,
        IEnumerable<(Placed Piece, BuildPartDef Part, (int X2, int Z2, int H) Key)> parts, HashSet<int> ok)
    {
        if (part.Mount == BuildCatalog.MountEdge) return parts.Any(p => EdgeClass(p.Part.Slot) && p.Key == key && ok.Contains(p.Piece.Uid));
        var (cx, cz) = g.CellOf(piece.Pos);
        var slack = t.F("build.place.support_tolerance_m");
        return parts.Any(p => ok.Contains(p.Piece.Uid) && piece.Pos.Y >= p.Piece.Pos.Y - slack && piece.Pos.Y <= p.Piece.Pos.Y + (p.Part.HeightM ?? 0f) + slack &&
                              Covers(p.Part, p.Key, BuildGrid.Quarter(p.Piece.YawDeg), (2 * cx, 2 * cz, p.Key.H)));
    }

    private static string ExtraProblem(GameDb db, Tuning t, BuildGrid g, BuildPartDef part, Vector3 pos, float yawDeg,
        List<(BuildPartDef Part, (int X2, int Z2, int H) Key, int Quarter)> all, Probe probe)
    {
        var key = g.Key(pos);
        var quarter = BuildGrid.Quarter(yawDeg);
        var up = Vector3.Up * t.F("build.place.probe_up_m");
        if (BuildCatalog.RoofLike(part.Slot))
        {
            if (!BuildGrid.IsCell(key.X2, key.Z2)) return BadGrid;
            var size = RoofSize(part, quarter);
            foreach (var cell in CoveredCells(part, key, quarter))
            {
                if (all.Any(p => Covers(p.Part, p.Key, p.Quarter, cell))) return BadOccupied;
                // Fremde Geometrie (Turm) auf dieser Hoehe
                var at = g.World(cell.X2, cell.Z2, cell.H) with { Y = pos.Y };
                if (probe(at + up, up.Y - t.F("build.place.occupied_tolerance_m")) is not null) return BadOccupied;
            }
            var walls = all.Where(p => p.Part.Slot == BuildCatalog.SlotWall)
                .Select(p => (p.Key.X2, p.Key.Z2, g.HeightIndex(g.World(0, 0, p.Key.H).Y + WallHeight(t, p.Part) + t.F("build.place.floor_thickness_m"))));
            var sides = RoofSides(key, size, walls);
            foreach (var (cell, side) in Around(key, size))
                if ((sides & side) == 0 && all.Any(p => Covers(p.Part, p.Key, p.Quarter, cell))) sides |= side;
            var single = size is (1, 1);
            return Bits(sides) >= (single ? 1 : 2) ? "" : single ? BadRoof : BadRoofWide;
        }
        if (part.Slot != BuildCatalog.SlotDeco) return BuildCatalog.LockLater;
        if (part.Mount == BuildCatalog.MountEdge)
        {
            if (!BuildGrid.IsEdge(key.X2, key.Z2)) return BadGrid;
            if (!all.Any(p => EdgeClass(p.Part.Slot) && p.Key == key)) return BadMount;
            return all.Any(p => p.Part.Slot == BuildCatalog.SlotDeco && p.Part.Mount == BuildCatalog.MountEdge && p.Key == key && p.Quarter == quarter) ? BadOccupied : "";
        }
        // Steht frei: fester Grund genau darunter, kein zweites in derselben Zelle. Den Himmel prueft der Dienst (Strahl nach oben).
        if (probe(pos + up, up.Y + t.F("build.place.support_tolerance_m")) is null) return BadGround;
        var c = g.CellOf(pos);
        return all.Any(p => p.Part.Slot == BuildCatalog.SlotDeco && p.Part.Mount == BuildCatalog.MountTop && Math.Abs(p.Key.H - key.H) <= 1 &&
                            g.CellOf(g.World(p.Key.X2, p.Key.Z2, p.Key.H)) == c) ? BadOccupied : "";
    }

    /// <summary>
    /// Zaun und Weg: Lage im Gelaende. <paramref name="probe"/> findet, was ueber dem Gelaende steht (Turm, Fels, Bauteil).
    /// </summary>
    public static string GroundProblem(GameDb db, Tuning t, BuildGrid g, BuildPartDef part, Vector3 pos, float yawDeg,
        IEnumerable<Placed> pieces, Height height, Probe probe)
    {
        var key = g.Key(pos);
        var fence = part.Slot == BuildCatalog.SlotFence;
        if (fence ? !BuildGrid.IsEdge(key.X2, key.Z2) : !BuildGrid.IsCell(key.X2, key.Z2)) return BadGrid;
        var near = pieces.Where(p => db.PartById.ContainsKey(p.Id)).Select(p => (Part: db.PartById[p.Id], Key: g.Key(p.Pos)))
            .Where(p => p.Key.X2 == key.X2 && p.Key.Z2 == key.Z2 && Math.Abs(p.Key.H - key.H) <= 2);
        if (near.Any(p => fence ? p.Part.Slot == BuildCatalog.SlotFence || EdgeClass(p.Part.Slot) : p.Part.Slot == BuildCatalog.SlotPath)) return BadOccupied;
        var ground = height(pos.X, pos.Z);
        if (Mathf.Abs(pos.Y - ground) > t.F("build.place.support_tolerance_m")) return BadTerrain;
        var (sx, sz) = Slope(g.Cell, pos, yawDeg, height);
        if (Mathf.Abs(sx) > t.F("build.ground.max_slope") || (!fence && Mathf.Abs(sz) > t.F("build.ground.max_slope"))) return BadSteep;
        var clear = t.F("build.ground.clear_m");
        var side = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg)).X * (g.Cell / 4f);
        foreach (var p in new[] { pos, pos - side, pos + side })
            if (probe(p with { Y = height(p.X, p.Z) + clear }, clear - t.F("build.place.support_tolerance_m")) is not null) return BadBlocked;
        return "";
    }

    /// <summary>Neigung des Gelaendes entlang der lokalen X- und Z-Achse eines Teils (Meter Hoehe je Meter), ueber eine Zelle gemessen.</summary>
    public static (float X, float Z) Slope(float cell, Vector3 pos, float yawDeg, Height height)
    {
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(yawDeg));
        float Along(Vector3 axis) => (height(pos.X + axis.X * cell / 2f, pos.Z + axis.Z * cell / 2f) - height(pos.X - axis.X * cell / 2f, pos.Z - axis.Z * cell / 2f)) / cell;
        return (Along(turn.X), Along(turn.Z));
    }

    /// <summary>Scherung, die ein Teil der Neigung folgen laesst: Pfosten bleiben senkrecht, Laengsteile laufen mit dem Boden.</summary>
    public static Basis Shear((float X, float Z) slope) => new(new Vector3(1f, slope.X, 0f), Vector3.Up, new Vector3(0f, slope.Z, 1f));
}
