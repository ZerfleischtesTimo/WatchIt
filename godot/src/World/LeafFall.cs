using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Stimmung in der Luft (<c>tuning.json</c> → <c>leaves</c>): wenige fallende Blaetter, die mit dem Wind treiben und
/// trudeln, und feine helle Schwebeteilchen im Gegenlicht. Beide Teilchenwolken folgen der Kamera; die Teilchen selbst
/// bleiben in der Welt stehen. Im Wald faellt mehr Laub als auf der Wiese. Reine Darstellung, ohne Renderer (Tests)
/// oder mit <c>leaves.enabled</c> false passiert nichts.
/// </summary>
public partial class LeafFall : Node3D
{
    private GpuParticles3D? _leaves, _dust;
    private Vector3 _leafOffset;
    private float _meadowRatio, _interval;
    private double _timer;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        if (!t.B("leaves.enabled") || DisplayServer.GetName() == "headless") { SetProcess(false); return; }
        TopLevel = true;
        var wind = Vector2.FromAngle(Mathf.DegToRad(t.F("wind.dir_deg")));
        _meadowRatio = t.F("leaves.meadow_ratio");
        _interval = t.F("leaves.ratio_interval_s");

        // Laub
        var life = t.F("leaves.lifetime_s");
        var box = t.FArr("leaves.box_m");
        var velocity = new Vector3(wind.X * t.F("leaves.wind_mps"), -t.F("leaves.fall_mps"), wind.Y * t.F("leaves.wind_mps"));
        var spread = t.F("leaves.speed_spread");
        var colors = Palette(t);
        var gradient = new Gradient { InterpolationMode = Gradient.InterpolationModeEnum.Constant };
        gradient.Offsets = Enumerable.Range(0, colors.Length).Select(i => i / (float)colors.Length).ToArray();
        gradient.Colors = colors;
        var leafMaterial = new ShaderMaterial { Shader = Res.Load<Shader>(t.S("leaves.shader")) };
        foreach (var key in new[] { "spin", "swing_m", "swing_speed", "backlight" }) leafMaterial.SetShaderParameter(key, t.F($"leaves.{key}"));
        var size = t.FArr("leaves.size_m");
        var leaf = LeafMesh(size[0], size[1], t.F("leaves.fold_m"));
        leaf.SurfaceSetMaterial(0, leafMaterial);
        _leaves = new GpuParticles3D
        {
            Name = "Leaves", Amount = t.I("leaves.amount"), Lifetime = life, Preprocess = life, LocalCoords = false,
            DrawPasses = 1, DrawPass1 = leaf, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            VisibilityAabb = Around(box, velocity.Length() * life),
            ProcessMaterial = new ParticleProcessMaterial
            {
                EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
                EmissionBoxExtents = new Vector3(box[0], box[1], box[2]) * 0.5f,
                Direction = velocity.Normalized(), Spread = t.F("leaves.spread_deg"),
                InitialVelocityMin = velocity.Length() * (1f - spread), InitialVelocityMax = velocity.Length() * (1f + spread),
                Gravity = Vector3.Zero,
                ScaleMin = t.F("leaves.scale_min"), ScaleMax = t.F("leaves.scale_max"),
                ColorInitialRamp = new GradientTexture1D { Gradient = gradient, Width = 64 },
            },
        };
        // Die Box liegt ueber der Kamera und ein Stueck gegen den Wind, damit die Blaetter durchs Blickfeld treiben.
        _leafOffset = new Vector3(-velocity.X * life * 0.5f, t.F("leaves.height_m"), -velocity.Z * life * 0.5f);
        AddChild(_leaves);

