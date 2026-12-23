using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Gemeinsamer Stil des Spiel-HUD («Forst-Logbuch»): dunkle, warme Tafeln mit feinem hellem Rand, Schrift creme,
/// Akzent bernstein. Alle Farben und Masse stehen in <c>tuning.json</c> → <c>hud</c> (Pixel bezogen auf 1920x1080,
/// das Bild skaliert mit <c>canvas_items</c>). <see cref="Load"/> liest sie einmal je Spielszene.
/// </summary>
public static class HudTheme
{
    /// <summary>Schrift kommt aus dem Thema des Hauptmenues (Fraunces, OFL).</summary>
    private const string MenuThemePath = "res://assets/env/theme_main.tres";

    /// <summary>Alle Pfade, die dieser Stil liest (Selbsttest).</summary>
    public static readonly string[] ColorPaths =
        { "hud.panel_bg", "hud.panel_border", "hud.slot_bg", "hud.text", "hud.text_dim", "hud.accent", "hud.warn", "hud.shade", "hud.shadow" };
    public static readonly string[] IntPaths =
    {
        "hud.corner_px", "hud.border_px", "hud.pad_px", "hud.menu_pad_px", "hud.margin_px", "hud.gap_px", "hud.font_px", "hud.font_small_px",
        "hud.font_title_px", "hud.debug_font_px", "hud.slot_px", "hud.slot_gap_px", "hud.icon_pad_px", "hud.glyph_px", "hud.select_border_px",
        "hud.grid_columns", "hud.grid_slots", "hud.grid_slot_px", "hud.tool_icon_px", "hud.quest_width_px", "hud.tools_width_px", "hud.prompt_top_px",
        "hud.pip_gap_px", "hud.crosshair_px", "hud.count_font_px", "hud.count_outline_px", "hud.tool_slot_px", "hud.tool_columns",
        "hud.detail_height_px", "hud.ring_px", "hud.ring_width_px", "hud.hit_dot_px",
    };
    public static readonly string[] SizePaths = { "hud.bar_px", "hud.hold_bar_px", "hud.weight_bar_px", "hud.window_px", "hud.pip_px" };
    public static readonly string[] FloatPaths = { "hud.name_hold_s", "hud.name_fade_s", "hud.weight_warn", "hud.icon_saturation", "hud.icon_value", "hud.icon_font_scale" };

    public static Color PanelBg, PanelBorder, SlotBg, Ink, InkDim, Accent, Warn, Shade, Shadow;
    public static Color[] DangerColors = System.Array.Empty<Color>();
    public static int Corner, Border, Pad, MenuPad, Margin, Gap, FontPx, FontSmallPx, FontTitlePx, DebugFontPx, SlotPx, SlotGap, IconPad, GlyphPx,
        SelectBorder, GridColumns, GridSlots, GridSlotPx, ToolIconPx, QuestWidth, ToolsWidth, PromptTop, PipGap, CrosshairPx,
        CountFontPx, CountOutline, ToolSlotPx, ToolColumns, DetailHeight, RingPx, RingWidth, HitDotPx;
    public static Vector2 BarSize, HoldBarSize, WeightBarSize, WindowSize, PipSize;
    public static float NameHoldS, NameFadeS, WeightWarn, IconSaturation, IconValue, IconFontScale;

    private static StyleBoxFlat? _slot, _slotSelected, _slotHover;

