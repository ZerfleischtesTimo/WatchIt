using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Bewohnte Haeuser: Ein Ofen (<c>furniture.flue_m</c>) bekommt sein Rohr durch alle Decken bis ueders Dach, oben Haube und Rauch, davor
/// flackerndes Licht. Fenster nahe einer Lampe oder eines Ofens leuchten von aussen warm (<c>window_glow.gdshader</c>). Staerke nach Uhrzeit
/// und Wetter (<see cref="DayLight.LampNow"/>). Reines Bild (<c>build.hearth</c>), folgt aus den gesetzten Teilen, jeder Peer rechnet selbst.
/// </summary>
public partial class BuildService
{
    private Node3D? _hearths;
    private float _hearthRebuild = -1f, _hearthWait;
    private double _hearthTime;
    private readonly List<(OmniLight3D Light, float Phase)> _fires = new();
    private ShaderMaterial? _smoke, _windowGlow, _flameMat;
    private StandardMaterial3D? _glowGlass;

    /// <summary>Oefen mit Rohr uebers Dach und erhellte Fenster (fuer Tests und Log).</summary>
    public (int Flues, int Windows) HearthCount { get; private set; }

    /// <summary>Etwas wurde gebaut: gleich neu rechnen. Erst nach kurzer Zeit, dann kennt die Physik die neuen Koerper.</summary>
    private void QueueHearths() => _hearthRebuild = GameData.Tuning.F("build.hearth.rebuild_s");

    private void UpdateHearths(float dt)
    {
        var t = GameData.Tuning;
        if (_hearthRebuild >= 0f && (_hearthRebuild -= dt) < 0f)
        {
            RebuildHearths(t);
            RebuildRooms(t);
        }
        if (_rooms.Count > 0 && (_roomWait -= dt) <= 0f)
        {
            _roomWait = t.F("build.function.light.update_s");
            var (warm, level) = DayLight.IndoorAmbient;
            foreach (var room in _rooms) (room.AmbientColor, room.AmbientColorEnergy) = (warm, level * t.F("build.rooms.gain"));
        }
        UpdateDaylight(dt);
        if (_fires.Count == 0 && _windowGlow is null) return;
        _hearthTime += dt;
        var home = DayLight.LampNow();
        var low = t.F("build.hearth.day_share");
        var share = low + (1f - low) * home;
        var (energy, flicker, speed) = (t.F("build.hearth.light_energy"), t.F("build.hearth.flicker_share"), t.F("build.hearth.flicker_hz"));
        foreach (var (light, phase) in _fires)
        {
            var x = (float)_hearthTime * speed + phase;
            light.LightEnergy = energy * share * (1f + flicker * 0.5f * (Mathf.Sin(x * Mathf.Tau) + Mathf.Sin(x * 2.7f * Mathf.Tau + 1.3f)));
        }
        if ((_hearthWait -= dt) > 0f) return;
        _hearthWait = t.F("build.function.light.update_s");
        _flameMat?.SetShaderParameter("burn", t.F("build.hearth.flame_day") + (1f - t.F("build.hearth.flame_day")) * home);
        _windowGlow?.SetShaderParameter("glow", home * t.F("build.hearth.window_glow"));
        if (_smoke is null) return;
        _smoke.SetShaderParameter("opacity", t.F("build.hearth.smoke.opacity") * share);
        var wind = new Vector3(1f, 0f, 0f).Rotated(Vector3.Up, -Mathf.DegToRad(t.F("wind.dir_deg")));
        _smoke.SetShaderParameter("wind", wind * t.F("build.hearth.smoke.drift_m") * DayLight.WeatherLookNow().Wind);
    }

    private readonly List<ReflectionProbe> _rooms = new();
    private float _roomWait;

    /// <summary>Geschlossene Raeume in selbst gebauten Haeusern (jeder Peer rechnet selbst).</summary>
    public int RoomCount { get; private set; }
    /// <summary>Stand des angefangenen Hauses; null = keines angefangen oder schon ein Raum fertig.</summary>
    public HouseRooms.Progress? HouseProgress { get; private set; }
    /// <summary>Raeume neu gerechnet (kurz nach jedem Bau).</summary>
    public event Action? RoomsChanged;

