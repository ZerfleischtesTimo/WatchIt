using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer Feuerschale, Badezuber, Schaukel, Windspiel und Regentonne (<see cref="Sway"/>, <c>build.sway</c>, <c>build.water</c>).</summary>
public partial class SelfTest
{
    private void TestPatio()
    {
        var (db, t) = (GameData.Db, GameData.Tuning);
        var hanging = db.FurnitureById.Values.Where(f => f.Sway is not null).ToList();
        Check(hanging.Count >= 2, "Haengendes: Schaukel und Windspiel");
        foreach (var f in hanging)
        {
            var p = $"build.sway.{f.Sway}";
            Check(f.SwayM is { Length: 3 } && f.SwayModel is { } model && ModelLib.Exists(model), $"{f.Id}: Aufhaengung und Modell des haengenden Teils");
            foreach (var key in new[] { "hz", "rest_deg", "busy_deg", "ramp_s", "side_share", "first_ring_s" }) Check(t.Has($"{p}.{key}"), $"tuning '{p}.{key}' vorhanden");
            Check(t.F($"{p}.busy_deg") > t.F($"{p}.rest_deg") && t.F($"{p}.ramp_s") > 0f, $"{f.Id}: schwingt staerker, wenn etwas los ist");
            if (t.B($"{p}.wind")) Check(t.Count($"audio.build.sounds.{t.S($"{p}.ring")}") > 0 && t.FArr($"{p}.ring_s") is { Length: 2 } gap && gap[1] > gap[0], $"{f.Id}: Klang und Pausen");
        }
        var still = SwayRules.Offset(0f, 1.4f);
        var swung = SwayRules.Offset(0.1f, 1.4f);
        var turned = new Basis(Vector3.Right, 0.1f) * new Vector3(0f, -1.4f, 0f) - new Vector3(0f, -1.4f, 0f);
        Check(still.Length() < 0.001f && swung.DistanceTo(turned) < 0.001f, "Schaukel: der Sitz folgt der Bank");

        foreach (var path in new[] { "alpha", "ripple", "warm_ripple", "steam.puffs", "steam.height_m", "steam.drift_m", "steam.wobble_m", "steam.speed", "steam.opacity", "steam.visible_m" }) Check(t.Has($"build.water.{path}"), $"tuning 'build.water.{path}' vorhanden");
        Check(ResourceLoader.Exists(t.S("build.water.shader")) && ResourceLoader.Exists(t.S("audio.sources.hearth_fire.path")) && t.F("build.hearth.open_visible_m") > 0f && t.F("build.hearth.open_smoke_up_m") > 0f, "Wasser und offenes Feuer: Dateien und Werte");
        foreach (var f in db.FurnitureById.Values.Where(f => f.WaterM is not null))
            Check(f.WaterM is { Length: 4 } w && w[1] > 0f && w[1] < (f.HeightM ?? 9f) && w[3] < Mathf.Min(f.Footprint[0], f.Footprint[1]) / 2f, $"{f.Id}: Wasser liegt im Gefaess");
        var tub = db.FurnitureById["hot_tub"];
        Check(FurnitureRules.UseOf(t, tub) == FurnitureUse.Sit && tub.Steam && tub.Seats is { Count: 4 } && tub.StandM is { Length: 2 } s && s[1] > tub.Footprint[1] / 2f, "Badezuber: vier Plaetze, aussteigen vor dem Tritt");
        Check(db.FurnitureById["grill_stone"] is { FireM: not null, FlueM: null, Yard: true, LightRangeM: > 0f }, "Steingrill: Glut mit Flammen und Licht");
        Check(db.FurnitureById["fire_bowl"] is { FireM: not null, FlueM: null, Yard: true }, "Feuerschale: Feuer ohne Rohr");
        Check(FurnitureRules.GrowDays(2, 1) == 1 && FurnitureRules.GrowDays(2, 0) == 2 && FurnitureRules.GrowDays(1, 1) == 1 && t.F("build.garden.barrel_reach_m") > 0f && t.I("build.garden.barrel_days") > 0 &&
              db.FurnitureById.Values.Any(f => f.Function == FurnitureRules.FunctionRain), "Regentonne: Beeren wachsen schneller, mindestens ein Tag");
        // Stoffe umfaerben: der Stoff ist wirklich am Modell, die Taste schaltet nur auf Plaetze, die es gibt
        var fabrics = db.FurnitureById.Values.Where(f => f.Fabric is not null).ToList();
        Check(fabrics.Count >= 15, "Stoffe: viele Moebel lassen sich umfaerben");
        foreach (var f in fabrics)
        {
            var models = new[] { ModelLib.Exists($"SM_Furn_{f.Id}") ? $"SM_Furn_{f.Id}" : f.Model, f.SwayModel }.OfType<string>();
            Check(models.Any(m => MaterialsOf(m).Contains(f.Fabric!)), $"{f.Id}: Stoff {f.Fabric} am Modell");
        }
        Check(PaintRules.NextPart(PaintSlot.Face, _ => true) == PaintSlot.Trim && PaintRules.NextPart(PaintSlot.Trim, _ => true) == PaintSlot.Inside && PaintRules.NextPart(PaintSlot.Face, s => s != PaintSlot.Trim) == PaintSlot.Inside &&
              PaintRules.NextPart(PaintSlot.Inside, s => s == PaintSlot.Inside) == PaintSlot.Inside, "Streichen: Flaeche, Rahmen, Stoff der Reihe nach");
        foreach (var key in new[] { "HUD_PAINT_FABRIC", "PAINT_SLOT_FABRIC" }) Check(Tr(key) != key, $"Text {key} vorhanden");
        Check(db.PartById["fence_drystone"].Slot == db.PartById["fence_wood"].Slot && Tr("SEAT_BATHE") != "SEAT_BATHE", "Trockenmauer steht wie ein Zaun, Text zum Baden vorhanden");
    }

    private static System.Collections.Generic.HashSet<string> MaterialsOf(string model)
    {
        var root = Res.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>();
        var names = root.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>()
            .SelectMany(m => Enumerable.Range(0, m.Mesh.GetSurfaceCount()).Select(i => m.Mesh.SurfaceGetMaterial(i)?.ResourceName ?? "")).ToHashSet();
        root.Free();
        return names;
    }
}