    public static void Load(Tuning t)
    {
        PanelBg = ColorOf(t, "hud.panel_bg");
        PanelBorder = ColorOf(t, "hud.panel_border");
        SlotBg = ColorOf(t, "hud.slot_bg");
        Ink = ColorOf(t, "hud.text");
        InkDim = ColorOf(t, "hud.text_dim");
        Accent = ColorOf(t, "hud.accent");
        Warn = ColorOf(t, "hud.warn");
        Shade = ColorOf(t, "hud.shade");
        Shadow = ColorOf(t, "hud.shadow");
        DangerColors = new Color[t.Count("hud.danger_colors")];
        for (var i = 0; i < DangerColors.Length; i++) DangerColors[i] = ColorOf(t, $"hud.danger_colors.{i}");

        Corner = t.I("hud.corner_px");
        Border = t.I("hud.border_px");
        Pad = t.I("hud.pad_px");
        MenuPad = t.I("hud.menu_pad_px");
        Margin = t.I("hud.margin_px");
        Gap = t.I("hud.gap_px");
        FontPx = t.I("hud.font_px");
        FontSmallPx = t.I("hud.font_small_px");
        FontTitlePx = t.I("hud.font_title_px");
        DebugFontPx = t.I("hud.debug_font_px");
        SlotPx = t.I("hud.slot_px");
        SlotGap = t.I("hud.slot_gap_px");
        IconPad = t.I("hud.icon_pad_px");
        GlyphPx = t.I("hud.glyph_px");
        SelectBorder = t.I("hud.select_border_px");
        GridColumns = t.I("hud.grid_columns");
        GridSlots = t.I("hud.grid_slots");
        GridSlotPx = t.I("hud.grid_slot_px");
        ToolIconPx = t.I("hud.tool_icon_px");
        QuestWidth = t.I("hud.quest_width_px");
        ToolsWidth = t.I("hud.tools_width_px");
        PromptTop = t.I("hud.prompt_top_px");
        PipGap = t.I("hud.pip_gap_px");
        CrosshairPx = t.I("hud.crosshair_px");
        CountFontPx = t.I("hud.count_font_px");
        CountOutline = t.I("hud.count_outline_px");
        ToolSlotPx = t.I("hud.tool_slot_px");
        ToolColumns = t.I("hud.tool_columns");
        DetailHeight = t.I("hud.detail_height_px");
        RingPx = t.I("hud.ring_px");
        RingWidth = t.I("hud.ring_width_px");
        HitDotPx = t.I("hud.hit_dot_px");

        BarSize = SizeOf(t, "hud.bar_px");
        HoldBarSize = SizeOf(t, "hud.hold_bar_px");
        WeightBarSize = SizeOf(t, "hud.weight_bar_px");
        WindowSize = SizeOf(t, "hud.window_px");
        PipSize = SizeOf(t, "hud.pip_px");

        NameHoldS = t.F("hud.name_hold_s");
        NameFadeS = t.F("hud.name_fade_s");
        WeightWarn = t.F("hud.weight_warn");
        IconSaturation = t.F("hud.icon_saturation");
        IconValue = t.F("hud.icon_value");
        IconFontScale = t.F("hud.icon_font_scale");
        _slot = _slotSelected = _slotHover = null;
    }

    /// <summary>Farbe aus drei oder vier Werten (ohne vierten Wert deckend).</summary>
    public static Color ColorOf(Tuning t, string path)
    {
        var v = t.FArr(path);
        return new Color(v[0], v[1], v[2], v.Length > 3 ? v[3] : 1f);
    }

    private static Vector2 SizeOf(Tuning t, string path)
    {
        var v = t.FArr(path);
        return new Vector2(v[0], v[1]);
    }

    /// <summary>Farbe einer Gefahrenstufe (1..); ausserhalb der Liste die naechstliegende.</summary>
    public static Color Danger(int level) =>
        DangerColors.Length == 0 ? Ink : DangerColors[Mathf.Clamp(level - 1, 0, DangerColors.Length - 1)];

    // ------------------------------------------------------------------ Flaechen

    /// <summary>Tafel: dunkles warmes Braun, leicht durchsichtig, feiner heller Rand.</summary>
    public static StyleBoxFlat Panel(int? pad = null)
    {
        var p = pad ?? Pad;
        var box = Flat(PanelBg, Corner, p, Mathf.Max(2, p * 2 / 3));
        box.BorderColor = PanelBorder;
        box.SetBorderWidthAll(Border);
        return box;
    }

