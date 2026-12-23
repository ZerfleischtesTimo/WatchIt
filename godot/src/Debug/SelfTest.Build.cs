using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>
/// Selbsttest fuers freie Bausystem (<see cref="BuildService"/>): Tuning-Pfade, Katalog und Sperren, Raster, Regeln fuers Setzen
/// und Abbauen als reine Funktion (Gelaende und Turm als gedachter Taststrahl), Gestalt der Teile, Texte, Spielstand.
/// </summary>
public partial class SelfTest
{
    /// <summary>Eckleisten: nur an rechtwinkligen Ecken, im Viertel ausserhalb beider Waende, nie an geraden Zuegen und T-Stoessen.</summary>
    private void TestWallCorners(Tuning t, BuildGrid g)
    {
        Check(t.F("build.corner_post.width_m") is > 0f and < 0.2f && t.F("build.corner_post.top_inset_m") is >= 0f and < 0.05f
              && t.F("build.corner_post.tower_skip.corner_m") > 0f && t.F("build.corner_post.tower_skip.tol_m") > 0f
              && t.F("build.corner_post.tower_skip.y_min_m") < t.F("build.corner_post.tower_skip.y_max_m"), "Eckleisten: Tuning vollstaendig");
        Check(ResourceLoader.Exists(t.S("map.image")) && t.F("map.size_m") > 0f && t.I("map.side_width_px") > 0 && t.F("map.redraw_s") > 0f
              && t.F("map.line_px") > 0f
              && new[] { "map.ink", "map.bearing_color", "map.camp_color", "map.mate_color" }.All(c => t.FArr(c).Length is 3 or 4),
            "Karte: Tuning vollstaendig, Bild vorhanden");
        Check(GameData.Db.FurnitureById.Values.Any(f => f.Tags.Contains(t.S("map.table_tag")) && f.Function == FurnitureRules.FunctionMap),
            "Kartentisch: Tag und Funktion passen");
        Check(GameData.Db.World.Rings.Any(r => r.ToM < t.F("map.size_m") / 2f), "Karte zeigt mindestens eine Ringgrenze");
        const float w = 0.045f, hgt = 2.4f;
        (Vector3, float, int) Wall(int x2, int z2) => (g.World(x2, z2, 0), hgt, x2 * 100 + z2);
        // L-Ecke: Wand auf Kante (1,0) laeuft entlang Z (Eckpunkte (1,-1),(1,1)), Wand auf Kante (0,1) entlang X (Eckpunkte (-1,1),(1,1))
        var l = WallCorners.Posts(g, new[] { Wall(1, 0), Wall(0, 1) }, w);
        var corner = g.World(1, 1, 0);
        Check(l.Count == 1 && l[0].Center.X > corner.X && l[0].Center.Z > corner.Z && Mathf.IsEqualApprox(l[0].Size.Y, hgt)
              && Mathf.IsEqualApprox(l[0].Size.X, w), "Eckleisten: L-Ecke bekommt eine Leiste aussen");
        Check(WallCorners.Posts(g, new[] { Wall(1, 0), Wall(1, 2) }, w).Count == 0, "Eckleisten: gerader Wandzug ohne Leiste");
        Check(WallCorners.Posts(g, new[] { Wall(0, 1), Wall(2, 1), Wall(1, 2) }, w).Count == 0, "Eckleisten: T-Stoss ohne Leiste");
        Check(WallCorners.Posts(g, new[] { Wall(1, 0), Wall(0, 1), Wall(-1, 0), Wall(0, -1) }, w).Count == 4, "Eckleisten: geschlossener Raum 1x1 hat vier");
        // Eckmodelle: nur gleiche Verkleidung, beide Aussenseiten zum freien Viertel, volle Hoehe
        foreach (var (sx, sz) in new[] { (1, 1), (1, -1), (-1, -1), (-1, 1) })
        {
            var turned = new Basis(Vector3.Up, Mathf.DegToRad(WallCorners.YawDeg(sx, sz))) * new Vector3(1f, 0f, 1f);
            Check(turned.DistanceTo(new Vector3(sx, 0f, sz)) < 0.01f, $"Eckmodell: Drehung fuer Viertel {sx},{sz}");
        }
        var post = new WallCorners.Post(Vector3.Zero, Vector3.One, 1, 2, Vector3.Zero, 1, 1);
        Check(WallCorners.Model(post, ("stone", 0f, 2.4f), ("stone", 90f, 2.4f), 2.4f) == "SM_Prop_CornerStone" && WallCorners.Model(post, ("stone", 0f, 2.4f), ("logs", 90f, 2.4f), 2.4f) == ""
              && WallCorners.Model(post, ("stone", 180f, 2.4f), ("stone", 90f, 2.4f), 2.4f) == "" && WallCorners.Model(post, ("stone", 0f, 2.4f), ("stone", 90f, 1.2f), 2.4f) == "", "Eckmodell: nur wo es passt");
        Check(new[] { "Logs", "Stone", "Timber" }.All(c => World.ModelLib.Exists($"SM_Prop_Corner{c}")), "Eckmodelle vorhanden");
        Check(WallCorners.Posts(g, new[] { Wall(1, 0), Wall(0, 1) }, w, _ => true).Count == 0, "Eckleisten: Turmkabine wird ausgelassen");
    }

    private void TestBuild()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;

