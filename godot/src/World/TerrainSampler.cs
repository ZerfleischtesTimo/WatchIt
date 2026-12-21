using System.Linq;
using Godot;

namespace SmokeSpotters.World;

/// <summary>Gelaendehoehe aus der Hoehenkarten-Kollision der Welt (ohne Physik-Abfrage, darum auf allen Peers gleich).</summary>
public sealed class TerrainSampler
{
    private readonly float[] _data;
    private readonly int _width, _depth;
    private readonly Transform3D _toWorld, _toLocal;

    // Fern-Gelaende: regelmaessiges Raster aus dem Mesh (Zeile = Z, Spalte = X), nur Darstellung, keine Kollision
    private Vector3[] _far = System.Array.Empty<Vector3>();
    private int _farN;
    private Transform3D _farToLocal = Transform3D.Identity;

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
        if (node is null) return null;
        var sampler = new TerrainSampler(node, (HeightMapShape3D)node.Shape);
        if (root.FindChild("TerrainFar", true, false) is MeshInstance3D { Mesh: ArrayMesh mesh } far && mesh.GetSurfaceCount() > 0)
        {
            sampler._far = mesh.SurfaceGetArrays(0)[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            sampler._farN = Mathf.RoundToInt(Mathf.Sqrt(sampler._far.Length));
            sampler._farToLocal = far.GlobalTransform.AffineInverse();
            if (sampler._farN < 2 || sampler._farN * sampler._farN != sampler._far.Length) sampler._far = System.Array.Empty<Vector3>();
        }
        return sampler;
    }

    /// <summary>Hoehe (Welt-Y) an der Stelle x/z, bilinear zwischen den Stuetzpunkten.</summary>
    public float HeightAt(float x, float z)
    {
        var local = _toLocal * new Vector3(x, 0f, z);
        if (_far.Length > 0 && (Mathf.Abs(local.X) > (_width - 1) / 2f || Mathf.Abs(local.Z) > (_depth - 1) / 2f)) return FarHeightAt(x, z);
        var fx = Mathf.Clamp(local.X + (_width - 1) / 2f, 0f, _width - 1.001f);
        var fz = Mathf.Clamp(local.Z + (_depth - 1) / 2f, 0f, _depth - 1.001f);
        int ix = (int)fx, iz = (int)fz;
        float tx = fx - ix, tz = fz - iz;
        var near = Mathf.Lerp(_data[iz * _width + ix], _data[iz * _width + ix + 1], tx);
        var far = Mathf.Lerp(_data[(iz + 1) * _width + ix], _data[(iz + 1) * _width + ix + 1], tx);
        return (_toWorld * new Vector3(local.X, Mathf.Lerp(near, far, tz), local.Z)).Y;
    }

    /// <summary>Ausserhalb der Hoehenkarte: Fern-Gelaende, bilinear zwischen den Stuetzpunkten des groben Rasters.</summary>
    private float FarHeightAt(float x, float z)
    {
        var p = _farToLocal * new Vector3(x, 0f, z);
        var min = _far[0];
        var cell = (_far[^1].X - min.X) / (_farN - 1);
        var fx = Mathf.Clamp((p.X - min.X) / cell, 0f, _farN - 1.001f);
        var fz = Mathf.Clamp((p.Z - min.Z) / cell, 0f, _farN - 1.001f);
        int ix = (int)fx, iz = (int)fz;
        float tx = fx - ix, tz = fz - iz;
        var near = Mathf.Lerp(_far[iz * _farN + ix].Y, _far[iz * _farN + ix + 1].Y, tx);
        var next = Mathf.Lerp(_far[(iz + 1) * _farN + ix].Y, _far[(iz + 1) * _farN + ix + 1].Y, tx);
        return Mathf.Lerp(near, next, tz);
    }
}
