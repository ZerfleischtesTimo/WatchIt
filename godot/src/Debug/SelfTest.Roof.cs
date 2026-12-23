using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

public partial class SelfTest
{
    /// <summary>Satteldach aus Feldern: First, Traufen, Giebel und Kehlen folgen aus dem Grundriss.</summary>
    private void TestRoofForm(Tuning t, BuildGrid g, int crown, List<Placed> room)
    {
        var db = GameData.Db;
        var parts = db.PartById;
        BuildRules.Probe air = (_, _) => null;
        var uid = 500;
        List<Placed> Tiles(int x0, int z0, int nx, int nz, float yaw = 0f) =>
            (from x in Enumerable.Range(x0, nx) from z in Enumerable.Range(z0, nz) select new Placed(uid++, "roof_pitched", g.World(2 * x, 2 * z, crown), yaw)).ToList();
        Dictionary<(int, int), RoofForm.Cell> Form(IReadOnlyCollection<Placed> pieces)
        {
            var cells = RoofForm.Choose(db, t, g, pieces);
            return pieces.Where(p => cells.ContainsKey(p.Uid)).ToDictionary(p => (g.Key(p.Pos).X2 / 2, g.Key(p.Pos).Z2 / 2), p => cells[p.Uid]);
        }
        Check(BuildRules.PartProblem(db, t, g, parts["roof_pitched"], g.World(2, 2, crown), 0f, room, air) == "" && BuildRules.PartProblem(db, t, g, parts["roof_pitched"], g.World(0, 0, crown), 0f, room, air) == BuildRules.BadRoof,
            "Satteldachfeld: liegt auf der Wandkrone, in der Raummitte erst neben einem anderen Feld");

        var one = Form(Tiles(0, 0, 1, 1));
        Check(one[(0, 0)] is { Ridge: true, EaveFront: true, EaveBack: true, OverLeft: true, OverRight: true, Lift: 0 }, "Ein Feld allein: First, zwei Traufen, zwei Giebel");

        var three = Form(Tiles(0, 0, 5, 3));
        Check(three.Count(c => c.Value.Ridge) == 5 && three.Where(c => c.Value.Ridge).All(c => c.Key.Item2 == 1 && c.Value.Lift == 1) && three.Values.All(c => !c.Cap), "Fuenf mal drei Felder: First in der Mitte entlang der laengeren Seite");
        Check(three[(2, 0)] is { Quarter: 2, EaveFront: true, Left: false, Right: false } && three[(2, 2)] is { Quarter: 0, EaveFront: true } && three.Values.Count(c => c.Left || c.Right) == 6, "Fuenf mal drei Felder: beide Seiten steigen zum First, Giebel nur an den Enden");
        Check(three[(0, 2)] is { Left: true, Right: false } && three[(4, 2)] is { Left: false, Right: true } && three[(0, 0)] is { Left: false, Right: true }, "Giebel: links und rechts gelten beim Blick bergauf");

        var four = Form(Tiles(0, 0, 4, 6));
        Check(four.Values.All(c => !c.Ridge) && four.Values.Count(c => c.Cap) == 6 && four.Where(c => c.Value.Cap).All(c => c.Key.Item1 == 1) && four.Values.Max(c => c.Lift) == 1, "Gerade Breite: First auf der Kante zwischen zwei Reihen");
        Check(Form(Tiles(0, 0, 3, 3))[(1, 0)].Ridge == false && Form(Tiles(0, 0, 3, 3, 90f))[(1, 0)].Ridge, "Quadrat: R dreht den First");

        // Anbau (drei breit) an der Traufe eines Hauses von sechs mal vier Feldern
        var house = Tiles(0, 0, 6, 4);
        var both = Form(house.Concat(Tiles(1, 4, 3, 2)).ToList());
        Check(both[(2, 4)] is { Ridge: true, Lift: 1 } && both[(2, 4)].IntoLeft + both[(2, 4)].IntoRight == 2 && both[(1, 4)].IntoLeft + both[(1, 4)].IntoRight == 1, "Anbau: Flaechen laufen als Kehle in das grosse Dach");
        Check(both[(2, 3)] is { EaveFront: false } && both[(5, 3)] is { EaveFront: true } && both[(2, 5)] is { Lift: 1 } end && (end.OverLeft || end.OverRight), "Anbau: keine Traufe an der Kehle, Giebel am freien Ende");
        var fat = Form(Tiles(0, 0, 9, 3).Concat(Tiles(1, 3, 7, 5)).ToList());
        Check(fat.Count == 62 && fat.Values.Max(c => c.Lift) == 3 && fat.Values.Count(c => c.IntoLeft + c.IntoRight > 0) == 6, "Kreuzform: Hauptdach in der Mitte, beide Fluegel laufen als Quergiebel hinein");

        // Hoehere Hauswand daneben: dort weder Traufe noch Ueberstand
        var wall = new Placed(900, "wall_logs", g.World(4, -1, crown - 2), 0f);
        Check(!Form(Tiles(0, 0, 5, 3).Append(wall).ToList())[(2, 0)].EaveFront, "Wand neben dem Dach: keine Traufe durch die Wand");

        foreach (var cell in three.Values.Concat(four.Values).Concat(both.Values).Distinct())
        {
            var shape = RoofForm.ShapeOf(t, cell);
            Check(shape.Hulls is { Count: > 0 } && Mathf.IsEqualApprox(BuildShapes.Outline(shape).Max.Y, t.F("build.roof.pitched_base_m") + t.F("build.roof.pitched_skin_m") + (cell.Lift + (cell.Ridge ? 0.5f : 1f)) * t.F("build.roof.pitched_rise_m")),
                "Satteldachfeld: Koerper reicht bis zur Dachhaut");
            Check(RoofForm.Parts(t, cell).All(p => ModelLib.Exists($"SM_Bld_Pitch{p.Model}")), "Satteldachfeld: alle Bausteine haben ein Modell");
        }
    }
}
