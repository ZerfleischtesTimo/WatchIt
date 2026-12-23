using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Teil von <see cref="DayLight"/>: das Tageswetter (<see cref="WorldWeather"/>) dunkelt Sonne und Himmel ab, nimmt die Farbe
/// heraus (Richtung <c>weather_look.grey</c>), zieht den Dunst naeher heran, verdichtet die Wolken und laesst es regnen.
/// Bei Gewitter blitzt es ab und zu (rein lokal, nur Darstellung). Werte je Wetter in <c>tuning.json → weather_look.types</c>.
/// Der Regen faellt nur bis zur ersten Flaeche von oben (Hoehenfeld folgt der Kamera): unter dem Dach bleibt es trocken.
/// </summary>
public partial class DayLight
{
    public readonly record struct Look(float Sun, float Ambient, float Grey, float Sky, float FogEndM, float FogAdd, float VolFog, float SkyFog, float Clouds, float Rain, float Flash, float Wind, float Lamp, float Veil)
    {
        public static Look Of(Tuning t, string weather)
        {
            var p = $"weather_look.types.{weather}";
            return new Look(t.F($"{p}.sun"), t.F($"{p}.ambient"), t.F($"{p}.grey"), t.F($"{p}.sky"), t.F($"{p}.fog_end_m"), t.F($"{p}.fog_add"),
                t.F($"{p}.vol_fog"), t.F($"{p}.sky_fog"), t.F($"{p}.clouds"), t.F($"{p}.rain"), t.F($"{p}.flash"), t.F($"{p}.wind"),
                t.F($"{p}.lamp"), t.F($"{p}.veil"));
        }

        public static Look Lerp(Look a, Look b, float t) => new(
            Mathf.Lerp(a.Sun, b.Sun, t), Mathf.Lerp(a.Ambient, b.Ambient, t), Mathf.Lerp(a.Grey, b.Grey, t), Mathf.Lerp(a.Sky, b.Sky, t),
            Mathf.Lerp(a.FogEndM, b.FogEndM, t), Mathf.Lerp(a.FogAdd, b.FogAdd, t), Mathf.Lerp(a.VolFog, b.VolFog, t), Mathf.Lerp(a.SkyFog, b.SkyFog, t),
            Mathf.Lerp(a.Clouds, b.Clouds, t), Mathf.Lerp(a.Rain, b.Rain, t), Mathf.Lerp(a.Flash, b.Flash, t), Mathf.Lerp(a.Wind, b.Wind, t), Mathf.Lerp(a.Lamp, b.Lamp, t), Mathf.Lerp(a.Veil, b.Veil, t));
    }

    private float _baseFogEnd, _baseFogBegin, _baseVolFog, _baseSaturation, _mist = 1f;
    private Color _ridge, _ridgeSky;
    private GpuParticles3D? _rain;
    private Look _look;
    private double _flashWait, _flashLeft;
    private int _flashRepeat;
    private Lightning? _lightning;
    private readonly RandomNumberGenerator _flashRng = new();

    /// <summary>Aktuelle Wetter-Mischung (fuer die Anzeige und Tests).</summary>
    public Look CurrentLook => _look;

    private void SetupWeather(Node world)
    {
        _baseFogEnd = _env.FogDepthEnd;
        _baseFogBegin = _env.FogDepthBegin;
        _baseVolFog = _env.VolumetricFogDensity;
        _baseSaturation = _env.AdjustmentSaturation;
        _flashRng.Randomize();
        _flashWait = NextFlashWait();
        // Ohne Grafik (headless) kein Regen: die Partikel braeuchten einen Renderer.
        if (DisplayServer.GetName() == "headless") return;
        _rain = BuildRain(world);
        world.AddChild(_lightning = new Lightning { Name = "Lightning" });
    }

    /// <summary>Ein Blitz schlaegt ein, Abstand in Metern (fuer den Donner). Nur Darstellung, jeder Peer hat seine eigenen.</summary>
    public static event System.Action<float>? Flashed;

    /// <summary>Wetter-Aussehen jetzt (Mischung Vortag/heute), auch fuer den Ton.</summary>
    public static Look WeatherLookNow()
    {
        var t = GameData.Tuning;
        var time = TimeService.Instance;
        if (!time.Running) return Look.Of(t, t.S("menu_world.weather"));   // Kulisse im Hauptmenue
        var (from, to, mix) = WorldWeather.Now(time.Day, time.Hour);
        return Look.Lerp(Look.Of(t, from), Look.Of(t, to), mix);
    }

