using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Reine Regeln fuer den Platz ums Lager (im Selbsttest geprueft).</summary>
public static class YardRules
{
    /// <summary>
    /// Welche Masten eine Lichterkette verbindet: die kuerzesten Paare zuerst, hoechstens <paramref name="maxM"/> Meter weit und
    /// <paramref name="perMast"/> Ketten je Mast. Haengt nur von den Lagen ab, also auf jedem Peer gleich.
    /// </summary>
    public static List<(int A, int B)> Links(IReadOnlyList<Vector3> masts, float maxM, int perMast)
    {
        var pairs = new List<(float Dist, int A, int B)>();
        for (var a = 0; a < masts.Count; a++)
        for (var b = a + 1; b < masts.Count; b++)
            if (masts[a].DistanceTo(masts[b]) is var d && d <= maxM && d > 0.5f) pairs.Add((Mathf.Snapped(d, 0.01f), a, b));
        var used = new int[masts.Count];
        var list = new List<(int, int)>();
        foreach (var (_, a, b) in pairs.OrderBy(p => p.Dist).ThenBy(p => p.A).ThenBy(p => p.B))
        {
            if (used[a] >= perMast || used[b] >= perMast) continue;
            used[a]++;
            used[b]++;
            list.Add((a, b));
        }
        return list;
    }

    /// <summary>Durchhang einer Kette: Punkt beim Anteil <paramref name="share"/> zwischen zwei Aufhaengungen (Parabel).</summary>
    public static Vector3 Sag(Vector3 a, Vector3 b, float share, float sagShare) =>
        a.Lerp(b, share) + Vector3.Down * (a.DistanceTo(b) * sagShare * 4f * share * (1f - share));
}

/// <summary>Platz ums Lager: Hochbeet ernten, Lichterketten zwischen Masten, Sitzstangen fuer Voegel, Gras unter Wegen und Boeden.</summary>
public partial class BuildService
{
    // ------------------------------------------------------------------ Hochbeet (Host)

    /// <summary>Tage bis zur naechsten Ernte an diesem Ort: steht eine Regentonne in der Naehe, geht es schneller (<c>build.garden.barrel_*</c>).</summary>
    public int GrowDays(Vector3 bed)
    {
        var t = GameData.Tuning;
        var reach = t.F("build.garden.barrel_reach_m");
        var watered = _pieces.Values.Any(p => GameData.Db.FurnitureById.TryGetValue(p.Id, out var def) && def.Function == FurnitureRules.FunctionRain && p.Pos.DistanceTo(bed) <= reach);
        return FurnitureRules.GrowDays(t.I("build.garden.grow_days"), watered ? t.I("build.garden.barrel_days") : 0);
    }

    private void Harvest(long peer, Placed piece)
    {
        var t = GameData.Tuning;
        var today = TimeService.Instance.Day;
        var days = GrowDays(piece.Pos);
        if (FurnitureRules.Growth(piece.Flag, today, days) < 1f)
        {
            _inventory.Tell(peer, "HUD_GARDEN_WAIT");
            return;
        }
        var got = _inventory.Give(peer, t.S("build.garden.crop"), t.I("build.garden.yield"));
        if (got <= 0)
        {
            _inventory.Tell(peer, "HUD_INV_FULL");
            return;
        }
        GD.Print($"[Garten] Peer {peer} erntet {t.S("build.garden.crop")} x{got} (Teil {piece.Uid}), naechste Ernte ab Tag {today + days}");
        PublishFlag(piece.Uid, today);
        _inventory.Tell(peer, "HUD_GARDEN_PICKED");
    }

    // ------------------------------------------------------------------ Huehnerstall (Host)

    private void CollectEggs(long peer, Placed piece)
    {
        var t = GameData.Tuning;
        var (today, perDay) = (TimeService.Instance.Day, t.I("build.coop.per_day"));
        var eggs = FurnitureRules.Eggs(piece.Flag, today, perDay, t.I("build.coop.max"));
        if (eggs <= 0)
        {
            _inventory.Tell(peer, "HUD_COOP_EMPTY");
            return;
        }
        var got = _inventory.Give(peer, t.S("build.coop.food"), eggs);
        if (got <= 0)
        {
            _inventory.Tell(peer, "HUD_INV_FULL");
            return;
        }
        GD.Print($"[Stall] Peer {peer} nimmt {t.S("build.coop.food")} x{got} von {eggs} (Teil {piece.Uid})");
        PublishFlag(piece.Uid, FurnitureRules.EggDay(eggs - got, today, perDay));
        _inventory.Tell(peer, "HUD_COOP_TAKEN");
    }

    /// <summary>Verschiebung eines Mitspielers, der hier auf einer Schaukel sitzt (sein gemeldeter Ort ist der ruhende Platz).</summary>
    public Vector3 SeatSwayAt(Vector3 at)
    {
        foreach (var node in _nodes.Values)
            if (node.Function == FurnitureUse.Sit && node.Data.Pos.DistanceTo(at) < node.Reach && node.SeatSway is var sway && sway != Vector3.Zero) return sway;
        return Vector3.Zero;
    }

