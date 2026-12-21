using System;
using System.Collections.Generic;
using SmokeSpotters.Core;

namespace SmokeSpotters.Fires;

/// <summary>
/// Markieren mit und ohne Fernglas (GDD Kap. 03 «Markieren», Kap. 08). Reine Logik, im Selbsttest geprueft.
/// Mit blossem Auge gilt die Sichtbarkeit der Stufe im Ring der echten Distanz (<c>fires.json</c> → <c>vis</c>).
/// Ein Fernglas holt den Rauch heran: Es zaehlt der Ring von Distanz / <see cref="MarkRangeMult"/>.
/// </summary>
public static partial class FireRules
{
    /// <summary>Fernglas: Handgeraet mit Vergroesserung.</summary>
    public static bool IsBinoculars(GameDb db, string id) =>
        db.ToolById.TryGetValue(id, out var def) && def.Hand && !def.Placeable && def.Zoom is > 1;

    /// <summary>Vergroesserung eines Fernglases, sonst 1.</summary>
    public static int ZoomOf(GameDb db, string id) => IsBinoculars(db, id) ? db.ToolById[id].Zoom!.Value : 1;

    /// <summary>Sichtfeld beim Durchschauen: Grund-FOV / Vergroesserung (GDD Kap. 08).</summary>
    public static float AimFovDeg(Tuning t, GameDb db, string id) => t.F("player.fov_deg") / ZoomOf(db, id);

    /// <summary>Faktor auf die Distanz, bis zu der eine Stufe markierbar ist: 1 mit blossem Auge, mit Fernglas aus <c>optic_mult</c>.</summary>
    public static float MarkRangeMult(Tuning t, GameDb db, string aimTool)
    {
        if (!IsBinoculars(db, aimTool)) return 1f;
        var optic = db.ToolById[aimTool].OpticMult ?? 1f;
        return Math.Max(1f, 1f + (optic - 1f) * t.F("report.mark_range_optic_weight"));
    }

    /// <summary>Halber Winkel, in dem der Rauch liegen muss: weit mit blossem Auge, eng durchs Fernglas.</summary>
    public static float MarkConeDeg(Tuning t, GameDb db, string aimTool) =>
        IsBinoculars(db, aimTool) ? Math.Min(t.F("fire.mark_cone_deg"), t.F("report.mark_cone_aim_deg")) : t.F("fire.mark_cone_deg");

    /// <summary>Darf ein Rauch dieser Stufe in dieser Distanz vom Turm markiert werden? <paramref name="aimTool"/> leer = blosses Auge.</summary>
    public static bool CanMark(Tuning t, GameDb db, int stage, float distanceM, string aimTool)
    {
        if (stage < 0 || stage >= db.Fires.Stages.Count) return false;
        var ring = RingAt(db, distanceM / MarkRangeMult(t, db, aimTool));
        return db.Fires.Stages[stage].Vis.GetValueOrDefault(ring) > t.F("report.mark_min_vis");
    }
}
