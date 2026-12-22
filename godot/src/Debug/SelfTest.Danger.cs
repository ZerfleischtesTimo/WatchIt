using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer die Gefahrenstufe des Tages (<see cref="FireRules.DangerOf"/>) und die Brandrate daraus.</summary>
public partial class SelfTest
{
    /// <summary>Braende je Saison laut docs/balancing/sim_report.md, solo_careful: gemeldet 40.4 + Patrouille 25.4 + Waldbraende 4.2.</summary>
    private const float SimFiresPerSeason = 70f;
    /// <summary>Erlaubte Abweichung des Erwartungswerts vom Sim-Report (gleiche Groessenordnung, nicht gleiche Zahl).</summary>
    private const float SimFiresTolerance = 0.3f;
    private const int DangerSeedsTested = 40;

    private void TestDanger()
    {
        var t = GameData.Tuning;
        foreach (var path in new[] { "fire.danger_seed", "fire.risk_default", "fire.no_fire_before_day", "fire.max_concurrent", "time.season_days" })
            Check(t.Has(path) && t.I(path) > 0, $"tuning '{path}' vorhanden und positiv");
        Check(t.Has("fire.risk_mult") && t.Has("fire.coop_rate_per_extra_player") && t.Has("fire.min_spawn_gap_s"), "tuning fire.risk_mult, Coop-Zuschlag und Mindestabstand vorhanden");

        var table = DangerTable.From(GameData.Db.World.Weather);
        var max = FireRules.DangerMax(t);
        var seed = t.I("fire.danger_seed");
        var season = t.I("time.season_days");
        var mult = t.FArr("fire.risk_mult");
        Check(max == mult.Length && max > FireRules.DangerMin, "Es gibt mehrere Gefahrenstufen");
        Check(mult.Zip(mult.Skip(1), (a, b) => a < b).All(ok => ok), "fire.risk_mult steigt mit der Stufe");
        Check(table.Bands.Count > 0 && table.Bands.All(b => b.FromDay <= b.ToDay && b.Base >= FireRules.DangerMin && b.Base <= max), "Tagesbaender haben gueltige Grundwerte");
        Check(Enumerable.Range(1, season).All(d => table.Bands.Count(b => d >= b.FromDay && d <= b.ToDay) == 1), "Jeder Tag der Saison liegt in genau einem Band");
        Check(table.Transition.ContainsKey(table.StartWeather) && table.Transition.Values.All(n => Mathf.IsEqualApprox(n.Sum(x => x.P), 1f)),
            "Wetter-Uebergaenge summieren sich zu 1");
        Check(table.Transition.Keys.Concat(table.Transition.Values.SelectMany(n => n.Select(x => x.To))).All(table.RiskMod.ContainsKey), "Jedes Wetter hat einen Gefahren-Zuschlag");

        // Stufe des Tages: fest fuer Tag und Startwert, im Bereich, Tag 1 = Band-Grundwert + Startwetter
        var days = Enumerable.Range(1, season).ToArray();
        Check(days.All(d => FireRules.DangerOf(t, table, d, seed) is var k && k >= FireRules.DangerMin && k <= max), "Stufe liegt an jedem Tag im Bereich");
        Check(days.All(d => FireRules.DangerOf(t, table, d, seed) == FireRules.DangerOf(t, table, d, seed)), "Gleicher Tag, gleicher Startwert: gleiche Stufe");
        Check(FireRules.DangerOf(t, table, 1, seed) == System.Math.Clamp(FireRules.BandBase(t, table, 1) + table.RiskMod[table.StartWeather], FireRules.DangerMin, max),
            "Tag 1 hat das Startwetter");
        Check(days.Select(d => FireRules.DangerOf(t, table, d, seed)).Distinct().Count() >= 3, "Die Saison hat mindestens drei verschiedene Stufen");
        Check(days.Select(d => FireRules.WeatherOf(table, d, seed)).Distinct().Count() >= 2, "Das Wetter wechselt ueber die Saison");
        Check(FireRules.BandBase(t, table, int.MaxValue) == t.I("fire.risk_default"), "Ohne Band gilt fire.risk_default");
        var rolls = Enumerable.Range(1, 1000).Select(d => FireRules.DayRoll(seed, d)).ToArray();
        Check(rolls.All(r => r >= 0f && r < 1f) && Mathf.Abs(rolls.Average() - 0.5f) < 0.05f, "Tageswurf liegt in [0, 1) und ist gleichverteilt");

        // Rate: Schonfrist und Obergrenze geben 0, hoehere Stufe und mehr Spieler geben mehr
        var open = t.I("fire.no_fire_before_day");
        var cap = t.I("fire.max_concurrent");
        var phases = Enumerable.Range(0, t.Count("time.phases")).Select(i => t.S($"time.phases.{i}.id")).ToArray();
        Check(phases.All(p => Enumerable.Range(FireRules.DangerMin, max).All(k => FireRules.SpawnChancePerHour(t, open - 1, p, k, 4, 0) == 0f)),
            "In der Schonfrist entsteht kein Brand");
        Check(phases.All(p => FireRules.SpawnChancePerHour(t, open, p, max, 1, cap) == 0f && FireRules.SpawnChancePerHour(t, open, p, max, 1, cap - 1) > 0f),
            "Bei voller Obergrenze entsteht kein Brand, darunter schon");
        Check(phases.All(p => Enumerable.Range(FireRules.DangerMin, max - 1).All(k =>
                FireRules.SpawnChancePerHour(t, open, p, k + 1, 1, 0) > FireRules.SpawnChancePerHour(t, open, p, k, 1, 0))),
            "Hoehere Stufe gibt in jeder Phase eine hoehere Rate");
        Check(FireRules.WeatherRateMult(t, t.S("fire.storm_night.weather"), 23f) > 1f && FireRules.WeatherRateMult(t, t.S("fire.storm_night.weather"), 1f) > 1f
              && Mathf.IsEqualApprox(FireRules.WeatherRateMult(t, t.S("fire.storm_night.weather"), 14f), 1f)
              && Mathf.IsEqualApprox(FireRules.WeatherRateMult(t, "clear", 23f), 1f), "Gewitter nachts: mehr Braende, sonst nicht");
        Check(phases.All(p => FireRules.SpawnChancePerHour(t, open, p, 3, 2, 0) > FireRules.SpawnChancePerHour(t, open, p, 3, 1, 0)), "Mehr Spieler geben eine hoehere Rate");
        Check(Mathf.IsEqualApprox(FireRules.SpawnChancePerHour(t, open, "afternoon", max, 1, 0), t.F("fire.base_rate_per_game_hour.afternoon") * mult[^1]),
            "Rate solo = Grundrate der Phase × Stufenfaktor");
        Check(FireRules.ExpectedFiresPerDay(t, open, max, 1) > FireRules.ExpectedFiresPerDay(t, open, FireRules.DangerMin, 1) * 2f,
            "Hoechste Stufe bringt ueber den Tag mehr als doppelt so viele Braende wie die niedrigste");

        // Erwartungswert ueber eine Saison (solo, ohne Obergrenze), gemittelt ueber Startwerte, gegen den Sim-Report
        float Season(int s) => days.Sum(d => FireRules.ExpectedFiresPerDay(t, d, FireRules.DangerOf(t, table, d, s), 1));
        var mean = Enumerable.Range(1, DangerSeedsTested).Average(Season);
        Check(mean > SimFiresPerSeason * (1f - SimFiresTolerance) && mean < SimFiresPerSeason * (1f + SimFiresTolerance),
            $"Erwartete Braende je Saison ({mean:0.0}) liegen beim Sim-Report ({SimFiresPerSeason:0})");
        var own = Season(seed);
        Check(own > SimFiresPerSeason * (1f - SimFiresTolerance) && own < SimFiresPerSeason * (1f + SimFiresTolerance),
            $"Saison mit fire.danger_seed ({own:0.0} Braende) liegt beim Sim-Report");
        var early = Enumerable.Range(open, 4).Average(d => FireRules.ExpectedFiresPerDay(t, d, FireRules.DangerOf(t, table, d, seed), 1));
        Check(early < FireRules.ExpectedFiresPerDay(t, open, t.I("fire.risk_default"), 1), "Die ersten Tage sind ruhiger als mit der festen Stufe von frueher");

        foreach (var key in Enumerable.Range(FireRules.DangerMin, max).Select(FireSystem.DangerKey).Concat(new[] { "HUD_DANGER", "HUD_ANN_DANGER" }))
            Check(Tr(key) != key, $"Text {key} vorhanden");
    }
}