        // Tuning: alles, was der Code liest
        foreach (var path in new[]
                 {
                     "build.grid_cell_m", "build.level_height_m", "build.wall_height_m", "build.station_radius_m", "build.furniture_snap_m", "build.furniture_small_m", "build.furniture_small_snap_m", "build.furniture_bearer_min_m",
                     "build.furniture_rot_snap_deg", "build.place.range_m", "build.place.distance_m", "build.place.host_slack_m", "build.place.height_snap_m",
                     "build.place.part_rot_snap_deg", "build.place.ground_tolerance_m", "build.place.support_tolerance_m", "build.place.occupied_tolerance_m", "build.place.furniture_overhang_m",
                     "build.place.probe_up_m", "build.place.floor_thickness_m", "build.place.wall_thickness_m", "build.place.railing_height_m",
                     "build.place.furniture_height_m", "build.place.door_width_m", "build.place.door_height_m", "build.place.stair_width_m",
                     "build.place.stair_lead_in_m", "build.place.stair_thickness_m", "build.place.dismantle_hold_s", "build.place.pickup_hold_s",
                     "build.place.bot_distance_m", "build.place.ghost_alpha", "build.menu.locked_alpha",
                 })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        foreach (var path in new[] { "build.place.stair_steps", "build.place.max_pieces", "build.menu.columns", "build.menu.tile_width_px", "build.menu.icon_px", "build.menu.lock_px", "build.menu.category_width_px" })
            Check(t.Has(path) && t.I(path) > 0, $"tuning '{path}' vorhanden und positiv");
        foreach (var path in new[] { "build.place.window_small_m", "build.place.window_large_m", "build.place.ghost_ok", "build.place.ghost_bad", "build.place.colors.default", "build.place.colors.glass" })
            Check(t.Has(path) && t.FArr(path).Length == 3, $"tuning '{path}' hat 3 Werte");
        foreach (var material in t.Keys("build.place.colors"))
            Check(t.FArr($"build.place.colors.{material}").Length == 3 && (material is "default" or "glass" or "board" or "leaf" or "bloom" or "soil" || db.MaterialById.ContainsKey(material)),
                $"Platzhalterfarbe '{material}': RGB und bekanntes Material");
        foreach (var path in new[] { "build.place.slots", "build.place.stair_parts" })
            Check(t.Has(path) && t.Count(path) > 0 && Enumerable.Range(0, t.Count(path)).All(i => t.S($"{path}.{i}").Length > 0), $"tuning '{path}' ist eine Liste von Kennungen");
        Check(t.Has("build.deconstruct_refund") && Mathf.IsEqualApprox(t.F("build.deconstruct_refund"), 1f), "Abbauen gibt das ganze Material zurueck (User-Entscheid)");
        Check(t.F("build.place.ghost_alpha") < 1f && t.F("build.menu.locked_alpha") < 1f, "Vorschau und gesperrte Kacheln sind durchscheinend");
        Check(t.F("build.place.range_m") > t.F("build.place.distance_m") && t.F("build.place.bot_distance_m") < t.F("build.place.range_m"), "Vorschau und Test-Bot bleiben in Reichweite");
        Check(t.F("build.place.occupied_tolerance_m") < t.F("build.place.support_tolerance_m") && t.F("build.place.support_tolerance_m") < t.F("build.place.ground_tolerance_m"),
            "Toleranzen steigen: belegt < angedockt < aufliegend");
        Check(Enumerable.Range(0, t.Count("build.place.stair_parts")).All(i => db.PartById.TryGetValue(t.S($"build.place.stair_parts.{i}"), out var s) && s.Slot == BuildCatalog.SlotStair),
            "build.place.stair_parts nennt Treppen");
        Check(InputMap.HasAction(InputSetup.Dismantle) && InputMap.HasAction(InputSetup.Rotate) && BuildService.KeyName(InputSetup.Dismantle) != "?", "Tasten fuers Abbauen und Drehen sind belegt");
        Check(BuildService.KeyName(InputSetup.BuildAgain) == "B" && BuildService.KeyName(InputSetup.BuildUndo) == "Z" && t.I("build.place.undo_max") > 0 && t.F("build.place.undo_match_m") > 0f, "Tasten fuer nochmals bauen und zuruecknehmen");

