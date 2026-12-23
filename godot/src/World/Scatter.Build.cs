using System.Collections.Generic;
using Godot;
using SmokeSpotters.Build;

namespace SmokeSpotters.World;

/// <summary>Keine Bueschel, Blumen und Farne durch gebaute Wege und tief liegende Boeden: Solche Stuecke verschwinden, solange die Zelle bedeckt ist.</summary>
public partial class Scatter
{
    private readonly record struct Piece(MultiMesh Mesh, int Index, Transform3D At);

    private const float Hidden = 0.0001f;
    private readonly Dictionary<(int X, int Z), List<Piece>> _soft = new();
    private readonly List<Vector3> _changed = new();
    private BuildService? _build;

    /// <summary>Weiches Kleinzeug merken (ohne Stamm und Kollision), nach Metern geordnet.</summary>
    private void Remember(MultiMesh mesh, int index, Transform3D at)
    {
        var key = Meter(at.Origin);
        if (!_soft.TryGetValue(key, out var list)) _soft[key] = list = new List<Piece>();
        list.Add(new Piece(mesh, index, at));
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
            foreach (var list in _soft.Values) Refresh(list);
        }
        if (_changed.Count == 0) return;
        // Bauzellen sind einen Meter gross, liegen aber versetzt zu den Metern hier: die Nachbarn mitnehmen.
        var keys = new HashSet<(int, int)>();
        foreach (var at in _changed)
            for (var dx = -1; dx <= 1; dx++)
                for (var dz = -1; dz <= 1; dz++)
                    keys.Add((Mathf.FloorToInt(at.X) + dx, Mathf.FloorToInt(at.Z) + dz));
        _changed.Clear();
        foreach (var key in keys)
            if (_soft.TryGetValue(key, out var list)) Refresh(list);
    }

    private void Refresh(List<Piece> list)
    {
        foreach (var piece in list)
        {
            var at = piece.At;
            piece.Mesh.SetInstanceTransform(piece.Index, _build!.CoversGround(at.Origin.X, at.Origin.Z) ? new Transform3D(at.Basis.Scaled(Vector3.One * Hidden), at.Origin) : at);
        }
    }
}
