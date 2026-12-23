using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Ein gesetztes Teil (Moebel oder Bauteil): Kennung im Netz, Daten-Id, Lage in der Welt, Drehung um die Hochachse in Grad,
/// Zustand (<see cref="PartState"/>) und bei Startteilen des Turms der Knotenname aus <c>tower_parts.json</c> (<see cref="Tag"/>, sonst leer).
/// <see cref="Flag"/> = Zahl fuer Teile mit eigenem Stand (Tuer, Tor, Falltuer: <see cref="PartFlag.Closed"/>; Hochbeet: Tag der Pflanzung).
/// </summary>
public sealed record Placed(int Uid, string Id, Vector3 Pos, float YawDeg, string State = PartState.Ok, string Tag = "", int Flag = 0, int Paint = 0);

/// <summary>Zustand eines gesetzten Teils. <see cref="Missing"/> steht nur in <c>tower_parts.json</c> (Luecke, dort wird nichts gesetzt).</summary>
public static class PartState
{
    public const string Ok = "ok", Broken = "broken", Boarded = "boarded", Missing = "missing";

    /// <summary>Zustaende, die ein gesetztes Teil haben kann.</summary>
    public static bool Placeable(string state) => state is Ok or Broken or Boarded;
    /// <summary>Nur Kaputtes wird repariert; Vernageltes ist dicht und bleibt, bis man es abbaut.</summary>
    public static bool Repairable(string state) => state == Broken;
    /// <summary>Endung des Modellnamens: <c>SM_Build_&lt;id&gt;_Broken</c> / <c>_Boarded</c>.</summary>
    public static string ModelSuffix(string state) => state switch { Broken => "_Broken", Boarded => "_Boarded", _ => "" };
}

/// <summary>Quader eines Teils im eigenen Koordinatensystem (Godot: Y oben). <see cref="Glass"/> = Scheibe statt Grundfarbe.</summary>
public readonly record struct BuildBox(Vector3 Center, Vector3 Size, bool Glass = false, string? Mat = null);

/// <summary>
/// Rampe einer Treppe im eigenen Koordinatensystem: Antritt im Ursprung, Lauf nach −Z, Steigung nach +Y. Die Kollision endet
/// <see cref="TopExtra"/> ueber der Ebene (kein Absatz zur aufliegenden Diele) und hat beidseits ein Gelaender, das erst
/// <see cref="RailStart"/> nach dem Antritt beginnt (sonst ragt es unten ins Podest). Masse wie frueher in <c>World/TowerCollision.cs</c>.
/// </summary>
public readonly record struct BuildRamp(float Run, float Rise, float LeadIn, float Width, float Thickness,
    float TopExtra = 0f, float RailHeight = 0f, float RailThickness = 0f, float RailStart = 0f);

/// <summary>Gestalt eines Teils: was man sieht, was im Weg steht, und bei Treppen die Rampe.</summary>
public sealed record BuildShape(IReadOnlyList<BuildBox> Visual, IReadOnlyList<BuildBox> Solid, BuildRamp? Ramp = null,
    IReadOnlyList<BuildHull>? Hulls = null, BuildLeaf? Leaf = null);