    /// <summary>Pille: wie die Tafel, aber ganz rund (Interaktions-Hinweis, Meldungen).</summary>
    public static StyleBoxFlat Pill()
    {
        var box = Panel();
        box.SetCornerRadiusAll(FontPx);
        box.ContentMarginLeft = box.ContentMarginRight = Pad + Gap / 2;
        return box;
    }

    /// <summary>Platz in Hotbar und Rucksack; der gewaehlte hat einen bernsteinfarbenen Rand.</summary>
    public static StyleBoxFlat Slot(bool selected)
    {
        if (_slot is null)
        {
            _slot = Flat(SlotBg, Corner, 0, 0);
            _slot.BorderColor = PanelBorder;
            _slot.SetBorderWidthAll(Border);
            // Gewaehlt: Rand und ein Hauch Bernstein im Grund, damit der Platz auch auf hellem Gras auffaellt
            _slotSelected = Flat(new Color(PanelBg.Lerp(Accent, 0.22f), PanelBg.A), Corner, 0, 0);
            _slotSelected.BorderColor = Accent;
            _slotSelected.SetBorderWidthAll(SelectBorder);
        }
        return selected ? _slotSelected! : _slot;
    }

    /// <summary>Platz unter der Maus (Rucksack, Baumenue): heller Rand, ohne die Auswahlfarbe.</summary>
    public static StyleBoxFlat SlotHover()
    {
        if (_slotHover is null)
        {
            _slotHover = Flat(PanelBg.Lightened(0.08f), Corner, 0, 0);
            _slotHover.BorderColor = new Color(Ink, 0.7f);
            _slotHover.SetBorderWidthAll(Border + 1);
        }
        return _slotHover;
    }

    /// <summary>Tastenkappe («E», «R», «Linksklick») fuer Hinweise: helles Feld mit Rand, Schrift bernstein.</summary>
    public static Label MakeKeyCap(Control parent, string text)
    {
        var cap = Flat(new Color(Ink, 0.12f), Corner, Gap, 0);
        cap.BorderColor = PanelBorder;
        cap.SetBorderWidthAll(Border);
        cap.BorderWidthBottom = Border + 2;
        var panel = MakePanel(parent, cap);
        panel.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        var label = MakeLabel(panel, FontSmallPx, Accent);
        label.Text = text;
        label.AutoTranslateMode = Node.AutoTranslateModeEnum.Disabled;
        return label;
    }

    /// <summary>Knopf als Flaeche (Admin-Panel, Pausenmenue im HUD-Stil) statt als Reiter mit Strich.</summary>
    public static void StyleAsButton(Button button)
    {
        StyleBoxFlat Box(Color bg, Color border)
        {
            var box = Flat(bg, Corner, Pad, Gap / 2);
            box.BorderColor = border;
            box.SetBorderWidthAll(Border);
            return box;
        }
        button.AddThemeStyleboxOverride("normal", Box(SlotBg, PanelBorder));
        button.AddThemeStyleboxOverride("hover", Box(PanelBg.Lightened(0.12f), new Color(Ink, 0.7f)));
        button.AddThemeStyleboxOverride("pressed", Box(PanelBg.Lightened(0.18f), Accent));
        button.AddThemeStyleboxOverride("hover_pressed", Box(PanelBg.Lightened(0.18f), Accent));
        button.AddThemeStyleboxOverride("disabled", Box(new Color(SlotBg, SlotBg.A * 0.5f), new Color(PanelBorder, PanelBorder.A * 0.5f)));
        button.AddThemeColorOverride("font_color", Ink);
        button.AddThemeFontSizeOverride("font_size", FontSmallPx);
        button.FocusMode = Control.FocusModeEnum.None;
    }

    public static StyleBoxFlat Flat(Color color, int radius, int padX = 0, int padY = 0)
    {
        var box = new StyleBoxFlat
        {
            BgColor = color, ContentMarginLeft = padX, ContentMarginRight = padX, ContentMarginTop = padY, ContentMarginBottom = padY,
        };
        box.SetCornerRadiusAll(radius);
        return box;
    }

