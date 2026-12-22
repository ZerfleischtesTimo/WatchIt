using System;
using System.Collections.Generic;
using System.Linq;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>Was ein Eintrag des Baumenues ist: sofort hergestellt, frei gestellt oder ins Raster gesetzt.</summary>
public enum BuildKind { Recipe, Furniture, Part }

/// <summary>Zustand einer Kachel: geht, Material fehlt (rot), gesperrt (Schloss mit Grund).</summary>
public enum BuildState { Ok, Missing, Locked }

/// <summary>
/// Ein Eintrag des Baumenues. <see cref="Cost"/> = Zutaten bzw. Baukosten, <see cref="Outputs"/> / <see cref="Tool"/> nur bei
/// Rezepten. <see cref="Later"/> = das System kann den Eintrag noch nicht setzen (sichtbar mit Schloss «kommt spaeter»).
/// </summary>
public sealed record BuildEntry(
    string Id, BuildKind Kind, string Category, string NameKey, IReadOnlyDictionary<string, int> Cost,
    IReadOnlyDictionary<string, int> Outputs, string? Tool, UnlockDef? Unlock, bool Later, string Slot);

/// <summary>Grund einer Sperre: Textschluessel mit <c>{0}</c> und dessen Einsatz (<see cref="ArgIsKey"/> = selbst ein Textschluessel). Leerer Schluessel = frei.</summary>
public readonly record struct BuildLock(string Key, string Arg = "", bool ArgIsKey = false)
{
    /// <summary><c>default</c> hat keinen Schluessel (null) und ist damit frei.</summary>
    public bool Locked => Key is { Length: > 0 };
}

/// <summary>Was die Sperren von der Welt wissen muessen: Rang, Turmstufe, gelieferte Katalogposten, gefundene Tonbaender.</summary>
public sealed record UnlockContext(int Rank, int TowerStage, Func<string, bool> HasCatalog, Func<string, bool> HasTape);

/// <summary>
/// Reine Regeln des Baumenues (GDD Kap. 05, docs/plan_bausystem.md), ohne Szenenbaum und damit im Selbsttest pruefbar:
/// der Katalog aus <c>materials.crafting</c>, <c>furniture.json</c> und <c>buildparts.json</c>, die Sperren aus den
/// <c>unlock</c>-Feldern, fehlendes Material und die Rueckgabe beim Abbauen.
/// </summary>
public static class BuildCatalog
{
    public const string CatMake = "make", CatFurniture = "furniture";
    public const string SlotFloor = "floor", SlotWall = "wall", SlotRailing = "railing", SlotInsert = "insert", SlotStair = "stair";
    public const string LockLater = "BUILD_LOCK_LATER";

    /// <summary>Alle Eintraege: erst die Rezepte (Werkzeuge zuerst), dann die Moebel, dann die Bauteile in der Reihenfolge der Daten.</summary>
    public static IReadOnlyList<BuildEntry> Entries(GameDb db, Tuning t)
    {
        var none = new Dictionary<string, int>();
        var list = new List<BuildEntry>();
        foreach (var r in db.Materials.Crafting.OrderBy(r => r.Tool is null))
            list.Add(new BuildEntry(r.Id, BuildKind.Recipe, CatMake,
                r.Tool is { } tool ? $"EQUIPMENT_{tool}".ToUpperInvariant() : $"CRAFT_{r.Id}".ToUpperInvariant(),
                r.Inputs, r.Outputs, r.Tool, null, false, ""));

        var hidden = Strings(t, "build.place.hidden");
        foreach (var f in db.FurnitureData.Furniture)
        {
            // Gefundenes, Geraete aus der Ausruestung und Reparierbares baut man nicht; alte Stationen sind ausgeblendet.
            if (f.Found || f.FromEquipment is not null || f.RepairFrom is not null || hidden.Contains(f.Id)) continue;
            list.Add(new BuildEntry(f.Id, BuildKind.Furniture, CatFurniture, $"FURNITURE_{f.Id}".ToUpperInvariant(),
                f.Cost, none, null, f.Unlock, f.WallMounted || f.RequiresPower, ""));
        }

        var slots = Strings(t, "build.place.slots");
        var stairs = Strings(t, "build.place.stair_parts");
        foreach (var p in db.BuildParts.Parts)
        {
            if (p.Core) continue; // Turmkern: wird repariert, nie frei gebaut
            var later = !slots.Contains(p.Slot) || (p.Slot == SlotStair && !stairs.Contains(p.Id));
            list.Add(new BuildEntry(p.Id, BuildKind.Part, p.Category, $"BUILDPARTS_{p.Id}".ToUpperInvariant(),
                p.Cost, none, null, p.Unlock, later, p.Slot));
        }
        return list;
    }

    private static HashSet<string> Strings(Tuning t, string path) =>
        t.Has(path) ? Enumerable.Range(0, t.Count(path)).Select(i => t.S($"{path}.{i}")).ToHashSet() : new HashSet<string>();

    public static BuildEntry? Find(IReadOnlyList<BuildEntry> entries, string id) => entries.FirstOrDefault(e => e.Id == id);

    /// <summary>Kategorien in der Reihenfolge des Menues: Herstellen, Moebel, dann die der Bauteile wie in den Daten (nur belegte).</summary>
    public static IReadOnlyList<string> Categories(GameDb db, IReadOnlyList<BuildEntry> entries)
    {
        var used = entries.Select(e => e.Category).ToHashSet();
        return new[] { CatMake, CatFurniture }.Concat(db.BuildParts.Categories.Select(c => c.Id)).Where(used.Contains).ToList();
    }

