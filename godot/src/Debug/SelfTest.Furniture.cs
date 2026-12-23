using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>
/// Selbsttest fuer Moebel mit Funktion (<c>Build/BuildService.Furniture.cs</c>): Tuning-Pfade, welche Moebel was koennen,
/// Lagerplaetze aus gesetzten Kisten, Abbauregel der Kiste, Lampe nach Uhrzeit, Texte.
/// </summary>
public partial class SelfTest
{
    private void TestFurnitureUse()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        const string light = "build.function.light";
        Check(t.Has($"{light}.tag") && t.S($"{light}.tag").Length > 0, $"tuning '{light}.tag' vorhanden");
        foreach (var path in new[] { $"{light}.energy", $"{light}.range_m", $"{light}.attenuation", $"{light}.update_s" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.Has($"{light}.offset_y_m") && t.F($"{light}.offset_y_m") >= 0f, $"tuning '{light}.offset_y_m' vorhanden");
        Check(t.Has($"{light}.color") && t.FArr($"{light}.color") is { Length: 3 }, $"tuning '{light}.color' hat 3 Werte");
        Check(t.Has($"{light}.shadow"), $"tuning '{light}.shadow' vorhanden");
        Check(t.B($"{light}.indoor.shadow") && t.F($"{light}.indoor.shadow_blur") > 0f && t.F($"{light}.indoor.fade_begin_m") > t.F("build.hearth.light_range_m") && t.F($"{light}.indoor.fade_length_m") > 0f,
            "Licht unter einem Dach: mit Schatten (scheint nicht durch Waende), blendet in der Ferne aus");

        // Bewohnte Haeuser: Ofenrohr, Rauch, helle Fenster
        const string hearth = "build.hearth";
        foreach (var path in new[] { "pipe_m", "cap_m", "max_m", "probe_m", "rebuild_s", "middle_m", "light_range_m", "light_energy", "flicker_share", "flicker_hz", "day_share", "flame_day", "window_reach_m",
                     "window_up_m", "window_glow", "window_fade_m", "smoke.puffs", "smoke.height_m", "smoke.drift_m", "smoke.wobble_m", "smoke.speed", "smoke.opacity", "smoke.visible_m" })
            Check(t.Has($"{hearth}.{path}") && t.F($"{hearth}.{path}") > 0f, $"tuning '{hearth}.{path}' vorhanden und positiv");
        Check(t.FArr($"{hearth}.fire_m").Length == 3 && t.FArr($"{hearth}.light_color").Length == 3 && t.FArr($"{hearth}.window_color").Length == 3 && t.FArr($"{hearth}.smoke.size_m").Length == 2
              && t.FArr($"{hearth}.smoke.color_base").Length == 3 && t.FArr($"{hearth}.smoke.color_top").Length == 3, "Ofen und Rauch: Lage, Farben und Groessen vollstaendig");
        Check(World.ModelLib.Exists(t.S($"{hearth}.pipe")) && World.ModelLib.Exists(t.S($"{hearth}.cap")), "Ofenrohr und Haube haben ein Modell");
        Check(db.FurnitureById["stove_wood"].FlueM is { Length: 3 } flue && Mathf.IsEqualApprox(flue[1], db.FurnitureById["stove_wood"].HeightM ?? 0f), "Holzofen: Rohr setzt auf der Ofenplatte an");
        Check(db.FurnitureById["fireplace"] is { FlueM.Length: 3, FireM.Length: 3, LightM.Length: 3, FireScale: > 0f and < 1f }, "Steinkamin: Rauchabzug, Flammen und Licht vollstaendig");
        Check(t.F($"{hearth}.probe_m") > db.PartById.Values.Where(p => p.Slot == "roof").Max(p => p.HeightM ?? 0f) + t.F("build.roof.eave_m"), "Ofenrohr sucht hoeher als das hoechste Dach");
        const string sit = "build.function.sit";
        Check(t.Has($"{sit}.tag") && t.S($"{sit}.tag").Length > 0, $"tuning '{sit}.tag' vorhanden");
        foreach (var path in new[] { $"{sit}.seat_height_m", $"{sit}.eye_drop_m", $"{sit}.stand_offset_m", $"{sit}.leg_angle_deg" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.F($"{sit}.eye_drop_m") < t.F("player.eye_height_m"), "Im Sitzen bleibt der Blick ueber dem Boden");
        Check(FurnitureRules.Interactive(FurnitureUse.Sit), "Sitzmoebel: E setzt sich hin");

        // Kleinzeug: steht auf der Tischplatte, kommt mit und dreht mit; auf dem Teppich, daneben oder darueber nicht
        {
            var desk = db.FurnitureById["table_long"];
            var top = BuildShapes.Furniture(t, desk).Solid.Max(b => b.Center.Y + b.Size.Y / 2f);
            var table = new Placed(1, "table_long", new Vector3(3f, 1f, -2f), 90f);
            var cup = new Placed(2, "coffee_set", table.Pos + new Vector3(0.1f, top, 0.6f), 30f); // Tisch quer: laengs ist jetzt Z
            Check(FurnitureRules.RestsOn(t, desk, table, cup) && !FurnitureRules.RestsOn(t, desk, table, cup with { Pos = table.Pos + new Vector3(0.6f, top, 0.1f) }) &&
                  !FurnitureRules.RestsOn(t, desk, table, cup with { Pos = cup.Pos + Vector3.Up * 0.3f }), "Kleinzeug steht auf dem Tisch");
            Check(!FurnitureRules.RestsOn(t, db.FurnitureById["rug_long"], table with { Id = "rug_long" }, cup with { Pos = table.Pos + Vector3.Up * 0.03f }), "Ein Teppich traegt nichts mit");
            Check(new[] { "table_small", "table_long", "picnic_table", "dresser" }.All(i => db.FurnitureById[i].TopFree) && !db.FurnitureById["kitchen_counter"].TopFree && !db.FurnitureById["stove_wood"].TopFree,
                "Kleinzeug nur auf freie Platten");
            var (at, yaw) = FurnitureRules.Ride(table, new Vector3(0f, 2f, 0f), 180f, cup);
            Check(at.DistanceTo(new Vector3(0.6f, 2f + top, -0.1f)) < 0.001f && Mathf.IsEqualApprox(yaw, 120f), $"Kleinzeug dreht mit dem Tisch mit ({at}, {yaw})");
            Check(db.FurnitureById.Values.Count(f => Mathf.Max(f.Footprint[0], f.Footprint[1]) <= t.F("build.furniture_small_m")) >= 10 &&
                  t.F("build.furniture_small_snap_m") < t.F("build.furniture_snap_m"), "Kleinzeug rastet feiner ein");
        }
        foreach (var path in new[] { "interact.range_m", "interact.host_range_slack_m", "storage.hud_radius_m", "build.station_radius_m", "cook.menu_radius_m" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");

        // Wandmoebel: haengen an der Wand, Front in den Raum, setzbar im Baumenue
        const string wall = "build.wall_items";
        foreach (var path in new[] { "snap_m", "gap_m", "corner_inset_m", "reach_m", "slide_m", "normal_y_max", "facing_min", "search_m" })
            Check(t.Has($"{wall}.{path}") && t.F($"{wall}.{path}") > 0f, $"tuning '{wall}.{path}' vorhanden und positiv");
        Check(WallRules.YawOf(Vector3.Back) == 0f && WallRules.YawOf(Vector3.Right) == 90f && WallRules.YawOf(Vector3.Left) == 270f, "Wandmoebel: Front schaut entlang der Wandnormale");
        var hung = WallRules.Snap(new Vector3(1.23f, 33.98f, -4.95f), 0f, 0.8f, 0.3f, 0.005f, 0.1f, 32.5f);
        Check(hung.IsEqualApprox(new Vector3(1.2f, 33.6f, -4.795f)), $"Wandmoebel: Raster entlang der Wand und in der Hoehe ({hung})");
        var near = WallRules.Around(2).ToList();
        Check(near.Count == 12 && near.Take(4).All(s => Mathf.Abs(s.U) + Mathf.Abs(s.V) == 1), "Wandmoebel: naechste freie Stelle zuerst");
        var shelf = new Vector3(1.2f, 0.8f, 0.3f);
        Check(WallRules.Overlap(Vector3.Zero, 0f, shelf, new Vector3(0.5f, 0.2f, 0f), 0f, shelf, 0.03f) && !WallRules.Overlap(Vector3.Zero, 0f, shelf, new Vector3(1.2f, 0f, 0f), 0f, shelf, 0.03f)
              && !WallRules.Overlap(Vector3.Zero, 0f, shelf, new Vector3(0f, 0.8f, 0f), 0f, shelf, 0.03f), "Wandmoebel: Kante an Kante geht, uebereinander nicht");
        foreach (var f in db.FurnitureById.Values.Where(f => f.WallMounted))
            Check(BuildCatalog.Find(BuildCatalog.Entries(db, t), f.Id) is null or { OnWall: true, Later: false }, $"Wandmoebel '{f.Id}' ist setzbar");

        // Wer kann was: allein aus furniture.json
        var expect = new Dictionary<string, FurnitureUse>
        {
            ["crate_storage"] = FurnitureUse.Storage, ["fireproof_chest"] = FurnitureUse.Storage, ["shelf_wall"] = FurnitureUse.Storage,
            ["bed_cot"] = FurnitureUse.Sleep, ["bed_wood"] = FurnitureUse.Sleep, ["hammock"] = FurnitureUse.Sleep,
            ["stove_wood"] = FurnitureUse.Cook, ["lamp_oil"] = FurnitureUse.Light,
            ["lamp_string"] = FurnitureUse.Light, ["monitor_desk"] = FurnitureUse.None, ["chair_wood"] = FurnitureUse.Sit, ["map_table"] = FurnitureUse.Map, ["weather_station"] = FurnitureUse.Forecast, ["wall_clock"] = FurnitureUse.Clock, ["armchair"] = FurnitureUse.Sit, ["table_small"] = FurnitureUse.None,
        };
        foreach (var (id, use) in expect)
            Check(db.FurnitureById.ContainsKey(id) && FurnitureRules.UseOf(db, t, id) == use, $"Moebel '{id}': Funktion {use}");
        Check(FurnitureRules.UseOf(db, t, "gibt_es_nicht") == FurnitureUse.None && FurnitureRules.UseOf(db, t, "floor_planks") == FurnitureUse.None,
            "Bauteile und Unbekanntes haben keine Funktion");
        Check(FurnitureRules.Interactive(FurnitureUse.Storage) && FurnitureRules.Interactive(FurnitureUse.Sleep) && FurnitureRules.Interactive(FurnitureUse.Cook) &&
              !FurnitureRules.Interactive(FurnitureUse.Light) && !FurnitureRules.Interactive(FurnitureUse.None), "Lager, Bett und Ofen bedient man, Lampe und Deko nicht");

        // Die bedienbaren Moebel stehen als Moebel im Katalog (setzbar oder mit Schloss), mit Namen
        var entries = BuildCatalog.Entries(db, t);
        foreach (var id in new[] { "crate_storage", "bed_cot", "bed_wood", "stove_wood", "lamp_oil" })
            Check(BuildCatalog.Find(entries, id) is { Kind: BuildKind.Furniture } e && Tr(e.NameKey) != e.NameKey, $"'{id}' steht als Moebel im Katalog und hat einen Namen");
        Check(db.FurnitureById.Values.Where(f => FurnitureRules.UseOf(t, f) == FurnitureUse.Cook).All(f => f.Id != t.S("cook.station")),
            "Kein Ofen heisst wie die feste Kochstelle");

        // Lager: gesetzte Kisten erhoehen die Plaetze, eine Kiste geht nur weg, wenn der Bestand danach noch passt
        var crate = db.FurnitureById["crate_storage"].StorageSlots ?? 0;
        var chest = db.FurnitureById["fireproof_chest"].StorageSlots ?? 0;
        var baseSlots = Stockpile.SlotCount(db, t);
        Check(crate > 0 && FurnitureRules.StorageSlots(db, "crate_storage") == crate && FurnitureRules.StorageSlots(db, "bed_cot") == 0 &&
              FurnitureRules.StorageSlots(db, "floor_planks") == 0, "storage_slots kommt aus furniture.json, alles andere bringt 0");
        Check(Stockpile.ExtraSlots(db, System.Array.Empty<string>()) == 0 && Stockpile.ExtraSlots(db, new[] { "crate_storage" }) == crate &&
              Stockpile.ExtraSlots(db, new[] { "crate_storage", "floor_planks", "fireproof_chest", "crate_storage", "gibt_es_nicht" }) == 2 * crate + chest,
            "Plaetze aus gesetzten Teilen: Summe der Lagermoebel");
        var material = db.Materials.Materials.First();
        var full = new Dictionary<string, int>();
        var room = Stockpile.RoomFor(db, full, baseSlots, material.Id);
        Check(Stockpile.RoomFor(db, full, baseSlots + crate, material.Id) == room + crate * material.Stack, "Eine gesetzte Kiste gibt Platz fuer weitere Stapel");
        full[material.Id] = baseSlots * material.Stack;
        Check(Stockpile.FitsWithout(db, full, baseSlots + crate, crate), "Kiste abbauen: geht, wenn der Bestand in den Rest passt");
        full[material.Id] += 1;
        Check(Stockpile.SlotsUsed(db, full) == baseSlots + 1 && !Stockpile.FitsWithout(db, full, baseSlots + crate, crate), "Kiste abbauen: geht nicht, wenn das Lager danach ueberfuellt waere");
        Check(Stockpile.FitsWithout(db, full, baseSlots + 2 * crate, crate) && Stockpile.FitsWithout(db, full, baseSlots + crate, 0) && Stockpile.FitsWithout(db, full, baseSlots + crate, -3),
            "Kiste abbauen: eine zweite Kiste haelt den Bestand; ohne Plaetze gibt es nichts zu pruefen");
        Check(Stockpile.FitsWithout(db, new Dictionary<string, int>(), baseSlots + crate, crate), "Leeres Lager: jede Kiste darf weg");

        // Lampe: nachts an, mittags aus (gleiche Blende wie die Kabinenlampe)
        var lamp = db.Daylight.Lamp;
        Check(DayLight.LampFactor(lamp, 23f) > 0.99f && DayLight.LampFactor(lamp, 2f) > 0.99f && DayLight.LampFactor(lamp, 12f) <= 0f,
            "Die Lampe brennt nachts voll und ist mittags aus");
        Check(t.F($"{light}.range_m") > t.F($"{light}.offset_y_m"), "Das Licht der Lampe reicht ueber das Moebel hinaus");

        // Schlafen bleibt an die Uhrzeit gebunden, egal an welchem Bett
        Check(SleepService.CanSleepAt(t.F("time.sleep_allowed_from_hour"), t.F("time.sleep_allowed_from_hour"), t.F("time.sleep_wake_hour")), "Schlafen ab der erlaubten Stunde");

        // Texte: Hinweise und Meldungen, mit den Platzhaltern, die der Code fuellt
        foreach (var key in new[] { "BUILD_PROMPT_USE", "BUILD_PROMPT_FURNITURE", "BUILD_PROMPT_PART", "HUD_BUILD_STORAGE_NEEDED", "HUD_BUILD_CARRY",
                     "STORAGE_DEPOSIT", "BED_SLEEP", "BED_WAKE", "COOK_PROMPT", "HUD_TOO_FAR" })
            Check(Tr(key) != key, $"Text {key} vorhanden");
        Check(Tr("BUILD_PROMPT_USE").Contains("{0}") && Tr("BUILD_PROMPT_USE").Contains("{1}"), "BUILD_PROMPT_USE nennt Funktion und Taste");
        Check(Tr("HUD_BUILD_CARRY").Contains("{0}") && Tr("HUD_BUILD_CARRY").Contains("{1}"), "HUD_BUILD_CARRY nennt Moebel und Taste zum Zerlegen");
    }
}