/// <summary>
/// Raster der Bauteile (GDD Kap. 05): Zellen von <see cref="Cell"/> Metern, Zellmitten auf ganzen Vielfachen ab <see cref="Origin"/>
/// (Turmmitte am Turmfuss), Hoehenstufen von <see cref="Step"/> Metern. Schluessel in halben Zellen: beide Werte gerade = Zellmitte
/// (Boden), genau einer ungerade = Zellkante (Wand, Gelaender, Einsatz, Treppenantritt).
/// </summary>
public readonly record struct BuildGrid(Vector3 Origin, float Cell, float Step)
{
    public static BuildGrid From(Tuning t, Vector3 origin) => new(origin, t.F("build.grid_cell_m"), t.F("build.place.height_snap_m"));

    public (int X2, int Z2, int H) Key(Vector3 world) => (
        Mathf.RoundToInt((world.X - Origin.X) / (Cell / 2f)),
        Mathf.RoundToInt((world.Z - Origin.Z) / (Cell / 2f)),
        Mathf.RoundToInt((world.Y - Origin.Y) / Step));

    public Vector3 World(int x2, int z2, int h) => Origin + new Vector3(x2 * Cell / 2f, h * Step, z2 * Cell / 2f);

    /// <summary>Punkt auf den naechsten Rasterpunkt setzen (Zellmitte oder Kante, je nach Schluessel).</summary>
    public Vector3 Snap(Vector3 world)
    {
        var (x2, z2, h) = Key(world);
        return World(x2, z2, h);
    }

    /// <summary>Zelle (ganze Zellkoordinaten), in der ein Punkt liegt.</summary>
    public (int X, int Z) CellOf(Vector3 world) => (
        Mathf.RoundToInt((world.X - Origin.X) / Cell), Mathf.RoundToInt((world.Z - Origin.Z) / Cell));

    public int HeightIndex(float y) => Mathf.RoundToInt((y - Origin.Y) / Step);
    /// <summary>Naechste Hoehenstufe auf oder ueber <paramref name="y"/> (kleine Abweichungen zaehlen als «auf»).</summary>
    public int HeightIndexUp(float y) => Mathf.CeilToInt((y - Origin.Y) / Step - 0.1f);
    /// <summary>Tiefste Hoehenstufe, die mindestens <paramref name="margin"/> ueber <paramref name="y"/> liegt (Boden klar ueber dem Gelaende).</summary>
    public int HeightIndexAbove(float y, float margin) => Mathf.CeilToInt((y - Origin.Y + margin) / Step);

    public static bool IsCell(int x2, int z2) => (x2 & 1) == 0 && (z2 & 1) == 0;
    public static bool IsEdge(int x2, int z2) => ((x2 & 1) != 0) != ((z2 & 1) != 0);

    /// <summary>Viertelschritt einer Drehung (0 bis 3) und die Blickrichtung dazu in Zellschritten (Godot: vorne = −Z).</summary>
    public static int Quarter(float yawDeg) => Mathf.PosMod(Mathf.RoundToInt(yawDeg / 90f), 4);
    public static (int X, int Z) Forward(int quarter) => Mathf.PosMod(quarter, 4) switch { 0 => (0, -1), 1 => (-1, 0), 2 => (0, 1), _ => (1, 0) };
}

/// <summary>
/// Regeln fuers Setzen von Bauteilen, als reine Funktion (im Selbsttest geprueft). Fremde Geometrie (Gelaende, Turm) kommt
/// ueber <see cref="Probe"/>: ein Taststrahl senkrecht nach unten.
/// <list type="bullet">
/// <item>Boden: Zellmitte. Braucht Auflage: Boden daneben (gleiche Hoehe), etwas Festes knapp darunter (Gelaende, Balken, Turm),
/// eine Turmplattform daneben oder eine Wand unter einer seiner Kanten.</item>
/// <item>Wand, Gelaender: Zellkante. Braucht einen Boden in einer der beiden Zellen an der Kante oder etwas Festes darunter.</item>
/// <item>Tuer, Fenster (Einsatz): braucht eine Wand mit passender Oeffnung auf derselben Kante.</item>
/// <item>Treppe: Antritt auf einer Zellkante, Auflage wie eine Wand.</item>
/// <item>Dach, Zaun, Weg, Anbauteile: <c>BuildRules.Extra.cs</c>.</item>
/// </list>
/// Abbauen: eine Wand erst ohne Einsatz (<see cref="DismantleProblem"/>), und nichts darf danach ohne Auflage sein
/// (<see cref="SupportProblem"/>, einfache Statik). Startteile des Turms liegen neben dem Raster (Kabinenboden 4.5 cm ueber der
/// Hoehenstufe): Die Regeln rechnen mit Rasterschluesseln (gerundet), neue Teile uebernehmen die Hoehe des Nachbarn (<see cref="Dock"/>).
/// </summary>
public static partial class BuildRules
{
    /// <summary>Taststrahl von <paramref name="from"/> senkrecht nach unten, <paramref name="length"/> lang; Hoehe des Treffers oder null.</summary>
    public delegate float? Probe(Vector3 from, float length);

    public const string BadGrid = "BUILD_BAD_GRID", BadOccupied = "BUILD_BAD_OCCUPIED", BadFloor = "BUILD_BAD_SUPPORT_FLOOR",
        BadWall = "BUILD_BAD_SUPPORT_WALL", BadFrame = "BUILD_BAD_NEEDS_FRAME", BadHasInsert = "BUILD_BAD_HAS_INSERT",
        BadCarries = "BUILD_BAD_CARRIES";

