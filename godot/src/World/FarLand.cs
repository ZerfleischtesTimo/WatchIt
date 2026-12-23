using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Land um die Kernkarte (<c>tuning.json</c> → <c>far_land</c>): der See im Osten und die Regeln fuer den Fernwald. Die Hoehen formt
/// <c>tools/world/shape_far.py</c>. Lichtungen und Birkenbestaende rechnen hier und in <c>terrain_far.gdshader</c> mit demselben Rauschen,
/// darum liegt unter jeder Luecke im Wald auch Wiese.
/// </summary>
public partial class FarLand : Node3D
{
    private static readonly string[] NoiseKeys = { "glade_m", "glade_from", "glade_to", "leaf_m", "leaf_from", "leaf_to" };
    private const float GladeOffset = 71f, LeafOffset = 31f; // wie im Shader

    public override void _Ready()
    {
        var t = GameData.Tuning;
        var c = t.FArr("far_land.lake.center_xz");
        var half = t.FArr("far_land.lake.half_m");
        var level = t.F("far_land.lake.level_y");
        if (GetNodeOrNull<MeshInstance3D>("../Terrain/TerrainFar")?.MaterialOverride is ShaderMaterial ground)
        {
            foreach (var key in NoiseKeys) ground.SetShaderParameter(key, t.F($"far_land.forest.{key}"));
            ground.SetShaderParameter("lake_center", new Vector2(c[0], c[1]));
            ground.SetShaderParameter("lake_half", new Vector2(half[0], half[1]));
            ground.SetShaderParameter("lake_level", level);
            var m = t.FArr("far_land.forest.meadows.0");
            ground.SetShaderParameter("meadow_at", new Vector4(m[0], m[1], m[2], m[3]));
        }
        var water = new ShaderMaterial { Shader = Res.Load<Shader>(t.S("far_land.lake.shader")) };
        foreach (var key in new[] { "color_deep", "color_tree" })
        {
            var v = t.FArr($"far_land.lake.{key}");
            water.SetShaderParameter(key, new Color(v[0], v[1], v[2]));
        }
        foreach (var key in new[] { "treeline_m", "wave_m", "wave_strength", "gust_m", "roughness_calm", "roughness_gust", "speed" })
            water.SetShaderParameter(key, t.F($"far_land.lake.{key}"));
        water.SetShaderParameter("lake_center", new Vector2(c[0], c[1]));
        water.SetShaderParameter("lake_half", new Vector2(half[0], half[1]));
        var margin = t.FArr("far_land.lake.margin_m");
        AddChild(new MeshInstance3D
        {
            Name = "Lake", Position = new Vector3(c[0], level, c[1]), MaterialOverride = water,
            Mesh = new PlaneMesh { Size = new Vector2(half[0] + margin[0], half[1] + margin[1]) * 2f },
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        PlaceHut(t, level, water);
        PlantShore(t);
        GD.Print($"[Welt] See bei {c[0]:0}/{c[1]:0}, Pegel {level:0.0}");
    }

    private StandardMaterial3D? _panes;
    private ShaderMaterial _water = null!;
    private float _glow, _streak, _checkS, _lit = -1f;
    private double _left;

    /// <summary>Fischerhaeuschen auf der Insel. Die Fenster bekommen ein eigenes Material, das mit den Lampen der Station angeht.</summary>
    private void PlaceHut(Tuning t, float level, ShaderMaterial water)
    {
        var at = t.FArr("far_land.hut.at_xz");
        var rgb = t.FArr("far_land.hut.glow_color");
        var color = new Color(rgb[0], rgb[1], rgb[2]);
        (_water, _glow, _streak, _checkS) = (water, t.F("far_land.hut.glow"), t.F("far_land.hut.streak"), t.F("far_land.hut.check_s"));
        water.SetShaderParameter("lamp_at", new Vector3(at[0], level + t.F("far_land.hut.lamp_y"), at[1]));
        water.SetShaderParameter("lamp_color", color);
        var hut = ModelLib.Visual(t.S("far_land.hut.model"), Vector3.One, color);
        (hut.Name, hut.Position, hut.Rotation) = ("Hut", new Vector3(at[0], level, at[1]), new Vector3(0f, Mathf.DegToRad(t.F("far_land.hut.yaw_deg")), 0f));
        AddChild(hut);
        _panes = new StandardMaterial3D { AlbedoColor = color * 0.35f, EmissionEnabled = true, Emission = color, EmissionEnergyMultiplier = 0f };
        var glass = t.S("far_land.hut.glass");
        foreach (var mi in hut.FindChildren("*", nameof(MeshInstance3D), true, false).Append(hut).OfType<MeshInstance3D>())
            for (var s = 0; s < (mi.Mesh?.GetSurfaceCount() ?? 0); s++)
                if (mi.Mesh!.SurfaceGetMaterial(s)?.ResourceName == glass) mi.SetSurfaceOverrideMaterial(s, _panes);
    }

    public override void _Process(double delta)
    {
        if (_panes is null || (_left -= delta) > 0) return;
        _left = _checkS;
        var lit = DayLight.LampNow();
        if (Mathf.IsEqualApprox(lit, _lit)) return;
        _lit = lit;
        _panes.EmissionEnergyMultiplier = _glow * lit;
        _water.SetShaderParameter("lamp_energy", _streak * lit);
    }

    /// <summary>Hoehe des Bodens ueber dem Seespiegel, falls die Stelle im Bereich des Sees liegt; sonst sehr hoch.</summary>
    public static float AboveLake(Tuning t, TerrainSampler terrain, float x, float z)
    {
        var c = t.FArr("far_land.lake.center_xz");
        var half = t.FArr("far_land.lake.half_m");
        var margin = t.FArr("far_land.lake.margin_m");
        if (Mathf.Abs(x - c[0]) > half[0] + margin[0] || Mathf.Abs(z - c[1]) > half[1] + margin[1]) return float.MaxValue;
        return terrain.HeightAt(x, z) - t.F("far_land.lake.level_y");
    }

    public static bool InLake(Tuning t, TerrainSampler terrain, float x, float z) => AboveLake(t, terrain, x, z) < 0f;

    /// <summary>Wo im Hinterland Baeume stehen und welche. Einmal gelesen, dann fuer Zehntausende Stellen gerechnet.</summary>
    public sealed class Forest
    {
        private readonly Tuning _t;
        private readonly TerrainSampler _terrain;
        private readonly float _gladeM, _gladeFrom, _gladeTo, _gladeTrees, _leafM, _leafFrom, _leafTo, _leafShare, _shore, _perTree;
        private readonly float[] _hut;
        private readonly float _hutClear;
        private readonly float[][] _meadows;
        private readonly Color _cool, _warm;
        private readonly FastNoiseLite _stands;

        public Forest(Tuning t, TerrainSampler terrain)
        {
            (_t, _terrain) = (t, terrain);
            float F(string key) => t.F($"far_land.forest.{key}");
            (_gladeM, _gladeFrom, _gladeTo, _gladeTrees) = (F("glade_m"), F("glade_from"), F("glade_to"), F("glade_trees"));
            (_leafM, _leafFrom, _leafTo, _leafShare) = (F("leaf_m"), F("leaf_from"), F("leaf_to"), F("leaf_share"));
            (_shore, _perTree) = (F("shore_clear_m"), F("per_tree"));
            (_hut, _hutClear) = (t.FArr("far_land.hut.at_xz"), t.F("far_land.hut.clear_m"));
            _meadows = Enumerable.Range(0, t.Count("far_land.forest.meadows")).Select(i => t.FArr($"far_land.forest.meadows.{i}")).ToArray();
            var (cool, warm) = (t.FArr("far_land.forest.stand_cool"), t.FArr("far_land.forest.stand_warm"));
            (_cool, _warm) = (new Color(cool[0], cool[1], cool[2]), new Color(warm[0], warm[1], warm[2]));
            _stands = new FastNoiseLite { Seed = t.I("scatter.seed"), Frequency = 1f / F("stand_m"), NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth };
        }

        /// <summary>Waechst hier ein Baum? <paramref name="roll"/> 0..1 laesst in Lichtungen einzelne stehen.</summary>
        public bool Grows(float x, float z, float roll)
        {
            var open = Mathf.SmoothStep(_gladeFrom, _gladeTo, Noise(x / _gladeM + GladeOffset, z / _gladeM + GladeOffset));
            foreach (var m in _meadows)
            {
                var (dx, dz) = ((x - m[0]) / m[2], (z - m[1]) / m[3]);
                // Rand ausgefranst, sonst steht der Wald in einer sauberen Ellipse
                if (dx * dx + dz * dz < 0.7f + 0.6f * Noise(x / 23f, z / 23f)) open = 1f;
            }
            var (hx, hz) = (x - _hut[0], z - _hut[1]);
            if (hx * hx + hz * hz < _hutClear * _hutClear) return false;
            return roll > open * (1f - _gladeTrees) && AboveLake(_t, _terrain, x, z) > _shore;
        }

        /// <summary>Steht hier eine Birke statt einer Tanne?</summary>
        public bool Leafy(float x, float z, float roll) =>
            roll < _leafShare * Mathf.SmoothStep(_leafFrom, _leafTo, Noise(x / _leafM + LeafOffset, z / _leafM + LeafOffset));

        /// <summary>Farbe des Bestands, je Baum etwas heller oder dunkler.</summary>
        public Color TintAt(float x, float z, float roll)
        {
            var tone = _cool.Lerp(_warm, Mathf.Clamp(0.5f + 0.9f * _stands.GetNoise2D(x, z), 0f, 1f));
            return tone * (1f + _perTree * (roll * 2f - 1f));
        }
    }

    /// <summary><c>gc_vnoise</c> aus <c>ground_noise.gdshaderinc</c>, gleiche Rechnung.</summary>
    public static float Noise(float x, float y)
    {
        var (ix, iy) = (Mathf.Floor(x), Mathf.Floor(y));
        var (fx, fy) = (x - ix, y - iy);
        (fx, fy) = (fx * fx * (3f - 2f * fx), fy * fy * (3f - 2f * fy));
        return Mathf.Lerp(Mathf.Lerp(Hash(ix, iy), Hash(ix + 1f, iy), fx), Mathf.Lerp(Hash(ix, iy + 1f), Hash(ix + 1f, iy + 1f), fx), fy);
    }

    private static float Hash(float x, float y)
    {
        var p = new Vector3(Fract(x * 0.1031f), Fract(y * 0.1031f), Fract(x * 0.1031f));
        var d = p.X * (p.Y + 33.33f) + p.Y * (p.Z + 33.33f) + p.Z * (p.X + 33.33f);
        p += new Vector3(d, d, d);
        return Fract((p.X + p.Y) * p.Z);
    }

    private static float Fract(float v) => v - Mathf.Floor(v);
}
