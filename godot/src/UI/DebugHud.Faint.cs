using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer die Ohnmacht (<c>SurvivalService.Faint.cs</c>): ein schwarzer Schleier in der Farbe der
/// Schlaf-Abdunklung, der beim Betroffenen kurz ein- und wieder ausblendet (<c>survival.faint_fade_s</c>,
/// <c>survival.faint_dark_s</c>). Er liegt direkt ueber der Schlaf-Abdunklung, also unter allen Texten.
/// </summary>
public partial class DebugHud
{
    private ColorRect _faintVeil = null!;
    private float _faintElapsed = -1f;

    private void SetupFaint(Control root)
    {
        _faintVeil = new ColorRect { Color = _dim.Color, Visible = false, MouseFilter = Control.MouseFilterEnum.Ignore };
        _faintVeil.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_faintVeil);
        root.MoveChild(_faintVeil, _dim.GetIndex() + 1);
        if (SurvivalService.Current is { } survival) survival.Fainted += StartFaintVeil;
    }

    private void StartFaintVeil() => _faintElapsed = 0f;

    private void RefreshFaint(double delta)
    {
        if (_faintElapsed < 0f) return;
        var t = GameData.Tuning;
        var (fade, dark) = (t.F("survival.faint_fade_s"), t.F("survival.faint_dark_s"));
        _faintElapsed += (float)delta;
        var running = _faintElapsed < SurvivalService.FaintVeilLength(fade, dark);
        _faintVeil.Visible = running;
        _faintVeil.Modulate = new Color(1f, 1f, 1f, SurvivalService.FaintVeil(_faintElapsed, fade, dark));
        if (!running) _faintElapsed = -1f;
    }
}
