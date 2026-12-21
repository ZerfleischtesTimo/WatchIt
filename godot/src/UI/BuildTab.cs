using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Reiter «Bauen» im Inventar (GDD Kap. 05): links die Kategorien (Herstellen, Moebel, Boeden, Waende ...), rechts die Kacheln
/// mit Icon, Name und Kosten. Fehlendes Material ist rot, Gesperrtes traegt ein Schloss und den Grund («ab Rang Ranger»,
/// «ab Turmstufe 2», «kommt spaeter»). Klick auf ein Rezept stellt sofort her (kein Ladebalken); Klick auf ein Moebel oder
/// Bauteil schliesst das Inventar und beginnt die Bauplanphase (<see cref="BuildService.BeginPlace"/>).
/// </summary>
public sealed class BuildTab : IHudTab
{
    public const string Title = "HUD_TAB_BUILD";
    public string TitleKey => Title;

    private VBoxContainer _categories = null!;
    private GridContainer _grid = null!;
    private Label _hint = null!;
    private string _category = BuildCatalog.CatMake;
    private readonly Dictionary<string, Button> _buttons = new();

    public Control Build()
    {
        var t = GameData.Tuning;
        var root = new HBoxContainer();
        root.AddThemeConstantOverride("separation", HudTheme.MenuPad);

        _categories = new VBoxContainer { CustomMinimumSize = new Vector2(t.I("build.menu.category_width_px"), 0f) };
        _categories.AddThemeConstantOverride("separation", HudTheme.Gap / 2);
        root.AddChild(_categories);

        var right = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        right.AddThemeConstantOverride("separation", HudTheme.Gap);
        root.AddChild(right);
        var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        right.AddChild(scroll);
        _grid = new GridContainer { Columns = t.I("build.menu.columns"), SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        _grid.AddThemeConstantOverride("h_separation", HudTheme.Gap);
        _grid.AddThemeConstantOverride("v_separation", HudTheme.Gap);
        scroll.AddChild(_grid);
        _hint = HudTheme.MakeLabel(right, HudTheme.FontSmallPx, HudTheme.InkDim);
        _hint.HorizontalAlignment = HorizontalAlignment.Left;
        _hint.Text = "BUILD_TAB_HINT";

        // Rang, Turmstufe und gesetzte Teile aendern sich ausserhalb der HUD-Ereignisse.
        if (BuildService.Current is { } build) build.Changed += OnBuildChanged;
        return root;
    }

    private static void OnBuildChanged()
    {
        if (Hud.InventoryOpen) Hud.RefreshTabs();
    }

    public void Refresh()
    {
        if (BuildService.Current is not { } build) return;
        var categories = build.Categories();
        if (!categories.Contains(_category) && categories.Count > 0) _category = categories[0];

        if (_buttons.Count != categories.Count)
        {
            Clear(_categories);
            _buttons.Clear();
            foreach (var id in categories)
            {
                var button = new Button
                {
                    Text = Hud.T(BuildCatalog.CategoryKey(id)), ToggleMode = true, FocusMode = Control.FocusModeEnum.None,
                    Alignment = HorizontalAlignment.Left, AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled,
                };
                var captured = id;
                button.Pressed += () =>
                {
                    _category = captured;
                    Refresh();
                };
                _categories.AddChild(button);
                _buttons[id] = button;
            }
        }
        foreach (var (id, button) in _buttons) button.SetPressedNoSignal(id == _category);

        Clear(_grid);
        foreach (var row in build.Rows(_category)) _grid.AddChild(Tile(build, row));
    }

    private static void Clear(Node parent)
    {
        foreach (var child in parent.GetChildren())
        {
            parent.RemoveChild(child);
            child.QueueFree();
        }
    }

    // ------------------------------------------------------------------ Kachel

    private Control Tile(BuildService build, BuildService.Row row)
    {
        var t = GameData.Tuning;
        var db = GameData.Db;
        var entry = row.Entry;
        var locked = row.State == BuildState.Locked;
        var name = Hud.T(entry.NameKey);
        var iconPx = t.I("build.menu.icon_px");

        var tile = new PanelContainer
        {
            CustomMinimumSize = new Vector2(t.I("build.menu.tile_width_px"), 0f), MouseFilter = Control.MouseFilterEnum.Stop,
            MouseDefaultCursorShape = locked ? Control.CursorShape.Arrow : Control.CursorShape.PointingHand,
        };
        tile.AddThemeStyleboxOverride("panel", HudTheme.Slot(false));
        tile.MouseEntered += () => tile.AddThemeStyleboxOverride("panel", HudTheme.Slot(!locked));
        tile.MouseExited += () => tile.AddThemeStyleboxOverride("panel", HudTheme.Slot(false));
        tile.GuiInput += e =>
        {
            if (e is InputEventMouseButton { Pressed: true, ButtonIndex: MouseButton.Left }) Click(build, row);
        };

        var margin = new MarginContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        foreach (var side in new[] { "margin_left", "margin_right", "margin_top", "margin_bottom" })
            margin.AddThemeConstantOverride(side, HudTheme.Gap);
        tile.AddChild(margin);
        var column = HudTheme.MakeColumn(margin, HudTheme.Gap / 2);

        // Icon, bei Gesperrtem blass mit Schloss darueber
        var iconBox = new CenterContainer { MouseFilter = Control.MouseFilterEnum.Ignore, CustomMinimumSize = new Vector2(iconPx, iconPx) };
        column.AddChild(iconBox);
        var icon = HudIcons.For(entry.Tool ?? entry.Outputs.Keys.FirstOrDefault() ?? entry.Id, name, iconPx);
        iconBox.AddChild(icon);
        if (locked)
        {
            icon.Modulate = new Color(1f, 1f, 1f, t.F("build.menu.locked_alpha"));
            iconBox.AddChild(LockGlyph(t.I("build.menu.lock_px"), HudTheme.Ink));
        }

        var title = HudTheme.MakeLabel(column, HudTheme.FontSmallPx, locked ? HudTheme.InkDim : HudTheme.Ink);
        title.Text = name;
        title.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        title.AutowrapMode = TextServer.AutowrapMode.WordSmart;

        // Kosten: je Material eine Zeile «2 Bretter», rot, wenn es fehlt. Kostenloses zeigt nichts.
        foreach (var (id, need) in entry.Cost)
        {
            var missing = !locked && row.Missing.ContainsKey(id);
            var line = HudTheme.MakeLabel(column, HudTheme.FontSmallPx, missing ? HudTheme.Warn : HudTheme.InkDim);
            line.Text = string.Format(Hud.T("BUILD_TILE_COST"), need, Hud.T(Inventory.Info(db, id).NameKey), build.LocalHave(id));
            line.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        }
        if (entry.Outputs.Count > 0)
        {
            var result = HudTheme.MakeLabel(column, HudTheme.FontSmallPx, HudTheme.Ink);
            result.Text = string.Format(Hud.T("BUILD_TILE_RESULT"), build.MaterialList(entry.Outputs));
            result.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        }

        // Zustand: Grund der Sperre bzw. «schon vorhanden»
        var note = locked ? build.LockText(row.Lock) : row.Owned ? Hud.T(CraftService.BlockKey(CraftService.Block.Owned)) : "";
        if (note.Length > 0)
        {
            var label = HudTheme.MakeLabel(column, HudTheme.FontSmallPx, locked ? HudTheme.Accent : HudTheme.InkDim);
            label.Text = note;
            label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
            label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        }
        if (locked || row.Owned) tile.Modulate = new Color(1f, 1f, 1f, Mathf.Lerp(t.F("build.menu.locked_alpha"), 1f, 0.5f));
        tile.TooltipText = locked ? note : name;
        return tile;
    }

    /// <summary>Klick: Rezept sofort herstellen; Moebel oder Bauteil in die Bauplanphase nehmen. Was nicht geht, sagt vorher warum.</summary>
    private static void Click(BuildService build, BuildService.Row row)
    {
        var inventory = InventoryService.Current;
        var entry = row.Entry;
        if (row.State == BuildState.Locked)
        {
            inventory?.ShowLocal(build.LockText(row.Lock));
            return;
        }
        if (entry.Kind == BuildKind.Recipe)
        {
            if (BuildService.FindRecipe(GameData.Db, entry.Id) is not { } recipe) return;
            var block = build.LocalMakeBlock(recipe);
            if (block == CraftService.Block.Missing) inventory?.ShowLocal(string.Format(Hud.T("HUD_BUILD_MISSING"), build.MaterialList(row.Missing)));
            else if (block != CraftService.Block.None) inventory?.ShowLocal(Hud.T(CraftService.BlockKey(block)));
            else build.RequestMake(entry.Id);
            return;
        }
        // Bauplanphase: auch ohne Material (Vorschau rot, die Meldung nennt, was fehlt), damit man planen kann.
        if (build.BeginPlace(entry.Id)) Hud.CloseInventory();
    }

    /// <summary>Schloss als Zeichnung aus zwei Flaechen: Buegel (Rahmen, oben rund) und Kasten.</summary>
    public static Control LockGlyph(int px, Color color)
    {
        var root = new Control { CustomMinimumSize = new Vector2(px, px), MouseFilter = Control.MouseFilterEnum.Ignore };
        var stroke = Mathf.Max(2, px / 8);
        var shackle = new Panel { MouseFilter = Control.MouseFilterEnum.Ignore, Position = new Vector2(px * 0.25f, 0f), Size = new Vector2(px * 0.5f, px * 0.6f) };
        var ring = new StyleBoxFlat { BgColor = new Color(0f, 0f, 0f, 0f), BorderColor = color };
        ring.SetBorderWidthAll(stroke);
        ring.BorderWidthBottom = 0;
        ring.CornerRadiusTopLeft = ring.CornerRadiusTopRight = px / 4;
        shackle.AddThemeStyleboxOverride("panel", ring);
        root.AddChild(shackle);
        var body = new Panel { MouseFilter = Control.MouseFilterEnum.Ignore, Position = new Vector2(px * 0.1f, px * 0.45f), Size = new Vector2(px * 0.8f, px * 0.55f) };
        body.AddThemeStyleboxOverride("panel", HudTheme.Flat(color, Mathf.Max(1, px / 10)));
        root.AddChild(body);
        var hole = new Panel { MouseFilter = Control.MouseFilterEnum.Ignore, Position = new Vector2(px * 0.44f, px * 0.6f), Size = new Vector2(px * 0.12f, px * 0.24f) };
        hole.AddThemeStyleboxOverride("panel", HudTheme.Flat(HudTheme.PanelBg, Mathf.Max(1, px / 16)));
        root.AddChild(hole);
        return root;
    }
}