    private static readonly (int X, int Z)[] Sides = { (0, -1), (-1, 0), (0, 1), (1, 0) };

    private static bool EdgeClass(string slot) => slot is BuildCatalog.SlotWall or BuildCatalog.SlotRailing;

    /// <summary>Hoehe eines Wandteils: eigenes <c>height_m</c>, Gelaender <c>railing_height_m</c>, sonst <c>build.wall_height_m</c>.</summary>
    public static float WallHeight(Tuning t, BuildPartDef part) =>
        part.HeightM ?? (part.Slot == BuildCatalog.SlotRailing ? t.F("build.place.railing_height_m") : t.F("build.wall_height_m"));

    /// <summary>Gesetzte Bauteile mit Rasterschluessel (Moebel und Unbekanntes fallen weg).</summary>
    private static List<(BuildPartDef Part, (int X2, int Z2, int H) Key, int Quarter)> Index(GameDb db, BuildGrid g, IEnumerable<Placed> pieces) =>
        pieces.Where(p => db.PartById.ContainsKey(p.Id))
            .Select(p => (db.PartById[p.Id], g.Key(p.Pos), BuildGrid.Quarter(p.YawDeg))).ToList();

    /// <summary>Darf das Bauteil hier stehen? Rueckgabe = Textschluessel des Hindernisses, leer = geht.</summary>
    public static string PartProblem(GameDb db, Tuning t, BuildGrid g, BuildPartDef part, Vector3 pos, float yawDeg,
        IEnumerable<Placed> pieces, Probe probe)
    {
        var all = Index(db, g, pieces);
        var key = g.Key(pos);
        var (x2, z2, h) = key;
        var up = Vector3.Up * t.F("build.place.probe_up_m");
        var (ground, support, occupied) = (t.F("build.place.ground_tolerance_m"), t.F("build.place.support_tolerance_m"), t.F("build.place.occupied_tolerance_m"));
        bool Floor((int, int, int) at) => all.Any(p => Covers(p.Part, p.Key, p.Quarter, at));

        switch (part.Slot)
        {
            case BuildCatalog.SlotFloor or BuildCatalog.SlotTrap or BuildCatalog.SlotBalcony:
            {
                if (!BuildGrid.IsCell(x2, z2)) return BadGrid;
                if (Floor(key)) return BadOccupied;
                // Hoehe wie uebergeben (angedockte Teile liegen neben der Hoehenstufe), xz auf dem Raster.
                var at = g.World(x2, z2, h) with { Y = pos.Y };
                var below = probe(at + up, up.Y + ground);
                if (below is { } y) return y > at.Y - occupied ? BadOccupied : "";
                if (CoreBears(t, g, pos)) return "";
                foreach (var (dx, dz) in Sides)
                {
                    if (Floor((x2 + 2 * dx, z2 + 2 * dz, h))) return "";
                    if (probe(g.World(x2 + 2 * dx, z2 + 2 * dz, h) with { Y = pos.Y } + up, up.Y + support) is not null) return "";
                }
                // Wand unter einer Kante: ihre Oberkante plus Bodenstaerke ergibt diese Hoehe.
                foreach (var w in all.Where(p => p.Part.Slot == BuildCatalog.SlotWall))
                {
                    var top = g.HeightIndex(g.World(0, 0, w.Key.H).Y + WallHeight(t, w.Part) + t.F("build.place.floor_thickness_m"));
                    if (top == h && Sides.Any(s => w.Key.X2 == x2 + s.X && w.Key.Z2 == z2 + s.Z)) return "";
                }
                return BadFloor;
            }
            case BuildCatalog.SlotWall or BuildCatalog.SlotRailing or BuildCatalog.SlotStair:
            {
                if (!BuildGrid.IsEdge(x2, z2)) return BadGrid;
                var stair = part.Slot == BuildCatalog.SlotStair;
                var quarter = BuildGrid.Quarter(yawDeg);
                if (stair ? all.Any(p => p.Part.Slot == BuildCatalog.SlotStair && p.Key == key && p.Quarter == quarter)
                          : all.Any(p => EdgeClass(p.Part.Slot) && p.Key == key) || FenceAt(all, key)) return BadOccupied;
                // Die Kante liegt zwischen zwei Zellen: entlang X, wenn x2 ungerade ist, sonst entlang Z.
                var (ax, az) = (x2 & 1) != 0 ? (1, 0) : (0, 1);
                if (Floor((x2 - ax, z2 - az, h)) || Floor((x2 + ax, z2 + az, h))) return "";
                if (!stair && CoreBears(t, g, pos)) return "";
                var at = g.World(x2, z2, h) with { Y = pos.Y };
                var quarterCell = new Vector3(ax, 0, az) * (g.Cell / 4f);
                foreach (var p in new[] { at, at - quarterCell, at + quarterCell })
                    if (probe(p + up, up.Y + ground) is not null) return "";
                return BadWall;
            }
            case BuildCatalog.SlotInsert:
            {
                if (!BuildGrid.IsEdge(x2, z2)) return BadGrid;
                if (!all.Any(p => p.Part.Slot == BuildCatalog.SlotWall && p.Key == key && p.Part.Opening is { } o && o == part.Fits)) return BadFrame;
                return all.Any(p => p.Part.Slot == BuildCatalog.SlotInsert && p.Key == key) ? BadOccupied : "";
            }
            default:
                return ExtraProblem(db, t, g, part, pos, yawDeg, all, probe);
        }
    }

