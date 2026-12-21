using System;
using System.Collections.Generic;
using System.Linq;
using SmokeSpotters.Core;

namespace SmokeSpotters.Items;

/// <summary>
/// Rucksack eines Spielers: Stapel je Material oder Nahrung, begrenzt durch Traggewicht (<c>carry.base_capacity</c>)
/// und Stapelgroesse (<c>materials.json</c>). Reine Logik ohne Engine, darum im Selbsttest pruefbar.
/// </summary>
public sealed class Inventory
{
    private readonly Dictionary<string, int> _items = new();

    public IReadOnlyDictionary<string, int> Items => _items;

    public int Count(string id) => _items.GetValueOrDefault(id);

    public float Weight(GameDb db) => _items.Sum(kv => Info(db, kv.Key).Weight * kv.Value);

    /// <summary>Legt so viel wie moeglich ab und gibt die angenommene Menge zurueck.</summary>
    public int Add(GameDb db, string id, int count, float capacity)
    {
        var (weight, stack, _) = Info(db, id);
        var room = weight > 0f ? (int)MathF.Floor((capacity - Weight(db)) / weight + 0.0001f) : count;
        var accepted = Math.Max(0, Math.Min(count, Math.Min(room, stack - Count(id))));
        if (accepted > 0) _items[id] = Count(id) + accepted;
        return accepted;
    }

    public bool Remove(string id, int count)
    {
        if (count <= 0 || Count(id) < count) return false;
        if (Count(id) == count) _items.Remove(id);
        else _items[id] -= count;
        return true;
    }

    public void Replace(IEnumerable<KeyValuePair<string, int>> items)
    {
        _items.Clear();
        foreach (var (id, count) in items)
            if (count > 0) _items[id] = count;
    }

    /// <summary>Gewicht, Stapelgroesse und Namensschluessel eines Materials oder einer Nahrung.</summary>
    public static (float Weight, int Stack, string NameKey) Info(GameDb db, string id)
    {
        if (db.MaterialById.TryGetValue(id, out var m)) return (m.Weight, m.Stack, m.NameKey);
        var food = db.Materials.Food.FirstOrDefault(f => f.Id == id)
                   ?? throw new ArgumentException($"Unbekannter Gegenstand '{id}'");
        return (food.Weight, food.Stack, food.NameKey);
    }

    public static bool IsKnown(GameDb db, string id) =>
        db.MaterialById.ContainsKey(id) || db.Materials.Food.Any(f => f.Id == id);
}
