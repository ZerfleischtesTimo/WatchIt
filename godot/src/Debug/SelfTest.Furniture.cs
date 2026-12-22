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
        const string sit = "build.function.sit";
        Check(t.Has($"{sit}.tag") && t.S($"{sit}.tag").Length > 0, $"tuning '{sit}.tag' vorhanden");
        foreach (var path in new[] { $"{sit}.seat_height_m", $"{sit}.eye_drop_m", $"{sit}.stand_offset_m", $"{sit}.leg_angle_deg" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.F($"{sit}.eye_drop_m") < t.F("player.eye_height_m"), "Im Sitzen bleibt der Blick ueber dem Boden");
        Check(FurnitureRules.Interactive(FurnitureUse.Sit), "Sitzmoebel: E setzt sich hin");
        foreach (var path in new[] { "interact.range_m", "interact.host_range_slack_m", "storage.hud_radius_m", "build.storage_pull_radius_m", "craft.menu_radius_m" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");

        // Wer kann was: allein aus furniture.json
        var expect = new Dictionary<string, FurnitureUse>
        {
            ["crate_storage"] = FurnitureUse.Storage, ["fireproof_chest"] = FurnitureUse.Storage, ["shelf_wall"] = FurnitureUse.Storage,
            ["bed_cot"] = FurnitureUse.Sleep, ["bed_wood"] = FurnitureUse.Sleep, ["hammock"] = FurnitureUse.Sleep,
            ["stove_wood"] = FurnitureUse.Cook, ["lamp_oil"] = FurnitureUse.Light,
            ["lamp_string"] = FurnitureUse.None, ["chair_wood"] = FurnitureUse.Sit, ["map_table"] = FurnitureUse.Map, ["weather_station"] = FurnitureUse.Forecast, ["wall_clock"] = FurnitureUse.Clock, ["armchair"] = FurnitureUse.Sit, ["table_small"] = FurnitureUse.None,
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
