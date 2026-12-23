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
    private GpuParticlesCollisionHeightField3D? _rainField;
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
        var wet = TimeService.Instance.Running ? WorldWeather.Wetness(TimeService.Instance.Day, TimeService.Instance.Hour) : 0f;
        RenderingServer.GlobalShaderParameterSet("day_wet", wet);
        WetSheen.Update(GetTree(), wet);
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
        {
            var up = GameData.Tuning.F("weather_look.rain.height_m");
            _rain.GlobalPosition = cam.GlobalPosition + Vector3.Up * up;
            // Das Hoehenfeld folgt der Kamera von selbst nur seitlich; ohne diese Zeile endet es 32 m ueber null und es regnet durch jedes Dach darueber.
            if (_rainField is not null && Mathf.Abs(_rainField.GlobalPosition.Y - cam.GlobalPosition.Y) > up / 4f) _rainField.GlobalPosition = _rainField.GlobalPosition with { Y = cam.GlobalPosition.Y };
        }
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
    private GpuParticles3D BuildRain(Node world)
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
        var splash = BuildSplash();
        rain.AddChild(splash);
        process.SubEmitterMode = ParticleProcessMaterial.SubEmitterModeEnum.AtCollision;
        process.SubEmitterAmountAtCollision = 1;
        rain.SubEmitter = rain.GetPathTo(splash);
        // Hoehenfeld fuer die Kollision: folgt der Kamera, faengt Dach, Baeume und Boden ab.
        world.AddChild(_rainField = new GpuParticlesCollisionHeightField3D
        {
            Name = "RainHeightField", Size = new Vector3(radius * 2.4f, height * 4f, radius * 2.4f), FollowCameraEnabled = true,
            Resolution = GpuParticlesCollisionHeightField3D.ResolutionEnum.Resolution512,
            UpdateMode = GpuParticlesCollisionHeightField3D.UpdateModeEnum.WhenMoved,
        });
        return rain;
    }

    /// <summary>Weicher Fleck (Deckkraft faellt zum Rand auf 0) fuer Tropfen und Gluehwuermchen.</summary>
    /// <summary>Aufschlag der Tropfen auf Boden, Dach und Wasser: ein flacher Ring und ein Kroenchen, beides waechst kurz und vergeht.</summary>
    private static GpuParticles3D BuildSplash()
    {
        var t = GameData.Tuning;
        const string p = "weather_look.rain.splash";
        var (color, crown, seen) = (t.FArr($"{p}.color"), t.FArr($"{p}.crown_m"), t.FArr($"{p}.visible_m"));
        var (reach, high) = (t.F("weather_look.rain.radius_m"), t.F("weather_look.rain.height_m"));
        var grow = new Curve();
        grow.AddPoint(new Vector2(0f, 0.25f));
        grow.AddPoint(new Vector2(0.45f, 0.85f));
        grow.AddPoint(new Vector2(1f, 1f));
        var fade = new Gradient { Offsets = new[] { 0f, 0.3f, 1f }, Colors = new[] { Colors.White, new Color(1, 1, 1, 0.8f), new Color(1, 1, 1, 0) } };
        StandardMaterial3D Look(Texture2D texture, BaseMaterial3D.BillboardModeEnum turn) => new()
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.PerVertex, Transparency = BaseMaterial3D.TransparencyEnum.Alpha, VertexColorUseAsAlbedo = true,
            AlbedoColor = new Color(color[0], color[1], color[2], color[3]), AlbedoTexture = texture, CullMode = BaseMaterial3D.CullModeEnum.Disabled, BillboardMode = turn, BillboardKeepScale = true,
            DisableReceiveShadows = true, DistanceFadeMode = BaseMaterial3D.DistanceFadeModeEnum.PixelAlpha, DistanceFadeMinDistance = seen[1], DistanceFadeMaxDistance = seen[0],
        };
        return new GpuParticles3D
        {
            Name = "Splash", Amount = t.I($"{p}.amount"), Lifetime = t.F($"{p}.life_s"), FixedFps = 0, Interpolate = false, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            ProcessMaterial = new ParticleProcessMaterial
            {
                Gravity = Vector3.Zero, InitialVelocityMin = 0f, InitialVelocityMax = 0f, ScaleMin = 0.6f, ScaleMax = 1.2f,
                // Der Tropfen ist beim Bemerken des Aufpralls schon bis 0.3 m im Boden: der Aufschlag kollidiert selbst und wird an die Oberflaeche geschoben.
                CollisionMode = ParticleProcessMaterial.CollisionModeEnum.Rigid, CollisionBounce = 0f, CollisionFriction = 1f,
                ScaleCurve = new CurveTexture { Curve = grow }, ColorRamp = new GradientTexture1D { Gradient = fade },
            },
            CollisionBaseSize = 0.05f, DrawPasses = 2,
            DrawPass1 = new PlaneMesh { Size = Vector2.One * t.F($"{p}.ring_m"), CenterOffset = Vector3.Up * 0.012f, Material = Look(SplashImage(false), BaseMaterial3D.BillboardModeEnum.Disabled) },
            DrawPass2 = new QuadMesh { Size = new Vector2(crown[0], crown[1]), CenterOffset = Vector3.Up * crown[1] * 0.45f, Material = Look(SplashImage(true), BaseMaterial3D.BillboardModeEnum.FixedY) },
            VisibilityAabb = new Aabb(new Vector3(-reach, -high * 2.5f, -reach), new Vector3(reach * 2f, high * 3f, reach * 2f)),
        };
    }

    /// <summary>Bild des Aufschlags, gerechnet: Ring von oben oder Kroenchen von der Seite (fuenf Tropfen auf Boegen).</summary>
    private static ImageTexture SplashImage(bool crown)
    {
        const int size = 48;
        var image = Image.CreateEmpty(size, size, true, Image.Format.Rgba8);
        for (var y = 0; y < size; y++)
            for (var x = 0; x < size; x++)
            {
                var at = new Vector2((x + 0.5f) / size * 2f - 1f, (y + 0.5f) / size * 2f - 1f); // -1..1, unten = +1
                var a = 0f;
                if (!crown) a = Mathf.Clamp(1f - Mathf.Abs(at.Length() - 0.8f) / 0.14f, 0f, 1f);
                else
                    for (var i = -2; i <= 2; i++)
                    {
                        var tip = new Vector2(i * 0.38f, -0.62f + 0.22f * Mathf.Abs(i) * Mathf.Abs(i) * 0.6f);
                        a = Mathf.Max(a, Mathf.Clamp((0.17f - at.DistanceTo(tip)) / 0.06f, 0f, 1f)); // Tropfen
                        var foot = new Vector2(i * 0.16f, 0.95f);
                        var k = Mathf.Clamp((at - foot).Dot(tip - foot) / (tip - foot).LengthSquared(), 0f, 1f);
                        a = Mathf.Max(a, 0.75f * Mathf.Clamp((0.10f * (1.2f - k) - at.DistanceTo(foot.Lerp(tip, k))) / 0.05f, 0f, 1f)); // Strahl
                    }
                image.SetPixel(x, y, new Color(1f, 1f, 1f, a));
            }
        image.GenerateMipmaps();
        return ImageTexture.CreateFromImage(image);
    }

    private static GradientTexture2D SoftDot(Vector2I size) => new()
    {
        Width = size.X, Height = size.Y, Fill = GradientTexture2D.FillEnum.Radial, FillFrom = new Vector2(0.5f, 0.5f), FillTo = new Vector2(1f, 0.5f),
        Gradient = new Gradient { Offsets = new[] { 0f, 0.35f, 1f }, Colors = new[] { Colors.White, new Color(1, 1, 1, 0.65f), new Color(1, 1, 1, 0) } },
    };

    private static Color Rgb(float[] c) => new(c[0], c[1], c[2]);
}
