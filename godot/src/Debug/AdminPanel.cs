using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;
using SmokeSpotters.UI;

namespace SmokeSpotters.Debug;

/// <summary>
/// Admin-Panel (Taste <see cref="InputSetup.Admin"/>, Vorgabe F2; aktiv wie die Konsole: Debug-Build oder
/// <c>debug.console_in_release</c>). Ein Fenster im Stil des HUD (<see cref="HudTheme"/>) mit Knoepfen statt Texteingabe,
/// gruppiert nach Zeit, Material, Turm, Welt, Ansicht und Auftraegen. Jeder Knopf fuehrt einen Konsolenbefehl aus
/// (<see cref="AdminCommands"/>, <see cref="DevConsole.Execute"/>); die Antwort steht unten im Fenster und im Log.
/// Nur der Host aendert den Spielzustand: Bei Clients sind diese Knoepfe gesperrt, mit Hinweis. Teleport und Ansicht
/// gehen immer. Haengt als Kind an der <see cref="DevConsole"/> (Autoload), oeffnet sich aber nur im laufenden Spiel.
/// Dev/Test: <c>--admin</c> oeffnet das Panel beim Spielstart (fuer Bilder mit capture.sh).
/// </summary>
public partial class AdminPanel : CanvasLayer
{
    /// <summary>Ueber dem Pausenmenue (50), unter der Konsole (100).</summary>
    private const int PanelLayer = 90;
    private const float RefreshS = 0.25f;
    private const float SliderStepH = 0.25f, DayHours = 24f;

    public static AdminPanel? Instance { get; private set; }

    /// <summary>Konsole und Admin-Panel sind aktiv: Debug-Build oder <c>debug.console_in_release</c>.</summary>
    public static bool Enabled => OS.IsDebugBuild() || GameData.Tuning.B("debug.console_in_release");

    private Control? _root;
    private readonly List<BaseButton> _hostOnly = new();
    private readonly Dictionary<string, Button> _views = new();
    private Label _hostHint = null!;
    private Label _status = null!;
    private Label _timeState = null!, _towerState = null!, _worldState = null!, _questState = null!;
    private HSlider _hour = null!;
    private OptionButton _material = null!, _amount = null!;
    private readonly List<string> _materialIds = new();
    private readonly List<Button> _dangerButtons = new();
    private Input.MouseModeEnum _mouseBefore = Input.MouseModeEnum.Captured;
    private bool _mouseFreed, _sliderBusy, _autoOpened;
    private float _timer;

    public bool IsOpen => _root is { Visible: true };

    public override void _EnterTree() => Instance = this;

    public override void _ExitTree()
    {
        if (Instance == this) Instance = null;
    }

    public override void _Ready()
    {
        Layer = PanelLayer;
        ProcessMode = ProcessModeEnum.Always;
    }

    // ------------------------------------------------------------------ Oeffnen, schliessen

    public override void _Input(InputEvent e)
    {
        if (e.IsActionPressed(InputSetup.Admin))
        {
            Toggle();
            GetViewport().SetInputAsHandled();
        }
        else if (IsOpen && e.IsActionPressed(InputSetup.Pause))
        {
            Close();
            GetViewport().SetInputAsHandled();
        }
    }

    public void Toggle()
    {
        if (IsOpen) Close();
        else Open();
    }

    /// <summary>Oeffnet das Panel (nur im laufenden Spiel). <paramref name="freeMouse"/> falsch = Maus bleibt, wie sie ist (Bilder).</summary>
    public void Open(bool freeMouse = true)
    {
        if (IsOpen) return;
        if (!AdminCommands.InGame)
        {
            GD.Print("[Admin] Das Admin-Panel gibt es nur im laufenden Spiel.");
            return;
        }
        Hud.CloseInventory();
        _root ??= BuildUi();
        _mouseFreed = freeMouse;
        if (freeMouse)
        {
            _mouseBefore = Input.MouseMode;
            Input.MouseMode = Input.MouseModeEnum.Visible;
        }
        _root.Visible = true;
        Refresh();
    }

