using System;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.UI;

/// <summary>
/// Pausenmenue im Spiel (Esc). Die Welt laeuft weiter (Coop, Host-autoritativ): Das Menue gibt nur die Maus frei
/// und sperrt die Spielereingabe, weil die Maus dann nicht mehr gefangen ist.
/// </summary>
public partial class PauseMenu : CanvasLayer
{
    private const string ThemePath = "res://assets/env/theme_main.tres";
    private const int PauseLayer = 50;

    private Control _root = null!;
    private Button _resume = null!;

    public bool IsOpen => _root.Visible;

    public override void _Ready()
    {
        Layer = PauseLayer;
        _root = new Control { Visible = false, Theme = Res.Load<Theme>(ThemePath) };
        _root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(_root);

        var shade = new ColorRect { Color = new Color(0.08f, 0.06f, 0.06f, 0.55f) };
        shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _root.AddChild(shade);

        var list = new VBoxContainer();
        list.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterLeft, Control.LayoutPresetMode.KeepSize);
        list.OffsetLeft = 128;
        list.GrowVertical = Control.GrowDirection.Both;
        list.AddThemeConstantOverride("separation", 6);
        _root.AddChild(list);

        var title = new Label { Text = "PAUSE_TITLE" };
        title.AddThemeFontSizeOverride("font_size", 64);
        list.AddChild(title);

        _resume = AddButton(list, "PAUSE_RESUME", Close);
        // Admin-Panel (F2): nur, wenn es aktiv ist (Debug-Build oder debug.console_in_release)
        if (Debug.AdminPanel.Enabled)
            AddButton(list, "PAUSE_ADMIN", () =>
            {
                Close();
                Debug.AdminPanel.Instance?.Open();
            });
        AddButton(list, "PAUSE_TO_MENU", () => NetSession.Instance.Leave());
        AddButton(list, "MENU_QUIT", () => GetTree().Quit());
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (!e.IsActionPressed(InputSetup.Pause)) return;
        if (IsOpen) Close();
        else Open();
        GetViewport().SetInputAsHandled();
    }

    private void Open()
    {
        _root.Visible = true;
        Input.MouseMode = Input.MouseModeEnum.Visible;
        _resume.GrabFocus();
    }

    private void Close()
    {
        _root.Visible = false;
        Input.MouseMode = Input.MouseModeEnum.Captured;
    }

    private static Button AddButton(Container parent, string key, Action onPressed)
    {
        var b = new Button { Text = key, Alignment = HorizontalAlignment.Left, SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin };
        b.Pressed += onPressed;
        parent.AddChild(b);
        return b;
    }
}
