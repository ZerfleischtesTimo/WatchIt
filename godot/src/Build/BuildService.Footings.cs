using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Sockel unter bodennahen Boeden: Ein Boden liegt auf der naechsten Hoehenstufe ueber dem Grund, darunter bliebe Luft und das Haus schwebte.
/// Unter jedem Aussenrand steht darum eine Feldsteinmauer, an jeder vorstehenden Ecke ein Pfeiler, beides bis unter das Gelaende
/// (<c>build.footing</c>). Reines Bild, folgt allein aus den gesetzten Boeden, jeder Peer rechnet selbst.
/// </summary>
public static class Footings
{
    /// <summary>Mauer (Kantenmitte) oder Pfeiler (Ecke), <c>Dir</c> = Richtung nach aussen in Rasterschritten.</summary>
    public readonly record struct Spot(int X2, int Z2, int H, int Dx, int Dz, bool Pier);

    /// <summary>Aussenraender und vorstehende Ecken der Bodenzellen <paramref name="cells"/> (Zellmitten, gleiche Stufe = zusammenhaengend).</summary>
    public static List<Spot> Around(IReadOnlySet<(int X2, int Z2, int H)> cells)
    {
        var spots = new List<Spot>();
        foreach (var (x, z, h) in cells.OrderBy(c => c.X2).ThenBy(c => c.Z2).ThenBy(c => c.H))
        {
            bool Open(int dx, int dz) => !cells.Contains((x + 2 * dx, z + 2 * dz, h));
            foreach (var (dx, dz) in new[] { (1, 0), (-1, 0), (0, 1), (0, -1) })
                if (Open(dx, dz)) spots.Add(new Spot(x + dx, z + dz, h, dx, dz, false));
            foreach (var (dx, dz) in new[] { (1, 1), (1, -1), (-1, 1), (-1, -1) })
                if (Open(dx, 0) && Open(0, dz)) spots.Add(new Spot(x + dx, z + dz, h, dx, dz, true));
        }
        return spots;
    }
}

public partial class BuildService
{
    private Node3D? _footings;

    private void RebuildFootings()
    {
        if (_terrain is null) return;
        if (_footings is null) AddChild(_footings = new Node3D { Name = "Footings" });
        foreach (var child in _footings.GetChildren()) child.QueueFree();
        var t = GameData.Tuning;
        const string p = "build.footing";
        var (thick, max, sink, height, inset) = (t.F("build.place.floor_thickness_m"), t.F($"{p}.max_drop_m"), t.F($"{p}.sink_m"), t.F($"{p}.height_m"), t.F($"{p}.inset_m"));

        // Unterster Boden je Zelle, wenn der Grund nah darunter liegt. Der Turm hat sein eigenes Geruest (Startteile tragen ein Tag).
        var lowest = new Dictionary<(int X2, int Z2), (int H, float Y)>();
        foreach (var piece in _pieces.Values)
        {
            if (piece.Tag.Length > 0 || !GameData.Db.PartById.TryGetValue(piece.Id, out var part) || part.Slot != BuildCatalog.SlotFloor) continue;
            var key = Grid.Key(piece.Pos);
            if (!lowest.TryGetValue((key.X2, key.Z2), out var old) || key.H < old.H) lowest[(key.X2, key.Z2)] = (key.H, piece.Pos.Y);
        }
        var cells = new HashSet<(int X2, int Z2, int H)>();
        foreach (var ((x2, z2), (h, y)) in lowest)
        {
            var at = Grid.World(x2, z2, h);
            if (y - thick - _terrain.HeightAt(at.X, at.Z) <= max) cells.Add((x2, z2, h));
        }
        RebuildDoorSteps(cells, lowest);
        if (cells.Count == 0) return;

        var models = new[] { t.S($"{p}.wall_a"), t.S($"{p}.wall_b"), t.S($"{p}.pier") };
        var places = models.Select(_ => new List<Transform3D>()).ToArray();
        foreach (var s in Footings.Around(cells))
        {
            var pos = Grid.World(s.X2, s.Z2, s.H);
            var outward = new Vector3(s.Dx, 0f, s.Dz);
            var along = new Vector3(s.Dz, 0f, s.Dx) * (Grid.Cell / 2f);
            var ground = s.Pier ? _terrain.HeightAt(pos.X, pos.Z)
                : Mathf.Min(_terrain.HeightAt(pos.X - along.X, pos.Z - along.Z), _terrain.HeightAt(pos.X + along.X, pos.Z + along.Z));
            pos -= outward * inset;
            var basis = new Basis(Vector3.Up, s.Pier ? 0f : Mathf.Atan2(outward.X, outward.Z));
            var top = pos.Y - thick;
            for (var i = 0; i < t.I($"{p}.max_rows") && (i == 0 || top > ground - sink); i++, top -= height)
                places[s.Pier ? 2 : Mathf.PosMod(s.X2 + s.Z2 + i, 4) < 2 ? 0 : 1].Add(new Transform3D(basis, pos with { Y = top }));
        }
        for (var i = 0; i < models.Length; i++)
        {
            if (places[i].Count == 0 || Scatter.LoadMesh(models[i]).Item1 is not { } mesh) continue;
            var multi = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = places[i].Count };
            for (var k = 0; k < places[i].Count; k++) multi.SetInstanceTransform(k, places[i][k]);
            _footings.AddChild(new MultiMeshInstance3D { Name = $"Footing{i}", Multimesh = multi });
        }
        World.RenderLayers.MarkShelter(_footings);
        World.WetSheen.Mark(_footings, World.WetSheen.Face.All);
        if (CmdArgs.Has("list-corners")) GD.Print($"[Bau] Sockel: {cells.Count} Zellen, {places.Sum(l => l.Count)} Stuecke");
    }
}
