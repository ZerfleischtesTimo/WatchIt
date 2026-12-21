using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Vorlaeufige Anzeige im Spiel (nur Debug-Builds): Rolle, Spielerzahl, Build, Position, Ausdauer, fps.
/// Dazu ein Fadenkreuz-Punkt. Wird vom Logbuch-HUD (GDD Kap. 10) abgeloest.
/// </summary>
public partial class DebugHud : CanvasLayer
{
    private const float RefreshS = 0.25f;

    private Label _label = null!;
    private float _timer;

    public override void _Ready()
    {
        var root = new Control { MouseFilter = Control.MouseFilterEnum.Ignore };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(root);

        _label = new Label
        {
            Position = new Vector2(16, 12),
            MouseFilter = Control.MouseFilterEnum.Ignore,
            Visible = OS.IsDebugBuild(),
        };
        _label.AddThemeColorOverride("font_color", new Color(0.97f, 0.93f, 0.85f, 0.85f));
        _label.AddThemeColorOverride("font_shadow_color", new Color(0.1f, 0.06f, 0.04f, 0.6f));
        _label.AddThemeFontSizeOverride("font_size", 16);
        root.AddChild(_label);

        var dot = new ColorRect
        {
            Color = new Color(0.97f, 0.93f, 0.85f, 0.7f),
            CustomMinimumSize = new Vector2(4, 4),
            MouseFilter = Control.MouseFilterEnum.Ignore,
        };
        dot.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center, Control.LayoutPresetMode.KeepSize);
        root.AddChild(dot);
    }

    public override void _Process(double delta)
    {
        _timer -= (float)delta;
        if (_timer > 0f || !_label.Visible) return;
        _timer = RefreshS;

        var session = NetSession.Instance;
        var players = GetNode("../Players").GetChildren().OfType<PlayerController>().ToList();
        var me = players.FirstOrDefault(p => p.IsLocal);
        var role = session.IsSolo ? "Solo" : session.Role.ToString();
        var text = $"{role} · {players.Count} Spieler · Build {BuildInfo.Build} · {Engine.GetFramesPerSecond():0} fps";
        var time = TimeService.Instance;
        if (time.Running)
            text += $"\n{string.Format(Tr("HUD_DAY"), time.Day)} · {time.ClockText} · {Tr("PHASE_" + time.Phase.ToUpperInvariant())}" +
                    (Mathf.IsEqualApprox(time.TimeScale, 1f) ? "" : $" · x{time.TimeScale:0.#}");
        if (me is not null)
        {
            var p = me.GlobalPosition;
            text += $"\nPos {p.X:0.0} / {p.Y:0.0} / {p.Z:0.0} · Ausdauer {me.Stamina:0}";
        }
        else if (session.Role == NetRole.Client) text += "\n" + Tr("HUD_CONNECTING");
        _label.Text = text;
    }
}