    /// <summary>Darf das Teil weg? Eine Wand mit Einsatz (Tuer, Fenster) erst, wenn der Einsatz weg ist. Leer = geht.</summary>
    public static string DismantleProblem(GameDb db, BuildGrid g, Placed piece, IEnumerable<Placed> pieces)
    {
        if (!db.PartById.TryGetValue(piece.Id, out var part) || part.Slot != BuildCatalog.SlotWall) return "";
        var key = g.Key(piece.Pos);
        return Index(db, g, pieces).Any(p => p.Part.Slot == BuildCatalog.SlotInsert && p.Key == key) ? BadHasInsert : "";
    }

    /// <summary>
    /// Andocken: Ein Rasterpunkt uebernimmt die Hoehe des naechsten gesetzten Bauteils auf derselben Hoehenstufe, wenn eines
    /// hoechstens <paramref name="dockCells"/> Zellen entfernt liegt (Turm: Kabinenboden bei 9.045 statt 9.0, Podeste bei 3.045 / 6.045).
    /// So schliessen neue Teile buendig an Teile mit Versatz an. Bei gleichem Abstand gewinnt die kleinere Kennung (auf allen Peers gleich).
    /// </summary>
    public static Vector3 Dock(GameDb db, BuildGrid g, Vector3 snapped, IEnumerable<Placed> pieces, int dockCells)
    {
        var key = g.Key(snapped);
        Placed? best = null;
        var bestDistance = int.MaxValue;
        foreach (var p in pieces.OrderBy(p => p.Uid))
        {
            if (!db.PartById.ContainsKey(p.Id)) continue;
            var k = g.Key(p.Pos);
            if (k.H != key.H) continue;
            var distance = Math.Max(Math.Abs(k.X2 - key.X2), Math.Abs(k.Z2 - key.Z2));
            if (distance > 2 * dockCells || distance >= bestDistance) continue;
            (best, bestDistance) = (p, distance);
        }
        return best is null ? snapped : snapped with { Y = best.Pos.Y };
    }

    // ------------------------------------------------------------------ Statik

    /// <summary>
    /// Traegt der Turmkern ein Bauteil an dieser Stelle? <c>build.statics.core_floors</c>: je Eintrag die Hoehe ueber dem Turmfuss
    /// und die halbe Kantenlaenge des Felds in Zellen um die Turmachse (Kabine: die Traeger zwischen den Pfosten). Das Feld
    /// schliesst seinen Rand ein: Waende auf den Aussenkanten stehen auf dem Rahmen des Kerns, auch wenn daneben eine Diele fehlt.
    /// </summary>
    public static bool CoreBears(Tuning t, BuildGrid g, Vector3 pos)
    {
        var (x2, z2, _) = g.Key(pos);
        var tolerance = t.F("build.statics.core_tolerance_m");
        for (var i = 0; i < t.Count("build.statics.core_floors"); i++)
        {
            var half = t.I($"build.statics.core_floors.{i}.half_cells");
            if (Mathf.Abs(pos.Y - g.Origin.Y - t.F($"build.statics.core_floors.{i}.y_m")) <= tolerance && Math.Abs(x2) <= 2 * half + 1 && Math.Abs(z2) <= 2 * half + 1) return true;
        }
        return false;
    }

