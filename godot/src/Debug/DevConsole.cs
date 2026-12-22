using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Net;

namespace SmokeSpotters.Debug;

/// <summary>
/// Autoload (Debug-Builds, im Release nur mit <c>debug.console_in_release</c>). Dev-Konsole auf F1, Hot-Reload der Daten auf F5 (Tasten aus tuning.json).
/// Andere Systeme melden eigene Befehle mit <see cref="Register"/> an; die Befehle fuers Testen im Spiel stehen in
/// <see cref="AdminCommands"/>. Haengt ausserdem das <see cref="AdminPanel"/> (F2) an, das dieselben Befehle ueber Knoepfe aufruft.
/// </summary>
public partial class DevConsole : CanvasLayer
{
    private const int MaxHistory = 50;
    private const int ConsoleLayer = 100;

    public static DevConsole Instance { get; private set; } = null!;

    private sealed record Command(string Usage, string Help, Func<string[], string> Run);

    private readonly SortedDictionary<string, Command> _commands = new();
    private readonly List<string> _history = new();
    private int _historyIndex;
    private Control _panel = null!;
    private RichTextLabel _output = null!;
    private LineEdit _input = null!;
    private Input.MouseModeEnum _mouseBefore;

    public bool IsOpen => _panel.Visible;

    public override void _EnterTree() => Instance = this;

    public override void _Ready()
    {
        Layer = ConsoleLayer;
        ProcessMode = ProcessModeEnum.Always;
        BuildUi();
        RegisterBuiltins();
        AdminCommands.Register(this);
        // Vor dem Release bleiben Konsole und Admin-Panel auch im normalen Build an (debug.console_in_release), damit der User sie zum Testen hat.
        if (AdminPanel.Enabled) AddChild(new AdminPanel { Name = "AdminPanel" });
        else SetProcessInput(false);
    }

    /// <summary>Meldet einen Befehl an. <paramref name="run"/> bekommt die Argumente und gibt den Ausgabetext zurueck.</summary>
    public void Register(string name, string usage, string help, Func<string[], string> run) =>
        _commands[name] = new Command(usage, help, run);