    /// <summary>Textschluessel einer Kategorie.</summary>
    public static string CategoryKey(string category) => category switch
    {
        CatMake => "BUILD_CAT_MAKE",
        CatFurniture => "BUILD_CAT_FURNITURE",
        _ => $"BUILDPARTS_{category}".ToUpperInvariant(),
    };

    /// <summary>
    /// Sperre eines Eintrags: «kommt spaeter» (das System kann ihn noch nicht), sonst das erste nicht erfuellte <c>unlock</c>-Feld
    /// (Rang, Turmstufe, Katalogposten, Tonband). Leer = frei.
    /// </summary>
    public static BuildLock LockOf(GameDb db, BuildEntry entry, UnlockContext ctx)
    {
        if (entry.Later) return new BuildLock(LockLater);
        if (entry.Unlock is not { } u) return default;
        if (u.Rank is { } rank && ctx.Rank < rank)
            return db.Progression.Ranks.FirstOrDefault(r => r.Rank == rank) is { } def
                ? new BuildLock("BUILD_LOCK_RANK", $"PROGRESSION_{def.Id}".ToUpperInvariant(), true)
                : new BuildLock("BUILD_LOCK_RANK", rank.ToString());
        if (u.TowerStage is { } stage && ctx.TowerStage < stage) return new BuildLock("BUILD_LOCK_STAGE", stage.ToString());
        if (u.Catalog is { } item && !ctx.HasCatalog(item)) return new BuildLock("BUILD_LOCK_CATALOG", $"EQUIPMENT_{item}".ToUpperInvariant(), true);
        if (u.Tape is { } tape && !ctx.HasTape(tape)) return new BuildLock("BUILD_LOCK_TAPE");
        return default;
    }

    /// <summary>Was von den Kosten fehlt (Material -> fehlende Menge); leer = reicht.</summary>
    public static Dictionary<string, int> Missing(IReadOnlyDictionary<string, int> cost, Func<string, int> have)
    {
        var missing = new Dictionary<string, int>();
        foreach (var (id, need) in cost)
        {
            var lack = need - Math.Max(0, have(id));
            if (lack > 0) missing[id] = lack;
        }
        return missing;
    }

    /// <summary>Zustand einer Kachel: Sperre geht vor, dann fehlendes Material.</summary>
    public static BuildState State(BuildLock block, IReadOnlyDictionary<string, int> cost, Func<string, int> have) =>
        block.Locked ? BuildState.Locked : Missing(cost, have).Count > 0 ? BuildState.Missing : BuildState.Ok;

    /// <summary>Was beim Abbauen zurueckkommt: Kosten mal <c>build.deconstruct_refund</c>, je Material abgerundet (bei 1.0 alles).</summary>
    public static Dictionary<string, int> Refund(IReadOnlyDictionary<string, int> cost, float share) =>
        cost.Select(kv => (kv.Key, Count: (int)MathF.Floor(kv.Value * Math.Clamp(share, 0f, 1f) + 0.0001f)))
            .Where(x => x.Count > 0).ToDictionary(x => x.Key, x => x.Count);

    /// <summary>
    /// Rueckgabe eines Teils in seinem Zustand: Ein kaputtes oder vernageltes Bauteil gibt nur zurueck, was die Reparatur nicht
    /// gekostet haette (Kosten minus Reparaturkosten, <c>tower.ruin_start.repair_cost_share</c> aufgerundet), davon den Anteil
    /// <paramref name="share"/>. So lohnt es sich nie, Kaputtes abzubauen statt zu flicken: Abbauen plus neu setzen kostet gleich viel.
    /// </summary>
    public static Dictionary<string, int> Refund(IReadOnlyDictionary<string, int> cost, float share, string state, float repairShare)
    {
        if (state == PartState.Ok || repairShare <= 0f) return Refund(cost, share);
        var repair = TowerRules.Cost(cost, TowerRules.ModeRepair, repairShare);
        return Refund(cost.ToDictionary(kv => kv.Key, kv => Math.Max(0, kv.Value - repair.GetValueOrDefault(kv.Key))), share);
    }

    /// <summary>
    /// Passt die Rueckgabe in Rucksack und Lager? Spielt es auf Kopien durch (erst Rucksack, Rest ins Lager, wenn
    /// <paramref name="pull"/>). Falsch = es fiele etwas weg, der Abbau wird verweigert.
    /// </summary>
    public static bool RefundFits(GameDb db, IReadOnlyDictionary<string, int> refund, Items.Inventory bag, float capacity,
        IReadOnlyDictionary<string, int> stock, int slots, bool pull)
    {
        var simBag = new Items.Inventory();
        simBag.Replace(bag.Items);
        var simStock = stock.ToDictionary(kv => kv.Key, kv => kv.Value);
        foreach (var (id, count) in refund)
        {
            var rest = count - simBag.Add(db, id, count, capacity);
            if (rest > 0 && pull) rest -= Items.Stockpile.AddTo(db, simStock, slots, id, rest);
            if (rest > 0) return false;
        }
        return true;
    }

    /// <summary>Winkel auf das Raster der Drehung runden (Grad, 0 bis unter 360).</summary>
    public static float SnapYaw(float yawDeg, float stepDeg)
    {
        if (stepDeg <= 0f) return yawDeg;
        var snapped = MathF.Round(yawDeg / stepDeg) * stepDeg % 360f;
        return snapped < 0f ? snapped + 360f : snapped;
    }

    /// <summary>Testausgabe: Anzahl gesetzter Teile.</summary>
    public static string Describe(int count) => count.ToString();
}
