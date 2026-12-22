using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Eine feste Reparaturstelle am Turm (<c>tuning.repair.spots</c>). <see cref="Nodes"/> sind Knotennamen, die das
/// Ruinen- und das ausgebaute Turmmodell gemeinsam haben; der Quader liegt im Koordinatensystem des ersten Knotens.
/// </summary>
public sealed record RepairSpotDef(
    string Id, string Part, string Mode, string[] Nodes, string[] Requires, int Count, string Label,
    Vector3 BoxCenter, Vector3 BoxSize, string Model = "", Vector3 ModelOffset = default, float ModelYawDeg = 0f);

/// <summary>
/// Reine Regeln der Turm-Reparatur (GDD Kap. 04/05), ohne Szenenbaum und damit im Selbsttest pruefbar:
/// Kosten einer Stelle, Voraussetzungen und die Turmstufe aus <c>tower.stages[].requirements</c>.
/// </summary>
public static class TowerRules
{
    /// <summary>Das Teil steht und wird geflickt: Kosten mal <c>tower.ruin_start.repair_cost_share</c>, aufgerundet.</summary>
    public const string ModeRepair = "repair";
    /// <summary>Das Teil fehlt und wird neu gesetzt: volle Kosten.</summary>
    public const string ModeBuild = "build";
    /// <summary>
    /// Ein Geraet wird aufgestellt (Funkstation): <c>part</c> ist ein Moebel aus <c>furniture.json</c>, volle Kosten.
    /// Der erste Knoten ist nur der Ankerpunkt; sichtbar wird <see cref="RepairSpotDef.Model"/>.
    /// </summary>
    public const string ModePlace = "place";

    /// <summary>Faengt Rundungsreste der Gleitkomma-Multiplikation ab, bevor aufgerundet wird.</summary>
    private const double CeilSlack = 1e-4;

    public static IReadOnlyList<RepairSpotDef> Spots(Tuning t)
    {
        var list = new List<RepairSpotDef>();
        for (var i = 0; i < t.Count("repair.spots"); i++)
        {
            var p = $"repair.spots.{i}";
            list.Add(new RepairSpotDef(
                t.S($"{p}.id"), t.S($"{p}.part"), t.S($"{p}.mode"), Strings(t, $"{p}.nodes"), Strings(t, $"{p}.requires"),
                t.I($"{p}.count"), t.S($"{p}.label"), Vec(t.FArr($"{p}.box_center_m")), Vec(t.FArr($"{p}.box_size_m")),
                t.Has($"{p}.model") ? t.S($"{p}.model") : "",
                t.Has($"{p}.model_offset_m") ? Vec(t.FArr($"{p}.model_offset_m")) : Vector3.Zero,
                t.Has($"{p}.model_yaw_deg") ? t.F($"{p}.model_yaw_deg") : 0f));
        }
        return list;
    }

    private static string[] Strings(Tuning t, string path) =>
        Enumerable.Range(0, t.Count(path)).Select(i => t.S($"{path}.{i}")).ToArray();

    private static Vector3 Vec(float[] v) => new(v[0], v[1], v[2]);

    // ------------------------------------------------------------------ Huelle des Turms (Startteile des Bausystems)

    /// <summary>Der Eintrag aus <c>tower_parts.json</c>, an dem die Stelle haengt (erster Knoten); null = Knoten des Kerns.</summary>
    public static TowerPartDef? AnchorPart(IReadOnlyList<TowerPartDef> parts, RepairSpotDef spot) =>
        spot.Nodes.Length == 0 ? null : parts.FirstOrDefault(p => p.Node == spot.Nodes[0]);

    /// <summary>
    /// Das Startteil, das die Stelle repariert bzw. setzt: Stellen mit <c>mode repair</c> oder <c>build</c>, deren Knoten in der
    /// Huelle steht (Treppenlauf, Wand, Diele). Null = Kern-Stelle (Strebe, Dach) oder ein Geraet (<c>mode place</c>).
    /// </summary>
    public static TowerPartDef? ShellPart(IReadOnlyList<TowerPartDef> parts, RepairSpotDef spot) =>
        spot.Mode == ModePlace ? null : AnchorPart(parts, spot);

