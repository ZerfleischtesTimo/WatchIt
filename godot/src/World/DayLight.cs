using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Stellt Sonne, Himmel und Dunst der Welt nach der Uhrzeit von <see cref="TimeService"/> ein.
/// Die Stuetzstellen stehen in <c>data/daylight.json</c>; das Tageswetter legt sich darueber (<c>DayLight.Weather.cs</c>). Arbeitet auf einer Kopie des Environments,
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
    private ReflectionProbe _interior = null!;
    private int _interiorStep = -1;
    private StandardMaterial3D _lampGlass = null!;
    private CpuParticles3D _fireflies = null!;
    private double _timer;
    private float _driftHours;

    /// <summary>Kulisse im Hauptmenue: die Uhr steht (<see cref="TimeService.ShowHour"/>), das Licht gilt trotzdem und die Wolken ziehen.</summary>
    public bool Backdrop { get; init; }

    private bool _hazeInScene;

    public override void _ExitTree() => Settings.Instance.Changed -= ApplyHaze;

    /// <summary>Volumetrischer Dunst nach der Einstellung (nur wenn die Umgebung ihn vorsieht).</summary>
    private void ApplyHaze(string key)
    {
        if (key == Settings.Haze) _env.VolumetricFogEnabled = _hazeInScene && Settings.Instance.GetBool(Settings.Haze);
    }

    public override void _Ready()
    {
        _sun = GetNode<DirectionalLight3D>(SunPath);
        var world = GetNode<WorldEnvironment>(EnvironmentPath);
        _env = (Godot.Environment)world.Environment.Duplicate(true);
        world.Environment = _env;
        _hazeInScene = _env.VolumetricFogEnabled;
        ApplyHaze(Settings.Haze);
        Settings.Instance.Changed += ApplyHaze;
        _sky = _env.Sky?.SkyMaterial as ShaderMaterial;
        _backdrop = world.GetParent().GetNodeOrNull<Backdrop>("Backdrop");
        var d = GameData.Db.Daylight;
        if (_sky is not null)
        {
            _sky.SetShaderParameter("cloud_cover", d.Clouds.Cover);
            _sky.SetShaderParameter("cloud_scale", d.Clouds.Scale);
        }
        BuildLamp(world.GetParent(), d.Lamp);
        BuildInterior(world.GetParent(), d.Interior);
        BuildFireflies(world.GetParent(), d.Fireflies);
        SetupWeather(world.GetParent());
        // Der Himmel aendert sich laufend: Radiance in kleinen Schritten nachfuehren statt in einem Ruck.
        if (_env.Sky is not null) _env.Sky.ProcessMode = Sky.ProcessModeEnum.Incremental;
    }

    public override void _Process(double delta)
    {
        if (!TimeService.Instance.Running && !Backdrop) return;
        if (Backdrop) _driftHours += (float)delta * GameData.Tuning.F("menu_world.cloud_hours_per_s");
        ProcessWeather(delta);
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
        // Schatten und Innenraeume nicht rein himmelblau: ein Teil des Umgebungslichts traegt die Farbe von Sonne bzw. Mond.
        _env.AmbientLightSkyContribution = d.AmbientSkyContribution;
        var top = Mix(a.SkyTop, b.SkyTop, t);
        _env.AmbientLightColor = Mix(a.SunColor, b.SunColor, t).Lerp(top / Mathf.Max(Mathf.Max(top.R, Mathf.Max(top.G, top.B)), 0.001f), d.AmbientCool);
        ApplyInterior(d.Interior, hour);
        _env.FogLightColor = Mix(a.FogColor, b.FogColor, t);
        _mist = Mathf.Lerp(a.Mist, b.Mist, t);
        _env.FogDensity = Mathf.Lerp(a.FogDensity, b.FogDensity, t);
        if (_sky is not null)
        {
            _sky.SetShaderParameter("top_color", Mix(a.SkyTop, b.SkyTop, t));
            _sky.SetShaderParameter("horizon_color", Mix(a.SkyHorizon, b.SkyHorizon, t));
            _sky.SetShaderParameter("cloud_color", Mix(a.CloudColor, b.CloudColor, t));
            _sky.SetShaderParameter("glow_color", Mix(a.GlowColor, b.GlowColor, t));
            _sky.SetShaderParameter("glow", Mathf.Lerp(a.Glow, b.Glow, t));
            _sky.SetShaderParameter("stars", Mathf.Lerp(a.Stars, b.Stars, t));
            // Wolken ziehen mit der Spielzeit (auch im Zeitraffer), nicht mit der Echtzeit.
            var hours = (TimeService.Instance.Day - 1) * 24f + hour + _driftHours;
            _sky.SetShaderParameter("cloud_offset", new Vector2(d.Clouds.DriftPerHour[0], d.Clouds.DriftPerHour[1]) * hours);
        }
        _ridge = Mix(a.RidgeColor, b.RidgeColor, t);
        _ridgeSky = Mix(a.SkyHorizon, b.SkyHorizon, t);

        var lamp = LampNow();
        _lamp.Visible = lamp > 0f;
        _lamp.LightEnergy = d.Lamp.Energy * lamp;
        _lampGlass.EmissionEnergyMultiplier = 0.2f + 3f * lamp;
        var dusk = LampFactor(d.Lamp, hour);   // Gluehwuermchen nur abends, nicht im Regen
        _fireflies.Emitting = dusk > 0.5f;
        _fireflies.Visible = dusk > 0f;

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

        // Unbeleuchtete Effekte (Rauch) folgen dem Tageslicht ueber globale Shader-Werte.
        var isDay = hour >= d.SunriseHour && hour <= d.SunsetHour;
        var day = isDay ? Mathf.Clamp(_sun.LightEnergy, 0f, 1f) : 0f;
        var night = new Color(d.UnlitNightTint[0], d.UnlitNightTint[1], d.UnlitNightTint[2]);
        RenderingServer.GlobalShaderParameterSet("day_tint", night.Lerp(Colors.White, day));
        RenderingServer.GlobalShaderParameterSet("day_haze", _env.FogLightColor);
        RenderingServer.GlobalShaderParameterSet("day_sun_dir", toLight);
        ApplyWeather();
        SunNow = (toLight, _sun.LightColor, isDay ? _sun.LightEnergy : 0f);
    }

    /// <summary>Sonne jetzt, nach dem Wetter: Richtung zu ihr, Farbe, Staerke (nachts 0). Fuer Tageslicht durch Fenster (<c>build.daylight</c>).</summary>
    public static (Vector3 ToSun, Color Color, float Energy) SunNow { get; private set; } = (Vector3.Up, Colors.White, 0f);

    /// <summary>0 = aus, 1 = brennt voll. Blendet abends ein und morgens aus.</summary>
    public static float LampFactor(LampDef l, float hour)
    {
        if (hour >= l.FadeInFromHour) return Mathf.Clamp((hour - l.FadeInFromHour) / (l.FadeInToHour - l.FadeInFromHour), 0f, 1f);
        return 1f - Mathf.Clamp((hour - l.FadeOutFromHour) / (l.FadeOutToHour - l.FadeOutFromHour), 0f, 1f);
    }

    /// <summary>Lampen jetzt: abends und nachts, dazu tagsueber bei truebem Wetter (<c>weather_look.types.*.lamp</c>).</summary>
    public static float LampNow() => Mathf.Max(LampFactor(GameData.Db.Daylight.Lamp, TimeService.Instance.Hour), WeatherLookNow().Lamp);

    /// <summary>Das Innere der Kabine: eine Sonde, die dort das blaue Himmelslicht durch warmes ersetzt und die Kabine spiegelt.</summary>
    private void BuildInterior(Node world, InteriorDef i)
    {
        _interior = new ReflectionProbe
        {
            Name = "CabinInterior", Position = new Vector3(i.Position[0], i.Position[1], i.Position[2]),
            Size = new Vector3(i.SizeM[0], i.SizeM[1], i.SizeM[2]), BlendDistance = i.BlendM, BoxProjection = true, Intensity = i.Reflection,
            UpdateMode = ReflectionProbe.UpdateModeEnum.Once, AmbientMode = ReflectionProbe.AmbientModeEnum.Color, CullMask = RenderLayers.WithoutBulk,
        };
        world.AddChild(_interior);
    }

    /// <summary>Warmes Umgebungslicht in der Kabine jetzt; gilt auch in selbst gebauten Raeumen (<c>build.rooms</c>).</summary>
    public static (Color Color, float Energy) IndoorAmbient { get; private set; } = (Colors.White, 0f);

    private void ApplyInterior(InteriorDef i, float hour)
    {
        _interior.AmbientColor = _env.AmbientLightColor.Lerp(new Color(i.Color[0], i.Color[1], i.Color[2]), i.WarmShare);
        _interior.AmbientColorEnergy = _env.AmbientLightEnergy * i.Gain;
        IndoorAmbient = (_interior.AmbientColor, _interior.AmbientColorEnergy);
        // Spiegelung nur stundenweise neu aufnehmen; Verschieben um einen Hauch loest die Aufnahme aus.
        var step = Mathf.FloorToInt(hour / i.RefreshHours);
        if (step == _interiorStep) return;
        _interiorStep = step;
        _interior.Position = new Vector3(i.Position[0], i.Position[1] + (step % 2) * 0.001f, i.Position[2]);
    }

    /// <summary>Petrollampe in der Kabine: warmes Punktlicht und ein leuchtender Glaskoerper (Platzhalter).</summary>
    private void BuildLamp(Node world, LampDef l)
    {
        var color = new Color(l.Color[0], l.Color[1], l.Color[2]);
        _lamp = new OmniLight3D
        {
            Name = "CabinLamp", Position = new Vector3(l.Position[0], l.Position[1], l.Position[2]),
            LightColor = color, OmniRange = l.RangeM, OmniAttenuation = l.Attenuation, ShadowEnabled = true, Visible = false,
        };
        RenderLayers.SkipBulkShadows(_lamp);
        _lampGlass = new StandardMaterial3D { AlbedoColor = color, EmissionEnabled = true, Emission = color };
        if (ModelLib.Exists(l.Model))
        {
            // Modell haengt am Aufhaengepunkt (Pivot oben); der Glaskoerper bekommt das leuchtende Material.
            var model = Res.Load<PackedScene>(ModelLib.Path(l.Model)).Instantiate<Node3D>();
            foreach (var mi in model.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().Append(model as MeshInstance3D).OfType<MeshInstance3D>())
            {
                mi.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
                for (var s = 0; s < mi.Mesh.GetSurfaceCount(); s++)
                    if (mi.Mesh.SurfaceGetMaterial(s)?.ResourceName == l.GlassMaterial) mi.SetSurfaceOverrideMaterial(s, _lampGlass);
            }
            // Das Licht sitzt im Glas, nicht am Haken.
            model.Position = Vector3.Up * l.GlassOffsetM;
            _lamp.AddChild(model);
        }
        else
        {
            _lamp.AddChild(new MeshInstance3D
            {
                Mesh = new CylinderMesh { TopRadius = 0.045f, BottomRadius = 0.06f, Height = 0.16f, RadialSegments = 6, Rings = 1 },
                MaterialOverride = _lampGlass, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
        }
        world.AddChild(_lamp);
    }

    /// <summary>Gluehwuermchen: wenige leuchtende Punkte, die langsam ueber der Lichtung treiben und ein- und ausblenden.</summary>
    private void BuildFireflies(Node world, FirefliesDef f)
    {
        var color = new Color(f.Color[0], f.Color[1], f.Color[2]);
        var mat = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, AlbedoColor = color * f.Glow, VertexColorUseAsAlbedo = true, AlbedoTexture = SoftDot(new Vector2I(32, 32)),
            BillboardMode = BaseMaterial3D.BillboardModeEnum.Particles, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
        };
        var fade = new Gradient { Offsets = new[] { 0f, 0.25f, 0.75f, 1f }, Colors = new[] { new Color(1, 1, 1, 0), Colors.White, Colors.White, new Color(1, 1, 1, 0) } };
        _fireflies = new CpuParticles3D
        {
            Name = "Fireflies", Position = new Vector3(f.Center[0], f.Center[1], f.Center[2]), Emitting = false,
            Amount = f.Amount, Lifetime = f.LifetimeS, Randomness = 1f, Gravity = Vector3.Zero,
            EmissionShape = CpuParticles3D.EmissionShapeEnum.Box, EmissionBoxExtents = new Vector3(f.BoxHalfM[0], f.BoxHalfM[1], f.BoxHalfM[2]),
            Direction = Vector3.Up, Spread = 180f, InitialVelocityMin = f.Speed * 0.4f, InitialVelocityMax = f.Speed,
            ColorRamp = fade, Mesh = new QuadMesh { Size = Vector2.One * f.SizeM, Material = mat },
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        };
        world.AddChild(_fireflies);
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
