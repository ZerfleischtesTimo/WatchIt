using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Satteldach aus einzelnen Feldern (<c>shape: pitched</c>): Zusammenhaengende Felder einer Hoehe werden in Rechtecke zerlegt, jedes
/// bekommt einen First entlang seiner laengeren Seite. Daraus folgt je Feld Richtung, Hoehe und was am Rand dazukommt (Traufe, Giebel).
/// Reine Funktion der gesetzten Teile, jeder Peer rechnet selbst; Modelle <c>SM_Bld_Pitch…</c> (tools/blender/assets_roof.py).
/// </summary>
public static class RoofForm
{
    public const string Shape = "pitched";

    /// <summary>
    /// Ein Dachfeld. <see cref="Quarter"/>: dorthin steigt das Dach (<see cref="BuildGrid.Forward"/>), beim Firstfeld quer zum First.
    /// <see cref="Lift"/> = Stufen ueber der Decke. <see cref="Cap"/>: First auf der oberen Kante. Left/Right = Giebel auf dieser Seite, Over… = mit Ueberstand.
    /// Into… = so viele Felder laeuft die Flaeche dort in die Schraege eines groesseren Dachs hinein (Kehle) statt mit einem Giebel zu enden.
    /// </summary>
    public readonly record struct Cell(int Quarter, int Lift, bool Ridge, bool Cap, bool EaveFront, bool EaveBack, bool Left, bool Right, bool OverLeft, bool OverRight, int IntoLeft, int IntoRight, bool Tie, bool Alt, Valley Cut = Valley.None);

    /// <summary>Feld des grossen Dachs, in das ein Anbau laeuft: verdeckt oder an der Kehle geschnitten (Blick bergauf).</summary>
    public enum Valley { None, Hidden, Left, Right, Front, Back, Both }

    public static bool Is(BuildPartDef part) => part.Shape == Shape;

