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
/// Der Stand, aus dem die Turmstufe folgt: erledigte Reparaturstellen (Kern, Geraete), die gesetzten Teile (Startteile des Turms,
/// frei Gebautes, Moebel), Lage des Turms (Ursprung des Rasters) und der Rang der Gruppe. Jeder Peer hat alle vier.
/// </summary>
public sealed record TowerState(IReadOnlySet<string> Done, IReadOnlyCollection<Placed> Pieces, Transform3D Tower, int Rank)
{
    /// <summary>Nur Reparaturstellen, keine Teile, Rang 0 (Stufe 0 und 1; Selbsttest, Admin).</summary>
    public static TowerState SpotsOnly(IReadOnlySet<string> done) => new(done, Array.Empty<Placed>(), Transform3D.Identity, 0);
}

/// <summary>
/// Eine Bedingung einer Turmstufe mit ihrem Stand, fuers HUD: <see cref="Key"/> = Textschluessel (mit <c>{0}</c>, wenn
/// <see cref="Arg"/> gesetzt ist; <see cref="ArgIsKey"/> = Arg ist selbst ein Textschluessel), <see cref="Have"/> von
/// <see cref="Need"/>. <c>Need == 1</c> ist ein Ja/Nein (Haken statt Zaehler). <see cref="Type"/> = Art aus <c>tower.json</c>.
/// </summary>
public readonly record struct TowerNeed(string Type, string Key, int Have, int Need, string Arg = "", bool ArgIsKey = false)
{
    public bool Met => Have >= Need;
}

