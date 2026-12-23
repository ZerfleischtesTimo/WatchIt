using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Konvexer Koerper zwischen zwei Vielecken mit gleich vielen Ecken in gleicher Reihenfolge (Dachkeil, Treppenlauf, Stufe einer
/// Wendeltreppe). Ecken duerfen zusammenfallen (First, Spitze). <see cref="Visual"/> falsch = nur Kollision.
/// </summary>
public sealed record BuildHull(Vector3[] Bottom, Vector3[] Top, string? Mat = null, bool Visual = true)
{
    public IEnumerable<Vector3> Points => Bottom.Concat(Top).Distinct();

    /// <summary>Oberflaeche als Dreiecke, nach aussen gerichtet, flach schattiert.</summary>
    public List<(Vector3 A, Vector3 B, Vector3 C, Vector3 Normal)> Triangles()
    {
        var list = new List<(Vector3, Vector3, Vector3, Vector3)>();
        var middle = Points.Aggregate(Vector3.Zero, (a, b) => a + b) / Points.Count();
        var n = Bottom.Length;
        void Add(Vector3 a, Vector3 b, Vector3 c)
        {
            var normal = (b - a).Cross(c - a);
            if (normal.LengthSquared() < 1e-10f) return;
            normal = normal.Normalized();
            // Godot: Vorderseite im Uhrzeigersinn, die Normale zeigt also entgegen (b - a) x (c - a)
            if (normal.Dot(a - middle) > 0f) list.Add((a, c, b, normal));
            else list.Add((a, b, c, -normal));
        }
        for (var i = 1; i + 1 < n; i++)
        {
            Add(Bottom[0], Bottom[i], Bottom[i + 1]);
            Add(Top[0], Top[i], Top[i + 1]);
        }
        for (var i = 0; i < n; i++)
        {
            var k = (i + 1) % n;
            Add(Bottom[i], Bottom[k], Top[k]);
            Add(Bottom[i], Top[k], Top[i]);
        }
        return list;
    }

    public Mesh ToMesh()
    {
        var tool = new SurfaceTool();
        tool.Begin(Mesh.PrimitiveType.Triangles);
        foreach (var (a, b, c, normal) in Triangles())
            foreach (var p in new[] { a, b, c })
            {
                tool.SetNormal(normal);
                tool.AddVertex(p);
            }
        return tool.Commit();
    }
}

/// <summary>
/// Beweglicher Fluegel (Tuer, Tor, Falltuer): Quader in der Grundlage, in der auch das Modell gebaut ist (<see cref="BaseClosed"/> =
/// zu, sonst offen). In der anderen Lage dreht er sich um <see cref="Hinge"/> und <see cref="Axis"/> um <see cref="Deg"/> Grad.
/// </summary>
public sealed record BuildLeaf(Vector3 Hinge, Vector3 Axis, float Deg, IReadOnlyList<BuildBox> Boxes, bool BaseClosed)
{
    public Transform3D Pose(bool closed) => closed == BaseClosed ? Transform3D.Identity : Turned(1f);

    /// <summary>Lage bei einem Anteil der Drehung (0 = Grundlage, 1 = andere Lage).</summary>
    public Transform3D Turned(float share)
    {
        var turn = new Basis(Axis, Mathf.DegToRad(Deg * share));
        return new Transform3D(turn, Hinge - turn * Hinge);
    }
}

/// <summary>Leiter: so weit reicht sie, und so breit und tief ist der Bereich davor, in dem man klettert (Teil-Koordinaten).</summary>
public readonly record struct BuildLadder(float Height, float HalfWidth, float Depth);

public static partial class BuildShapes
{
    private static readonly IReadOnlyList<BuildBox> NoBoxes = Array.Empty<BuildBox>();

    private static Vector3 V(float[] v) => new(v[0], v[1], v[2]);
    private static BuildBox Box(ShapeBoxDef b) => new(V(b.At), V(b.Size), b.Mat == "glass", b.Mat);

    /// <summary>Gestalt der Teile ausserhalb der Grundslots; null = <see cref="Part"/> rechnet sie selbst.</summary>
    private static BuildShape? Extra(Tuning t, BuildPartDef part)
    {
        if (BuildCatalog.RoofLike(part.Slot)) return Roof(t, part);
        if (part.Slot == BuildCatalog.SlotTrap) return Trapdoor(t);
        if (part.Slot == BuildCatalog.SlotBalcony) return Balcony(t);
        if (part.Slot == BuildCatalog.SlotStair)
            return part.Shape switch { "ladder" => Ladder(t), "switch" => Switchback(t), "spiral" => Spiral(t), _ => null };
        if (part.Boxes is not { Count: > 0 } boxes) return null;
        // Anbauteile und Wege stehen nie im Weg, Zaun und Tor schon.
        var blocks = part.Slot == BuildCatalog.SlotFence;
        var leaf = boxes.Where(b => b.Leaf).Select(Box).ToList();
        return new BuildShape(boxes.Where(b => !b.Leaf).Select(Box).ToList(), blocks ? boxes.Where(b => b.Solid && !b.Leaf).Select(Box).ToList() : NoBoxes,
            Leaf: leaf.Count > 0 && part.HingeM is { } hinge ? new BuildLeaf(V(hinge), Vector3.Up, 90f, leaf, BaseClosed: true) : null);
    }

    /// <summary>Moebel mit eigenen Quadern (<c>boxes</c>); null = ein Quader aus Grundflaeche und Hoehe.</summary>
    private static BuildShape? FurnitureBoxes(Tuning t, FurnitureDef f) => f.Boxes is { Count: > 0 } boxes
        ? new BuildShape(boxes.Select(Box).ToList(), boxes.Where(b => b.Solid).Select(Box).ToList())
        : null;

    // ------------------------------------------------------------------ Daecher

    /// <summary>
    /// Dach: Platte (Oberkante = Ursprung, Bodenstaerke dick) ueber <c>footprint</c> Zellen, darueber der Dachkoerper. Unten flach, damit
    /// der Raum darunter wie unter einer Decke bleibt. Grosse Schraegdaecher stehen <c>build.roof.overhang_m</c> ueber.
    /// </summary>
    private static BuildShape Roof(Tuning t, BuildPartDef part)
    {
        if (RoofForm.Is(part)) return RoofForm.ShapeOf(t, RoofForm.Single());
        var cell = t.F("build.grid_cell_m");
        var th = t.F("build.place.floor_thickness_m");
        var (nx, nz) = BuildRules.RoofSize(part, 0);
        var rise = part.HeightM ?? 0f;
        var over = rise > 0f ? t.F("build.roof.overhang_m") : 0f;
        var (w, d) = (nx * cell / 2f + over, nz * cell / 2f + over);
        var slab = new[] { new BuildBox(new Vector3(0, -th / 2f, 0), new Vector3(2f * w, th, 2f * d)) };
        if (rise <= 0f) return new BuildShape(slab, slab);
        var eave = t.F("build.roof.eave_m");
        rise += eave;
        Vector3[] Ring(float y) => new[] { new Vector3(-w, y, -d), new Vector3(w, y, -d), new Vector3(w, y, d), new Vector3(-w, y, d) };
        var top = part.Shape switch
        {
            // First entlang X
            "gable" => new[] { new Vector3(-w, rise, 0), new Vector3(w, rise, 0), new Vector3(w, rise, 0), new Vector3(-w, rise, 0) },
            // Pultdach: hinten (-Z) hoch, faellt nach vorn
            "shed" => new[] { new Vector3(-w, rise, -d), new Vector3(w, rise, -d), new Vector3(w, eave, d), new Vector3(-w, eave, d) },
            _ => Enumerable.Repeat(new Vector3(0, rise, 0), 4).ToArray(),
        };
        return new BuildShape(slab, slab, Hulls: new[] { new BuildHull(Ring(0f), Ring(eave)), new BuildHull(Ring(eave), top) });
    }

    // ------------------------------------------------------------------ Falltuer, Balkon

    private static BuildShape Trapdoor(Tuning t)
    {
        var cell = t.F("build.grid_cell_m");
        var th = t.F("build.place.floor_thickness_m");
        var rim = t.F("build.door.trap_rim_m");
        var span = cell - rim;
        var frame = new List<BuildBox>();
        foreach (var s in new[] { -1f, 1f })
        {
            frame.Add(new BuildBox(new Vector3(s * (cell - rim / 2f) / 2f, -th / 2f, 0), new Vector3(rim / 2f, th, cell)));
            frame.Add(new BuildBox(new Vector3(0, -th / 2f, s * (cell - rim / 2f) / 2f), new Vector3(span, th, rim / 2f)));
        }
        var flap = new[] { new BuildBox(new Vector3(0, -th / 2f, 0), new Vector3(span, th, span)) };
        // Angel an der Kante in Blickrichtung (-Z): Der Deckel klappt dorthin auf.
        return new BuildShape(frame, NoBoxes, Leaf: new BuildLeaf(new Vector3(0, 0, -span / 2f), Vector3.Right, -t.F("build.door.trap_open_deg"), flap, BaseClosed: true));
    }

    private static BuildShape Balcony(Tuning t)
    {
        var cell = t.F("build.grid_cell_m");
        var th = t.F("build.place.floor_thickness_m");
        var deck = new BuildBox(new Vector3(0, -th / 2f, 0), new Vector3(cell, th, cell));
        var beam = t.F("build.place.wall_thickness_m");
        return new BuildShape(new[]
        {
            deck,
            new BuildBox(new Vector3(-cell * 0.35f, -th - beam / 2f, 0), new Vector3(beam, beam, cell)),
            new BuildBox(new Vector3(cell * 0.35f, -th - beam / 2f, 0), new Vector3(beam, beam, cell)),
        }, new[] { deck });
    }

    // ------------------------------------------------------------------ Leiter, Podesttreppe, Wendeltreppe

    /// <summary>Kletterbereich der Leiter: steht auf der Kante (Vorderseite +Z), reicht eine Ebene hoch.</summary>
    public static BuildLadder LadderOf(Tuning t) => new(t.F("build.level_height_m"), t.F("build.ladder.half_width_m"), t.F("build.ladder.depth_m"));

    private static BuildShape Ladder(Tuning t)
    {
        var h = t.F("build.level_height_m");
        var half = t.F("build.ladder.half_width_m") * 0.6f;
        const float rail = 0.06f;
        // Mit Abstand vor der Wand, die evtl. auf derselben Kante steht. Die Kollision endet auf Deckenhoehe (Aussteigen auf eine Dachterrasse).
        var z = t.F("build.ladder.stand_m");
        var solid = t.F("build.wall_height_m") + t.F("build.place.floor_thickness_m");
        var list = new List<BuildBox>();
        foreach (var s in new[] { -1f, 1f }) list.Add(new BuildBox(new Vector3(s * half, h / 2f, z), new Vector3(rail, h, rail)));
        var gap = t.F("build.ladder.rung_gap_m");
        for (var y = gap; y < h; y += gap) list.Add(new BuildBox(new Vector3(0, y, z), new Vector3(2f * half, 0.04f, 0.04f)));
        return new BuildShape(list, new[] { new BuildBox(new Vector3(0, solid / 2f, z), new Vector3(2f * half + rail, solid, rail)) });
    }

    /// <summary>Schraeger Balken entlang Z zwischen zwei Hoehen: <paramref name="below"/> unter und <paramref name="above"/> ueber der Linie.</summary>
    private static BuildHull Bar(float x0, float x1, float z0, float y0, float z1, float y1, float below, float above)
    {
        Vector3[] At(float dy) => new[] { new Vector3(x0, y0 + dy, z0), new Vector3(x1, y0 + dy, z0), new Vector3(x1, y1 + dy, z1), new Vector3(x0, y1 + dy, z1) };
        return new BuildHull(At(-below), At(above));
    }

    /// <summary>
    /// Podesttreppe auf 2 x 3 Zellen: Antritt im Ursprung, erster Lauf nach -Z in der eigenen Zelle, Podest in der dritten Reihe,
    /// zweiter Lauf daneben (+X) zurueck. Austritt auf der Antrittskante, eine Ebene hoeher, nach +Z.
    /// </summary>
    private static BuildShape Switchback(Tuning t)
    {
        var cell = t.F("build.grid_cell_m");
        var (rise, th, half) = (t.F("build.level_height_m"), t.F("build.place.stair_thickness_m"), t.F("build.place.stair_width_m") / 2f);
        var (rail, rt) = (t.F("build.place.stair_rail_height_m"), t.F("build.place.stair_rail_thickness_m"));
        var run = 2f * cell;
        var (mid, end) = (rise / 2f, rise + t.F("build.place.stair_top_extra_m"));
        var hulls = new List<BuildHull>
        {
            Bar(-half, half, 0, 0, -run, mid, th, 0f),
            Bar(cell - half, cell + half, -run, mid, 0, end, th, 0f),
        };
        // Gelaender: aussen an beiden Laeufen, dazwischen an der Wange des zweiten Laufs; unten erst nach dem Antritt.
        var start = t.F("build.place.stair_rail_start_m");
        void Rail(float x, float z0, float y0, float z1, float y1) => hulls.Add(Bar(x - rt / 2f, x + rt / 2f, z0, y0, z1, y1, 0f, rail));
        Rail(-cell / 2f + rt / 2f, -start, mid * start / run, -run, mid);
        Rail(cell / 2f - rt / 2f, -start, mid * start / run, -run, mid);
        Rail(cell / 2f + rt / 2f, -run, mid, 0, end);
        Rail(1.5f * cell - rt / 2f, -run, mid, 0, end);
        var back = -run - cell;
        var boxes = new List<BuildBox>
        {
            new(new Vector3(cell / 2f, mid - th / 2f, -run - cell / 2f), new Vector3(2f * cell, th, cell)),
            new(new Vector3(cell / 2f, mid + rail / 2f, back + rt / 2f), new Vector3(2f * cell, rail, rt)),
            new(new Vector3(-cell / 2f + rt / 2f, mid + rail / 2f, -run - cell / 2f), new Vector3(rt, rail, cell)),
            new(new Vector3(1.5f * cell - rt / 2f, mid + rail / 2f, -run - cell / 2f), new Vector3(rt, rail, cell)),
        };
        return new BuildShape(boxes, boxes, Hulls: hulls);
    }

    /// <summary>
    /// Wendeltreppe auf 3 x 3 Zellen (Antrittszelle links vorne, Umriss quadratisch): Spindel in der Mitte, eine Drehung im
    /// Uhrzeigersinn. Vorne links ein ebener Antritt, dann drei Viertel Drehung Steigung, vorne rechts ein ebener Austritt eine Ebene
    /// hoeher; hinein geht es nach -Z, hinaus nach +Z. Die Kollision ist eine glatte Wendelflaeche.
    /// </summary>
    private static BuildShape Spiral(Tuning t)
    {
        var cell = t.F("build.grid_cell_m");
        var (rise, th) = (t.F("build.level_height_m"), t.F("build.place.stair_thickness_m"));
        var (rail, rt) = (t.F("build.place.stair_rail_height_m"), t.F("build.place.stair_rail_thickness_m"));
        var (pole, segments) = (t.F("build.spiral.pole_m"), t.I("build.spiral.segments"));
        var half = 1.5f * cell;
        var center = new Vector3(cell, 0, -half);
        var end = rise + t.F("build.place.stair_top_extra_m");
        // Winkel ab vorne (+Z), im Uhrzeigersinn von oben; Punkt auf dem Rand eines Quadrats mit halber Kante r
        Vector3 At(float r, float deg, float y)
        {
            var (x, z) = (-Mathf.Sin(Mathf.DegToRad(deg)), Mathf.Cos(Mathf.DegToRad(deg)));
            return center + new Vector3(x, 0, z) * (r / Mathf.Max(Mathf.Abs(x), Mathf.Abs(z))) + Vector3.Up * y;
        }
        var hulls = new List<BuildHull>();
        void Sector(float r0, float r1, float a, float b, float ya, float yb, float below, float above)
        {
            Vector3[] Ring(float dy) => new[] { At(r0, a, ya + dy), At(r1, a, ya + dy), At(r1, b, yb + dy), At(r0, b, yb + dy) };
            hulls.Add(new BuildHull(Ring(-below), Ring(above)));
        }
        const float from = 45f, to = 315f; // Ecken des Quadrats: Antritt davor, Austritt danach
        Sector(pole / 2f, half, 0f, from, 0f, 0f, th, 0f);
        Sector(pole / 2f, half, to, 360f, end, end, th, 0f);
        for (var i = 0; i < segments; i++)
        {
            var (a, b) = (Mathf.Lerp(from, to, i / (float)segments), Mathf.Lerp(from, to, (i + 1) / (float)segments));
            var (ya, yb) = (end * i / segments, end * (i + 1) / segments);
            Sector(pole / 2f, half - rt / 2f, a, b, ya, yb, th, 0f);
            Sector(half - rt, half, a, b, ya, yb, 0f, rail);
        }
        var boxes = new[]
        {
            new BuildBox(center + Vector3.Up * ((end + rail) / 2f), new Vector3(pole, end + rail, pole)),
            // Oben am Ende der Drehung: Gelaender quer, sonst laeuft man ueber den Antritt hinaus
            new BuildBox(center + new Vector3(-rt / 2f, end + rail / 2f, (pole / 2f + half) / 2f), new Vector3(rt, rail, half - pole / 2f)),
        };
        return new BuildShape(boxes, boxes, Hulls: hulls);
    }

    /// <summary>Farbe eines Quaders: sein Material, sonst die Grundfarbe des Teils.</summary>
    public static Color BoxColor(Tuning t, string? mat, Color main) =>
        mat is not null && t.Has($"build.place.colors.{mat}") ? Rgb(t.FArr($"build.place.colors.{mat}")) : main;

    /// <summary>Alle Quader und Koerper einer Gestalt als Punkte (Umriss).</summary>
    public static IEnumerable<Vector3> Corners(BuildBox b) =>
        from x in new[] { -0.5f, 0.5f } from y in new[] { -0.5f, 0.5f } from z in new[] { -0.5f, 0.5f } select b.Center + b.Size * new Vector3(x, y, z);

    /// <summary>Umriss der ganzen Gestalt (Bild) im Koordinatensystem des Teils.</summary>
    public static (Vector3 Min, Vector3 Max) Outline(BuildShape shape)
    {
        var (min, max) = (Vector3.Inf, -Vector3.Inf);
        var points = shape.Visual.SelectMany(Corners).Concat(shape.Hulls?.SelectMany(h => h.Points) ?? Enumerable.Empty<Vector3>())
            .Concat(shape.Leaf?.Boxes.SelectMany(Corners) ?? Enumerable.Empty<Vector3>());
        foreach (var p in points) (min, max) = (min.Min(p), max.Max(p));
        return (min, max);
    }
}