    /// <summary>
    /// Hoehe des Kernfelds an dieser Stelle (Welt), wenn der Kern hier traegt; sonst null. Neue Teile uebernehmen sie, auch wenn
    /// kein Startteil mehr in der Naehe steht (alles abgebaut): So liegt ein Boden immer auf den Traegern statt buendig in ihnen.
    /// </summary>
    public static float? CoreHeight(Tuning t, BuildGrid g, Vector3 pos)
    {
        var (x2, z2, _) = g.Key(pos);
        var tolerance = t.F("build.statics.core_tolerance_m");
        for (var i = 0; i < t.Count("build.statics.core_floors"); i++)
        {
            var (y, half) = (g.Origin.Y + t.F($"build.statics.core_floors.{i}.y_m"), t.I($"build.statics.core_floors.{i}.half_cells"));
            if (Mathf.Abs(pos.Y - y) <= tolerance && Math.Abs(x2) <= 2 * half + 1 && Math.Abs(z2) <= 2 * half + 1) return y;
        }
        return null;
    }

    /// <summary>
    /// Einfache Statik: Kennungen aller Teile, die Auflage haben. <paramref name="anchored"/> sagt, ob ein Bauteil direkt auf
    /// Kern oder Gelaende liegt (Welt-Abfrage des Dienstes, im Selbsttest eine Liste).
    /// <list type="bullet">
    /// <item>Boden: liegt auf (Kern, Gelaende, tragende Wand unter einer Kante) oder haengt ueber Nachbarboeden gleicher Hoehe an
    /// einem aufliegenden Boden, hoechstens <c>build.statics.cantilever_cells</c> Zellen weit (Auskragung laut GDD).</item>
    /// <item>Wand, Gelaender, Treppe: Boden mit Auflage an der Kante (Treppe: am Antritt) oder direkt auf Kern/Gelaende.</item>
    /// <item>Einsatz (Tuer, Fenster): Wand mit Auflage auf derselben Kante.</item>
    /// <item>Moebel zaehlen nicht mit (sie haben immer Auflage).</item>
    /// </list>
    /// </summary>
    public static HashSet<int> Supported(GameDb db, Tuning t, BuildGrid g, IEnumerable<Placed> pieces, Func<Placed, bool> anchored)
    {
        var cantilever = t.I("build.statics.cantilever_cells");
        var wallExtra = t.F("build.place.floor_thickness_m");
        var ok = new HashSet<int>();
        var parts = new List<(Placed Piece, BuildPartDef Part, (int X2, int Z2, int H) Key)>();
        foreach (var p in pieces)
        {
            if (db.PartById.TryGetValue(p.Id, out var part)) parts.Add((p, part, g.Key(p.Pos)));
            else ok.Add(p.Uid);
        }
        var floorAt = new Dictionary<(int, int, int), List<int>>();
        foreach (var f in parts)
            foreach (var cell in CoveredCells(f.Part, f.Key, BuildGrid.Quarter(f.Piece.YawDeg)))
            {
                if (!floorAt.TryGetValue(cell, out var list)) floorAt[cell] = list = new List<int>();
                list.Add(f.Piece.Uid);
            }
        // Hoehenstufe, auf der eine Decke ueber dieser Wand liegt.
        var walls = parts.Where(a => a.Part.Slot == BuildCatalog.SlotWall)
            .Select(w => (w.Piece.Uid, w.Key, Top: g.HeightIndex(w.Piece.Pos.Y + WallHeight(t, w.Part) + wallExtra))).ToList();
        var anchor = parts.ToDictionary(a => a.Piece.Uid, a => anchored(a.Piece));
        var reach = new Dictionary<int, int>(); // Boden -> Zellen bis zur naechsten Auflage (0 = liegt auf)

        bool FloorOk((int, int, int) key) => floorAt.TryGetValue(key, out var list) && list.Any(ok.Contains);

        for (var changed = true; changed;)
        {
            changed = false;
            foreach (var (piece, part, key) in parts)
            {
                var uid = piece.Uid;
                var (x2, z2, h) = key;
                switch (part.Slot)
                {
                    case BuildCatalog.SlotFloor or BuildCatalog.SlotTrap or BuildCatalog.SlotBalcony:
                    {
                        var best = int.MaxValue;
                        if (anchor[uid] || walls.Any(w => ok.Contains(w.Uid) && w.Top == h && Sides.Any(s => w.Key.X2 == x2 + s.X && w.Key.Z2 == z2 + s.Z))) best = 0;
                        else
                            foreach (var (dx, dz) in Sides)
                                if (floorAt.TryGetValue((x2 + 2 * dx, z2 + 2 * dz, h), out var near))
                                    foreach (var n in near)
                                        if (reach.TryGetValue(n, out var r) && r + 1 < best) best = r + 1;
                        if (best > cantilever + (part.Slot == BuildCatalog.SlotBalcony ? t.I("build.statics.balcony_extra_cells") : 0) || best >= reach.GetValueOrDefault(uid, int.MaxValue)) break;
                        reach[uid] = best;
                        ok.Add(uid);
                        changed = true;
                        break;
                    }
                    case BuildCatalog.SlotInsert:
                        if (!ok.Contains(uid) && walls.Any(w => w.Key == key && ok.Contains(w.Uid))) changed |= ok.Add(uid);
                        break;
                    case BuildCatalog.SlotRoof or BuildCatalog.SlotRoofCabin or BuildCatalog.SlotRoofPatch:
                    {
                        if (RoofReach(part, key, BuildGrid.Quarter(piece.YawDeg), walls.Where(w => ok.Contains(w.Uid)).Select(w => (w.Key.X2, w.Key.Z2, w.Top)), floorAt, reach, uid) is not { } roof ||
                            roof > cantilever || roof >= reach.GetValueOrDefault(uid, int.MaxValue)) break;
                        reach[uid] = roof;
                        ok.Add(uid);
                        changed = true;
                        break;
                    }
                    case BuildCatalog.SlotDeco:
                        if (!ok.Contains(uid) && (anchor[uid] || DecoHeld(t, g, piece, part, key, parts, ok))) changed |= ok.Add(uid);
                        break;
                    default:
                    {
                        if (ok.Contains(uid)) break;
                        // Kante zwischen zwei Zellen: entlang X, wenn x2 ungerade ist, sonst entlang Z (Startteile neben dem Raster: nur Kern/Gelaende).
                        var (ax, az) = (x2 & 1) != 0 ? (1, 0) : (0, 1);
                        var onEdge = BuildGrid.IsEdge(x2, z2);
                        if (anchor[uid] || (onEdge && (FloorOk((x2 - ax, z2 - az, h)) || FloorOk((x2 + ax, z2 + az, h))))) changed |= ok.Add(uid);
                        break;
                    }
                }
            }
        }
        return ok;
    }