    /// <summary>
    /// Lage des Ankers relativ zum Turmfuss, im Koordinatensystem der alten Turmknoten (darin stehen <c>box_center_m</c> und
    /// <c>model_offset_m</c>): wie das Startteil, nur die Treppe um 90 Grad weiter gedreht (das Turm-Modul lief nach +X, das
    /// Bauteil laeuft nach −Z; <c>tower_parts.json</c> zieht darum 90 Grad ab).
    /// </summary>
    public static Transform3D Anchor(GameDb db, TowerPartDef part)
    {
        var stair = db.PartById.TryGetValue(part.Part, out var def) && def.Slot == BuildCatalog.SlotStair;
        return new Transform3D(new Basis(Vector3.Up, Mathf.DegToRad(part.YawDeg + (stair ? 90f : 0f))), new Vector3(part.Pos[0], part.Pos[1], part.Pos[2]));
    }

    /// <summary>
    /// Ist eine Stelle der Huelle erledigt? Einfache, faire Regel:
    /// <list type="bullet">
    /// <item><c>mode repair</c> (das Teil steht kaputt da): erledigt, sobald an der Stelle kein kaputtes Startteil mehr steht. Das
    /// gilt fuers Flicken (Zustand heil) genauso wie fuers Abbauen oder Ersetzen: Der Schaden ist weg. Abbauen lohnt sich dabei
    /// nicht mehr als Flicken, weil ein kaputtes Teil nur den Rest nach Abzug der Reparaturkosten zurueckgibt.</item>
    /// <item><c>mode build</c> (das Teil fehlt): erledigt, sobald in der Zelle ein Boden liegt, egal ob ueber die Stelle gesetzt oder
    /// frei gebaut (beides kostet die vollen Bauteilkosten). Wird er wieder abgebaut, ist die Stelle wieder offen.</item>
    /// </list>
    /// <paramref name="tagged"/> = das Startteil mit dem Knotennamen der Stelle (null = steht nicht), <paramref name="floorThere"/> = in der Zelle liegt ein Boden.
    /// </summary>
    public static bool ShellDone(RepairSpotDef spot, Placed? tagged, bool floorThere) =>
        spot.Mode == ModeBuild ? floorThere || tagged is not null : tagged is null || tagged.State != PartState.Broken;

    public static float RepairShare(GameDb db) => db.Tower.RuinStart.GetProperty("repair_cost_share").GetSingle();

    /// <summary>Kosten aus den Bauteilkosten: je Material <c>Stueck x Anzahl</c>, beim Flicken mal Anteil und aufgerundet.</summary>
    public static Dictionary<string, int> Cost(IReadOnlyDictionary<string, int> partCost, string mode, float repairShare, int count = 1)
    {
        var share = mode == ModeRepair ? repairShare : 1.0;
        var cost = new Dictionary<string, int>();
        foreach (var (material, each) in partCost)
        {
            var amount = (int)Math.Ceiling(each * count * share - CeilSlack);
            if (amount > 0) cost[material] = amount;
        }
        return cost;
    }

    /// <summary>Stueckkosten des Teils einer Stelle: Bauteil aus <c>buildparts.json</c>, beim Aufstellen Moebel aus <c>furniture.json</c>. Null = unbekannt.</summary>
    public static IReadOnlyDictionary<string, int>? PartCost(GameDb db, RepairSpotDef spot) =>
        spot.Mode == ModePlace
            ? db.FurnitureById.TryGetValue(spot.Part, out var furniture) ? furniture.Cost : null
            : db.PartById.TryGetValue(spot.Part, out var part) ? part.Cost : null;

    /// <summary>Kosten einer Stelle. Unbekanntes Teil wirft (Datenfehler, der Selbsttest prueft jede Stelle).</summary>
    public static Dictionary<string, int> Cost(GameDb db, RepairSpotDef spot) =>
        Cost(PartCost(db, spot) ?? throw new KeyNotFoundException($"Reparaturstelle {spot.Id}: Teil '{spot.Part}' unbekannt"),
            spot.Mode, RepairShare(db), spot.Count);

