using System.Collections.Generic;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>Keine Bueschel, Blumen und Farne durch gebaute Wege und tief liegende Boeden: Solche Stuecke verschwinden, solange die Zelle bedeckt ist.</summary>
public partial class Scatter
{
    private readonly record struct Piece(MultiMesh Mesh, int Index, Transform3D At, Vector3 Center, float Radius);

    private const float Hidden = 0.0001f;
    private readonly Dictionary<(int X, int Z), List<Piece>> _soft = new();
    private readonly List<Vector3> _changed = new();
    private BuildService? _build;
    private float _softReach;

    /// <summary>Weiches Kleinzeug merken (ohne Stamm und Kollision), nach Metern geordnet.</summary>
    private void Remember(MultiMesh mesh, int index, Transform3D at, Transform3D parent)
    {
        // Breite des Busches, nicht nur sein Mittelpunkt: sonst ragen Zweige vom Rand her durch Boden und Wand
        var box = parent * at * mesh.Mesh.GetAabb();
        var radius = Mathf.Max(box.Size.X, box.Size.Z) * 0.5f * GameData.Tuning.F("scatter.build_reach");
        _softReach = Mathf.Max(_softReach, radius);
        var key = Meter(box.GetCenter());
        if (!_soft.TryGetValue(key, out var list)) _soft[key] = list = new List<Piece>();
        list.Add(new Piece(mesh, index, at, box.GetCenter(), radius));
    }

    private static (int X, int Z) Meter(Vector3 at) => (Mathf.FloorToInt(at.X), Mathf.FloorToInt(at.Z));

    public override void _Process(double delta)
    {
        if (_soft.Count == 0) return;
        if (!ReferenceEquals(_build, BuildService.Current))
        {
            _build = BuildService.Current;
            if (_build is null) return;
            _build.CoverChanged += _changed.Add;
            Adopt();
            foreach (var list in _soft.Values) Refresh(list);
        }
        if (_changed.Count == 0) return;
        // Bauzellen sind einen Meter gross, liegen aber versetzt zu den Metern hier: die Nachbarn mitnehmen, dazu so weit wie der breiteste Busch reicht.
        var reach = 1 + Mathf.CeilToInt(_softReach);
        var keys = new HashSet<(int, int)>();
        foreach (var at in _changed)
            for (var dx = -reach; dx <= reach; dx++)
                for (var dz = -reach; dz <= reach; dz++)
                    keys.Add((Mathf.FloorToInt(at.X) + dx, Mathf.FloorToInt(at.Z) + dz));
        _changed.Clear();
        foreach (var key in keys)
            if (_soft.TryGetValue(key, out var list)) Refresh(list);
    }

    private bool _adopted;

    /// <summary>Gebackene Buesche der Welt (<c>scatter.adopt</c>) ebenso behandeln wie die gestreuten.</summary>
    private void Adopt()
    {
        if (_adopted || DisplayServer.GetName() == "headless") return;
        _adopted = true;
        var t = GameData.Tuning;
        for (var i = 0; i < t.Count("scatter.adopt"); i++)
            if (GetParent().GetNodeOrNull<MultiMeshInstance3D>($"Vegetation/{t.S($"scatter.adopt.{i}")}") is { Multimesh: { } mm } node)
                for (var k = 0; k < mm.InstanceCount; k++) Remember(mm, k, mm.GetInstanceTransform(k), node.GlobalTransform);
    }

    private void Refresh(List<Piece> list)
    {
        foreach (var piece in list)
        {
            var at = piece.At;
            piece.Mesh.SetInstanceTransform(piece.Index, _build!.CoversGround(piece.Center.X, piece.Center.Z, piece.Radius) ? new Transform3D(at.Basis.Scaled(Vector3.One * Hidden), at.Origin) : at);
        }
    }
}
