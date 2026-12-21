using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer den Hunger (<see cref="SurvivalService"/>): schmale Anzeige unten links ueber dem Rucksack
/// (Text und Balken, unter <c>survival.hungry_threshold</c> warm-rot) und der Hinweis ueber der Hotbar, wenn der
/// gewaehlte Gegenstand Nahrung ist («[Linksklick] Essen» bzw. «Muss gekocht werden»).
/// </summary>
public partial class DebugHud
{
    private const float HungerGapPx = 6f;
    /// <summary>Platz fuer die Hotbar unter dem Hinweis, in Zeilen ihrer Schrift (zwei Zeilen und etwas Luft).</summary>
    private const float HotbarLines = 3.2f;
    private static readonly Color HungerOk = new(0.97f, 0.93f, 0.85f, 0.95f);
    private static readonly Color HungerLow = new(0.93f, 0.42f, 0.27f, 0.95f);

    private HBoxContainer _hungerBox = null!;
    private Label _hunger = null!;
    private ProgressBar _hungerBar = null!;
    private StyleBoxFlat _hungerFill = null!;
    private Label _useHint = null!;

    private void SetupSurvival(Control root)
    {
        _hungerBox = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        _hungerBox.AddThemeConstantOverride("separation", 8);
        root.AddChild(_hungerBox);
        _hunger = Text(_hungerBox, 16);
        _hunger.HorizontalAlignment = HorizontalAlignment.Left;
        _hungerBar = new ProgressBar
        {
            MinValue = 0, ShowPercentage = false, CustomMinimumSize = new Vector2(90, 8),
            MouseFilter = Control.MouseFilterEnum.Ignore, SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        _hungerFill = new StyleBoxFlat { BgColor = HungerOk };
        _hungerBar.AddThemeStyleboxOverride("fill", _hungerFill);
        _hungerBar.AddThemeStyleboxOverride("background", new StyleBoxFlat { BgColor = new Color(0.1f, 0.07f, 0.05f, 0.6f) });
        _hungerBox.AddChild(_hungerBar);

        // Hinweis unten rechts, ueber der Hotbar des ToolService
        var t = GameData.Tuning;
        _useHint = Text(root, t.I("tools.hud_font_size"));
        _useHint.HorizontalAlignment = HorizontalAlignment.Right;
        _useHint.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.BottomRight, Control.LayoutPresetMode.Minsize, t.I("tools.hud_margin_px"));
        _useHint.GrowHorizontal = Control.GrowDirection.Begin;
        _useHint.GrowVertical = Control.GrowDirection.Begin;
        _useHint.OffsetBottom = -(t.I("tools.hud_margin_px") + t.I("tools.hud_font_size") * HotbarLines);

        if (SurvivalService.Current is { } survival) survival.Changed += ShowHunger;
        if (ToolService.Current is { } tools) tools.Changed += ShowUseHint;
        ShowHunger();
        ShowUseHint();
    }

    private void ShowHunger()
    {
        if (SurvivalService.Current is not { } survival) { _hungerBox.Visible = false; return; }
        var max = GameData.Tuning.F("survival.satiety_max");
        var low = survival.LocalStage != SurvivalService.Stage.Fed;
        _hunger.Text = string.Format(Tr("HUD_SATIETY"), Mathf.RoundToInt(survival.LocalSatiety / max * 100f));
        _hunger.AddThemeColorOverride("font_color", low ? HungerLow : HungerOk);
        _hungerFill.BgColor = low ? HungerLow : HungerOk;
        _hungerBar.MaxValue = max;
        _hungerBar.Value = survival.LocalSatiety;
    }

    private void ShowUseHint()
    {
        var id = SurvivalService.Current?.LocalFood ?? "";
        _useHint.Text = id.Length == 0 ? ""
            : SurvivalService.IsEdible(GameData.Db, id) ? string.Format(Tr("HUD_EAT_HINT"), UseName())
            : Tr("HUD_EAT_RAW");
    }

    /// <summary>Name der Taste fuer «benutzen»: Tastaturtaste oder die linke Maustaste.</summary>
    private string UseName()
    {
        var events = InputMap.ActionGetEvents(InputSetup.Use);
        return events.OfType<InputEventKey>().Any() ? KeyName(InputSetup.Use)
            : events.OfType<InputEventMouseButton>().Any(m => m.ButtonIndex == MouseButton.Left) ? Tr("HUD_MOUSE_LEFT")
            : "?";
    }

    /// <summary>Die Anzeige sitzt direkt ueber dem Rucksack, der mit seinem Inhalt nach oben waechst.</summary>
    private void RefreshSurvival()
    {
        if (!_hungerBox.Visible) return;
        _hungerBox.Position = new Vector2(_backpack.Position.X, _backpack.Position.Y - _hungerBox.Size.Y - HungerGapPx);
    }
}