    // ------------------------------------------------------------------ Punkte der Moebel

    /// <summary>Besondere Punkte (<c>point_m</c>) aller gesetzten Moebel mit dieser Funktion, in der Welt; <c>Out</c> = vorne.</summary>
    public IEnumerable<(int Uid, Vector3 At, Vector3 Out)> PointsOf(string function)
    {
        foreach (var p in _pieces.Values.OrderBy(p => p.Uid))
        {
            if (!GameData.Db.FurnitureById.TryGetValue(p.Id, out var def) || def.Function != function || def.PointM is not { } m) continue;
            var turn = new Basis(Vector3.Up, Mathf.DegToRad(p.YawDeg));
            yield return (p.Uid, p.Pos + turn * new Vector3(m[0], m[1], m[2]), turn.Z);
        }
    }

    // ------------------------------------------------------------------ Lichterketten

    private Node3D? _chains;
    private StandardMaterial3D? _chainGlow;
    private readonly List<OmniLight3D> _chainLights = new();
    private List<Vector3> _chainMasts = new();
    private float _chainWait;

    /// <summary>Gespannte Lichterketten (Anzahl, fuer Tests und Log).</summary>
    public int ChainCount { get; private set; }

    /// <summary>Ketten neu spannen, wenn sich ein Mast geaendert hat, und nach der Uhrzeit leuchten lassen.</summary>
    private void UpdateChains(float dt)
    {
        if ((_chainWait -= dt) > 0f) return;
        var t = GameData.Tuning;
        _chainWait = t.F("build.function.light.update_s");
        var masts = PointsOf(FurnitureRules.FunctionStringLights).Select(p => p.At).ToList();
        if (!masts.SequenceEqual(_chainMasts))
        {
            _chainMasts = masts;
            Span(t, masts);
        }
        if (ChainCount == 0 || _chainGlow is null) return;
        var factor = DayLight.LampNow();
        _chainGlow.EmissionEnergyMultiplier = factor * t.F("build.function.light.bulb_glow");
        foreach (var light in _chainLights)
        {
            light.Visible = factor > 0f;
            light.LightEnergy = factor * t.F("build.string_lights.energy");
        }
    }

