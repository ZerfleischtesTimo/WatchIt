using System;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;
using SmokeSpotters.Net.Lobby;
using SmokeSpotters.World;

namespace SmokeSpotters.UI;

/// <summary>
/// Hauptmenue mit Kamerafahrten statt UI-Wechsel:
/// Spielen -> Kamera faehrt zur Wanderkarten-Tafel (Solo, Hosten, Beitreten),
/// Einstellungen -> Kamera auf den Turmbalkon, Credits -> Kamera dreht zur Rauchsaeule, Credits steigen auf.
/// Texte sind Uebersetzungs-Schluessel (locale/strings_manual.csv), Godot uebersetzt sie automatisch.
/// </summary>
public partial class MainMenu : Node3D
{
    [Export] public float FlyTime = 1.8f;
    [Export] public float FlyArcHeight = 4f;
    [Export] public float CreditsRiseTime = 28f;
    [Export] public float CreditsRiseHeight = 70f;

    private const int RowLabelWidth = 250;
    private const int ValueLabelWidth = 64;
    private const int PlayPanelWidth = 600;
    private const int PlayPanelMargin = 70;
    private const int PlayPanelHalfHeight = 400;
    private const int LobbyListHeight = 200;
    private const int LobbyEntryFontSize = 26;
    private const int LobbyHeaderFontSize = 28;

    private Camera3D _cam = null!;
    private Transform3D _home;
    private Control _mainButtons = null!;
    private Control _settingsPanel = null!;
    private Control _playPanel = null!;
    private Label _notice = null!;
    private VBoxContainer _lobbyList = null!;
    private Button _back = null!;
    private Label3D _credits = null!;
    private Vector3 _creditsStart;
    private Tween? _tween;
    private Tween? _creditsTween;

    public override void _Ready()
    {
        BuildBackdrop();
        _cam = GetNode<Camera3D>("MenuCam");
        _home = _cam.GlobalTransform;
        _mainButtons = GetNode<Control>("UI/Root/Menu");
        _settingsPanel = GetNode<Control>("UI/Root/SettingsPanel");
        _back = GetNode<Button>("UI/Root/Back");
        _credits = GetNode<Label3D>("CreditsColumn/CreditsText");
        _creditsStart = _credits.Position;

        GetNode<Label>("UI/Root/Version").Text = $"v{BuildInfo.Build}";
        ApplyPanelStyle();
        BuildSettingsRows(GetNode<VBoxContainer>("UI/Root/SettingsPanel/List"));
        _playPanel = BuildPlayPanel();
        _notice = BuildNotice();

        GetNode<Button>("UI/Root/Menu/Play").Pressed += () => FlyTo("Targets/Cam_Saves", _playPanel);
        GetNode<Button>("UI/Root/Menu/Settings").Pressed += () => FlyTo("Targets/Cam_Settings", _settingsPanel);
        GetNode<Button>("UI/Root/Menu/Credits").Pressed += ShowCredits;
        GetNode<Button>("UI/Root/Menu/Quit").Pressed += () => GetTree().Quit();
        _back.Pressed += FlyHome;
        _back.Visible = false;
        _settingsPanel.Visible = false;
        _playPanel.Visible = false;
        _credits.Visible = false;

        NetSession.Instance.SessionEnded += ShowNotice;
        ShowNotice(NetSession.Instance.LastEndReason);
        Input.MouseMode = Input.MouseModeEnum.Visible;

        // Dev: direkt in eine Ansicht springen (fuer Screenshots), z. B. -- --menu-view=play
        var view = CmdArgs.Get("menu-view");
        if (view.Length > 0)
            GetNode<Button>("UI/Root/Menu/" + view.Capitalize()).EmitSignal(BaseButton.SignalName.Pressed);
    }

    public override void _ExitTree()
    {
        NetSession.Instance.SessionEnded -= ShowNotice;
        LobbyService.Instance.ListChanged -= RebuildLobbyList;
        LobbyService.Instance.SetBrowsing(false);
    }

    public override void _UnhandledInput(InputEvent e)
    {
        if (e.IsActionPressed("ui_cancel") && _back.Visible) FlyHome();
    }

    /// <summary>Dieselbe Welt wie im Spiel: aktuelle Baeume, Gras, Weiher, Abendlicht, Nebel und Lagerfeuer (die Szene traegt nur das Gebackene).</summary>
    private void BuildBackdrop()
    {
        TimeService.Instance.ShowHour(GameData.Tuning.F("menu_world.hour"));
        foreach (var node in new Node[]
                 {
                     new VegetationTint { Name = "VegetationTint" }, new Pond { Name = "Pond" }, new DayLight { Name = "DayLight", Backdrop = true },
                     new Camp { Name = "Camp" }, new GrassField { Name = "GrassField" }, new LeafFall { Name = "LeafFall" }, new Ambience { Name = "Ambience" },
                 })
            AddChild(node);
    }

