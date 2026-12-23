using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>Was an einem Teil Farbe bekommt: Flaeche (bei Waenden die Aussenseite), Rahmen und Leisten, Innenseite einer Wand bzw. Stoff eines Moebels.</summary>
public enum PaintSlot { Face = 0, Trim = 1, Inside = 2 }

/// <summary>Eine Anstrichfarbe aus <c>palette.json → paint_sets</c>. <see cref="Set"/> = Farbmuster, zu dem sie gehoert.</summary>
public sealed record PaintColor(int Index, string Key, Color Color, string Set)
{
    public string NameKey => $"COLOR_{Key["PAINT_".Length..]}";
}

/// <summary>
/// Regeln fuers Streichen (GDD Kap. 05), ohne Engine pruefbar. Der Anstrich eines Teils ist eine Zahl (<see cref="Placed.Paint"/>): je
/// <see cref="PaintSlot"/> acht Bit, 0 = ungestrichen, sonst die laufende Nummer der Farbe. Im Spielstand stehen die Namen der Farben.
/// </summary>
public static class PaintRules
{
    public const string BaseSet = "base", Material = "paint";
    public const int Slots = 3;
    private const int Bits = 8, Mask = 0xFF;

    private static GameDb? _db;
    private static IReadOnlyList<PaintColor> _colors = Array.Empty<PaintColor>();

    /// <summary>Alle Farben in der Reihenfolge der Daten; die Nummer beginnt bei 1.</summary>
    public static IReadOnlyList<PaintColor> Colors(GameDb db)
    {
        if (ReferenceEquals(_db, db)) return _colors;
        var list = new List<PaintColor>();
        foreach (var (set, entries) in db.Palette["paint_sets"]!.AsObject())
            foreach (var entry in entries!.AsArray())
                list.Add(new PaintColor(list.Count + 1, entry!["key"]!.GetValue<string>(), new Color(entry["hex"]!.GetValue<string>()), set));
        (_db, _colors) = (db, list);
        return list;
    }

    public static PaintColor? Find(GameDb db, int index) => index > 0 && index <= Colors(db).Count ? Colors(db)[index - 1] : null;
    public static PaintColor? Find(GameDb db, string key) => Colors(db).FirstOrDefault(c => c.Key == key);

    public static int Get(int paint, PaintSlot slot) => (paint >> (Bits * (int)slot)) & Mask;
    public static int With(int paint, PaintSlot slot, int color) => (paint & ~(Mask << (Bits * (int)slot))) | ((color & Mask) << (Bits * (int)slot));

    /// <summary>Fuer den Spielstand: Farbnamen je Slot (leer = ungestrichen), null = das ganze Teil ist ungestrichen.</summary>
    public static string[]? ToKeys(GameDb db, int paint) =>
        paint == 0 ? null : Enumerable.Range(0, Slots).Select(i => Find(db, Get(paint, (PaintSlot)i))?.Key ?? "").ToArray();

    /// <summary>Aus dem Spielstand; Farben, die es nicht mehr gibt, fallen weg.</summary>
    public static int FromKeys(GameDb db, string[]? keys)
    {
        var paint = 0;
        for (var i = 0; i < Math.Min(Slots, keys?.Length ?? 0); i++)
            if (Find(db, keys![i]) is { } color) paint = With(paint, (PaintSlot)i, color.Index);
        return paint;
    }

    /// <summary>
    /// Ist das Farbmuster offen? Das Grundsortiment immer, bestellte nach der Lieferung (<c>equipment.consumables_catalog.unlocks_palette</c>),
    /// die uebrigen ab einer Turmstufe (<c>build.paint.set_stage</c>). Sonst der Grund der Sperre.
    /// </summary>
    public static BuildLock SetLock(GameDb db, Tuning t, string set, int stage)
    {
        var free = new BuildLock("");
        if (set == BaseSet || BuildCatalog.UnlockAll) return free;
        if (db.Equipment.ConsumablesCatalog.FirstOrDefault(c => c.UnlocksPalette == set) is { } pack)
            return BuildCatalog.Has(pack.Id) ? free : new BuildLock(BuildCatalog.LockCatalog, $"EQUIPMENT_{pack.Id}".ToUpperInvariant(), true);
        if (!t.Has($"build.paint.set_stage.{set}")) return new BuildLock(BuildCatalog.LockLater);
        var need = t.I($"build.paint.set_stage.{set}");
        return stage >= need ? free : new BuildLock(BuildCatalog.LockStage, need.ToString());
    }

    /// <summary>So viele Farbeinheiten kosten <paramref name="strokes"/> Flaechen, wenn in der offenen Dose noch <paramref name="open"/> stecken.</summary>
    public static int UnitsFor(int strokes, int open, int perUnit) => strokes <= open ? 0 : (strokes - open + perUnit - 1) / perUnit;

