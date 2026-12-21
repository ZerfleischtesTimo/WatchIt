using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Fires;
using SmokeSpotters.Items;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuers Fernglas: Tuning, Vergroesserung, Sichtfeld und die Regel fuers Markieren mit und ohne Fernglas.</summary>
public partial class SelfTest
{
    private void TestBinoculars()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        foreach (var path in new[] { "binoculars.raise_s", "binoculars.mask_radius", "binoculars.reticle_len", "binoculars.reticle_px",
                     "report.mark_range_optic_weight", "report.mark_cone_aim_deg" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' positiv");
        Check(t.Has("report.mark_min_vis") && t.F("report.mark_min_vis") is >= 0f and < 1f, "tuning 'report.mark_min_vis' liegt in 0..1");
        foreach (var path in new[] { "binoculars.mask_color", "binoculars.reticle_color" })
            Check(t.Has(path) && t.FArr(path).Length == 3, $"tuning '{path}' hat drei Werte");
        Check(t.F("binoculars.mask_radius") < 0.5f, "Die Oeffnung der Maske passt in die Bildhoehe");
        Check(t.F("report.mark_cone_aim_deg") <= t.F("fire.mark_cone_deg"), "Durchs Fernglas muss man genauer zielen als mit blossem Auge");

        var glasses = db.Equipment.Tools.Where(d => d.Id.StartsWith("binoculars")).ToList();
        Check(glasses.Count >= 2, "Mindestens zwei Fernglaeser in equipment.json");
        foreach (var g in glasses)
        {
            Check(FireRules.IsBinoculars(db, g.Id) && ToolService.IsHandheld(db, g.Id), $"'{g.Id}' ist ein Fernglas fuer die Hotbar");
            Check(FireRules.ZoomOf(db, g.Id) > 1, $"'{g.Id}' vergroessert (zoom > 1)");
            var fov = FireRules.AimFovDeg(t, db, g.Id);
            Check(fov >= 1f && fov < t.F("player.fov_min_deg"), $"Sichtfeld durch '{g.Id}' ist enger als jedes einstellbare ({fov:0.#} Grad)");
            Check(FireRules.MarkRangeMult(t, db, g.Id) > 1f, $"'{g.Id}' erweitert die Reichweite beim Markieren");
            Check(FireRules.MarkConeDeg(t, db, g.Id) * 2f <= fov * 16f / 9f, $"Der Markier-Winkel durch '{g.Id}' liegt im Bild (16:9)");
        }
        Check(!FireRules.IsBinoculars(db, ToolService.Hands) && !FireRules.IsBinoculars(db, "flashlight") && !FireRules.IsBinoculars(db, "axe") &&
              !FireRules.IsBinoculars(db, "spotting_scope") && !FireRules.IsBinoculars(db, "") && !FireRules.IsBinoculars(db, "gibt_es_nicht"),
            "Leere Hand, Taschenlampe, Axt, Spektiv und Unbekanntes sind kein Fernglas");
        Check(FireRules.ZoomOf(db, "axe") == 1 && Mathf.IsEqualApprox(FireRules.MarkRangeMult(t, db, ""), 1f) && Mathf.IsEqualApprox(FireRules.MarkRangeMult(t, db, "axe"), 1f),
            "Ohne Fernglas: Vergroesserung 1, Reichweite unveraendert");
        Check(Mathf.IsEqualApprox(FireRules.MarkConeDeg(t, db, ""), t.F("fire.mark_cone_deg")), "Mit blossem Auge gilt fire.mark_cone_deg");
        Check(FireRules.ZoomOf(db, "binoculars_8x") > FireRules.ZoomOf(db, "binoculars_old") &&
              FireRules.MarkRangeMult(t, db, "binoculars_8x") >= FireRules.MarkRangeMult(t, db, "binoculars_old"), "Das 8x-Fernglas ist nicht schlechter als das alte");

        // Blosses Auge = bisherige Regel: markierbar, wenn die Stufe im Ring sichtbar ist.
        var maxM = db.World.Rings[^1].ToM;
        var stages = db.Fires.Stages.Count;
        var same = true;
        var monotone = true;
        var order = new[] { "", "binoculars_old", "binoculars_8x" };
        for (var stage = 0; stage < stages; stage++)
            for (var d = 50f; d < maxM; d += 50f)
            {
                var naked = FireRules.CanMark(t, db, stage, d, "");
                same &= naked == (db.Fires.Stages[stage].Vis.GetValueOrDefault(FireRules.RingAt(db, d)) > t.F("report.mark_min_vis"));
                // Mehr Optik nimmt nie etwas weg.
                for (var i = 1; i < order.Length; i++)
                    monotone &= !FireRules.CanMark(t, db, stage, d, order[i - 1]) || FireRules.CanMark(t, db, stage, d, order[i]);
            }
        Check(same, "Mit blossem Auge entscheidet die Sichtbarkeit der Stufe im Ring (wie bisher)");
        Check(monotone, "Was das blosse Auge markieren kann, kann das Fernglas auch, das 8x mindestens so viel wie das alte");
        Check(Enumerable.Range(0, stages).Any(s => Enumerable.Range(1, (int)(maxM / 50f) - 1)
                .Any(i => !FireRules.CanMark(t, db, s, i * 50f, "") && FireRules.CanMark(t, db, s, i * 50f, "binoculars_old"))),
            "Es gibt Rauch, den nur das Fernglas markieren kann");
        // Der Testlauf «binoculars» (run_tests.sh) setzt einen Brand der Stufe 0 auf 2000 m.
        Check(!FireRules.CanMark(t, db, 0, 2000f, "") && FireRules.CanMark(t, db, 0, 2000f, "binoculars_old"), "Glimmen auf 2000 m: nur durchs Fernglas");
        Check(FireRules.CanMark(t, db, 0, 900f, ""), "Glimmen auf 900 m: mit blossem Auge (Testlauf «report»)");
        Check(!FireRules.CanMark(t, db, -1, 100f, "binoculars_8x") && !FireRules.CanMark(t, db, stages, 100f, ""), "Unbekannte Stufe ist nicht markierbar");

        Check(InputMap.HasAction(InputSetup.Aim) && InputMap.ActionGetEvents(InputSetup.Aim).OfType<InputEventMouseButton>().Any(m => m.ButtonIndex == MouseButton.Right),
            "Durchschauen liegt auf der rechten Maustaste");
        foreach (var key in new[] { "HUD_AIM_HINT", "HUD_MOUSE_RIGHT" }) Check(Tr(key) != key, $"Text {key} vorhanden");
    }
}
