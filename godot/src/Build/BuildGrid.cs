using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>Ein gesetztes Teil (Moebel oder Bauteil): Kennung im Netz, Daten-Id, Lage in der Welt, Drehung um die Hochachse in Grad.</summary>
public sealed record Placed(int Uid, string Id, Vector3 Pos, float YawDeg);

/// <summary>Quader eines Teils im eigenen Koordinatensystem (Godot: Y oben). <see cref="Glass"/> = Scheibe statt Grundfarbe.</summary>
public readonly record struct BuildBox(Vector3 Center, Vector3 Size, bool Glass = false);

/// <summary>Rampe einer Treppe im eigenen Koordinatensystem: Antritt im Ursprung, Lauf nach −Z, Steigung nach +Y.</summary>
public readonly record struct BuildRamp(float Run, float Rise, float LeadIn, float Width, float Thickness);

/// <summary>Gestalt eines Teils: was man sieht, was im Weg steht, und bei Treppen die Rampe.</summary>
public sealed record BuildShape(IReadOnlyList<BuildBox> Visual, IReadOnlyList<BuildBox> Solid, BuildRamp? Ramp = null);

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
/// </list>
/// Abbauen geht immer, ausser eine Wand traegt noch einen Einsatz. Es gibt keine Statik: Was danach frei haengt, bleibt stehen.
/// </summary>
public static class BuildRules
{
    /// <summary>Taststrahl von <paramref name="from"/> senkrecht nach unten, <paramref name="length"/> lang; Hoehe des Treffers oder null.</summary>
    public delegate float? Probe(Vector3 from, float length);

    public const string BadGrid = "BUILD_BAD_GRID", BadOccupied = "BUILD_BAD_OCCUPIED", BadFloor = "BUILD_BAD_SUPPORT_FLOOR",
        BadWall = "BUILD_BAD_SUPPORT_WALL", BadFrame = "BUILD_BAD_NEEDS_FRAME", BadHasInsert = "BUILD_BAD_HAS_INSERT";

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
        bool Floor((int, int, int) at) => all.Any(p => p.Part.Slot == BuildCatalog.SlotFloor && p.Key == at);

        switch (part.Slot)
        {
            case BuildCatalog.SlotFloor:
            {
                if (!BuildGrid.IsCell(x2, z2)) return BadGrid;
                if (Floor(key)) return BadOccupied;
                var at = g.World(x2, z2, h);
                var below = probe(at + up, up.Y + ground);
                if (below is { } y) return y > at.Y - occupied ? BadOccupied : "";
                foreach (var (dx, dz) in Sides)
                {
                    if (Floor((x2 + 2 * dx, z2 + 2 * dz, h))) return "";
                    if (probe(g.World(x2 + 2 * dx, z2 + 2 * dz, h) + up, up.Y + support) is not null) return "";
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
                          : all.Any(p => EdgeClass(p.Part.Slot) && p.Key == key)) return BadOccupied;
                // Die Kante liegt zwischen zwei Zellen: entlang X, wenn x2 ungerade ist, sonst entlang Z.
                var (ax, az) = (x2 & 1) != 0 ? (1, 0) : (0, 1);
                if (Floor((x2 - ax, z2 - az, h)) || Floor((x2 + ax, z2 + az, h))) return "";
                var at = g.World(x2, z2, h);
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
                return BuildCatalog.LockLater;
        }
    }

    /// <summary>Darf das Teil weg? Eine Wand mit Einsatz (Tuer, Fenster) erst, wenn der Einsatz weg ist. Leer = geht.</summary>
    public static string DismantleProblem(GameDb db, BuildGrid g, Placed piece, IEnumerable<Placed> pieces)
    {
        if (!db.PartById.TryGetValue(piece.Id, out var part) || part.Slot != BuildCatalog.SlotWall) return "";
        var key = g.Key(piece.Pos);
        return Index(db, g, pieces).Any(p => p.Part.Slot == BuildCatalog.SlotInsert && p.Key == key) ? BadHasInsert : "";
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
/// Gestalt der Teile aus Quadern (Platzhalter, bis es Modelle gibt; die Kollision bleibt auch danach so). Koordinaten des Teils:
/// Boden = Oberkante Mitte, Wand/Gelaender/Einsatz = Kantenmitte unten (Breite entlang X), Treppe = Antritt (Lauf nach −Z),
/// Moebel = Boden Mitte.
/// </summary>
public static class BuildShapes
{
    public static BuildShape Furniture(Tuning t, FurnitureDef f)
    {
        var h = f.HeightM ?? t.F("build.place.furniture_height_m");
        var box = new[] { new BuildBox(new Vector3(0, h / 2f, 0), new Vector3(f.Footprint[0], h, f.Footprint[1])) };
        return new BuildShape(box, box);
    }

    public static BuildShape Part(Tuning t, BuildPartDef part)
    {
        var cell = t.F("build.grid_cell_m");
        var wt = t.F("build.place.wall_thickness_m");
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
                return new BuildShape(frame, part.Opening == "door" ? frame : full);
            }
            case BuildCatalog.SlotInsert:
            {
                if (Opening(t, part.Fits) is not var (ow, oh, sill)) return new BuildShape(Array.Empty<BuildBox>(), Array.Empty<BuildBox>());
                var leaf = wt * 0.4f;
                if (part.Fits == "door")
                {
                    // Tuerblatt steht offen (90 Grad um die linke Kante gedreht): Tueren sind noch nicht bedienbar und nie im Weg.
                    var open = new[] { new BuildBox(new Vector3(-(ow - leaf) / 2f, oh / 2f, -ow / 2f), new Vector3(leaf, oh, ow)) };
                    return new BuildShape(open, Array.Empty<BuildBox>());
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

    /// <summary>Rampe einer Treppe: Lauf = <c>footprint[1]</c> Zellen, Steigung = eine Ebene (<c>build.level_height_m</c>).</summary>
    public static BuildRamp Ramp(Tuning t, BuildPartDef part) => new(
        (part.Footprint is { Length: > 1 } f ? f[1] : 1) * t.F("build.grid_cell_m"), t.F("build.level_height_m"),
        t.F("build.place.stair_lead_in_m"), t.F("build.place.stair_width_m"), t.F("build.place.stair_thickness_m"));

    /// <summary>Oeffnung eines Wandteils bzw. passend zu einem Einsatz: Breite, Hoehe, Bruestung. Null = keine.</summary>
    public static (float Width, float Height, float Sill)? Opening(Tuning t, string? opening)
    {
        switch (opening)
        {
            case "door":
                return (t.F("build.place.door_width_m"), t.F("build.place.door_height_m"), 0f);
            case "window_small" or "window_large":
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
