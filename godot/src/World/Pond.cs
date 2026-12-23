using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Weiher in der Mulde der Strassenkehre (<c>tuning.json</c> → <c>pond</c>). Eine flache Wasserflaeche auf festem Pegel;
/// das Gelaende bildet das Ufer. Im Umkreis <c>clear_radius_m</c> stehen keine Tannen (ForestCollision, VegetationTint)
/// und keine Streuung (Scatter). Uferbewuchs kommt aus <c>pond.props</c>. Reine Darstellung, keine Kollision:
/// das Wasser ist hoechstens gut einen Meter tief, man watet hindurch.
/// </summary>
public partial class Pond : Node3D
{
    [Export] public NodePath WorldPath = "../World";

    /// <summary>Liegt der Punkt im freigeraeumten Kreis des Weihers?</summary>
    public static bool InClear(Tuning t, float x, float z)
    {
        if (!t.Has("pond.center_xz")) return false;
        var c = t.FArr("pond.center_xz");
        var r = t.F("pond.clear_radius_m");
        return (x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]) < r * r;
    }

    /// <summary>Wasserspiegel: Gelaendehoehe am tiefsten Punkt plus Wassertiefe.</summary>
    public static float Level(Tuning t, TerrainSampler terrain)
    {
        var low = t.FArr("pond.deepest_xz");
        return terrain.HeightAt(low[0], low[1]) + t.F("pond.depth_m");
    }

    /// <summary>Wassertiefe ueber der ganzen Flaeche als Bild (Meter, negativ = Land), Bildmitte je Zelle.</summary>
    private static ImageTexture DepthMap(TerrainSampler terrain, float[] center, float[] size, float level, float cell)
    {
        var (w, h) = (Mathf.CeilToInt(size[0] / cell), Mathf.CeilToInt(size[1] / cell));
        var img = Image.CreateEmpty(w, h, false, Image.Format.Rf);
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++)
            {
                var depth = level - terrain.HeightAt(center[0] + ((x + 0.5f) / w - 0.5f) * size[0], center[1] + ((y + 0.5f) / h - 0.5f) * size[1]);
                img.SetPixel(x, y, new Color(depth, 0f, 0f));
            }
        return ImageTexture.CreateFromImage(img);
    }

    public override void _Ready()
    {
        var t = GameData.Tuning;
        if (TerrainSampler.Find(GetNode(WorldPath)) is not { } terrain) return;
        var c = t.FArr("pond.center_xz");
        var size = t.FArr("pond.size_m");
        var level = Level(t, terrain);
        Position = new Vector3(c[0], level, c[1]);

        var material = new ShaderMaterial { Shader = Res.Load<Shader>(t.S("pond.shader")) };
        foreach (var key in new[] { "color_shallow", "color_deep", "color_foam", "color_sky" })
        {
            var v = t.FArr($"pond.{key}");
            material.SetShaderParameter(key, new Color(v[0], v[1], v[2]));
        }
        foreach (var key in new[] { "deep_m", "foam_m", "shore_m", "ripple_m", "ripple_speed", "ripple_strength", "alpha_shallow", "alpha_deep", "wave_m", "wave_strength", "fresnel_power", "sky_mix", "roughness", "specular" })
            material.SetShaderParameter(key, t.F($"pond.{key}"));
        material.SetShaderParameter("ground_tex", DepthMap(terrain, c, size, level, t.F("pond.depth_cell_m")));
        AddChild(new MeshInstance3D
        {
            Name = "Water", Mesh = new PlaneMesh { Size = new Vector2(size[0], size[1]) }, MaterialOverride = material,
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });

        // Uferbewuchs: Modell, Lage x/z in der Welt, Drehung in Grad, Skala. Hoehe = Wasserspiegel.
        var placed = 0;
        for (var i = 0; i < t.Count("pond.props"); i++)
        {
            var model = t.S($"pond.props.{i}.model");
            if (!ModelLib.Exists(model)) continue;
            foreach (var at in Enumerable.Range(0, t.Count($"pond.props.{i}.at")).Select(k => t.FArr($"pond.props.{i}.at.{k}")))
            {
                var node = Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>();
                node.Position = new Vector3(at[0] - c[0], 0f, at[1] - c[1]);
                node.Rotation = new Vector3(0, Mathf.DegToRad(at[2]), 0);
                node.Scale = Vector3.One * at[3];
                Wind.Apply(model, node);
                AddChild(node);
                placed++;
            }
        }
        GD.Print($"[Welt] Weiher bei {c[0]:0.0}/{c[1]:0.0}, Pegel {level:0.00}, {placed} Uferteile");
    }
}
