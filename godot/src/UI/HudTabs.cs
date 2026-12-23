using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Reiter «Rucksack»: links das Raster der Gegenstaende (Icon, Anzahl) mit dem Gewicht als Balken darunter, rechts die
/// Werkzeuge im Besitz als grosse Plaetze. Unten eine Detailzeile fuer den Platz unter der Maus: Name, Gewicht je Stueck,
/// bei Nahrung die Saettigung, bei Werkzeugen wofuer sie taugen. Der Rucksack ist nach Gewicht begrenzt, nicht nach
/// Plaetzen; das Raster zeigt darum mindestens <c>hud.grid_slots</c> Plaetze und waechst bei Bedarf.
/// </summary>
public sealed class HudBackpackTab : IHudTab
{
    public const string Key = "HUD_TAB_BACKPACK";
    public string TitleKey => Key;

    /// <summary>Was die Detailzeile gerade zeigt (zuletzt ueberfahrener Platz), leer = nichts. G legt es bei offenem Reiter ab.</summary>
    public static string Shown { get; private set; } = "";

    private GridContainer _grid = null!;
    private readonly List<HudSlot> _slots = new();
    private ProgressBar _weightBar = null!;
    private StyleBoxFlat _weightFill = null!;
    private Label _weight = null!;
    private GridContainer _tools = null!;
    private readonly List<HudSlot> _toolSlots = new();
    private Label _noTools = null!;
    private CenterContainer _detailIcon = null!;
    private Label _detailName = null!;
    private Label _detailInfo = null!;
    private string _detailId = "";

    public Control Build()
    {
        var root = new VBoxContainer();
        root.AddThemeConstantOverride("separation", HudTheme.Gap);

        var top = new HBoxContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        top.AddThemeConstantOverride("separation", HudTheme.MenuPad);
        root.AddChild(top);

        var left = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        left.AddThemeConstantOverride("separation", HudTheme.Gap);
        top.AddChild(left);
        var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        left.AddChild(scroll);
        _grid = new GridContainer { Columns = HudTheme.GridColumns };
        _grid.AddThemeConstantOverride("h_separation", HudTheme.SlotGap);
        _grid.AddThemeConstantOverride("v_separation", HudTheme.SlotGap);
        scroll.AddChild(_grid);

        var weightRow = HudTheme.MakeRow(left);
        HudGlyph.Make(weightRow, HudGlyph.Kind.Backpack, HudTheme.InkDim, HudTheme.GlyphPx);
        _weightBar = HudTheme.MakeBar(weightRow, HudTheme.BarSize, HudTheme.Ink, out _weightFill);
        _weightBar.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        _weight = HudTheme.MakeLabel(weightRow, HudTheme.FontSmallPx, HudTheme.InkDim);
        _weight.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;

        var right = new VBoxContainer { CustomMinimumSize = new Vector2(HudTheme.ToolsWidth, 0f) };
        right.AddThemeConstantOverride("separation", HudTheme.Gap);
        top.AddChild(right);
        var title = HudTheme.MakeLabel(right, HudTheme.FontSmallPx, HudTheme.Accent);
        title.Text = "HUD_INV_TOOLS";
        title.HorizontalAlignment = HorizontalAlignment.Left;
        _tools = new GridContainer { Columns = HudTheme.ToolColumns };
        _tools.AddThemeConstantOverride("h_separation", HudTheme.SlotGap);
        _tools.AddThemeConstantOverride("v_separation", HudTheme.SlotGap);
        right.AddChild(_tools);
        _noTools = HudTheme.MakeLabel(right, HudTheme.FontSmallPx, HudTheme.InkDim);
        _noTools.Text = "HUD_INV_NO_TOOLS";
        _noTools.HorizontalAlignment = HorizontalAlignment.Left;

        // Detailzeile: feste Hoehe, damit das Fenster beim Ueberfahren nicht springt
        root.AddChild(new ColorRect { Color = HudTheme.PanelBorder, CustomMinimumSize = new Vector2(0f, HudTheme.Border), MouseFilter = Control.MouseFilterEnum.Ignore });
        var detail = HudTheme.MakeRow(root, HudTheme.Pad);
        detail.CustomMinimumSize = new Vector2(0f, HudTheme.DetailHeight);
        _detailIcon = new CenterContainer { CustomMinimumSize = new Vector2(HudTheme.ToolIconPx, HudTheme.ToolIconPx), MouseFilter = Control.MouseFilterEnum.Ignore };
        detail.AddChild(_detailIcon);
        var lines = HudTheme.MakeColumn(detail, 0);
        lines.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        lines.Alignment = BoxContainer.AlignmentMode.Center;
        _detailName = Line(lines, HudTheme.FontPx, HudTheme.Ink);
        _detailInfo = Line(lines, HudTheme.FontSmallPx, HudTheme.InkDim);
        ShowDetail("");
        return root;
    }