    public void Close()
    {
        if (!IsOpen) return;
        _root!.Visible = false;
        if (_mouseFreed && Input.MouseMode == Input.MouseModeEnum.Visible) Input.MouseMode = _mouseBefore;
    }

    public override void _Process(double delta)
    {
        // Ohne Spiel (zurueck im Hauptmenue) bleibt nichts offen; die Maus gehoert dann dem Menue.
        if (IsOpen && !AdminCommands.InGame)
        {
            _root!.Visible = false;
            return;
        }
        if (!_autoOpened && OS.IsDebugBuild() && CmdArgs.Has("admin") && AdminCommands.InGame && AdminCommands.LocalPlayer is not null)
        {
            _autoOpened = true;
            Open(freeMouse: false);
        }
        if (!IsOpen) return;
        _timer -= (float)delta;
        if (_timer > 0f) return;
        _timer = RefreshS;
        Refresh();
    }

    // ------------------------------------------------------------------ Aufbau

    private Control BuildUi()
    {
        var t = GameData.Tuning;
        HudTheme.Load(t);
        var root = new Control { Visible = false, MouseFilter = Control.MouseFilterEnum.Stop, Theme = HudTheme.Build() };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        AddChild(root);
        var shade = new ColorRect { Color = HudTheme.Shade, MouseFilter = Control.MouseFilterEnum.Ignore };
        shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(shade);
        var center = new CenterContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(center);

        var size = t.FArr("debug.admin.window_px");
        var window = new PanelContainer { CustomMinimumSize = new Vector2(size[0], size[1]), MouseFilter = Control.MouseFilterEnum.Stop };
        window.AddThemeStyleboxOverride("panel", HudTheme.Panel(HudTheme.MenuPad));
        center.AddChild(window);
        var col = new VBoxContainer();
        col.AddThemeConstantOverride("separation", HudTheme.Gap);
        window.AddChild(col);

        // Kopf: Titel, Tasten-Zeile, Schliessen
        var head = new HBoxContainer();
        head.AddThemeConstantOverride("separation", HudTheme.Pad);
        col.AddChild(head);
        HudTheme.MakeLabel(head, HudTheme.FontTitlePx, HudTheme.Accent).Text = "ADMIN_TITLE";
        var keys = HudTheme.MakeLabel(head, HudTheme.FontSmallPx, HudTheme.InkDim);
        keys.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        keys.Text = string.Format(Tr("ADMIN_KEYS"), BuildService.KeyName(InputSetup.Console), BuildService.KeyName(InputSetup.Admin));
        keys.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        head.AddChild(new Control { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
        _hostHint = HudTheme.MakeLabel(head, HudTheme.FontSmallPx, HudTheme.Warn);
        _hostHint.Text = "ADMIN_HOST_ONLY";
        _hostHint.SizeFlagsVertical = Control.SizeFlags.ShrinkCenter;
        MakeButton(head, "ADMIN_CLOSE", Close).SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
        col.AddChild(new ColorRect { Color = HudTheme.PanelBorder, CustomMinimumSize = new Vector2(0f, HudTheme.Border), MouseFilter = Control.MouseFilterEnum.Ignore });

        var scroll = new ScrollContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill, HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled };
        col.AddChild(scroll);
        var grid = new GridContainer { Columns = t.I("debug.admin.columns"), SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        grid.AddThemeConstantOverride("h_separation", HudTheme.Pad);
        grid.AddThemeConstantOverride("v_separation", HudTheme.Pad);
        scroll.AddChild(grid);

        BuildTime(Group(grid, "ADMIN_G_TIME"));
        BuildItems(Group(grid, "ADMIN_G_ITEMS"));
        BuildTower(Group(grid, "ADMIN_G_TOWER"));
        BuildWorld(Group(grid, "ADMIN_G_WORLD"));
        BuildView(Group(grid, "ADMIN_G_VIEW"));
        BuildQuests(Group(grid, "ADMIN_G_QUESTS"));

        col.AddChild(new ColorRect { Color = HudTheme.PanelBorder, CustomMinimumSize = new Vector2(0f, HudTheme.Border), MouseFilter = Control.MouseFilterEnum.Ignore });
        _status = HudTheme.MakeLabel(col, HudTheme.FontSmallPx, HudTheme.InkDim);
        _status.HorizontalAlignment = HorizontalAlignment.Left;
        _status.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _status.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _status.Text = " ";
        return root;
    }

    /// <summary>Tafel einer Gruppe mit Titel; liefert die Spalte fuer ihren Inhalt.</summary>
    private static VBoxContainer Group(Control parent, string titleKey)
    {
        var panel = new PanelContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, SizeFlagsVertical = Control.SizeFlags.Fill };
        panel.AddThemeStyleboxOverride("panel", HudTheme.Slot(false));
        parent.AddChild(panel);
        var margin = new MarginContainer();
        foreach (var side in new[] { "margin_left", "margin_right", "margin_top", "margin_bottom" })
            margin.AddThemeConstantOverride(side, HudTheme.Pad);
        panel.AddChild(margin);
        var col = new VBoxContainer();
        col.AddThemeConstantOverride("separation", HudTheme.Gap);
        margin.AddChild(col);
        var title = HudTheme.MakeLabel(col, HudTheme.FontPx, HudTheme.Accent);
        title.Text = titleKey;
        title.HorizontalAlignment = HorizontalAlignment.Left;
        return col;
    }

    private static HBoxContainer Row(Control parent)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", HudTheme.Gap);
        parent.AddChild(row);
        return row;
    }

