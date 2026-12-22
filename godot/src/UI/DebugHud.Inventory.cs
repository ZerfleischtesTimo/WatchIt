using System;
using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Teil des HUD: das Inventar-Fenster (Taste <see cref="InputSetup.Inventory"/>, Esc schliesst). Eine Tafel in der
/// Bildmitte mit Reitern; eingebaut sind «Rucksack» und «Aufträge» (<c>HudTabs.cs</c>), weitere melden andere
/// Systeme ueber <see cref="Hud.RegisterTab"/> an. Solange das Fenster offen ist, ist die Maus sichtbar; Bewegung,
/// Umsehen, Hotbar und Interaktion ruhen von selbst, weil sie eine gefangene Maus verlangen (wie im Pausenmenue).
/// </summary>
public partial class DebugHud
{
    private sealed record TabEntry(IHudTab Tab, Control Body, Button Button);

    private readonly List<TabEntry> _tabs = new();
    private Control _invRoot = null!;
    private HBoxContainer _tabBar = null!;
    private MarginContainer _tabContent = null!;
    private Label _closeHint = null!;
    private int _tabIndex;
    private Input.MouseModeEnum _mouseBefore = Input.MouseModeEnum.Captured;

    internal bool InventoryVisible => _invRoot is not null && _invRoot.Visible;

    private void SetupInventory(Control root)
    {
        _invRoot = new Control { Visible = false, MouseFilter = Control.MouseFilterEnum.Stop };
        _invRoot.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_invRoot);
        var shade = new ColorRect { Color = HudTheme.Shade, MouseFilter = Control.MouseFilterEnum.Ignore };
        shade.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _invRoot.AddChild(shade);
        var center = new CenterContainer { MouseFilter = Control.MouseFilterEnum.Ignore };
        center.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _invRoot.AddChild(center);

        var window = new PanelContainer { CustomMinimumSize = HudTheme.WindowSize, MouseFilter = Control.MouseFilterEnum.Stop };
        window.AddThemeStyleboxOverride("panel", HudTheme.Panel(HudTheme.MenuPad));
        center.AddChild(window);
        var col = new VBoxContainer();
        col.AddThemeConstantOverride("separation", HudTheme.Gap);
        window.AddChild(col);

        var head = new HBoxContainer();
        col.AddChild(head);
        _tabBar = new HBoxContainer();
        _tabBar.AddThemeConstantOverride("separation", HudTheme.Gap);
        head.AddChild(_tabBar);
        head.AddChild(new Control { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill, MouseFilter = Control.MouseFilterEnum.Ignore });
        _closeHint = HudTheme.MakeLabel(head, HudTheme.FontSmallPx, HudTheme.InkDim);

        col.AddChild(new ColorRect { Color = HudTheme.PanelBorder, CustomMinimumSize = new Vector2(0f, HudTheme.Border), MouseFilter = Control.MouseFilterEnum.Ignore });
        _tabContent = new MarginContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        col.AddChild(_tabContent);

        AddTab(new HudBackpackTab());
        AddTab(new HudQuestsTab());
        foreach (var tab in Hud.Attach(this)) AddTab(tab);

