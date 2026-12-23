using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Ferne Bergketten rund um die Karte: mehrere Ringe hinter dem Fern-Gelaende, jeder weiter hinten hoeher und
/// heller (Luftperspektive). Form und Staffelung stehen in <c>data/daylight.json</c> (<c>backdrop</c>),
/// die Farben fuehrt <see cref="DayLight"/> nach; ohne DayLight (Menue) gilt die Stuetzstelle <c>default_hour</c>.
/// </summary>
public partial class Backdrop : MeshInstance3D
{
    private ShaderMaterial _mat = null!;

    public int Layers { get; private set; }

    public override void _Ready()
    {
        var d = GameData.Db.Daylight;
        var b = d.Backdrop;
        _mat = new ShaderMaterial { Shader = Res.Load<Shader>("res://assets/shaders/backdrop.gdshader") };
        _mat.SetShaderParameter("foot_haze", b.FootHaze);

        var noise = new FastNoiseLite { Seed = b.Seed, NoiseType = FastNoiseLite.NoiseTypeEnum.Simplex, Frequency = 1f };
        var st = new SurfaceTool();
        st.Begin(Mesh.PrimitiveType.Triangles);
        for (var li = 0; li < b.Layers.Count; li++)
        {
            var layer = b.Layers[li];
            var color = new Color(layer.Haze, 0, 0);
            Vector3 P(int i, bool top)
            {
                var a = Mathf.Tau * i / b.Segments;
                var dir = new Vector3(Mathf.Sin(a), 0, -Mathf.Cos(a));
                if (!top) return dir * layer.Radius + Vector3.Up * b.BaseY;
                // Auf einem Kreis im Rauschfeld abtasten: nahtlos. Grobe Form + Zacken.
                var c = new Vector2(Mathf.Sin(a), Mathf.Cos(a));
                var off = li * 17.3f;
                var n = 0.5f + 0.5f * noise.GetNoise2D(c.X * b.BroadFreq + off, c.Y * b.BroadFreq - off);
                // Grate: 1 - |Rauschen| ergibt spitze Gipfel statt runder Huegel.
                var j = 1f - Mathf.Abs(noise.GetNoise2D(c.X * b.PeakFreq - off, c.Y * b.PeakFreq + off));
                j *= j;
                var h = layer.Height * (b.MinHeightFactor + (1f - b.MinHeightFactor) * (n * (1f - b.PeakShare) + j * b.PeakShare));
                return dir * layer.Radius + Vector3.Up * (b.BaseY + h);
            }
            for (var i = 0; i < b.Segments; i++)
            {
                var (b0, b1, t0, t1) = (P(i, false), P(i + 1, false), P(i, true), P(i + 1, true));
                void V(Vector3 p, float v) { st.SetColor(color); st.SetUV(new Vector2(0, v)); st.AddVertex(p); }
                V(b0, 0); V(t0, 1); V(t1, 1);
                V(b0, 0); V(t1, 1); V(b1, 0);
            }
        }
        Mesh = st.Commit();
        MaterialOverride = _mat;
        CastShadow = ShadowCastingSetting.Off;
        ExtraCullMargin = 1000f;
        Layers = b.Layers.Count;

        var key = d.Keys.Find(k => Mathf.IsEqualApprox(k.Hour, b.DefaultHour)) ?? d.Keys[0];
        SetColors(new Color(key.RidgeColor[0], key.RidgeColor[1], key.RidgeColor[2]),
            new Color(key.SkyHorizon[0], key.SkyHorizon[1], key.SkyHorizon[2]));
    }

    public void SetColors(Color ridge, Color horizon)
    {
        _mat.SetShaderParameter("ridge_color", ridge);
        _mat.SetShaderParameter("horizon_color", horizon);
    }
}
