using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD unten in der Mitte: die Hotbar des <see cref="ToolService"/> als Reihe quadratischer Plaetze
/// (Nummer in der Ecke, Icon, Anzahl; der gewaehlte mit bernsteinfarbenem Rand; leere Plaetze bleiben sichtbar),
/// rechts daneben das Rucksackgewicht als kleiner Rucksack mit Balken. Darueber, von unten nach oben: der Name des gewaehlten
/// Eintrags (blendet kurz ein und wieder aus), die Hinweise fuers Essen und fuers Fernglas, die Meldungen.
/// </summary>
public partial class DebugHud
{
    private readonly List<HudSlot> _hotSlots = new();
    private Label _slotName = null!;
    private Label _useHint = null!;
    private Label _aimHint = null!;
    private ProgressBar _weightBar = null!;
    private StyleBoxFlat _weightFill = null!;
    private HudGlyph _weightGlyph = null!;
    private string _selectedShown = "";
    private string _heldShown = "";
    private float _nameLeft;

    private void SetupHotbar(Control root)
    {
        var col = HudTheme.MakeColumn(root, HudTheme.Gap / 2);
        col.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterBottom, Control.LayoutPresetMode.Minsize, HudTheme.Margin);
        col.GrowHorizontal = Control.GrowDirection.Both;
        col.GrowVertical = Control.GrowDirection.Begin;

        _noticePill = HudTheme.MakePanel(col, HudTheme.Pill());
        _noticePill.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        _noticePill.Visible = false;
        _notice = Text(_noticePill, HudTheme.FontPx);
        _notice.AutoTranslateMode = AutoTranslateModeEnum.Disabled;

        _useHint = Text(col, HudTheme.FontSmallPx);
        _useHint.Visible = false;
        _aimHint = Text(col, HudTheme.FontSmallPx);
        _aimHint.Visible = false;
        // Bleibt auch leer stehen, damit die Zeilen darueber beim Ein- und Ausblenden nicht springen
        _slotName = HudTheme.MakeLabel(col, HudTheme.FontPx, HudTheme.Accent);
        _slotName.AutoTranslateMode = AutoTranslateModeEnum.Disabled;

        var row = HudTheme.MakeRow(col, HudTheme.SlotGap);
        row.SizeFlagsHorizontal = Control.SizeFlags.ShrinkCenter;
        for (var i = 0; i < GameData.Db.Equipment.HotbarSlots; i++)
            _hotSlots.Add(new HudSlot(row, HudTheme.SlotPx, (i + 1).ToString()));

        // Gewicht: kleiner Rucksack ueber einem kurzen Balken, rechts neben der Hotbar
        row.AddChild(new Control { CustomMinimumSize = new Vector2(HudTheme.Gap / 2f, 0f), MouseFilter = Control.MouseFilterEnum.Ignore });
        var weight = HudTheme.MakeColumn(row, HudTheme.Gap / 2);
        weight.Alignment = BoxContainer.AlignmentMode.Center;
        _weightGlyph = HudGlyph.Make(weight, HudGlyph.Kind.Backpack, HudTheme.InkDim, HudTheme.GlyphPx + HudTheme.Gap);
        _weightBar = HudTheme.MakeBar(weight, HudTheme.WeightBarSize, HudTheme.InkDim, out _weightFill);

        if (ToolService.Current is { } tools)
        {
            tools.Changed += RefreshHotbar;
            tools.Changed += ShowUseHint;
            tools.Changed += RefreshActiveTab;
        }
        ShowUseHint();
    }

    /// <summary>Anteil des Traggewichts 0..1 (im Selbsttest geprueft); ohne Kapazitaet gilt der Rucksack als voll.</summary>
    public static float WeightFill(float weight, float capacity) => capacity <= 0f ? 1f : Mathf.Clamp(weight / capacity, 0f, 1f);

    /// <summary>Deckkraft des eingeblendeten Namens: erst voll, in den letzten <paramref name="fadeS"/> Sekunden auslaufend.</summary>
    public static float NameAlpha(float leftS, float fadeS) => leftS <= 0f ? 0f : fadeS <= 0f ? 1f : Mathf.Clamp(leftS / fadeS, 0f, 1f);

    private void RefreshWeight()
    {
        var fill = WeightFill(_inventory.LocalWeight, _inventory.Capacity);
        var color = fill >= HudTheme.WeightWarn ? HudTheme.Warn : HudTheme.InkDim;
        _weightBar.Value = fill;
        _weightFill.BgColor = color;
        _weightGlyph.Tint = color;
    }

    private void RefreshHotbar()
    {
        if (ToolService.Current is not { } tools) return;
        var db = GameData.Db;
        for (var i = 0; i < _hotSlots.Count; i++)
        {
            var id = i < tools.Slots.Count ? tools.Slots[i] : "";
            if (id.Length == 0)
            {
                _hotSlots[i].Set("", 0, "", false);
                continue;
            }
            var count = db.ToolById.ContainsKey(id) ? 0 : _inventory.Local.Count(id);
            _hotSlots[i].Set(id, count, HudIcons.NameOf(db, id), id == tools.Selected);
        }
        if (tools.Selected == _selectedShown) return;
        _selectedShown = tools.Selected;
        if (_selectedShown.Length > 0) ShowSlotName(HudIcons.NameOf(db, _selectedShown));
    }

    private void ShowSlotName(string name)
    {
        _slotName.Text = name;
        _nameLeft = HudTheme.NameHoldS + HudTheme.NameFadeS;
    }

    /// <summary>Je Bild: Name ausblenden; ein Arbeitswerkzeug, das von selbst in der Hand liegt, kurz beim Namen nennen.</summary>
    private void RefreshHotbarFrame(double delta)
    {
        if (ToolService.Current is { } tools && tools.LocalEquipped is var held && held != _heldShown)
        {
            _heldShown = held;
            if (held != ToolService.Hands && held != tools.Selected && GameData.Db.ToolById.ContainsKey(held))
                ShowSlotName(HudIcons.NameOf(GameData.Db, held));
        }
        if (_nameLeft > 0f) _nameLeft -= (float)delta;
        _slotName.Modulate = new Color(1f, 1f, 1f, NameAlpha(_nameLeft, HudTheme.NameFadeS));
    }
}
