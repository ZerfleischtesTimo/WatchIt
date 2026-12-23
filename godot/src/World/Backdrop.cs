using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Ferne Bergketten rund um die Karte: mehrere Ringe hinter dem Fern-Gelaende, jeder weiter hinten hoeher und
/// heller (Luftperspektive). Jeder Ring ist ein Hang mit Graten und Rinnen (Hoehenfeld ueber Winkel und Tiefe), damit die Sonne Flanken zeichnet. Form und Staffelung stehen in <c>data/daylight.json</c> (<c>backdrop</c>),
/// die Farben fuehrt <see cref="DayLight"/> nach; ohne DayLight (Menue) gilt die Stuetzstelle <c>default_hour</c>.
/// </summary>
public partial class Backdrop : MeshInstance3D
{
    private static readonly float[] PeakSteps = { 1f, 2.7f, 8f };
    private ShaderMaterial _mat = null!;

    public int Layers { get; private set; }

    public override void _Ready()
    {
        var d = GameData.Db.Daylight;
        var b = d.Backdrop;
        _mat = new ShaderMaterial { Shader = Res.Load<Shader>("res://assets/shaders/backdrop.gdshader") };
        _mat.SetShaderParameter("foot_haze", b.FootHaze);
        _mat.SetShaderParameter("relief", b.Relief);
        _mat.SetShaderParameter("tree_line", b.TreeLine);
        _mat.SetShaderParameter("snow_line", b.SnowLine);

        var mesh = new ArrayMesh();
        for (var li = 0; li < b.Layers.Count; li++) mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, Ring(b, li));
        Mesh = mesh;
        MaterialOverride = _mat;
        CastShadow = ShadowCastingSetting.Off;
        ExtraCullMargin = 1000f;
        Layers = b.Layers.Count;

        var key = d.Keys.Find(k => Mathf.IsEqualApprox(k.Hour, b.DefaultHour)) ?? d.Keys[0];
        SetColors(new Color(key.RidgeColor[0], key.RidgeColor[1], key.RidgeColor[2]),
            new Color(key.SkyHorizon[0], key.SkyHorizon[1], key.SkyHorizon[2]));
    }

    /// <summary>
    /// Ein Ring als Hang von vorne unten bis zum Grat. Rauschen auf dem Einheitskreis (nahtlos): grobe Form und Gipfel bestimmen den Grat,
    /// gefaltetes Rauschen legt Rippen in den Hang, die zum Fuss auslaufen.
    /// </summary>
    private static Godot.Collections.Array Ring(BackdropDef b, int li)
    {
        var layer = b.Layers[li];
        var noise = new FastNoiseLite { Seed = b.Seed + li, NoiseType = FastNoiseLite.NoiseTypeEnum.Simplex, Frequency = 1f, FractalType = FastNoiseLite.FractalTypeEnum.None };
        var (n, m) = (b.Segments, b.Rows);
        float Fold(float x, float y, float z)
        {
            var r = 1f - Mathf.Abs(noise.GetNoise3D(x, y, z));
            return r * r;
        }
        var points = new Vector3[(n + 1) * (m + 1)];
        for (var i = 0; i <= n; i++)
        {
            var a = Mathf.Tau * (i % n) / n;
            var (sx, sz) = (Mathf.Sin(a), Mathf.Cos(a));
            var broad = 0.5f + 0.5f * noise.GetNoise2D(sx * b.BroadFreq, sz * b.BroadFreq);
            // Gipfel in drei Groessen: breite Stoecke, Nebengipfel, Zacken. Nur eine Groesse ergaebe einzelne Nadeln.
            var peak = 0f;
            for (var (step, w) = (0, 0.62f); step < PeakSteps.Length; step++, w *= 0.42f)
                peak += w * (1f - Mathf.Abs(noise.GetNoise3D(sx * b.PeakFreq * PeakSteps[step], sz * b.PeakFreq * PeakSteps[step], 3f + 5f * step)));
            var crest = layer.Height * (b.MinHeightFactor + (1f - b.MinHeightFactor) * (broad * (1f - b.PeakShare) + peak * b.PeakShare));
            for (var k = 0; k <= m; k++)
            {
                var v = (float)k / m;
                var rib = Fold(sx * b.RibFreq, sz * b.RibFreq, v * 1.1f) - 0.5f;
                var fine = Fold(sx * b.RibFreq * 2.7f, sz * b.RibFreq * 2.7f, v * 2.3f + 9f) - 0.5f;
                var h = crest * (Mathf.Pow(v, 1.3f) + (rib * b.RibShare + fine * b.RibShare * 0.45f) * Mathf.Sin(Mathf.Pi * Mathf.Min(v * 0.62f + 0.08f, 1f)) * Mathf.SmoothStep(0f, 0.25f, v));
                points[i * (m + 1) + k] = new Vector3(sx, 0f, -sz) * (layer.Radius + layer.Depth * v) + Vector3.Up * (b.BaseY + h);
            }
        }
        var normals = new Vector3[points.Length];
        var colors = new Color[points.Length];
        var uvs = new Vector2[points.Length];
        var top = 0f;
        foreach (var p in points) top = Mathf.Max(top, p.Y - b.BaseY);
        for (var i = 0; i <= n; i++)
        for (var k = 0; k <= m; k++)
        {
            var at = i * (m + 1) + k;
            var (left, right) = (points[(i == 0 ? n - 1 : i - 1) * (m + 1) + k], points[(i == n ? 1 : i + 1) * (m + 1) + k]);
            var (down, up) = (points[k == 0 ? at : at - 1], points[k == m ? at : at + 1]);
            var normal = (right - left).Cross(up - down).Normalized();
            normals[at] = normal.Y < 0f ? -normal : normal;
            colors[at] = new Color(layer.Haze, Mathf.Clamp((points[at].Y - b.BaseY) / top, 0f, 1f), 0f);
            uvs[at] = new Vector2(Mathf.Tau * i / n * layer.Radius, (float)k / m);
        }
        var index = new int[n * m * 6];
        var o = 0;
        for (var i = 0; i < n; i++)
        for (var k = 0; k < m; k++)
        {
            var (p, q) = (i * (m + 1) + k, (i + 1) * (m + 1) + k);
            foreach (var x in new[] { p, p + 1, q + 1, p, q + 1, q }) index[o++] = x;
        }
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = points;
        arrays[(int)Mesh.ArrayType.Normal] = normals;
        arrays[(int)Mesh.ArrayType.Color] = colors;
        arrays[(int)Mesh.ArrayType.TexUV] = uvs;
        arrays[(int)Mesh.ArrayType.Index] = index;
        return arrays;
    }

    public void SetColors(Color ridge, Color horizon)
    {
        _mat.SetShaderParameter("ridge_color", ridge);
        _mat.SetShaderParameter("horizon_color", horizon);
    }
}