    private static Label Line(Control parent, int size, Color color)
    {
        var label = HudTheme.MakeLabel(parent, size, color);
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        label.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
        return label;
    }

    public void Refresh()
    {
        if (InventoryService.Current is not { } inventory) return;
        var db = GameData.Db;
        var items = inventory.Local.Items.Where(kv => kv.Value > 0).OrderBy(kv => kv.Key, System.StringComparer.Ordinal).ToList();
        var wanted = SlotCount(items.Count, HudTheme.GridSlots, HudTheme.GridColumns);
        while (_slots.Count < wanted) _slots.Add(new HudSlot(_grid, HudTheme.GridSlotPx, hover: true, onHover: ShowDetail));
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

        var owned = ToolService.Current?.Local ?? System.Array.Empty<string>();
        while (_toolSlots.Count < owned.Count) _toolSlots.Add(new HudSlot(_tools, HudTheme.ToolSlotPx, hover: true, onHover: ShowDetail));
        for (var i = 0; i < _toolSlots.Count; i++)
        {
            _toolSlots[i].Root.Visible = i < owned.Count;
            if (i < owned.Count) _toolSlots[i].Set(owned[i], 0, HudIcons.NameOf(db, owned[i]), false);
        }
        _noTools.Visible = owned.Count == 0;
        ShowDetail(_detailId);
    }

    /// <summary>Detailzeile fuer eine Kennung fuellen; leer = Hinweis, dass man ueber einen Platz fahren kann.</summary>
    private void ShowDetail(string id)
    {
        var db = GameData.Db;
        if (id.Length > 0 && !db.ToolById.ContainsKey(id) && !Inventory.IsKnown(db, id)) id = "";
        // Abgelegt oder verbraucht: nicht mehr zeigen (sonst wuerde G ins Leere greifen).
        if (id.Length > 0 && !db.ToolById.ContainsKey(id) && (InventoryService.Current?.Local.Count(id) ?? 0) <= 0) id = "";
        _detailId = id;
        Shown = id;
        foreach (var child in _detailIcon.GetChildren())
        {
            _detailIcon.RemoveChild(child);
            child.QueueFree();
        }
        if (id.Length == 0)
        {
            _detailName.Text = "";
            _detailName.Visible = false;
            _detailInfo.Text = Hud.T("HUD_DETAIL_HINT");
            return;
        }
        var name = HudIcons.NameOf(db, id);
        _detailIcon.AddChild(HudIcons.For(id, name, HudTheme.ToolIconPx));
        _detailName.Text = name;
        _detailName.Visible = true;
        var have = InventoryService.Current?.Local.Count(id) ?? 0;
        _detailInfo.Text = string.Join(" · ", DetailParts(db, id, have, Hud.T));
    }

