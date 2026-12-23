using System.Collections.Generic;
using System.Linq;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Save;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Selbsttest fuer die einfachen Materialien: woher sie kommen, gemischte Beute, Umrechnung alter Spielstaende.</summary>
public partial class SelfTest
{
    private void TestMaterials()
    {
        var db = GameData.Db;
        var t = GameData.Tuning;

        // Herstellen gibt es nicht: Jedes Sammelwerkzeug ist Startwerkzeug, bestellbar oder Belohnung eines Auftrags.
        var gifts = QuestRules.RewardTools(db.QuestLine.Quests, db.QuestLine.Quests.Count);
        var catalog = OrderService.Catalog(db);
        foreach (var tool in db.Equipment.Tools.Where(e => ToolService.IsCarried(db, e.Id) && e.GatherMult is { Count: > 0 }))
            Check(tool.Start || gifts.Contains(tool.Id) || OrderService.Find(catalog, tool.Id) is not null, $"Werkzeug '{tool.Id}' bekommt man irgendwo");

        // Gemischte Beute: jeder Eintrag einzeln gewuerfelt, trifft keiner, gilt der feste Ertrag
        foreach (var node in db.World.ResourceNodes.Where(n => n.Loot.Count > 0))
        {
            Check(node is { Hits: 1, Tool: null }, $"'{node.Id}': gemischte Beute gibt es in einem Griff");
            Check(node.Yield[0] > 0 && node.Loot.All(l => l.Chance is > 0f and <= 1f && l.Yield is [> 0, var most] && most >= l.Yield[0] && Stockpile.IsStorable(db, l.Material)),
                $"'{node.Id}': Beute aus bekanntem Material, Chance ueber 0 bis 1, Mengen positiv");
        }
        var crate = db.World.ResourceNodes.FirstOrDefault(n => n.Id == "junk_crate");
        Check(crate is not null && new[] { "scrap", "cloth", "glass" }.All(m => crate.Loot.Any(l => l.Material == m)), "In alten Kisten liegen Altmetall, Stoff und Glas");
        if (crate is not null)
        {
            var all = ResourceNodes.RollLoot(crate, () => 0f, (low, _) => low);
            Check(all.Count == crate.Loot.Count && crate.Loot.All(l => all[l.Material] == l.Yield[0]), "Trifft jeder Wurf, liegt alles drin");
            var none = ResourceNodes.RollLoot(crate, () => 0.999f, (_, high) => high);
            Check(none.Count == 1 && none[crate.Material] == crate.Yield[1], "Trifft kein Wurf, gibt es den festen Ertrag: Leer ist die Kiste nie");
        }

        // Fruehere Materialien: gibt es nicht mehr, werden zu bekanntem Material
        var legacy = db.Materials.Legacy;
        Check(new[] { "plank", "metal_sheet", "small_parts" }.All(id => legacy.Any(l => l.Id == id)), "Bretter, Blech und Kleinteile haben eine Umrechnung");
        Check(legacy.All(l => !Inventory.IsKnown(db, l.Id) && Stockpile.IsStorable(db, l.To) && l.Per > 0f), "Umrechnung: altes Material unbekannt, neues lagerbar, Menge positiv");
        var converted = SaveMigration.Convert(db, new Dictionary<string, int> { ["wood"] = 3, ["plank"] = 5, ["metal_sheet"] = 2, ["small_parts"] = 3, ["berries"] = 4 });
        Check(converted.Count == 3 && converted["wood"] == 8 && converted["scrap"] == 6 && converted["berries"] == 4, "5 Bretter, 2 Bleche, 3 Kleinteile: 5 Holz und 5.5, aufgerundet 6 Altmetall");
        Check(SaveMigration.Convert(db, new Dictionary<string, int> { ["small_parts"] = 1 })["scrap"] == 1, "Ein einzelnes Kleinteil geht nicht verloren");
        var fresh = new Dictionary<string, int> { ["wood"] = 3, ["glass"] = 1 };
        Check(SaveMigration.Convert(db, fresh).SequenceEqual(fresh), "Ein neuer Bestand bleibt, wie er ist");

        // Ganzer alter Stand: Lager, Rucksack, Haufen, Abwurfkiste und bestellte Posten
        var old = SaveService.FromJson("""
            {"storage":{"items":{"plank":4,"small_parts":3},"sawhorse_built":true,"stations":["workbench"]},
             "players":{"Abe":{"inventory":{"wood":1,"plank":2}}},
             "ground":[{"id":"metal_sheet","count":2,"pos":[1,2,3]},{"id":"stone","count":5,"pos":[1,2,3]}],
             "orders":{"pending":[{"id":"parts_box","buyer":"Abe"},{"id":"rod","buyer":""}],"drop_goods":{"small_parts":12}}}
            """);
        Check(old is not null, "Alter Spielstand mit fruehern Feldern laedt");
        if (old is null) return;
        Check(old.Storage.Items.Count == 2 && old.Storage.Items["wood"] == 4 && old.Storage.Items["scrap"] == 2, "Alter Stand: Lager umgerechnet");
        Check(old.Players["Abe"].Inventory is { Count: 1 } bag && bag["wood"] == 3, "Alter Stand: Rucksack umgerechnet");
        Check(old.Ground is [{ Id: "scrap", Count: 4 }, { Id: "stone", Count: 5 }], "Alter Stand: Haufen am Boden umgerechnet");
        Check(old.Orders.DropGoods.GetValueOrDefault("scrap") == 6 && old.Orders.DropGoods.Count == 1, "Alter Stand: Abwurfkiste umgerechnet");
        Check(old.Orders.Pending.Select(o => o.Id).SequenceEqual(new[] { "scrap_bundle", "rod" }) && old.Orders.Pending[0].Buyer == "Abe", "Alter Stand: bestellte Kleinteilbox wird zum Altmetallbuendel");
        foreach (var item in db.Equipment.ConsumablesCatalog.Where(c => c.Replaces is not null))
            Check(item.Replaces!.All(id => db.Equipment.ConsumablesCatalog.All(c => c.Id != id)), $"'{item.Id}' ersetzt nur Posten, die es nicht mehr gibt");
    }
}