        // Dev/Test: --hud-inventory[=<Titel-Schluessel>] oeffnet das Fenster beim Start (fuer Bilder mit capture.sh).
        if (OS.IsDebugBuild() && CmdArgs.Has("hud-inventory")) OpenInventory(CmdArgs.Get("hud-inventory"), false);
        // Dev/Test: --hud-menu=cook|orders oeffnet die Kochliste bzw. den Bestellkatalog beim Start (Bilder mit capture.sh)
        if (OS.IsDebugBuild() && CmdArgs.Get("hud-menu") is var menu && menu.Length > 0)
            Callable.From(() =>
            {
                if (menu == "cook") Build.CraftService.Current?.DevOpenCookMenu();
                else if (menu == "orders") Items.OrderService.Current?.OpenMenu();
            }).CallDeferred();
    }

    /// <summary>Reiter anfuegen; einer mit demselben Titel-Schluessel wird an seiner Stelle ersetzt.</summary>
    internal void AddTab(IHudTab tab)
    {
        Control body;
        try
        {
            body = tab.Build();
        }
        catch (Exception e)
        {
            GD.PushError($"[HUD] Reiter '{tab.TitleKey}' liess sich nicht aufbauen: {e.Message}");
            return;
        }
        body.Visible = false;
        var button = new Button { Text = Tr(tab.TitleKey), ToggleMode = true, FocusMode = Control.FocusModeEnum.None };
        button.Pressed += () => SelectTab(_tabs.FindIndex(t => t.Tab == tab));

        var at = _tabs.FindIndex(t => t.Tab.TitleKey == tab.TitleKey);
        _tabContent.AddChild(body);
        _tabBar.AddChild(button);
        if (at < 0) _tabs.Add(new TabEntry(tab, body, button));
        else
        {
            _tabs[at].Body.QueueFree();
            _tabs[at].Button.QueueFree();
            _tabBar.MoveChild(button, _tabs[at].Button.GetIndex());
            _tabs[at] = new TabEntry(tab, body, button);
        }
        if (InventoryVisible) SelectTab(_tabIndex);
    }

    private void SelectTab(int index)
    {
        if (_tabs.Count == 0) return;
        _tabIndex = Mathf.Clamp(index, 0, _tabs.Count - 1);
        for (var i = 0; i < _tabs.Count; i++)
        {
            _tabs[i].Body.Visible = i == _tabIndex;
            _tabs[i].Button.SetPressedNoSignal(i == _tabIndex);
        }
        RefreshActiveTab();
    }

    /// <summary>Titel-Schluessel des offenen Reiters, leer bei geschlossenem Inventar.</summary>
    internal string ActiveTabKey => InventoryVisible && _tabIndex < _tabs.Count ? _tabs[_tabIndex].Tab.TitleKey : "";

    internal void RefreshActiveTab()
    {
        if (!InventoryVisible || _tabIndex >= _tabs.Count) return;
        try
        {
            _tabs[_tabIndex].Tab.Refresh();
        }
        catch (Exception e)
        {
            GD.PushError($"[HUD] Reiter '{_tabs[_tabIndex].Tab.TitleKey}': {e.Message}");
        }
    }

    internal void OpenInventory(string? titleKey = null, bool freeMouse = true)
    {
        var wanted = titleKey is { Length: > 0 } ? _tabs.FindIndex(t => t.Tab.TitleKey == titleKey) : -1;
        if (!InventoryVisible && freeMouse)
        {
            _mouseBefore = Input.MouseMode;
            Input.MouseMode = Input.MouseModeEnum.Visible;
        }
        _closeHint.Text = string.Format(Tr("HUD_INV_CLOSE"), KeyName(InputSetup.Inventory));
        _invRoot.Visible = true;
        SelectTab(wanted >= 0 ? wanted : _tabIndex);
    }

    internal void CloseInventory()
    {
        if (!InventoryVisible) return;
        _invRoot.Visible = false;
        // Nur zurueck zur gefangenen Maus, wenn inzwischen niemand anders sie braucht (Pausenmenue, Konsole).
        if (Input.MouseMode == Input.MouseModeEnum.Visible) Input.MouseMode = _mouseBefore;
    }

    /// <summary>Oeffnen geht nur im laufenden Spiel: Maus gefangen (kein Pausenmenue, keine Konsole), keine Liste offen, wach.</summary>
    private static bool CanOpenInventory() =>
        Input.MouseMode == Input.MouseModeEnum.Captured
        && Items.OrderService.Current?.MenuOpen != true && Build.CraftService.Current?.MenuOpen != true
        && World.SleepService.Current?.LocalSleeping != true;

    /// <summary>Offenes Fenster: Esc und die Inventar-Taste schliessen, bevor Pausenmenue oder Fokuswechsel (Tab) sie bekommen.</summary>
    public override void _Input(InputEvent e)
    {
        if (!InventoryVisible) return;
        var typing = GetViewport().GuiGetFocusOwner() is LineEdit or TextEdit;
        if (!e.IsActionPressed(InputSetup.Pause) && (typing || !e.IsActionPressed(InputSetup.Inventory))) return;
        CloseInventory();
        GetViewport().SetInputAsHandled();
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (InventoryVisible || !Visible || !e.IsActionPressed(InputSetup.Inventory) || !CanOpenInventory()) return;
        OpenInventory();
        GetViewport().SetInputAsHandled();
    }
}