    /// <summary>Anzeigename einer Turmstufe als Textschluessel (aus <c>tower.stages</c>, von gen_strings.py erzeugt).</summary>
    public static string StageKey(GameDb db, int stage) =>
        db.Tower.Stages.FirstOrDefault(s => s.Stage == stage) is { } def ? $"TOWER_{def.Id}".ToUpperInvariant() : "";

    public static bool RequiresMet(RepairSpotDef spot, IReadOnlySet<string> done) => spot.Requires.All(done.Contains);

    public static bool CanAfford(IReadOnlyDictionary<string, int> cost, Func<string, int> have) => cost.All(kv => have(kv.Key) >= kv.Value);

    /// <summary>
    /// Hoechste Turmstufe, deren Bedingungen samt allen Stufen davor erfuellt sind.
    /// </summary>
    public static int Stage(GameDb db, IReadOnlyList<RepairSpotDef> spots, IReadOnlySet<string> done)
    {
        var stage = 0;
        foreach (var s in db.Tower.Stages.OrderBy(s => s.Stage))
        {
            if (!s.Requirements.All(r => Met(r, db.Tower.RuinStart, spots, done))) break;
            stage = s.Stage;
        }
        return stage;
    }

    /// <summary>
    /// Eine Bedingung aus <c>tower.stages[].requirements</c>. Bekannt sind <c>core_complete</c>, <c>damage_max</c>
    /// und <c>item_repaired</c>; alles andere (Moebel, Rang, Komfort ...) gilt als nicht erfuellt, bis es das System dazu gibt.
    /// </summary>
    public static bool Met(JsonElement requirement, JsonElement ruinStart, IReadOnlyList<RepairSpotDef> spots, IReadOnlySet<string> done)
    {
        if (!requirement.TryGetProperty("type", out var type)) return false;
        switch (type.GetString())
        {
            case "core_complete":
            {
                // Alle beschaedigten oder fehlenden Kernteile dieser Art sind gemacht.
                if (!Text(requirement, "part", out var part)) return false;
                foreach (var core in ruinStart.GetProperty("core").EnumerateArray())
                {
                    if (core.GetProperty("part").GetString() != part) continue;
                    var open = core.GetProperty("total").GetInt32() - core.GetProperty("intact").GetInt32();
                    return DoneCount(spots, done, s => s.Part == part) >= open;
                }
                return false;
            }
            case "damage_max":
            {
                // Hoechstens "max" Schaeden dieser Art duerfen uebrig sein.
                if (!Text(requirement, "damage", out var id) || !requirement.TryGetProperty("max", out var max)) return false;
                foreach (var damage in ruinStart.GetProperty("damage").EnumerateArray())
                {
                    if (damage.GetProperty("id").GetString() != id) continue;
                    var fix = damage.GetProperty("fix_part").GetString();
                    var alt = damage.TryGetProperty("alt_fix_part", out var a) ? a.GetString() : null;
                    var left = damage.GetProperty("count").GetInt32() - DoneCount(spots, done, s => s.Part == fix || (alt is not null && s.Part == alt));
                    return left <= max.GetInt32();
                }
                return false;
            }
            case "item_repaired":
                // Ein Geraet gilt als repariert, wenn die Stelle mit seiner Id gemacht ist.
                return Text(requirement, "item", out var item) && spots.Any(s => s.Id == item) && done.Contains(item);
            default:
                return false;
        }
    }

    private static bool Text(JsonElement e, string name, out string value)
    {
        value = e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString()! : "";
        return value.Length > 0;
    }

    private static int DoneCount(IReadOnlyList<RepairSpotDef> spots, IReadOnlySet<string> done, Func<RepairSpotDef, bool> match) =>
        spots.Where(s => done.Contains(s.Id) && match(s)).Sum(s => s.Count);
}