        // Raster: Hoehen passen zusammen (Wand plus Boden = ganze Stufen, eine Ebene = ganze Stufen), Tuer passt zum Spieler
        var (cell, step) = (t.F("build.grid_cell_m"), t.F("build.place.height_snap_m"));
        static bool Whole(float v) => Mathf.Abs(v - Mathf.Round(v)) < 0.001f;
        Check(Whole((t.F("build.wall_height_m") + t.F("build.place.floor_thickness_m")) / step), "Wandhoehe plus Bodenstaerke ist ein Vielfaches der Hoehenstufe (Decke liegt auf)");
        Check(Whole(t.F("build.level_height_m") / step), "Eine Ebene ist ein Vielfaches der Hoehenstufe (Treppe endet auf einer Stufe)");
        Check(Whole(360f / t.F("build.place.part_rot_snap_deg")) && Whole(90f / t.F("build.place.part_rot_snap_deg")) && Whole(360f / t.F("build.furniture_rot_snap_deg")), "Dreh-Raster teilt den Kreis");
        Check(t.F("build.place.door_width_m") >= 2f * t.F("player.capsule_radius_m") && t.F("build.place.door_height_m") >= t.F("player.capsule_height_m") &&
              t.F("build.place.door_width_m") < cell && t.F("build.place.door_height_m") < t.F("build.wall_height_m"), "Durch die Tueroeffnung passt ein Spieler, und sie passt in die Wand");
        Check(t.F("build.place.stair_width_m") >= 2f * t.F("player.capsule_radius_m") && t.F("build.place.stair_width_m") <= cell, "Die Treppe ist breit genug und passt in eine Zelle");
        var g = new BuildGrid(new Vector3(10f, 2f, -4f), cell, step);
        Check(g.Key(g.World(3, -2, 4)) == (3, -2, 4) && g.Key(g.World(-5, 7, -1) + new Vector3(0.1f, 0.1f, -0.1f)) == (-5, 7, -1), "Rasterschluessel und Lage sind umkehrbar, kleine Abweichungen rasten ein");
        Check(g.Snap(g.World(2, 4, 1) + new Vector3(0.2f, -0.1f, 0.2f)).IsEqualApprox(g.World(2, 4, 1)), "Snap setzt auf den naechsten Rasterpunkt");
        Check(BuildGrid.IsCell(2, -4) && !BuildGrid.IsCell(1, 0) && BuildGrid.IsEdge(1, 0) && BuildGrid.IsEdge(-2, -3) && !BuildGrid.IsEdge(1, -1) && !BuildGrid.IsEdge(0, 0),
            "Zellmitte = beide gerade, Kante = genau einer ungerade (auch negativ)");
        Check(BuildGrid.Quarter(0f) == 0 && BuildGrid.Quarter(91f) == 1 && BuildGrid.Quarter(-90f) == 3 && BuildGrid.Quarter(360f) == 0, "Vierteldrehung aus dem Winkel");
        Check(BuildGrid.Forward(0) == (0, -1) && BuildGrid.Forward(1) == (-1, 0) && BuildGrid.Forward(2) == (0, 1) && BuildGrid.Forward(-1) == (1, 0), "Blickrichtung je Vierteldrehung (vorne = -Z)");
        Check(g.CellOf(g.World(4, -6, 0) + new Vector3(0.4f, 0f, -0.4f)) == (2, -3), "Zelle eines Punkts");
        Check(g.HeightIndex(2f + 0.26f) == 1 && g.HeightIndexUp(2f + 0.04f) == 0 && g.HeightIndexUp(2f + 0.3f) == 1 && g.HeightIndexAbove(2f, 0.16f) == 1 && g.HeightIndexAbove(2f + 0.4f, 0.16f) == 2,
            "Hoehenstufen: naechste, auf oder darueber, klar darueber");
        Check(Mathf.IsEqualApprox(BuildCatalog.SnapYaw(100f, 90f), 90f) && Mathf.IsEqualApprox(BuildCatalog.SnapYaw(-10f, 15f), 345f) && Mathf.IsZeroApprox(BuildCatalog.SnapYaw(359f, 90f)),
            "Drehung rastet ein und bleibt in 0 bis 360");

        // Katalog: Moebel und Bauteile; der Kern fehlt; jede Kachel hat Namen und bekannte Kosten
        var entries = BuildCatalog.Entries(db, t);
        Check(entries.Select(e => e.Id).Distinct().Count() == entries.Count, "Katalog-Ids sind eindeutig (Moebel und Bauteile zusammen)");
        Check(entries.All(e => e.Kind != BuildKind.Part || !db.PartById[e.Id].Core) && db.BuildParts.Parts.Where(p => !p.Core).All(p => BuildCatalog.Find(entries, p.Id) is not null),
            "Alle Bauteile ausser dem Turmkern stehen im Katalog");
        Check(db.FurnitureData.Furniture.Where(f => f.Found || f.FromEquipment is not null || f.RepairFrom is not null).All(f => BuildCatalog.Find(entries, f.Id) is null),
            "Gefundenes und Reparierbares baut man nicht");
        Check(BuildCatalog.Find(entries, "stove_wood") is { Kind: BuildKind.Furniture, Later: false }, "Der Holzofen ist als Moebel setzbar");
        foreach (var e in entries)
        {
            Check(Tr(e.NameKey) != e.NameKey, $"Katalog '{e.Id}': Text {e.NameKey} vorhanden");
            Check(e.Cost.All(kv => kv.Value > 0 && Inventory.IsKnown(db, kv.Key)), $"Katalog '{e.Id}': Kosten aus bekanntem Material");
            Check(e.Cost.Count <= 3, $"Katalog '{e.Id}': hoechstens drei Materialien");
        }
        var categories = BuildCatalog.Categories(db, entries);
        Check(categories.SequenceEqual(db.BuildParts.Menu.Select(m => m.Id)) && categories.Count == 11, "Baumenue: alle Gruppen aus den Daten, in ihrer Reihenfolge und belegt");
        Check(entries.All(e => categories.Contains(e.Category)), "Jede Kachel liegt in einer Kategorie");
        foreach (var c in categories) Check(Tr(BuildCatalog.CategoryKey(c)) != BuildCatalog.CategoryKey(c), $"Text der Kategorie '{c}' vorhanden");
        var placeable = entries.Where(e => !e.Later).ToList();
        foreach (var slot in new[] { BuildCatalog.SlotFloor, BuildCatalog.SlotWall, BuildCatalog.SlotRailing, BuildCatalog.SlotInsert, BuildCatalog.SlotStair })
            Check(placeable.Any(e => e.Slot == slot && e.Unlock is null), $"Slot '{slot}': mindestens ein Bauteil ist von Anfang an setzbar");
        Check(placeable.Any(e => e.Kind == BuildKind.Furniture && e.Unlock is null), "Mindestens ein Moebel ist von Anfang an setzbar");

