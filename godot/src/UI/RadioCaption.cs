using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.UI;

/// <summary>
/// Funk-Einblendung: eine schmale Tafel unten in der Mitte ueber der Hotbar mit Sprecher («Zentrale», «Hinweis») und
/// einem Satz. Saetze kommen in eine Warteschlange und stehen so lange, wie man zum Lesen braucht
/// (<c>intro.caption_*</c>: Mindestzeit, Zeit je Zeichen, Pause dazwischen). Keine Sprachausgabe, kein Ton.
/// Aufruf von ueberall: <see cref="Say"/>. Die Tafel haengt am HUD der Spielszene (<see cref="Attach"/>, ruft der
/// <see cref="QuestService"/>); was vorher gesagt wird, wartet in der Schlange. Rein lokal, nichts geht uebers Netz:
/// Wer allen etwas sagen will, ruft <see cref="Say"/> auf jedem Peer (wie die Ansagen des <see cref="DutyService"/>).
/// </summary>
public partial class RadioCaption : Control
{
    /// <summary>Sprecher (Textschluessel): die Leitstelle und der neutrale Bedienhinweis.</summary>
    public const string Dispatch = "RADIO_SPEAKER_DISPATCH", Hint = "RADIO_SPEAKER_HINT";

    /// <summary>Alle Tuning-Pfade, die die Tafel liest (Selbsttest).</summary>
    public static readonly string[] TuningPaths =
    {
        "intro.caption_width_px", "intro.caption_bottom_px", "intro.caption_min_s", "intro.caption_s_per_char",
        "intro.caption_gap_s", "intro.caption_fade_s", "intro.caption_queue_max",
    };

    private readonly record struct Line(string SpeakerKey, string Text, string Group);

    // Statisch, damit Saetze nicht verloren gehen, die vor dem Einhaengen der Tafel gesagt werden.
    private static readonly List<Line> Queue = new();
    private static RadioCaption? _active;

    /// <summary>Solange wahr, bleibt die Schlange stehen (der Einstieg haelt den Funk zurueck, bis das Bild da ist).</summary>
    public static bool Paused { get; set; }

    /// <summary>Wartende Saetze (ohne den gerade gezeigten); fuer Tests.</summary>
    public static int Waiting => Queue.Count;

    private PanelContainer _panel = null!;
    private Label _speaker = null!;
    private Label _text = null!;
    private float _left, _gap, _alpha;
    private bool _showing;

    // ------------------------------------------------------------------ Aufruf

    /// <summary>
    /// Einen Satz einreihen. <paramref name="textKey"/> wird uebersetzt und mit <paramref name="args"/> formatiert
    /// (Platzhalter {0}, {1} ...). Ist die Schlange voll, faellt der aelteste wartende Satz weg.
    /// </summary>
    public static void Say(string speakerKey, string textKey, params object[] args) => SayIn("", speakerKey, textKey, args);

    /// <summary>Wie <see cref="Say"/>, aber mit Gruppe: <see cref="Drop"/> nimmt alle wartenden Saetze einer Gruppe wieder heraus.</summary>
    public static void SayIn(string group, string speakerKey, string textKey, params object[] args)
    {
        var text = Format(TranslationServer.Translate(textKey), args);
        if (text.Length == 0) return;
        Queue.Add(new Line(speakerKey, text, group));
        var max = Mathf.Max(1, GameData.Tuning.I("intro.caption_queue_max"));
        while (Queue.Count > max) Queue.RemoveAt(0);
        GD.Print($"[Funk] {TranslationServer.Translate(speakerKey)}: {text}");
    }

    /// <summary>Wartende Saetze dieser Gruppe verwerfen; mit <paramref name="cutCurrent"/> blendet auch ein gerade gezeigter aus.</summary>
    public static void Drop(string group, bool cutCurrent = false)
    {
        Queue.RemoveAll(l => l.Group == group);
        if (cutCurrent && _active is { _showing: true } caption && caption._group == group) caption._left = 0f;
    }

    /// <summary>Tafel an das HUD der Spielszene haengen (einmal je Szene; <paramref name="from"/> ist ein Dienst neben dem Knoten <c>Hud</c>).</summary>
    public static void Attach(Node from)
    {
        if (_active is not null && IsInstanceValid(_active)) return;
        _active = new RadioCaption { Name = "RadioCaption" };
        var parent = from.GetNodeOrNull("../Hud") ?? from;
        // Verzoegert: beim Aufbau der Szene ist der Elternknoten noch beschaeftigt, und HudTheme ist erst danach geladen.
        parent.CallDeferred(Node.MethodName.AddChild, _active);
    }

