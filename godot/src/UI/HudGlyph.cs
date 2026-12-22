using Godot;

namespace SmokeSpotters.UI;

/// <summary>
/// Kleines, per Code gezeichnetes Symbol fuers HUD (Uhr, Flamme, Vertrauen, Gutschrift, Essen, Gewicht, Haken, Auftrag,
/// Rucksack, Maus mit linker Taste, Fortschrittsring).
/// Ersetzt Textzeilen durch Zeichen, solange es keine Icon-Dateien gibt. Formen in Anteilen der Kantenlaenge.
/// </summary>
public partial class HudGlyph : Control
{
    public enum Kind { Clock, Flame, Trust, Coin, Food, Weight, Check, Task, Backpack, Mouse, Ring }

    /// <summary>Strichstaerke als Anteil der Kantenlaenge.</summary>
    private const float Stroke = 0.1f;
    private const int ArcPoints = 24;
    private const int StarTips = 5;

    private Kind _kind;
    private Color _tint = Colors.White;

    public Color Tint
    {
        get => _tint;
        set
        {
            if (_tint == value) return;
            _tint = value;
            QueueRedraw();
        }
    }

    private float _value;

    /// <summary>Fuellung 0..1 fuer <see cref="Kind.Ring"/> (Fortschritt im Uhrzeigersinn ab oben).</summary>
    public float Value
    {
        get => _value;
        set
        {
            value = Mathf.Clamp(value, 0f, 1f);
            if (Mathf.IsEqualApprox(_value, value)) return;
            _value = value;
            QueueRedraw();
        }
    }

    /// <summary>Strichstaerke des Rings in Pixeln (0 = aus der Kantenlaenge).</summary>
    public float RingWidth { get; set; }

    public void SetKind(Kind kind, Color tint)
    {
        if (_kind == kind && _tint == tint) return;
        _kind = kind;
        _tint = tint;
        QueueRedraw();
    }

    public static HudGlyph Make(Control parent, Kind kind, Color tint, int px)
    {
        var glyph = new HudGlyph
        {
            _kind = kind, _tint = tint, CustomMinimumSize = new Vector2(px, px), MouseFilter = MouseFilterEnum.Ignore,
            SizeFlagsVertical = SizeFlags.ShrinkCenter, SizeFlagsHorizontal = SizeFlags.ShrinkCenter,
        };
        parent.AddChild(glyph);
        return glyph;
    }