    /// <summary>
    /// Darf das Teil weg, ohne dass ein anderes die Auflage verliert? Vergleicht die Statik mit und ohne das Teil: Was vorher
    /// schon ohne Auflage war (das gibt es in der Ruine nicht, aber nach Datenaenderungen), haelt den Abbau nicht auf. Leer = geht.
    /// </summary>
    public static string SupportProblem(GameDb db, Tuning t, BuildGrid g, Placed piece, IReadOnlyCollection<Placed> pieces, Func<Placed, bool> anchored)
    {
        if (!db.PartById.ContainsKey(piece.Id)) return "";
        var cache = new Dictionary<int, bool>();
        bool Anchor(Placed p) => cache.TryGetValue(p.Uid, out var a) ? a : cache[p.Uid] = anchored(p);
        var before = Supported(db, t, g, pieces, Anchor);
        var after = Supported(db, t, g, pieces.Where(p => p.Uid != piece.Uid), Anchor);
        return before.Any(uid => uid != piece.Uid && !after.Contains(uid)) ? BadCarries : "";
    }

    /// <summary>
    /// Drehung einer Wand: Ihre Vorderseite (+Z, runde Bohlen, Schindeln) schaut nach aussen, also weg von dem Boden, an dem sie steht. Liegt
    /// auf beiden Seiten Boden oder auf keiner, bleibt die Drehung des Spielers (Vorderseite zu ihm).
    /// </summary>
    public static float FaceOut(GameDb db, BuildGrid g, Vector3 pos, float yawDeg, IEnumerable<Placed> pieces)
    {
        var (x2, z2, h) = g.Key(pos);
        if (!BuildGrid.IsEdge(x2, z2)) return yawDeg;
        var alongZ = (x2 & 1) != 0;
        var (plus, minus) = alongZ ? ((x2 + 1, z2, h), (x2 - 1, z2, h)) : ((x2, z2 + 1, h), (x2, z2 - 1, h));
        var (onPlus, onMinus) = (false, false);
        foreach (var p in pieces)
        {
            if (!db.PartById.TryGetValue(p.Id, out var part) || !BuildCatalog.FloorLike(part.Slot)) continue;
            var key = g.Key(p.Pos);
            onPlus |= key == plus;
            onMinus |= key == minus;
        }
        if (onPlus == onMinus) return yawDeg;
        return alongZ ? (onPlus ? 270f : 90f) : onPlus ? 180f : 0f;
    }