    /// <summary>Fuehrt eine Befehlszeile aus und gibt die Ausgabe zurueck (auch fuer Tests).</summary>
    public string Execute(string line)
    {
        var parts = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length == 0) return "";
        if (!_commands.TryGetValue(parts[0].ToLowerInvariant(), out var cmd))
            return $"Unbekannter Befehl '{parts[0]}'. 'help' zeigt alle Befehle.";
        try
        {
            return cmd.Run(parts[1..]);
        }
        catch (Exception e)
        {
            return $"Fehler: {e.Message}";
        }
    }

    public override void _Input(InputEvent e)
    {
        if (e.IsActionPressed(InputSetup.Console))
        {
            Toggle();
            GetViewport().SetInputAsHandled();
        }
        else if (e.IsActionPressed(InputSetup.ReloadTuning))
        {
            Print(Execute("reload"));
            GetViewport().SetInputAsHandled();
        }
        else if (IsOpen && e is InputEventKey { Pressed: true } key)
        {
            if (key.Keycode == Key.Up) StepHistory(-1);
            else if (key.Keycode == Key.Down) StepHistory(1);
            else if (key.Keycode == Key.Escape) Toggle();
            else return;
            GetViewport().SetInputAsHandled();
        }
    }

    private void Toggle()
    {
        _panel.Visible = !_panel.Visible;
        if (_panel.Visible)
        {
            _mouseBefore = Input.MouseMode;
            Input.MouseMode = Input.MouseModeEnum.Visible;
            _input.GrabFocus();
        }
        else
        {
            _input.ReleaseFocus();
            Input.MouseMode = _mouseBefore;
        }
    }

    private void Submit(string line)
    {
        _input.Clear();
        line = line.StripEdges();
        if (line.Length == 0) return;
        _history.Remove(line);
        _history.Add(line);
        if (_history.Count > MaxHistory) _history.RemoveAt(0);
        _historyIndex = _history.Count;
        Print("> " + line);
        Print(Execute(line));
    }

    private void StepHistory(int step)
    {
        if (_history.Count == 0) return;
        _historyIndex = Mathf.Clamp(_historyIndex + step, 0, _history.Count);
        _input.Text = _historyIndex < _history.Count ? _history[_historyIndex] : "";
        _input.CaretColumn = _input.Text.Length;
    }

    private void Print(string text)
    {
        if (text.Length == 0) return;
        _output.AppendText(text + "\n");
        GD.Print("[Konsole] " + text);
    }

    private void BuildUi()
    {
        _panel = new PanelContainer { Visible = false };
        _panel.SetAnchorsPreset(Control.LayoutPreset.TopWide);
        _panel.AnchorBottom = 0.45f;
        var style = new StyleBoxFlat { BgColor = new Color(0.1f, 0.08f, 0.07f, 0.92f) };
        style.SetContentMarginAll(12);
        _panel.AddThemeStyleboxOverride("panel", style);
        AddChild(_panel);

        var box = new VBoxContainer();
        _panel.AddChild(box);

        var mono = new SystemFont { FontNames = new[] { "Consolas", "DejaVu Sans Mono", "monospace" } };
        _output = new RichTextLabel
        {
            SizeFlagsVertical = Control.SizeFlags.ExpandFill,
            ScrollFollowing = true,
            SelectionEnabled = true,
            FocusMode = Control.FocusModeEnum.None,
        };
        _output.AddThemeFontOverride("normal_font", mono);
        _output.AddThemeFontSizeOverride("normal_font_size", 15);
        box.AddChild(_output);

        _input = new LineEdit { PlaceholderText = $"Befehl (help) · {KeysLine()}", KeepEditingOnTextSubmit = true };
        _input.AddThemeFontOverride("font", mono);
        _input.AddThemeFontSizeOverride("font_size", 15);
        _input.TextSubmitted += Submit;
        box.AddChild(_input);
    }

    /// <summary>«F1 Konsole · F2 Admin» mit den wirklich belegten Tasten.</summary>
    public static string KeysLine() =>
        $"{Build.BuildService.KeyName(InputSetup.Console)} Konsole · {Build.BuildService.KeyName(InputSetup.Admin)} Admin";

    /// <summary>Kennt die Konsole diesen Befehl? (Selbsttest, Admin-Panel)</summary>
    public bool Has(string name) => _commands.ContainsKey(name);

    private void RegisterBuiltins()
    {
        Register("help", "help", "Zeigt alle Befehle",
            _ => KeysLine() + "\n" + string.Join("\n", _commands.Values.Select(c => $"{c.Usage,-28} {c.Help}")));

        Register("clear", "clear", "Leert die Ausgabe", _ =>
        {
            _output.Clear();
            return "";
        });

        Register("quit", "quit", "Beendet das Spiel", _ =>
        {
            GetTree().Quit();
            return "";
        });

        Register("unlock", "unlock [id|all]", "Baumenue: Sperren zeigen oder freigeben (Moebel, Bauteil, Katalogposten, Fundstueck; nur Host)",
            Build.UnlockService.ConsoleCommand);
        Register("build", "build", "Zeigt Build und Datenquelle",
            _ => $"Build {BuildInfo.Build} · Daten aus {GameData.DataSource} · Godot {Engine.GetVersionInfo()["string"]}");

        Register("reload", "reload", "Liest data/*.json neu (wie F5)", _ =>
        {
            GameData.Instance.Reload(out var message);
            return message;
        });

        Register("tuning", "tuning [pfad]", "Zeigt einen Wert oder die Schluessel unter einem Pfad", args =>
        {
            var path = args.Length > 0 ? args[0] : "";
            var keys = GameData.Tuning.Keys(path).ToList();
            return keys.Count > 0 ? string.Join("  ", keys) : GameData.Tuning.Raw(path);
        });

        Register("data", "data", "Zaehlt die geladenen Datensaetze", _ =>
        {
            var db = GameData.Db;
            return $"Bauteile {db.BuildParts.Parts.Count} · Moebel {db.FurnitureData.Furniture.Count} · " +
                   $"Materialien {db.Materials.Materials.Count} · Werkzeuge {db.Equipment.Tools.Count} · " +
                   $"Brandstufen {db.Fires.Stages.Count} · Raenge {db.Progression.Ranks.Count} · " +
                   $"Auftraege {db.Progression.Quests.Count} · POIs {db.World.Pois.Count}";
        });

        Register("set", "set [schluessel wert]", "Zeigt oder aendert Einstellungen", args =>
        {
            var s = Settings.Instance;
            if (args.Length == 0) return string.Join("\n", s.Keys.Select(k => $"{k} = {s.Read(k)}"));
            if (args.Length < 2) return "Aufruf: set <schluessel> <wert>";
            return s.TrySetFromText(args[0], args[1])
                ? $"{args[0]} = {s.Read(args[0])}"
                : $"'{args[0]}' ist unbekannt oder '{args[1]}' passt nicht zum Typ";
        });

        Register("time", "time [stunde]", "Zeigt die Spielzeit oder setzt die Uhrzeit (Host), z. B. time 18.5", args =>
        {
            var time = TimeService.Instance;
            if (!time.Running) return "Keine laufende Sitzung";
            if (args.Length > 0)
            {
                if (!NetSession.Instance.IsHost) return "Nur der Host stellt die Uhr";
                if (!args[0].IsValidFloat()) return "Aufruf: time <stunde 0-24>";
                time.SetHour(args[0].ToFloat());
            }
            return $"Tag {time.Day}, {time.ClockText}, Phase {time.Phase}, Tempo x{time.TimeScale:0.#}";
        });

        Register("timescale", "timescale <faktor>", "Zeitraffer fuer die Spielzeit (Host), 1 = normal", args =>
        {
            if (!NetSession.Instance.IsHost) return "Nur der Host stellt das Tempo";
            if (args.Length == 0 || !args[0].IsValidFloat()) return "Aufruf: timescale <faktor>";
            var scale = Mathf.Clamp(args[0].ToFloat(), 0f, GameData.Tuning.F("debug.max_time_scale"));
            TimeService.Instance.SetTimeScale(scale);
            return $"Tempo x{scale:0.#}";
        });

        Register("solo", "solo", "Startet ein Solo-Spiel", _ =>
        {
            NetSession.Instance.StartSolo();
            return "Solo-Spiel wird gestartet";
        });

        Register("host", "host", "Oeffnet eine ENet-Sitzung (Dev)", _ =>
        {
            NetSession.Instance.HostGame(NetSession.DevTransport());
            return "Host wird gestartet";
        });

        Register("join", "join [adresse]", "Tritt einer ENet-Sitzung bei (Standard 127.0.0.1)", args =>
        {
            var address = args.Length > 0 ? args[0] : "127.0.0.1";
            NetSession.Instance.JoinGame(NetSession.DevTransport(), address);
            return $"Verbinde zu {address}";
        });

        Register("leave", "leave", "Beendet die Sitzung, zurueck ins Menue", _ =>
        {
            NetSession.Instance.Leave();
            return "Sitzung beendet";
        });

        Register("players", "players", "Listet die Spieler der Sitzung (nur Host)", _ =>
        {
            var s = NetSession.Instance;
            if (!s.InSession) return "Keine Sitzung";
            if (!s.IsHost) return "Nur der Host kennt die Spielerliste";
            return string.Join("\n", s.Players.Select(p => $"{p.Key}  {p.Value}"));
        });
    }
}
