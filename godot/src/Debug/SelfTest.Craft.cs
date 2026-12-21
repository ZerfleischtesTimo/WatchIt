using System.Collections.Generic;
using System.Linq;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer die Werkbank und die Werkzeug-Rezepte (<see cref="CraftService"/>): Tuning-Pfade, Lage, Rezepte, Regeln, Texte, Spielstand.</summary>
public partial class SelfTest
{
    private void TestCraft()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        Check(t.Has("craft.menu_font_size") && t.I("craft.menu_font_size") > 0, "tuning 'craft.menu_font_size' vorhanden und positiv");
        Check(t.Has("craft.menu_radius_m") && t.F("craft.menu_radius_m") > t.F("interact.range_m"), "Die Liste bleibt in Reichweite der Station offen");
        Check(t.Has("craft.stations") && t.Count("craft.stations") > 0, "tuning 'craft.stations' hat mindestens eine Station");

        // Stationen: Saegebock zuerst (ein Rezept, Halten), dazu die Werkbank (Liste)
        var stations = CraftService.StationDefs(t);
        Check(stations.Count >= 2 && stations[0] == ("craft", t.S("craft.station_furniture")), "Der Saegebock ist die erste Station");
        Check(stations.Select(s => s.Id).Distinct().Count() == stations.Count, "Stationen sind eindeutig");
        Check(CraftService.RecipesFor(db, stations[0].Id).Count == 1, "Der Saegebock hat genau ein Rezept (Halten statt Liste)");
        Check(stations.Any(s => s.Id == "workbench") && CraftService.RecipesFor(db, "workbench").Count > 1, "Die Werkbank hat mehrere Rezepte (Liste)");
        var cap = t.F("carry.base_capacity");
        var clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).ToArray();
        var fixedSpots = new[] { "storage.position_xz", "craft.position_xz", "sleep.start_cot_position_xz", "report.field_radio_position_xz", "camp.fire_position_xz", "orders.board_position_xz", "orders.drop_position_xz" }
            .Select(t.FArr).ToList();
        foreach (var (prefix, id) in stations.Skip(1))
        {
            Check(db.FurnitureById.TryGetValue(id, out var furniture) && furniture.Cost.Count > 0 && furniture.Cost.Keys.All(m => Stockpile.IsStorable(db, m)),
                $"Station '{id}': Moebel mit Kosten aus bekanntem Material");
            Check(furniture is not null && furniture.Cost.Sum(kv => Inventory.Info(db, kv.Key).Weight * kv.Value) <= cap, $"Station '{id}': Kosten passen in einen Rucksack");
            Check(t.Has($"{prefix}.yaw_deg") && t.F($"{prefix}.yaw_deg") is var _, $"tuning '{prefix}.yaw_deg' vorhanden");
            foreach (var field in new[] { "size_m", "color", "marker_size_m", "marker_color" })
                Check(t.Has($"{prefix}.{field}") && t.FArr($"{prefix}.{field}").Length == 3, $"tuning '{prefix}.{field}' hat 3 Werte");
            foreach (var field in new[] { "model", "marker_model" })
                Check(t.Has($"{prefix}.{field}") && ModelLib.Exists(t.S($"{prefix}.{field}")), $"Modell aus '{prefix}.{field}' vorhanden");
            var xz = t.Has($"{prefix}.position_xz") ? t.FArr($"{prefix}.position_xz") : System.Array.Empty<float>();
            Check(xz.Length == 2 && Scatter.InClearing(clearings, xz[0], xz[1]), $"Station '{id}' liegt in einem freigehaltenen Kreis");
            if (xz.Length != 2) continue;
            Check(fixedSpots.All(s => new Godot.Vector2(s[0] - xz[0], s[1] - xz[1]).Length() > 2f), $"Station '{id}' steht frei (mehr als 2 m zu den anderen festen Dingen)");
            Check(new Godot.Vector2(xz[0], xz[1]).Length() < t.F("build.storage_pull_radius_m") + 4f &&
                  new Godot.Vector2(xz[0] - fixedSpots[0][0], xz[1] - fixedSpots[0][1]).Length() <= t.F("build.storage_pull_radius_m"),
                $"Station '{id}' steht am Turm und zieht aus dem Lager");
            // Der Zugang zur Treppe (Westseite des Turms, entlang z = 0.5) bleibt frei: die Station ragt nicht in den Streifen.
            var size = t.FArr($"{prefix}.size_m");
            var reach = new Godot.Vector2(size[0], size[2]).Length() / 2f;
            Check(xz[0] > -3f || System.Math.Abs(xz[1] - 0.5f) - reach > 0.5f, $"Station '{id}' laesst den Zugang zur Treppe frei");
            fixedSpots.Add(xz);
        }

        // Rezepte: genau ein Ergebnis, Zutaten bekannt; Werkzeug-Rezepte nur fuer tragbare Arbeitswerkzeuge an einer Station, die es gibt
        var stationIds = stations.Select(s => s.Id).ToHashSet();
        var craftable = CraftService.CraftableTools(db).ToList();
        Check(craftable.Count > 0 && craftable.Distinct().Count() == craftable.Count, "Es gibt Werkzeug-Rezepte, je Werkzeug hoechstens eines");
        foreach (var r in db.Materials.Crafting)
        {
            Check((r.Tool is null) != (r.Outputs.Count == 0), $"Rezept '{r.Id}': genau eines von out und tool");
            Check(r.Inputs.Count > 0 && r.Inputs.All(kv => kv.Value > 0 && Stockpile.IsStorable(db, kv.Key)) && r.Outputs.All(kv => kv.Value > 0 && Stockpile.IsStorable(db, kv.Key)),
                $"Rezept '{r.Id}': Zutaten und Ergebnis sind bekanntes Material");
            Check(r.TimeS > 0f && db.FurnitureById.ContainsKey(r.Station), $"Rezept '{r.Id}': Dauer positiv, Station ist ein Moebel");
            Check(r.Inputs.Sum(kv => Inventory.Info(db, kv.Key).Weight * kv.Value) <= cap, $"Rezept '{r.Id}': Zutaten passen in einen Rucksack");
            if (!stationIds.Contains(r.Station)) continue;
            if (r.Tool is not { } tool)
            {
                var key = $"CRAFT_{r.Id}".ToUpperInvariant();
                Check(Tr(key) != key, $"Text {key} vorhanden");
                continue;
            }
            var nameKey = $"EQUIPMENT_{tool}".ToUpperInvariant();
            Check(ToolService.IsCarried(db, tool) && !ToolService.IsHandheld(db, tool), $"Rezept '{r.Id}': '{tool}' ist ein tragbares Arbeitswerkzeug, kein Handgeraet");
            Check(!ToolService.StartTools(db).Contains(tool), $"Rezept '{r.Id}': '{tool}' ist kein Startwerkzeug");
            Check(Tr(nameKey) != nameKey && ModelLib.Exists(ToolService.ModelName(tool)), $"Rezept '{r.Id}': Name und Modell von '{tool}' vorhanden");
        }
        Check(db.Materials.Crafting.Where(r => r.Tool is not null).All(r => stationIds.Contains(r.Station)), "Jedes Werkzeug-Rezept laeuft an einer Station, die es gibt");
        foreach (var tool in new[] { "axe", "pickaxe", "saw_bow", "rod", "paint_roller" })
            Check(craftable.Contains(tool), $"Werkzeug '{tool}' ist herstellbar");

        // Katalog und Rezepte ueberschneiden sich nicht; Handgeraete und Optik bleiben beim Bestellen
        var catalog = OrderService.Catalog(db);
        Check(!catalog.Any(e => e.IsTool && craftable.Contains(e.Id)), "Herstellbare Werkzeuge stehen nicht im Bestellkatalog");
        Check(db.Equipment.Tools.Where(e => e.Price is not null && ToolService.IsHandheld(db, e.Id)).All(e => OrderService.Find(catalog, e.Id) is not null && !craftable.Contains(e.Id)),
            "Handgeraete mit Preis bleiben im Bestellkatalog");
        Check(db.Equipment.Tools.Where(e => e.GatherMult is { Count: > 0 }).All(e => craftable.Contains(e.Id) || e.Start),
            "Jedes Sammelwerkzeug ist herstellbar oder Startwerkzeug");

        // Regeln als reine Funktion: Material fehlt, schon vorhanden, aus dem Lager, kein Platz
        var slots = Stockpile.SlotCount(db, t);
        var none = new Dictionary<string, int>();
        if (db.Materials.Crafting.FirstOrDefault(r => r.Tool == "axe") is { } axe)
        {
            var bag = new Inventory();
            foreach (var (id, count) in axe.Inputs) bag.Add(db, id, count, cap);
            Check(CraftService.Check(db, axe, bag, cap, none, slots, false, false) == CraftService.Block.None, "Axt: genau das Material im Rucksack reicht");
            Check(CraftService.Check(db, axe, bag, cap, none, slots, false, true) == CraftService.Block.Owned, "Axt: wer schon eine hat, bekommt keine zweite");
            var first = axe.Inputs.First();
            bag.Remove(first.Key, 1);
            Check(CraftService.Check(db, axe, bag, cap, none, slots, false, false) == CraftService.Block.Missing, "Axt: ein Stueck zu wenig sperrt");
            var stock = new Dictionary<string, int> { [first.Key] = 1 };
            Check(CraftService.Check(db, axe, bag, cap, stock, slots, true, false) == CraftService.Block.None, "Axt: der Rest kommt aus dem Lager");
            Check(CraftService.Check(db, axe, bag, cap, stock, slots, false, false) == CraftService.Block.Missing, "Axt: ausser Reichweite des Lagers zaehlt nur der Rucksack");
            var full = new Inventory();
            foreach (var (id, count) in axe.Inputs) full.Add(db, id, count, cap);
            full.Add(db, "stone", 1000, cap);
            Check(CraftService.Check(db, axe, full, cap, none, slots, false, false) == CraftService.Block.None, "Ein Werkzeug braucht keinen Platz im Rucksack");
        }
        else Check(false, "Rezept fuer die Axt vorhanden");
        if (CraftService.RecipeFor(db, t.S("craft.station_furniture")) is { } saw)
        {
            var full = new Inventory();
            full.Add(db, "stone", 1000, cap);
            Check(CraftService.Check(db, saw, full, cap, new Dictionary<string, int> { ["wood"] = 3 }, 1, true, false) == CraftService.Block.NoRoom, "Material ohne Platz in Rucksack und Lager sperrt");
        }

        foreach (var block in new[] { CraftService.Block.Missing, CraftService.Block.NoRoom, CraftService.Block.Owned })
            Check(Tr(CraftService.BlockKey(block)) != CraftService.BlockKey(block), $"Text fuer Sperrgrund {block} vorhanden");
        foreach (var key in new[] { "CRAFT_BENCH_PROMPT", "CRAFT_ROW", "CRAFT_ROW_LOCKED", "CRAFT_HINT", "HUD_CRAFT_DONE", "CRAFT_SETUP", "HUD_CRAFT_BUILT" })
            Check(Tr(key) != key, $"Text {key} vorhanden");
        foreach (var (_, id) in stations)
            Check(Tr($"FURNITURE_{id}".ToUpperInvariant()) != $"FURNITURE_{id}".ToUpperInvariant(), $"Name der Station '{id}' uebersetzt");
        Check(UI.DebugHud.CraftRowText("Axt", "4 Holz, 2 Stein", "") == "Axt · 4 Holz, 2 Stein" &&
              UI.DebugHud.CraftRowText("Blech pressen", "3 Altmetall", "1 Blech") == "Blech pressen · 3 Altmetall → 1 Blech", "Zeile der Liste: Name, Zutaten, bei Material das Ergebnis");
        Check(CraftService.Describe(new[] { ("sawhorse", false), ("workbench", false) }) == "-" &&
              CraftService.Describe(new[] { ("sawhorse", true), ("workbench", true) }) == "sawhorse,workbench" &&
              CraftService.Describe(new[] { ("sawhorse", false), ("workbench", true) }) == "workbench", "Testausgabe der aufgestellten Stationen");

        // Auftraege: Mit festen Stationen kommt «Werkbank aufstellen» vor der Axt; ohne sie (craft.stations_enabled = false)
        // verlangt kein Auftrag mehr eine Station, die Axt stellt man im Baumenue her.
        var quests = db.QuestLine.Quests.ToList();
        var benchAt = quests.FindIndex(q => q.Goal is { Type: QuestRules.StationBuilt, Target: "workbench" });
        var axeAt = quests.FindIndex(q => q.Goal is { Type: QuestRules.OwnsTool, Target: "axe" });
        Check(t.Has("craft.stations_enabled") && t.B("craft.stations_enabled") is var _, "tuning 'craft.stations_enabled' vorhanden");
        if (CraftService.StationsEnabled(t)) Check(benchAt >= 0 && axeAt > benchAt, "Auftrag «Werkbank aufstellen» kommt vor dem Axt-Auftrag");
        else Check(axeAt >= 0 && quests.All(q => q.Goal.Type != QuestRules.StationBuilt), "Ohne feste Stationen verlangt kein Auftrag eine Station");

        // Spielstand: Liste der Stationen, alte Staende kennen nur den Saegebock
        var sawhorse = t.S("craft.station_furniture");
        var back = Save.SaveService.RoundTrip(new Save.SaveData { Storage = new Save.StorageSave { Stations = { "workbench" } } });
        Check(back is not null && back.Storage.BuiltStations(sawhorse).SequenceEqual(new[] { "workbench" }), "Aufgestellte Stationen bleiben im Spielstand erhalten");
        var old = Save.SaveService.RoundTrip(new Save.SaveData { Storage = new Save.StorageSave { SawhorseBuilt = true } });
        Check(old is not null && old.Storage.BuiltStations(sawhorse).SequenceEqual(new[] { sawhorse }), "Alter Spielstand mit Saegebock: der Saegebock steht");
        var both = new Save.StorageSave { SawhorseBuilt = true, Stations = { sawhorse, "workbench" } };
        Check(both.BuiltStations(sawhorse).SequenceEqual(new[] { sawhorse, "workbench" }), "Beide Felder zusammen zaehlen den Saegebock nur einmal");
    }
}
