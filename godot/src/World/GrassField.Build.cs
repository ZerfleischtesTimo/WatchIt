using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;

namespace SmokeSpotters.World;

/// <summary>Kein Gras durch Wege und tief liegende Boeden: Kacheln neu bauen, wo sich etwas geaendert hat.</summary>
public partial class GrassField
{
    private BuildService? _build;
    private readonly HashSet<(int, int)> _dirty = new();

    /// <summary>Je Bild: am Bausystem anhaengen, geaenderte Kacheln zurueckgeben (sie entstehen im selben Bild neu, die naechsten zuerst).</summary>
    private void FollowBuild()
    {
        if (!ReferenceEquals(_build, BuildService.Current))
        {
            _build = BuildService.Current;
            if (_build is not null) _build.CoverChanged += at => _dirty.Add(VegetationTint.ChunkOf(at.X, at.Z, _tile));
            ReleaseAll();
        }
        if (_dirty.Count == 0) return;
        foreach (var tile in _active.Where(kv => _dirty.Contains(kv.Key)).Select(kv => kv.Value).ToList()) Release(tile);
        _dirty.Clear();
    }

    private bool Covered(float x, float z) => _build is not null && IsInstanceValid(_build) && _build.CoversGround(x, z);
}