    /// <summary>Name der ersten Taste einer Eingabe-Aktion («E», «Tab»); unbekannt = «?».</summary>
    public static string KeyName(string action) =>
        InputMap.HasAction(action)
            ? InputMap.ActionGetEvents(action).OfType<InputEventKey>().Select(k => OS.GetKeycodeString(k.PhysicalKeycode)).FirstOrDefault() ?? "?"
            : "?";

    /// <summary>Wie lange ein Satz steht: Zeit je Zeichen, mindestens <paramref name="minS"/> (reine Funktion, Selbsttest).</summary>
    public static float ReadTime(int chars, float minS, float perCharS) => Mathf.Max(minS, chars * perCharS);

    /// <summary>Formatiert nur, wenn es Werte gibt; ein Text mit kaputten Platzhaltern bleibt roh stehen statt zu werfen.</summary>
    public static string Format(string text, object[] args)
    {
        if (args.Length == 0) return text;
        try { return string.Format(text, args); }
        catch (System.FormatException) { return text; }
    }

    // ------------------------------------------------------------------ Tafel

    private string _group = "";

    public override void _Ready()
    {
        var t = GameData.Tuning;
        if (HudTheme.FontPx <= 0) HudTheme.Load(t); // ohne HUD (Tests) ist der Stil noch nicht geladen
        MouseFilter = MouseFilterEnum.Ignore;
        Theme = HudTheme.Build();
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);

        var width = t.I("intro.caption_width_px");
        _panel = HudTheme.MakePanel(this, HudTheme.Panel());
        _panel.SetAnchorsPreset(LayoutPreset.TopLeft);
        _panel.CustomMinimumSize = new Vector2(width, 0);
        _panel.Visible = false;

        var col = HudTheme.MakeColumn(_panel, HudTheme.Gap / 4);
        _speaker = HudTheme.MakeLabel(col, HudTheme.FontSmallPx, HudTheme.Accent);
        _speaker.HorizontalAlignment = HorizontalAlignment.Left;
        _speaker.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _speaker.Uppercase = true;
        _text = HudTheme.MakeLabel(col, HudTheme.FontPx);
        _text.HorizontalAlignment = HorizontalAlignment.Left;
        _text.AutoTranslateMode = AutoTranslateModeEnum.Disabled;
        _text.AutowrapMode = TextServer.AutowrapMode.WordSmart;
        _text.CustomMinimumSize = new Vector2(width - 2 * HudTheme.Pad, 0);
    }

    public override void _ExitTree()
    {
        if (_active != this) return;
        _active = null;
        Queue.Clear();
        Paused = false;
    }

    public override void _Process(double delta)
    {
        var t = GameData.Tuning;
        var dt = (float)delta;
        var fade = Mathf.Max(0.01f, t.F("intro.caption_fade_s"));

        if (_showing)
        {
            _left -= dt;
            if (_left <= 0f)
            {
                _showing = false;
                _gap = t.F("intro.caption_gap_s");
            }
        }
        else if (_gap > 0f) _gap -= dt;
        else if (!Paused && Queue.Count > 0 && _alpha <= 0f)
        {
            var line = Queue[0];
            Queue.RemoveAt(0);
            _group = line.Group;
            _speaker.Text = Tr(line.SpeakerKey);
            _speaker.AddThemeColorOverride("font_color", line.SpeakerKey == Hint ? HudTheme.InkDim : HudTheme.Accent);
            _text.Text = line.Text;
            _left = ReadTime(line.Text.Length, t.F("intro.caption_min_s"), t.F("intro.caption_s_per_char"));
            _showing = true;
        }

        // Direkt unter dem CanvasLayer des HUD richtet sich die Flaeche nicht von selbst nach dem Bild.
        var view = GetViewportRect().Size;
        if (Size != view) { Position = Vector2.Zero; Size = view; }
        // Lage von Hand: unten Mitte, mit Abstand caption_bottom_px; die Hoehe folgt dem Text (auch wieder kleiner).
        var min = _panel.GetCombinedMinimumSize();
        _panel.Size = min;
        _panel.Position = new Vector2((view.X - min.X) / 2f, view.Y - t.I("intro.caption_bottom_px") - min.Y);
        _alpha = Mathf.MoveToward(_alpha, _showing ? 1f : 0f, dt / fade);
        // Unter einem offenen Inventar oder ueber der Bauplan-Hilfe stoert die Tafel: so lange ausblenden, der Satz laeuft weiter.
        _panel.Visible = _alpha > 0f && !Hud.InventoryOpen && Build.BuildService.Current?.Placing != true
                         && Build.CraftService.Current?.MenuOpen != true && Items.OrderService.Current?.MenuOpen != true;
        _panel.Modulate = new Color(1f, 1f, 1f, _alpha);
    }
}
