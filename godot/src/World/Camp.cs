using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Lagerplatz beim Turm: Feuerstelle mit Sitzstaemmen. Das Feuer brennt abends und nachts (gleiche Blendzeiten wie
/// die Kabinenlampe), mit kantigen Flammenzungen (Shader fire_flame), Funken und flackerndem Licht. Gekocht wird hier ueber
/// <see cref="Build.CraftService"/> (Kochstelle, <c>tuning.cook</c>); dabei lodert das Feuer kurz auf (<see cref="Flare"/>), auch am Tag.
/// Lage und Werte: <c>tuning.json</c> → <c>camp</c>.
/// </summary>
public partial class Camp : Node3D
{
    public static Camp? Current { get; private set; }

    [Export] public NodePath WorldPath = "../World";

    private float _flare;
    private OmniLight3D _light = null!;
    private Node3D _flames = null!;
    private ShaderMaterial _flameMat = null!;
    private CpuParticles3D _sparks = null!;
    private FastNoiseLite _flicker = new() { Frequency = 1f };
    private float _energy, _flickerShare, _flickerSpeed;
    private double _time;

    /// <summary>0 = aus, 1 = brennt voll.</summary>
    public float Burning { get; private set; }

    public override void _EnterTree() => Current = this;

    public override void _ExitTree()
    {
        if (Current == this) Current = null;
    }

    /// <summary>Das Feuer brennt ab jetzt mindestens so viele Sekunden (Kochen), die letzten <c>cook.flare_fade_s</c> blendet es aus.</summary>
    public void Flare(float seconds) => _flare = Mathf.Max(_flare, seconds);

    public override void _Ready()
    {
        var t = GameData.Tuning;
        var terrain = TerrainSampler.Find(GetNode(WorldPath));
        if (terrain is null) return;

        Vector3 Ground(float x, float z) => new(x, terrain.HeightAt(x, z), z);
        var xz = t.FArr("camp.fire_position_xz");
        var fire = new Node3D { Name = "Campfire", Position = Ground(xz[0], xz[1]) };
        AddChild(fire);
        fire.AddChild(ModelLib.Visual(t.S("camp.fire_model"), new Vector3(1f, 0.2f, 1f), new Color(0.4f, 0.4f, 0.4f)));

        for (var i = 0; i < t.Count("camp.seats"); i++)
        {
            var s = t.FArr($"camp.seats.{i}");   // x, z, Drehung in Grad
            var seat = ModelLib.Visual(t.S("camp.seat_model"), new Vector3(0.45f, 0.45f, 0.45f), new Color(0.4f, 0.3f, 0.2f));
            var holder = new Node3D { Name = $"Seat{i}", Position = Ground(s[0], s[1]), Rotation = new Vector3(0, Mathf.DegToRad(s[2]), 0) };
            holder.AddChild(seat);
            AddChild(holder);
        }

        // Kochstelle: Modelle relativ zur Feuermitte (Offset x/z, Drehung in Grad), reine Darstellung.
        for (var i = 0; i < t.Count("camp.props"); i++)
        {
            var o = t.FArr($"camp.props.{i}.offset_xz");
            var prop = new Node3D { Name = $"Prop{i}", Position = Ground(xz[0] + o[0], xz[1] + o[1]), Rotation = new Vector3(0, Mathf.DegToRad(t.F($"camp.props.{i}.yaw_deg")), 0) };
            prop.AddChild(ModelLib.Visual(t.S($"camp.props.{i}.model"), new Vector3(0.4f, 0.4f, 0.4f), new Color(0.2f, 0.2f, 0.2f)));
            AddChild(prop);
        }

        SetupGround(t, Ground);
        SetupGear(t, terrain, Ground);
        SetupTent(t, Ground);

        var rgb = t.FArr("camp.light_color");
        _energy = t.F("camp.light_energy");
        _flickerShare = t.F("camp.flicker_share");
        _flickerSpeed = t.F("camp.flicker_speed");
        _light = new OmniLight3D
        {
            Position = Vector3.Up * t.F("camp.light_height_m"), LightColor = new Color(rgb[0], rgb[1], rgb[2]),
            OmniRange = t.F("camp.light_range_m"), OmniAttenuation = t.F("camp.light_attenuation"), ShadowEnabled = true, Visible = false,
        };
        RenderLayers.SkipBulkShadows(_light);
        fire.AddChild(_light);

        (_flames, _flameMat) = Flames(t);
        _flames.Position = Vector3.Up * t.F("camp.flame_height_m");
        _flames.Visible = false;
        _sparks = Particles(t.I("camp.spark_amount"), t.F("camp.spark_lifetime_s"), t.F("camp.spark_size_m"), t.F("camp.spark_speed"), t.F("camp.spark_near_m"),
            new Vector3(0.12f, 0.05f, 0.12f), 25f,
            new[] { new Color(1f, 0.8f, 0.4f, 1f), new Color(1f, 0.45f, 0.1f, 1f), new Color(1f, 0.3f, 0.05f, 0f) });
        _sparks.Position = Vector3.Up * t.F("camp.flame_height_m");
        fire.AddChild(_flames);
        fire.AddChild(_sparks);
    }

    /// <summary>Flammenzungen mit ihrem Material (Lagerfeuer, offener Kamin). <c>burn</c> am Material: 0 = aus, 1 = brennt voll.</summary>
    public static (Node3D Root, ShaderMaterial Material) Flames(Tuning t, ShaderMaterial? shared = null)
    {
        var mat = shared;
        if (mat is null)
        {
            mat = new ShaderMaterial { Shader = Res.Load<Shader>("res://assets/shaders/fire_flame.gdshader") };
            foreach (var name in new[] { "color_core", "color_mid", "color_tip" })
            {
                var c = t.FArr($"camp.flame_{name}");
                mat.SetShaderParameter(name, new Color(c[0], c[1], c[2]));
            }
            foreach (var name in new[] { "energy", "sway_m", "speed", "stretch" }) mat.SetShaderParameter(name, t.F($"camp.flame_{name}"));
        }
        var root = new Node3D { Name = "Flames" };
        var sides = t.I("camp.flame_sides");
        for (var i = 0; i < t.Count("camp.flame_tongues"); i++)
        {
            var f = t.FArr($"camp.flame_tongues.{i}");   // x, z, Hoehe, Radius, Phase
            var tongue = new MeshInstance3D
            {
                Name = $"Tongue{i}", Mesh = TongueMesh(f[2], f[3], sides, i), MaterialOverride = mat,
                Position = new Vector3(f[0], 0f, f[1]), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            };
            tongue.SetInstanceShaderParameter("phase", f[4]);
            root.AddChild(tongue);
        }
        return (root, mat);
    }

    public override void _Process(double delta)
    {
        if (_light is null) return;
        UpdateLanterns();
        Bob();
        _flare = Mathf.Max(0f, _flare - (float)delta);
        Burning = Mathf.Max(DayLight.LampFactor(GameData.Db.Daylight.Lamp, TimeService.Instance.Hour),
            Mathf.Clamp(_flare / Mathf.Max(GameData.Tuning.F("cook.flare_fade_s"), 0.01f), 0f, 1f));
        var on = Burning > 0f;
        _sparks.Emitting = on;
        _flames.Visible = _light.Visible = on;
        _flameMat.SetShaderParameter("burn", Burning);
        if (!on) return;
        _time += delta;
        var n = _flicker.GetNoise1D((float)_time * _flickerSpeed);   // -1..1
        _light.LightEnergy = _energy * Burning * (1f - _flickerShare + _flickerShare * n);
    }

    /// <summary>Runder, weich auslaufender Lichtpunkt (statt eines Quadrats).</summary>
    private static GradientTexture2D Glow() => new()
    {
        Width = 32, Height = 32, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new Vector2(0.5f, 0.5f), FillTo = new Vector2(0.5f, 0f),
        Gradient = new Gradient { Offsets = new[] { 0f, 0.35f, 1f }, Colors = new[] { Colors.White, new Color(1f, 1f, 1f, 0.75f), new Color(1f, 1f, 1f, 0f) } },
    };

    private static CpuParticles3D Particles(int amount, float lifetime, float size, float speed, float nearM, Vector3 box, float spread, Color[] ramp)
    {
        var mat = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, VertexColorUseAsAlbedo = true,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            BlendMode = BaseMaterial3D.BlendModeEnum.Add, AlbedoTexture = Glow(),
            // Dicht vor den Augen waere ein Funke ein grosser Fleck: dort blendet er aus.
            DistanceFadeMode = BaseMaterial3D.DistanceFadeModeEnum.PixelAlpha, DistanceFadeMinDistance = nearM * 0.4f, DistanceFadeMaxDistance = nearM,
        };
        var p = new CpuParticles3D
        {
            Emitting = false, Amount = amount, Lifetime = lifetime, Randomness = 0.6f, Gravity = Vector3.Up * 0.6f,
            EmissionShape = CpuParticles3D.EmissionShapeEnum.Box, EmissionBoxExtents = box,
            Direction = Vector3.Up, Spread = spread, InitialVelocityMin = speed * 0.5f, InitialVelocityMax = speed,
            ColorRamp = new Gradient { Offsets = new[] { 0f, 0.5f, 1f }, Colors = ramp },
            Mesh = new QuadMesh { Size = Vector2.One * size, Material = mat },
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        return p;
    }

    /// <summary>
    /// Eine Flammenzunge: vier Ringe (Fuss, Bauch, Hals, Spitze) mit wenigen Seiten, jede Flaeche mit eigenen
    /// Ecken (flach schattiert). UV.y = Hoehe 0..1, damit der Shader faerben und wiegen kann.
    /// </summary>
    private static ArrayMesh TongueMesh(float height, float radius, int sides, int seed)
    {
        // Hoehe und Radius der Ringe als Anteil; die Spitze ist ein einzelner Punkt.
        (float h, float r)[] rings = { (0f, 0.62f), (0.26f, 1f), (0.62f, 0.5f) };
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        Vector3 P(int ring, int k)
        {
            var a = Mathf.Tau * (k + ring * 0.5f + seed * 0.37f) / sides;   // Ringe gegeneinander verdreht
            return new Vector3(Mathf.Cos(a) * radius * rings[ring].r, height * rings[ring].h, Mathf.Sin(a) * radius * rings[ring].r);
        }
        void V(Vector3 p) { st.SetUV(new Vector2(0f, p.Y / height)); st.AddVertex(p); }
        void Tri(Vector3 a, Vector3 b, Vector3 c) { V(a); V(b); V(c); }
        var tip = new Vector3(0f, height, 0f);
        for (var k = 0; k < sides; k++)
        {
            var n = (k + 1) % sides;
            for (var ring = 0; ring < rings.Length - 1; ring++)
            {
                Tri(P(ring, k), P(ring + 1, k), P(ring, n));
                Tri(P(ring, n), P(ring + 1, k), P(ring + 1, n));
            }
            Tri(P(rings.Length - 1, k), tip, P(rings.Length - 1, n));
        }
        st.GenerateNormals();
        return st.Commit();
    }
}
