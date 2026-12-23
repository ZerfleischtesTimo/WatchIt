using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Tuerstufen: Liegt der Boden hinter einer Haustuer (oder dem offenen Feld einer Veranda) hoeher als die Wiese, stehen davor von selbst
/// so viele Steinstufen wie noetig (<c>build.door_step</c>). Sie folgen allein aus dem, was gebaut ist, jeder Peer rechnet selbst;
/// anders als der Sockel sind sie fest, damit Spieler und Katze hinaufsteigen.
/// </summary>
public static class DoorSteps
{
    /// <summary>
    /// Stufen von der Tuer weg: Abstand der Trittmitte von der Bodenkante und Hoehe der Trittflaeche. Leer, wenn ein Schritt reicht
    /// (hoechstens <paramref name="rise"/>) oder mehr als <paramref name="most"/> Stufen noetig waeren (dort baut man eine Treppe).
    /// </summary>
    public static List<(float Out, float Top)> Flight(float floorY, Func<float, float> groundAt, float rise, float depth, float start, int most)
    {
        var steps = new List<(float, float)>();
        for (var n = 0; n <= most; n++)
        {
            // Hoehe der Wiese dort, wo man nach der letzten Stufe auftritt
            var drop = floorY - groundAt(start + depth * n);
            if (drop > rise * (n + 1)) continue;
            for (var i = 0; i < n; i++) steps.Add((start + depth * i, floorY - drop * (i + 1) / (n + 1)));
            break;
        }
        return steps;
    }
}

public partial class BuildService
{
    private StaticBody3D? _doorSteps;
    private readonly List<(int X, int Z)> _stepCells = new();

    /// <summary>Koerper aller Tuerstufen (null = noch keine): wer hinaufsteigt, darf ihn nicht fuer eine Wand halten.</summary>
    public Rid? DoorStepBody => _doorSteps?.GetRid();

    /// <summary>Alle gesetzten Teile und die Tuerstufen: was beim Pruefen der Statik nicht als fremder Halt zaehlt.</summary>
    private Godot.Collections.Array<Rid> OwnBodies()
    {
        var own = new Godot.Collections.Array<Rid>(_nodes.Values.Select(n => n.GetRid()));
        if (_doorSteps is not null) own.Add(_doorSteps.GetRid());
        return own;
    }

    /// <summary><paramref name="cells"/> = bodennahe Bodenzellen aus <see cref="RebuildFootings"/>, <paramref name="floors"/> = ihre Oberkanten.</summary>
    private void RebuildDoorSteps(IReadOnlySet<(int X2, int Z2, int H)> cells, IReadOnlyDictionary<(int X2, int Z2), (int H, float Y)> floors)
    {
        var t = GameData.Tuning;
        const string p = "build.door_step";
        if (_doorSteps is null) AddChild(_doorSteps = new StaticBody3D { Name = "DoorSteps", CollisionLayer = WorldLayer, CollisionMask = 0 });
        foreach (var child in _doorSteps.GetChildren()) { _doorSteps.RemoveChild(child); child.QueueFree(); }
        foreach (var cell in _stepCells) CoverCell(cell, Grid.World(2 * cell.X, 2 * cell.Z, 0), -1);
        _stepCells.Clear();

        var doors = new HashSet<(int X2, int Z2, int H)>();
        foreach (var piece in _pieces.Values)
            if (piece.Tag.Length == 0 && GameData.Db.PartById.TryGetValue(piece.Id, out var part) && part.Slot == BuildCatalog.SlotWall && part.Opening is "door" or "porch")
                doors.Add(Grid.Key(piece.Pos));
        var (depth, wide, size) = (t.F($"{p}.depth_m"), t.F($"{p}.width_m"), t.FArr($"{p}.size_m"));
        var places = new List<Transform3D>();
        foreach (var spot in Footings.Around(cells).Where(s => !s.Pier && doors.Contains((s.X2, s.Z2, s.H))))
        {
            var edge = Grid.World(spot.X2, spot.Z2, spot.H) with { Y = floors[(spot.X2 - spot.Dx, spot.Z2 - spot.Dz)].Y };
            var outward = new Vector3(spot.Dx, 0f, spot.Dz);
            var basis = new Basis(Vector3.Up, Mathf.Atan2(outward.X, outward.Z));
            var steps = DoorSteps.Flight(edge.Y, d => GroundY(edge.X + outward.X * d, edge.Z + outward.Z * d), t.F($"{p}.rise_m"), depth, t.F($"{p}.start_m"), t.I($"{p}.max"));
            if (steps.Any(s => StepBlocked(edge + outward * s.Out, size[0] / 2f, size[2] / 2f, basis))) continue;
            // Neben einer zweiten Tuer gerade so breit wie das Feld, dann schliessen die Stufen aneinander an
            var beside = doors.Contains((spot.X2 + 2 * spot.Dz, spot.Z2 + 2 * spot.Dx, spot.H)) || doors.Contains((spot.X2 - 2 * spot.Dz, spot.Z2 - 2 * spot.Dx, spot.H));
            var scale = beside ? Grid.Cell / size[0] : wide / size[0];
            for (var i = 0; i < steps.Count; i++)
            {
                var top = (edge + outward * steps[i].Out) with { Y = steps[i].Top };
                places.Add(new Transform3D(basis * new Basis(Vector3.Up, i % 2 * Mathf.Pi) * Basis.FromScale(new Vector3(scale, 1f, 1f)), top));
                _doorSteps.AddChild(new CollisionShape3D
                {
                    Shape = new BoxShape3D { Size = new Vector3(size[0] * scale, size[1], size[2]) }, Transform = new Transform3D(basis, top + Vector3.Down * (size[1] / 2f)),
                });
                var cell = Grid.CellOf(top);
                if (_stepCells.Contains(cell)) continue;
                _stepCells.Add(cell);
                CoverCell(cell, Grid.World(2 * cell.X, 2 * cell.Z, 0), 1);
            }
        }
        if (CmdArgs.Has("list-corners")) GD.Print($"[Bau] Tuerstufen: {places.Count}");
        if (places.Count == 0 || Scatter.LoadMesh(t.S($"{p}.model")).Item1 is not { } mesh) return;
        var multi = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = places.Count };
        for (var k = 0; k < places.Count; k++) multi.SetInstanceTransform(k, places[k]);
        _doorSteps.AddChild(new MultiMeshInstance3D { Name = "Steps", Multimesh = multi });
        RenderLayers.MarkShelter(_doorSteps);
        WetSheen.Mark(_doorSteps, WetSheen.Face.All);
    }

    /// <summary>Steht hier schon ein Moebel oder eine eigene Treppe? Dann laesst die Tuer den Platz, wie er ist.</summary>
    private bool StepBlocked(Vector3 at, float halfWide, float halfDeep, Basis turn)
    {
        foreach (var piece in _pieces.Values)
        {
            var reach = 0f;
            if (GameData.Db.FurnitureById.TryGetValue(piece.Id, out var def))
            {
                if (BuildCatalog.Find(_entries, piece.Id) is { OnWall: true }) continue;
                reach = Mathf.Min(def.Footprint[0], def.Footprint[1]) / 2f;
            }
            else if (!GameData.Db.PartById.TryGetValue(piece.Id, out var part) || part.Slot != BuildCatalog.SlotStair) continue;
            var local = turn.Inverse() * (piece.Pos - at);
            if (Mathf.Abs(local.Y) < GameData.Tuning.F("build.door_step.clear_up_m") && Mathf.Abs(local.X) < halfWide + reach && Mathf.Abs(local.Z) < halfDeep + reach) return true;
        }
        return false;
    }
}
