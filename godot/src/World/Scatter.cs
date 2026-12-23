using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Streut Kleinbewuchs und Fern-Tannen als MultiMesh ueber das Gelaende: Farne, Blumen, Stuempfe, liegende Staemme
/// im Kern, billige Tannen auf dem Fern-Gelaende. Reine Darstellung, keine Kollision, auf jedem Rechner gleich
/// (fester Startwert). Schichten stehen in <c>tuning.json</c> unter <c>scatter.layers</c>; der Bodentyp kommt aus
/// der Splat-Karte (R Gras, G Weg, B Nadelstreu, A Fels). Fehlt ein Modell, wird die Schicht ausgelassen.
/// </summary>
public partial class Scatter : Node3D
{
    public int Placed { get; private set; }
    public int Chunks { get; private set; }

    public override void _Ready() => CallDeferred(nameof(Build));

    /// <summary>Passt der Boden (Splat-Farbe) zur verlangten Art?</summary>
    /// <summary>Liegt der Punkt in einem freigehaltenen Kreis (x, z, Radius)?</summary>
    /// <summary>Tiefste Gelaendehoehe unter einer runden Grundflaeche (Mitte und acht Punkte am Rand).</summary>
    public static float LowestUnder(TerrainSampler terrain, float x, float z, float radius)
    {
        var y = terrain.HeightAt(x, z);
        if (radius <= 0f) return y;
        for (var i = 0; i < 8; i++)
        {
            var a = i * Mathf.Tau / 8f;
            y = Mathf.Min(y, terrain.HeightAt(x + Mathf.Cos(a) * radius, z + Mathf.Sin(a) * radius));
        }
        return y;
    }

    public static bool InClearing(float[][] clearings, float x, float z) =>
        clearings.Any(c => (x - c[0]) * (x - c[0]) + (z - c[1]) * (z - c[1]) < c[2] * c[2]);

    public static bool GroundFits(string ground, Color splat, float roadMax, float rockMax) =>
        splat.G <= roadMax && splat.A <= rockMax && ground switch
        {
            "meadow" => splat.R > 0.55f,
            "forest" => splat.B > 0.55f,
            "edge" => splat.R > 0.06f && splat.B > 0.06f,
            _ => true,
        };

    private void Build()
    {
        if (!IsInsideTree()) return;   // Szene wurde vor dem verzoegerten Aufbau schon wieder entladen
        var t = GameData.Tuning;
        var world = GetParent();
        var terrain = TerrainSampler.Find(world);
        if (terrain is null) { GD.PushWarning("[Welt] Streuung: kein Gelaende gefunden"); return; }
        var forest = world.GetParent()?.GetNodeOrNull<ForestCollision>("ForestCollision");
        var nodes = world.GetParent()?.GetNodeOrNull<ResourceNodes>("ResourceNodes");
        var splat = Res.Load<Texture2D>(t.S("scatter.splat")).GetImage();
        if (splat.IsCompressed()) splat.Decompress();
        var half = t.F("scatter.core_half_m");
        var roadMax = t.F("scatter.road_max");
        var rockMax = t.F("scatter.rock_max");
        var towerClear = t.F("scatter.tower_clear_m");
        var sink = t.F("scatter.sink_m");
        var farInset = t.F("scatter.far_inset_m");
        var rockShare = t.F("scatter.rock_clear_share");
        // Freigehaltene Kreise (Lagerplatz, Feldbett, Funkgeraet): x, z, Radius.
        var clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).Concat(CurioRules.Clearings(GameData.Db, t)).ToArray();