    /// <summary>Reiter im Inventar-Fenster: nur ein Strich unten, bernstein beim gewaehlten.</summary>
    private static StyleBoxFlat Tab(Color line)
    {
        var box = Flat(new Color(0f, 0f, 0f, 0f), 0, Pad, Gap / 2);
        box.BorderColor = line;
        box.BorderWidthBottom = SelectBorder;
        return box;
    }

    /// <summary>Thema fuer die HUD-Wurzel: Schrift, Tafeln, Reiter, Balken und Tooltips im selben Stil (gilt auch fuer fremde Reiter).</summary>
    public static Theme Build()
    {
        var theme = new Theme { DefaultFontSize = FontPx };
        if (ResourceLoader.Exists(MenuThemePath) && Res.Load<Theme>(MenuThemePath)?.DefaultFont is { } font) theme.DefaultFont = font;

        theme.SetColor("font_color", "Label", Ink);
        theme.SetColor("font_shadow_color", "Label", Shadow);
        theme.SetStylebox("panel", "PanelContainer", Panel());

        theme.SetStylebox("panel", "TooltipPanel", Panel());
        theme.SetColor("font_color", "TooltipLabel", Ink);
        theme.SetFontSize("font_size", "TooltipLabel", FontSmallPx);

        var clear = new Color(0f, 0f, 0f, 0f);
        theme.SetStylebox("normal", "Button", Tab(clear));
        theme.SetStylebox("hover", "Button", Tab(PanelBorder));
        theme.SetStylebox("pressed", "Button", Tab(Accent));
        theme.SetStylebox("hover_pressed", "Button", Tab(Accent));
        theme.SetStylebox("disabled", "Button", Tab(clear));
        theme.SetStylebox("focus", "Button", new StyleBoxEmpty());
        theme.SetColor("font_color", "Button", InkDim);
        theme.SetColor("font_hover_color", "Button", Ink);
        theme.SetColor("font_focus_color", "Button", Ink);
        theme.SetColor("font_pressed_color", "Button", Accent);
        theme.SetColor("font_hover_pressed_color", "Button", Accent);
        theme.SetColor("font_disabled_color", "Button", new Color(InkDim, 0.5f));
        theme.SetFontSize("font_size", "Button", FontPx);

        // Rollbalken: schmal, im Ton der Tafeln
        foreach (var type in new[] { "VScrollBar", "HScrollBar" })
        {
            theme.SetStylebox("scroll", type, Flat(SlotBg, Corner / 2, Gap / 2, Gap / 2));
            theme.SetStylebox("grabber", type, Flat(new Color(Ink, 0.35f), Corner / 2));
            theme.SetStylebox("grabber_highlight", type, Flat(new Color(Ink, 0.55f), Corner / 2));
            theme.SetStylebox("grabber_pressed", type, Flat(Accent, Corner / 2));
        }

        theme.SetStylebox("background", "ProgressBar", Flat(SlotBg, Corner / 2));
        theme.SetStylebox("fill", "ProgressBar", Flat(Ink, Corner / 2));
        AddFormControls(theme);
        return theme;
    }