    public static Dictionary<int, Cell> Choose(GameDb db, Tuning t, BuildGrid g, IEnumerable<Placed> pieces)
    {
        var found = new Dictionary<int, Cell>();
        var tiles = new Dictionary<int, Dictionary<(int X, int Z), Placed>>();
        var taken = new HashSet<(int X2, int Z2, int H)>(); // Decken, Boeden, andere Daecher; und Waende auf dieser Hoehe
        foreach (var piece in pieces)
        {
            if (!db.PartById.TryGetValue(piece.Id, out var part)) continue;
            var key = g.Key(piece.Pos);
            if (part.Slot == BuildCatalog.SlotWall)
            {
                // Eine Wand sperrt von ihrem Fuss bis unter ihre Krone; auf der Krone selbst liegt das Dach
                var top = g.HeightIndex(piece.Pos.Y + BuildRules.WallHeight(t, part) + t.F("build.place.floor_thickness_m"));
                for (var y = key.H; y < top; y++) taken.Add(key with { H = y });
            }
            if (!BuildCatalog.FloorLike(part.Slot) && !BuildCatalog.RoofLike(part.Slot)) continue;
            foreach (var cell in BuildRules.CoveredCells(part, key, BuildGrid.Quarter(piece.YawDeg))) taken.Add(cell);
            if (!Is(part) || !BuildGrid.IsCell(key.X2, key.Z2)) continue;
            if (!tiles.TryGetValue(key.H, out var level)) tiles[key.H] = level = new();
            level[(key.X2 / 2, key.Z2 / 2)] = piece;
        }
        foreach (var (h, level) in tiles)
        {
            var left = level.Keys.ToHashSet();
            var done = new Dictionary<(int X, int Z), (int Quarter, int Lift, int Width)>(); // Felder der schon gerechneten, groesseren Rechtecke
            while (left.Count > 0)
            {
                var (x0, z0, x1, z1) = Largest(left);
                for (var x = x0; x <= x1; x++) for (var z = z0; z <= z1; z++) left.Remove((x, z));
                var (nx, nz) = (x1 - x0 + 1, z1 - z0 + 1);
                // Quadrat: so gedreht, wie das aelteste Feld steht (R dreht)
                var first = Enumerable.Range(x0, nx).SelectMany(x => Enumerable.Range(z0, nz).Select(z => level[(x, z)])).MinBy(p => p.Uid == 0 ? int.MaxValue : p.Uid)!;
                var alongX = nx != nz ? nx > nz : Mathf.PosMod(BuildGrid.Quarter(first.YawDeg), 2) == 0;
                // Anbau an der Traufe eines groesseren Dachs: First quer dazu, die Flaechen laufen in dessen Schraege hinein
                bool Joins((int X, int Z) at, int quarter, int wide) => done.TryGetValue(at, out var o) && o.Lift == 0 && o.Quarter == quarter && wide <= o.Width;
                if (Enumerable.Range(z0, nz).All(z => Joins((x1 + 1, z), 3, nz)) || Enumerable.Range(z0, nz).All(z => Joins((x0 - 1, z), 1, nz))) alongX = true;
                else if (Enumerable.Range(x0, nx).All(x => Joins((x, z1 + 1), 2, nx)) || Enumerable.Range(x0, nx).All(x => Joins((x, z0 - 1), 0, nx))) alongX = false;
                var width = alongX ? nz : nx;
                var own = new Dictionary<(int, int), (int, int, int)>();
                for (var x = x0; x <= x1; x++)
                for (var z = z0; z <= z1; z++)
                {
                    var across = alongX ? z - z0 : x - x0;
                    var lift = Math.Min(across, width - 1 - across);
                    var low = 2 * across < width; // steigt nach +Z bzw. +X
                    var quarter = alongX ? low ? 2 : 0 : low ? 3 : 1;
                    var (fx, fz) = BuildGrid.Forward(quarter);
                    var (rx, rz) = BuildGrid.Forward(Mathf.PosMod(quarter - 1, 4)); // rechte Hand beim Blick bergauf
                    bool Free(int dx, int dz) => !taken.Contains((2 * (x + dx), 2 * (z + dz), h)) && !taken.Contains((2 * x + dx, 2 * z + dz, h));
                    bool Outside(int dx, int dz) => x + dx < x0 || x + dx > x1 || z + dz < z0 || z + dz > z1;
                    var ridge = 2 * across == width - 1;
                    var (toLeft, toRight) = (Mathf.PosMod(quarter + 1, 4), Mathf.PosMod(quarter - 1, 4));
                    var intoLeft = Outside(-rx, -rz) && Joins((x - rx, z - rz), toLeft, width) ? lift + 1 : 0;
                    var intoRight = Outside(rx, rz) && Joins((x + rx, z + rz), toRight, width) ? lift + 1 : 0;
                    own[(x, z)] = (quarter, lift, width);
                    if (intoLeft > 0) Carve(level, found, (x, z), toLeft, quarter, lift, ridge);
                    if (intoRight > 0) Carve(level, found, (x, z), toRight, quarter, lift, ridge);
                    found[level[(x, z)].Uid] = new Cell(quarter, lift, ridge, !ridge && 2 * across == width - 2 && width % 2 == 0,
                        lift == 0 && Free(-fx, -fz), ridge && lift == 0 && Free(fx, fz),
                        Outside(-rx, -rz) && intoLeft == 0, Outside(rx, rz) && intoRight == 0, Outside(-rx, -rz) && Free(-rx, -rz), Outside(rx, rz) && Free(rx, rz), intoLeft, intoRight,
                        ((alongX ? x - x0 : z - z0) & 1) == 1 || Math.Max(nx, nz) == 1, ((x * 7 + z * 3) & 1) == 1);
                }
                foreach (var (at, cell) in own) done[at] = cell;
            }
        }
        return found;
    }