    private static Label State(Control parent)
    {
        var label = HudTheme.MakeLabel(parent, HudTheme.FontSmallPx, HudTheme.InkDim);
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        label.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        return label;
    }

    private static Label Caption(Control parent, string key)
    {
        var label = HudTheme.MakeLabel(parent, HudTheme.FontSmallPx, HudTheme.Ink);
        label.Text = key;
        label.HorizontalAlignment = HorizontalAlignment.Left;
        label.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        return label;
    }

    private static Button MakeButton(Control parent, string text, Action onPressed, bool translate = true)
    {
        var button = new Button
        {
            Text = text, SizeFlagsHorizontal = parent is HBoxContainer ? Control.SizeFlags.ExpandFill : Control.SizeFlags.Fill,
            CustomMinimumSize = new Vector2(0f, GameData.Tuning.I("debug.admin.button_height_px")),
            AutoTranslateMode = translate ? AutoTranslateModeEnum.Inherit : AutoTranslateModeEnum.Disabled,
            ClipText = true,
        };
        HudTheme.StyleAsButton(button);
        button.Pressed += onPressed;
        parent.AddChild(button);
        return button;
    }

    /// <summary>Knopf, der einen Konsolenbefehl ausfuehrt. <paramref name="host"/> = aendert den Spielzustand (bei Clients gesperrt).</summary>
    private Button Cmd(Control parent, string text, string command, bool host = true, bool translate = true)
    {
        var button = MakeButton(parent, text, () => Run(command), translate);
        if (host) _hostOnly.Add(button);
        return button;
    }

    private void Run(string command)
    {
        var result = DevConsole.Instance.Execute(command);
        GD.Print($"[Admin] {command} → {result}");
        _status.Text = $"> {command}   {result}";
        Refresh();
    }

    private static string Num(float value) => value.ToString("0.##", System.Globalization.CultureInfo.InvariantCulture);