    /// <summary>Geschlossene Raeume in selbst gebauten Haeusern (<see cref="HouseRooms"/>): dort gilt das warme Umgebungslicht der Kabine statt Himmelsblau.</summary>
    private void RebuildRooms(Tuning t)
    {
        const string p = "build.rooms";
        bool Covered(Vector3 at) => Sheltered(at + Vector3.Up * t.F("build.hearth.middle_m"));
        var found = HouseRooms.Find(GameData.Db, Grid, _pieces.Values, t.F($"{p}.closed_share"), Covered);
        RoomCount = found.Count;
        // Was dem ersten Haeuschen noch fehlt, interessiert nur, solange keines steht (Auftrag «rooms»).
        HouseProgress = found.Count > 0 ? null : HouseRooms.Best(GameData.Db, Grid, _pieces.Values, t.F($"{p}.closed_share"), Covered);
        if (found.Count != _rooms.Count) GD.Print($"[Bau] Raeume: {found.Count}");
        foreach (var old in _rooms) old.QueueFree();
        _rooms.Clear();
        _roomWait = 0f;
        var (height, grow) = (t.F($"{p}.height_m"), t.F($"{p}.grow_m"));
        foreach (var room in found.Take(t.I($"{p}.max")))
        {
            var (a, b) = (Grid.World(2 * room.MinX - 1, 2 * room.MinZ - 1, room.H), Grid.World(2 * room.MaxX + 1, 2 * room.MaxZ + 1, room.H));
            var probe = new ReflectionProbe
            {
                Name = "Room", Position = (a + b) / 2f + Vector3.Up * height / 2f, Size = new Vector3(b.X - a.X + 2f * grow, height, b.Z - a.Z + 2f * grow), BlendDistance = t.F($"{p}.blend_m"),
                Interior = true, Intensity = t.F($"{p}.reflection"), CullMask = 0, UpdateMode = ReflectionProbe.UpdateModeEnum.Once, AmbientMode = ReflectionProbe.AmbientModeEnum.Color,
            };
            AddChild(probe);
            _rooms.Add(probe);
        }
        RebuildDaylight(t, found);
        RoomsChanged?.Invoke();
    }

    private void RebuildHearths(Tuning t)
    {
        if (!IsInsideTree()) return;
        if (_hearths is null) AddChild(_hearths = new Node3D { Name = "Hearths" });
        foreach (var child in _hearths.GetChildren()) child.QueueFree();
        _fires.Clear();
        var draw = DisplayServer.GetName() != "headless";
        const string p = "build.hearth";
        var (pipes, caps, plumes, warm) = (new List<Transform3D>(), new List<Transform3D>(), new List<Vector3>(), new List<Vector3>());
        var cabin = GameData.Db.Daylight.Lamp.Position;
        warm.Add(new Vector3(cabin[0], cabin[1], cabin[2]));
        foreach (var node in _nodes.Values)
        {
            if (!GameData.Db.FurnitureById.TryGetValue(node.Data.Id, out var def) || (def.Yard && def.FireM is null)) continue;
            var pose = new Transform3D(new Basis(Vector3.Up, Mathf.DegToRad(node.Data.YawDeg)), node.Data.Pos);
            var middle = node.Data.Pos + Vector3.Up * t.F($"{p}.middle_m");
            if (def.FlueM is null && def.FireM is { } hearth)
            {
                AddOpenFire(t, node, def, pose, hearth, draw, plumes, Sheltered(middle));
                continue;
            }
            if (def.FlueM is not { } flue)
            {
                if (node.Function != FurnitureUse.Light) continue;
                var indoor = Sheltered(middle);
                node.SetIndoor(indoor);
                if (indoor) warm.Add(middle);
                continue;
            }
            var top = pose * new Vector3(flue[0], flue[1], flue[2]);
            var roof = FlueExit(t, top, out var open);
            if (roof is { } exit)
            {
                warm.Add(middle);
                var (length, piece) = (exit - top.Y, t.F($"{p}.pipe_m"));
                var n = Mathf.Max(1, Mathf.CeilToInt(length / piece));
                var basis = pose.Basis.Scaled(new Vector3(1f, length / (n * piece), 1f));
                for (var i = 0; i < n; i++) pipes.Add(new Transform3D(basis, top + Vector3.Up * (length * i / n)));
                caps.Add(new Transform3D(pose.Basis, top with { Y = exit }));
                plumes.Add(top with { Y = exit + t.F($"{p}.cap_m") });
            }
            else if (open) plumes.Add(top);
            var at = def.FireM is not null && def.LightM is { } glow ? glow : t.FArr($"{p}.fire_m");
            AddFireLight(t, node, pose * new Vector3(at[0], at[1], at[2]), t.F($"{p}.light_range_m"), roof is not null);
            if (draw && def.FireM is { } foot) AddFlames(t, def, pose, foot, t.F("build.function.light.indoor.fade_begin_m"));
        }
        if (draw)
        {
            AddCopies(t.S($"{p}.pipe"), pipes);
            AddCopies(t.S($"{p}.cap"), caps);
            foreach (var at in plumes) _hearths.AddChild(Puffs(t, $"{p}.smoke", _smoke ??= PuffMaterial(t, $"{p}.smoke"), at));
        }

        var windows = 0;
        foreach (var node in _nodes.Values)
        {
            if (!GameData.Db.PartById.TryGetValue(node.Data.Id, out var part) || part.Slot != BuildCatalog.SlotInsert) continue;
            var center = node.Data.Pos + Vector3.Up * t.F($"{p}.middle_m");
            var near = warm.Where(w => Mathf.Abs(w.Y - center.Y) < t.F($"{p}.window_up_m")).Select(w => (Flat(w - center), w))
                .Where(w => w.Item1.Length() < t.F($"{p}.window_reach_m")).OrderBy(w => w.Item1.LengthSquared()).ToList();
            var front = new Basis(Vector3.Up, Mathf.DegToRad(node.Data.YawDeg)).Z;
            var lit = near.Count == 0 ? 0f : near[0].Item1.Dot(front) > 0f ? -1f : 1f; // Licht vor der Front: aussen ist hinten
            if (node.LightWindow(draw ? GlowGlass(t) : null, lit) && lit != 0f) windows++;
        }
        var count = (caps.Count, windows);
        if (count != HearthCount) GD.Print($"[Bau] Bewohnt: {caps.Count} Kamine, {windows} helle Fenster");
        HearthCount = count;
        _hearthWait = 0f;

        static Vector3 Flat(Vector3 v) => v with { Y = 0f };
    }