    /// <summary>Farbe ohne Buntheit, gleich hell, Richtung <c>weather_look.grey</c> verschoben (Anteil <paramref name="amount"/>).</summary>
    private static Color Greyed(Color c, Color grey, float amount)
    {
        var lum = c.Luminance;
        var target = grey * (lum / Mathf.Max(grey.Luminance, 0.001f));
        return c.Lerp(new Color(target.R, target.G, target.B, c.A), amount);
    }

    /// <summary>Nach dem Tageslicht: das Wetter darueberlegen.</summary>
    private void ApplyWeather()
    {
        var t = GameData.Tuning;
        _look = WeatherLookNow();
        var grey = Rgb(t.FArr("weather_look.grey"));
        _sun.LightEnergy *= _look.Sun;
        _sun.LightColor = Greyed(_sun.LightColor, grey, _look.Grey);
        _sun.ShadowEnabled = _sun.LightEnergy > 0.01f;
        _env.AmbientLightEnergy *= _look.Ambient;
        _env.AmbientLightColor = Greyed(_env.AmbientLightColor, grey, _look.Grey);
        _env.FogLightColor = Greyed(_env.FogLightColor, grey, _look.Grey);
        _env.FogDensity = Mathf.Min(_env.FogDensity + _look.FogAdd, 1f);
        _env.FogDepthEnd = Mathf.Min(_baseFogEnd, _look.FogEndM);
        // Der Dunst beginnt im selben Verhaeltnis naeher, wie er endet (Nebel: schon wenige Meter vor der Kamera).
        _env.FogDepthBegin = _baseFogBegin * _env.FogDepthEnd / Mathf.Max(_baseFogEnd, 1f);
        // Nebel und Regen verschlucken auch Himmel und Bergketten (die Ketten sind ohne Dunst gezeichnet, darum hier mischen).
        _env.FogSkyAffect = _look.SkyFog;
        _backdrop?.SetColors((Greyed(_ridge, grey, _look.Grey) * _look.Sky).Lerp(_env.FogLightColor, _look.SkyFog),
            (Greyed(_ridgeSky, grey, _look.Grey) * _look.Sky).Lerp(_env.FogLightColor, _look.SkyFog));
        _env.VolumetricFogDensity = _baseVolFog * _look.VolFog * _mist;
        _env.AdjustmentSaturation = _baseSaturation * (1f - _look.Grey * t.F("weather_look.sat_drop"));
        if (_sky is not null)
        {
            foreach (var name in new[] { "top_color", "horizon_color", "cloud_color", "glow_color" })
                _sky.SetShaderParameter(name, Greyed((Color)_sky.GetShaderParameter(name), grey, _look.Grey) * _look.Sky);
            _sky.SetShaderParameter("cloud_cover", _look.Clouds);
            _sky.SetShaderParameter("cloud_veil", _look.Veil);
        }
        RenderingServer.GlobalShaderParameterSet("day_wind", _look.Wind);
        RenderingServer.GlobalShaderParameterSet("day_wet", TimeService.Instance.Running ? WorldWeather.Wetness(TimeService.Instance.Day, TimeService.Instance.Hour) : 0f);
        if (_rain is not null)
        {
            _rain.AmountRatio = Mathf.Clamp(_look.Rain, 0f, 1f);
            _rain.Emitting = _look.Rain > 0.01f;
        }
    }

    /// <summary>Jedes Bild: Regen folgt der Kamera, Blitze bei Gewitter.</summary>
    private void ProcessWeather(double delta)
    {
        if (_rain is not null && GetViewport().GetCamera3D() is { } cam)
            _rain.GlobalPosition = cam.GlobalPosition + Vector3.Up * GameData.Tuning.F("weather_look.rain.height_m");
        if (_look.Flash <= 0.01f)
        {
            _flashLeft = 0;
            return;
        }
        var t = GameData.Tuning;
        if (_flashLeft > 0)
        {
            _flashLeft -= delta;
            if (_flashLeft <= 0)
            {
                _env.AdjustmentBrightness = 1f;
                if (_flashRepeat-- > 0) _flashWait = t.F("weather_look.flash.repeat_gap_s");
            }
            return;
        }
        _flashWait -= delta * _look.Flash;
        if (_flashWait > 0) return;
        _flashLeft = t.F("weather_look.flash.length_s");
        _env.AdjustmentBrightness = t.F("weather_look.flash.brightness");
        if (_flashRepeat <= 0)
        {
            var far = GameData.Tuning.FArr("weather_look.bolt.distance_m");
            var away = _lightning?.Strike() ?? _flashRng.RandfRange(far[0], far[1]); // vor dem Aufruf: ohne Zuhoerer (Ton aus) wuerde Strike sonst nie laufen
            Flashed?.Invoke(away);
            _flashRepeat = _flashRng.Randf() < t.F("weather_look.flash.double_chance") ? 1 : 0;
            _flashWait = NextFlashWait();
        }
    }

