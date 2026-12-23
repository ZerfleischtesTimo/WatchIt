using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuers Basebuilding (docs/plan_basebuilding.md, Abschnitte 3 bis 5): Daecher, Leiter, Tueren, Zaun, Aufwerten, Gemuetlichkeit.</summary>
public partial class SelfTest
{
    /// <summary>
    /// Bauteile, deren Modell noch fehlt und die solange den Rueckfall aus Quadern zeigen (Masse in <c>BuildShapes</c> bzw. <c>boxes</c>).
    /// Ist ein Modell da, hier austragen: Dann faellt auf, wenn es wieder verschwindet.
    /// </summary>
    private static readonly string[] ModelPending = { };

    private void TestBasebuild(Tuning t, IReadOnlyList<BuildEntry> entries)
    {
        TestRoofs(t, entries);
        TestStairsAndDoors(t);
        TestRowsAndUpgrade(t);
        TestYard(t, entries);
        TestMenu(entries);
        TestCozy(t, entries);
        TestPaint(t);
    }

    private void TestMenu(IReadOnlyList<BuildEntry> entries)
    {
        string In(string id) => BuildCatalog.Find(entries, id)?.Category ?? "";
        foreach (var (id, group) in new[]
                 {
                     ("floor_logs", "menu_floor"), ("util_balcony_cell", "menu_floor"), ("wall_logs", "menu_wall"), ("roof_gable", "menu_roof"), ("roof_patch", "menu_roof"),
                     ("door_plank", "menu_opening"), ("door_trap", "menu_opening"), ("window_cross", "menu_opening"), ("stair_ladder", "menu_stair"), ("railing_wood", "menu_railing"),
                     ("fence_gate", "menu_railing"), ("path_gravel", "menu_yard"), ("raised_bed", "menu_yard"), ("bench_wood", "menu_yard"), ("chair_wood", "menu_furniture"),
                     ("bed_cot", "menu_furniture"), ("lamp_oil", "menu_light"), ("lamp_post", "menu_light"), ("plant_pot", "menu_deco"), ("util_flower_box", "menu_deco"), ("util_bell", "menu_utility"),
                 })
            Check(In(id) == group, $"Baumenue: {id} liegt in {group} ({In(id)})");
    }