    private void Span(Tuning t, List<Vector3> masts)
    {
        const string p = "build.string_lights";
        var links = YardRules.Links(masts, t.F($"{p}.max_m"), t.I($"{p}.per_mast"));
        if (links.Count != ChainCount) GD.Print($"[Bau] Lichterketten: {links.Count} zwischen {masts.Count} Masten");
        ChainCount = links.Count;
        _chains?.QueueFree();
        _chains = null;
        _chainLights.Clear();
        if (links.Count == 0 || DisplayServer.GetName() == "headless") return;
        AddChild(_chains = new Node3D { Name = "StringLights" });
        _chainGlow = BuiltPiece.GlowMaterial();
        var cable = new StandardMaterial3D { AlbedoColor = BuildShapes.Rgb(t.FArr($"{p}.cable_color")), Roughness = 1f };
        var (sag, gap) = (t.F($"{p}.sag_share"), t.F($"{p}.bulb_gap_m"));
        // Birne SM_Prop_StringBulb (Ursprung oben am Kabel), sonst eine Kugel. PAL_LampWarm (oder die einzige Flaeche) leuchtet.
        var (bulb, bulbLocal) = Scatter.LoadMesh("SM_Prop_StringBulb");
        if (bulb is not null)
        {
            bulb = (Mesh)bulb.Duplicate();
            for (var i = 0; i < bulb.GetSurfaceCount(); i++)
                if (bulb.GetSurfaceCount() == 1 || (bulb.SurfaceGetMaterial(i)?.ResourceName ?? "") == "PAL_LampWarm") bulb.SurfaceSetMaterial(i, _chainGlow);
        }
        else (bulb, bulbLocal) = (new SphereMesh { Radius = 0.045f, Height = 0.09f, RadialSegments = 8, Rings = 4, Material = _chainGlow }, new Transform3D(Basis.Identity, Vector3.Down * 0.06f));
        var bulbs = new List<Vector3>();
        var tool = new SurfaceTool();
        tool.Begin(Mesh.PrimitiveType.Triangles);
        foreach (var (a, b) in links)
        {
            var (from, to) = (masts[a], masts[b]);
            var count = Mathf.Max(2, Mathf.RoundToInt(from.DistanceTo(to) / gap));
            for (var i = 0; i < count; i++)
            {
                Cable(tool, YardRules.Sag(from, to, i / (float)count, sag), YardRules.Sag(from, to, (i + 1) / (float)count, sag));
                if (i > 0) bulbs.Add(YardRules.Sag(from, to, i / (float)count, sag));
            }
            var light = new OmniLight3D
            {
                Position = YardRules.Sag(from, to, 0.5f, sag), LightColor = BuildShapes.Rgb(t.FArr("build.function.light.color")), OmniRange = t.F($"{p}.range_m"),
                OmniAttenuation = t.F("build.function.light.attenuation"), ShadowEnabled = false, Visible = false,
            };
            RenderLayers.SkipBulkShadows(light);
            _chains.AddChild(light);
            _chainLights.Add(light);
        }
        _chains.AddChild(new MeshInstance3D { Name = "Cable", Mesh = tool.Commit(), MaterialOverride = cable, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
        var many = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = bulb, InstanceCount = bulbs.Count };
        for (var i = 0; i < bulbs.Count; i++) many.SetInstanceTransform(i, new Transform3D(Basis.Identity, bulbs[i]) * bulbLocal);
        _chains.AddChild(new MultiMeshInstance3D { Name = "Bulbs", Multimesh = many, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off });
    }

    /// <summary>Kabelstueck als duenner, dreikantiger Stab.</summary>
    private static void Cable(SurfaceTool tool, Vector3 a, Vector3 b)
    {
        const float r = 0.009f;
        var side = (b - a).Cross(Vector3.Up).Normalized();
        var up = side.Cross(b - a).Normalized();
        var ring = Enumerable.Range(0, 3).Select(i => side * (Mathf.Cos(i * Mathf.Tau / 3f) * r) + up * (Mathf.Sin(i * Mathf.Tau / 3f) * r)).ToArray();
        for (var i = 0; i < 3; i++)
        {
            var (p, q) = (ring[i], ring[(i + 1) % 3]);
            tool.SetNormal((p + q).Normalized());
            foreach (var v in new[] { a + p, b + p, b + q, a + p, b + q, a + q, a + p, b + q, b + p, a + p, a + q, b + q }) tool.AddVertex(v);
        }
    }

    // ------------------------------------------------------------------ Gras unter Wegen und Boeden

    private readonly Dictionary<(int X, int Z), int> _covered = new();

    /// <summary>Eine Zelle wurde bedeckt oder frei (Welt-Mitte): <see cref="GrassField"/> baut dort neu.</summary>
    public event Action<Vector3>? CoverChanged;

    /// <summary>Liegt hier ein Weg oder ein Boden so tief, dass das Gras hindurch wuechse?</summary>
    public bool CoversGround(float x, float z) => _covered.Count > 0 && _covered.ContainsKey(Grid.CellOf(new Vector3(x, 0, z)));

    /// <summary>Wie <see cref="CoversGround(float, float)"/>, aber fuer etwas mit Umfang: auch ein Rand unter dem Boden zaehlt.</summary>
    public bool CoversGround(float x, float z, float radius)
    {
        if (CoversGround(x, z)) return true;
        if (_covered.Count == 0) return false;
        for (var i = 0; i < 8; i++)
        {
            var (sin, cos) = Mathf.SinCos(i * Mathf.Tau / 8f);
            if (CoversGround(x + sin * radius, z + cos * radius)) return true;
        }
        return false;
    }

    private void Cover(Placed piece, int step)
    {
        if (GameData.Db.FurnitureById.TryGetValue(piece.Id, out var furniture))
        {
            if (furniture.BareM is { } bare) CoverBare(piece, bare, step);
            return;
        }
        if (!GameData.Db.PartById.TryGetValue(piece.Id, out var part) || !(part.Slot == BuildCatalog.SlotPath || BuildCatalog.FloorLike(part.Slot))) return;
        if (piece.Pos.Y - GroundY(piece.Pos.X, piece.Pos.Z) > GameData.Tuning.F("build.ground.clear_m")) return;
        CoverCell(Grid.CellOf(piece.Pos), piece.Pos, step);
    }

    /// <summary>Festgetretene Erde um ein Moebel im Freien: alle Zellen, deren Mitte im Kern des Flecks liegt (<c>build.bare.core</c>).</summary>
    private void CoverBare(Placed piece, float[] bare, int step)
    {
        if (Mathf.Abs(piece.Pos.Y - GroundY(piece.Pos.X, piece.Pos.Z)) > GameData.Tuning.F("build.bare.max_above_m")) return; // steht auf einem Boden
        var turn = new Basis(Vector3.Up, Mathf.DegToRad(piece.YawDeg));
        var center = piece.Pos + turn * new Vector3(bare[0], 0f, bare[1]);
        var core = GameData.Tuning.F("build.bare.core") * 0.5f;
        var reach = Mathf.CeilToInt(Mathf.Max(bare[2], bare[3]) / 2f) + 1;
        for (var dx = -reach; dx <= reach; dx++)
            for (var dz = -reach; dz <= reach; dz++)
            {
                var cell = Grid.CellOf(center + new Vector3(dx, 0f, dz));
                var at = Grid.World(2 * cell.X, 2 * cell.Z, 0) with { Y = piece.Pos.Y };
                var local = turn.Inverse() * (at - center);
                if (new Vector2(local.X / (bare[2] * core), local.Z / (bare[3] * core)).Length() <= 1f) CoverCell(cell, at, step);
            }
    }

    private void CoverCell((int X, int Z) cell, Vector3 at, int step)
    {
        var before = _covered.GetValueOrDefault(cell);
        var now = before + step;
        if (now > 0) _covered[cell] = now;
        else _covered.Remove(cell);
        if (before > 0 != now > 0) CoverChanged?.Invoke(at);
    }
}
