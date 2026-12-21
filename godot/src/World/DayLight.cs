using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Stellt Sonne, Himmel und Dunst der Welt nach der Uhrzeit von <see cref="TimeService"/> ein.
/// Die Stuetzstellen stehen in <c>data/daylight.json</c>. Arbeitet auf einer Kopie des Environments,
/// damit <c>evening.tres</c> (Menue, Screenshots) unveraendert bleibt.
/// </summary>
public partial class DayLight : Node
{
    [Export] public NodePath SunPath = "../World/Sun";
    [Export] public NodePath EnvironmentPath = "../World/WorldEnvironment";

    private DirectionalLight3D _sun = null!;
    private Godot.Environment _env = null!;
    private ShaderMaterial? _sky;
    private Backdrop? _backdrop;
    private OmniLight3D _lamp = null!;
    private StandardMaterial3D _lampGlass = null!;
    private double _timer;

    public override void _Ready()
    {
        _sun = GetNode<DirectionalLight3D>(SunPath);
        var world = GetNode<WorldEnvironment>(EnvironmentPath);
        _env = (Godot.Environment)world.Environment.Duplicate(true);
        world.Environment = _env;
        _sky = _env.Sky?.SkyMaterial as ShaderMaterial;
        _backdrop = world.GetParent().GetNodeOrNull<Backdrop>("Backdrop");
        var d = GameData.Db.Daylight;
        if (_sky is not null)
        {
            _sky.SetShaderParameter("cloud_cover", d.Clouds.Cover);
            _sky.SetShaderParameter("cloud_scale", d.Clouds.Scale);
        }
        BuildLamp(world.GetParent(), d.Lamp);
        // Der Himmel aendert sich laufend: Radiance in kleinen Schritten nachfuehren statt in einem Ruck.
        if (_env.Sky is not null) _env.Sky.ProcessMode = Sky.ProcessModeEnum.Incremental;
    }

    public override void _Process(double delta)
    {
        if (!TimeService.Instance.Running) return;
        _timer -= delta;
        if (_timer > 0) return;
        _timer = GameData.Db.Daylight.UpdateIntervalS;
        Apply(TimeService.Instance.Hour);
    }

    private void Apply(float hour)
    {
        var d = GameData.Db.Daylight;
        var (a, b, t) = Bracket(d, hour);

        _sun.LightEnergy = Mathf.Lerp(a.SunEnergy, b.SunEnergy, t);
        _sun.LightColor = Mix(a.SunColor, b.SunColor, t);
        _sun.ShadowEnabled = _sun.LightEnergy > 0.01f;
        _env.AmbientLightEnergy = Mathf.Lerp(a.AmbientEnergy, b.AmbientEnergy, t);
        _env.FogLightColor = Mix(a.FogColor, b.FogColor, t);
        _env.FogDensity = Mathf.Lerp(a.FogDensity, b.FogDensity, t);
        if (_sky is not null)
        {
            _sky.SetShaderParameter("top_color", Mix(a.SkyTop, b.SkyTop, t));
            _sky.SetShaderParameter("horizon_color", Mix(a.SkyHorizon, b.SkyHorizon, t));
            _sky.SetShaderParameter("cloud_color", Mix(a.CloudColor, b.CloudColor, t));
            _sky.SetShaderParameter("stars", Mathf.Lerp(a.Stars, b.Stars, t));
            // Wolken ziehen mit der Spielzeit (auch im Zeitraffer), nicht mit der Echtzeit.
            var hours = (TimeService.Instance.Day - 1) * 24f + hour;
            _sky.SetShaderParameter("cloud_offset", new Vector2(d.Clouds.DriftPerHour[0], d.Clouds.DriftPerHour[1]) * hours);
        }
        _backdrop?.SetColors(Mix(a.RidgeColor, b.RidgeColor, t), Mix(a.SkyHorizon, b.SkyHorizon, t));

        var lamp = LampFactor(d.Lamp, hour);
        _lamp.Visible = lamp > 0f;
        _lamp.LightEnergy = d.Lamp.Energy * lamp;
        _lampGlass.EmissionEnergyMultiplier = 0.2f + 3f * lamp;

        // Richtung: tagsueber Sonnenbahn von Ost (90 Grad) ueber Sued nach West (270 Grad), nachts fester Mond.
        float elevation, azimuth;
        if (hour >= d.SunriseHour && hour <= d.SunsetHour)
        {
            var p = (hour - d.SunriseHour) / (d.SunsetHour - d.SunriseHour);
            elevation = Mathf.Max(d.SunMaxElevationDeg * Mathf.Sin(p * Mathf.Pi), d.SunMinElevationDeg);
            azimuth = Mathf.Lerp(90f, 270f, p);
        }
        else
        {
            elevation = d.MoonElevationDeg;
            azimuth = d.MoonAzimuthDeg;
        }
        // Azimut im Uhrzeigersinn ab Nord (-Z). Das Licht scheint von dort zur Szene.
        var el = Mathf.DegToRad(elevation);
        var az = Mathf.DegToRad(azimuth);
        var toLight = new Vector3(Mathf.Sin(az) * Mathf.Cos(el), Mathf.Sin(el), -Mathf.Cos(az) * Mathf.Cos(el));
        _sun.GlobalTransform = new Transform3D(Basis.LookingAt(-toLight, Vector3.Up), _sun.GlobalPosition);
    }

