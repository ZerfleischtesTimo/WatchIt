using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Sichtbare Blitze bei Gewitter (<c>tuning.json</c> → <c>weather_look.bolt</c>): ein verzweigter Lichtfaden aus den Wolken in den Wald. Steht ein
/// Blitzableiter in der Naehe, schlaegt ein Teil davon ein und beleuchtet die Station. Nur Darstellung, jeder Peer sieht seine eigenen Blitze.
/// </summary>
public partial class Lightning : Node3D
{
    private const string P = "weather_look.bolt";
    private readonly RandomNumberGenerator _rng = new();
    private MeshInstance3D _bolt = null!;
    private StandardMaterial3D _material = null!;
    private OmniLight3D _light = null!;
    private Color _color;
    private float _left, _life, _energy;
    private bool _hold;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        _rng.Randomize();
        var c = t.FArr($"{P}.color");
        (_color, _life, _energy, _hold) = (new Color(c[0], c[1], c[2]), t.F($"{P}.life_s"), t.F($"{P}.light_energy"), CmdArgs.Has("bolt"));
        _material = new StandardMaterial3D
        {
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, Transparency = BaseMaterial3D.TransparencyEnum.Alpha, BlendMode = BaseMaterial3D.BlendModeEnum.Add,
            CullMode = BaseMaterial3D.CullModeEnum.Disabled, DisableFog = true, DisableReceiveShadows = true,
        };
        _bolt = new MeshInstance3D { Name = "Bolt", CastShadow = GeometryInstance3D.ShadowCastingSetting.Off, Visible = false };
        _light = new OmniLight3D { Name = "Strike", LightColor = _color, OmniRange = t.F($"{P}.light_range_m"), Visible = false };
        AddChild(_bolt);
        AddChild(_light);
    }

    /// <summary>Blitz ausloesen. Rueckgabe: Abstand des Einschlags zur Kamera in Metern (fuer den Donner).</summary>
    public float Strike()
    {
        var t = GameData.Tuning;
        var eye = GetViewport().GetCamera3D() is { } cam ? cam.GlobalTransform : Transform3D.Identity;
        var rod = Rod(t, eye.Origin);
        var hit = rod ?? InForest(t, eye);
        var top = hit + new Vector3(_rng.RandfRange(-1f, 1f), 0f, _rng.RandfRange(-1f, 1f)) * t.F($"{P}.lean_m") + Vector3.Up * t.F($"{P}.cloud_m");
        var away = eye.Origin.DistanceTo(hit);
        _bolt.Mesh = Build(t, top, hit, eye.Origin);
        _light.Position = hit + Vector3.Up * t.F($"{P}.light_up_m");
        _light.Visible = rod is not null;
        _bolt.Visible = true;
        _left = _life;
        Fade();
        return away;
    }

    /// <summary>Spitze eines Blitzableiters in Reichweite, falls er diesmal getroffen wird.</summary>
    private Vector3? Rod(Tuning t, Vector3 eye)
    {
        var (id, reach) = (t.S($"{P}.rod_id"), t.F($"{P}.rod_reach_m"));
        var rods = BuildService.Current?.Pieces.Where(p => p.Id == id && p.Pos.DistanceTo(eye) < reach).ToArray() ?? System.Array.Empty<Placed>();
        if (rods.Length == 0 || (!_hold && _rng.Randf() > t.F($"{P}.rod_chance"))) return null;
        return rods[_rng.RandiRange(0, rods.Length - 1)].Pos + Vector3.Up * t.F($"{P}.rod_tip_m");
    }

    /// <summary>Stelle im Wald; ein Teil der Blitze faellt dort, wohin man gerade schaut.</summary>
    private Vector3 InForest(Tuning t, Transform3D eye)
    {
        var range = t.FArr($"{P}.distance_m");
        var ahead = Mathf.Atan2(-eye.Basis.Z.X, -eye.Basis.Z.Z);
        var half = Mathf.DegToRad(t.F($"{P}.view_half_deg"));
        var a = _hold || _rng.Randf() < t.F($"{P}.view_share") ? ahead + _rng.RandfRange(-half, half) : _rng.Randf() * Mathf.Tau;
        var d = _rng.RandfRange(range[0], range[1]);
        var at = eye.Origin + new Vector3(Mathf.Sin(a), 0f, Mathf.Cos(a)) * d;
        at.Y = (TerrainSampler.Find(GetParent())?.HeightAt(at.X, at.Z) ?? 0f) - t.F($"{P}.sink_m"); // endet im Boden, nicht ueber fernen Wipfeln
        return at;
    }

    public override void _Process(double delta)
    {
        if (_left <= 0f || _hold) return;
        _left -= (float)delta;
        if (_left > 0f) { Fade(); return; }
        (_bolt.Visible, _light.Visible) = (false, false);
    }

    private void Fade()
    {
        var k = Mathf.Clamp(_left / _life, 0f, 1f);
        _material.AlbedoColor = new Color(_color.R * 3f, _color.G * 3f, _color.B * 3f, k);
        _light.LightEnergy = _energy * k;
    }

    /// <summary>Gezackter Weg: Strecke immer wieder halbieren und die Mitte seitlich versetzen (<paramref name="rough"/> = Anteil der Laenge).</summary>
    public static Vector3[] Path(Vector3 from, Vector3 to, int splits, float rough, RandomNumberGenerator rng)
    {
        var points = new List<Vector3> { from, to };
        for (var s = 0; s < splits; s++)
            for (var i = points.Count - 1; i > 0; i--)
            {
                var (a, b) = (points[i - 1], points[i]);
                var off = new Vector3(rng.RandfRange(-1f, 1f), rng.RandfRange(-0.3f, 0.3f), rng.RandfRange(-1f, 1f)) * (a.DistanceTo(b) * rough);
                points.Insert(i, a.Lerp(b, 0.5f) + off);
            }
        return points.ToArray();
    }

    private ArrayMesh Build(Tuning t, Vector3 top, Vector3 hit, Vector3 eye)
    {
        var (splits, rough) = (t.I($"{P}.splits"), t.F($"{P}.rough"));
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        var main = Path(top, hit, splits, rough, _rng);
        Ribbon(st, main, eye, t.F($"{P}.width_deg"), 1f);
        for (var i = 0; i < t.I($"{P}.branches"); i++)
        {
            var from = main[_rng.RandiRange(main.Length / 6, main.Length * 3 / 4)];
            var length = top.DistanceTo(hit) * _rng.RandfRange(0.12f, 0.3f);
            var to = from + new Vector3(_rng.RandfRange(-1f, 1f), -_rng.RandfRange(0.5f, 1.1f), _rng.RandfRange(-1f, 1f)).Normalized() * length;
            Ribbon(st, Path(from, to, splits - 1, rough, _rng), eye, t.F($"{P}.width_deg") * 0.45f, 0f);
        }
        var mesh = st.Commit();
        mesh.SurfaceSetMaterial(0, _material);
        return mesh;
    }

    /// <summary>Band quer zum Blick; die Breite waechst mit dem Abstand, damit ferne Blitze sichtbar bleiben. <paramref name="end"/> = Breite am Ende als Anteil.</summary>
    private static void Ribbon(SurfaceTool st, Vector3[] path, Vector3 eye, float widthDeg, float end)
    {
        var sides = new Vector3[path.Length];
        for (var i = 0; i < path.Length; i++)
        {
            var along = path[Mathf.Min(i + 1, path.Length - 1)] - path[Mathf.Max(i - 1, 0)];
            var view = path[i] - eye;
            var side = along.Cross(view);
            sides[i] = (side.LengthSquared() > 1e-6f ? side.Normalized() : Vector3.Right) * view.Length() * Mathf.DegToRad(widthDeg) * 0.5f * Mathf.Lerp(1f, end, i / (path.Length - 1f));
        }
        for (var i = 1; i < path.Length; i++)
            foreach (var v in new[] { path[i - 1] - sides[i - 1], path[i - 1] + sides[i - 1], path[i] + sides[i], path[i - 1] - sides[i - 1], path[i] + sides[i], path[i] - sides[i] })
                st.AddVertex(v);
    }
}
