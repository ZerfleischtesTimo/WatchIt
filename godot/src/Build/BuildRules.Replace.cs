using System;
using System.Collections.Generic;
using System.Linq;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>Aufwerten an Ort und Stelle: ein gesetztes Teil gegen eines derselben Art tauschen, bezahlt wird nur der Unterschied.</summary>
public static partial class BuildRules
{
    /// <summary>
    /// Art eines Teils: Nur innerhalb derselben Art wird getauscht (Boden gegen Boden oder Falltuer, Wand gegen Wand, Fenster gegen
    /// Fenster derselben Oeffnung, Dach und Treppe mit gleicher Grundflaeche und Hoehe). null = laesst sich nicht tauschen.
    /// </summary>
    public static string? ReplaceClass(BuildPartDef part) => part.Slot switch
    {
        BuildCatalog.SlotFloor or BuildCatalog.SlotTrap or BuildCatalog.SlotBalcony => "floor",
        BuildCatalog.SlotWall or BuildCatalog.SlotRailing or BuildCatalog.SlotFence or BuildCatalog.SlotPath => part.Slot,
        BuildCatalog.SlotInsert => $"insert:{part.Fits}",
        BuildCatalog.SlotRoof or BuildCatalog.SlotRoofCabin or BuildCatalog.SlotRoofPatch => $"roof:{RoofSize(part, 0)}",
        BuildCatalog.SlotStair => $"stair:{part.Shape}:{part.HeightM}:{string.Join("x", part.Footprint ?? Array.Empty<int>())}",
        _ => null,
    };

    public static bool Replaces(BuildPartDef part, BuildPartDef old) => part.Id != old.Id && ReplaceClass(part) is { } a && a == ReplaceClass(old);

    /// <summary>
    /// Darf <paramref name="fresh"/> an die Stelle von <paramref name="old"/>? Ein Einsatz in der Wand bleibt und muss weiter passen,
    /// und die Statik muss halten: das neue Teil selbst und alles, was am alten hing. Leer = geht.
    /// </summary>
    public static string ReplaceProblem(GameDb db, Tuning t, BuildGrid g, Placed old, Placed fresh, IReadOnlyCollection<Placed> pieces, Func<Placed, bool> anchored)
    {
        if (!db.PartById.TryGetValue(old.Id, out var was) || !db.PartById.TryGetValue(fresh.Id, out var part) || !Replaces(part, was)) return BadOccupied;
        if (part.Slot == BuildCatalog.SlotWall && part.Opening != was.Opening && DismantleProblem(db, g, old, pieces) is { Length: > 0 } insert) return insert;
        var cache = new Dictionary<int, bool>();
        bool Anchor(Placed p) => cache.TryGetValue(p.Uid, out var a) ? a : cache[p.Uid] = anchored(p);
        var before = Supported(db, t, g, pieces, Anchor);
        var after = Supported(db, t, g, pieces.Where(p => p.Uid != old.Uid).Append(fresh), Anchor);
        if (before.Contains(old.Uid) && !after.Contains(fresh.Uid)) return BadCarries;
        return before.Any(uid => uid != old.Uid && !after.Contains(uid)) ? BadCarries : "";
    }

    /// <summary>Unterschied zweier Kosten: was noch zu zahlen ist und was uebrig bleibt (Rueckgabe des alten Teils groesser als der neue Preis).</summary>
    public static (Dictionary<string, int> Pay, Dictionary<string, int> Back) Difference(IReadOnlyDictionary<string, int> cost, IReadOnlyDictionary<string, int> refund)
    {
        var (pay, back) = (new Dictionary<string, int>(), new Dictionary<string, int>());
        foreach (var id in cost.Keys.Concat(refund.Keys).Distinct())
        {
            var rest = cost.GetValueOrDefault(id) - refund.GetValueOrDefault(id);
            if (rest > 0) pay[id] = rest;
            else if (rest < 0) back[id] = -rest;
        }
        return (pay, back);
    }
}