    /// <summary>Anbau schneidet sich ins grosse Dach: Felder unter ihm fallen weg, an der Kehle bleibt das halbe Feld.</summary>
    private static void Carve(Dictionary<(int X, int Z), Placed> level, Dictionary<int, Cell> found, (int X, int Z) at, int into, int rises, int lift, bool ridge)
    {
        var (dx, dz) = BuildGrid.Forward(into);
        for (var depth = 0; depth <= lift; depth++)
        {
            if (!level.TryGetValue((at.X + (depth + 1) * dx, at.Z + (depth + 1) * dz), out var piece) || !found.TryGetValue(piece.Uid, out var cell)) return;
            var cut = depth < lift ? Valley.Hidden
                : !ridge ? rises == Mathf.PosMod(cell.Quarter - 1, 4) ? Valley.Left : Valley.Right
                : !cell.Ridge || cell.Quarter == into ? cell.Cut == Valley.Back ? Valley.Both : Valley.Front
                : cell.Cut == Valley.Front ? Valley.Both : Valley.Back;
            found[piece.Uid] = cell with { Cut = cut };
        }
    }

    /// <summary>Groesstes Rechteck aus Feldern; gleich gross: das mit der kleinsten Ecke.</summary>
    private static (int X0, int Z0, int X1, int Z1) Largest(HashSet<(int X, int Z)> cells)
    {
        var (best, size) = ((0, 0, 0, 0), 0);
        foreach (var (x, z) in cells.OrderBy(c => c.X).ThenBy(c => c.Z))
        {
            var depth = int.MaxValue;
            for (var i = 0; cells.Contains((x + i, z)); i++)
            {
                var d = 0;
                while (d < depth && cells.Contains((x + i, z + d))) d++;
                depth = d;
                if ((i + 1) * depth <= size) continue;
                (best, size) = ((x, z, x + i, z + depth - 1), (i + 1) * depth);
            }
        }
        return best;
    }