        // Sperren: sichtbar mit Grund, frei sobald die Bedingung gilt; «kommt spaeter» geht vor
        var start = new UnlockContext(0, 0, _ => false, _ => false);
        var late = new UnlockContext(99, 99, _ => true, _ => true);
        foreach (var e in entries)
        {
            var block = BuildCatalog.LockOf(db, e, start);
            Check(block.Locked == (e.Later || e.Unlock is not null), $"Katalog '{e.Id}': am Anfang genau dann gesperrt, wenn eine Bedingung dran haengt");
            if (!block.Locked) continue;
            Check(Tr(block.Key) != block.Key && (!block.ArgIsKey || Tr(block.Arg) != block.Arg), $"Katalog '{e.Id}': Sperrgrund {block.Key} hat Text");
            Check(BuildCatalog.LockOf(db, e, late).Locked == e.Later, $"Katalog '{e.Id}': mit allem freigeschaltet bleibt nur «kommt spaeter» gesperrt");
        }
        if (entries.FirstOrDefault(e => e.Unlock is { Rank: not null } && !e.Later) is { } ranked)
            Check(BuildCatalog.LockOf(db, ranked, start) is { Key: "BUILD_LOCK_RANK", ArgIsKey: true } &&
                  !BuildCatalog.LockOf(db, ranked, start with { Rank = ranked.Unlock!.Rank!.Value }).Locked, "Rang-Sperre nennt den Rang und faellt mit ihm");
        else Check(false, "Es gibt ein setzbares Teil mit Rang-Sperre");
        if (entries.FirstOrDefault(e => e.Unlock is { TowerStage: not null } && !e.Later) is { } staged)
            Check(BuildCatalog.LockOf(db, staged, start) == new BuildLock("BUILD_LOCK_STAGE", staged.Unlock!.TowerStage!.Value.ToString()) &&
                  !BuildCatalog.LockOf(db, staged, start with { TowerStage = staged.Unlock.TowerStage.Value }).Locked, "Turmstufen-Sperre nennt die Stufe und faellt mit ihr");
        else Check(false, "Es gibt ein setzbares Teil mit Turmstufen-Sperre");
        Check(entries.Any(e => e.Later) && BuildCatalog.LockOf(db, entries.First(e => e.Later), late).Key == BuildCatalog.LockLater, "Noch nicht Setzbares bleibt sichtbar («kommt spaeter»)");
        foreach (var key in new[] { "BUILD_LOCK_RANK", "BUILD_LOCK_STAGE", "BUILD_LOCK_CATALOG", "BUILD_LOCK_TAPE", "BUILD_LOCK_LATER" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Material: fehlt (vorher sichtbar), Zustand der Kachel, Rueckgabe
        var cost = new Dictionary<string, int> { ["wood"] = 4, ["scrap"] = 1 };
        var have = new Dictionary<string, int> { ["wood"] = 3 };
        var missing = BuildCatalog.Missing(cost, id => have.GetValueOrDefault(id));
        Check(missing.Count == 2 && missing["wood"] == 1 && missing["scrap"] == 1, "Fehlendes Material: je Material die fehlende Menge");
        Check(BuildCatalog.Missing(cost, _ => 9).Count == 0, "Genug Material: nichts fehlt");
        Check(BuildCatalog.State(default, cost, _ => 9) == BuildState.Ok && BuildCatalog.State(default, cost, _ => 0) == BuildState.Missing &&
              BuildCatalog.State(new BuildLock(BuildCatalog.LockLater), cost, _ => 9) == BuildState.Locked, "Zustand der Kachel: frei, Material fehlt, gesperrt");
        var refund = BuildCatalog.Refund(cost, t.F("build.deconstruct_refund"));
        Check(refund.Count == 2 && refund["wood"] == 4 && refund["scrap"] == 1, "Abbauen gibt die vollen Kosten zurueck");
        Check(BuildCatalog.Refund(cost, 0.75f) is { Count: 1 } part75 && part75["wood"] == 3 && BuildCatalog.Refund(cost, 0f).Count == 0, "Rueckgabe-Anteil rundet je Material ab");
        var cap = t.F("carry.base_capacity");
        var slots = Stockpile.SlotCount(db, t);
        var none = new Dictionary<string, int>();
        var full = new Inventory();
        full.Add(db, "stone", 100000, cap);
        Check(BuildCatalog.RefundFits(db, refund, new Inventory(), cap, none, slots, false), "Rueckgabe passt in einen leeren Rucksack");
        Check(!BuildCatalog.RefundFits(db, refund, full, cap, none, slots, false), "Voller Rucksack ausser Reichweite des Lagers: Abbau wird verweigert");
        Check(BuildCatalog.RefundFits(db, refund, full, cap, none, slots, true), "Voller Rucksack am Lager: der Rest geht ins Lager");
        Check(!BuildCatalog.RefundFits(db, refund, full, cap, none, 0, true), "Voller Rucksack und volles Lager: Abbau wird verweigert");

        // Regeln fuers Setzen: gedachte Welt mit ebenem Grund auf Hoehe 0 oder ganz ohne Grund
        var grid = new BuildGrid(Vector3.Zero, cell, step);
        TestWallCorners(t, grid);
        BuildRules.Probe air = (_, _) => null;
        BuildRules.Probe ground = (from, length) => from.Y >= 0f && from.Y - length <= 0f ? 0f : null;
        var parts = db.PartById;
        string Try(string id, int x2, int z2, int h, float yaw, IEnumerable<Placed> pieces, BuildRules.Probe probe) =>
            BuildRules.PartProblem(db, t, grid, parts[id], grid.World(x2, z2, h), yaw, pieces, probe);
        Placed Put(int uid, string id, int x2, int z2, int h, float yaw = 0f) => new(uid, id, grid.World(x2, z2, h), yaw);
        var needed = new[] { "floor_planks", "wall_planks", "wall_door_frame", "wall_window_large", "door_plank", "window_cross", "railing_wood", "stair_straight" };
        Check(needed.All(parts.ContainsKey), "Bauteile fuer die Regelpruefung vorhanden");
        if (!needed.All(parts.ContainsKey)) return;

        var floorA = Put(1, "floor_planks", 0, 0, 1);
        Check(Try("floor_planks", 0, 0, 1, 0f, System.Array.Empty<Placed>(), ground) == "", "Boden eine Stufe ueber dem Grund liegt auf");
        Check(Try("floor_planks", 0, 0, 0, 0f, System.Array.Empty<Placed>(), ground) == BuildRules.BadOccupied, "Boden buendig im Grund: belegt");
        Check(Try("floor_planks", 0, 0, 4, 0f, System.Array.Empty<Placed>(), ground) == BuildRules.BadFloor, "Boden hoch in der Luft ohne Nachbar: keine Auflage");
        Check(Try("floor_planks", 0, 0, 1, 0f, new[] { floorA }, ground) == BuildRules.BadOccupied, "Zwei Boeden in derselben Zelle: belegt");
        Check(Try("floor_planks", 2, 0, 1, 0f, new[] { floorA }, air) == "" && Try("floor_planks", 0, -2, 1, 0f, new[] { floorA }, air) == "", "Boden neben einem Boden liegt auf (Plattform verlaengern)");
        Check(Try("floor_planks", 4, 0, 1, 0f, new[] { floorA }, air) == BuildRules.BadFloor && Try("floor_planks", 2, 2, 1, 0f, new[] { floorA }, air) == BuildRules.BadFloor,
            "Boden mit Luecke oder nur ueber Eck: keine Auflage");
        Check(Try("floor_planks", 2, 0, 2, 0f, new[] { floorA }, air) == BuildRules.BadFloor, "Boden neben einem Boden auf anderer Hoehe: keine Auflage");
        Check(Try("floor_planks", 1, 0, 1, 0f, System.Array.Empty<Placed>(), ground) == BuildRules.BadGrid, "Boden auf einer Kante: passt nicht ins Raster");
        // Turmplattform daneben: Der Taststrahl trifft nur in der Nachbarzelle (x = 1 m) auf Hoehe der Plattform.
        BuildRules.Probe deck = (from, length) => Mathf.Abs(from.X - cell) < 0.01f && from.Y >= 3f && from.Y - length <= 3f ? 3f : null;
        Check(Try("floor_planks", 0, 0, grid.HeightIndex(3f), 0f, System.Array.Empty<Placed>(), deck) == "", "Boden dockt an fremde Geometrie daneben an (Turmplattform)");
        Check(Try("floor_planks", 2, 0, grid.HeightIndex(3f), 0f, System.Array.Empty<Placed>(), deck) == BuildRules.BadOccupied, "Wo die Turmplattform liegt, ist belegt");

        var wallA = Put(2, "wall_planks", 1, 0, 1, 270f);
        Check(Try("wall_planks", 1, 0, 1, 270f, new[] { floorA }, air) == "" && Try("wall_planks", -1, 0, 1, 90f, new[] { floorA }, air) == "" &&
              Try("wall_planks", 0, 1, 1, 180f, new[] { floorA }, air) == "", "Wand an jeder Kante eines Bodens");
        Check(Try("wall_planks", 3, 0, 1, 270f, new[] { floorA }, air) == BuildRules.BadWall, "Wand ohne Boden an der Kante: keine Auflage");
        Check(Try("wall_planks", 1, 0, 2, 270f, new[] { floorA }, air) == BuildRules.BadWall, "Wand ueber dem Boden schwebend: keine Auflage");
        Check(Try("wall_planks", 5, 0, 0, 270f, System.Array.Empty<Placed>(), ground) == "", "Wand direkt auf festem Grund");
        Check(Try("wall_planks", 1, 0, 1, 270f, new[] { floorA, wallA }, air) == BuildRules.BadOccupied && Try("railing_wood", 1, 0, 1, 270f, new[] { floorA, wallA }, air) == BuildRules.BadOccupied,
            "Kante mit Wand: weder zweite Wand noch Gelaender");
        Check(Try("railing_wood", 0, -1, 1, 0f, new[] { floorA, wallA }, air) == "", "Gelaender an einer freien Kante des Bodens");
        Check(Try("wall_planks", 0, 0, 1, 0f, new[] { floorA }, air) == BuildRules.BadGrid, "Wand in der Zellmitte: passt nicht ins Raster");
        // Decke: Boden ueber der Zelle, eine Wand unter seiner Kante traegt ihn.
        var ceiling = grid.HeightIndex(grid.World(0, 0, 1).Y + t.F("build.wall_height_m") + t.F("build.place.floor_thickness_m"));
        Check(Try("floor_planks", 0, 0, ceiling, 0f, new[] { floorA, wallA }, air) == "" && Try("floor_planks", 2, 0, ceiling, 0f, new[] { floorA, wallA }, air) == "",
            "Decke liegt auf der Wand unter ihrer Kante (beidseits der Wand)");
        Check(Try("floor_planks", 0, 0, ceiling, 0f, new[] { floorA }, air) == BuildRules.BadFloor && Try("floor_planks", 0, 0, ceiling + 1, 0f, new[] { floorA, wallA }, air) == BuildRules.BadFloor,
            "Decke ohne Wand oder auf falscher Hoehe: keine Auflage");

        // Waende drehen ihre Vorderseite vom Boden weg; ohne Boden oder mit Boden auf beiden Seiten entscheidet der Spieler.
        float Out(int x2, int z2, float yaw, params Placed[] around) => BuildRules.FaceOut(db, grid, grid.World(x2, z2, 1), yaw, around);
        Check(Out(0, -1, 0f, floorA) == 180f && Out(0, 1, 0f, floorA) == 0f && Out(1, 0, 0f, floorA) == 90f && Out(-1, 0, 0f, floorA) == 270f, "Wand: Vorderseite schaut vom Boden weg");
        Check(Out(0, -1, 0f) == 0f && Out(1, 0, 270f, floorA, Put(6, "floor_planks", 2, 0, 1)) == 270f, "Wand: ohne Boden und zwischen zwei Boeden bleibt die Drehung");

        foreach (var path in new[] { "max_drop_m", "height_m", "sink_m", "inset_m", "max_rows" }) Check(t.Has($"build.footing.{path}") && t.F($"build.footing.{path}") > 0f, $"tuning 'build.footing.{path}' vorhanden und positiv");
        foreach (var path in new[] { "wall_a", "wall_b", "pier" }) Check(World.ModelLib.Exists(t.S($"build.footing.{path}")), $"Sockel: Modell '{path}' da");
        var one = Footings.Around(new HashSet<(int, int, int)> { (0, 0, 1) });
        var row = Footings.Around(new HashSet<(int, int, int)> { (0, 0, 1), (2, 0, 1) });
        Check(one.Count(s => !s.Pier) == 4 && one.Count(s => s.Pier) == 4 && row.Count(s => !s.Pier) == 6 && row.Count(s => s.Pier) == 4, "Sockel: Mauer nur unter Aussenraendern, Pfeiler nur an Ecken");

        foreach (var path in new[] { "rise_m", "depth_m", "start_m", "max", "width_m", "clear_up_m" }) Check(t.F($"build.door_step.{path}") > 0f, $"tuning 'build.door_step.{path}' positiv");
        Check(t.FArr("build.door_step.size_m") is { Length: 3 } && World.ModelLib.Exists(t.S("build.door_step.model")) && t.F("build.door_step.rise_m") <= t.F("cats.step_m") && t.F("build.door_step.rise_m") < t.F("player.step_height_m"),
            "Tuerstufen: Modell da, Spieler und Katze kommen hinauf");
        var flight = DoorSteps.Flight(0.58f, _ => 0f, 0.24f, 0.3f, 0.2f, 6);
        Check(flight.Count == 2 && Mathf.IsEqualApprox(flight[0].Top, 0.58f * 2f / 3f) && Mathf.IsEqualApprox(flight[1].Out, 0.5f), "Tuerstufen: zwei gleiche Stufen auf 58 cm");
        Check(DoorSteps.Flight(0.2f, _ => 0f, 0.24f, 0.3f, 0.2f, 6).Count == 0 && DoorSteps.Flight(3f, _ => 0f, 0.24f, 0.3f, 0.2f, 6).Count == 0 && DoorSteps.Flight(0.58f, d => -0.3f * d, 0.24f, 0.3f, 0.2f, 6).Count > 2,
            "Tuerstufen: keine auf Schritthoehe, keine statt einer Treppe, am Hang mehr");

        var frame = Put(3, "wall_door_frame", 0, -1, 1);
        var door = Put(4, "door_plank", 0, -1, 1);
        Check(Try("door_plank", 0, -1, 1, 0f, new[] { floorA, frame }, air) == "", "Tuer in einen Tuerrahmen");
        Check(Try("door_plank", 1, 0, 1, 0f, new[] { floorA, wallA }, air) == BuildRules.BadFrame && Try("door_plank", -1, 0, 1, 0f, new[] { floorA }, air) == BuildRules.BadFrame,
            "Tuer ohne passenden Rahmen: geht nicht");
        Check(Try("window_cross", 0, -1, 1, 0f, new[] { floorA, frame }, air) == BuildRules.BadFrame, "Fenster passt nicht in einen Tuerrahmen");
        Check(Try("door_plank", 0, -1, 1, 0f, new[] { floorA, frame, door }, air) == BuildRules.BadOccupied, "Zweite Tuer im selben Rahmen: belegt");
        Check(Try("window_cross", -1, 0, 1, 90f, new[] { floorA, Put(5, "wall_window_large", -1, 0, 1, 90f) }, air) == "", "Fenster in eine Wand mit passender Oeffnung");
        Check(BuildRules.FrameFor(db, grid, parts["door_plank"], door.Pos, new[] { floorA, frame }) == frame && BuildRules.FrameFor(db, grid, parts["door_plank"], wallA.Pos, new[] { wallA }) is null,
            "Der Einsatz findet seinen Rahmen");

        Check(Try("stair_straight", 0, 1, 1, 0f, new[] { floorA }, air) == "" && Try("stair_straight", 7, 0, 0, 90f, System.Array.Empty<Placed>(), ground) == "", "Treppe: Antritt an einem Boden oder auf festem Grund");
        Check(Try("stair_straight", 7, 0, 4, 90f, System.Array.Empty<Placed>(), ground) == BuildRules.BadWall, "Treppe in der Luft: keine Auflage");
        var stairA = Put(6, "stair_straight", 0, 1, 1);
        Check(Try("stair_straight", 0, 1, 1, 0f, new[] { floorA, stairA }, air) == BuildRules.BadOccupied && Try("stair_straight", 0, 1, 1, 180f, new[] { floorA, stairA }, air) == "",
            "Zwei Treppen am selben Antritt nur in verschiedene Richtungen");
        Check(entries.Where(e => e.Later && e.Kind == BuildKind.Part).All(e => BuildRules.PartProblem(db, t, grid, parts[e.Id], grid.World(0, 0, 1), 0f, System.Array.Empty<Placed>(), ground).Length > 0),
            "Was noch nicht setzbar ist, lehnen auch die Regeln ab");

        // Abbauen: geht immer, ausser die Wand traegt noch einen Einsatz
        Check(BuildRules.DismantleProblem(db, grid, frame, new[] { floorA, frame, door }) == BuildRules.BadHasInsert, "Rahmen mit Tuer: zuerst die Tuer ausbauen");
        Check(BuildRules.DismantleProblem(db, grid, frame, new[] { floorA, frame }) == "" && BuildRules.DismantleProblem(db, grid, door, new[] { floorA, frame, door }) == "" &&
              BuildRules.DismantleProblem(db, grid, floorA, new[] { floorA, frame, door, wallA }) == "", "Tuer, leerer Rahmen und Boden lassen sich abbauen");
        Check(BuildRules.DismantleProblem(db, grid, new Placed(9, "chair_wood", Vector3.Zero, 0f), new[] { floorA }) == "", "Moebel lassen sich immer abbauen");
        foreach (var key in new[] { BuildRules.BadGrid, BuildRules.BadOccupied, BuildRules.BadFloor, BuildRules.BadWall, BuildRules.BadFrame, BuildRules.BadHasInsert, "BUILD_BAD_GROUND", "BUILD_BAD_BLOCKED" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Gestalt: jedes setzbare Teil ist sichtbar und greifbar; Tuerrahmen laesst den Durchgang frei, die Treppe ist begehbar
        foreach (var e in placeable)
        {
            var shape = e.Kind == BuildKind.Furniture ? BuildShapes.Furniture(t, db.FurnitureById[e.Id]) : BuildShapes.Part(t, parts[e.Id]);
            Check(shape.Visual.Count > 0 && shape.Visual.All(b => b.Size.X > 0f && b.Size.Y > 0f && b.Size.Z > 0f), $"Gestalt '{e.Id}': sichtbare Quader mit positiver Groesse");
            Check(shape.Solid.All(b => b.Size.X > 0f && b.Size.Y > 0f && b.Size.Z > 0f) && (shape.Solid.Count > 0 || shape.Ramp is not null || e.Slot is BuildCatalog.SlotInsert or BuildCatalog.SlotDeco or BuildCatalog.SlotPath || shape.Leaf is not null),
                $"Gestalt '{e.Id}': steht im Weg (ausser Einsaetze, Anbauteile, Wege, Fluegel)");
            if (e.Kind == BuildKind.Furniture)
            {
                var f = db.FurnitureById[e.Id];
                Check(f.Footprint.Length == 2 && f.Footprint.All(v => v > 0f) && (f.HeightM ?? 1f) > 0f, $"Moebel '{e.Id}': Grundflaeche und Hoehe positiv");
                Check(f.Model is null || ModelLib.Exists(f.Model), $"Moebel '{e.Id}': Modell '{f.Model}' vorhanden");
            }
            else if (e.Slot is BuildCatalog.SlotWall or BuildCatalog.SlotRailing)
            {
                var (min, max) = BuildVisual.Bounds(shape.Solid);
                Check(Mathf.IsEqualApprox(max.X - min.X, cell) && Mathf.IsZeroApprox(min.Y) && Mathf.IsEqualApprox(max.Y, BuildRules.WallHeight(t, parts[e.Id])),
                    $"Gestalt '{e.Id}': eine Zelle breit, steht auf der Kante, richtige Hoehe");
            }
        }
        bool Blocks(BuildShape shape, Vector3 p) => shape.Solid.Any(b => (p - b.Center).Abs() is var d && d.X < b.Size.X / 2f && d.Y < b.Size.Y / 2f && d.Z <= b.Size.Z / 2f);
        var walkThrough = new Vector3(0f, t.F("player.capsule_height_m") / 2f, 0f);
        Check(!Blocks(BuildShapes.Part(t, parts["wall_door_frame"]), walkThrough) && Blocks(BuildShapes.Part(t, parts["wall_planks"]), walkThrough) &&
              Blocks(BuildShapes.Part(t, parts["wall_window_large"]), walkThrough), "Durch den Tuerrahmen geht man, durch Wand und Fensterwand nicht");
        Check(BuildShapes.Part(t, parts["door_plank"]) is { Solid.Count: 0, Leaf: not null }, "Die Tuer ist ein Fluegel: offen nie im Weg");
        var floorShape = BuildShapes.Part(t, parts["floor_planks"]);
        Check(BuildVisual.Bounds(floorShape.Solid) is var fb && Mathf.IsZeroApprox(fb.Max.Y) && Mathf.IsEqualApprox(fb.Max.X - fb.Min.X, cell) && Mathf.IsEqualApprox(fb.Max.Z - fb.Min.Z, cell),
            "Boden: eine Zelle gross, Oberkante im Ursprung");
        var ramp = BuildShapes.Ramp(t, parts["stair_straight"]);
        Check(Mathf.IsEqualApprox(ramp.Rise, t.F("build.level_height_m")) && Whole(ramp.Run / cell) && ramp.Run >= cell, "Treppe: steigt eine Ebene, Lauf in ganzen Zellen");
        Check(Mathf.RadToDeg(Mathf.Atan2(ramp.Rise, ramp.Run + ramp.LeadIn)) < 45f, "Treppe: die Rampe ist flacher als 45 Grad (begehbar)");
        Check(BuildShapes.Opening(t, "door") is { Sill: 0f } && BuildShapes.Opening(t, "window_small") is { } ws && BuildShapes.Opening(t, "window_large") is { } wl &&
              ws.Width < wl.Width && wl.Sill + wl.Height < t.F("build.wall_height_m") && wl.Width < cell && BuildShapes.Opening(t, null) is null, "Oeffnungen: Tuer ohne Bruestung, Fenster passen in die Wand");
        Check(db.BuildParts.Parts.Where(p => p.Slot == BuildCatalog.SlotInsert).All(p => BuildShapes.Opening(t, p.Fits) is not null) &&
              db.BuildParts.Parts.Where(p => p.Opening is not null).All(p => BuildShapes.Opening(t, p.Opening) is not null), "Jede Oeffnung und jeder Einsatz hat Masse");
        Check(BuildShapes.MainColor(t, new Dictionary<string, int> { ["wood"] = 1 }) == BuildShapes.Rgb(t.FArr("build.place.colors.wood")) &&
              BuildShapes.MainColor(t, none) == BuildShapes.Rgb(t.FArr("build.place.colors.default")), "Platzhalterfarbe folgt dem ersten Material der Kosten");

        TestBasebuild(t, entries);

        // Einfache Teile kosten nur Holz und wenig: Damit faengt man an.
        foreach (var id in new[] { "floor_planks", "wall_planks", "wall_door_frame", "railing_wood", "stair_ladder", "crate_storage", "chair_wood" })
            Check(BuildCatalog.Find(entries, id) is { Unlock: null } basic && basic.Cost.Keys.SequenceEqual(new[] { "wood" }) && basic.Cost["wood"] <= 4, $"'{id}' kostet hoechstens 4 Holz und sonst nichts");

        // Texte
        foreach (var key in new[]
                 {
                     UI.BuildTab.Title, "BUILD_TILE_COST", "BUILD_TAB_HINT", "HUD_BUILD_MISSING", "HUD_BUILD_FAR", "HUD_BUILD_LOCKED", "HUD_BUILD_LIMIT",
                     "HUD_BUILD_NO_ROOM", "HUD_BUILD_CARRY", "BUILD_PROMPT_FURNITURE", "BUILD_PROMPT_PART", "HUD_TOO_FAR", "HUD_REPAIR_MISSING",
                 })
            Check(Tr(key) != key, $"Text {key} vorhanden");
        Check(BuildCatalog.Describe(0) == "0" && BuildCatalog.Describe(12) == "12", "Testausgabe: Anzahl gesetzter Teile");

        // Spielstand: Liste built; alte Staende ohne das Feld laden leer; Unbekanntes faellt weg
        var save = new Save.SaveData
        {
            Built =
            {
                new Save.BuiltSave { Id = "floor_planks", Pos = new[] { 1f, 2.5f, -3f }, YawDeg = 90f },
                new Save.BuiltSave { Id = "chair_wood", Pos = new[] { 4.25f, 0.4f, 6f }, YawDeg = 45f },
                new Save.BuiltSave { Id = "gibt_es_nicht", Pos = new[] { 0f, 0f, 0f } },
                new Save.BuiltSave { Id = "workbench", Pos = new[] { 0f, 0f, 0f } },
            },
        };
        var back = Save.SaveService.RoundTrip(save);
        Check(back is { Built.Count: 4 } && back.Built[0] is { Id: "floor_planks", YawDeg: 90f } && back.Built[0].Pos.SequenceEqual(new[] { 1f, 2.5f, -3f }) &&
              back.Built[1] is { Id: "chair_wood", YawDeg: 45f }, "Gebaute Teile bleiben im Spielstand erhalten");
        Check(back is not null && BuildService.FromSave(entries, back.Built).Select(b => b.Id).SequenceEqual(new[] { "floor_planks", "chair_wood" }),
            "Beim Laden fallen unbekannte Teile und die fruehere Werkbank weg");
        Check(Save.SaveService.FromJson("{\"storage\":{\"items\":{\"wood\":1}}}") is { Built.Count: 0 } && !BuildService.FromSave(entries, null).Any(), "Alter Spielstand ohne das Feld: nichts gebaut");
        save.Built.Add(new Save.BuiltSave { Id = "chair_wood", Pos = new[] { 1f } });
        save.GameCode = db.GameCode;
        save.World.Day = 1;
        Check(Save.SaveService.Check(save).Length > 0, "Spielstand mit kaputter Lage eines Teils wird abgelehnt");

        // Auftraege: built zaehlt Ereignisse
        Check(QuestRules.Types.Contains(QuestRules.Built) && QuestRules.CounterKey(QuestRules.Built, "chair_wood") == "built:chair_wood", "Zielart built hat einen Zaehler je Teil");
        Check(db.QuestLine.Quests.Any(q => q.Goal.Type == QuestRules.Built), "Die Auftragsreihe fuehrt durchs Bauen");
    }
}
