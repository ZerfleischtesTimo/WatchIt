using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;

namespace SmokeSpotters.UI;

/// <summary>
/// Reiter «Bauen» im Inventar (GDD Kap. 05): links die Gruppen (Boeden, Waende, Daecher ... wie in <c>buildparts.menu</c>) mit kleinem Icon,
/// rechts gleich hohe Kacheln mit grossem Icon, Name und den Kosten als Paare «Icon + vorhanden/noetig» (rot, wenn es fehlt).
/// Gesperrtes traegt ein Schloss und den Grund («ab Rang Ranger»,
/// «ab Turmstufe 2», «kommt spaeter»). Klick auf ein Moebel oder
/// Bauteil schliesst das Inventar und beginnt die Bauplanphase (<see cref="BuildService.BeginPlace"/>).
/// </summary>
public sealed partial class BuildTab : IHudTab
{
    public const string Title = "HUD_TAB_BUILD";
    public string TitleKey => Title;

    private VBoxContainer _categories = null!;
    private GridContainer _grid = null!;
    private Label _hint = null!, _cozy = null!;
    private string _category = "";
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
        // Gemuetlichkeit der Station: Stufe, was zur naechsten fehlt, womit es am schnellsten geht
        _cozy = HudTheme.MakeLabel(right, HudTheme.FontSmallPx, HudTheme.Ink);
        _cozy.HorizontalAlignment = HorizontalAlignment.Left;
        _cozy.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        _cozy.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _cozy.MouseFilter = Control.MouseFilterEnum.Stop;
        _hint = HudTheme.MakeLabel(right, HudTheme.FontSmallPx, HudTheme.InkDim);
        _hint.HorizontalAlignment = HorizontalAlignment.Left;
        _hint.Text = "BUILD_TAB_HINT";

