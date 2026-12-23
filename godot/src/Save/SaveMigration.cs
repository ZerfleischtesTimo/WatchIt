using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Save;

/// <summary>
/// Rechnet Spielstaende mit den frueheren Zwischenprodukten um (docs/plan_basebuilding.md): Bretter, Blech und Kleinteile werden nach
/// <c>materials.legacy</c> zu Holz und Altmetall, bestellte Posten, die es nicht mehr gibt, zu ihrem Nachfolger
/// (<c>equipment.consumables_catalog[].replaces</c>). Je Fundort (Rucksack, Lager, Haufen, Abwurfkiste) wird zusammengezaehlt und
/// dann aufgerundet. Laeuft bei jedem Laden; an einem neuen Stand aendert sich nichts.
/// </summary>
public static class SaveMigration
{
    public static void Apply(SaveData data, GameDb db)
    {
        var before = data.Storage.Items.Concat(data.Orders.DropGoods).Concat(data.Players.Values.SelectMany(p => p.Inventory))
            .Select(kv => kv.Key).Concat(data.Ground.Select(g => g.Id)).Count(id => Find(db, id) is not null);
        data.Storage.Items = Convert(db, data.Storage.Items);
        data.Orders.DropGoods = Convert(db, data.Orders.DropGoods);
        foreach (var player in data.Players.Values) player.Inventory = Convert(db, player.Inventory);
        foreach (var heap in data.Ground)
            if (Find(db, heap.Id) is { } old) (heap.Id, heap.Count) = (old.To, Ceil(heap.Count * old.Per));
        foreach (var order in data.Orders.Pending)
            order.Id = db.Equipment.ConsumablesCatalog.FirstOrDefault(c => c.Replaces?.Contains(order.Id) == true)?.Id ?? order.Id;
        if (before > 0) GD.Print($"[Speichern] Alter Stand: {before} Posten mit frueheren Materialien umgerechnet");
    }

    /// <summary>Bestand mit umgerechneten Materialien: erst je Ziel zusammenzaehlen, dann aufrunden. Reihenfolge und Rest bleiben.</summary>
    public static Dictionary<string, int> Convert(GameDb db, IReadOnlyDictionary<string, int> items)
    {
        var result = items.Where(kv => Find(db, kv.Key) is null).ToDictionary(kv => kv.Key, kv => kv.Value);
        foreach (var group in items.Where(kv => kv.Value > 0).Select(kv => (Old: Find(db, kv.Key), kv.Value)).Where(x => x.Old is not null).GroupBy(x => x.Old!.To))
            result[group.Key] = result.GetValueOrDefault(group.Key) + Ceil(group.Sum(x => x.Value * x.Old!.Per));
        return result;
    }

    private static LegacyMaterialDef? Find(GameDb db, string id) => db.Materials.Legacy.FirstOrDefault(l => l.Id == id);

    private static int Ceil(float count) => (int)MathF.Ceiling(count - 0.0001f);
}
