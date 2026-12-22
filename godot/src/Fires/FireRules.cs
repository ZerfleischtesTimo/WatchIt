using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Fires;

/// <summary>Formeln fuer Braende (GDD Kap. 03), dieselben wie in <c>tools/balancing/sim.py</c>. Reine Logik, im Selbsttest geprueft.</summary>
public static partial class FireRules
{
    /// <summary>Wert fuer "abgebrannt": nach der letzten Stufe.</summary>
    public const int BurnedOut = -1;

    /// <summary>Braende pro Spielstunde: Grundrate der Phase × Gefahrenstufe × Coop-Zuschlag.</summary>
    public static float SpawnRatePerHour(Tuning t, string phase, int risk, int players) =>
        t.F($"fire.base_rate_per_game_hour.{phase}") * t.FArr("fire.risk_mult")[Math.Clamp(risk, 1, 5) - 1] *
        (1f + t.F("fire.coop_rate_per_extra_player") * Math.Max(0, players - 1));

    /// <summary>Abdeckung der Luftpatrouille: 1 am Morgen, laeuft bis zum fruehen Nachmittag linear aus.</summary>
    public static float PatrolCoverage(Tuning t, float hour, float bonusHours = 0f)
    {
        var fullTo = t.F("patrol.full_to_hour") + bonusHours;
        var fade = t.F("patrol.fade_to_hour") + bonusHours;
        if (hour >= t.F("patrol.full_from_hour") && hour < fullTo) return 1f;
        if (hour >= fullTo && hour < fade) return 1f - (hour - fullTo) / (fade - fullTo);
        return 0f;
    }

    /// <summary>Stufe nach Alter in Spielminuten, <see cref="BurnedOut"/> nach der letzten Stufe.</summary>
    public static int StageAt(IReadOnlyList<FireStageDef> stages, float ageMin)
    {
        var end = 0f;
        foreach (var s in stages)
        {
            end += s.DurationS;
            if (ageMin < end) return s.Stage;
        }
        return BurnedOut;
    }

    /// <summary>Alter, bei dem die Stufe endet.</summary>
    public static float StageEnd(IReadOnlyList<FireStageDef> stages, int stage) =>
        stages.Where(s => s.Stage <= stage).Sum(s => s.DurationS);

    public static string RingAt(GameDb db, float distanceM) =>
        (db.World.Rings.FirstOrDefault(r => distanceM >= r.FromM && distanceM < r.ToM) ?? db.World.Rings[^1]).Id;

    public static SectorDef SectorAt(GameDb db, float bearingDeg)
    {
        var b = Mathf.PosMod(bearingDeg, 360f);
        return db.World.Sectors.FirstOrDefault(s => s.BearingFrom <= s.BearingTo
                   ? b >= s.BearingFrom && b < s.BearingTo
                   : b >= s.BearingFrom || b < s.BearingTo) // Nord laeuft ueber 0 Grad
               ?? db.World.Sectors[0];
    }

    /// <summary>Kompasspeilung in Grad: 0 = Nord (−Z), 90 = Ost (+X).</summary>
    public static float BearingDeg(Vector3 from, Vector3 to) =>
        Mathf.PosMod(Mathf.RadToDeg(Mathf.Atan2(to.X - from.X, -(to.Z - from.Z))), 360f);

    /// <summary>Richtung in der Ebene zu einer Peilung.</summary>
    public static Vector3 Direction(float bearingDeg)
    {
        var r = Mathf.DegToRad(bearingDeg);
        return new Vector3(Mathf.Sin(r), 0f, -Mathf.Cos(r));
    }

    /// <summary>Haltezeit am Funkgeraet fuer eine Brandmeldung: mit Feuerpeiler kuerzer.</summary>
    public static float ReportHoldS(Tuning t, bool firefinder) =>
        t.F(firefinder ? "report.report_time_s_with_firefinder" : "report.report_time_s_without_firefinder");

    public static float AngleDiffDeg(float a, float b) => Mathf.Abs(Mathf.PosMod(a - b + 180f, 360f) - 180f);

    /// <summary>
    /// Belohnung einer Meldung: Gutschriften und Vertrauen. Mit Feuerpeiler (<paramref name="firefinder"/>: einer steht gesetzt)
    /// ist die Peilung genau (<c>report.accuracy_with_firefinder</c>, auch fuer ferne Braende), ohne zaehlt sie nur anteilig.
    /// </summary>
    public static (int Credits, int Trust) Reward(Tuning t, int stage, string ring, int players, bool firefinder = false)
    {
        var accuracy = firefinder ? t.F("report.accuracy_with_firefinder")
            : ring == "far" ? t.F("report.far_accuracy_without_firefinder") : t.F("report.accuracy_without_firefinder");
        var factor = t.FArr("report.stage_factor")[stage] * accuracy;
        var coop = 1f + t.F("coop.fire_rate_bonus_per_extra_player") * Math.Max(0, players - 1);
        return (Mathf.RoundToInt(t.F("report.reward_base_credits") * factor),
            Math.Max(1, Mathf.RoundToInt(t.F("report.trust_base") * factor / coop)));
    }
}
