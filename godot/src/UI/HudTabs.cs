using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Reiter «Rucksack»: links das Raster der Gegenstaende (Icon, Anzahl, Name beim Ueberfahren) mit dem Gewicht als
/// Balken darunter, rechts die Werkzeuge im Besitz als Icon-Liste. Der Rucksack ist nach Gewicht begrenzt, nicht
/// nach Plaetzen; das Raster zeigt darum mindestens <c>hud.grid_slots</c> Plaetze und waechst bei Bedarf.
/// </summary>
public sealed class HudBackpackTab : IHudTab
{
    public string TitleKey => "HUD_TAB_BACKPACK";

    private GridContainer _grid = null!;
    private readonly List<HudSlot> _slots = new();
    private ProgressBar _weightBar = null!;
    private StyleBoxFlat _weightFill = null!;
    private Label _weight = null!;
    private VBoxContainer _tools = null!;

    public Control Build()
    {
        var root = new HBoxContainer();
        root.AddThemeConstantOverride("separation", HudTheme.MenuPad);

        var left = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        left.AddThemeConstantOverride("separation", HudTheme.Gap);
        root.AddChild(left);
        var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        left.AddChild(scroll);
        _grid = new GridContainer { Columns = HudTheme.GridColumns };
        _grid.AddThemeConstantOverride("h_separation", HudTheme.SlotGap);
        _grid.AddThemeConstantOverride("v_separation", HudTheme.SlotGap);
        scroll.AddChild(_grid);

        var weightRow = HudTheme.MakeRow(left);
        HudGlyph.Make(weightRow, HudGlyph.Kind.Weight, HudTheme.InkDim, HudTheme.GlyphPx);
        _weightBar = HudTheme.MakeBar(weightRow, HudTheme.BarSize, HudTheme.Ink, out _weightFill);
        _weightBar.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _weight = HudTheme.MakeLabel(weightRow, HudTheme.FontSmallPx, HudTheme.InkDim);
        _weight.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;

        var right = new VBoxContainer { CustomMinimumSize = new Vector2(HudTheme.ToolsWidth, 0f) };
        right.AddThemeConstantOverride("separation", HudTheme.Gap);
        root.AddChild(right);
        var title = HudTheme.MakeLabel(right, HudTheme.FontSmallPx, HudTheme.InkDim);
        title.Text = "HUD_INV_TOOLS";
        title.HorizontalAlignment = HorizontalAlignment.Left;
        _tools = HudTheme.MakeColumn(right, HudTheme.Gap / 2);
        return root;
    }

    public void Refresh()
    {
        if (InventoryService.Current is not { } inventory) return;
        var db = GameData.Db;
        var items = inventory.Local.Items.Where(kv => kv.Value > 0).OrderBy(kv => kv.Key, System.StringComparer.Ordinal).ToList();
        var wanted = SlotCount(items.Count, HudTheme.GridSlots, HudTheme.GridColumns);
        while (_slots.Count < wanted) _slots.Add(new HudSlot(_grid, HudTheme.GridSlotPx, hover: true));
        for (var i = 0; i < _slots.Count; i++)
        {
            _slots[i].Root.Visible = i < wanted;
            if (i < items.Count) _slots[i].Set(items[i].Key, items[i].Value, HudIcons.NameOf(db, items[i].Key), false);
            else _slots[i].Set("", 0, "", false);
        }

        var fill = DebugHud.WeightFill(inventory.LocalWeight, inventory.Capacity);
        _weightBar.Value = fill;
        _weightFill.BgColor = fill >= HudTheme.WeightWarn ? HudTheme.Warn : HudTheme.Ink;
        _weight.Text = string.Format(Hud.T("HUD_INV_WEIGHT"), $"{inventory.LocalWeight:0.#}", $"{inventory.Capacity:0.#}");

        foreach (var child in _tools.GetChildren())
        {
            _tools.RemoveChild(child);
            child.QueueFree();
        }
        var owned = ToolService.Current?.Local ?? System.Array.Empty<string>();
        foreach (var id in owned)
        {
            var name = HudIcons.NameOf(db, id);
            var row = HudTheme.MakeRow(_tools);
            row.AddChild(HudIcons.For(id, name, HudTheme.ToolIconPx));
            var label = HudTheme.MakeLabel(row, HudTheme.FontSmallPx);
            label.Text = name;
            label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        }
        if (owned.Count == 0)
        {
            var none = HudTheme.MakeLabel(_tools, HudTheme.FontSmallPx, HudTheme.InkDim);
            none.Text = "HUD_INV_NO_TOOLS";
            none.HorizontalAlignment = HorizontalAlignment.Left;
        }
    }