/// <summary>
/// Reine Regeln der Turm-Reparatur und der Turmstufen (GDD Kap. 04/05), ohne Szenenbaum und damit im Selbsttest pruefbar:
/// Kosten einer Stelle, Voraussetzungen und die Turmstufe aus <c>tower.stages[].requirements</c>.
/// <para><b>Turmstufen.</b> Die Stufe ist die hoechste, deren Bedingungen samt allen Stufen davor erfuellt sind, gerechnet aus dem
/// <see cref="TowerState"/> (<see cref="Stage(GameDb, Tuning, IReadOnlyList{RepairSpotDef}, TowerState)"/>). Sie folgt dem Stand
/// und kann wieder sinken, wenn jemand abbaut; was eine Stufe freigeschaltet hat, bleibt (hoechste erreichte Stufe,
/// <see cref="TowerRepair.BestStage"/>). Je Art eine einfache Regel (<see cref="NeedOf"/>), Werte in <c>tower.json</c>
/// (<c>stages</c>, <c>cabin</c>). <see cref="Missing"/> sagt, was zur naechsten Stufe fehlt.</para>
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

    // ------------------------------------------------------------------ Turmstufen

    public const string TypeCore = "core_complete", TypeDamage = "damage_max", TypeItem = "item_repaired",
        TypeTight = "weather_tight_openings", TypeGlass = "glass_inserts_or_panorama", TypeFurniture = "furniture_tag",
        TypeComfort = "comfort", TypeDeck = "deck_floor", TypeRailing = "railing_closed", TypeRank = "rank";

    /// <summary>Alle Arten von Bedingungen, die <see cref="NeedOf"/> auswertet (Lint und Selbsttest pruefen die Daten dagegen).</summary>
    public static readonly string[] Types = { TypeCore, TypeDamage, TypeItem, TypeTight, TypeGlass, TypeFurniture, TypeComfort, TypeDeck, TypeRailing, TypeRank };

    public const string NeedCore = "TOWER_NEED_CORE", NeedItem = "TOWER_NEED_ITEM", NeedClosed = "TOWER_NEED_CLOSED",
        NeedTight = "TOWER_NEED_TIGHT", NeedGlass = "TOWER_NEED_GLASS", NeedComfort = "TOWER_NEED_COMFORT", NeedDeck = "TOWER_NEED_DECK",
        NeedRailing = "TOWER_NEED_RAILING", NeedRank = "TOWER_NEED_RANK";
    /// <summary>Ueberschrift der Liste im HUD: <c>{0}</c> = Stufe, <c>{1}</c> = Name; und der Satz, wenn nichts mehr fehlt.</summary>
    public const string NeedTitle = "TOWER_NEED_TITLE", NeedTop = "TOWER_NEED_TOP";

    private static readonly (int X, int Z)[] Sides = { (0, -1), (-1, 0), (0, 1), (1, 0) };

    /// <summary>Hoechste Turmstufe nur aus den Reparaturstellen (ohne Teile, Rang 0): reicht bis Stufe 1.</summary>
    public static int Stage(GameDb db, IReadOnlyList<RepairSpotDef> spots, IReadOnlySet<string> done) =>
        Stage(db, GameData.Tuning, spots, TowerState.SpotsOnly(done));

    /// <summary>Hoechste Turmstufe, deren Bedingungen samt allen Stufen davor erfuellt sind.</summary>
    public static int Stage(GameDb db, Tuning t, IReadOnlyList<RepairSpotDef> spots, TowerState state)
    {
        var eval = new Eval(db, t, spots, state);
        var stage = 0;
        foreach (var s in db.Tower.Stages.OrderBy(s => s.Stage))
        {
            if (!s.Requirements.All(r => eval.Need(r).Met)) break;
            stage = s.Stage;
        }
        return stage;
    }

    /// <summary>Alle Bedingungen einer Stufe mit ihrem Stand (erfuellte eingeschlossen), in der Reihenfolge der Daten.</summary>
    public static IReadOnlyList<TowerNeed> Needs(GameDb db, Tuning t, IReadOnlyList<RepairSpotDef> spots, TowerState state, int stage)
    {
        var eval = new Eval(db, t, spots, state);
        return db.Tower.Stages.FirstOrDefault(s => s.Stage == stage) is { } def ? def.Requirements.Select(eval.Need).ToList() : new List<TowerNeed>();
    }

    /// <summary>
    /// Was fuer die naechste Stufe fehlt: die nicht erfuellten Bedingungen der Stufe ueber der heutigen. Leer = ganz oben.
    /// Rein und auf jedem Peer gleich; das HUD zeigt je Eintrag Text und <c>Have/Need</c>.
    /// </summary>
    public static IReadOnlyList<TowerNeed> Missing(GameDb db, Tuning t, IReadOnlyList<RepairSpotDef> spots, TowerState state) =>
        Needs(db, t, spots, state, Stage(db, t, spots, state) + 1).Where(n => !n.Met).ToList();

    /// <summary>Eine einzelne Bedingung mit ihrem Stand. Unbekannte Art: nie erfuellt, leerer Schluessel.</summary>
    public static TowerNeed NeedOf(GameDb db, Tuning t, JsonElement requirement, IReadOnlyList<RepairSpotDef> spots, TowerState state) =>
        new Eval(db, t, spots, state).Need(requirement);

    /// <summary>Rang, den eine Stufe samt allen davor verlangt.</summary>
    public static int RankFor(GameDb db, int stage) =>
        db.Tower.Stages.Where(s => s.Stage <= stage).SelectMany(s => s.Requirements)
            .Where(r => r.TryGetProperty("type", out var type) && type.GetString() == TypeRank && r.TryGetProperty("min", out _))
            .Select(r => r.GetProperty("min").GetInt32()).DefaultIfEmpty(0).Max();

    /// <summary>
    /// Hoechste Turmstufe, die das Spiel heute erreichen kann: alle Reparaturstellen erledigt, hoechster Rang und der Beispiel-Turm
    /// (<see cref="DemoPieces"/>), der nur Teile setzt, die vor der jeweiligen Stufe freigeschaltet und setzbar sind.
    /// </summary>
    public static int MaxStage(GameDb db, Tuning t)
    {
        var spots = Spots(t);
        var top = db.Tower.Stages.Max(s => s.Stage);
        var rank = db.Progression.Ranks.Max(r => r.Rank);
        return Stage(db, t, spots, new TowerState(spots.Select(s => s.Id).ToHashSet(), DemoPieces(db, t, Transform3D.Identity, top), Transform3D.Identity, rank));
    }

    /// <summary>
    /// Eine Bedingung aus <c>tower.stages[].requirements</c>, nur die Arten aus den Reparaturstellen (<c>core_complete</c>,
    /// <c>damage_max</c>, <c>item_repaired</c>); alles andere gilt hier als nicht erfuellt (dafuer: <see cref="NeedOf"/>).
    /// </summary>
    public static bool Met(JsonElement requirement, JsonElement ruinStart, IReadOnlyList<RepairSpotDef> spots, IReadOnlySet<string> done) =>
        SpotNeed(requirement, ruinStart, spots, done) is { Met: true };

    private static TowerNeed? SpotNeed(JsonElement requirement, JsonElement ruinStart, IReadOnlyList<RepairSpotDef> spots, IReadOnlySet<string> done)
    {
        if (!Text(requirement, "type", out var type)) return null;
        switch (type)
        {
            case TypeCore:
            {
                // Alle beschaedigten oder fehlenden Kernteile dieser Art sind gemacht.
                if (!Text(requirement, "part", out var part)) return null;
                foreach (var core in ruinStart.GetProperty("core").EnumerateArray())
                {
                    if (core.GetProperty("part").GetString() != part) continue;
                    var open = core.GetProperty("total").GetInt32() - core.GetProperty("intact").GetInt32();
                    return new TowerNeed(type, NeedCore, Math.Min(open, DoneCount(spots, done, s => s.Part == part)), open, $"BUILDPARTS_{part}".ToUpperInvariant(), true);
                }
                return null;
            }
            case TypeDamage:
            {
                // Hoechstens "max" Schaeden dieser Art duerfen uebrig sein.
                if (!Text(requirement, "damage", out var id) || !requirement.TryGetProperty("max", out var max)) return null;
                foreach (var damage in ruinStart.GetProperty("damage").EnumerateArray())
                {
                    if (damage.GetProperty("id").GetString() != id) continue;
                    var fix = damage.GetProperty("fix_part").GetString();
                    var alt = damage.TryGetProperty("alt_fix_part", out var a) ? a.GetString() : null;
                    var need = Math.Max(0, damage.GetProperty("count").GetInt32() - max.GetInt32());
                    var have = DoneCount(spots, done, s => s.Part == fix || (alt is not null && s.Part == alt));
                    return new TowerNeed(type, $"TOWER_NEED_DAMAGE_{id}".ToUpperInvariant(), Math.Min(need, have), need);
                }
                return null;
            }
            case TypeItem:
                // Ein Geraet gilt als repariert, wenn die Stelle mit seiner Id gemacht ist.
                return Text(requirement, "item", out var item) && spots.Any(s => s.Id == item)
                    ? new TowerNeed(type, NeedItem, done.Contains(item) ? 1 : 0, 1, $"FURNITURE_{item}".ToUpperInvariant(), true)
                    : null;
            default:
                return null;
        }
    }

    /// <summary>Die Kabinenebene als Raster: Boeden (Zellen), Waende und Gelaender (Kanten), Einsaetze (Kanten), Treppenloch.</summary>
    private sealed class Level
    {
        public readonly HashSet<(int X, int Z)> Floors = new();
        public readonly Dictionary<(int X2, int Z2), (Placed Piece, BuildPartDef Part)> Edges = new();
        public readonly Dictionary<(int X2, int Z2), (Placed Piece, BuildPartDef Part)> Inserts = new();
        public readonly HashSet<(int X, int Z)> Hatch = new();
    }

    /// <summary>Wertet die Bedingungen gegen einen Stand aus; das Raster der Kabinenebene wird nur einmal und nur bei Bedarf gebaut.</summary>
    private sealed class Eval
    {
        private readonly GameDb _db;
        private readonly Tuning _t;
        private readonly IReadOnlyList<RepairSpotDef> _spots;
        private readonly TowerState _s;
        private readonly TowerCabinDef _cabin;
        private readonly BuildGrid _grid;
        private Level? _level;
        private List<FurnitureDef>? _furniture;

        public Eval(GameDb db, Tuning t, IReadOnlyList<RepairSpotDef> spots, TowerState state)
        {
            (_db, _t, _spots, _s, _cabin) = (db, t, spots, state, db.Tower.Cabin);
            _grid = BuildGrid.From(t, state.Tower.Origin);
        }

        /// <summary>Zelle des Rasters zu einer Zelle relativ zum Turm (<c>tower_parts.json</c>, <c>cabin.hatch_cells</c>).</summary>
        private (int X, int Z) Cell(int x, int z) => _grid.CellOf(_s.Tower * new Vector3(x * _grid.Cell, _cabin.YM, z * _grid.Cell));

        private Level Shell
        {
            get
            {
                if (_level is not null) return _level;
                var level = new Level();
                foreach (var c in _cabin.HatchCells) level.Hatch.Add(Cell(c[0], c[1]));
                var h = _grid.HeightIndex(_s.Tower.Origin.Y + _cabin.YM);
                foreach (var p in _s.Pieces)
                {
                    if (!_db.PartById.TryGetValue(p.Id, out var part)) continue;
                    var (x2, z2, ph) = _grid.Key(p.Pos);
                    // Nur die Kabinenebene des Turms: gleiche Hoehenstufe, innerhalb der Grenze (samt deren Aussenkante).
                    if (ph != h || Math.Abs(x2) > 2 * _cabin.LimitHalfCells + 1 || Math.Abs(z2) > 2 * _cabin.LimitHalfCells + 1) continue;
                    switch (part.Slot)
                    {
                        case BuildCatalog.SlotFloor or BuildCatalog.SlotTrap or BuildCatalog.SlotBalcony when BuildGrid.IsCell(x2, z2):
                            level.Floors.Add((x2 / 2, z2 / 2));
                            break;
                        case BuildCatalog.SlotWall or BuildCatalog.SlotRailing when BuildGrid.IsEdge(x2, z2):
                            level.Edges[(x2, z2)] = (p, part);
                            break;
                        case BuildCatalog.SlotInsert when BuildGrid.IsEdge(x2, z2):
                            level.Inserts[(x2, z2)] = (p, part);
                            break;
                    }
                }
                return _level = level;
            }
        }

        /// <summary>Moebel «im Turm»: ueber dem Turmfeld (bis <c>cabin.limit_half_cells</c>) und auf Kabinenhoehe oder hoeher.</summary>
        private List<FurnitureDef> Furniture
        {
            get
            {
                if (_furniture is not null) return _furniture;
                var inverse = _s.Tower.AffineInverse();
                var reach = (_cabin.LimitHalfCells + 0.5f) * _grid.Cell;
                var list = new List<FurnitureDef>();
                foreach (var p in _s.Pieces)
                {
                    if (!_db.FurnitureById.TryGetValue(p.Id, out var def) || def.Yard) continue; // Platz ums Lager zaehlt nicht zur Turmstufe
                    var local = inverse * p.Pos;
                    if (Mathf.Abs(local.X) <= reach && Mathf.Abs(local.Z) <= reach && local.Y >= _cabin.YM - _cabin.HeightSlackM) list.Add(def);
                }
                return _furniture = list;
            }
        }

        private bool Outside((int X, int Z) cell) => Math.Abs(cell.X) > _cabin.LimitHalfCells || Math.Abs(cell.Z) > _cabin.LimitHalfCells;

        /// <summary>Dicht: volle Wand, nicht kaputt, und in ihrer Oeffnung sitzt ein passender Einsatz, der nicht kaputt ist (vernagelt zaehlt).</summary>
        private bool Tight((int, int) edge)
        {
            var (piece, part) = Shell.Edges[edge];
            if (piece.State == PartState.Broken || (part.HeightM ?? float.MaxValue) < _t.F("build.wall_height_m")) return false;
            return part.Opening is not { } opening ||
                   (Shell.Inserts.TryGetValue(edge, out var insert) && insert.Piece.State != PartState.Broken && insert.Part.Fits == opening);
        }

        /// <summary>Verglast: heile Wand mit heilem Glas-Einsatz, oder eine Wand, die selbst aus Glas ist (Panorama). Vernageltes zaehlt nicht.</summary>
        private bool Glazed((int, int) edge)
        {
            var (piece, part) = Shell.Edges[edge];
            if (part.Slot != BuildCatalog.SlotWall || piece.State == PartState.Broken) return false;
            if (part.Opening is null) return part.Cost.ContainsKey(_cabin.GlassMaterial);
            return Shell.Inserts.TryGetValue(edge, out var insert) && insert.Piece.State == PartState.Ok && insert.Part.Cost.ContainsKey(_cabin.GlassMaterial);
        }

        /// <summary>
        /// Der Raum ums Treppenloch: von dort aus alle Zellen, die ohne Wand dazwischen erreichbar sind (Gelaender halten nichts ab,
        /// Boeden spielen keine Rolle). <c>Open</c> = man kommt so bis hinter die Grenze der Ebene, die Kabine ist also irgendwo offen.
        /// <c>Walls</c> = Wandfelder, die den Raum begrenzen, <c>Tight</c> = wie viele davon dicht sind.
        /// </summary>
        private (bool Open, int Tight, int Walls) Room()
        {
            var level = Shell;
            var seen = new HashSet<(int X, int Z)>(level.Hatch);
            var queue = new Queue<(int X, int Z)>(level.Hatch);
            var walls = new HashSet<(int, int)>();
            var open = level.Hatch.Count == 0;
            while (queue.Count > 0)
            {
                var (x, z) = queue.Dequeue();
                foreach (var (dx, dz) in Sides)
                {
                    var edge = (2 * x + dx, 2 * z + dz);
                    if (level.Edges.TryGetValue(edge, out var wall) && wall.Part.Slot == BuildCatalog.SlotWall)
                    {
                        walls.Add(edge);
                        continue;
                    }
                    var next = (X: x + dx, Z: z + dz);
                    if (Outside(next)) open = true;
                    else if (seen.Add(next)) queue.Enqueue(next);
                }
            }
            return (open, walls.Count(Tight), walls.Count);
        }

        public TowerNeed Need(JsonElement r)
        {
            if (SpotNeed(r, _db.Tower.RuinStart, _spots, _s.Done) is { } spot) return spot;
            if (!Text(r, "type", out var type)) return new TowerNeed("", "", 0, 1);
            var min = r.TryGetProperty("min", out var m) && m.ValueKind == JsonValueKind.Number ? m.GetInt32() : 1;
            switch (type)
            {
                case TypeTight:
                {
                    // Erst muss die Kabine rundum zu sein (Ja/Nein), dann zaehlen die dichten Wandfelder.
                    var (open, tight, walls) = Room();
                    return open || walls == 0 ? new TowerNeed(type, NeedClosed, 0, 1) : new TowerNeed(type, NeedTight, tight, walls);
                }
                case TypeGlass:
                    return new TowerNeed(type, NeedGlass, Shell.Edges.Keys.Count(Glazed), min);
                case TypeFurniture:
                    return Text(r, "tag", out var tag)
                        ? new TowerNeed(type, $"TOWER_NEED_FURNITURE_{tag}".ToUpperInvariant(), Furniture.Count(f => f.Tags.Contains(tag)), min)
                        : new TowerNeed(type, "", 0, 1);
                case TypeComfort:
                    return new TowerNeed(type, NeedComfort, Comfort(Furniture, _cabin.ComfortMaxPerKind), min);
                case TypeDeck:
                {
                    var (have, need) = (0, 0);
                    var hatch = Shell.Hatch;
                    for (var x = -_cabin.DeckHalfCells; x <= _cabin.DeckHalfCells; x++)
                    for (var z = -_cabin.DeckHalfCells; z <= _cabin.DeckHalfCells; z++)
                    {
                        var cell = Cell(x, z);
                        if (hatch.Contains(cell)) continue;
                        need++;
                        if (Shell.Floors.Contains(cell)) have++;
                    }
                    return new TowerNeed(type, NeedDeck, have, Math.Max(1, need));
                }
                case TypeRailing:
                {
                    // Jede Kante eines Bodens, hinter der es hinuntergeht (kein Boden, nicht das Treppenloch), braucht Gelaender oder Wand.
                    var (safe, edges) = (0, 0);
                    foreach (var (x, z) in Shell.Floors)
                    {
                        foreach (var (dx, dz) in Sides)
                        {
                            var next = (x + dx, z + dz);
                            if (Shell.Floors.Contains(next) || Shell.Hatch.Contains(next)) continue;
                            edges++;
                            if (Shell.Edges.TryGetValue((2 * x + dx, 2 * z + dz), out var rail) && rail.Piece.State != PartState.Broken) safe++;
                        }
                    }
                    return edges == 0 ? new TowerNeed(type, NeedRailing, 0, 1) : new TowerNeed(type, NeedRailing, safe, edges);
                }
                case TypeRank:
                    return _db.Progression.Ranks.FirstOrDefault(rank => rank.Rank == min) is { } def
                        ? new TowerNeed(type, NeedRank, _s.Rank >= min ? 1 : 0, 1, $"PROGRESSION_{def.Id}".ToUpperInvariant(), true)
                        : new TowerNeed(type, NeedRank, 0, 1, min.ToString());
                default:
                    return new TowerNeed(type, "", 0, 1);
            }
        }
    }

    /// <summary>Wohnlichkeit: Summe <c>comfort</c> der Moebel, je Art zaehlen hoechstens <paramref name="maxPerKind"/> Exemplare.</summary>
    public static int Comfort(IEnumerable<FurnitureDef> furniture, int maxPerKind) =>
        furniture.GroupBy(f => f.Id).Sum(g => g.First().Comfort * Math.Min(g.Count(), Math.Max(1, maxPerKind)));

    // ------------------------------------------------------------------ Beispiel-Turm (Selbsttest, Dev, hoechste erreichbare Stufe)

    /// <summary>
    /// Ein Satz Teile, der die Bedingungen bis <paramref name="stage"/> erfuellt, soweit sie an Teilen haengen (reine Funktion):
    /// bis Stufe 1 die Ruine (<c>tower_parts.ruin</c>), darueber die ganze Huelle (<c>tower_parts.restored</c>) und dazu die Moebel,
    /// die die Stufen 2 bis <paramref name="stage"/> verlangen (Tags, Wohnlichkeit). Fuer jede Bedingung nur Moebel, die im Baumenue
    /// setzbar, nicht erst ab dieser Stufe freigeschaltet und weder bestellt noch gefunden werden muessen: Kann der Beispiel-Turm eine Stufe nicht erfuellen, ist sie mit
    /// den Daten nicht erreichbar (<see cref="MaxStage"/>). Kern und Geraete (Reparaturstellen) und der Rang gehoeren nicht dazu.
    /// </summary>
    public static List<Placed> DemoPieces(GameDb db, Tuning t, Transform3D tower, int stage)
    {
        var entries = BuildCatalog.Entries(db, t);
        var yaw = Mathf.RadToDeg(tower.Basis.GetEuler().Y);
        var cabin = db.Tower.Cabin;
        var cell = t.F("build.grid_cell_m");
        var list = new List<Placed>();
        foreach (var def in stage <= 1 ? db.TowerParts.Ruin : db.TowerParts.Restored)
        {
            if (!PartState.Placeable(def.State) || def.Pos.Length != 3 || BuildCatalog.Find(entries, def.Part) is not { Kind: BuildKind.Part }) continue;
            list.Add(new Placed(list.Count + 1, def.Part, tower * new Vector3(def.Pos[0], def.Pos[1], def.Pos[2]), Mathf.PosMod(def.YawDeg + yaw, 360f), def.State, def.Node));
        }
        if (stage <= 1) return list;

        // Moebel: je Stufe, was ihre Bedingungen verlangen, aus dem, was vor ihr setzbar ist (guenstige Kennung zuerst: stabil).
        var furniture = new List<FurnitureDef>();
        foreach (var s in db.Tower.Stages.Where(s => s.Stage >= 2 && s.Stage <= stage).OrderBy(s => s.Stage))
        {
            // Ohne Moebel hinter Bestellung oder Fund: Die Stufe soll ohne Einkauf und ohne Glueck erreichbar sein.
            var allowed = entries.Where(e => e.Kind == BuildKind.Furniture && !e.Later && (e.Unlock?.TowerStage ?? 0) < s.Stage &&
                                             e.Unlock is not ({ Catalog: not null } or { Find: not null } or { Tape: not null }))
                .Select(e => db.FurnitureById[e.Id]).Where(f => !f.Yard).ToList();
            foreach (var r in s.Requirements)
            {
                if (!Text(r, "type", out var type) || !r.TryGetProperty("min", out var m)) continue;
                var min = m.GetInt32();
                if (type == TypeFurniture && Text(r, "tag", out var tag) && allowed.FirstOrDefault(f => f.Tags.Contains(tag)) is { } tagged)
                    while (furniture.Count(f => f.Tags.Contains(tag)) < min) furniture.Add(tagged);
                if (type != TypeComfort) continue;
                // Erst von jeder Sorte eines (keine zwei Kamine nebeneinander), und nur, was in seine Zelle passt
                for (var n = 1; n <= cabin.ComfortMaxPerKind; n++)
                    foreach (var f in allowed.Where(f => f.Comfort > 0 && f.Footprint.Max() <= cell).OrderByDescending(f => f.Comfort).ThenBy(f => f.Id))
                        if (Comfort(furniture, cabin.ComfortMaxPerKind) < min && furniture.Count(x => x.Id == f.Id) < n) furniture.Add(f);
            }
        }
        // Stellplaetze: die Zellen der Kabine und des Umgangs ohne das Treppenloch, von innen nach aussen.
        var hatch = cabin.HatchCells.Select(c => (c[0], c[1])).ToHashSet();
        var cells = new List<(int X, int Z)>();
        for (var x = -cabin.DeckHalfCells; x <= cabin.DeckHalfCells; x++)
        for (var z = -cabin.DeckHalfCells; z <= cabin.DeckHalfCells; z++)
            if (!hatch.Contains((x, z))) cells.Add((x, z));
        cells = cells.OrderBy(c => Math.Max(Math.Abs(c.X), Math.Abs(c.Z)) >= cabin.DeckHalfCells ? 1 : 0).ThenBy(c => c.Z).ThenBy(c => c.X).ToList();
        for (var i = 0; i < furniture.Count && i < cells.Count; i++)
            list.Add(new Placed(list.Count + 1, furniture[i].Id, tower * new Vector3(cells[i].X * cell, cabin.YM, cells[i].Z * cell), yaw));
        return list;
    }

    /// <summary>Liegt im Treppenloch der Kabine (<c>cabin.hatch_cells</c>) ein Boden? Dann raeumt der Turmkern Gelaender und Streifen weg.</summary>
    public static bool HatchCovered(GameDb db, Tuning t, Transform3D tower, IEnumerable<Placed> pieces)
    {
        var (cabin, cell) = (db.Tower.Cabin, t.F("build.grid_cell_m"));
        var hatch = cabin.HatchCells.Select(c => tower * new Vector3(c[0] * cell, cabin.YM, c[1] * cell)).ToList();
        return pieces.Any(p => db.PartById.TryGetValue(p.Id, out var part) && BuildCatalog.FloorLike(part.Slot) &&
                               hatch.Any(h => h.DistanceTo(p.Pos) < cell * 0.5f));
    }

    /// <summary>
    /// Reparaturstellen, die fuer <paramref name="stage"/> erledigt sein muessen: solange eine Bedingung aus den Stellen (Kern,
    /// Schaeden, Geraete) der Stufen bis dahin offen ist, die erste Stelle mit erfuellten Voraussetzungen, die eine solche Bedingung
    /// voranbringt; gibt es keine, die erste, die ueberhaupt geht (sie kann Voraussetzung einer anderen sein).
    /// </summary>
    public static HashSet<string> SpotsFor(GameDb db, IReadOnlyList<RepairSpotDef> spots, int stage)
    {
        var done = new HashSet<string>();
        var needs = db.Tower.Stages.Where(s => s.Stage <= stage).SelectMany(s => s.Requirements).ToList();
        int Open(IReadOnlySet<string> with) => needs.Select(r => SpotNeed(r, db.Tower.RuinStart, spots, with)).Sum(n => n is { } need ? Math.Max(0, need.Need - need.Have) : 0);
        while (Open(done) > 0)
        {
            var free = spots.Where(s => !done.Contains(s.Id) && RequiresMet(s, done)).ToList();
            var next = free.FirstOrDefault(s => Open(done.Append(s.Id).ToHashSet()) < Open(done)) ?? free.FirstOrDefault();
            if (next is null) break;
            done.Add(next.Id);
        }
        return done;
    }

    private static bool Text(JsonElement e, string name, out string value)
    {
        value = e.TryGetProperty(name, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString()! : "";
        return value.Length > 0;
    }

    private static int DoneCount(IReadOnlyList<RepairSpotDef> spots, IReadOnlySet<string> done, Func<RepairSpotDef, bool> match) =>
        spots.Where(s => done.Contains(s.Id) && match(s)).Sum(s => s.Count);
}