    /// <summary>Bausteine eines Felds: Modell, Lage im Feld (Decke = 0, Weltrichtung) und zu welcher Giebelwand es gehoert (−1 links, 1 rechts, 0 Dach).</summary>
    public static IEnumerable<(string Model, Transform3D At, int Side)> Parts(Tuning t, Cell c)
    {
        var step = t.F("build.roof.pitched_rise_m");
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(c.Quarter * 90f)); // Modell steigt nach -Z
        var back = turn * new Basis(Vector3.Up, Mathf.Pi);
        var up = Vector3.Up * (c.Lift * step);
        var on = new Transform3D(turn, up);
        var turned = new Transform3D(back, up);
        if (c.Cut != Valley.Hidden)
            yield return (c.Cut switch
            {
                Valley.Left => "SlopeCutL", Valley.Right => "SlopeCutR", Valley.Both => "RidgeBoth",
                Valley.Front or Valley.Back => c.Ridge ? "RidgeNotch" : "SlopeNotch",
                _ => c.Ridge ? "Ridge" : c.Alt ? "SlopeB" : "SlopeA",
            }, c.Cut == Valley.Back ? turned : on, 0);
        if (c.Lift == 0 && c.Cut is (Valley.Left or Valley.Front or Valley.Both) && !c.Left) yield return ("ValleyEaveL", on, 0);
        if (c.Lift == 0 && c.Cut is (Valley.Right or Valley.Front or Valley.Both) && !c.Right) yield return ("ValleyEaveR", on, 0);
        if (c.Lift == 0 && c.Cut is (Valley.Back or Valley.Both) && !c.Right) yield return ("ValleyEaveL", turned, 0);
        if (c.Lift == 0 && c.Cut is (Valley.Back or Valley.Both) && !c.Left) yield return ("ValleyEaveR", turned, 0);
        if (c.Cap) yield return ("Cap", on, 0);
        if (c.EaveFront) yield return ("Eave", on, 0);
        if (c.EaveBack) yield return ("Eave", turned, 0);
        if (c.Tie && c.Cut == Valley.None) yield return ("Tie", new Transform3D(turn, Vector3.Zero), 0);
        var cell = t.F("build.grid_cell_m");
        foreach (var right in new[] { true, false })
        {
            for (var i = 1; i <= (right ? c.IntoRight : c.IntoLeft); i++)
            {
                var far = new Transform3D(turn, up + turn.X * ((right ? i : -i) * cell));
                var last = i > c.Lift; // das letzte Feld endet an der Kehle
                yield return (last ? c.Ridge ? "RidgeTip" : right ? "SlopeCutL" : "SlopeCutR" : c.Ridge ? "Ridge" : (i & 1) == 0 ? "SlopeB" : "SlopeA", last && c.Ridge && !right ? far with { Basis = back } : far, 0);
                if (c.Cap) yield return ("Cap", far, 0);
            }
            if (!(right ? c.Right : c.Left)) continue;
            var side = turn.X * (right ? 0.5f : -0.5f) * cell;
            var high = Mathf.Min(c.Lift, 2);
            var wall = turn * new Basis(Vector3.Up, right ? Mathf.Pi / 2f : -Mathf.Pi / 2f); // Aussenseite nach aussen
            yield return (c.Ridge ? $"GableTop{high}" : $"Gable{high}{(right ? "R" : "L")}", new Transform3D(wall, up + side), right ? 1 : -1);
            for (var i = 0; i < c.Lift - high; i++) yield return ("GableFill", new Transform3D(wall, side + Vector3.Up * (i * step)), right ? 1 : -1);
            if (!(right ? c.OverRight : c.OverLeft)) continue;
            var hand = right ? "R" : "L";
            if (c.Ridge) yield return ("RidgeVerge", right ? on : turned, 0);
            else yield return ($"Verge{hand}", on, 0);
            if (c.Cap) yield return ($"CapVerge{hand}", on, 0);
            if (c.EaveFront) yield return ($"EaveVerge{hand}", on, 0);
            if (c.EaveBack) yield return ($"EaveVerge{(right ? "L" : "R")}", turned, 0);
        }
    }

    /// <summary>Gestalt eines Felds: Platte auf der Deckenebene, darueber je Flaeche ein konvexer Koerper bis zur Dachhaut. Weltrichtung.</summary>
    public static BuildShape ShapeOf(Tuning t, Cell c)
    {
        var (step, half, thick) = (t.F("build.roof.pitched_rise_m"), t.F("build.grid_cell_m") / 2f, t.F("build.place.floor_thickness_m"));
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(c.Quarter * 90f));
        var (over, verge) = (t.F("build.roof.overhang_m"), t.F("build.roof.verge_m"));
        var skin = t.F("build.roof.pitched_base_m") + t.F("build.roof.pitched_skin_m") + c.Lift * step;
        var (l, r) = (-half - (c.OverLeft ? verge : 0f), half + (c.OverRight ? verge : 0f));
        // Streifen quer zum First: hinten (z0) nach vorn (z1), je Kante Unter- und Oberseite
        BuildHull Slab(float z0, float low0, float high0, float z1, float low1, float high1)
        {
            Vector3[] Ring(float a, float b) => new[] { turn * new Vector3(l, a, z0), turn * new Vector3(r, a, z0), turn * new Vector3(r, b, z1), turn * new Vector3(l, b, z1) };
            return new BuildHull(Ring(low0, low1), Ring(high0, high1));
        }
        var hulls = new List<BuildHull>();
        if (c.Ridge)
        {
            hulls.Add(Slab(0f, 0f, skin + step / 2f, half, 0f, skin));
            hulls.Add(Slab(-half, 0f, skin, 0f, 0f, skin + step / 2f));
        }
        else hulls.Add(Slab(-half, 0f, skin + step, half, 0f, skin));
        var tip = skin - over * step;
        if (c.EaveFront) hulls.Add(Slab(half, skin - thick, skin, half + over, tip - thick, tip));
        if (c.EaveBack) hulls.Add(Slab(-half - over, tip - thick, tip, -half, skin - thick, skin));
        var slab = new[] { new BuildBox(new Vector3(0, -thick / 2f, 0), new Vector3(2f * half, thick, 2f * half)) };
        return new BuildShape(slab, slab, Hulls: hulls);
    }

    /// <summary>Ein Feld fuer sich allein (Symbol, Vorschau ohne Nachbarn): First in der Mitte, rundum Ueberstand.</summary>
    public static Cell Single(int quarter = 0) => new(quarter, 0, true, false, true, true, true, true, true, true, 0, 0, true, false);
}