    public override void _Draw()
    {
        var s = Mathf.Min(Size.X, Size.Y);
        if (s <= 0f) return;
        var origin = (Size - new Vector2(s, s)) / 2f;
        Vector2 P(float x, float y) => origin + new Vector2(x, y) * s;
        var w = Mathf.Max(1f, s * Stroke);
        var mid = P(0.5f, 0.5f);

        switch (_kind)
        {
            case Kind.Clock:
                DrawArc(mid, s * 0.4f, 0f, Mathf.Tau, ArcPoints, _tint, w, true);
                DrawLine(mid, P(0.5f, 0.26f), _tint, w, true);
                DrawLine(mid, P(0.68f, 0.56f), _tint, w, true);
                break;
            case Kind.Flame:
                DrawColoredPolygon(new[]
                {
                    P(0.5f, 0.04f), P(0.66f, 0.3f), P(0.8f, 0.52f), P(0.8f, 0.72f), P(0.66f, 0.92f), P(0.5f, 0.97f),
                    P(0.34f, 0.92f), P(0.2f, 0.72f), P(0.2f, 0.55f), P(0.32f, 0.4f), P(0.4f, 0.5f), P(0.44f, 0.28f),
                }, _tint);
                break;
            case Kind.Trust:
                var star = new Vector2[StarTips * 2];
                for (var i = 0; i < star.Length; i++)
                {
                    var angle = -Mathf.Pi / 2f + i * Mathf.Pi / StarTips;
                    star[i] = mid + new Vector2(Mathf.Cos(angle), Mathf.Sin(angle)) * s * (i % 2 == 0 ? 0.48f : 0.2f);
                }
                DrawColoredPolygon(star, _tint);
                break;
            case Kind.Coin:
                DrawCircle(mid, s * 0.44f, _tint);
                DrawArc(mid, s * 0.27f, 0f, Mathf.Tau, ArcPoints, _tint.Darkened(0.45f), w, true);
                break;
            case Kind.Food:
                DrawCircle(P(0.5f, 0.6f), s * 0.34f, _tint);
                DrawLine(P(0.5f, 0.32f), P(0.6f, 0.08f), _tint, w, true);
                break;
            case Kind.Weight:
                DrawColoredPolygon(new[] { P(0.14f, 0.94f), P(0.86f, 0.94f), P(0.7f, 0.4f), P(0.3f, 0.4f) }, _tint);
                DrawArc(P(0.5f, 0.3f), s * 0.15f, Mathf.Pi, Mathf.Tau, ArcPoints / 2, _tint, w, true);
                break;
            case Kind.Check:
                DrawPolyline(new[] { P(0.14f, 0.55f), P(0.4f, 0.8f), P(0.86f, 0.22f) }, _tint, w * 1.4f, true);
                break;
            case Kind.Task:
                DrawColoredPolygon(new[] { P(0.5f, 0.1f), P(0.9f, 0.5f), P(0.5f, 0.9f), P(0.1f, 0.5f) }, _tint);
                break;
            case Kind.Backpack:
                // Rucksack: Koerper, Deckelklappe, Vortasche (dunkler) und Tragegriff
                DrawColoredPolygon(new[] { P(0.2f, 0.94f), P(0.8f, 0.94f), P(0.86f, 0.42f), P(0.7f, 0.24f), P(0.3f, 0.24f), P(0.14f, 0.42f) }, _tint);
                DrawArc(P(0.5f, 0.24f), s * 0.14f, Mathf.Pi, Mathf.Tau, ArcPoints / 2, _tint, w, true);
                DrawRect(new Rect2(P(0.3f, 0.6f), new Vector2(0.4f, 0.24f) * s), _tint.Darkened(0.45f));
                DrawLine(P(0.16f, 0.46f), P(0.84f, 0.46f), _tint.Darkened(0.45f), w * 0.8f, true);
                break;
            case Kind.Mouse:
                // Maus mit gefuellter linker Taste
                var body = new Vector2[ArcPoints + 2];
                for (var i = 0; i <= ArcPoints / 2; i++)
                {
                    var a = Mathf.Pi + i * Mathf.Pi / (ArcPoints / 2f);
                    body[i] = P(0.5f, 0.36f) + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * s * 0.26f;
                }
                for (var i = 0; i <= ArcPoints / 2; i++)
                {
                    var a = i * Mathf.Pi / (ArcPoints / 2f);
                    body[ArcPoints / 2 + 1 + i] = P(0.5f, 0.68f) + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * s * 0.26f;
                }
                DrawPolyline(body, _tint, w, true);
                DrawLine(body[^1], body[0], _tint, w, true);
                DrawLine(P(0.24f, 0.46f), P(0.76f, 0.46f), _tint, w, true);
                DrawLine(P(0.5f, 0.1f), P(0.5f, 0.46f), _tint, w, true);
                var left = new Vector2[ArcPoints / 4 + 3];
                for (var i = 0; i <= ArcPoints / 4; i++)
                {
                    var a = Mathf.Pi + i * (Mathf.Pi / 2f) / (ArcPoints / 4f);
                    left[i] = P(0.5f, 0.36f) + new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * s * 0.26f;
                }
                left[^2] = P(0.5f, 0.46f);
                left[^1] = P(0.24f, 0.46f);
                DrawColoredPolygon(left, _tint);
                break;
            case Kind.Ring:
                var rw = RingWidth > 0f ? RingWidth : w;
                var radius = s / 2f - rw / 2f;
                DrawArc(mid, radius, 0f, Mathf.Tau, ArcPoints * 2, new Color(_tint, _tint.A * 0.25f), rw, true);
                if (_value > 0f)
                    DrawArc(mid, radius, -Mathf.Pi / 2f, -Mathf.Pi / 2f + Mathf.Tau * _value, Mathf.Max(2, Mathf.CeilToInt(ArcPoints * 2 * _value)), _tint, rw, true);
                break;
        }
    }
}