    private void TestCozy(Tuning t, IReadOnlyList<BuildEntry> entries)
    {
        var db = GameData.Db;
        var stages = CozyRules.Stages(t);
        Check(stages == 5 && Enumerable.Range(1, stages - 1).All(i => t.I($"cozy.stages.{i}") > t.I($"cozy.stages.{i - 1}")) && t.I("cozy.stages.0") > 0, "Gemuetlichkeit: fuenf steigende Stufen");
        foreach (var (name, better) in new[] { ("hunger_mult", -1), ("sleep_hunger_mult", -1), ("rested_regen_mult", 1), ("duty_trust", 1), ("birds_mult", 1) })
        {
            var values = t.FArr($"cozy.{name}");
            Check(values.Length == stages + 1 && values[0] == (name == "duty_trust" ? 0f : 1f) && values.Zip(values.Skip(1)).All(p => (p.Second - p.First) * better >= 0f) && values.All(v => v is >= 0f and <= 2f),
                $"Gemuetlichkeit: {name} beginnt ohne Wirkung und wird mit jeder Stufe besser");
        }
        for (var i = 0; i <= stages; i++) Check(Tr(CozyRules.NameKey(i)) != CozyRules.NameKey(i), $"Gemuetlichkeit: Name der Stufe {i}");
        foreach (var key in new[] { "COZY_NOW", "COZY_NEXT", "COZY_TOP", "COZY_TIPS", "COZY_TILE", "COZY_TILE_FULL", "COZY_EFFECT_NONE", "COZY_EFFECT_HUNGER", "COZY_EFFECT_REST", "COZY_EFFECT_TRUST", "HUD_COZY_REACHED" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Was zaehlt: Selbstgebautes in Ordnung, gedeckelt je Art
        Placed P(int uid, string id, string state = PartState.Ok, string tag = "") => new(uid, id, Vector3.Zero, 0f, state, tag);
        var counts = CozyRules.Counts(new[] { P(1, "bench_wood"), P(2, "bench_wood"), P(3, "bench_wood"), P(4, "wall_planks", PartState.Ok, "Wall1"), P(5, "chair_wood", PartState.Broken) });
        Check(counts.Count == 1 && counts["bench_wood"] == 3, "Gemuetlichkeit: Startteile und Kaputtes zaehlen nicht");
        var bench = db.FurnitureById["bench_wood"].Comfort;
        Check(CozyRules.Score(db, t, counts) == bench * t.I("cozy.furniture_per_kind"), "Gemuetlichkeit: je Art gedeckelt");
        Check(CozyRules.Gain(db, t, "bench_wood", counts) == 0 && CozyRules.Gain(db, t, "stove_wood", counts) == db.FurnitureById["stove_wood"].Comfort, "Gemuetlichkeit: noch eine Bank bringt nichts, ein Ofen schon");
        var tips = CozyRules.Suggest(db, t, new[] { "bench_wood", "stove_wood", "chair_wood", "floor_planks" }, counts, 2);
        Check(tips.Count == 2 && tips[0].Id == "stove_wood" && tips[1].Id == "chair_wood", "Gemuetlichkeit: Vorschlaege, das Beste zuerst");
        Check(CozyRules.Points(db, t, "floor_planks") == t.I("cozy.part_points.floor") && CozyRules.Points(db, t, "fence_wood") == db.PartById["fence_wood"].Comfort && db.BuildParts.Parts.Where(p => p.Core).All(p => CozyRules.Points(db, t, p.Id) == 0),
            "Gemuetlichkeit: Punkte der Bauteile");
        var first = t.I("cozy.stages.0");
        Check(CozyRules.Stage(t, 0) == 0 && CozyRules.Stage(t, first - 1) == 0 && CozyRules.Stage(t, first) == 1 && CozyRules.Stage(t, 100000) == stages && CozyRules.Missing(t, first - 3) == 3 && CozyRules.Missing(t, 100000) == 0, "Gemuetlichkeit: Stufen und was fehlt");
        // Alle Stufen ohne Einkauf und ohne Funde erreichbar
        var free = entries.Where(e => !e.Later && e.Unlock is not ({ Catalog: not null } or { Find: not null } or { Tape: not null })).ToDictionary(e => e.Id, e => CozyRules.Cap(db, t, e.Id));
        Check(CozyRules.Score(db, t, free) >= t.I($"cozy.stages.{stages - 1}") * 1.3f, $"Gemuetlichkeit: hoechste Stufe ohne Katalog und Fund erreichbar ({CozyRules.Score(db, t, free)} Punkte moeglich)");
        var start = entries.Where(e => !e.Later && e.Unlock is null).ToDictionary(e => e.Id, e => CozyRules.Cap(db, t, e.Id));
        Check(CozyRules.Stage(t, CozyRules.Score(db, t, start)) >= 3, $"Gemuetlichkeit: Stufe 3 schon mit dem, was am Anfang offen ist ({CozyRules.Score(db, t, start)} Punkte moeglich)");
        // Platzmoebel zaehlen nicht zur Turmstufe
        Check(db.FurnitureById.Values.Where(f => f.Yard).All(f => f.Comfort > 0), "Platz: jedes Moebel macht es gemuetlicher");
    }

    /// <summary>Platz ums Lager: Daten, Sitze, Hochbeet, Holzstapel, Lichterketten.</summary>
    private void TestYard(Tuning t, IReadOnlyList<BuildEntry> entries)
    {
        var db = GameData.Db;
        foreach (var path in new[] { "build.garden.grow_days", "build.garden.yield", "build.garden.seedling_scale", "build.string_lights.max_m", "build.string_lights.per_mast", "build.string_lights.sag_share",
                     "build.string_lights.bulb_gap_m", "build.string_lights.energy", "build.string_lights.range_m", "build.function.light.bulb_glow", "build.function.light.shade_glow", "birds.house_weight", "build.bare.alpha", "build.bare.core", "build.bare.max_above_m" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.FArr("build.flag.size_m").Length == 2 && t.FArr("build.flag.color_a").Length == 3 && t.FArr("build.flag.color_b").Length == 3 && t.FArr("build.string_lights.cable_color").Length == 3 &&
              ResourceLoader.Exists(t.S("build.flag.shader")), "Fahne und Lichterkette: Masse, Farben und Shader vorhanden");
        Check(db.Materials.Food.Any(f => f.Id == t.S("build.garden.crop")), "Hochbeet: Ernte ist eine bekannte Nahrung");
        foreach (var key in new[] { "GARDEN_PICK", "GARDEN_WAIT", "GARDEN_WAIT_ONE", "HUD_GARDEN_WAIT", "HUD_GARDEN_PICKED" }) Check(Tr(key) != key, $"Text {key} vorhanden");

        var yard = db.FurnitureById.Values.Where(f => f.Yard).ToList();
        Check(yard.Count >= 12, $"Platz: {yard.Count} Moebel");
        var raw = new[] { "wood", "stone", "scrap", "glass", "cloth", "paint", "electronics" };
        foreach (var f in yard)
        {
            Check(entries.Any(e => e.Id == f.Id && !e.Later), $"{f.Id}: im Baumenue und setzbar");
            Check(ModelLib.Exists(f.Model ?? $"SM_Furn_{f.Id}"), $"{f.Id}: Modell vorhanden");
            Check(f.Cost.Keys.All(raw.Contains), $"{f.Id}: kostet nur Rohmaterial");
            Check(f.Boxes is { Count: > 0 } && BuildShapes.Furniture(t, f).Solid.Count > 0, $"{f.Id}: Gestalt aus den Daten");
            var top = f.Boxes!.Max(b => b.At[1] + b.Size[1] / 2f);
            Check(Mathf.Abs(top - (f.HeightM ?? 0f)) < 0.21f, $"{f.Id}: Hoehe {f.HeightM} passt zur Gestalt ({top:0.00})");
            Check(f.Boxes!.Where(b => b.Solid).All(b => Mathf.Abs(b.At[0]) + b.Size[0] / 2f <= f.Footprint[0] / 2f + 0.03f && Mathf.Abs(b.At[2]) + b.Size[2] / 2f <= f.Footprint[1] / 2f + 0.03f), $"{f.Id}: Festes bleibt in der Grundflaeche");
            if (f.BareM is { } bare) Check(bare.Length == 4 && bare[2] >= f.Footprint[0] && bare[3] >= f.Footprint[1], $"{f.Id}: festgetretene Erde reicht um das Moebel");
            foreach (var seat in f.Seats ?? new())
                Check(seat.Length == 4 && Mathf.Abs(seat[0]) <= f.Footprint[0] / 2f && Mathf.Abs(seat[2]) <= f.Footprint[1] / 2f, $"{f.Id}: Sitzplatz liegt im Moebel");
        }
        foreach (var id in new[] { "fence_wood", "fence_gate", "path_stones", "path_gravel" })
            Check(db.PartById[id].Cost.Keys.All(raw.Contains) && entries.Any(e => e.Id == id && !e.Later), $"{id}: setzbar, kostet nur Rohmaterial");
        Check(FurnitureRules.UseOf(db, t, "raised_bed") == FurnitureUse.Garden && FurnitureRules.UseOf(db, t, "lamp_post") == FurnitureUse.Light && FurnitureRules.UseOf(db, t, "lamp_mast") == FurnitureUse.Light &&
              FurnitureRules.UseOf(db, t, "bench_wood") == FurnitureUse.Sit && FurnitureRules.UseOf(db, t, "picnic_table") == FurnitureUse.Sit && FurnitureRules.UseOf(db, t, "fence_gate") == FurnitureUse.Door,
            "Platz: Funktionen der Teile");

        // Hochbeet
        Check(FurnitureRules.Growth(3, 3, 2) == 0f && FurnitureRules.Growth(3, 4, 2) == 0.5f && FurnitureRules.Growth(3, 9, 2) == 1f && FurnitureRules.Growth(5, 3, 2) == 0f, "Hochbeet waechst ueber die Tage");
        Check(FurnitureRules.CropStage(0f, 3) == 0 && FurnitureRules.CropStage(0.5f, 3) == 1 && FurnitureRules.CropStage(0.99f, 3) == 1 && FurnitureRules.CropStage(1f, 3) == 2, "Hochbeet: reife Stufe erst, wenn geerntet werden kann");

        // Huehnerstall: jeden Tag Eier, hoechstens max; beim vollen Rucksack bleiben ganze Tage liegen
        var (perDay, most) = (t.I("build.coop.per_day"), t.I("build.coop.max"));
        Check(perDay > 0 && most >= perDay && t.Count("build.coop.nest_m") >= most && Enumerable.Range(0, t.Count("build.coop.nest_m")).All(i => t.FArr($"build.coop.nest_m.{i}").Length == 4) && ModelLib.Exists(t.S("build.coop.egg_model")),
            "Huehnerstall: Tuning vollstaendig, ein Platz je Ei");
        Check(FurnitureRules.Eggs(4, 4, 3, 6) == 0 && FurnitureRules.Eggs(4, 5, 3, 6) == 3 && FurnitureRules.Eggs(4, 9, 3, 6) == 6 && FurnitureRules.Eggs(6, 4, 3, 6) == 0, "Huehnerstall: Eier je Tag, hoechstens max");
        Check(FurnitureRules.EggDay(0, 7, 3) == 7 && FurnitureRules.EggDay(4, 7, 3) == 6 && FurnitureRules.Eggs(FurnitureRules.EggDay(3, 7, 3), 7, 3, 6) == 3, "Huehnerstall: was nicht passt, bleibt liegen");
        Check(FurnitureRules.UseOf(db, t, "chicken_coop") == FurnitureUse.Coop && FurnitureRules.Interactive(FurnitureUse.Coop) && db.FurnitureById["chicken_coop"].PointM is { Length: 3 }, "Huehnerstall: Funktion und Schlupfloch");
        Check(db.Materials.Food.Any(f => f.Id == t.S("build.coop.food") && f.CookTo is not null), "Huehnerstall: Eier lassen sich braten");
        foreach (var key in new[] { "COOP_TAKE", "COOP_TAKE_ONE", "COOP_EMPTY", "HUD_COOP_EMPTY", "HUD_COOP_TAKEN" }) Check(Tr(key) != key, $"Text {key} vorhanden");
        TestHens(t);
        TestCats(db, t);

        foreach (var model in new[] { "SM_Build_fence_gate_Leaf", "SM_Build_door_trap_Leaf", "SM_Prop_GardenStage1", "SM_Prop_GardenStage2", "SM_Prop_GardenStage3", "SM_Prop_Flag", "SM_Prop_StringBulb" })
            Check(ModelLib.Exists(model), $"Modell {model} vorhanden");

        // Holzstapel: eigene Plaetze nur fuer Holz
        var only = FurnitureRules.StorageOnly(db, new[] { "wood_stack", "wood_stack", "bed_simple" });
        var slots = db.FurnitureById["wood_stack"].StorageSlots!.Value;
        var stack = db.MaterialById["wood"].Stack;
        Check(only.Count == 1 && only["wood"] == 2 * slots && FurnitureRules.StorageSlots(db, "wood_stack") == 0, "Holzstapel: eigene Plaetze, keine allgemeinen");
        var stock = new Dictionary<string, int>();
        Check(Items.Stockpile.RoomFor(db, stock, 0, "wood", only) == 2 * slots * stack && Items.Stockpile.RoomFor(db, stock, 0, "stone", only) == 0, "Holzstapel fasst nur Holz");
        Check(Items.Stockpile.AddTo(db, stock, 1, "wood", 9999, only) == (2 * slots + 1) * stack && Items.Stockpile.SlotsUsed(db, stock, only) == 1, "Ueberzaehliges Holz geht in die allgemeinen Plaetze");
        Check(Items.Stockpile.FitsWithout(db, stock, 1, 0, only) && !Items.Stockpile.FitsWithout(db, stock, 1, 0, FurnitureRules.StorageOnly(db, new[] { "wood_stack" })), "Voller Holzstapel laesst sich nicht abbauen");

        // Lichterketten: kuerzeste zuerst, hoechstens zwei je Mast, nicht zu weit
        var masts = new List<Vector3> { new(0, 3, 0), new(5, 3, 0), new(10, 3, 0), new(30, 3, 0) };
        var links = YardRules.Links(masts, 8f, 2);
        Check(links.Count == 2 && links.Contains((0, 1)) && links.Contains((1, 2)), "Lichterkette: von Mast zu Mast, der weite bleibt frei");
        Check(YardRules.Links(new List<Vector3> { new(0, 0, 0), new(3, 0, 0), new(0, 0, 3), new(-3, 0, 0), new(0, 0, -3) }, 3.5f, 2).Count == 2, "Lichterkette: hoechstens zwei Ketten je Mast");
        Check(YardRules.Sag(Vector3.Zero, new Vector3(4, 0, 0), 0.5f, 0.1f).IsEqualApprox(new Vector3(2, -0.4f, 0)) && YardRules.Sag(Vector3.Zero, Vector3.Right, 1f, 0.1f).IsEqualApprox(Vector3.Right), "Lichterkette haengt durch");
    }

    private void TestRowsAndUpgrade(Tuning t)
    {
        var db = GameData.Db;
        var parts = db.PartById;
        var g = BaseGrid(t);
        Check(t.F("build.place.repeat_s") > 0f && Tr("HUD_BUILD_UPGRADE").Contains("{0}") && Tr("HUD_BUILD_FREE") != "HUD_BUILD_FREE", "Reihe und Aufwerten: Tempo und Texte vorhanden");
        // Reihe: Waende auf derselben Linie, Boeden auf derselben Hoehe
        Check(BuildRules.InRow(parts["wall_logs"], (0, 1, 2), (4, 1, 2), 0) && !BuildRules.InRow(parts["wall_logs"], (0, 1, 2), (4, 3, 2), 0) && !BuildRules.InRow(parts["wall_logs"], (0, 1, 2), (1, 0, 2), 0) &&
              BuildRules.InRow(parts["wall_logs"], (1, 0, 2), (1, 6, 2), 1), "Reihe: Waende bleiben auf ihrer Linie");
        Check(BuildRules.InRow(parts["floor_logs"], (0, 0, 2), (4, 2, 2), 0) && !BuildRules.InRow(parts["floor_logs"], (0, 0, 2), (2, 0, 3), 0), "Reihe: Boeden bleiben auf ihrer Hoehe");

        // Wer durch wen: gleiche Art, nie dasselbe Teil
        bool Can(string fresh, string old) => BuildRules.Replaces(parts[fresh], parts[old]);
        Check(Can("wall_planks", "wall_logs") && Can("wall_window_small", "wall_logs") && Can("floor_logs", "floor_planks") && Can("door_trap", "floor_planks") && Can("window_cross", "window_slide") &&
              Can("roof_gable", "roof_pyramid") && Can("railing_metal", "railing_wood") && Can("door_glass", "door_plank"), "Aufwerten: Teile derselben Art lassen sich tauschen");
        Check(!Can("wall_logs", "wall_logs") && !Can("wall_logs", "railing_wood") && !Can("window_single", "window_cross") && !Can("roof_gable", "roof_cell_flat") && !Can("floor_logs", "wall_logs") && !Can("stair_switch", "stair_spiral"),
            "Aufwerten: nicht dasselbe Teil und nichts anderer Art oder Groesse");

        Placed Put(int uid, string id, int x2, int z2, int h, float yaw = 0f) => new(uid, id, g.World(x2, z2, h), yaw);
        var house = new List<Placed>
        {
            Put(1, "floor_logs", 0, 0, 1), Put(2, "wall_window_small", 0, -1, 1), Put(3, "window_single", 0, -1, 1), Put(4, "wall_logs", 1, 0, 1, 90f),
            Put(5, "roof_cell_flat", 0, 0, 6),
        };
        string Swap(int uid, string id) => BuildRules.ReplaceProblem(db, t, g, house[uid - 1], house[uid - 1] with { Uid = 99, Id = id }, house, p => p.Uid is 1 or 99 && p.Id.StartsWith("floor"));
        Check(Swap(1, "floor_planks") == "" && Swap(4, "wall_planks") == "" && Swap(3, "window_shutters") == "", "Boden unter Waenden, Wand unter Dach und Fenster lassen sich ohne Abbau aufwerten");
        Check(Swap(2, "wall_logs") == BuildRules.BadHasInsert && Swap(4, "wall_window_small") == "", "Wand mit Fenster: Der neue Rahmen muss passen; ohne Fenster ist jede Wand recht");
        Check(Swap(1, "wall_logs") == BuildRules.BadOccupied, "Wand statt Boden: abgelehnt");
        Check(BuildRules.ReplaceProblem(db, t, g, house[3], house[3] with { Uid = 99, Id = "wall_half" }, house.Where(p => p.Uid is 1 or 4 or 5).ToList(), p => p.Uid == 1) == BuildRules.BadCarries,
            "Halbe Wand statt der letzten Wand unter dem Dach: haelt nicht");

        var (pay, back) = BuildRules.Difference(new Dictionary<string, int> { ["wood"] = 5, ["glass"] = 2 }, new Dictionary<string, int> { ["wood"] = 8, ["glass"] = 1, ["stone"] = 3 });
        Check(pay.Count == 1 && pay["glass"] == 1 && back.Count == 2 && back["wood"] == 3 && back["stone"] == 3, "Kostenunterschied: nur was fehlt wird bezahlt, der Rest kommt zurueck");
        var none = BuildRules.Difference(new Dictionary<string, int> { ["wood"] = 2 }, new Dictionary<string, int> { ["wood"] = 2 });
        Check(none.Pay.Count == 0 && none.Back.Count == 0, "Gleicher Preis: Aufwerten ist kostenlos");
    }

    private static BuildGrid BaseGrid(Tuning t) => new(Vector3.Zero, t.F("build.grid_cell_m"), t.F("build.place.height_snap_m"));

    private void TestRoofs(Tuning t, IReadOnlyList<BuildEntry> entries)
    {
        var db = GameData.Db;
        var parts = db.PartById;
        var g = BaseGrid(t);
        foreach (var path in new[] { "build.roof.overhang_m", "build.roof.eave_m", "build.roof.pitched_rise_m", "build.roof.pitched_base_m", "build.roof.pitched_skin_m", "build.roof.verge_m", "build.ladder.half_width_m", "build.ladder.stand_m", "build.ladder.depth_m", "build.ladder.climb_mps", "build.ladder.rung_gap_m", "build.ladder.reach_up_m", "build.ladder.reach_down_m",
                     "build.spiral.pole_m", "build.spiral.segments", "build.door.swing_s", "build.door.trap_rim_m", "build.door.trap_open_deg",
                     "build.ground.max_slope", "build.place.join_steps", "build.place.roof_open_m", "build.feedback.drop_m", "build.feedback.drop_s", "build.feedback.range_m", "build.feedback.min_reach_m",
                     "build.feedback.amount", "build.feedback.size_m", "build.feedback.speed_mps", "build.feedback.lifetime_s", "build.feedback.color.0", "build.feedback.alpha",
                     "audio.build.voices", "audio.build.unit_size_m", "audio.build.max_distance_m", "audio.build.pitch_jitter", "build.ground.clear_m", "build.place.sky_m", "build.statics.balcony_extra_cells" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(entries.All(e => e.Kind != BuildKind.Part || !e.Later), "Kein Bauteil steht mehr auf «kommt spaeter»");
        foreach (var key in new[] { BuildRules.BadRoof, BuildRules.BadRoofWide, BuildRules.BadTerrain, BuildRules.BadSteep, BuildRules.BadMount, BuildRules.BadSky,
                     "BUILD_PROMPT_USE_PART", "DOOR_OPEN", "DOOR_CLOSE", "BELL_RING", "HUD_BELL" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        BuildRules.Probe air = (_, _) => null;
        Placed Put(int uid, string id, int x2, int z2, int h, float yaw = 0f) => new(uid, id, g.World(x2, z2, h), yaw);
        string Try(string id, int x2, int z2, int h, IEnumerable<Placed> pieces, float yaw = 0f) => BuildRules.PartProblem(db, t, g, parts[id], g.World(x2, z2, h), yaw, pieces, air);

        // Raum aus 3 x 3 Zellen mit Waenden rundum
        var room = new List<Placed>();
        for (var x = -1; x <= 1; x++) for (var z = -1; z <= 1; z++) room.Add(Put(room.Count + 1, "floor_logs", 2 * x, 2 * z, 1));
        var crown = g.HeightIndex(g.World(0, 0, 1).Y + t.F("build.wall_height_m") + t.F("build.place.floor_thickness_m"));
        for (var i = -1; i <= 1; i++)
        {
            room.Add(Put(room.Count + 1, "wall_logs", 2 * i, -3, 1)); room.Add(Put(room.Count + 1, "wall_logs", 2 * i, 3, 1));
            room.Add(Put(room.Count + 1, "wall_logs", -3, 2 * i, 1, 90f)); room.Add(Put(room.Count + 1, "wall_logs", 3, 2 * i, 1, 90f));
        }
        foreach (var id in new[] { "roof_gable", "roof_pyramid", "roof_corrugated", "roof_deck" })
        {
            Check(BuildRules.RoofSize(parts[id], 0) == (3, 3) && Try(id, 0, 0, crown, room) == "", $"Dach '{id}' liegt auf den Waenden eines Raums von 3 x 3 Zellen");
            Check(Try(id, 0, 0, crown + 1, room) == BuildRules.BadRoofWide && Try(id, 6, 0, crown, room) == BuildRules.BadRoofWide, $"Dach '{id}': falsche Hoehe oder nur eine Seite gestuetzt geht nicht");
        }
        Check(Try("roof_cell_flat", 0, -4, crown, room) == "" && Try("roof_cell_flat", 2, 2, crown, room) == "", "Vordach haengt an einer Wandkrone, aussen wie innen");
        Check(Try("roof_cell_flat", 0, 0, crown, room) == BuildRules.BadRoof, "Dachzelle in der Raummitte: keine Auflage");
        var edge = room.Append(Put(100, "roof_cell_flat", 0, -2, crown)).ToList();
        Check(Try("roof_cell_flat", 0, 0, crown, edge) == "" && Try("roof_cell_flat", 0, -2, crown, edge) == BuildRules.BadOccupied, "Dachzelle neben einer Dachzelle liegt auf; zweimal dasselbe Feld ist belegt");
        Check(Try("roof_gable", 0, 0, crown, edge) == BuildRules.BadOccupied && Try("floor_logs", 0, -2, crown, edge) == BuildRules.BadOccupied, "Ueber einer Dachzelle hat weder ein grosses Dach noch ein Boden Platz");
        Check(Try("roof_cell_flat", 1, 0, crown, room) == BuildRules.BadGrid, "Dach auf einer Kante: passt nicht ins Raster");

        TestRoofForm(t, g, crown, room);

        // Haustreppe: endet genau auf der Decke ueber einer selbst gebauten Wand
        var house = BuildShapes.Ramp(t, parts["stair_house"]);
        Check(Mathf.IsEqualApprox(house.Rise, t.F("build.wall_height_m") + t.F("build.place.floor_thickness_m")) && g.HeightIndex(g.World(0, 0, 1).Y + house.Rise) == crown, "Haustreppe endet auf der eigenen Decke");

        // Faellen: jede Art mit Schlaegen und Ertrag, Text je Art, Kennung aus der Lage, Abstand zum Grundriss auch gedreht
        foreach (var kind in new[] { "fir", "pine", "birch", "oak", "snag", "stump" })
            Check(t.I($"felling.kinds.{kind}.hits") > 0 && t.I($"felling.kinds.{kind}.wood") > 0 && Tr($"TREE_{kind}".ToUpperInvariant()) != $"TREE_{kind}".ToUpperInvariant(), $"Faellen: {kind} vollstaendig");
        // Geschlossene Raeume: 2 x 1 Felder mit sechs Waenden
        var roomGrid = new BuildGrid(Vector3.Zero, 1f, 0.5f);
        Placed At(int uid, string id, int x2, int z2) => new(uid, id, roomGrid.World(x2, z2, 1), 0f);
        var hut = new[] { At(1, "floor_planks", 0, 0), At(2, "floor_planks", 2, 0), At(3, "wall_planks", 0, -1), At(4, "wall_planks", 2, -1), At(5, "wall_planks", 0, 1), At(6, "wall_door_frame", 2, 1),
            At(7, "wall_planks", -1, 0), At(8, "wall_planks", 3, 0) };
        var closed = t.F("build.rooms.closed_share");
        Check(HouseRooms.Find(db, roomGrid, hut, closed, _ => true) is [{ MinX: 0, MaxX: 1, MinZ: 0, MaxZ: 0, H: 1 }] && HouseRooms.Find(db, roomGrid, hut, closed, _ => false).Count == 0
              && HouseRooms.Find(db, roomGrid, hut.Take(5), closed, _ => true).Count == 0, "Raeume: geschlossen und gedeckt zaehlt, offen oder ohne Dach nicht");
        Check(HouseRooms.Best(db, roomGrid, hut.Take(5), closed, _ => false) is { Walls: 3, WallsNeeded: 5, Covered: 0, CoverNeeded: 2 } && HouseRooms.Best(db, roomGrid, hut.Take(2), closed, _ => true) is null,
            "Angefangenes Haus: Der Stand nennt Waende und Dach");
        foreach (var path in new[] { "closed_share", "height_m", "grow_m", "blend_m", "reflection", "gain", "max" }) Check(t.F($"build.rooms.{path}") > 0f, $"tuning 'build.rooms.{path}' positiv");
        foreach (var path in new[] { "probe_m", "range_m", "angle_deg", "attenuation", "down", "energy", "sun_tint", "sun_boost", "shaft.strength", "shaft.density", "shaft.forward", "shaft.bar_m", "shaft.fade", "shaft.visible_m" })
            Check(t.F($"build.daylight.{path}") > 0f, $"tuning 'build.daylight.{path}' positiv");
        Check(t.FArr("build.daylight.sky_color").Length == 3 && t.F("build.daylight.probe_m") <= roomGrid.Cell, "Tageslicht: Himmelsfarbe und Probe hinter der Scheibe im Nachbarfeld");
        Check(t.F("felling.rock_share") is > 0f and <= 1f, "Felsen: Anteil des Radius, der beim Bauen stoert");
        foreach (var kind in new[] { "rock", "moss_rock" })
            Check(t.I($"felling.kinds.{kind}.hits") > 0 && t.I($"felling.kinds.{kind}.stone") > 0 && World.TreeFelling.MaterialOf(t, kind) == "stone" && Tr($"TREE_{kind}".ToUpperInvariant()) != $"TREE_{kind}".ToUpperInvariant(), $"Felsen wegschlagen: {kind} vollstaendig");
        Check(World.TreeFelling.MaterialOf(t, "fir") == "wood" && Tr("BUILD_BAD_ROCK") != "BUILD_BAD_ROCK", "Faellen: Baeume geben Holz, Meldung fuer Felsen vorhanden");
        Check(World.TreeFelling.KeyOf(new Vector3(-10.24f, 3f, 5.06f)) == new Vector2I(-102, 51), "Faellen: Kennung ist die Lage in Dezimetern");
        Check(World.TreeFelling.HitsFor(t, "fir", 2f) < World.TreeFelling.HitsFor(t, "fir", 1f), "Faellen: besseres Werkzeug braucht weniger Schlaege");
        var (lo, hi) = (new Vector3(-0.5f, 0, -1.5f), new Vector3(0.5f, 1, 1.5f));
        Check(Mathf.IsEqualApprox(World.TreeFelling.DistanceToBox(lo, hi, Vector3.Zero, 0f, new Vector3(2f, 0, 0)), 1.5f)
              && Mathf.Abs(World.TreeFelling.DistanceToBox(lo, hi, Vector3.Zero, 90f, new Vector3(2f, 0, 0)) - 0.5f) < 0.001f
              && World.TreeFelling.DistanceToBox(lo, hi, new Vector3(5, 0, 5), 0f, new Vector3(5.2f, 9, 5.9f)) == 0f, "Faellen: Abstand Stamm zu Grundriss");
        Check(t.F("felling.clear.ground_m") < t.F("felling.clear.part_m") && t.F("felling.radius_m") > t.F("build.station_radius_m"), "Faellen: Platz fuer Aeste, Umkreis groesser als das Gelaende");
        Check(Player.PlayerController.SwingPose(0f) == 0f && Player.PlayerController.SwingPose(0.3f) > 0.95f && Player.PlayerController.SwingPose(0.49f) < -0.8f && Player.PlayerController.SwingPose(1f) == 0f
              && t.F("tools.swing.time_s") <= t.F("interact.hit_cooldown_s"), "Zuschlagen: ausholen, durchschlagen, zurueck, schneller als der Takt");

        // Klang je Material: jede Gruppe hat Dateien und eine Lautstaerke, jedes Bauteil landet in einer Gruppe
        Check(Audio.AudioService.BuildGroups.All(b => t.Count($"audio.build.sounds.{b}") > 0 && t.Has($"audio.build.gain_db.{b}")), "Bauklaenge: jede Gruppe vollstaendig");
        Check(parts.Values.All(p => Audio.AudioService.BuildGroups.Contains(Audio.AudioService.BuildGroup(t, p.Cost)))
              && Audio.AudioService.BuildGroup(t, parts["floor_planks"].Cost) == "wood" && Audio.AudioService.BuildGroup(t, parts["path_stones"].Cost) == "stone"
              && Audio.AudioService.BuildGroup(t, parts["roof_corrugated"].Cost) == "metal", "Bauklaenge: Holz, Stein und Blech klingen verschieden");

        // Waende springen an die naechste freie Aussenkante des Bodens daneben
        var snap = new Vector3(t.F("build.place.edge_snap_m"), t.F("build.place.edge_snap_up_m"), t.F("build.place.edge_snap_view"));
        var deck = new List<Placed> { new(1, "floor_planks", g.World(0, 0, 1), 0f), new(2, "floor_planks", g.World(2, 0, 1), 0f), new(3, "wall_planks", g.World(0, -1, 1), 0f) };
        (int, int, int, int)? Edge(float x, float z, Vector3 view, int? line = null) => BuildRules.SnapEdge(db, g, g.World(0, 0, 0) + new Vector3(x, 0f, z), view, deck, snap, line);
        Check(Edge(0f, 0.7f, Vector3.Forward) == (0, 1, 1, 2) && Edge(1f, -0.8f, Vector3.Forward) == (2, -1, 1, 0) && Edge(1.7f, 0f, Vector3.Left) == (3, 0, 1, 3), "Wand neben dem Boden: springt an seine Aussenkante auf seiner Hoehe");
        Check(Edge(0f, -0.6f, Vector3.Forward) is not (0, -1, 1, 0) && Edge(0.5f, 0f, Vector3.Forward) is not (1, 0, 1, _) && Edge(0f, 2.5f, Vector3.Forward) is null, "Belegte Kante, Kante zwischen zwei Boeden und weit weg: kein Sprung dorthin");
        Check(Edge(1f, 0f, Vector3.Forward) == (2, -1, 1, 0) && Edge(1f, 0f, Vector3.Back) == (2, 1, 1, 2) && Edge(1.6f, 0f, Vector3.Forward, 0) is (_, _, _, 0 or 2), "Mitte der Zelle: Kante in Blickrichtung; beim Ziehen bleibt die Richtung");
        // Hoehe vom Nachbarn: neuer Boden und Wand gehen auf seine Stufe, aber nur bis join_steps und nur direkt daneben
        var join = t.I("build.place.join_steps");
        Check(BuildRules.JoinFloor(db, g, (4, 0), 0, join, room) == 1 && BuildRules.JoinFloor(db, g, (4, 0), 1 + join, join, room) == 1, "Boden neben einem Boden: gleiche Stufe");
        Check(BuildRules.JoinFloor(db, g, (6, 0), 0, join, room) == 0 && BuildRules.JoinFloor(db, g, (4, 0), 2 + join, join, room) == 2 + join, "Boden ohne Nachbarn oder zu weit darueber: eigene Stufe");
        Check(BuildRules.JoinEdge(db, g, (0, -3), 0, join, room) == 1 && BuildRules.JoinEdge(db, g, (3, 0), 0, join, room) == 1 && BuildRules.JoinEdge(db, g, (0, -5), 0, join, room) == 0, "Wand an der Kante eines Bodens steht auf seiner Stufe");

        // Statik: Das Dach haelt, solange zwei Seiten stehen; auf der Dachterrasse darf gebaut werden
        var roofed = room.Append(Put(100, "roof_deck", 0, 0, crown)).ToList();
        bool Holds(IEnumerable<Placed> pieces, int uid) => BuildRules.Supported(db, t, g, pieces, p => p.Pos.Y <= g.World(0, 0, 1).Y + 0.01f).Contains(uid);
        Check(Holds(roofed, 100), "Statik: Dach auf vier Waenden haelt");
        Check(Holds(roofed.Where(p => p.Pos.X is > -1.4f and < 1.4f || !p.Id.StartsWith("wall")), 100), "Statik: Dach auf zwei gegenueberliegenden Seiten haelt");
        Check(!Holds(roofed.Where(p => !p.Id.StartsWith("wall") || p.Pos.X < -1.4f), 100), "Statik: grosses Dach auf nur einer Seite haelt nicht");
        var upper = roofed.Append(Put(101, "railing_wood", 0, 3, crown)).ToList();
        Check(Try("railing_wood", 0, 3, crown, roofed) == "" && Holds(upper, 101), "Gelaender am Rand der Dachterrasse");
        Check(BuildRules.SupportProblem(db, t, g, roofed.Last(), upper, p => p.Pos.Y <= g.World(0, 0, 1).Y + 0.01f) == BuildRules.BadCarries, "Dachterrasse mit Gelaender darauf: zuerst das Gelaender abbauen");

        // Dicht: Die Dachplatte deckt jede Zelle ihrer Grundflaeche ganz (Regen, Aufprall von oben)
        foreach (var e in entries.Where(e => BuildCatalog.RoofLike(e.Slot)))
        {
            var part = parts[e.Id];
            var (min, max) = BuildVisual.Bounds(BuildShapes.Part(t, part).Solid);
            var (nx, nz) = BuildRules.RoofSize(part, 0);
            Check((nx & 1) == 1 && (nz & 1) == 1 && min.X <= -nx * g.Cell / 2f + 0.001f && max.X >= nx * g.Cell / 2f - 0.001f && min.Z <= -nz * g.Cell / 2f + 0.001f && max.Z >= nz * g.Cell / 2f - 0.001f,
                $"Dach '{e.Id}' deckt seine Grundflaeche ganz, ungerade Zellenzahl");
        }
        var gable = BuildShapes.Part(t, parts["roof_gable"]);
        Check(gable.Hulls is { Count: 2 } && Mathf.IsEqualApprox(BuildShapes.Outline(gable).Max.Y, t.F("build.roof.eave_m") + (parts["roof_gable"].HeightM ?? 0f)), "Satteldach: First um height_m ueber der Traufe");
        Check(gable.Hulls![1].Triangles().All(x => Mathf.IsEqualApprox(x.Normal.Length(), 1f)) && gable.Hulls[1].Triangles().Any(x => x.Normal.Z > 0.3f && x.Normal.Y > 0.3f) && gable.Hulls[1].Triangles().All(x => x.Normal.Y < 0.3f || Mathf.Abs(x.Normal.X) < 0.01f), "Dachkoerper: Flaechen zeigen nach aussen");

        // Veranda: offen zum Durchgehen, mit Bruestung bis Huefthoehe, schliesst keinen Raum
        var porch = BuildShapes.Part(t, parts["wall_porch"]);
        bool Blocked(BuildShape s, float y) => s.Solid.Any(b => Mathf.Abs(b.Center.X) < b.Size.X / 2f - 0.001f && Mathf.Abs(b.Center.Y - y) < b.Size.Y / 2f);
        Check(!Blocked(porch, 0.5f) && !Blocked(porch, 1.8f) && Blocked(porch, 2.3f) && Blocked(BuildShapes.Part(t, parts["wall_porch_rail"]), 0.5f) && !Blocked(BuildShapes.Part(t, parts["wall_porch_rail"]), 1.5f),
            "Verandafeld: Durchgang frei, Balken oben, Bruestung unten");
        Check(parts.Values.Where(p => BuildCatalog.OpenWork(p.Opening)).All(p => p.Slot == "wall" && p.Unlock is null) && parts.Values.All(p => !BuildCatalog.OpenWork(p.Fits)), "Verandafelder sind Waende ohne Einsatz, von Anfang an frei");

        // Verkleidung: Waende mit Oeffnung gleichen sich der naechsten Wand an, zuerst in derselben Flucht
        foreach (var part in parts.Values.Where(p => p.Slot == "wall" && p.Opening is not null && !BuildCatalog.OpenWork(p.Opening)))
        foreach (var kind in parts.Values.Select(p => p.Cladding).Where(c => c is not null and not "planks"))
            Check(WallCladding.Model($"SM_Build_{part.Id}", kind) != $"SM_Build_{part.Id}", $"Wand '{part.Id}' gibt es in der Verkleidung '{kind}'");
        Check(parts.Values.Where(p => p.Cladding is not null).All(p => p.Slot == "wall" && p.Opening is null && t.F($"build.cladding.insert_out_m.{p.Cladding}") >= 0f), "Verkleidung: nur volle Waende geben sie vor, Fensterlage je Verkleidung");
        var row = new[] { Put(1, "wall_logs", -2, -3, 1), Put(2, "wall_window_large", 0, -3, 1), Put(3, "wall_door_frame", 2, -3, 1), Put(4, "wall_shingles", 3, -2, 1, 90f) };
        var clad = WallCladding.Choose(db, g, row);
        Check(clad.Count == 2 && clad[2] == "logs" && clad[3] == "shingles", "Verkleidung: Fenster neben Bohlen wird Bohlenwand, Tuer an der Ecke nimmt die naechste Wand");
        Check(WallCladding.Choose(db, g, new[] { row[1] }).Count == 0 && WallCladding.Choose(db, g, new[] { row[1], Put(5, "wall_logs", 6, -3, 1) }).Count == 0, "Verkleidung: ohne Nachbarwand bleibt es bei Brettern");

        // Anbauteile
        var railed = new[] { Put(1, "floor_logs", 0, 0, 1), Put(2, "railing_wood", 0, -1, 1) };
        // Anbauteile haengen vor der Wandflaeche auf der Seite, zu der das Teil schaut (+Z), nie in der Wand oder dahinter
        foreach (var p in db.PartById.Values.Where(p => p.Slot == BuildCatalog.SlotDeco && p.Mount == BuildCatalog.MountEdge))
            Check(p.Boxes!.All(b => b.At[2] - b.Size[2] / 2f > 0.04f && b.At[1] - b.Size[1] / 2f > -0.01f), $"{p.Id}: Quader liegen vor der Wand und ueber dem Fuss");
        Check(Try("util_flower_box", 0, -1, 1, railed) == "" && Try("util_bell", 0, 1, 1, railed) == BuildRules.BadMount, "Blumenkasten am Gelaender; Glocke ohne Wand oder Gelaender geht nicht");
        Check(Try("util_flower_box", 0, -1, 1, railed.Append(Put(3, "util_bell", 0, -1, 1))) == BuildRules.BadOccupied, "Zwei Anbauteile auf derselben Seite: belegt");
        Check(!BuildRules.Supported(db, t, g, railed.Take(1).Append(Put(3, "util_bell", 0, -1, 1)), p => p.Id.StartsWith("floor")).Contains(3) && BuildRules.SupportProblem(db, t, g, railed[1], railed.Append(Put(3, "util_bell", 0, -1, 1)).ToList(), p => p.Id.StartsWith("floor")) == BuildRules.BadCarries,
            "Gelaender mit Glocke: zuerst die Glocke abbauen");
        // Balkon kragt weiter aus als ein Boden
        List<Placed> Row(string id, int n) => Enumerable.Range(0, n + 1).Select(i => Put(i + 1, i == 0 ? "floor_logs" : id, 2 * i, 0, 8)).ToList();
        var canti = t.I("build.statics.cantilever_cells");
        bool Hangs(string id, int n) => BuildRules.Supported(db, t, g, Row(id, n), p => p.Uid == 1).Contains(n + 1);
        Check(Hangs("floor_logs", canti) && !Hangs("floor_logs", canti + 1) && Hangs("util_balcony_cell", canti + 1) && !Hangs("util_balcony_cell", canti + 1 + t.I("build.statics.balcony_extra_cells")),
            "Balkonzelle haengt weiter hinaus als ein Boden, aber nicht beliebig");

        // Zaun und Weg im Gelaende: eben, geneigt, zu steil
        BuildRules.Height flat = (_, _) => 0f, hill = (x, _) => 0.4f * x, cliff = (x, _) => 2f * x;
        if (parts.Values.FirstOrDefault(p => p.Slot == BuildCatalog.SlotFence) is not { } fence || parts.Values.FirstOrDefault(p => p.Slot == BuildCatalog.SlotPath) is not { } path1) return;
        string Ground(BuildPartDef part, float x, float z, float yaw, BuildRules.Height height, params Placed[] pieces) =>
            BuildRules.GroundProblem(db, t, g, part, new Vector3(x, height(x, z), z), yaw, pieces, height, air);
        Check(Ground(fence, 0f, 0.5f, 0f, flat) == "" && Ground(fence, 0f, 0.5f, 0f, hill) == "" && Ground(fence, 0f, 0.5f, 0f, cliff) == BuildRules.BadSteep && Ground(fence, 0f, 0f, 0f, flat) == BuildRules.BadGrid,
            "Zaun: auf einer Kante, auch am Hang, nicht an der Steilwand");
        Check(Ground(path1, 0f, 0f, 0f, flat) == "" && Ground(path1, 0f, 0.5f, 0f, flat) == BuildRules.BadGrid && Ground(path1, 0f, 0f, 0f, flat, new Placed(1, path1.Id, Vector3.Zero, 0f)) == BuildRules.BadOccupied,
            "Weg: auf einer Zelle, nur einmal");
        Check(Ground(fence, 0f, 0.5f, 0f, flat, new Placed(1, fence.Id, new Vector3(0f, 0f, 0.5f), 180f)) == BuildRules.BadOccupied, "Zwei Zaeune auf derselben Kante: belegt");
        Check(BuildRules.GroundProblem(db, t, g, fence, new Vector3(0f, 2f, 0.5f), 0f, System.Array.Empty<Placed>(), flat, air) == BuildRules.BadTerrain, "Zaun nicht in der Luft");
        var shear = BuildRules.Shear(BuildRules.Slope(1f, Vector3.Zero, 0f, hill));
        Check((shear * new Vector3(0.5f, 0f, 0f)).IsEqualApprox(new Vector3(0.5f, 0.2f, 0f)) && (shear * Vector3.Up).IsEqualApprox(Vector3.Up), "Zaun folgt dem Boden, die Pfosten bleiben senkrecht");
    }

    private void TestStairsAndDoors(Tuning t)
    {
        var db = GameData.Db;
        var parts = db.PartById;
        var level = t.F("build.level_height_m");
        // Leiter
        var ladder = BuildShapes.LadderOf(t);
        Check(Mathf.IsEqualApprox(ladder.Height, level) && LadderRules.Holds(ladder, new Vector3(0f, 1f, 0.4f), 0.1f, 0.1f) && !LadderRules.Holds(ladder, new Vector3(0f, level + 0.5f, 0.4f), 0.1f, 0.1f) &&
              !LadderRules.Holds(ladder, new Vector3(1f, 1f, 0.4f), 0.1f, 0.1f) && !LadderRules.Holds(ladder, new Vector3(0f, 1f, -0.5f), 0.1f, 0.1f), "Leiter: Kletterbereich nur davor und bis oben");
        Check(LadderRules.Speed(Vector3.Forward, Vector3.Forward, true, 2f) == 2f && LadderRules.Speed(Vector3.Back, Vector3.Forward, false, 2f) == -2f &&
              LadderRules.Speed(Vector3.Zero, Vector3.Forward, false, 2f) == 0f && LadderRules.Speed(Vector3.Back, Vector3.Forward, true, 2f) is null && LadderRules.Speed(Vector3.Zero, Vector3.Forward, true, 2f) is null,
            "Leiter: vorwaerts hoch, rueckwaerts hinunter, loslassen haelt, am Boden normal gehen");

        // Podesttreppe und Wendeltreppe: steigen eine Ebene, Lauf flach genug, Durchgang breit genug
        var radius = t.F("player.capsule_radius_m");
        foreach (var id in new[] { "stair_switch", "stair_spiral" })
        {
            var shape = BuildShapes.Part(t, parts[id]);
            Check(shape.Hulls is { Count: > 2 } hulls && Mathf.Abs(hulls.Where(h => h.Top[0].Y - h.Bottom[0].Y < 0.5f).SelectMany(h => h.Top).Max(p => p.Y) - level) < 0.1f, $"Treppe '{id}' endet auf der naechsten Ebene");
            var (min, max) = BuildShapes.Outline(shape);
            var f = parts[id].Footprint!;
            Check(min.X >= -0.51f && max.X <= f[0] - 0.49f && min.Z >= -f[1] - 0.01f && max.Z <= 0.01f, $"Treppe '{id}' bleibt in ihrer Grundflaeche ({f[0]} x {f[1]} Zellen)");
        }
        Check(Mathf.RadToDeg(Mathf.Atan2(level / 2f, 2f * t.F("build.grid_cell_m"))) < t.F("player.floor_max_angle_deg"), "Podesttreppe: Laeufe sind begehbar");
        // Lauflinie der Wendeltreppe: Mitte zwischen Spindel und Gelaender, drei Viertel Drehung
        var (inner, outer) = (t.F("build.spiral.pole_m") / 2f * 1.42f + radius, 1.5f * t.F("build.grid_cell_m") - t.F("build.place.stair_rail_thickness_m") - radius);
        Check(outer - inner > 0.3f && Mathf.RadToDeg(Mathf.Atan2(level, 1.5f * Mathf.Pi * (inner + outer) / 2f)) < t.F("player.floor_max_angle_deg") && t.I("build.spiral.segments") % 6 == 0,
            "Wendeltreppe: zwischen Spindel und Gelaender passt ein Spieler, die Lauflinie ist flach genug");

        // Fluegel: zu versperrt er die Oeffnung, offen nicht
        bool InWay(string id, bool closed, Vector3 point)
        {
            var leaf = BuildShapes.Part(t, parts[id]).Leaf!;
            var inv = leaf.Pose(closed).AffineInverse();
            return leaf.Boxes.Any(b => (inv * point - b.Center).Abs() is var d && d.X <= b.Size.X / 2f && d.Y <= b.Size.Y / 2f && d.Z <= b.Size.Z / 2f + 0.03f);
        }
        foreach (var id in new[] { "door_plank", "door_dutch", "door_glass" })
            Check(InWay(id, true, new Vector3(0f, 1f, 0f)) && InWay(id, true, new Vector3(0.3f, 1f, 0f)) && InWay(id, true, new Vector3(-0.3f, 1f, 0f)) && !InWay(id, false, new Vector3(0f, 1f, 0f)),
                $"Tuer '{id}': geschlossen fuellt sie den Rahmen, offen ist er frei");
        Check(InWay("door_trap", true, new Vector3(0f, -0.05f, 0f)) && !InWay("door_trap", false, new Vector3(0f, -0.05f, 0f)), "Falltuer: zu ist das Loch bedeckt, offen frei");
        foreach (var part in parts.Values.Where(p => p.Function == "door" && p.Slot == BuildCatalog.SlotFence))
            Check(part.HingeM is { Length: 3 } && InWay(part.Id, true, new Vector3(0f, 0.6f, 0f)) && !InWay(part.Id, false, new Vector3(0f, 0.6f, 0f)), $"Tor '{part.Id}': zu versperrt es den Durchgang, offen nicht");
        Check(FurnitureRules.UseOf(db, t, "door_plank") == FurnitureUse.Door && FurnitureRules.UseOf(db, t, "door_trap") == FurnitureUse.Door && FurnitureRules.UseOf(db, t, "util_bell") == FurnitureUse.Bell &&
              FurnitureRules.UseOf(db, t, "util_pulley") == FurnitureUse.Storage && FurnitureRules.UseOf(db, t, "window_single") == FurnitureUse.None && FurnitureRules.StorageSlots(db, "util_pulley") == 0,
            "Bedienung der Bauteile: Tuer, Glocke, Seilzug (einlagern ohne eigene Plaetze)");

        var save = Save.SaveService.RoundTrip(new Save.SaveData { Built = { new Save.BuiltSave { Id = "door_plank", Pos = new[] { 1f, 2f, 3f }, Flag = PartFlag.Closed } } });
        Check(save is { Built: [{ Flag: PartFlag.Closed }] } && Save.SaveService.FromJson("{\"built\":[{\"id\":\"door_plank\",\"pos\":[1,2,3]}]}") is { Built: [{ Flag: PartFlag.Open }] },
            "Tuer zu steht im Spielstand; alte Staende: offen");
    }
}
