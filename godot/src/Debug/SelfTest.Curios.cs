using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest der Schatzsuche (<see cref="CurioRules"/>, <c>world.json</c> → <c>curios</c>).</summary>
public partial class SelfTest
{
    private void TestCurios()
    {
        var (db, t) = (GameData.Db, GameData.Tuning);
        var all = db.World.Curios;
        foreach (var path in new[] { "curios.stump_top_m", "curios.stump_radius_m", "curios.clear_m", "curios.comfort" }) Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' positiv");
        Check(t.FArr("curios.box_m") is { Length: 3 } && ResourceLoader.Exists(t.S("curios.stump")), "Fundstuecke: Zielquader und Baumstumpf vorhanden");
        Check(all.Count >= 6 && all.Select(c => c.Id).Distinct().Count() == all.Count, "Fundstuecke: Kennungen eindeutig");
        var shelf = db.FurnitureById.Values.Single(f => FurnitureRules.UseOf(t, f) == FurnitureUse.Finds);
        foreach (var c in all)
        {
            Check(ResourceLoader.Exists(CurioBody.CurioModel(c)), $"Fundstueck {c.Id}: Modell da");
            Check(c.AtXz.Length == 2 && Mathf.Max(Mathf.Abs(c.AtXz[0]), Mathf.Abs(c.AtXz[1])) < t.F("scatter.core_half_m"), $"Fundstueck {c.Id}: liegt im begehbaren Gelaende");
            Check(c.ShelfM.Length == 4 && Mathf.Abs(c.ShelfM[0]) < shelf.Footprint[0] / 2f && Mathf.Abs(c.ShelfM[2]) < shelf.Footprint[1] / 2f, $"Fundstueck {c.Id}: Fach im Regal");
            foreach (var key in new[] { CurioRules.NameKey(c), CurioRules.HintKey(c) }) Check(Tr(key) != key, $"Text {key} vorhanden");
        }
        Check(CurioRules.Next(all, new HashSet<string>()) == all[0] && CurioRules.Next(all, new HashSet<string> { all[0].Id, all[2].Id }) == all[1] && CurioRules.Next(all, all.Select(c => c.Id).ToHashSet()) is null,
            "Regal nennt das naechste Stueck in der Reihenfolge der Daten");
        var with = new Dictionary<string, int> { [shelf.Id] = 1 };
        Check(CurioRules.Comfort(db, t, 3, with) == 3 * t.I("curios.comfort") && CurioRules.Comfort(db, t, 3, new Dictionary<string, int>()) == 0, "Fundstuecke geben Gemuetlichkeit nur mit Regal");
    }
}