    private void BuildTime(VBoxContainer box)
    {
        var t = GameData.Tuning;
        _timeState = State(box);
        _hour = new HSlider { MinValue = 0, MaxValue = DayHours, Step = SliderStepH, FocusMode = Control.FocusModeEnum.None, CustomMinimumSize = new Vector2(0f, HudTheme.GlyphPx) };
        _hour.AddThemeStyleboxOverride("slider", HudTheme.Flat(HudTheme.PanelBg.Lightened(0.2f), HudTheme.Corner / 2, 0, HudTheme.Gap / 4));
        _hour.AddThemeStyleboxOverride("grabber_area", HudTheme.Flat(HudTheme.Accent, HudTheme.Corner / 2, 0, HudTheme.Gap / 4));
        _hour.AddThemeStyleboxOverride("grabber_area_highlight", HudTheme.Flat(HudTheme.Accent, HudTheme.Corner / 2, 0, HudTheme.Gap / 4));
        _hour.DragStarted += () => _sliderBusy = true;
        _hour.DragEnded += changed =>
        {
            _sliderBusy = false;
            if (changed) Run($"time {Num((float)_hour.Value % DayHours)}");
        };
        box.AddChild(_hour);

        var hours = t.FArr("debug.admin.hours");
        var names = new[] { "ADMIN_MORNING", "ADMIN_NOON", "ADMIN_EVENING", "ADMIN_NIGHT" };
        var row = Row(box);
        for (var i = 0; i < Math.Min(hours.Length, names.Length); i++) Cmd(row, names[i], $"time {Num(hours[i])}");
        row = Row(box);
        foreach (var scale in t.FArr("debug.admin.time_scales")) Cmd(row, $"×{Num(scale)}", $"timescale {Num(scale)}", translate: false);
        Cmd(box, "ADMIN_NEXT_DAY", "nextday");
    }

    private void BuildItems(VBoxContainer box)
    {
        var t = GameData.Tuning;
        var db = GameData.Db;
        var all = Cmd(box, "", "giveall", translate: false);
        all.Text = string.Format(Tr("ADMIN_GIVE_ALL"), t.I("debug.admin.give_count"));
        Cmd(box, "ADMIN_CLEAR_INV", "clearinv");

        var row = Row(box);
        _material = Option(row);
        _material.SizeFlagsHorizontal = Control.SizeFlags.ExpandFill;
        foreach (var id in db.Materials.Materials.Select(m => m.Id).Concat(db.Materials.Food.Select(f => f.Id)).Distinct())
        {
            _materialIds.Add(id);
            _material.AddItem(HudIcons.NameOf(db, id));
            if (HudIcons.TextureOf(id) is { } icon) _material.SetItemIcon(_material.ItemCount - 1, icon);
        }
        _material.AddThemeConstantOverride("icon_max_width", HudTheme.GlyphPx + HudTheme.Gap);
        _amount = Option(row);
        foreach (var n in t.FArr("debug.admin.amounts")) _amount.AddItem($"×{(int)n}", (int)n);
        if (_amount.ItemCount > 1) _amount.Selected = 1;
        var give = MakeButton(row, "ADMIN_GIVE", () =>
        {
            if (_material.Selected < 0 || _material.Selected >= _materialIds.Count || _amount.Selected < 0) return;
            Run($"give {_materialIds[_material.Selected]} {_amount.GetItemId(_amount.Selected)}");
        });
        give.SizeFlagsHorizontal = Control.SizeFlags.ShrinkEnd;
        _hostOnly.Add(give);
        Cmd(box, "ADMIN_ALL_TOOLS", "tools");
    }

    private static OptionButton Option(Control parent)
    {
        var option = new OptionButton
        {
            AutoTranslateMode = AutoTranslateModeEnum.Disabled, FitToLongestItem = false, ClipText = true,
            CustomMinimumSize = new Vector2(0f, GameData.Tuning.I("debug.admin.button_height_px")),
        };
        HudTheme.StyleAsButton(option);
        parent.AddChild(option);
        return option;
    }

    private void BuildTower(VBoxContainer box)
    {
        _towerState = State(box);
        Cmd(box, "ADMIN_REPAIR_ALL", "repair all");
        Cmd(box, "ADMIN_STAGE_UP", "repair stage");
        var row = Row(box);
        Cmd(row, "ADMIN_TP_FOOT", "tp foot", host: false);
        Cmd(row, "ADMIN_TP_CABIN", "tp cabin", host: false);
    }