    private double NextFlashWait()
    {
        var range = GameData.Tuning.FArr("weather_look.flash.interval_s");
        return CmdArgs.Has("bolt") ? 0.25 : _flashRng.RandfRange(range[0], range[1]); // --bolt: Probe, viermal je Sekunde
    }

    /// <summary>Regen: Striche, die von oben fallen und an der ersten Flaeche verschwinden.</summary>
    private static GpuParticles3D BuildRain(Node world)
    {
        var t = GameData.Tuning;
        const string p = "weather_look.rain";
        var radius = t.F($"{p}.radius_m");
        var height = t.F($"{p}.height_m");
        var speed = t.F($"{p}.speed_mps");
        var wind = t.FArr($"{p}.wind_mps");
        var drop = t.FArr($"{p}.drop_m");
        var color = t.FArr($"{p}.color");
        var fade = t.FArr($"{p}.near_fade_m");
        var fall = new Vector3(wind[0], -speed, wind[1]);
        var process = new ParticleProcessMaterial
        {
            EmissionShape = ParticleProcessMaterial.EmissionShapeEnum.Box, EmissionBoxExtents = new Vector3(radius, 0.5f, radius),
            Direction = fall.Normalized(), Spread = t.F($"{p}.spread_deg"), InitialVelocityMin = fall.Length() * 0.9f, InitialVelocityMax = fall.Length(),
            Gravity = Vector3.Zero, CollisionMode = ParticleProcessMaterial.CollisionModeEnum.HideOnContact,
        };
        var mat = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            AlbedoColor = new Color(color[0], color[1], color[2], color[3]), CullMode = BaseMaterial3D.CullModeEnum.Disabled,
            DisableReceiveShadows = true,
            // Tropfen dicht vor der Kamera ausblenden: sonst stehen sie als weisse Balken im Bild. Raender weich statt hart.
            DistanceFadeMode = BaseMaterial3D.DistanceFadeModeEnum.PixelAlpha, DistanceFadeMinDistance = fade[0], DistanceFadeMaxDistance = fade[1],
            AlbedoTexture = SoftDot(new Vector2I(8, 32)),
        };
        var rain = new GpuParticles3D
        {
            Name = "Rain", Amount = t.I($"{p}.amount"), Lifetime = (height * 2f) / speed, Emitting = false,
            ProcessMaterial = process, DrawPass1 = new QuadMesh { Size = new Vector2(drop[0], drop[1]), Material = mat },
            TransformAlign = GpuParticles3D.TransformAlignEnum.ZBillboardYToVelocity, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            VisibilityAabb = new Aabb(new Vector3(-radius, -height * 2.5f, -radius), new Vector3(radius * 2f, height * 3f, radius * 2f)),
            Preprocess = (height * 2f) / speed, FixedFps = 0, Interpolate = false,
        };
        rain.CollisionBaseSize = 0.02f;
        world.AddChild(rain);
        // Hoehenfeld fuer die Kollision: folgt der Kamera, faengt Dach, Baeume und Boden ab.
        world.AddChild(new GpuParticlesCollisionHeightField3D
        {
            Name = "RainHeightField", Size = new Vector3(radius * 2.4f, height * 4f, radius * 2.4f), FollowCameraEnabled = true,
            Resolution = GpuParticlesCollisionHeightField3D.ResolutionEnum.Resolution512,
            UpdateMode = GpuParticlesCollisionHeightField3D.UpdateModeEnum.WhenMoved,
        });
        return rain;
    }

    /// <summary>Weicher Fleck (Deckkraft faellt zum Rand auf 0) fuer Tropfen und Gluehwuermchen.</summary>
    private static GradientTexture2D SoftDot(Vector2I size) => new()
    {
        Width = size.X, Height = size.Y, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new Vector2(0.5f, 0.5f), FillTo = new Vector2(1f, 0.5f),
        Gradient = new Gradient { Offsets = new[] { 0f, 0.35f, 1f }, Colors = new[] { Colors.White, new Color(1, 1, 1, 0.65f), new Color(1, 1, 1, 0) } },
    };

    private static Color Rgb(float[] c) => new(c[0], c[1], c[2]);
}