    // ---------- Kamerafahrten ----------

    private void FlyTo(string targetPath, Control? panel)
    {
        var target = GetNode<Node3D>(targetPath).GlobalTransform;
        StartFlight(target, onDone: () =>
        {
            _back.Visible = true;
            if (panel is not null) panel.Visible = true;
            _back.GrabFocus();
        });
        _mainButtons.Visible = false;
        _notice.Visible = false;
    }

    private void ShowCredits()
    {
        _credits.Position = _creditsStart;
        _credits.Visible = true;
        FlyTo("Targets/Cam_Credits", null);
        _creditsTween?.Kill();
        _creditsTween = CreateTween();
        _creditsTween.TweenProperty(_credits, "position:y", _creditsStart.Y + CreditsRiseHeight, CreditsRiseTime);
    }

    private void FlyHome()
    {
        _back.Visible = false;
        _settingsPanel.Visible = false;
        _playPanel.Visible = false;
        StartFlight(_home, onDone: () =>
        {
            _mainButtons.Visible = true;
            _credits.Visible = false;
            _creditsTween?.Kill();
            GetNode<Button>("UI/Root/Menu/Play").GrabFocus();
        });
    }

    private void StartFlight(Transform3D target, Action onDone)
    {
        _tween?.Kill();
        var from = _cam.GlobalTransform;
        _tween = CreateTween().SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.InOut);
        // Ueber einen leicht erhoehten Bogen fliegen, Rotation per Quaternion-Slerp
        _tween.TweenMethod(Callable.From<float>(t =>
        {
            var pos = from.Origin.Lerp(target.Origin, t) + Vector3.Up * Mathf.Sin(t * Mathf.Pi) * FlyArcHeight;
            var rot = from.Basis.GetRotationQuaternion().Slerp(target.Basis.GetRotationQuaternion(), t);
            _cam.GlobalTransform = new Transform3D(new Basis(rot), pos);
        }), 0f, 1f, FlyTime);
        _tween.TweenCallback(Callable.From(onDone));
    }

    // ---------- Stil ----------

    /// <summary>
    /// Tafeln und Eingabefelder im selben Stil wie das HUD im Spiel (warmes Dunkelbraun, Rand, Bernstein bei Auswahl)
    /// statt grauer Glasflaeche und Godot-Standardfeldern. Schriftgroessen bleiben die des Menue-Themas.
    /// </summary>
    private void ApplyPanelStyle()
    {
        if (HudTheme.FontPx <= 0) HudTheme.Load(GameData.Tuning);
        var root = GetNode<Control>("UI/Root");
        var theme = (Theme)root.Theme.Duplicate();
        HudTheme.AddFormControls(theme);
        root.Theme = theme;
        ((PanelContainer)_settingsPanel).AddThemeStyleboxOverride("panel", HudTheme.Panel(HudTheme.MenuPad));
    }

    private static Label SectionHeader(string text)
    {
        var header = new Label { Text = text, AutoTranslateMode = AutoTranslateModeEnum.Disabled };
        header.AddThemeFontSizeOverride("font_size", LobbyHeaderFontSize);
        header.AddThemeColorOverride("font_color", HudTheme.Accent);
        return header;
    }

    // ---------- Spielen ----------

    private Control BuildPlayPanel()
    {
        var panel = (PanelContainer)_settingsPanel.Duplicate(0);
        panel.Name = "PlayPanel";
        foreach (var child in panel.GetChildren()) child.Free();
        // Rechte Spalte: Die Kamera zeigt die Kartentafel links, das Panel verdeckt sie nicht.
        panel.OffsetLeft = -PlayPanelWidth - PlayPanelMargin;
        panel.OffsetRight = -PlayPanelMargin;
        panel.OffsetTop = -PlayPanelHalfHeight;
        panel.OffsetBottom = PlayPanelHalfHeight;
        GetNode("UI/Root").AddChild(panel);

        var list = new VBoxContainer();
        list.AddThemeConstantOverride("separation", 10);
        panel.AddChild(list);

        var title = new Label { Text = "MENU_PLAY" };
        title.AddThemeFontSizeOverride("font_size", 40);
        list.AddChild(title);

        var s = Settings.Instance;
        var lobbies = LobbyService.Instance;
        var name = new LineEdit
        {
            Text = NetSession.LocalName, MaxLength = 24,
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        name.TextChanged += text => s.Write(Settings.PlayerName, text);
        list.AddChild(Row("SET_NAME", name));
        // Ein Spielstand (Save.SaveService): Fortsetzen laedt ihn, ein neues Spiel behaelt ihn einmal als save_prev.json.
        var saved = Save.SaveService.Peek();
        // Die Karte auf der Tafel zeigt den Stand als Stecknadel; ohne Spielstand bleibt sie leer.
        var card = GetNode<Label3D>("SaveBoard/Card0");
        card.Visible = GetNode<Node3D>("SaveBoard/Pin0").Visible = saved is not null;
        if (saved is not null)
        {
            card.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
            card.Text = $"{string.Format(Tr("HUD_DAY"), saved.World.Day)}\n{(int)saved.World.Hour:00}:{(int)(saved.World.Hour % 1f * 60f):00}";
            var resume = MenuButton("", () => { Save.SaveService.LoadRequested = true; NetSession.Instance.StartSolo(); });
            resume.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
            resume.Text = string.Format(Tr("MENU_CONTINUE"), saved.World.Day, $"{(int)saved.World.Hour:00}:{(int)(saved.World.Hour % 1f * 60f):00}");
            list.AddChild(resume);
        }
        list.AddChild(MenuButton("MENU_SOLO", () => { Save.SaveService.LoadRequested = false; NetSession.Instance.StartSolo(); }));

        // --- Lobbys ---
        list.AddChild(new HSeparator());
        list.AddChild(SectionHeader($"{Tr("LOBBY_TITLE")} · {lobbies.Backend.Label}"));

        var scroll = new ScrollContainer
        {
            CustomMinimumSize = new Vector2(0, LobbyListHeight),
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            HorizontalScrollMode = ScrollContainer.ScrollMode.Disabled,
        };
        _lobbyList = new VBoxContainer { SizeFlagsHorizontal = Control.SizeFlags.ExpandFill };
        _lobbyList.AddThemeConstantOverride("separation", HudTheme.Gap / 2);
        scroll.AddChild(_lobbyList);
        // Liste als eingelassenes Feld, damit der leere Bereich nicht wie ein Loch in der Tafel wirkt
        var well = new PanelContainer { SizeFlagsVertical = Control.SizeFlags.ExpandFill };
        var wellBox = HudTheme.Flat(HudTheme.SlotBg, HudTheme.Corner, HudTheme.Gap, HudTheme.Gap);
        well.AddThemeStyleboxOverride("panel", wellBox);
        well.AddChild(scroll);
        list.AddChild(well);

        var lobbyName = new LineEdit
        {
            Text = s.GetString(Settings.LobbyName),
            PlaceholderText = lobbies.DefaultLobbyName(),
            MaxLength = GameData.Tuning.I("net.lobby_name_max_chars"),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
        };
        lobbyName.TextChanged += text => s.Write(Settings.LobbyName, text);
        list.AddChild(Row("LOBBY_NAME", lobbyName));

        // Sichtbarkeit gibt es nur bei Steam. Private Lobbys folgen mit den Overlay-Einladungen.
        OptionButton? visibility = null;
        if (lobbies.Backend.Id == "steam")
        {
            visibility = new OptionButton();
            visibility.AddItem("LOBBY_PUBLIC");
            visibility.AddItem("LOBBY_FRIENDS");
            visibility.Selected = s.GetString(Settings.LobbyVisibility) == "friends" ? 1 : 0;
            visibility.ItemSelected += index => s.Write(Settings.LobbyVisibility, index == 1 ? "friends" : "public");
            list.AddChild(Row("LOBBY_VISIBILITY", visibility));
        }

        CheckButton? withSave = null;
        if (saved is not null)
        {
            withSave = new CheckButton { ButtonPressed = true };
            list.AddChild(Row("LOBBY_LOAD_SAVE", withSave));
        }
        list.AddChild(MenuButton("LOBBY_CREATE", () =>
        {
            Save.SaveService.LoadRequested = withSave?.ButtonPressed ?? false;
            lobbies.Create(lobbyName.Text, visibility?.Selected == 1 ? LobbyVisibility.Friends : LobbyVisibility.Public);
        }));
        list.AddChild(MenuButton("LOBBY_REFRESH", lobbies.Refresh));

        lobbies.ListChanged += RebuildLobbyList;
        panel.VisibilityChanged += () => lobbies.SetBrowsing(panel.Visible);
        RebuildLobbyList();
        return panel;
    }

    private void RebuildLobbyList()
    {
        foreach (var child in _lobbyList.GetChildren()) child.QueueFree();
        var lobbies = LobbyService.Instance.Lobbies;
        if (lobbies.Count == 0)
        {
            var empty = new Label { Text = "LOBBY_NONE", AutowrapMode = TextServer.AutowrapMode.WordSmart };
            empty.AddThemeColorOverride("font_color", HudTheme.InkDim);
            _lobbyList.AddChild(empty);
            return;
        }
        foreach (var lobby in lobbies)
        {
            var entry = new Button
            {
                Text = $"{lobby.Name}   {lobby.Players}/{lobby.MaxPlayers}",
                Alignment = HorizontalAlignment.Left,
                AutoTranslateMode = AutoTranslateModeEnum.Disabled,
                Disabled = lobby.Players >= lobby.MaxPlayers,
                ClipText = true,
            };
            entry.AddThemeFontSizeOverride("font_size", LobbyEntryFontSize);
            entry.AddThemeStyleboxOverride("normal", HudTheme.Slot(false));
            entry.AddThemeStyleboxOverride("hover", HudTheme.SlotHover());
            entry.AddThemeStyleboxOverride("pressed", HudTheme.Slot(true));
            entry.AddThemeStyleboxOverride("disabled", HudTheme.Slot(false));
            entry.Pressed += () => LobbyService.Instance.Join(lobby);
            _lobbyList.AddChild(entry);
        }
    }

    private static Button MenuButton(string key, Action onPressed)
    {
        var b = new Button { Text = key, Alignment = HorizontalAlignment.Left };
        b.Pressed += onPressed;
        return b;
    }

    private Label BuildNotice()
    {
        var notice = new Label
        {
            Visible = false,
            AutowrapMode = TextServer.AutowrapMode.WordSmart,
            CustomMinimumSize = new Vector2(520, 0),
            AutoTranslateMode = AutoTranslateModeEnum.Disabled,
        };
        notice.AddThemeColorOverride("font_color", new Color(0.98f, 0.75f, 0.5f));
        _mainButtons.AddChild(notice);
        return notice;
    }

    private void ShowNotice(string reason)
    {
        _notice.Text = reason;
        _notice.Visible = reason.Length > 0 && _mainButtons.Visible;
    }

    // ---------- Einstellungen ----------

    private void BuildSettingsRows(VBoxContainer list)
    {
        var s = Settings.Instance;
        var t = GameData.Tuning;
        list.AddChild(SliderRow("SET_FOV", Settings.Fov, t.F("player.fov_min_deg"), t.F("player.fov_max_deg"), 1f, "0"));
        list.AddChild(SliderRow("SET_MOUSE", Settings.MouseSens, t.F("player.mouse_sens_min"), t.F("player.mouse_sens_max"), 0.01f, "0.00"));
        list.AddChild(SliderRow("SET_VOLUME", Settings.MasterVolume, 0f, 1f, 0.05f, "0%"));
        list.AddChild(SliderRow("SET_GRASS", Settings.GrassDensity, 0f, 1f, 0.05f, "0%"));
        list.AddChild(ToggleRow("SET_INVERT_Y", Settings.InvertY));
        list.AddChild(ToggleRow("SET_SKIP_INTRO", Settings.SkipIntro));
        list.AddChild(ToggleRow("SET_FULLSCREEN", Settings.Fullscreen));
        list.AddChild(ToggleRow("SET_VSYNC", Settings.VSync));
        list.AddChild(ToggleRow("SET_HAZE", Settings.Haze));

        var language = new OptionButton { AutoTranslateMode = AutoTranslateModeEnum.Disabled };
        string[] codes = { "de", "en" };
        language.AddItem("Deutsch");
        language.AddItem("English");
        language.Selected = Math.Max(0, Array.IndexOf(codes, s.GetString(Settings.Language)));
        language.ItemSelected += index => s.Write(Settings.Language, codes[index]);
        list.AddChild(Row("SET_LANGUAGE", language));
    }

    private static Control SliderRow(string key, string setting, float min, float max, float step, string format)
    {
        var s = Settings.Instance;
        var value = new Label
        {
            CustomMinimumSize = new Vector2(ValueLabelWidth, 0),
            HorizontalAlignment = HorizontalAlignment.Right,
            AutoTranslateMode = AutoTranslateModeEnum.Disabled,
        };
        var slider = new HSlider
        {
            MinValue = min, MaxValue = max, Step = step, Value = s.GetFloat(setting),
            SizeFlagsHorizontal = Control.SizeFlags.ExpandFill,
            SizeFlagsVertical = Control.SizeFlags.ShrinkCenter,
        };
        value.Text = s.GetFloat(setting).ToString(format);
        slider.ValueChanged += v =>
        {
            s.Write(setting, (float)v);
            value.Text = ((float)v).ToString(format);
        };
        var row = Row(key, slider);
        row.AddChild(value);
        return row;
    }

    private static Control ToggleRow(string key, string setting)
    {
        var s = Settings.Instance;
        var box = new CheckButton { ButtonPressed = s.GetBool(setting) };
        box.Toggled += on => s.Write(setting, on);
        return Row(key, box);
    }

    private static HBoxContainer Row(string key, Control control)
    {
        var row = new HBoxContainer();
        row.AddThemeConstantOverride("separation", 14);
        row.AddChild(new Label { Text = key, CustomMinimumSize = new Vector2(RowLabelWidth, 0) });
        row.AddChild(control);
        return row;
    }
}
