using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Player;

/// <summary>Ausholen und Zuschlagen (<c>tools.swing</c>): Werkzeug vor der eigenen Kamera, Arm der Figur bei den anderen. Nur Darstellung.</summary>
public partial class PlayerController
{
    /// <summary>Zaehlt die Schlaege dieses Spielers; aendert er sich, holt die Figur auf den anderen Rechnern aus.</summary>
    [Export] public int NetSwing { get; set; }

    private int _shownSwing;
    private float _swingLeft;

    /// <summary>Lokaler Spieler schlaegt zu.</summary>
    public void Swing()
    {
        NetSwing++;
    }

    /// <summary>Haltung ueber den Verlauf 0..1: 0 = Ruhe, 1 = ganz ausgeholt, negativ = durchgeschlagen.</summary>
    public static float SwingPose(float u) => u switch
    {
        <= 0f or >= 1f => 0f,
        < 0.3f => Mathf.SmoothStep(0f, 1f, u / 0.3f),
        < 0.5f => Mathf.Lerp(1f, -1f, Mathf.Pow((u - 0.3f) / 0.2f, 1.6f)),
        _ => Mathf.Lerp(-1f, 0f, Mathf.SmoothStep(0f, 1f, (u - 0.5f) / 0.5f)),
    };

    private void UpdateSwing(float dt)
    {
        var t = GameData.Tuning;
        var length = t.F("tools.swing.time_s");
        if (NetSwing != _shownSwing)
        {
            _shownSwing = NetSwing;
            _swingLeft = length;
        }
        if (_swingLeft <= 0f) return;
        _swingLeft = Mathf.Max(_swingLeft - dt, 0f);
        var pose = SwingPose(1f - _swingLeft / length);
        _avatar.SwingPose = pose;
        if (_toolView is null || !IsLocal) return;
        var (rest, at) = (t.FArr("tools.view_rotation_deg"), t.FArr("tools.view_offset_m"));
        var (turn, move) = (t.FArr(pose >= 0f ? "tools.swing.back_deg" : "tools.swing.strike_deg"), t.FArr(pose >= 0f ? "tools.swing.back_m" : "tools.swing.strike_m"));
        var k = Mathf.Abs(pose);
        // Drehung um die Kameraachsen, zusaetzlich zur Ruhelage
        _toolView.Basis = (Basis.FromEuler(new Vector3(Mathf.DegToRad(turn[0]), Mathf.DegToRad(turn[1]), Mathf.DegToRad(turn[2])) * k)
                           * Basis.FromEuler(new Vector3(Mathf.DegToRad(rest[0]), Mathf.DegToRad(rest[1]), Mathf.DegToRad(rest[2])))).Scaled(_toolView.Scale);
        _toolView.Position = new Vector3(at[0] + move[0] * k, at[1] + move[1] * k, at[2] + move[2] * k);
    }
}