    /// <summary>
    /// Farbroller: alle Teile, die mit <paramref name="start"/> eine Flaeche bilden. Waende gleicher Flucht und Hoehe, Zaeune und Gelaender
    /// ueber gemeinsame Pfosten, sonst gleiche Art Zelle an Zelle.
    /// </summary>
    public static List<Placed> Connected(GameDb db, BuildGrid grid, Placed start, IEnumerable<Placed> pieces, int max)
    {
        if (!db.PartById.TryGetValue(start.Id, out var first)) return new List<Placed> { start };
        var edge = first.Slot is BuildCatalog.SlotWall;
        var post = first.Slot is BuildCatalog.SlotRailing or BuildCatalog.SlotFence;
        if (!edge && !post && !BuildCatalog.FloorLike(first.Slot) && !BuildCatalog.RoofLike(first.Slot)) return new List<Placed> { start };
        static bool AlongX(Placed p) => Mathf.PosMod(BuildGrid.Quarter(p.YawDeg), 2) == 0; // Front nach ±Z: die Wand laeuft in x
        var key = grid.Key(start.Pos);
        var same = pieces.Where(p => db.PartById.TryGetValue(p.Id, out var part) && part.Slot == first.Slot && grid.Key(p.Pos).H == key.H)
            .Where(p => !edge || (AlongX(p) == AlongX(start) && (AlongX(p) ? grid.Key(p.Pos).Z2 == key.Z2 : grid.Key(p.Pos).X2 == key.X2))).ToList();
        bool Touch(Placed a, Placed b)
        {
            var (ka, kb) = (grid.Key(a.Pos), grid.Key(b.Pos));
            if (!post) return Math.Abs(ka.X2 - kb.X2) + Math.Abs(ka.Z2 - kb.Z2) == 2 && (ka.X2 == kb.X2 || ka.Z2 == kb.Z2);
            var ends = Ends(a, ka).Intersect(Ends(b, kb));
            return ends.Any();
        }
        static IEnumerable<(int, int)> Ends(Placed p, (int X2, int Z2, int H) k) =>
            AlongX(p) ? new[] { (k.X2 - 1, k.Z2), (k.X2 + 1, k.Z2) } : new[] { (k.X2, k.Z2 - 1), (k.X2, k.Z2 + 1) };
        var found = new List<Placed> { start };
        for (var i = 0; i < found.Count && found.Count < max; i++)
            foreach (var p in same)
                if (found.Count < max && found.All(f => f.Uid != p.Uid) && Touch(found[i], p)) found.Add(p);
        return found;
    }

    /// <summary>Naechster Farbplatz nach <paramref name="now"/> in der Reihe Flaeche, Rahmen, Stoff, den das Teil hat; hat es keinen anderen, bleibt es dabei.</summary>
    public static PaintSlot NextPart(PaintSlot now, Func<PaintSlot, bool> has)
    {
        for (var i = 1; i < Slots; i++)
            if ((PaintSlot)(((int)now + i) % Slots) is var next && has(next)) return next;
        return now;
    }

    /// <summary>Welche Seite einer Wand zeigt nach <paramref name="toward"/> (waagrechte Weltrichtung zum Betrachter)?</summary>
    public static PaintSlot SideOf(Placed wall, Vector3 toward) =>
        new Basis(Vector3.Up, Mathf.DegToRad(wall.YawDeg)).Z.Dot(toward) >= 0f ? PaintSlot.Face : PaintSlot.Inside;
}

/// <summary>Materialien der Anmal-Slots: gestrichen in einer Farbe, ungestrichen in der Oberflaeche des Teils, Waende auf Wunsch innen anders.</summary>
public static class PaintMaterials
{
    private const string Dir = "res://assets/materials/surf/";
    private const string OuterMeta = "outer";
    private static readonly Dictionary<(string, Color), BaseMaterial3D> Solid = new();
    private static readonly Dictionary<(BaseMaterial3D, BaseMaterial3D), ShaderMaterial> Sides = new();

    private const string Wood = "PAINT", Cloth = "PAL_WoolCream";

    /// <summary>Anstrich in dieser Farbe auf Holz oder auf dem Grund <paramref name="ground"/> (eine Kopie je Farbe fuer alle Teile).</summary>
    public static BaseMaterial3D Painted(Color color, string ground = Wood)
    {
        if (Solid.TryGetValue((ground, color), out var known)) return known;
        var copy = (BaseMaterial3D)Res.Load<Material>($"{Dir}{ground}.tres").Duplicate();
        World.Surfaces.SetColor(copy, color);
        return Solid[(ground, color)] = copy;
    }

    /// <summary>
    /// Ungestrichene Flaeche eines Bauteils: das erste Muster aus <c>build.paint.raw</c>, das im Modellnamen vorkommt (Wellblech: Zink,
    /// Schindeln: graues Holz, sonst rohes Holz). Null = das Material des Modells bleibt.
    /// </summary>
    public static BaseMaterial3D? Raw(Tuning t, string model, PaintSlot slot = PaintSlot.Face)
    {
        for (var i = 0; i < t.Count("build.paint.raw"); i++)
            if (model.Contains(t.S($"build.paint.raw.{i}.match"), StringComparison.OrdinalIgnoreCase))
                return Res.Load<Material>(Dir + t.S($"build.paint.raw.{i}.{(slot == PaintSlot.Trim ? "trim" : "material")}") + ".tres") as BaseMaterial3D;
        return null;
    }