    private void AddFireLight(Tuning t, BuiltPiece node, Vector3 at, float range, bool indoor)
    {
        var light = new OmniLight3D
        {
            Name = "Fire", Position = at, LightColor = BuildShapes.Rgb(t.FArr("build.hearth.light_color")),
            OmniRange = range, OmniAttenuation = t.F("build.function.light.attenuation"), LightEnergy = 0f,
        };
        BuiltPiece.Indoor(light, indoor);
        _hearths!.AddChild(light);
        _fires.Add((light, node.Data.Uid * 0.37f));
    }

    private void AddFlames(Tuning t, FurnitureDef def, Transform3D pose, float[] foot, float visible)
    {
        (var flames, _flameMat) = World.Camp.Flames(t, _flameMat);
        flames.Transform = pose * new Transform3D(Basis.Identity.Scaled(Vector3.One * (def.FireScale ?? 1f)), new Vector3(foot[0], foot[1], foot[2]));
        foreach (var tongue in flames.GetChildren().OfType<GeometryInstance3D>()) tongue.VisibilityRangeEnd = visible;
        _hearths!.AddChild(flames);
    }

    /// <summary>Feuer im Freien ohne Rohr (Feuerschale): Flammen, Licht rundum und, wenn nichts darueber ist, eine Rauchfahne.</summary>
    private void AddOpenFire(Tuning t, BuiltPiece node, FurnitureDef def, Transform3D pose, float[] foot, bool draw, List<Vector3> plumes, bool covered)
    {
        var at = def.LightM ?? foot;
        AddFireLight(t, node, pose * new Vector3(at[0], at[1], at[2]), def.LightRangeM ?? t.F("build.hearth.light_range_m"), covered);
        if (!covered) plumes.Add(pose * new Vector3(foot[0], foot[1] + t.F("build.hearth.open_smoke_up_m"), foot[2]));
        if (draw) AddFlames(t, def, pose, foot, t.F("build.hearth.open_visible_m"));
    }

    /// <summary>
    /// Wo ein Rohr ab <paramref name="top"/> das oberste Dach verlaesst (Hoehe der Oberseite). Null: nichts darueber (<paramref name="open"/>)
    /// oder hoeher als <c>max_m</c> verdeckt (Huette unter dem Turm).
    /// </summary>
    private float? FlueExit(Tuning t, Vector3 top, out bool open)
    {
        const string p = "build.hearth";
        var (max, thick) = (t.F($"{p}.max_m"), t.F($"{p}.probe_m"));
        var space = GetWorld3D().DirectSpaceState;
        float? exit = null;
        var from = top.Y;
        while (true)
        {
            var up = PhysicsRayQueryParameters3D.Create(top with { Y = from + 0.02f }, top with { Y = top.Y + t.F("build.place.sky_m") }, WorldLayer);
            up.HitBackFaces = false;
            var hit = space.IntersectRay(up);
            if (hit.Count == 0) break;
            var under = hit["position"].AsVector3().Y;
            if (under - top.Y > max) { open = false; return exit; }
            var down = space.IntersectRay(PhysicsRayQueryParameters3D.Create(top with { Y = under + thick }, top with { Y = under }, WorldLayer));
            from = down.Count > 0 ? Mathf.Max(down["position"].AsVector3().Y, under + 0.02f) : under + thick;
            exit = from;
        }
        open = exit is null;
        return exit;
    }