        // Schwebeteilchen
        if (!t.B("leaves.dust.enabled")) return;
        var dustLife = t.F("leaves.dust.lifetime_s");
        var dustBox = t.FArr("leaves.dust.box_m");
        var dustMaterial = new ShaderMaterial { Shader = Res.Load<Shader>(t.S("leaves.dust.shader")) };
        var tint = t.FArr("leaves.dust.color");
        dustMaterial.SetShaderParameter("tint", new Color(tint[0], tint[1], tint[2]));
        foreach (var key in new[] { "opacity", "sun_boost", "sun_power", "drift_m" }) dustMaterial.SetShaderParameter(key, t.F($"leaves.dust.{key}"));
        var speed = t.F("leaves.dust.speed_mps");
        var drift = new Vector3(wind.X, 0f, wind.Y) * t.F("leaves.dust.wind_mps");
        _dust = new GpuParticles3D
        {
            Name = "Dust", Amount = t.I("leaves.dust.amount"), Lifetime = dustLife, Preprocess = dustLife, LocalCoords = false,
            DrawPasses = 1, DrawPass1 = new QuadMesh { Size = Vector2.One * t.F("leaves.dust.size_m"), Material = dustMaterial },
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            VisibilityAabb = Around(dustBox, (speed + drift.Length()) * dustLife),
            ProcessMaterial = new ParticleProcessMaterial
            {
                EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box,
                EmissionBoxExtents = new Vector3(dustBox[0], dustBox[1], dustBox[2]) * 0.5f,
                Direction = Vector3.Up, Spread = 180f,
                InitialVelocityMin = speed * 0.3f, InitialVelocityMax = speed,
                // Sanfter Zug in Windrichtung: Beschleunigung so, dass am Lebensende wind_mps erreicht ist.
                Gravity = drift / dustLife,
            },
        };
        AddChild(_dust);
    }

    public override void _Process(double delta)
    {
        if (_leaves is null || GetViewport().GetCamera3D() is not { } camera) return;
        var eye = camera.GlobalPosition;
        _leaves.GlobalPosition = eye + _leafOffset;
        if (_dust is not null) _dust.GlobalPosition = eye;

        _timer -= delta;
        if (_timer > 0) return;
        _timer = _interval;
        // Unter einem Dach faellt nichts neu herunter
        _leaves.Emitting = Build.BuildService.Current?.Sheltered(eye) != true;
        _leaves.AmountRatio = AmountRatio(GrassField.Current?.ForestShareAt(eye.X, eye.Z) ?? 1f, _meadowRatio);
    }

    /// <summary>Anteil der Laubmenge: auf der Wiese <paramref name="meadowRatio"/>, im Wald 1.</summary>
    public static float AmountRatio(float forestShare, float meadowRatio) =>
        Mathf.Lerp(Mathf.Clamp(meadowRatio, 0f, 1f), 1f, Mathf.Clamp(forestShare, 0f, 1f));

    /// <summary>Blattfarben aus <c>palette.json</c> (world) nach den Namen in <c>leaves.palette</c>; Unbekanntes entfaellt.</summary>
    public static Color[] Palette(Tuning t)
    {
        var world = GameData.Db.Palette["world"];
        var colors = Enumerable.Range(0, t.Count("leaves.palette"))
            .Select(i => world?[t.S($"leaves.palette.{i}")]?["hex"]?.GetValue<string>())
            .Where(hex => hex is not null).Select(hex => new Color(hex!)).ToArray();
        return colors.Length > 0 ? colors : new[] { Colors.White };
    }

    /// <summary>Sichtbarkeitsbox um die Wolke: Emissionsbox plus der Weg, den ein Teilchen im Leben zuruecklegt.</summary>
    private static Aabb Around(float[] box, float travel)
    {
        var half = new Vector3(box[0], box[1], box[2]) * 0.5f + Vector3.One * travel;
        return new Aabb(-half, half * 2f);
    }

    /// <summary>Halber Blattrand von der Spitze zum Stiel: halbe Breite und Lage entlang des Blatts, als Anteil von Breite und Laenge.</summary>
    private static readonly Vector2[] Rim = { new(0f, 0.5f), new(0.20f, 0.36f), new(0.40f, 0.16f), new(0.5f, -0.04f), new(0.40f, -0.22f), new(0.16f, -0.34f), new(0.03f, -0.38f), new(0.03f, -0.5f) };

    /// <summary>Blatt mit Spitze und Stiel, an der Mittelrippe geknickt. Liegt in der XY-Ebene, Mitte im Ursprung. UV: x = Abstand von der Rippe, y = laengs.</summary>
    private static ArrayMesh LeafMesh(float width, float length, float fold)
    {
        var tool = new SurfaceTool();
        tool.Begin(Mesh.PrimitiveType.Triangles);
        tool.SetNormal(Vector3.Back);
        void Point(Vector2 rim, float side)
        {
            tool.SetUV(new Vector2(side == 0f ? 0f : Mathf.Min(rim.X * 2f, 1f), 0.5f - rim.Y));
            tool.AddVertex(new Vector3(rim.X * width * side, rim.Y * length, Mathf.Abs(side) * rim.X * 2f * fold));
        }
        foreach (var side in new[] { -1f, 1f })
            for (var i = 0; i + 1 < Rim.Length; i++)
            {
                Point(Rim[i], 0f); Point(Rim[i], side); Point(Rim[i + 1], side);
                Point(Rim[i], 0f); Point(Rim[i + 1], side); Point(Rim[i + 1], 0f);
            }
        return tool.Commit();
    }
}