    /// <summary>
    /// Angaben der Detailzeile (im Selbsttest geprueft): Material und Nahrung mit Gewicht je Stueck (und zusammen, wenn man
    /// mehrere traegt), Nahrung mit Saettigung bzw. «muss gekocht werden», Werkzeuge mit ihrem Zweck.
    /// </summary>
    public static List<string> DetailParts(GameDb db, string id, int have, System.Func<string, string> tr)
    {
        var parts = new List<string>();
        if (db.ToolById.TryGetValue(id, out var tool))
        {
            if (tool.GatherMult is { Count: > 0 } gather)
                parts.Add(string.Format(tr("HUD_DETAIL_TOOL_GATHER"), string.Join(", ", gather.Keys.Select(m => Inventory.IsKnown(db, m) ? tr(Inventory.Info(db, m).NameKey) : m))));
            if (tool.Zoom is { } zoom) parts.Add(string.Format(tr("HUD_DETAIL_TOOL_ZOOM"), zoom));
            parts.Add(tr(tool.Hand && ToolService.GatherMult(db, id, "wood") > 0f ? "HUD_DETAIL_TOOL_FELL" : tool.Hand ? "HUD_DETAIL_TOOL_HAND" : "HUD_DETAIL_TOOL_WORK"));
            return parts;
        }
        if (!Inventory.IsKnown(db, id)) return parts;
        var weight = Inventory.Info(db, id).Weight;
        parts.Add(string.Format(tr("HUD_DETAIL_WEIGHT"), $"{weight:0.##}"));
        if (have > 1) parts.Add(string.Format(tr("HUD_DETAIL_TOTAL"), have, $"{weight * have:0.##}"));
        if (have > 0 && GroundItems.Droppable(db, id)) parts.Add(string.Format(tr("HUD_DETAIL_DROP"), InputSetup.KeyName(InputSetup.Drop)));
        if (db.Materials.Food.FirstOrDefault(f => f.Id == id) is { } food)
            parts.Add(food.CookTo is { Length: > 0 } ? tr("HUD_DETAIL_RAW") : string.Format(tr("HUD_DETAIL_SATIETY"), food.Satiety));
        return parts;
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
    private Label _needTitle = null!;
    private VBoxContainer _needs = null!;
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

        // Was zur naechsten Turmstufe fehlt (TowerRepair.Missing): Haken = erfuellt, Raute = offen, Zaehler rechts.
        _needTitle = Line(root, HudTheme.FontSmallPx, HudTheme.Accent);
        _needTitle.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        _needs = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        _needs.AddThemeConstantOverride("separation", HudTheme.Gap / 2);
        root.AddChild(_needs);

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
            _active.Text = Hud.T(QuestRules.LabelKey(quest)) + DebugHud.HouseLine(quest);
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

        RefreshNeeds(repair);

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

    private void RefreshNeeds(SmokeSpotters.Build.TowerRepair? repair)
    {
        foreach (var child in _needs.GetChildren())
        {
            _needs.RemoveChild(child);
            child.QueueFree();
        }
        _needTitle.Visible = repair is not null;
        if (repair is null) return;
        var next = repair.NextStage;
        if (next == 0)
        {
            _needTitle.Text = Hud.T("TOWER_NEED_TOP");
            return;
        }
        _needTitle.Text = string.Format(Hud.T("TOWER_NEED_TITLE"), next, Hud.T(SmokeSpotters.Build.TowerRules.StageKey(GameData.Db, next)));
        foreach (var need in repair.Needs(next).OrderBy(n => n.Met))
        {
            var row = HudTheme.MakeRow(_needs);
            HudGlyph.Make(row, need.Met ? HudGlyph.Kind.Check : HudGlyph.Kind.Task, need.Met ? HudTheme.Accent : HudTheme.InkDim, HudTheme.GlyphPx * 2 / 3);
            var label = Line(row, HudTheme.FontSmallPx, need.Met ? HudTheme.InkDim : HudTheme.Ink);
            label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
            label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
            label.Text = NeedText(need);
            if (need.Need <= 1) continue;
            var count = HudTheme.MakeLabel(row, HudTheme.FontSmallPx, HudTheme.InkDim);
            count.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
            count.Text = $"{System.Math.Min(need.Have, need.Need)}/{need.Need}";
        }
    }

    /// <summary>Text einer Turmbedingung: Schluessel, bei <c>Arg</c> mit Platzhalter (Arg selbst uebersetzt, wenn es ein Schluessel ist).</summary>
    public static string NeedText(SmokeSpotters.Build.TowerNeed need) =>
        need.Arg.Length == 0 ? Hud.T(need.Key) : string.Format(Hud.T(need.Key), need.ArgIsKey ? Hud.T(need.Arg) : need.Arg);
}
