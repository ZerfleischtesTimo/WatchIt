using System;
using Godot;
using SmokeSpotters.Net;
using SmokeSpotters.UI;

namespace SmokeSpotters.Core;

/// <summary>
/// Einstieg in ein neues Spiel (docs/plan_intro_freischalten.md): Schwarzblende mit einer Zeile zum Ort, Aufblende am
/// Landeplatz, danach meldet sich die Zentrale ueber Funk in drei kurzen Saetzen (<see cref="RadioCaption"/>). Der Spieler
/// kann sich von Anfang an bewegen; Esc oder die Sprungtaste beenden die Blende und verwerfen die drei Saetze.
/// Nur der Host eines neuen Spiels spielt ihn ab. Wer am ersten Tag spaeter beitritt, bekommt nur die Zeile zum Ort.
/// Nie nach dem Laden, nie headless, nie mit Bot oder in Aufnahmen (<see cref="ShouldPlay"/>), damit kein Test laenger dauert.
/// Haengt sich nicht selbst in die Szene: Der <see cref="QuestService"/> legt ihn als Kind <c>Intro</c> an (gleicher Pfad auf allen Peers).
/// </summary>
public partial class IntroService : Node
{
    /// <summary>Gruppe der drei Einstiegssaetze in der Funk-Schlange (zum Verwerfen beim Ueberspringen).</summary>
    public const string Group = "intro";
    public const string PlaceKey = "INTRO_PLACE", SkipKey = "INTRO_SKIP";

    /// <summary>Die Saetze der Zentrale nach der Aufblende, in dieser Reihenfolge.</summary>
    public static readonly string[] RadioKeys = { "RADIO_INTRO_1", "RADIO_INTRO_2", "RADIO_INTRO_3" };

    /// <summary>Startargumente, mit denen der Einstieg nie laeuft (Tests, Aufnahmen, Spruenge im Auftragsstand).</summary>
    public static readonly string[] BlockingArgs = { "no-intro", "bot", "selftest", "capture", "play", "quit-after", "quest", "tutorial-done", "load" };

    /// <summary>Alle Tuning-Pfade, die der Einstieg liest (Selbsttest).</summary>
    public static readonly string[] TuningPaths =
        { "intro.black_s", "intro.title_fade_s", "intro.fade_s", "intro.radio_delay_s", "intro.title_font_px", "intro.layer", "intro.black_color" };

    private enum Phase { Off, Black, Fade, Wait }

    private Phase _phase = Phase.Off;
    private float _t;
    private bool _withRadio;
    private bool _played;
    private CanvasLayer? _layer;
    private ColorRect _black = null!;
    private Label _title = null!;
    private Label _skip = null!;

    // ------------------------------------------------------------------ Reine Regel (Selbsttest)

    /// <summary>
    /// Laeuft der Einstieg? <paramref name="has"/> fragt Startargumente ab. <c>--intro</c> erzwingt ihn (ausser headless),
    /// sonst: neues Spiel, Einstellung nicht gesetzt, keines der <see cref="BlockingArgs"/>.
    /// </summary>
    public static bool ShouldPlay(bool headless, bool loaded, bool skipSetting, Func<string, bool> has)
    {
        if (headless) return false;
        if (has("intro")) return true;
        if (loaded || skipSetting) return false;
        foreach (var arg in BlockingArgs)
            if (has(arg)) return false;
        return true;
    }

    private static bool Wanted =>
        ShouldPlay(DisplayServer.GetName() == "headless", Save.SaveService.Loaded is not null,
            Settings.Instance.GetBool(Settings.SkipIntro), CmdArgs.Has);

    // ------------------------------------------------------------------ Ablauf

    public override void _Ready()
    {
        SetProcess(false);
        SetProcessInput(false);
        NetSession.Instance.PlayerJoined += OnPlayerJoined;
        if (!NetSession.Instance.IsHost || !Wanted) return;

        _played = true;
        // Die drei Saetze stehen vor dem ersten Auftrag in der Schlange; der Funk schweigt, bis das Bild da ist.
        RadioCaption.Paused = true;
        foreach (var key in RadioKeys) RadioCaption.SayIn(Group, RadioCaption.Dispatch, key);
        Begin(withRadio: true);
        GD.Print("[Einstieg] laeuft");
    }

    public override void _ExitTree() => NetSession.Instance.PlayerJoined -= OnPlayerJoined;

    private void OnPlayerJoined(long peer)
    {
        if (!NetSession.Instance.IsHost || !_played || peer == Multiplayer.GetUniqueId()) return;
        // Nur am ersten Tag stimmt die Zeile («erster Tag der Saison»).
        if (TimeService.Instance.Day == GameData.Tuning.I("time.start_day")) RpcId(peer, MethodName.PlaceLine);
    }