        // Rang, Turmstufe und gesetzte Teile aendern sich ausserhalb der HUD-Ereignisse.
        if (BuildService.Current is { } build) build.Changed += OnBuildChanged;
        return root;
    }

    private static string CategoryName(string id) => Hud.T(id == PaintCategory ? "PAINT_CATEGORY" : BuildCatalog.CategoryKey(id));

    private static void OnBuildChanged()
    {
        if (Hud.InventoryOpen) Hud.RefreshTabs();
    }

    public void Refresh()
    {
        if (BuildService.Current is not { } build) return;
        var categories = build.Categories().Append(PaintCategory).ToList();
        if (!categories.Contains(_category) && categories.Count > 0) _category = categories[0];

        if (_buttons.Count != categories.Count)
        {
            Clear(_categories);
            _buttons.Clear();
            foreach (var id in categories)
            {
                var button = new Button
                {
                    Text = CategoryName(id), ToggleMode = true, FocusMode = Control.FocusModeEnum.None,
                    Alignment = HorizontalAlignment.Left, AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled,
                    // Kleines Icon: das erste Ding der Kategorie steht fuer sie
                    Icon = id == PaintCategory ? HudIcons.TextureOf("paint_can") : build.Rows(id).Select(r => HudIcons.TextureOf(r.Entry.Id)).FirstOrDefault(tex => tex is not null),
                    ExpandIcon = true,
                };
                button.AddThemeConstantOverride("icon_max_width", GameData.Tuning.I("build.menu.category_icon_px"));
                button.AddThemeConstantOverride("h_separation", HudTheme.Gap);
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
        foreach (var (id, button) in _buttons)
        {
            button.SetPressedNoSignal(id == _category);
            // Kategorie mit frisch Freigeschaltetem: «Moebel · Neu»
            var fresh = build.Rows(id).Any(r => r.State != BuildState.Locked && BuildCatalog.RecentUnlocks.Contains(r.Entry.Id));
            button.Text = fresh ? $"{CategoryName(id)} · {Hud.T("HUD_BUILD_NEW")}" : CategoryName(id);
        }

        Clear(_grid);
        if (_category == PaintCategory)
        {
            RefreshPaint(build);
            return;
        }
        _grid.Columns = GameData.Tuning.I("build.menu.columns");
        _hint.Text = "BUILD_TAB_HINT";
        if (CozyService.Current is { } cozy)
        {
            _cozy.Text = cozy.MenuText();
            _cozy.TooltipText = cozy.EffectText(cozy.Stage) is { Length: > 0 } effect ? effect : Hud.T("COZY_EFFECT_NONE");
        }

        // Baubares zuerst, Gesperrtes dahinter, «kommt spaeter» ganz am Ende (OrderBy ist stabil: sonst Reihenfolge der Daten).
        foreach (var row in build.Rows(_category).OrderBy(r => r.State != BuildState.Locked ? 0 : r.Entry.Later ? 2 : 1))
            _grid.AddChild(Tile(build, row));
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
            CustomMinimumSize = new Vector2(t.I("build.menu.tile_width_px"), t.I("build.menu.tile_height_px")), MouseFilter = Control.MouseFilterEnum.Stop,
            MouseDefaultCursorShape = locked ? Control.CursorShape.Arrow : Control.CursorShape.PointingHand,
        };
        tile.AddThemeStyleboxOverride("panel", HudTheme.Slot(false));
        var fresh = !locked && BuildCatalog.RecentUnlocks.Contains(entry.Id);
        tile.MouseEntered += () =>
        {
            tile.AddThemeStyleboxOverride("panel", locked ? HudTheme.Slot(false) : HudTheme.SlotHover());
            // Gesehen: «Neu» faellt beim naechsten Zeichnen weg (verzoegert, die Kachel wird dabei neu gebaut).
            if (fresh) Callable.From(() => BuildCatalog.MarkSeen(entry.Id)).CallDeferred();
        };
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
        if (fresh)
        {
            // Kleines Schild «Neu» oben links ueber dem Icon
            var badge = HudTheme.MakePanel(column, HudTheme.Flat(HudTheme.Accent, HudTheme.Corner, HudTheme.Gap / 2, 0));
            badge.SizeFlagsHorizontal = Control.SizeFlags.ShrinkBegin;
            badge.MouseFilter = Control.MouseFilterEnum.Ignore;
            var text = HudTheme.MakeLabel(badge, HudTheme.FontSmallPx, HudTheme.PanelBg);
            text.Text = "HUD_BUILD_NEW";
        }

        // Icon gross, bei Gesperrtem blass mit Schloss darueber
        var iconBox = new CenterContainer { MouseFilter = Control.MouseFilterEnum.Ignore, CustomMinimumSize = new Vector2(iconPx, iconPx) };
        column.AddChild(iconBox);
        var icon = HudIcons.For(entry.Id, name, iconPx);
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
        title.MaxLinesVisible = t.I("build.menu.name_lines");
        title.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;

        // Kosten als Paare «Icon + vorhanden/noetig», rot, wenn es fehlt.
        if (entry.Cost.Count > 0)
        {
            var flow = new HFlowContainer { MouseFilter = Control.MouseFilterEnum.Ignore, Alignment = FlowContainer.AlignmentMode.Center };
            flow.AddThemeConstantOverride("h_separation", HudTheme.Gap);
            flow.AddThemeConstantOverride("v_separation", HudTheme.Gap / 4);
            column.AddChild(flow);
            foreach (var (id, need) in entry.Cost)
            {
                var missing = !locked && row.Missing.ContainsKey(id);
                Pair(flow, db, id, CostText(build.LocalHave(id), need), missing ? HudTheme.Warn : locked ? HudTheme.InkDim : HudTheme.Ink);
            }
        }

        // Zustand unten: Grund der Sperre
        column.AddChild(new Control { SizeFlagsVertical = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
        var note = locked ? build.LockText(row.Lock) : "";
        if (note.Length > 0)
        {
            var label = HudTheme.MakeLabel(column, HudTheme.FontSmallPx, HudTheme.Accent);
            label.Text = note;
            label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
            label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        }
        tile.TooltipText = locked ? $"{name}\n{note}" : Tooltip(build, entry, name);
        return tile;
    }

    /// <summary>«7/4»: vorhanden/noetig (im Selbsttest geprueft).</summary>
    public static string CostText(int have, int need) => $"{have}/{need}";

    /// <summary>Tooltip einer freien Kachel: Name, darunter die Kosten in Worten (die Kachel selbst zeigt nur Icons).</summary>
    private static string Tooltip(BuildService build, BuildEntry entry, string name)
    {
        var text = name;
        if (entry.Cost.Count > 0) text += "\n" + build.MaterialList(entry.Cost);
        if (CozyService.Current?.TileText(entry.Id) is { Length: > 0 } cozy) text += "\n" + cozy;
        return text;
    }

    /// <summary>Kleines Icon mit Zahl dahinter (Kosten).</summary>
    private static void Pair(Control parent, GameDb db, string id, string text, Color color)
    {
        var px = GameData.Tuning.I("build.menu.cost_icon_px");
        var pair = HudTheme.MakeRow(parent, HudTheme.Gap / 4);
        var name = HudIcons.NameOf(db, id);
        var icon = HudIcons.For(id, name, px);
        icon.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        pair.AddChild(icon);
        var label = HudTheme.MakeLabel(pair, HudTheme.FontSmallPx, color);
        label.Text = text;
        label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
    }

    /// <summary>Klick: Moebel oder Bauteil in die Bauplanphase nehmen. Was nicht geht, sagt vorher warum.</summary>
    private static void Click(BuildService build, BuildService.Row row)
    {
        if (row.State == BuildState.Locked)
        {
            InventoryService.Current?.ShowLocal(build.LockText(row.Lock));
            return;
        }
        // Bauplanphase: auch ohne Material (Vorschau rot, die Meldung nennt, was fehlt), damit man planen kann.
        if (build.BeginPlace(row.Entry.Id)) Hud.CloseInventory();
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