    /// <summary>Material, mit dem Flaechen dieses Modells gestrichen werden: Putz bekommt keine Holzmaserung (<c>build.paint.raw.*.paint</c>).</summary>
    public static string Ground(Tuning t, string model)
    {
        for (var i = 0; i < t.Count("build.paint.raw"); i++)
            if (model.Contains(t.S($"build.paint.raw.{i}.match"), StringComparison.OrdinalIgnoreCase))
                return t.Has($"build.paint.raw.{i}.paint") ? t.S($"build.paint.raw.{i}.paint") : Wood;
        return Wood;
    }

    /// <summary>Wand mit zwei Seiten; sind beide gleich, das einfache Material.</summary>
    public static Material TwoSided(BaseMaterial3D outside, BaseMaterial3D inside)
    {
        if (ReferenceEquals(outside, inside)) return outside;
        if (Sides.TryGetValue((outside, inside), out var known)) return known;
        var m = new ShaderMaterial { Shader = Res.Load<Shader>("res://assets/shaders/painted_sides.gdshader") };
        void Set(string side, BaseMaterial3D from)
        {
            m.SetShaderParameter($"albedo_{side}", from.AlbedoTexture);
            m.SetShaderParameter($"normal_{side}", from.NormalTexture);
            m.SetShaderParameter($"orm_{side}", from.RoughnessTexture);
            m.SetShaderParameter($"color_{side}", from.AlbedoColor);
            m.SetShaderParameter($"surface_{side}", new Vector3(from.Roughness, from.NormalScale, from.Metallic));
        }
        Set("a", outside);
        Set("b", inside);
        m.SetMeta(OuterMeta, outside);
        return Sides[(outside, inside)] = m;
    }

    /// <summary>Aussenseite eines Materials (fuer Eckleisten).</summary>
    public static Material Outer(Material material) => material.HasMeta(OuterMeta) ? (Material)material.GetMeta(OuterMeta) : material;

    /// <summary>
    /// Anstrich auf ein gesetztes Teil legen. <paramref name="fabric"/> = Material des Stoffs, der den dritten Farbplatz bekommt (Moebel). <paramref name="fallback"/> = Farben der Startteile des Turms (Ruine), sonst rohe Oberflaeche.
    /// </summary>
    public static void Apply(Node visual, int paint, bool wall, BaseMaterial3D? raw, BaseMaterial3D? rawTrim, (Color A, Color B)? fallback, string ground = Wood, string? fabric = null)
    {
        var db = GameData.Db;
        BaseMaterial3D? Of(PaintSlot slot) => PaintRules.Find(db, PaintRules.Get(paint, slot)) is { } c ? Painted(c.Color, slot == PaintSlot.Trim ? Wood : ground) : null;
        var plain = fallback is { } f ? Painted(f.A) : raw;
        var (face, trim, inside) = (Of(PaintSlot.Face) ?? plain, Of(PaintSlot.Trim) ?? (fallback is { } g ? Painted(g.B) : rawTrim), Of(PaintSlot.Inside) ?? plain);
        var dyed = fabric is not null && PaintRules.Find(db, PaintRules.Get(paint, PaintSlot.Inside)) is { } dye ? Painted(dye.Color, Cloth) : null;
        Walk(visual);

        void Walk(Node node)
        {
            if (node is MeshInstance3D { Mesh: { } mesh } instance)
                for (var i = 0; i < mesh.GetSurfaceCount(); i++)
                {
                    if (mesh.SurfaceGetMaterial(i) is not BaseMaterial3D own) continue;
                    if (own.ResourceName == fabric) instance.SetSurfaceOverrideMaterial(i, dyed);
                    else if (own.ResourceName.EndsWith(BuildVisual.PaintB)) instance.SetSurfaceOverrideMaterial(i, trim);
                    else if (own.ResourceName.EndsWith(BuildVisual.PaintA))
                        instance.SetSurfaceOverrideMaterial(i, wall && (face is not null || inside is not null) ? TwoSided(face ?? own, inside ?? own) : face);
                }
            foreach (var child in node.GetChildren()) Walk(child);
        }
    }

    /// <summary>Welche Anmal-Slots hat dieses Bild? (Flaeche, Rahmen)</summary>
    public static (bool Face, bool Trim) SlotsOf(Node visual)
    {
        var (a, b) = (false, false);
        Walk(visual);
        return (a, b);

        void Walk(Node node)
        {
            if (node is MeshInstance3D { Mesh: { } mesh })
                for (var i = 0; i < mesh.GetSurfaceCount(); i++)
                    if (mesh.SurfaceGetMaterial(i) is { } own)
                    {
                        a |= own.ResourceName.EndsWith(BuildVisual.PaintA);
                        b |= own.ResourceName.EndsWith(BuildVisual.PaintB);
                    }
            foreach (var child in node.GetChildren()) Walk(child);
        }
    }
}
