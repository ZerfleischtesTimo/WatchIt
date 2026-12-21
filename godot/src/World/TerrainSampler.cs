using System.Linq;
using Godot;

namespace SmokeSpotters.World;

/// <summary>Gelaendehoehe aus der Hoehenkarten-Kollision der Welt (ohne Physik-Abfrage, darum auf allen Peers gleich).</summary>
public sealed class TerrainSampler
{
    private readonly float[] _data;
    private readonly int _width, _depth;
    private readonly Transform3D _toWorld, _toLocal;

    private TerrainSampler(CollisionShape3D node, HeightMapShape3D shape)
    {
        _data = shape.MapData;
        _width = shape.MapWidth;
        _depth = shape.MapDepth;
        _toWorld = node.GlobalTransform;
        _toLocal = _toWorld.AffineInverse();
    }

    public static TerrainSampler? Find(Node root)
    {
        var node = root.FindChildren("*", nameof(CollisionShape3D), true, false).OfType<CollisionShape3D>()
            .FirstOrDefault(c => c.Shape is HeightMapShape3D);
        return node is null ? null : new TerrainSampler(node, (HeightMapShape3D)node.Shape);
    }

    /// <summary>Hoehe (Welt-Y) an der Stelle x/z, bilinear zwischen den Stuetzpunkten.</summary>
    public float HeightAt(float x, float z)
    {
        var local = _toLocal * new Vector3(x, 0f, z);
        var fx = Mathf.Clamp(local.X + (_width - 1) / 2f, 0f, _width - 1.001f);
        var fz = Mathf.Clamp(local.Z + (_depth - 1) / 2f, 0f, _depth - 1.001f);
        int ix = (int)fx, iz = (int)fz;
        float tx = fx - ix, tz = fz - iz;
        var near = Mathf.Lerp(_data[iz * _width + ix], _data[iz * _width + ix + 1], tx);
        var far = Mathf.Lerp(_data[(iz + 1) * _width + ix], _data[(iz + 1) * _width + ix + 1], tx);
        return (_toWorld * new Vector3(local.X, Mathf.Lerp(near, far, tz), local.Z)).Y;
    }
}