        for (var li = 0; li < t.Count("scatter.layers"); li++)
        {
            var p = $"scatter.layers.{li}";
            var meshes = Enumerable.Range(0, t.Count($"{p}.models")).Select(i => LoadMesh(t.S($"{p}.models.{i}"))).ToList();
            if (meshes.Any(m => m.Mesh is null)) { GD.Print($"[Welt] Streuung: Schicht {t.S($"{p}.id")} ausgelassen (Modell fehlt)"); continue; }
            var ground = t.S($"{p}.ground");
            var count = t.I($"{p}.count");
            var (inner, outer) = (t.F($"{p}.inner_m"), t.F($"{p}.outer_m"));
            var (smin, smax) = (t.F($"{p}.min_scale"), t.F($"{p}.max_scale"));
            var trunkClear = t.F($"{p}.trunk_clear_m");
            // Optional "foot_m": Radius der Grundflaeche bei Skala 1. Das Stueck sitzt dann auf der tiefsten Stelle darunter,
            // sonst haengt am Hang die Talseite in der Luft (Stumpf, Stamm, Moosstein, Baumfuesse).
            var foot = t.Has($"{p}.foot_m") ? t.F($"{p}.foot_m") : 0f;
            // Optional fest: "collide": [Radius, Hoehe] in Metern bei Skala 1 (Stamm-Zylinder ueber ForestCollision).
            var collide = t.Has($"{p}.collide") ? t.FArr($"{p}.collide") : null;
            var nodeClear = collide is null ? 0f : t.F("scatter.node_clear_m");
            var chunk = t.F($"{p}.chunk_m");
            var far = ground == "far";
            var woods = far ? new FarLand.Forest(t, terrain) : null;
            var tones = new Dictionary<(int Model, int X, int Z), List<Color>>();
            // Laubbestaende im Fernwald: eigenes Modell, haengt hinten an der Liste
            var leafModel = t.Has($"{p}.leaf_model") ? t.S($"{p}.leaf_model") : "";
            if (leafModel != "" && LoadMesh(leafModel) is { Mesh: not null } leaf) meshes.Add(leaf);
            else leafModel = "";
            string ModelName(int i) => leafModel != "" && i == meshes.Count - 1 ? leafModel : t.S($"{p}.models.{i}");
            var bias = t.F($"{p}.inward_bias");
            var rng = new RandomNumberGenerator { Seed = (ulong)(t.I("scatter.seed") + li * 7919) };
            var cells = new Dictionary<(int Model, int X, int Z), List<(Transform3D At, Vector3 Foot)>>();
            // Optional in Flecken: Rauschen mit dieser Fleckengroesse, darueber waechst etwas. Simplex-Werte haeufen sich um 0, darum die Haelfte.
            var patches = t.Has($"{p}.patch_m") ? new FastNoiseLite { Seed = t.I("scatter.seed") + li, NoiseType = FastNoiseLite.NoiseTypeEnum.Simplex, Frequency = 1f / t.F($"{p}.patch_m"), FractalOctaves = 2 } : null;
            var patchCut = patches is null ? 0f : (0.5f - t.F($"{p}.patch_share"));

            var placed = 0;
            for (var attempt = 0; attempt < count * t.I("scatter.attempts_per_item") && placed < count; attempt++)
            {
                var a = rng.Randf() * Mathf.Tau;
                // bias 0.5 = gleichmaessig ueber die Flaeche, groesser = dichter am inneren Rand
                var r = inner + (outer - inner) * Mathf.Pow(rng.Randf(), bias);
                var (x, z) = (Mathf.Sin(a) * r, -Mathf.Cos(a) * r);
                var yaw = rng.Randf() * Mathf.Tau;
                var scale = Mathf.Lerp(smin, smax, rng.Randf());
                var model = rng.RandiRange(0, meshes.Count - (leafModel != "" ? 2 : 1));
                var inCore = Mathf.Abs(x) < half && Mathf.Abs(z) < half;
                var inFarZone = Mathf.Max(Mathf.Abs(x), Mathf.Abs(z)) > half - farInset;
                if (far ? !inFarZone : !inCore) continue;
                if (woods is not null)
                {
                    if (!woods.Grows(x, z, rng.Randf())) continue;
                    if (leafModel != "" && woods.Leafy(x, z, rng.Randf())) model = meshes.Count - 1;
                }
                if (!far)
                {
                    if (x * x + z * z < towerClear * towerClear) continue;
                    if (InClearing(clearings, x, z) || Pond.InClear(t, x, z) || Brook.InBed(x, z, foot * scale)) continue;
                    var px = Mathf.Clamp(Mathf.RoundToInt((x + half) / (2f * half) * (splat.GetWidth() - 1)), 0, splat.GetWidth() - 1);
                    var pz = Mathf.Clamp(Mathf.RoundToInt((z + half) / (2f * half) * (splat.GetHeight() - 1)), 0, splat.GetHeight() - 1);
                    if (!GroundFits(ground, splat.GetPixel(px, pz), roadMax, rockMax)) continue;
                    if (patches is not null && patches.GetNoise2D(x, z) < patchCut) continue;
                }
                var pos = new Vector3(x, LowestUnder(terrain, x, z, foot * scale) - sink * scale, z);
                if (!far && forest?.RockNear(pos, rockShare, foot * scale) == true) continue;
                if (trunkClear > 0f && forest is not null && forest.TrunkNear(pos, trunkClear, scattered: true)) continue;
                if (nodeClear > 0f && nodes is not null && nodes.NodeNear(pos, nodeClear)) continue;
                if (CmdArgs.Get("list-scatter") == t.S($"{p}.id"))
                    GD.Print($"[Welt] Streuung {t.S($"{p}.id")} bei {pos.X:0.0},{pos.Y:0.0},{pos.Z:0.0} Skala {scale:0.00}");

                var basis = new Basis(Vector3.Up, yaw).Scaled(Vector3.One * scale);
                var key = (model, Mathf.FloorToInt(x / chunk), Mathf.FloorToInt(z / chunk));
                if (!cells.TryGetValue(key, out var list)) cells[key] = list = new List<(Transform3D At, Vector3 Foot)>();
                var at = new Transform3D(basis, pos) * meshes[model].Local;
                if (collide is not null) forest?.AddTrunk(pos, collide[0] * scale, collide[1] * scale, t.S($"{p}.id"), ModelName(model), at);
                list.Add((at, pos));
                if (woods is not null)
                {
                    if (!tones.TryGetValue(key, out var shades)) tones[key] = shades = new List<Color>();
                    shades.Add(woods.TintAt(x, z, rng.Randf()));
                }
                placed++;
            }

            var tint = t.Has($"{p}.tint") ? t.FArr($"{p}.tint") : null;
            var visible = t.F($"{p}.visibility_m");
            var shadows = t.B($"{p}.cast_shadow");
            foreach (var (key, list) in cells)
            {
                // Optionaler Farbfaktor je Schicht ("tint": [r, g, b]), z. B. gruenere Grasbueschel auf der Wiese.
                var tinted = (tint is not null || woods is not null) && DisplayServer.GetName() != "headless";
                var mm = new MultiMesh
                {
                    TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = tinted,
                    Mesh = tinted ? VegetationTint.WithInstanceColor(Wind.For(ModelName(key.Model), meshes[key.Model].Mesh)) : Wind.For(ModelName(key.Model), meshes[key.Model].Mesh), InstanceCount = list.Count,
                };
                for (var i = 0; i < list.Count; i++)
                {
                    mm.SetInstanceTransform(i, list[i].At);
                    if (tinted) mm.SetInstanceColor(i, woods is not null ? tones[key][i] : new Color(tint![0], tint[1], tint[2]));
                    if (far) continue;
                    if (collide is null) Remember(mm, i, list[i].At, Transform3D.Identity);
                    else TreeFelling.Current?.Show(list[i].Foot, mm, i, list[i].At);
                }
                var node = new MultiMeshInstance3D
                {
                    Name = $"{t.S($"{p}.id")}_{key.Model}_{key.X}_{key.Z}", Multimesh = mm,
                    CastShadow = shadows ? GeometryInstance3D.ShadowCastingSetting.On : GeometryInstance3D.ShadowCastingSetting.Off,
                };
                if (visible > 0f) { node.VisibilityRangeEnd = visible; node.VisibilityRangeEndMargin = t.F("scatter.visibility_margin_m"); }
                RenderLayers.MarkBulk(node);
                AddChild(node);
                Chunks++;
            }
            Placed += placed;
            GD.Print($"[Welt] Streuung {t.S($"{p}.id")}: {placed}/{count} in {cells.Count} Feldern");
        }
    }

    /// <summary>Erstes Mesh einer Modell-Szene samt seiner Lage relativ zur Szenenwurzel.</summary>
    public static (Mesh? Mesh, Transform3D Local) LoadMesh(string model)
    {
        var path = $"res://assets/models/{model}.glb";
        if (!ResourceLoader.Exists(path)) return (null, Transform3D.Identity);
        var root = Res.Load<PackedScene>(path).Instantiate();
        var mi = root.FindChildren("*", nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().FirstOrDefault();
        var local = Transform3D.Identity;
        for (Node? n = mi; n is Node3D n3 && n != root; n = n.GetParent()) local = n3.Transform * local;
        if (root is Node3D r3) local = r3.Transform * local;
        var mesh = mi?.Mesh;
        root.Free();
        return (mesh, local);
    }
}
