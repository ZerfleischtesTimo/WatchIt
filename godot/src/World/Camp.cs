using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Lagerplatz beim Turm: Feuerstelle mit Sitzstaemmen. Das Feuer brennt abends und nachts (gleiche Blendzeiten wie
/// die Kabinenlampe), mit Flammen, Funken und flackerndem Licht. Reine Stimmung, noch ohne Spielfunktion
/// (Kochen kommt mit dem Bausystem). Lage und Werte: <c>tuning.json</c> → <c>camp</c>.
/// </summary>
public partial class Camp : Node3D
{
    [Export] public NodePath WorldPath = "../World";

    private OmniLight3D _light = null!;
    private CpuParticles3D _flames = null!;
    private CpuParticles3D _sparks = null!;
    private FastNoiseLite _flicker = new() { Frequency = 1f };
    private float _energy, _flickerShare, _flickerSpeed;
    private double _time;

    /// <summary>0 = aus, 1 = brennt voll.</summary>
    public float Burning { get; private set; }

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

        var rgb = t.FArr("camp.light_color");
        _energy = t.F("camp.light_energy");
        _flickerShare = t.F("camp.flicker_share");
        _flickerSpeed = t.F("camp.flicker_speed");
        _light = new OmniLight3D
        {
            Position = Vector3.Up * t.F("camp.light_height_m"), LightColor = new Color(rgb[0], rgb[1], rgb[2]),
            OmniRange = t.F("camp.light_range_m"), OmniAttenuation = 1.3f, ShadowEnabled = true, Visible = false,
        };
        fire.AddChild(_light);

        _flames = Particles(t.I("camp.flame_amount"), t.F("camp.flame_lifetime_s"), t.F("camp.flame_size_m"), t.F("camp.flame_speed"),
            new Vector3(0.16f, 0.02f, 0.16f), 12f, shrink: true,
            new[] { new Color(1f, 0.78f, 0.3f, 0.5f), new Color(1f, 0.42f, 0.1f, 0.42f), new Color(0.7f, 0.15f, 0.03f, 0f) });
        _sparks = Particles(t.I("camp.spark_amount"), t.F("camp.spark_lifetime_s"), t.F("camp.spark_size_m"), t.F("camp.spark_speed"),
            new Vector3(0.12f, 0.05f, 0.12f), 25f, shrink: false,
            new[] { new Color(1f, 0.8f, 0.4f, 1f), new Color(1f, 0.45f, 0.1f, 1f), new Color(1f, 0.3f, 0.05f, 0f) });
        _flames.Position = _sparks.Position = Vector3.Up * t.F("camp.flame_height_m");
        fire.AddChild(_flames);
        fire.AddChild(_sparks);
    }

    public override void _Process(double delta)
    {
        if (_light is null) return;
        Burning = DayLight.LampFactor(GameData.Db.Daylight.Lamp, TimeService.Instance.Hour);
        var on = Burning > 0f;
        _flames.Emitting = _sparks.Emitting = on;
        _light.Visible = on;
        if (!on) return;
        _time += delta;
        var n = _flicker.GetNoise1D((float)_time * _flickerSpeed);   // -1..1
        _light.LightEnergy = _energy * Burning * (1f - _flickerShare + _flickerShare * n);
    }

    private static CpuParticles3D Particles(int amount, float lifetime, float size, float speed, Vector3 box, float spread, bool shrink, Color[] ramp)
    {
        var mat = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, VertexColorUseAsAlbedo = true,
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            BlendMode = BaseMaterial3D.BlendModeEnum.Add,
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
        if (shrink)
        {
            var c = new Curve();
            c.AddPoint(new Vector2(0f, 1f));
            c.AddPoint(new Vector2(1f, 0.25f));
            p.ScaleAmountCurve = c;
        }
        return p;
    }
}
