using System;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.UI;

namespace SmokeSpotters.Debug;

/// <summary>
/// Selbsttest fuer den Einstieg (<see cref="IntroService"/>) und die Funk-Einblendungen (<see cref="RadioCaption"/>):
/// Tuning-Pfade, wann der Einstieg laeuft, Lesedauer, Texte in beiden Sprachen, Funksatz und Hinweise je Auftrag.
/// </summary>
public partial class SelfTest
{
    private void TestIntro()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;

        foreach (var path in IntroService.TuningPaths.Concat(RadioCaption.TuningPaths))
            Check(t.Has(path), $"tuning '{path}' vorhanden");
        foreach (var path in new[]
                 {
                     "intro.black_s", "intro.title_fade_s", "intro.fade_s", "intro.caption_min_s", "intro.caption_s_per_char",
                     "intro.caption_fade_s",
                 })
            Check(t.F(path) > 0f, $"tuning '{path}' ist positiv");
        Check(t.F("intro.radio_delay_s") >= 0f && t.F("intro.caption_gap_s") >= 0f, "Pausen im Einstieg sind nicht negativ");
        Check(t.F("intro.title_fade_s") <= t.F("intro.black_s"), "Die Zeile zum Ort steht, bevor die Aufblende beginnt");
        Check(t.F("intro.black_s") + t.F("intro.fade_s") <= 8f, "Schwarzblende und Aufblende dauern zusammen hoechstens 8 s");
        Check(t.I("intro.title_font_px") > 0 && t.I("intro.caption_width_px") > 0 && t.I("intro.caption_bottom_px") > 0, "Masse der Tafel sind positiv");
        Check(t.I("intro.caption_queue_max") >= IntroService.RadioKeys.Length + 2,
            "Die Schlange fasst die Saetze des Einstiegs, den ersten Auftrag und einen Hinweis");
        Check(t.FArr("intro.black_color") is { Length: >= 3 }, "intro.black_color hat drei Werte");
        // Die Blende liegt ueber dem HUD und unter dem Pausenmenue (PauseMenu: Ebene 50).
        Check(t.I("intro.layer") is > 1 and < 50, "Die Blende liegt ueber dem HUD und unter dem Pausenmenue");
        // Die Tafel steht ueber Hotbar und Meldungs-Pille.
        Check(t.I("intro.caption_bottom_px") >= t.I("hud.margin_px") + t.I("hud.slot_px") + 2 * t.I("hud.font_px"),
            "Die Funk-Tafel steht ueber der Hotbar");

        // Wann der Einstieg laeuft (reine Regel)
        Func<string, bool> none = _ => false;
        Func<string, bool> Only(string arg) => a => a == arg;
        Check(IntroService.ShouldPlay(false, false, false, none), "Neues Spiel mit Bild: der Einstieg laeuft");
        Check(!IntroService.ShouldPlay(true, false, false, none) && !IntroService.ShouldPlay(true, false, false, Only("intro")),
            "Headless laeuft er nie, auch nicht erzwungen");
        Check(!IntroService.ShouldPlay(false, true, false, none), "Nach dem Laden laeuft er nicht");
        Check(!IntroService.ShouldPlay(false, false, true, none), "Mit «Einfuehrung ueberspringen» laeuft er nicht");
        foreach (var arg in new[] { "bot", "no-intro", "quit-after", "play", "capture", "quest", "tutorial-done" })
            Check(!IntroService.ShouldPlay(false, false, false, Only(arg)), $"Mit --{arg} laeuft er nicht");
        Check(IntroService.ShouldPlay(false, true, true, a => a is "intro" or "bot"), "--intro erzwingt ihn (fuer Bilder)");
        Check(Settings.Instance.Keys.Contains(Settings.SkipIntro), "Einstellung game/skip_intro gibt es");

        // Lesedauer
        Check(Mathf.IsEqualApprox(RadioCaption.ReadTime(5, 2f, 0.1f), 2f), "Kurzer Satz steht die Mindestzeit");
        Check(Mathf.IsEqualApprox(RadioCaption.ReadTime(100, 2f, 0.1f), 10f), "Langer Satz steht nach Zeichenzahl");
        Check(RadioCaption.Format("[{0}] a · [{1}] b", new object[] { "E", "X" }) == "[E] a · [X] b", "Hinweis setzt die Tasten ein");
        Check(RadioCaption.Format("[{0}] a [{1}]", new object[] { "E" }) == "[{0}] a [{1}]", "Fehlt eine Taste, bleibt der Text roh statt zu werfen");
        Check(RadioCaption.KeyName(InputSetup.Interact) == "E" && RadioCaption.KeyName("gibt_es_nicht") == "?", "Tastenname aus der Belegung");

        // Texte in beiden Sprachen
        void Both(string key, string what)
        {
            foreach (var locale in new[] { "de", "en" })
            {
                var text = TextIn(locale, key);
                Check(text.Length > 0 && text != key, $"{what}: Text {key} vorhanden ({locale})");
            }
        }
        foreach (var key in IntroService.RadioKeys.Concat(new[]
                 {
                     IntroService.PlaceKey, IntroService.SkipKey, RadioCaption.Dispatch, RadioCaption.Hint, "SET_SKIP_INTRO",
                 }))
            Both(key, "Einstieg");
        var longest = t.F("intro.caption_min_s");
        foreach (var key in IntroService.RadioKeys)
            longest = Mathf.Max(longest, RadioCaption.ReadTime(Tr(key).Length, t.F("intro.caption_min_s"), t.F("intro.caption_s_per_char")));
        Check(longest <= 10f, $"Kein Satz des Einstiegs steht laenger als 10 s (laengster {longest:0.0} s)");

        // Jeder Auftrag: Funksatz, optional Abschluss-Satz und Hinweis mit passenden Tasten
        foreach (var q in db.QuestLine.Quests)
        {
            Both(q.Radio, $"Auftrag {q.Id} (radio)");
            if (q.RadioDone is { } done) Both(done, $"Auftrag {q.Id} (radio_done)");
            Check(q.Hint is not null || q.HintActions.Count == 0, $"Auftrag {q.Id}: hint_actions nur mit hint");
            if (q.Hint is not { } hint) continue;
            Both(hint, $"Auftrag {q.Id} (hint)");
            Check(q.HintActions.All(a => InputMap.HasAction(a) && RadioCaption.KeyName(a) != "?"), $"Auftrag {q.Id}: Hinweis-Aktionen sind belegt");
            foreach (var locale in new[] { "de", "en" })
            {
                var text = TextIn(locale, hint);
                var holes = Enumerable.Range(0, 8).Count(i => text.Contains("{" + i + "}"));
                Check(holes == q.HintActions.Count, $"Auftrag {q.Id}: Hinweis hat so viele Platzhalter wie Aktionen ({locale}: {holes}/{q.HintActions.Count})");
            }
        }
        Check(db.QuestLine.Quests.Count(q => q.Hint is not null) <= 10, "Hoechstens zehn Bedienhinweise in der ganzen Reihe");
    }

    /// <summary>Text eines Schluessels in einer bestimmten Sprache (leer = fehlt), unabhaengig von der eingestellten.</summary>
    private static string TextIn(string locale, string key) =>
        TranslationServer.FindTranslations(locale, false).Select(tr => tr.GetMessage(key).ToString()).FirstOrDefault(text => text.Length > 0) ?? "";
}
