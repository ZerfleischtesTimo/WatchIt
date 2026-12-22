using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD: kleine Tafel oben links mit Tag, Uhrzeit, Wetter und der Gefahrenstufe des Tages. Die Stufe steht nicht
/// als Wort da, sondern als Flamme mit Strichen (so viele gefuellt wie die Stufe, Farbe <c>hud.danger_colors</c>).
/// Darunter die kleine Debug-Zeile, wenn sie eingeschaltet ist (<c>--debug-hud</c>, <c>hud.debug_line</c>, Admin-Panel).
/// </summary>
public partial class DebugHud
{
    private PanelContainer _clockPanel = null!;
    private Label _day = null!;
    private Label _time = null!;
    private Label _weather = null!;
    private HudGlyph _flame = null!;
    private ColorRect[] _pips = System.Array.Empty<ColorRect>();
    private Label _debug = null!;

    private void SetupClock(Control root)
    {
        var col = HudTheme.MakeColumn(root, HudTheme.Gap / 2);
        col.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.TopLeft, Control.LayoutPresetMode.Minsize, HudTheme.Margin);

        _clockPanel = HudTheme.MakePanel(col);
        _clockPanel.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
        _clockPanel.Visible = false;
        var row = HudTheme.MakeRow(_clockPanel);
        HudGlyph.Make(row, HudGlyph.Kind.Clock, HudTheme.InkDim, HudTheme.GlyphPx);
        _day = Text(row, HudTheme.FontPx);
        _time = HudTheme.MakeLabel(row, HudTheme.FontPx, HudTheme.Accent);
        _time.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _weather = HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.InkDim);

        row.AddChild(new Control { CustomMinimumSize = new Vector2(HudTheme.Gap / 2f, 0f), MouseFilter = Control.MouseFilterEnum.Ignore });
        _flame = HudGlyph.Make(row, HudGlyph.Kind.Flame, HudTheme.InkDim, HudTheme.GlyphPx);
        var pips = HudTheme.MakeRow(row, HudTheme.PipGap);
        pips.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        _pips = new ColorRect[FireRules.DangerMax(GameData.Tuning)];
        for (var i = 0; i < _pips.Length; i++)
        {
            _pips[i] = new ColorRect { CustomMinimumSize = HudTheme.PipSize, MouseFilter = Control.MouseFilterEnum.Ignore };
            pips.AddChild(_pips[i]);
        }

        _debug = HudTheme.MakeLabel(col, HudTheme.DebugFontPx, HudTheme.InkDim);
        _debug.HorizontalAlignment = HorizontalAlignment.Left;
        _debug.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        // Normal aus (auch im Debug-Build, damit Bilder sauber sind): --debug-hud, hud.debug_line oder der Schalter im Admin-Panel.
        _debug.Visible = CmdArgs.Has("debug-hud") || GameData.Tuning.B("hud.debug_line");

        _fires.DangerChanged += RefreshDanger;
        RefreshDanger();
    }

    /// <summary>Flamme und Striche in der Farbe der Stufe; ohne bekannte Stufe (Client vor dem ersten Stand) alles gedimmt.</summary>
    private void RefreshDanger()
    {
        var level = _fires.Danger;
        var color = level > 0 ? HudTheme.Danger(level) : HudTheme.InkDim;
        _flame.Tint = color;
        var off = new Color(HudTheme.InkDim, 0.25f);
        for (var i = 0; i < _pips.Length; i++) _pips[i].Color = i < level ? color : off;
    }

    private void RefreshClock()
    {
        var time = TimeService.Instance;
        _clockPanel.Visible = time.Running;
        if (!time.Running) return;
        _day.Text = string.Format(Tr("HUD_DAY"), time.Day);
        _time.Text = time.ClockText;
        _weather.Text = Tr(World.WorldWeather.Key(World.WorldWeather.On(time.Day)));
    }
}
