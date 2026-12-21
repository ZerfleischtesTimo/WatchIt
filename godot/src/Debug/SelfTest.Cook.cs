using System.Collections.Generic;
using System.Linq;
using SmokeSpotters.Build;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuers Kochen am Lagerfeuer (Kochstelle im <see cref="CraftService"/>): Tuning-Pfade, Lage, abgeleitete Rezepte, Regeln, Texte.</summary>
public partial class SelfTest
{
    private void TestCook()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;
        Check(t.Has("cook.station") && t.S("cook.station").Length > 0, "tuning 'cook.station' vorhanden");
        Check(t.Has("cook.size_m") && t.FArr("cook.size_m") is { Length: 3 } size && size.All(v => v > 0f), "tuning 'cook.size_m' hat 3 positive Werte");
        foreach (var path in new[] { "cook.time_s", "cook.flare_s", "cook.flare_fade_s" })
            Check(t.Has(path) && t.F(path) > 0f, $"tuning '{path}' vorhanden und positiv");
        Check(t.F("cook.flare_fade_s") <= t.F("cook.flare_s"), "Das Feuer blendet nicht laenger aus, als es auflodert");

        // Station: eigene Kennung, liegt am Lagerfeuer in einem freigehaltenen Kreis, in Blickweite bedienbar
        var station = t.S("cook.station");
        Check(CraftService.StationDefs(t).All(s => s.Id != station), "Die Kochstelle ist keine der aufzustellenden Stationen");
        var fire = t.FArr("camp.fire_position_xz");
        var clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).ToArray();
        Check(fire.Length == 2 && Scatter.InClearing(clearings, fire[0], fire[1]), "Die Kochstelle liegt in einem freigehaltenen Kreis");
        Check(t.FArr("cook.size_m")[1] < t.F("interact.range_m"), "Der Quader der Kochstelle ist niedriger als die Reichweite");
        var nameKey = $"FURNITURE_{station}".ToUpperInvariant();
        Check(Tr(nameKey) != nameKey, $"Text {nameKey} vorhanden");
        foreach (var key in new[] { "COOK_PROMPT", "HUD_COOK_DONE", "HUD_EAT_RAW" })
            Check(Tr(key) != key, $"Text {key} vorhanden");

        // Nahrung: jedes cook_to-Ziel gibt es, es ist essbar, naehrt mehr als das Rohe und hat einen Namen
        var food = db.Materials.Food;
        foreach (var raw in food.Where(SurvivalService.NeedsCooking))
        {
            var to = food.FirstOrDefault(f => f.Id == raw.CookTo);
            Check(to is not null, $"'{raw.Id}': cook_to '{raw.CookTo}' ist Nahrung");
            if (to is null) continue;
            Check(SurvivalService.IsEdible(db, to.Id) && !SurvivalService.IsEdible(db, raw.Id), $"'{raw.Id}' ist roh gesperrt, '{to.Id}' ist essbar");
            Check(to.Satiety > raw.Satiety && to.Satiety > 0, $"'{to.Id}' naehrt mehr als '{raw.Id}'");
            Check(Tr(to.NameKey) != to.NameKey, $"Text {to.NameKey} vorhanden");
            Check(to.Recipe is not { Count: > 0 } || to.Recipe.ContainsKey(raw.Id), $"Rezept von '{to.Id}' enthaelt '{raw.Id}'");
        }

        // Rezepte: aus der Nahrung abgeleitet, eindeutig, Zutaten und Ergebnis bekannt, mit Text; Liste statt Halten
        var recipes = CraftService.CookRecipes(db, t);
        var cap = t.F("carry.base_capacity");
        Check(recipes.Count > 1, "Die Kochstelle hat mehrere Rezepte (Liste)");
        Check(recipes.Select(r => r.Id).Distinct().Count() == recipes.Count && !recipes.Any(r => db.Materials.Crafting.Any(c => c.Id == r.Id)),
            "Kochrezepte sind eindeutig und kreuzen kein Rezept des Werkplatzes");
        foreach (var r in recipes)
        {
            Check(r.Station == station && r.Tool is null && r.TimeS > 0f, $"Kochrezept '{r.Id}': an der Kochstelle, mit Dauer, kein Werkzeug");
            Check(r.Inputs.Count > 0 && r.Inputs.All(kv => kv.Value > 0 && Inventory.IsKnown(db, kv.Key)), $"Kochrezept '{r.Id}': Zutaten bekannt");
            Check(r.Outputs.Count == 1 && r.Outputs.All(kv => kv.Value > 0 && SurvivalService.IsEdible(db, kv.Key)), $"Kochrezept '{r.Id}': genau ein essbares Ergebnis");
            Check(r.Inputs.Sum(kv => Inventory.Info(db, kv.Key).Weight * kv.Value) <= cap, $"Kochrezept '{r.Id}': Zutaten passen in einen Rucksack");
            Check(r.Outputs.Keys.All(o => food.First(f => f.Id == o).Unlock is null), $"Kochrezept '{r.Id}': Ergebnis braucht keine Freischaltung");
            var key = $"CRAFT_{r.Id}".ToUpperInvariant();
            Check(Tr(key) != key, $"Text {key} vorhanden");
        }
        foreach (var raw in food.Where(SurvivalService.NeedsCooking))
            Check(recipes.Any(r => r.Inputs.ContainsKey(raw.Id) && r.Outputs.ContainsKey(raw.CookTo!)), $"'{raw.Id}' laesst sich zu '{raw.CookTo}' kochen");
        Check(recipes.Any(r => r.Id == CraftService.CookId("fish_raw") && r.Inputs.Count == 1 && r.Inputs.GetValueOrDefault("fish_raw") == 1 && r.Outputs.ContainsKey("fish_cooked")),
            "Roher Fisch wird 1 zu 1 gebraten");
        Check(recipes.Any(r => r.Id == CraftService.CookId("mushroom_pan") && r.Inputs.GetValueOrDefault("mushrooms") == 3), "Drei Pilze geben eine Pilzpfanne");
        Check(food.Where(f => f.Unlock is not null).All(f => recipes.All(r => !r.Outputs.ContainsKey(f.Id))), "Nahrung mit Freischaltung ist noch nicht kochbar");

        // Regeln als reine Funktion: Zutaten nur aus dem Rucksack (Nahrung liegt nie im Lager)
        var none = new Dictionary<string, int>();
        var slots = Stockpile.SlotCount(db, t);
        if (recipes.FirstOrDefault(r => r.Id == CraftService.CookId("mushroom_pan")) is { } pan)
        {
            var bag = new Inventory();
            foreach (var (id, count) in pan.Inputs) bag.Add(db, id, count, cap);
            Check(CraftService.Check(db, pan, bag, cap, none, slots, true, false) == CraftService.Block.None, "Pilzpfanne: genau die Zutaten im Rucksack reichen");
            bag.Remove(pan.Inputs.First().Key, 1);
            Check(CraftService.Check(db, pan, bag, cap, none, slots, true, false) == CraftService.Block.Missing, "Pilzpfanne: eine Zutat zu wenig sperrt");
        }
        else Check(false, "Kochrezept fuer die Pilzpfanne vorhanden");
        if (recipes.FirstOrDefault(r => r.Id == CraftService.CookId("fish_raw")) is { } fish)
        {
            var full = new Inventory();
            full.Add(db, "fish_raw", 1, cap);
            full.Add(db, "stone", 1000, cap);
            // Der rohe Fisch geht weg, der gebratene wiegt gleich viel: ein voller Rucksack sperrt das Braten nicht.
            Check(Inventory.Info(db, "fish_cooked").Weight > Inventory.Info(db, "fish_raw").Weight ||
                  CraftService.Check(db, fish, full, cap, none, slots, true, false) == CraftService.Block.None, "Fisch braten geht auch mit vollem Rucksack");
        }
        Check(CraftService.Describe(new[] { ("sawhorse", true) }) == "sawhorse", "Die Kochstelle steht nicht in der Testausgabe der Stationen");
    }
}