    private void AddCopies(string model, List<Transform3D> places)
    {
        if (places.Count == 0 || Scatter.LoadMesh(model) is not ({ } mesh, var local)) return;
        var multi = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = mesh, InstanceCount = places.Count };
        for (var i = 0; i < places.Count; i++) multi.SetInstanceTransform(i, places[i] * local);
        _hearths!.AddChild(new MultiMeshInstance3D { Name = model, Multimesh = multi });
    }

    /// <summary>Material einer duennen Rauch- oder Dampffahne (<paramref name="p"/> = Tuning-Pfad): derselbe Shader wie beim Waldbrand, nur klein und hell.</summary>
    public static ShaderMaterial PuffMaterial(Tuning t, string p)
    {
        var size = t.FArr($"{p}.size_m");
        var m = new ShaderMaterial { Shader = Res.Load<Shader>("res://assets/shaders/smoke_plume.gdshader") };
        m.SetShaderParameter("puff", Res.Load<Texture2D>("res://assets/fx/smoke_puff.png"));
        m.SetShaderParameter("height", t.F($"{p}.height_m"));
        m.SetShaderParameter("base_size", size[0]);
        m.SetShaderParameter("top_size", size[1]);
        m.SetShaderParameter("speed", t.F($"{p}.speed"));
        m.SetShaderParameter("wobble", t.F($"{p}.wobble_m"));
        m.SetShaderParameter("opacity", t.F($"{p}.opacity"));
        m.SetShaderParameter("wind", new Vector3(1f, 0f, 0f).Rotated(Vector3.Up, -Mathf.DegToRad(t.F("wind.dir_deg"))) * t.F($"{p}.drift_m"));
        m.SetShaderParameter("col_base", BuildShapes.Rgb(t.FArr($"{p}.color_base")));
        m.SetShaderParameter("col_top", BuildShapes.Rgb(t.FArr($"{p}.color_top")));
        return m;
    }

    /// <summary>Duenne Fahne aus aufsteigenden Ballen.</summary>
    public static MultiMeshInstance3D Puffs(Tuning t, string p, ShaderMaterial material, Vector3 at)
    {
        var size = t.FArr($"{p}.size_m");
        var height = t.F($"{p}.height_m");
        var n = t.I($"{p}.puffs");
        var multi = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, Mesh = new QuadMesh { Material = material }, InstanceCount = n };
        for (var i = 0; i < n; i++)
        {
            multi.SetInstanceTransform(i, Transform3D.Identity);
            multi.SetInstanceCustomData(i, new Color(Mathf.PosMod(i * 0.618f, 1f), (float)i / n, 0f));
        }
        var reach = t.F($"{p}.drift_m") * 3f + size[1];
        return new MultiMeshInstance3D
        {
            Name = "Plume", Position = at, Multimesh = multi, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            CustomAabb = new Aabb(new Vector3(-reach, -1f, -reach), new Vector3(2f * reach, height + size[1] + 1f, 2f * reach)),
            VisibilityRangeEnd = t.F($"{p}.visible_m"),
        };
    }

    /// <summary>Fensterglas mit zweitem Durchgang fuer das warme Licht, ein Material fuer alle Fenster.</summary>
    private Material GlowGlass(Tuning t)
    {
        if (_glowGlass is not null) return _glowGlass;
        _windowGlow = new ShaderMaterial { Shader = Res.Load<Shader>("res://assets/shaders/window_glow.gdshader") };
        _windowGlow.SetShaderParameter("color", BuildShapes.Rgb(t.FArr("build.hearth.window_color")));
        _windowGlow.SetShaderParameter("fade_m", t.F("build.hearth.window_fade_m"));
        _glowGlass = (StandardMaterial3D)Res.Load<StandardMaterial3D>("res://assets/materials/PAL_Glass.tres").Duplicate();
        _glowGlass.NextPass = _windowGlow;
        return _glowGlass;
    }
}
