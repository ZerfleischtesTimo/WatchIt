using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD fuer den Hunger (<see cref="SurvivalService"/>): Saettigung unten links als Balken mit Zeichen
/// (unter <c>survival.hungry_threshold</c> warm-rot), darueber nur in der Naehe des Lagers dessen Inhalt, und der
/// Hinweis ueber der Hotbar, wenn der gewaehlte Gegenstand Nahrung ist («[Linksklick] Essen» bzw. «Muss gekocht werden»).
/// </summary>
public partial class DebugHud
{
    private HBoxContainer _hungerBox = null!;
    private HudGlyph _hungerGlyph = null!;
    private ProgressBar _hungerBar = null!;
    private StyleBoxFlat _hungerFill = null!;
    private PanelContainer _storagePill = null!;
    private Label _storage = null!;

    private void SetupSurvival(Control root)
    {
        var col = HudTheme.MakeColumn(root);
        col.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.BottomLeft, Control.LayoutPresetMode.Minsize, HudTheme.Margin);
        col.GrowVertical = Control.GrowDirection.Begin;

        _storagePill = HudTheme.MakePanel(col);
        _storagePill.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
        _storagePill.Visible = false;
        _storage = WrappedLine(_storagePill, HudTheme.FontSmallPx, HudTheme.Ink);

        var panel = HudTheme.MakePanel(col);
        panel.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
        _hungerBox = HudTheme.MakeRow(panel);
        _hungerGlyph = HudGlyph.Make(_hungerBox, HudGlyph.Kind.Food, HudTheme.Ink, HudTheme.GlyphPx);
        _hungerBar = HudTheme.MakeBar(_hungerBox, HudTheme.BarSize, HudTheme.Ink, out _hungerFill);

        if (SurvivalService.Current is { } survival) survival.Changed += ShowHunger;
        else panel.Visible = false;
        ShowHunger();
    }

    private void ShowHunger()
    {
        if (SurvivalService.Current is not { } survival) return;
        var max = GameData.Tuning.F("survival.satiety_max");
        var color = survival.LocalStage != SurvivalService.Stage.Fed ? HudTheme.Warn : HudTheme.Ink;
        _hungerGlyph.Tint = color;
        _hungerFill.BgColor = color;
        _hungerBar.MaxValue = max;
        _hungerBar.Value = survival.LocalSatiety;
    }

    /// <summary>Lagerzeile, nur in der Naehe des Lagers: «Lager 2/8: 6 Holz · 3 Bretter».</summary>
    private void RefreshStorageLine()
    {
        if (!_storageNear || Stockpile.Current is not { } storage)
        {
            _storagePill.Visible = false;
            return;
        }
        var items = storage.Stock.OrderBy(kv => kv.Key).Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}").ToList();
        _storage.Text = string.Format(Tr("HUD_STORAGE"), storage.UsedSlots, storage.Slots, items.Count == 0 ? Tr("HUD_STORAGE_EMPTY") : string.Join(" · ", items));
        _storagePill.Visible = true;
    }

    private void ShowUseHint()
    {
        var id = SurvivalService.Current?.LocalFood ?? "";
        SetLine(_useHint, id.Length == 0 ? ""
            : SurvivalService.IsEdible(GameData.Db, id) ? string.Format(Tr("HUD_EAT_HINT"), UseName())
            : Tr("HUD_EAT_RAW"));
    }

    /// <summary>Name der Taste fuer «benutzen»: Tastaturtaste oder die linke Maustaste.</summary>
    private string UseName()
    {
        var events = InputMap.ActionGetEvents(InputSetup.Use);
        return events.OfType<InputEventKey>().Any() ? KeyName(InputSetup.Use)
            : events.OfType<InputEventMouseButton>().Any(m => m.ButtonIndex == MouseButton.Left) ? Tr("HUD_MOUSE_LEFT")
            : "?";
    }
}