    /// <summary>Die Wand mit passender Oeffnung auf dieser Kante (ein Einsatz uebernimmt ihre Drehung).</summary>
    public static Placed? FrameFor(GameDb db, BuildGrid g, BuildPartDef insert, Vector3 pos, IEnumerable<Placed> pieces)
    {
        var key = g.Key(pos);
        return pieces.FirstOrDefault(p => db.PartById.TryGetValue(p.Id, out var part) && part.Slot == BuildCatalog.SlotWall &&
                                          part.Opening is { } o && o == insert.Fits && g.Key(p.Pos) == key);
    }
}

/// <summary>
/// Gestalt der Teile aus Quadern: Kollision und Rueckfall fuers Bild, wenn ein Modell fehlt (<see cref="BuildVisual"/> nimmt sonst
/// <c>SM_Build_&lt;id&gt;</c> bzw. <c>SM_Furn_&lt;id&gt;</c>, exakt in diesen Massen: <c>tools/blender/build_shapes.py</c>). Koordinaten des Teils:
/// Boden = Oberkante Mitte, Wand/Gelaender/Einsatz = Kantenmitte unten (Breite entlang X), Treppe = Antritt (Lauf nach −Z),
/// Moebel = Boden Mitte.
/// </summary>
public static partial class BuildShapes
{
    public static BuildShape Furniture(Tuning t, FurnitureDef f)
    {
        var h = f.HeightM ?? t.F("build.place.furniture_height_m");
        if (FurnitureBoxes(t, f) is { } custom) return custom;
        var box = new[] { new BuildBox(new Vector3(0, h / 2f, 0), new Vector3(f.Footprint[0], h, f.Footprint[1])) };
        return new BuildShape(box, box);
    }

