using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuers Streichen (Build/PaintKit.cs, BuildService.Paint.cs, GDD Kap. 05).</summary>
public partial class SelfTest
{
    private void TestPaint(Tuning t)
    {
        var db = GameData.Db;
        foreach (var path in new[] { "build.paint.strokes_per_unit", "build.paint.repeat_s", "build.paint.roller_max", "build.paint.swatches", "build.paint.swatch_px", "build.paint.swatch_big_px",
                     "build.paint.splash.amount", "build.paint.splash.lifetime_s", "build.paint.splash.size_m", "build.paint.splash.speed_mps", "build.paint.splash.min_reach_m", "build.paint.splash.alpha",
                     "build.menu.paint_columns", "build.menu.paint_swatch_px" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden");
        Check(t.FArr("build.menu.paint_tile_px").Length == 2, "Farbfelder haben eine Groesse");

        // Farben: Namen, eigene Nummern, Platz in acht Bit
        var colors = PaintRules.Colors(db);
        Check(colors.Count is > 15 and < 256 && colors.Select(c => c.Key).Distinct().Count() == colors.Count && colors.Select((c, i) => c.Index == i + 1).All(x => x), $"{colors.Count} Anstrichfarben mit eigener Nummer");
        foreach (var c in colors) Check(Tr(c.NameKey) != c.NameKey, $"Farbe {c.Key} hat einen Namen");
        Check(PaintRules.Find(db, 0) is null && PaintRules.Find(db, colors.Count + 1) is null && PaintRules.Find(db, colors[^1].Index) == colors[^1], "Nummer 0 ist ungestrichen, Unbekanntes ergibt keine Farbe");

        // Zahl je Teil: Slots stoeren einander nicht, Spielstand mit Namen
        var paint = PaintRules.With(PaintRules.With(PaintRules.With(0, PaintSlot.Face, 4), PaintSlot.Trim, 8), PaintSlot.Inside, 3);
        Check(PaintRules.Get(paint, PaintSlot.Face) == 4 && PaintRules.Get(paint, PaintSlot.Trim) == 8 && PaintRules.Get(paint, PaintSlot.Inside) == 3 &&
              PaintRules.Get(PaintRules.With(paint, PaintSlot.Trim, 0), PaintSlot.Trim) == 0 && PaintRules.Get(PaintRules.With(paint, PaintSlot.Trim, 0), PaintSlot.Inside) == 3, "Anstrich: Flaeche, Rahmen und Innenseite getrennt");
        Check(PaintRules.FromKeys(db, PaintRules.ToKeys(db, paint)) == paint && PaintRules.ToKeys(db, 0) is null && PaintRules.FromKeys(db, null) == 0 && PaintRules.FromKeys(db, new[] { "PAINT_WEG", "", "" }) == 0,
            "Anstrich ueber Farbnamen speichern und laden, Unbekanntes faellt weg");
        var save = new Save.SaveData { Built = { new Save.BuiltSave { Id = "wall_planks", Paint = PaintRules.ToKeys(db, paint) } } };
        Check(PaintRules.FromKeys(db, Save.SaveService.RoundTrip(save)?.Built[0].Paint) == paint, "Anstrich uebersteht den Spielstand");
        Check(Save.SaveService.FromJson("{\"built\":[{\"id\":\"wall_planks\"}]}")?.Built.FirstOrDefault()?.Paint is null, "Alter Stand ohne Anstrich");

        // Kosten
        Check(PaintRules.UnitsFor(1, 0, 4) == 1 && PaintRules.UnitsFor(4, 0, 4) == 1 && PaintRules.UnitsFor(5, 0, 4) == 2 && PaintRules.UnitsFor(3, 3, 4) == 0 && PaintRules.UnitsFor(6, 1, 4) == 2, "Farbe: angebrochene Dose zuerst, dann ganze Einheiten");

        // Farbmuster: Grundsortiment offen, Bestelltes nach der Lieferung, Gold ab Turmstufe
        BuildCatalog.ResetUnlocks();
        var catalog = Items.OrderService.Catalog(db);
        foreach (var set in colors.Select(c => c.Set).Distinct())
        {
            var open = PaintRules.SetLock(db, t, set, 0);
            Check(open.Locked == (set != PaintRules.BaseSet), $"Farbmuster {set}: am Anfang {(set == PaintRules.BaseSet ? "offen" : "zu")}");
            if (!open.Locked) continue;
            Check(Tr(open.Key) != open.Key && open.Key != BuildCatalog.LockLater, $"Farbmuster {set} hat einen Weg ({open.Key})");
            if (db.Equipment.ConsumablesCatalog.FirstOrDefault(c => c.UnlocksPalette == set) is { } pack)
            {
                Check(Items.OrderService.Find(catalog, pack.Id) is { Once: true }, $"Farbmuster {set} laesst sich einmal bestellen");
                BuildCatalog.SetUnlockState(new[] { pack.Id }, System.Array.Empty<string>(), false);
                Check(!PaintRules.SetLock(db, t, set, 0).Locked, $"Farbmuster {set}: nach der Lieferung offen");
                BuildCatalog.ResetUnlocks();
            }
            else Check(!PaintRules.SetLock(db, t, set, t.I($"build.paint.set_stage.{set}")).Locked, $"Farbmuster {set}: ab der Turmstufe offen");
        }

        // Farbroller: eine Wandflucht, nicht um die Ecke, nicht das Stockwerk darueber; Zaun ueber die Pfosten auch um die Ecke
        var g = BaseGrid(t);
        Placed Put(int uid, string id, int x2, int z2, int h, float yaw = 0f) => new(uid, id, g.World(x2, z2, h), yaw);
        var walls = new List<Placed>
        {
            Put(1, "wall_planks", 0, -1, 1), Put(2, "wall_window_small", 2, -1, 1, 180f), Put(3, "wall_logs", 4, -1, 1), Put(4, "wall_planks", 8, -1, 1),
            Put(5, "wall_planks", -1, 0, 1, 90f), Put(6, "wall_planks", 0, -1, 6), Put(7, "window_single", 2, -1, 1),
        };
        string Roll(List<Placed> all, int uid, int max = 40) => string.Join(",", PaintRules.Connected(db, g, all.First(p => p.Uid == uid), all, max).Select(p => p.Uid).OrderBy(x => x));
        Check(Roll(walls, 1) == "1,2,3" && Roll(walls, 5) == "5" && Roll(walls, 7) == "7" && Roll(walls, 1, 2) == "1,2", $"Farbroller: eine zusammenhaengende Wand ({Roll(walls, 1)})");
        var fence = new List<Placed> { Put(1, "fence_wood", 0, 1, 0), Put(2, "fence_gate", 2, 1, 0), Put(3, "fence_wood", 3, 2, 0, 90f), Put(4, "fence_wood", 8, 1, 0) };
        Check(Roll(fence, 1) == "1,2,3", $"Farbroller: Zaun laeuft um die Ecke ({Roll(fence, 1)})");
        Check(PaintRules.SideOf(walls[0], Vector3.Back) == PaintSlot.Face && PaintRules.SideOf(walls[1], Vector3.Back) == PaintSlot.Inside, "Wand: vorne ist aussen, umgedreht innen");

        // Materialien: rohe Oberflaechen gibt es, zwei Seiten ergeben ein eigenes Material, gleiche nicht
        for (var i = 0; i < t.Count("build.paint.raw"); i++)
            foreach (var part in new[] { "material", "trim" })
                Check(ResourceLoader.Exists($"res://assets/materials/surf/{t.S($"build.paint.raw.{i}.{part}")}.tres"), $"Rohe Oberflaeche {t.S($"build.paint.raw.{i}.{part}")} vorhanden");
        Check(PaintMaterials.Raw(t, "SM_Build_wall_metal") != PaintMaterials.Raw(t, "SM_Build_wall_planks") && PaintMaterials.Raw(t, "SM_Build_wall_window_large_Shingles") == PaintMaterials.Raw(t, "SM_Build_wall_shingles"),
            "Ungestrichen: Blech, Schindeln und Holz unterscheiden sich");
        Check(PaintMaterials.Ground(t, "SM_Build_wall_window_small_Timber") == "PAINT_PLASTER" && PaintMaterials.Ground(t, "SM_Build_wall_stone") == "PAINT_PLASTER" && PaintMaterials.Ground(t, "SM_Build_wall_logs") == "PAINT"
              && ResourceLoader.Exists("res://assets/materials/surf/PAINT_PLASTER.tres"), "Anstrich auf Putz ohne Holzmaserung");
        var (red, white) = (PaintMaterials.Painted(colors[3].Color), PaintMaterials.Painted(colors[8].Color));
        Check(PaintMaterials.TwoSided(red, red) == red && PaintMaterials.TwoSided(red, white) is ShaderMaterial both && PaintMaterials.Outer(both) == red && PaintMaterials.TwoSided(red, white) == both,
            "Wand: innen und aussen verschieden gestrichen, je Paar ein Material");
        Check(Core.Res.Load<Shader>("res://assets/shaders/painted_sides.gdshader") is not null, "Shader fuer zweiseitige Waende vorhanden");
    }
}