    private void BuildWorld(VBoxContainer box)
    {
        var t = GameData.Tuning;
        _worldState = State(box);
        var row = Row(box);
        Cmd(row, "ADMIN_FIRE", "fire");
        Cmd(row, "ADMIN_NO_FIRES", "nofires");

        row = Row(box);
        Caption(row, "ADMIN_DANGER");
        for (var level = FireRules.DangerMin; level <= FireRules.DangerMax(t); level++)
        {
            var button = Cmd(row, level.ToString(), $"danger {level}", translate: false);
            button.ToggleMode = true;
            button.SizeFlagsHorizontal = Control.SizeFlags.Fill;
            button.CustomMinimumSize = new Vector2(t.I("debug.admin.button_height_px"), t.I("debug.admin.button_height_px"));
            _dangerButtons.Add(button);
        }
        PlusMinus(box, "ADMIN_TRUST", $"trust -{t.I("debug.admin.trust_step")}", $"trust {t.I("debug.admin.trust_step")}");
        PlusMinus(box, "ADMIN_CREDITS", $"credits -{t.I("debug.admin.credits_step")}", $"credits {t.I("debug.admin.credits_step")}");
        PlusMinus(box, "ADMIN_RANK", "rank -1", "rank +1");
    }

    private void PlusMinus(Control parent, string captionKey, string minus, string plus)
    {
        var size = GameData.Tuning.I("debug.admin.button_height_px");
        var row = Row(parent);
        Caption(row, captionKey);
        foreach (var (text, command) in new[] { ("−", minus), ("+", plus) })
        {
            var button = Cmd(row, text, command, translate: false);
            button.SizeFlagsHorizontal = Control.SizeFlags.Fill;
            button.CustomMinimumSize = new Vector2(size * 2, size);
        }
    }

    private void BuildView(VBoxContainer box)
    {
        var keys = new Dictionary<string, string>
        {
            [AdminCommands.ViewHud] = "ADMIN_V_HUD", [AdminCommands.ViewDebug] = "ADMIN_V_DEBUG", [AdminCommands.ViewBirds] = "ADMIN_V_BIRDS",
            [AdminCommands.ViewGrass] = "ADMIN_V_GRASS", [AdminCommands.ViewLeaves] = "ADMIN_V_LEAVES",
        };
        foreach (var view in AdminCommands.Views)
        {
            var captured = view;
            Button button = null!;
            button = MakeButton(box, keys[view], () => Run($"show {captured} {(button.ButtonPressed ? "on" : "off")}"));
            button.ToggleMode = true;
            button.Alignment = HorizontalAlignment.Left;
            _views[view] = button;
        }
    }

    private void BuildQuests(VBoxContainer box)
    {
        _questState = State(box);
        Cmd(box, "ADMIN_QUEST_DONE", "quest done");
        Cmd(box, "ADMIN_QUEST_SKIP", "quest skip");
    }

    // ------------------------------------------------------------------ Stand

    /// <summary>Zustandszeilen, Schalter und die Sperre fuer Clients nachfuehren.</summary>
    private void Refresh()
    {
        if (_root is null || !AdminCommands.InGame) return;
        var host = AdminCommands.IsHost;
        _hostHint.Visible = !host;
        foreach (var button in _hostOnly)
        {
            button.Disabled = !host;
            button.TooltipText = host ? "" : Tr("ADMIN_HOST_ONLY");
        }

        var time = TimeService.Instance;
        _timeState.Text = string.Format(Tr("ADMIN_TIME_STATE"), time.Day, time.ClockText, Num(time.TimeScale));
        _hour.Editable = host;
        if (!_sliderBusy) _hour.SetValueNoSignal(time.Hour);

        if (TowerRepair.Current is { } repair) _towerState.Text = string.Format(Tr("ADMIN_TOWER_STATE"), repair.Stage, repair.DoneCount, repair.Total);
        var fires = FireSystem.Current!;
        if (AdminCommands.Economy is { } eco)
            _worldState.Text = string.Format(Tr("ADMIN_WORLD_STATE"), Tr($"PROGRESSION_{eco.Rank.Id}".ToUpperInvariant()), eco.Trust, eco.Credits, fires.Fires.Count);
        for (var i = 0; i < _dangerButtons.Count; i++) _dangerButtons[i].SetPressedNoSignal(i + FireRules.DangerMin == fires.Danger);
        foreach (var (view, button) in _views) button.SetPressedNoSignal(AdminCommands.IsShown(view));
        _questState.Text = QuestService.Current?.Active is { } quest ? Tr(QuestRules.LabelKey(quest)) : Tr("ADMIN_QUEST_NONE");
    }
}
