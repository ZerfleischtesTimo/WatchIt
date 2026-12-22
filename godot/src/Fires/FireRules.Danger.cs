using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using SmokeSpotters.Core;

namespace SmokeSpotters.Fires;

/// <summary>
/// Gefahrenstufe des Tages aus <c>world.json → weather</c>: Grundwert des Tagesbands plus Wetter-Zuschlag, geklemmt.
/// Dieselbe Regel wie <c>risk_for</c> in <c>tools/balancing/sim.py</c>; das Tageswetter folgt derselben Markov-Kette.
/// </summary>
public sealed class DangerTable
{
    public readonly record struct Band(int FromDay, int ToDay, int Base);

    public required IReadOnlyList<Band> Bands { get; init; }
    public required IReadOnlyDictionary<string, int> RiskMod { get; init; }
    /// <summary>Wetter heute → (Wetter morgen, Wahrscheinlichkeit), in der Reihenfolge der Datei.</summary>
    public required IReadOnlyDictionary<string, (string To, float P)[]> Transition { get; init; }
    /// <summary>Wetter am ersten Tag: der erste Eintrag von <c>weather.types</c>.</summary>
    public required string StartWeather { get; init; }

    public static DangerTable From(JsonElement weather) => new()
    {
        Bands = weather.GetProperty("risk_by_day_band").EnumerateArray()
            .Select(b => new Band(b.GetProperty("from_day").GetInt32(), b.GetProperty("to_day").GetInt32(), b.GetProperty("base").GetInt32())).ToList(),
        RiskMod = weather.GetProperty("risk_mod").EnumerateObject().ToDictionary(p => p.Name, p => p.Value.GetInt32()),
        Transition = weather.GetProperty("transition").EnumerateObject().ToDictionary(p => p.Name,
            p => p.Value.EnumerateObject().Select(q => (q.Name, q.Value.GetSingle())).ToArray()),
        StartWeather = weather.GetProperty("types")[0].GetString() ?? "",
    };
}

public static partial class FireRules
{
    /// <summary>Niedrigste Gefahrenstufe; die hoechste ist die Laenge von <c>fire.risk_mult</c>.</summary>
    public const int DangerMin = 1;

    public static int DangerMax(Tuning t) => t.Count("fire.risk_mult");

    /// <summary>Grundwert des Tagesbands; ohne passendes Band <c>fire.risk_default</c>.</summary>
    public static int BandBase(Tuning t, DangerTable table, int day)
    {
        foreach (var b in table.Bands)
            if (day >= b.FromDay && day <= b.ToDay) return b.Base;
        return t.I("fire.risk_default");
    }

    /// <summary>Gleichverteilte Zahl in [0, 1), fest fuer Startwert und Tag (SplitMix64).</summary>
    public static float DayRoll(int seed, int day)
    {
        unchecked
        {
            var z = (ulong)(uint)seed * 0x9E3779B97F4A7C15UL + (ulong)(uint)day * 0xBF58476D1CE4E5B9UL + 0x94D049BB133111EBUL;
            z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9UL;
            z = (z ^ (z >> 27)) * 0x94D049BB133111EBUL;
            z ^= z >> 31;
            return (z >> 40) / (float)(1 << 24);
        }
    }

    /// <summary>Wetter des Tages: Tag 1 ist das Startwetter, danach je Tag ein Schritt der Markov-Kette.</summary>
    public static string WeatherOf(DangerTable table, int day, int seed)
    {
        var weather = table.StartWeather;
        for (var d = 2; d <= day; d++)
        {
            if (!table.Transition.TryGetValue(weather, out var next) || next.Length == 0) break;
            var roll = DayRoll(seed, d) * next.Sum(n => n.P);
            var pick = next[^1].To;
            foreach (var (to, p) in next)
            {
                roll -= p;
                if (roll >= 0f) continue;
                pick = to;
                break;
            }
            weather = pick;
        }
        return weather;
    }

    /// <summary>Gefahrenstufe des Tages: Band-Grundwert + Wetter-Zuschlag, geklemmt auf 1..Anzahl Stufen.</summary>
    public static int DangerOf(Tuning t, DangerTable table, int day, int seed) =>
        Math.Clamp(BandBase(t, table, day) + table.RiskMod.GetValueOrDefault(WeatherOf(table, day, seed)), DangerMin, DangerMax(t));

    /// <summary>
    /// Braende pro Spielstunde, wie die Sim wuerfelt: 0 in der Schonfrist (<c>fire.no_fire_before_day</c>) und solange
    /// <c>fire.max_concurrent</c> Braende offen sind, sonst Grundrate der Phase × Gefahrenstufe × Coop-Zuschlag.
    /// </summary>
    public static float SpawnChancePerHour(Tuning t, int day, string phase, int danger, int players, int openFires) =>
        day < t.I("fire.no_fire_before_day") || openFires >= t.I("fire.max_concurrent") ? 0f : SpawnRatePerHour(t, phase, danger, players);

    /// <summary>Wetter-Faktor auf die Brandrate: nachts bei Gewitter mehr Braende (Blitzschlag, <c>fire.storm_night</c>), sonst 1.</summary>
    public static float WeatherRateMult(Tuning t, string weather, float hour)
    {
        if (weather != t.S("fire.storm_night.weather")) return 1f;
        var from = t.F("fire.storm_night.from_hour");
        var span = Godot.Mathf.PosMod(t.F("fire.storm_night.to_hour") - from, 24f);
        return Godot.Mathf.PosMod(hour - from, 24f) < span ? t.F("fire.storm_night.mult") : 1f;
    }

    /// <summary>Erwartete Braende eines ganzen Tages ohne Obergrenze und Mindestabstand (Summe ueber die Phasen).</summary>
    public static float ExpectedFiresPerDay(Tuning t, int day, int danger, int players)
    {
        var sum = 0f;
        var count = t.Count("time.phases");
        for (var i = 0; i < count; i++)
            sum += (t.F($"time.phases.{i}.to_hour") - t.F($"time.phases.{i}.from_hour")) *
                   SpawnChancePerHour(t, day, t.S($"time.phases.{i}.id"), danger, players, 0);
        return sum;
    }
}