    /// <summary>
    /// Eingabefelder, Auswahllisten, Schalter und Regler im Ton der Tafeln (Hauptmenue, Admin-Panel):
    /// dunkles Feld mit Rand, bernstein bei Fokus und Auswahl. Ersetzt das graue Godot-Standardaussehen.
    /// </summary>
    public static void AddFormControls(Theme theme)
    {
        StyleBoxFlat Field(Color border)
        {
            var box = Flat(SlotBg, Corner, Pad / 2 + Gap / 2, Gap / 2);
            box.BorderColor = border;
            box.SetBorderWidthAll(Border);
            return box;
        }

        theme.SetStylebox("normal", "LineEdit", Field(PanelBorder));
        theme.SetStylebox("focus", "LineEdit", Field(Accent));
        theme.SetStylebox("read_only", "LineEdit", Field(new Color(PanelBorder, 0.5f)));
        theme.SetColor("font_color", "LineEdit", Ink);
        theme.SetColor("font_placeholder_color", "LineEdit", new Color(InkDim, 0.6f));
        theme.SetColor("caret_color", "LineEdit", Accent);
        theme.SetColor("selection_color", "LineEdit", new Color(Accent, 0.35f));

        theme.SetStylebox("normal", "OptionButton", Field(PanelBorder));
        theme.SetStylebox("hover", "OptionButton", Field(new Color(Ink, 0.7f)));
        theme.SetStylebox("pressed", "OptionButton", Field(Accent));
        theme.SetStylebox("focus", "OptionButton", new StyleBoxEmpty());
        theme.SetColor("font_color", "OptionButton", Ink);
        theme.SetColor("font_hover_color", "OptionButton", Ink);
        theme.SetColor("font_pressed_color", "OptionButton", Accent);

        theme.SetStylebox("panel", "PopupMenu", Panel(Gap));
        theme.SetStylebox("hover", "PopupMenu", Flat(new Color(Accent, 0.25f), Corner / 2));
        theme.SetColor("font_color", "PopupMenu", Ink);
        theme.SetColor("font_hover_color", "PopupMenu", Accent);

        var clear = new StyleBoxEmpty();
        foreach (var state in new[] { "normal", "hover", "pressed", "hover_pressed", "focus" })
            theme.SetStylebox(state, "CheckButton", clear);
        theme.SetColor("font_color", "CheckButton", Ink);

        theme.SetStylebox("slider", "HSlider", Flat(SlotBg, Corner / 2, 0, Gap / 4));
        theme.SetStylebox("grabber_area", "HSlider", Flat(new Color(Accent, 0.75f), Corner / 2, 0, Gap / 4));
        theme.SetStylebox("grabber_area_highlight", "HSlider", Flat(Accent, Corner / 2, 0, Gap / 4));
        theme.SetStylebox("focus", "HSlider", new StyleBoxEmpty());

        theme.SetStylebox("separator", "HSeparator", Flat(new Color(PanelBorder, 0.8f), 0, 0, Border / 2));
    }

    // ------------------------------------------------------------------ Bausteine

    public static Label MakeLabel(Control parent, int size, Color? color = null)
    {
        var label = new Label { MouseFilter = Control.MouseFilterEnum.Ignore, HorizontalAlignment = HorizontalAlignment.Center };
        label.AddThemeFontSizeOverride("font_size", size);
        if (color is { } c) label.AddThemeColorOverride("font_color", c);
        parent.AddChild(label);
        return label;
    }

    /// <summary>Schmaler Balken ohne Zahl; die Fuellung gehoert dem Balken allein (Farbe wechselbar).</summary>
    public static ProgressBar MakeBar(Control parent, Vector2 size, Color fill, out StyleBoxFlat fillBox)
    {
        var bar = new ProgressBar
        {
            MinValue = 0, MaxValue = 1, ShowPercentage = false, CustomMinimumSize = size,
            MouseFilter = Control.MouseFilterEnum.Ignore, SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        fillBox = Flat(fill, Corner / 2);
        bar.AddThemeStyleboxOverride("fill", fillBox);
        parent.AddChild(bar);
        return bar;
    }

    public static PanelContainer MakePanel(Control parent, StyleBox? style = null)
    {
        var panel = new PanelContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        if (style is not null) panel.AddThemeStyleboxOverride("panel", style);
        parent.AddChild(panel);
        return panel;
    }

    public static HBoxContainer MakeRow(Control parent, int? gap = null)
    {
        var row = new HBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        row.AddThemeConstantOverride("separation", gap ?? Gap);
        parent.AddChild(row);
        return row;
    }

    public static VBoxContainer MakeColumn(Control parent, int? gap = null)
    {
        var col = new VBoxContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        col.AddThemeConstantOverride("separation", gap ?? Gap);
        parent.AddChild(col);
        return col;
    }
}