    /// <summary>Plaetze im Raster: mindestens <paramref name="min"/>, sonst genug fuer alle Stapel, auf volle Reihen gerundet.</summary>
    public static int SlotCount(int items, int min, int columns)
    {
        var need = System.Math.Max(items, min);
        return columns <= 0 ? need : (need + columns - 1) / columns * columns;
    }
}

/// <summary>
/// Reiter «Aufträge»: der aktuelle Auftrag mit Fortschrittsbalken, der Stand der Turm-Reparatur, Bestelltes und
/// darunter die erledigten Auftraege (neueste zuerst) mit Haken.
/// </summary>
public sealed class HudQuestsTab : IHudTab
{
    public string TitleKey => "HUD_TAB_QUESTS";

    private Label _active = null!;
    private ProgressBar _progress = null!;
    private Label _count = null!;
    private Label _tower = null!;
    private ProgressBar _towerBar = null!;
    private Label _orders = null!;
    private VBoxContainer _done = null!;

    public Control Build()
    {
        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", HudTheme.Gap);

        Heading(root, "HUD_INV_QUEST_ACTIVE");
        _active = Line(root, HudTheme.FontPx, HudTheme.Ink);
        var row = HudTheme.MakeRow(root);
        _progress = HudTheme.MakeBar(row, HudTheme.BarSize, HudTheme.Accent, out _);
        _progress.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _count = HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.InkDim);
        _count.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;

        _tower = Line(root, HudTheme.FontSmallPx, HudTheme.InkDim);
        _towerBar = HudTheme.MakeBar(root, HudTheme.BarSize, HudTheme.Ink, out _);
        _orders = Line(root, HudTheme.FontSmallPx, HudTheme.InkDim);

        Heading(root, "HUD_INV_QUEST_DONE");
        var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        root.AddChild(scroll);
        _done = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        _done.AddThemeConstantOverride("separation", HudTheme.Gap / 2);
        scroll.AddChild(_done);
        return root;
    }

    private static void Heading(Control parent, string key) => Line(parent, HudTheme.FontSmallPx, HudTheme.Accent).Text = key;

    private static Label Line(Control parent, int size, Color color)
    {
        var label = HudTheme.MakeLabel(parent, size, color);
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        return label;
    }

    public void Refresh()
    {
        var quests = QuestService.Current;
        var all = GameData.Db.QuestLine.Quests;
        var index = quests?.Index ?? 0;

        if (quests?.Active is { } quest)
        {
            _active.Text = Hud.T(QuestRules.LabelKey(quest));
            var counted = quest.Goal.Count > 1;
            _progress.GetParent<Control>().Visible = true;
            _progress.MaxValue = System.Math.Max(1, quest.Goal.Count);
            _progress.Value = quests.Progress;
            _count.Text = counted ? $"{quests.Progress}/{quest.Goal.Count}" : "";
        }
        else
        {
            _active.Text = Hud.T("HUD_INV_QUEST_ALL_DONE");
            _progress.GetParent<Control>().Visible = false;
        }

        var repair = SmokeSpotters.Build.TowerRepair.Current;
        var hasTower = repair is { Total: > 0 };
        _tower.Visible = _towerBar.Visible = hasTower;
        if (hasTower)
        {
            _tower.Text = string.Format(Hud.T("HUD_TOWER_GOAL"), repair!.DoneCount, repair.Total, repair.Stage);
            _towerBar.MaxValue = repair.Total;
            _towerBar.Value = repair.DoneCount;
        }

        var lines = new List<string>();
        if (OrderService.Current is { } orders)
        {
            if (orders.Pending.Count > 0)
                lines.Add(string.Format(Hud.T("HUD_ORDERED"), string.Join(", ", orders.Pending.Select(o => HudIcons.NameOf(GameData.Db, o.Id)))));
            if (orders.CrateFilled) lines.Add(Hud.T("HUD_DELIVERY_WAITING"));
        }
        _orders.Text = string.Join("\n", lines);
        _orders.Visible = lines.Count > 0;

        foreach (var child in _done.GetChildren())
        {
            _done.RemoveChild(child);
            child.QueueFree();
        }
        for (var i = System.Math.Min(index, all.Count) - 1; i >= 0; i--)
        {
            var row = HudTheme.MakeRow(_done);
            HudGlyph.Make(row, HudGlyph.Kind.Check, HudTheme.Accent, HudTheme.GlyphPx * 2 / 3);
            var label = Line(row, HudTheme.FontSmallPx, HudTheme.InkDim);
            label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            label.Text = Hud.T(QuestRules.LabelKey(all[i]));
        }
        if (index <= 0) Line(_done, HudTheme.FontSmallPx, HudTheme.InkDim).Text = "HUD_INV_QUEST_NONE_DONE";
    }
}
