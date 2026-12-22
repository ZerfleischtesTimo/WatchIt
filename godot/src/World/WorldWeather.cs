using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;

namespace SmokeSpotters.World;

/// <summary>
/// Tageswetter fuer alle Peers. Es folgt allein aus Spieltag und <c>fire.danger_seed</c> (dieselbe Markov-Kette wie die
/// Gefahrenstufe, <see cref="FireRules.WeatherOf"/>), braucht darum keinen Abgleich und keinen Spielstand.
/// Nach Mitternacht geht das Wetter des Vortags ueber <c>weather_look.blend_h</c> Stunden in das neue ueber.
/// Dev/Test: <c>--weather=&lt;id&gt;</c> setzt das Wetter fuer alle Tage fest.
/// </summary>
public static class WorldWeather
{
    private static DangerTable? _table;

    /// <summary>Per Konsole festgelegtes Wetter (leer = nach Kalender).</summary>
    public static string Forced { get; set; } = "";

    private static DangerTable Table => _table ??= DangerTable.From(GameData.Db.World.Weather);

    /// <summary>Wetter des Tages (Kennung aus <c>world.json → weather.types</c>).</summary>
    public static string On(int day)
    {
        if (Forced.Length > 0) return Forced;
        if (OS.IsDebugBuild() && CmdArgs.Has("weather") && GameData.Tuning.Has($"weather_look.types.{CmdArgs.Get("weather")}"))
            return CmdArgs.Get("weather");
        return FireRules.WeatherOf(Table, Mathf.Max(day, 1), GameData.Tuning.I("fire.danger_seed"));
    }

    /// <summary>Gefahrenstufe eines Tages nach der Regel (fuer die Vorhersage; ohne die Dev-Festlegung <c>--danger</c>).</summary>
    public static int DangerOn(int day) =>
        FireRules.DangerOf(GameData.Tuning, Table, Mathf.Max(day, 1), GameData.Tuning.I("fire.danger_seed"));

    /// <summary>Wetter jetzt als Mischung: (Vortag, heute, Anteil heute 0..1).</summary>
    public static (string From, string To, float T) Now(int day, float hour)
    {
        var blend = GameData.Tuning.F("weather_look.blend_h");
        var today = On(day);
        if (day <= 1 || blend <= 0f || hour >= blend) return (today, today, 1f);
        return (On(day - 1), today, Mathf.SmoothStep(0f, 1f, hour / blend));
    }

    /// <summary>Wetterbericht der Wetterstation: heute und morgen, je Wetter und Gefahrenstufe.</summary>
    public static string ForecastText(int day) => string.Format(TranslationServer.Translate("FORECAST_TEXT"),
        TranslationServer.Translate(Key(On(day))), TranslationServer.Translate(FireSystem.DangerKey(DangerOn(day))),
        TranslationServer.Translate(Key(On(day + 1))), TranslationServer.Translate(FireSystem.DangerKey(DangerOn(day + 1))));

    /// <summary>
    /// Naesse des Bodens 0..1: Mischung wie <see cref="Now"/> aus <c>weather_look.types.*.wet</c>, dazu trocknet die
    /// Naesse des Vortags erst bis <c>weather_look.dry_h</c> Uhr ab (Regen am Abend laesst den Morgen nass).
    /// </summary>
    public static float Wetness(int day, float hour)
    {
        var t = GameData.Tuning;
        float Of(string w) => t.F($"weather_look.types.{w}.wet");
        var (from, to, mix) = Now(day, hour);
        var now = Mathf.Lerp(Of(from), Of(to), mix);
        if (day <= 1) return now;
        var tail = Of(On(day - 1)) * Mathf.Clamp(1f - hour / Mathf.Max(t.F("weather_look.dry_h"), 0.01f), 0f, 1f);
        return Mathf.Max(now, tail);
    }

    /// <summary>Textschluessel eines Wetters (WEATHER_clear …).</summary>
    public static string Key(string weather) => $"WEATHER_{weather}";
}