    /// <summary>Nachzuegler am ersten Tag: nur die Schwarzblende mit der Zeile zum Ort, kein Funk.</summary>
    [Rpc(MultiplayerApi.RpcMode.Authority, TransferMode = MultiplayerPeer.TransferModeEnum.Reliable)]
    private void PlaceLine()
    {
        if (_phase != Phase.Off || DisplayServer.GetName() == "headless" || CmdArgs.Has("bot") || CmdArgs.Has("no-intro")) return;
        Begin(withRadio: false);
    }

    private void Begin(bool withRadio)
    {
        var t = GameData.Tuning;
        _withRadio = withRadio;
        _layer = new CanvasLayer { Name = "IntroLayer", Layer = t.I("intro.layer") };
        AddChild(_layer);
        if (HudTheme.FontPx <= 0) HudTheme.Load(t);
        var root = new Control { MouseFilter = Control.MouseFilterEnum.Ignore, Theme = HudTheme.Build() };
        root.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        _layer.AddChild(root);

        _black = new ColorRect { Color = HudTheme.ColorOf(t, "intro.black_color"), MouseFilter = Control.MouseFilterEnum.Ignore };
        _black.SetAnchorsPreset(Control.LayoutPreset.FullRect);
        root.AddChild(_black);

        _title = HudTheme.MakeLabel(root, t.I("intro.title_font_px"));
        _title.Text = Tr(PlaceKey);
        _title.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _title.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.Center, Control.LayoutPresetMode.Minsize);
        _title.GrowHorizontal = Control.GrowDirection.Both;
        _title.GrowVertical = Control.GrowDirection.Both;
        _title.Modulate = new Color(1f, 1f, 1f, 0f);

        _skip = HudTheme.MakeLabel(root, HudTheme.FontSmallPx, HudTheme.InkDim);
        _skip.Text = string.Format(Tr(SkipKey), RadioCaption.KeyName(InputSetup.Jump));
        _skip.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _skip.SetAnchorsAndOffsetsPreset(Control.LayoutPreset.CenterBottom, Control.LayoutPresetMode.Minsize, HudTheme.Margin);
        _skip.GrowHorizontal = Control.GrowDirection.Both;
        _skip.GrowVertical = Control.GrowDirection.Begin;

        _phase = Phase.Black;
        _t = 0f;
        SetProcess(true);
        SetProcessInput(true);
    }

    public override void _Process(double delta)
    {
        var t = GameData.Tuning;
        _t += (float)delta;
        switch (_phase)
        {
            case Phase.Black:
                _title.Modulate = new Color(1f, 1f, 1f, Mathf.Clamp(_t / Mathf.Max(0.01f, t.F("intro.title_fade_s")), 0f, 1f));
                if (_t >= t.F("intro.black_s")) Next(Phase.Fade);
                break;
            case Phase.Fade:
                var a = 1f - Mathf.Clamp(_t / Mathf.Max(0.01f, t.F("intro.fade_s")), 0f, 1f);
                _black.Color = new Color(_black.Color, a);
                _title.Modulate = _skip.Modulate = new Color(1f, 1f, 1f, a);
                if (a <= 0f)
                {
                    RemoveOverlay();
                    Next(Phase.Wait);
                }
                break;
            case Phase.Wait:
                // Kurze Stille nach der Aufblende, dann knackt das Funkgeraet.
                if (!_withRadio || _t >= t.F("intro.radio_delay_s")) Finish();
                break;
        }
    }

    private void Next(Phase phase)
    {
        _phase = phase;
        _t = 0f;
    }

    /// <summary>Esc oder Sprungtaste waehrend der Blende: sofort ins Spiel, die drei Saetze entfallen.</summary>
    public override void _Input(InputEvent e)
    {
        if (_phase is not (Phase.Black or Phase.Fade)) return;
        if (!e.IsActionPressed(InputSetup.Pause) && !e.IsActionPressed(InputSetup.Jump)) return;
        GetViewport().SetInputAsHandled();
        if (_withRadio) RadioCaption.Drop(Group, cutCurrent: true);
        RemoveOverlay();
        Finish();
        GD.Print("[Einstieg] uebersprungen");
    }

    private void RemoveOverlay()
    {
        _layer?.QueueFree();
        _layer = null;
    }

    private void Finish()
    {
        _phase = Phase.Off;
        if (_withRadio) RadioCaption.Paused = false;
        SetProcess(false);
        SetProcessInput(false);
    }
}
