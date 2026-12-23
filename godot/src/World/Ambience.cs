using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Leben ueber dem Boden (<c>tuning.json</c> → <c>ambience</c>): Nebelschwaden, die morgens und abends ueber Wiese und Wald
/// ziehen, Schmetterlinge am Tag, Gluehwuermchen am Abend. Alles haengt an festen Stellen im Gelaende (gleicher Zufall bei allen), bewegt sich nur
/// im Shader und blendet nach Uhrzeit und Wetter. Reine Darstellung; ohne Renderer (Tests) passiert nichts.
/// </summary>
public partial class Ambience : Node3D
{
    private ShaderMaterial? _mist, _lakeMist, _wings, _sparks;
    private double _timer;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        if (!t.B("ambience.enabled") || DisplayServer.GetName() == "headless" || TerrainSampler.Find(GetParent()) is not { } ground)
        {
            SetProcess(false);
            return;
        }
        var rng = new RandomNumberGenerator { Seed = (ulong)t.I("ambience.seed") };
        _mist = BuildMist(t, "ambience.mist", "Mist", Spots(t, "ambience.mist", ground, rng), rng);
        BuildButterflies(t, ground, rng);
        BuildFireflies(t, ground, rng);
        _lakeMist = BuildMist(t, "ambience.lake_mist", "LakeMist", OnLake(t, ground, rng), rng);
    }

    /// <summary>Stellen auf dem See (<c>ambience.lake_mist.area</c>): nur dort, wo wirklich Wasser steht.</summary>
    private static Vector3[] OnLake(Tuning t, TerrainSampler ground, RandomNumberGenerator rng)
    {
        var (area, level) = (t.FArr("ambience.lake_mist.area"), t.F("far_land.lake.level_y"));
        return Enumerable.Range(0, t.I("ambience.lake_mist.count")).Select(_ => new Vector3(rng.RandfRange(area[0], area[1]), level, rng.RandfRange(area[2], area[3])))
            .Where(p => FarLand.InLake(t, ground, p.X, p.Z)).ToArray();
    }

    private ShaderMaterial BuildMist(Tuning t, string p, string name, Vector3[] points, RandomNumberGenerator rng)
    {
        var wind = Vector2.FromAngle(Mathf.DegToRad(t.F("wind.dir_deg")));
        var mist = new ShaderMaterial { Shader = Res.Load<Shader>(t.S($"{p}.shader")) };
        mist.SetShaderParameter("noise_tex", Res.Load<Texture2D>(t.S($"{p}.noise")));
        mist.SetShaderParameter("wind_dir", wind);
        foreach (var key in new[] { "opacity", "drift_mps", "wander_m", "soft_m", "near_m", "far_m" }) mist.SetShaderParameter(key, t.F($"{p}.{key}"));
        var (width, height) = (t.FArr($"{p}.width_m"), t.FArr($"{p}.height_m"));
        // Die Schwade sitzt zur Haelfte ueber dem Boden; der Shader dreht sie zur Kamera.
        var mm = Multi(new QuadMesh { Size = Vector2.One, Material = mist }, points.Length, false);
        for (var i = 0; i < points.Length; i++)
        {
            var size = new Vector2(rng.RandfRange(width[0], width[1]), rng.RandfRange(height[0], height[1]));
            mm.Multimesh.SetInstanceTransform(i, new Transform3D(Basis.Identity.Scaled(new Vector3(size.X, size.Y, size.X)), points[i] + Vector3.Up * size.Y * t.F($"{p}.lift")));
            mm.Multimesh.SetInstanceCustomData(i, new Color(rng.Randf(), 0, 0));
        }
        mm.ExtraCullMargin = t.F($"{p}.wander_m") + width[1];
        mm.Name = name;
        AddChild(mm);
        return mist;
    }

    private void BuildButterflies(Tuning t, TerrainSampler ground, RandomNumberGenerator rng)
    {
        const string p = "ambience.butterflies";
        _wings = new ShaderMaterial { Shader = Res.Load<Shader>(t.S($"{p}.shader")) };
        foreach (var key in new[] { "flap_speed", "fly_speed" }) _wings.SetShaderParameter(key, t.F($"{p}.{key}"));
        var points = Spots(t, p, ground, rng);
        var colors = Enumerable.Range(0, t.Count($"{p}.colors")).Select(i => new Color(t.S($"{p}.colors.{i}"))).ToArray();
        var mm = Multi(Wings(t.F($"{p}.span_m"), _wings), points.Length, true);
        var (radius, height) = (t.FArr($"{p}.radius_m"), t.F($"{p}.height_m"));
        for (var i = 0; i < points.Length; i++)
        {
            mm.Multimesh.SetInstanceTransform(i, new Transform3D(Basis.Identity, points[i]));
            mm.Multimesh.SetInstanceColor(i, colors[rng.RandiRange(0, colors.Length - 1)]);
            mm.Multimesh.SetInstanceCustomData(i, new Color(rng.Randf(), rng.Randf(), rng.RandfRange(radius[0], radius[1]), height));
        }
        mm.ExtraCullMargin = radius[1] * 2f;
        mm.VisibilityRangeEnd = 0f;
        mm.Name = "Butterflies";
        AddChild(mm);
    }

    private void BuildFireflies(Tuning t, TerrainSampler ground, RandomNumberGenerator rng)
    {
        const string p = "ambience.fireflies";
        _sparks = new ShaderMaterial { Shader = Res.Load<Shader>(t.S($"{p}.shader")) };
        foreach (var key in new[] { "size_m", "min_angle", "fly_speed", "blink_s", "energy", "far_m" }) _sparks.SetShaderParameter(key, t.F($"{p}.{key}"));
        _sparks.SetShaderParameter("color", new Color(t.S($"{p}.color")));
        var points = Spots(t, p, ground, rng);
        var mm = Multi(new QuadMesh { Size = Vector2.One, Material = _sparks }, points.Length, false);
        var (radius, height) = (t.FArr($"{p}.radius_m"), t.F($"{p}.height_m"));
        for (var i = 0; i < points.Length; i++)
        {
            mm.Multimesh.SetInstanceTransform(i, new Transform3D(Basis.Identity, points[i]));
            mm.Multimesh.SetInstanceCustomData(i, new Color(rng.Randf(), rng.Randf(), rng.RandfRange(radius[0], radius[1]), height));
        }
        mm.ExtraCullMargin = radius[1] * 2f;
        mm.Name = "Fireflies";
        AddChild(mm);
    }

    private static MultiMeshInstance3D Multi(Mesh mesh, int count, bool colors) => new()
    {
        Multimesh = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, UseColors = colors, Mesh = mesh, InstanceCount = count },
        CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
    };

    /// <summary>Zufaellige Stellen im Ring <c>inner_m</c>..<c>outer_m</c>, innen dichter; <c>low_bias</c> waehlt aus mehreren Versuchen die tiefste (Nebel liegt in Mulden).</summary>
    private static Vector3[] Spots(Tuning t, string path, TerrainSampler ground, RandomNumberGenerator rng)
    {
        var (inner, outer, tries) = (t.F($"{path}.inner_m"), t.F($"{path}.outer_m"), t.I($"{path}.low_bias"));
        return Enumerable.Range(0, t.I($"{path}.count")).Select(_ => Enumerable.Range(0, tries).Select(_ =>
        {
            var at = Vector2.FromAngle(rng.RandfRange(0f, Mathf.Tau)) * Mathf.Lerp(inner, outer, rng.Randf());
            return new Vector3(at.X, ground.HeightAt(at.X, at.Y), at.Y);
        }).MinBy(v => v.Y)).ToArray();
    }

    /// <summary>Zwei Fluegel aus je vier Dreiecken (Vorder- und Hinterfluegel); UV.x = Abstand vom Koerper.</summary>
    private static ArrayMesh Wings(float span, Material material)
    {
        var half = span * 0.5f;
        var shape = new[] { new Vector2(0f, -0.18f), new Vector2(0.55f, -0.62f), new Vector2(1f, -0.52f), new Vector2(0.80f, 0.02f), new Vector2(0.72f, 0.42f), new Vector2(0.30f, 0.58f), new Vector2(0f, 0.22f) };
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        foreach (var side in new[] { -1f, 1f })
            for (var i = 1; i < shape.Length - 1; i++)
                foreach (var v in new[] { shape[0], shape[i], shape[i + 1] })
                {
                    st.SetUV(new Vector2(v.X, 0f));
                    st.SetNormal(Vector3.Up);
                    st.AddVertex(new Vector3(v.X * side * half, 0f, v.Y * half));
                }
        var mesh = st.Commit();
        mesh.SurfaceSetMaterial(0, material);
        return mesh;
    }

    public override void _Process(double delta)
    {
        _timer -= delta;
        if (_timer > 0) return;
        var t = GameData.Tuning;
        _timer = t.F("ambience.update_s");
        var hour = TimeService.Instance.Hour;
        var look = DayLight.WeatherLookNow();
        Show("Mist", _mist, Curve(t, "ambience.mist.hours", hour));
        Show("LakeMist", _lakeMist, Curve(t, "ambience.lake_mist.hours", hour));
        var dry = 1f - Mathf.Clamp(look.Rain * 4f, 0f, 1f);
        Show("Butterflies", _wings, Curve(t, "ambience.butterflies.hours", hour) * dry);
        Show("Fireflies", _sparks, Curve(t, "ambience.fireflies.hours", hour) * dry);
    }

    /// <summary>Menge setzen; bei 0 ganz ausblenden (die Schwaden kosten sonst Fuellrate, auch wenn man nichts sieht).</summary>
    private void Show(string node, ShaderMaterial? material, float amount)
    {
        if (GetNodeOrNull<Node3D>(node) is { } n) n.Visible = amount > 0.01f;
        material?.SetShaderParameter("amount", amount);
    }

    /// <summary>Stuetzstellen [[Stunde, Wert], ...] ueber den Tag, dazwischen linear, ueber Mitternacht zyklisch.</summary>
    public static float Curve(Tuning t, string path, float hour)
    {
        var n = t.Count(path);
        var next = 0;
        while (next < n && t.F($"{path}.{next}.0") <= hour) next++;
        var (a, b) = ((next + n - 1) % n, next % n);
        var (ha, hb) = (t.F($"{path}.{a}.0"), t.F($"{path}.{b}.0"));
        var span = Mathf.PosMod(hb - ha, 24f);
        return Mathf.Lerp(t.F($"{path}.{a}.1"), t.F($"{path}.{b}.1"), span > 0f ? Mathf.PosMod(hour - ha, 24f) / span : 0f);
    }
}
