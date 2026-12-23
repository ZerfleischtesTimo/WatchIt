using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Tageslicht durch Fenster: Jedes verglaste Fenster eines geschlossenen Raums (<see cref="HouseRooms"/>) hellt den Raum von der Scheibe her auf,
/// waermer und staerker, wenn die Sonne hineinscheint. Dazu ein sichtbarer Strahl (<c>sun_shaft.gdshader</c>), auch in der Turmkabine.
/// Reines Bild (<c>build.daylight</c>), jeder Peer rechnet selbst.
/// </summary>
public partial class BuildService
{
    private Node3D? _daylight;
    private ShaderMaterial? _shaft;
    private float _dayWait;
    private readonly List<(SpotLight3D Light, Vector3 Inward, float Area)> _panes = new();

    /// <summary>Fenster, die einen eigenen Raum erhellen, und Strahlen insgesamt (mit Kabine); fuer Tests und Log.</summary>
    public (int Panes, int Shafts) DaylightCount { get; private set; }

    /// <summary>Nach jedem Bau: welches Fenster fuehrt in welchen Raum.</summary>
    private void RebuildDaylight(Tuning t, List<HouseRooms.Box> rooms)
    {
        const string p = "build.daylight";
        if (_daylight is null) AddChild(_daylight = new Node3D { Name = "Daylight" });
        foreach (var child in _daylight.GetChildren()) child.QueueFree();
        _panes.Clear();
        _dayWait = 0f;
        var (height, reach, shafts) = (t.F("build.rooms.height_m"), t.F($"{p}.probe_m"), 0);
        var cabin = GameData.Db.Daylight.Interior;
        var (mid, size) = (new Vector3(cabin.Position[0], cabin.Position[1], cabin.Position[2]), new Vector3(cabin.SizeM[0], cabin.SizeM[1], cabin.SizeM[2]));
        foreach (var node in _nodes.Values)
        {
            if (!GameData.Db.PartById.TryGetValue(node.Data.Id, out var part) || part.Slot != BuildCatalog.SlotInsert) continue;
            if (part.Fits is not ("window_small" or "window_large") || !node.LightWindow(null, 0f)) continue;
            var opening = t.FArr($"build.place.{part.Fits}_m");
            var turn = new Basis(Vector3.Up, Mathf.DegToRad(node.Data.YawDeg));
            foreach (var side in new[] { 1f, -1f })
            {
                var inward = turn.Z * side;
                var inside = node.Data.Pos + inward * reach;
                Aabb? room = null;
                var own = false;
                var (cx, cz) = Grid.CellOf(inside);
                var h = Grid.Key(node.Data.Pos).H;
                foreach (var r in rooms)
                {
                    if (r.H != h || cx < r.MinX || cx > r.MaxX || cz < r.MinZ || cz > r.MaxZ) continue;
                    var (a, b) = (Grid.World(2 * r.MinX - 1, 2 * r.MinZ - 1, h), Grid.World(2 * r.MaxX + 1, 2 * r.MaxZ + 1, h));
                    (room, own) = (new Aabb(a, b - a + Vector3.Up * height), true);
                    break;
                }
                var box = new Aabb(mid - size / 2f, size);
                if (room is null && box.HasPoint(inside + Vector3.Up * opening[2])) room = box;
                if (room is not { } space) continue;
                // Lokal: +Z ins Zimmer, Y nach oben, Ursprung in der Mitte der Scheibe
                var pose = new Transform3D(new Basis(Vector3.Up.Cross(inward), Vector3.Up, inward), node.Data.Pos + Vector3.Up * (opening[2] + opening[1] / 2f));
                AddShaft(t, pose, opening, pose.AffineInverse() * space);
                shafts++;
                if (!own) break;
                var light = new SpotLight3D
                {
                    Name = "Pane", SpotRange = t.F($"{p}.range_m"), SpotAngle = t.F($"{p}.angle_deg"), SpotAttenuation = t.F($"{p}.attenuation"), LightSpecular = 0f, LightEnergy = 0f,
                    DistanceFadeEnabled = true, DistanceFadeBegin = t.F("build.function.light.indoor.fade_begin_m"), DistanceFadeLength = t.F("build.function.light.indoor.fade_length_m"),
                    Transform = new Transform3D(Basis.LookingAt(inward + Vector3.Down * t.F($"{p}.down"), Vector3.Up), pose.Origin),
                };
                _daylight.AddChild(light);
                _panes.Add((light, inward, opening[0] * opening[1]));
                break;
            }
        }
        var count = (_panes.Count, shafts);
        if (count != DaylightCount) GD.Print($"[Bau] Tageslicht: {_panes.Count} Fenster in Raeume, {shafts} Strahlen");
        DaylightCount = count;
    }

    private void AddShaft(Tuning t, Transform3D pose, float[] opening, Aabb room)
    {
        if (DisplayServer.GetName() == "headless") return;
        const string p = "build.daylight.shaft";
        if (_shaft is null)
        {
            _shaft = new ShaderMaterial { Shader = Res.Load<Shader>("res://assets/shaders/sun_shaft.gdshader") };
            foreach (var key in new[] { "density", "forward", "bar_m", "fade", "visible_m" }) _shaft.SetShaderParameter(key, t.F($"{p}.{key}"));
        }
        var mesh = new MeshInstance3D
        {
            Name = "Shaft", Mesh = new BoxMesh { Size = Vector3.One, Material = _shaft }, Transform = pose, CustomAabb = room.Merge(new Aabb(Vector3.Zero, Vector3.One * 0.01f)),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, VisibilityRangeEnd = t.F($"{p}.visible_m") + room.Size.Length(),
        };
        _daylight!.AddChild(mesh);
        mesh.SetInstanceShaderParameter("half_m", new Vector2(opening[0], opening[1]) / 2f);
        mesh.SetInstanceShaderParameter("room_min", room.Position);
        mesh.SetInstanceShaderParameter("room_max", room.End);
    }

    private void UpdateDaylight(float dt)
    {
        if ((_panes.Count == 0 && _shaft is null) || (_dayWait -= dt) > 0f) return;
        var t = GameData.Tuning;
        const string p = "build.daylight";
        _dayWait = t.F("build.function.light.update_s");
        var (toSun, color, energy) = DayLight.SunNow;
        _shaft?.SetShaderParameter("strength", energy * t.F($"{p}.shaft.strength"));
        _shaft?.SetShaderParameter("color", color);
        var sky = BuildShapes.Rgb(t.FArr($"{p}.sky_color"));
        foreach (var (light, inward, area) in _panes)
        {
            var direct = Mathf.Clamp(-toSun.Dot(inward), 0f, 1f);
            light.LightColor = sky.Lerp(color, t.F($"{p}.sun_tint") * (0.5f + 0.5f * direct));
            light.LightEnergy = area * energy * t.F($"{p}.energy") * (1f + t.F($"{p}.sun_boost") * direct);
            light.Visible = light.LightEnergy > 0.01f;
        }
    }
}