    public static BuildShape Part(Tuning t, BuildPartDef part)
    {
        var cell = t.F("build.grid_cell_m");
        var wt = t.F("build.place.wall_thickness_m");
        if (Extra(t, part) is { } extra) return extra;
        switch (part.Slot)
        {
            case BuildCatalog.SlotFloor:
            {
                var th = t.F("build.place.floor_thickness_m");
                var box = new[] { new BuildBox(new Vector3(0, -th / 2f, 0), new Vector3(cell, th, cell)) };
                return new BuildShape(box, box);
            }
            case BuildCatalog.SlotRailing:
            {
                var rh = BuildRules.WallHeight(t, part);
                var bar = wt * 0.6f;
                var visual = new[]
                {
                    new BuildBox(new Vector3(0, rh - bar / 2f, 0), new Vector3(cell, bar, bar)),
                    new BuildBox(new Vector3(0, rh / 2f, 0), new Vector3(cell, bar, bar)),
                    new BuildBox(new Vector3(-(cell - bar) / 2f, rh / 2f, 0), new Vector3(bar, rh, bar)),
                    new BuildBox(new Vector3((cell - bar) / 2f, rh / 2f, 0), new Vector3(bar, rh, bar)),
                };
                return new BuildShape(visual, new[] { new BuildBox(new Vector3(0, rh / 2f, 0), new Vector3(cell, rh, wt)) });
            }
            case BuildCatalog.SlotWall:
            {
                var h = BuildRules.WallHeight(t, part);
                var full = new[] { new BuildBox(new Vector3(0, h / 2f, 0), new Vector3(cell, h, wt)) };
                if (Opening(t, part.Opening) is not var (ow, oh, sill) || ow >= cell || sill + oh > h) return new BuildShape(full, full);
                var frame = new List<BuildBox>();
                var post = (cell - ow) / 2f;
                frame.Add(new BuildBox(new Vector3(-(ow + post) / 2f, h / 2f, 0), new Vector3(post, h, wt)));
                frame.Add(new BuildBox(new Vector3((ow + post) / 2f, h / 2f, 0), new Vector3(post, h, wt)));
                if (sill > 0f) frame.Add(new BuildBox(new Vector3(0, sill / 2f, 0), new Vector3(ow, sill, wt)));
                var lintel = h - sill - oh;
                if (lintel > 0f) frame.Add(new BuildBox(new Vector3(0, h - lintel / 2f, 0), new Vector3(ow, lintel, wt)));
                // Durch eine Tueroeffnung geht man; ein Fenster bleibt als Ganzes im Weg.
                return new BuildShape(frame, part.Opening == "door" || BuildCatalog.OpenWork(part.Opening) ? frame : full);
            }
            case BuildCatalog.SlotInsert:
            {
                if (Opening(t, part.Fits) is not var (ow, oh, sill)) return new BuildShape(Array.Empty<BuildBox>(), Array.Empty<BuildBox>());
                var leaf = wt * 0.4f;
                if (part.Fits == "door")
                {
                    // Tuerblatt in offener Lage (90 Grad um die linke Kante gedreht, so ist auch das Modell gebaut): offen nie im Weg,
                    // geschlossen dreht es der Fluegel in den Rahmen (BuildLeaf).
                    var open = new[] { new BuildBox(new Vector3(-(ow - leaf) / 2f, oh / 2f, -ow / 2f), new Vector3(leaf, oh, ow)) };
                    return new BuildShape(open, Array.Empty<BuildBox>(), Leaf: new BuildLeaf(new Vector3(-ow / 2f, 0, -leaf / 2f), Vector3.Up, -90f, open, BaseClosed: false));
                }
                var pane = new[] { new BuildBox(new Vector3(0, sill + oh / 2f, 0), new Vector3(ow, oh, leaf), part.Cost.ContainsKey("glass")) };
                return new BuildShape(pane, Array.Empty<BuildBox>());
            }
            case BuildCatalog.SlotStair:
            {
                var ramp = Ramp(t, part);
                var steps = Math.Max(1, t.I("build.place.stair_steps"));
                var (dy, dz) = (ramp.Rise / steps, ramp.Run / steps);
                var visual = Enumerable.Range(0, steps)
                    .Select(i => new BuildBox(new Vector3(0, (i + 0.5f) * dy, -(i + 0.5f) * dz), new Vector3(ramp.Width, dy, dz))).ToList();
                return new BuildShape(visual, Array.Empty<BuildBox>(), ramp);
            }
            default:
                return new BuildShape(Array.Empty<BuildBox>(), Array.Empty<BuildBox>());
        }
    }

    /// <summary>Rampe einer Treppe: Lauf = <c>footprint[1]</c> Zellen, Steigung = <c>height_m</c> des Teils, sonst eine Ebene (<c>build.level_height_m</c>).</summary>
    public static BuildRamp Ramp(Tuning t, BuildPartDef part) => new(
        (part.Footprint is { Length: > 1 } f ? f[1] : 1) * t.F("build.grid_cell_m"), part.HeightM ?? t.F("build.level_height_m"),
        t.F("build.place.stair_lead_in_m"), t.F("build.place.stair_width_m"), t.F("build.place.stair_thickness_m"),
        t.F("build.place.stair_top_extra_m"), t.F("build.place.stair_rail_height_m"), t.F("build.place.stair_rail_thickness_m"),
        t.F("build.place.stair_rail_start_m"));

    /// <summary>Oeffnung eines Wandteils bzw. passend zu einem Einsatz: Breite, Hoehe, Bruestung. Null = keine.</summary>
    public static (float Width, float Height, float Sill)? Opening(Tuning t, string? opening)
    {
        switch (opening)
        {
            case "door":
                return (t.F("build.place.door_width_m"), t.F("build.place.door_height_m"), 0f);
            case "window_small" or "window_large" or "porch" or "porch_rail":
                var w = t.FArr($"build.place.{opening}_m");
                return (w[0], w[1], w[2]);
            default:
                return null;
        }
    }

    /// <summary>Platzhalterfarbe: das erste Material der Kosten entscheidet (<c>build.place.colors</c>).</summary>
    public static Color MainColor(Tuning t, IReadOnlyDictionary<string, int> cost)
    {
        var id = cost.Keys.FirstOrDefault(m => t.Has($"build.place.colors.{m}")) ?? "default";
        return Rgb(t.FArr($"build.place.colors.{id}"));
    }

    public static Color Rgb(float[] c) => new(c[0], c[1], c[2]);
}