    /// <summary>0 = aus, 1 = brennt voll. Blendet abends ein und morgens aus.</summary>
    public static float LampFactor(LampDef l, float hour)
    {
        if (hour >= l.FadeInFromHour) return Mathf.Clamp((hour - l.FadeInFromHour) / (l.FadeInToHour - l.FadeInFromHour), 0f, 1f);
        return 1f - Mathf.Clamp((hour - l.FadeOutFromHour) / (l.FadeOutToHour - l.FadeOutFromHour), 0f, 1f);
    }

    /// <summary>Petrollampe in der Kabine: warmes Punktlicht und ein leuchtender Glaskoerper (Platzhalter).</summary>
    private void BuildLamp(Node world, LampDef l)
    {
        var color = new Color(l.Color[0], l.Color[1], l.Color[2]);
        _lamp = new OmniLight3D
        {
            Name = "CabinLamp", Position = new Vector3(l.Position[0], l.Position[1], l.Position[2]),
            LightColor = color, OmniRange = l.RangeM, OmniAttenuation = 1.4f, ShadowEnabled = true, Visible = false,
        };
        _lampGlass = new StandardMaterial3D { AlbedoColor = color, EmissionEnabled = true, Emission = color };
        _lamp.AddChild(new MeshInstance3D
        {
            Mesh = new CylinderMesh { TopRadius = 0.045f, BottomRadius = 0.06f, Height = 0.16f, RadialSegments = 6, Rings = 1 },
            MaterialOverride = _lampGlass, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });
        world.AddChild(_lamp);
    }

    /// <summary>Die beiden Stuetzstellen um <paramref name="hour"/> und der Mischfaktor, zyklisch ueber Mitternacht.</summary>
    private static (DaylightKey A, DaylightKey B, float T) Bracket(DaylightFile d, float hour)
    {
        var keys = d.Keys;
        var next = keys.FindIndex(k => k.Hour > hour);
        var b = keys[next < 0 ? 0 : next];
        var a = keys[next <= 0 ? keys.Count - 1 : next - 1];
        var span = Mathf.PosMod(b.Hour - a.Hour, 24f);
        var into = Mathf.PosMod(hour - a.Hour, 24f);
        return (a, b, span > 0f ? into / span : 0f);
    }

    private static Color Mix(float[] a, float[] b, float t) =>
        new(Mathf.Lerp(a[0], b[0], t), Mathf.Lerp(a[1], b[1], t), Mathf.Lerp(a[2], b[2], t));
}
