using System;
using System.Collections.Generic;
using Godot;

namespace SmokeSpotters.Core;

/// <summary>
/// Autoload. Persistente Einstellungen in <c>user://settings.cfg</c> und die Standard-Tastenbelegung (GDD Kap. 08).
/// Standardwerte, die Spielgefuehl betreffen (FOV, Maus), kommen aus <c>tuning.json</c>.
/// </summary>
public partial class Settings : Node
{
    public const string Path = "user://settings.cfg";
    public const string DefaultPlayerName = "Ranger";

    public const string Fullscreen = "video/fullscreen";
    public const string VSync = "video/vsync";
    public const string Fov = "video/fov_deg";
    /// <summary>Volumetrischer Dunst (kostet Grafikleistung); aus = nur der einfache Tiefen-Nebel.</summary>
    public const string Haze = "video/haze";
    /// <summary>Dichte des Grases um die Kamera, 0 (aus) bis 1 (voll). Siehe <c>World.GrassField</c>.</summary>
    public const string GrassDensity = "video/grass_density";
    public const string MasterVolume = "audio/master";
    public const string MouseSens = "input/mouse_sens_deg_per_px";
    public const string InvertY = "input/invert_y";
    public const string Language = "game/language";
    /// <summary>Einfuehrung ueberspringen: kein Einstieg (<see cref="IntroService"/>), ein neues Spiel beginnt hinter den Einfuehrungs-Auftraegen.</summary>
    public const string SkipIntro = "game/skip_intro";
    public const string PlayerName = "net/player_name";
    public const string LastAddress = "net/last_address";
    public const string LobbyName = "net/lobby_name";
    public const string LobbyVisibility = "net/lobby_visibility";

    public static Settings Instance { get; private set; } = null!;

    /// <summary>Feuert mit dem Schluessel der geaenderten Einstellung.</summary>
    public event Action<string>? Changed;

    private readonly ConfigFile _file = new();
    private readonly Dictionary<string, Variant> _defaults = new();
    private string _path = Path;

    public override void _EnterTree()
    {
        Instance = this;
        var t = GameData.Tuning;
        _defaults[Fullscreen] = false;
        _defaults[VSync] = true;
        _defaults[Haze] = true;
        _defaults[GrassDensity] = 1.0f;
        _defaults[Fov] = t.F("player.fov_deg");
        _defaults[MasterVolume] = 1.0f;
        _defaults[MouseSens] = t.F("player.mouse_sens_deg_per_px");
        _defaults[InvertY] = false;
        _defaults[Language] = "de";
        _defaults[SkipIntro] = false;
        _defaults[PlayerName] = DefaultPlayerName;
        _defaults[LastAddress] = "127.0.0.1";
        _defaults[LobbyName] = "";
        _defaults[LobbyVisibility] = "public";

        // Eigene Datei pro Instanz, damit Host und Client auf einem Rechner sich nicht ueberschreiben.
        if (CmdArgs.Has("settings")) _path = CmdArgs.Get("settings");
        var err = _file.Load(_path);
        if (err != Error.Ok && err != Error.FileNotFound)
            GD.PushWarning($"[Settings] {_path} nicht lesbar ({err}), Standardwerte aktiv");

        InputSetup.RegisterDefaults();
        Apply();
    }

    public IEnumerable<string> Keys => _defaults.Keys;

    public Variant Read(string key)
    {
        var (section, name) = Split(key);
        return _file.GetValue(section, name, Default(key));
    }

    public float GetFloat(string key) => Read(key).AsSingle();
    public bool GetBool(string key) => Read(key).AsBool();
    public string GetString(string key) => Read(key).AsString();

    public void Write(string key, Variant value)
    {
        var (section, name) = Split(key);
        if (key == Fov) value = ClampTuning(value, "player.fov_min_deg", "player.fov_max_deg");
        if (key == MouseSens) value = ClampTuning(value, "player.mouse_sens_min", "player.mouse_sens_max");
        if (key == MasterVolume) value = Mathf.Clamp(value.AsSingle(), 0f, 1f);
        if (key == GrassDensity) value = Mathf.Clamp(value.AsSingle(), 0f, 1f);
        _file.SetValue(section, name, value);
        Save();
        Apply();
        Changed?.Invoke(key);
    }

    /// <summary>Setzt einen Wert aus Text (Dev-Konsole). Der Typ folgt dem Standardwert.</summary>
    public bool TrySetFromText(string key, string text)
    {
        if (!_defaults.TryGetValue(key, out var def)) return false;
        switch (def.VariantType)
        {
            case Variant.Type.Bool:
                Write(key, text is "1" or "true" or "an" or "on");
                return true;
            case Variant.Type.Float:
                if (!text.IsValidFloat()) return false;
                Write(key, text.ToFloat());
                return true;
            default:
                Write(key, text);
                return true;
        }
    }

    private void Save()
    {
        var err = _file.Save(_path);
        if (err != Error.Ok) GD.PushError($"[Settings] Speichern nach {_path} fehlgeschlagen: {err}");
    }

    private void Apply()
    {
        if (DisplayServer.GetName() != "headless")
        {
            var wantFull = GetBool(Fullscreen);
            var isFull = DisplayServer.WindowGetMode() == DisplayServer.WindowMode.Fullscreen;
            if (wantFull != isFull)
                DisplayServer.WindowSetMode(wantFull ? DisplayServer.WindowMode.Fullscreen : DisplayServer.WindowMode.Windowed);
            DisplayServer.WindowSetVsyncMode(GetBool(VSync) ? DisplayServer.VSyncMode.Enabled : DisplayServer.VSyncMode.Disabled);
        }
        AudioServer.SetBusVolumeDb(0, Mathf.LinearToDb(Mathf.Max(GetFloat(MasterVolume), 0.0001f)));
        TranslationServer.SetLocale(GetString(Language));
    }

    private Variant Default(string key) =>
        _defaults.TryGetValue(key, out var v) ? v : throw new KeyNotFoundException($"Unbekannte Einstellung '{key}'");

    private static Variant ClampTuning(Variant value, string minPath, string maxPath) =>
        Mathf.Clamp(value.AsSingle(), GameData.Tuning.F(minPath), GameData.Tuning.F(maxPath));

    private static (string Section, string Name) Split(string key)
    {
        var i = key.IndexOf('/');
        return (key[..i], key[(i + 1)..]);
    }
}
