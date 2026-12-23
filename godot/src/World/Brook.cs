using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Bach im Osten (<c>tuning.brook</c>): Quelle am Fuss des Turmhuegels, Muendung im See. Bett und Mittellinie macht <c>tools/world/shape_brook.py</c>,
/// das Wasserband backt <c>bake_world.gd -- --brook</c> nach <c>brook.res</c> (Mittellinie als Metadaten). Hier: Material, Uferbewuchs
/// als MultiMesh und die Abfragen «liegt das im Bach?» und «wie hoch steht das Wasser?».
/// </summary>
public partial class Brook : Node3D
{
    private const string MeshPath = "res://assets/map/brook.res";
    private static Vector3[]? _line;      // x, Spiegel, z
    private static float[] _half = System.Array.Empty<float>(), _rush = System.Array.Empty<float>();
    private static Rect2 _bounds;

    [Export] public NodePath WorldPath { get; set; } = "../World";

    /// <summary>Mittellinie des Bachs, von der Quelle zur Muendung (y = Wasserspiegel).</summary>
    public static Vector3[] Line { get { Load(); return _line!; } }

    /// <summary>Halbe Breite des Wassers je Punkt der Mittellinie.</summary>
    public static float[] Half { get { Load(); return _half; } }

    private static void Load()
    {
        if (_line is not null) return;
        var mesh = ResourceLoader.Exists(MeshPath) ? Res.Load<ArrayMesh>(MeshPath) : null;
        if (mesh is null || !mesh.HasMeta("line")) { _line = System.Array.Empty<Vector3>(); return; }
        (_line, _half, _rush) = (mesh.GetMeta("line").AsVector3Array(), mesh.GetMeta("half").AsFloat32Array(), mesh.GetMeta("rush").AsFloat32Array());
        _bounds = new Rect2(_line[0].X, _line[0].Z, 0f, 0f);
        foreach (var p in _line) _bounds = _bounds.Expand(new Vector2(p.X, p.Z));
        _bounds = _bounds.Grow(12f);
    }

    /// <summary>Naechster Punkt der Mittellinie und Abstand zum Wasserrand (negativ = im Wasser). Weit weg: (-1, unendlich).</summary>
    public static (int Index, float ToWater) Nearest(float x, float z)
    {
        Load();
        if (_line!.Length == 0 || !_bounds.HasPoint(new Vector2(x, z))) return (-1, float.MaxValue);
        var (best, at) = (float.MaxValue, -1);
        for (var i = 0; i < _line.Length; i++)
        {
            var (dx, dz) = (_line[i].X - x, _line[i].Z - z);
            var d = dx * dx + dz * dz;
            if (d < best) (best, at) = (d, i);
        }
        return (at, Mathf.Sqrt(best) - _half[at]);
    }

    /// <summary>Liegt die Stelle im Bach oder naeher als <paramref name="margin"/> am Wasser?</summary>
    public static bool InBed(float x, float z, float margin) => Nearest(x, z).ToWater < margin;

    /// <summary>Wasserspiegel am naechsten Punkt des Bachs.</summary>
    public static float LevelAt(float x, float z) => Nearest(x, z) is { Index: >= 0 } hit ? Line[hit.Index].Y : 0f;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        if (!t.Has("brook.points") || Line.Length == 0 || TerrainSampler.Find(GetNode(WorldPath)) is not { } terrain) return;
        var material = new ShaderMaterial { Shader = Res.Load<Shader>(t.S("brook.shader")) };
        foreach (var key in new[] { "color_shallow", "color_deep", "color_foam" })
        {
            var c = t.FArr($"brook.{key}");
            material.SetShaderParameter(key, new Color(c[0], c[1], c[2]));
        }
        foreach (var key in new[] { "alpha_shallow", "alpha_deep", "flow_mps", "rush_mps", "wave_strength", "foam_bank", "roughness", "specular" })
            material.SetShaderParameter(key, t.F($"brook.{key}"));
        AddChild(new MeshInstance3D { Name = "Water", Mesh = Res.Load<ArrayMesh>(MeshPath), MaterialOverride = material, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });

        var placed = 0;
        for (var i = 0; i < t.Count("brook.props"); i++) placed += Plant(t, i, terrain);
        GD.Print($"[Welt] Bach: {Line.Length * t.F("brook.step_m"):0} m, {placed} Uferteile");
    }

    /// <summary>Eine Sorte Uferbewuchs: im Schnitt alle every_m Meter eines, off = Abstand vom Wasserrand, auf zufaelliger Seite.</summary>
    private int Plant(Tuning t, int index, TerrainSampler terrain)
    {
        var p = $"brook.props.{index}";
        var model = t.S($"{p}.model");
        var (mesh, local) = Scatter.LoadMesh(model);
        if (mesh is null) return 0;
        var rng = new RandomNumberGenerator { Seed = (ulong)(t.I("scatter.seed") + 4001 * (index + 1)) };
        var (step, every, off, size, sink) = (t.F("brook.step_m"), t.F($"{p}.every_m"), t.FArr($"{p}.off_m"), t.FArr($"{p}.scale"), t.F($"{p}.sink_m"));
        var span = t.Has($"{p}.span") ? t.FArr($"{p}.span") : new[] { 0f, 1f };
        var (rush, chunk, half) = (t.Has($"{p}.rush") ? t.F($"{p}.rush") : 0f, t.F("brook.chunk_m"), t.F("scatter.core_half_m"));
        var keep = Enumerable.Range(0, t.Count("brook.keep_clear")).Select(k => t.FArr($"brook.keep_clear.{k}")).ToArray();
        var cells = new Dictionary<int, List<Transform3D>>();
        var count = 0;
        for (var i = 1; i < Line.Length - 1; i++)
        {
            var roll = rng.Randf();
            var (side, dist, yaw, scale, tip) = (rng.Randf() < 0.5f ? -1f : 1f, rng.RandfRange(off[0], off[1]), rng.Randf() * Mathf.Tau, rng.RandfRange(size[0], size[1]), rng.Randf());
            var u = i / (float)Line.Length;
            // Reissende Stellen ziehen Steine an (rush = Faktor), sonst gleichmaessig
            if (roll > step / every * (1f + rush * _rush[i]) || u < span[0] || u > span[1]) continue;
            var along = (Line[i + 1] - Line[i - 1]) with { Y = 0f };
            var across = along.Normalized().Cross(Vector3.Up) * side;
            var at = Line[i] + across * (_half[i] + dist);
            if (Mathf.Abs(at.X) > half || InBed(at.X, at.Z, off[0] - 0.05f) || keep.Any(k => new Vector2(at.X - k[0], at.Z - k[1]).Length() < k[2])) continue;
            at.Y = terrain.HeightAt(at.X, at.Z) - sink * scale;
            var key = Mathf.FloorToInt(i * step / chunk);
            if (!cells.TryGetValue(key, out var list)) cells[key] = list = new List<Transform3D>();
            list.Add(new Transform3D(new Basis(Vector3.Up, yaw).Scaled(Vector3.One * scale), at) * local);
            count++;
        }
        var shared = Wind.For(model, mesh);
        foreach (var (key, list) in cells)
        {
            var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = shared, InstanceCount = list.Count };
            for (var i = 0; i < list.Count; i++) mm.SetInstanceTransform(i, list[i]);
            var node = new MultiMeshInstance3D
            {
                Name = $"{model}_{index}_{key}", Multimesh = mm, VisibilityRangeEnd = t.F("brook.visibility_m"), VisibilityRangeEndMargin = t.F("scatter.visibility_margin_m"),
                CastShadow = t.B($"{p}.shadow") ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off,
            };
            RenderLayers.MarkBulk(node);
            AddChild(node);
        }
        return count;
    }
}
