using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Bewuchs am Westufer des Sees (<c>far_land.shore</c>): Schilfguertel im flachen Wasser, Seerosen davor, Steine und Buesche am Rand.
/// Nur Bild, das Ufer liegt ausserhalb der begehbaren Karte. Hoehenlage jeder Sorte = <c>above_m</c> ueber dem Seespiegel.
/// </summary>
public partial class FarLand
{
    private void PlantShore(Tuning t)
    {
        if (TerrainSampler.Find(GetParent()) is not { } terrain) return;
        const string p = "far_land.shore";
        var (area, chunk) = (t.FArr($"{p}.area"), t.F($"{p}.chunk_m"));
        var level = t.F("far_land.lake.level_y");
        var placed = 0;
        for (var k = 0; k < t.Count($"{p}.props"); k++)
        {
            var q = $"{p}.props.{k}";
            var model = t.S($"{q}.model");
            var cell = t.F(t.Has($"{q}.cell_m") ? $"{q}.cell_m" : $"{p}.cell_m");
            var (mesh, local) = Scatter.LoadMesh(model);
            if (mesh is null) continue;
            var rng = new RandomNumberGenerator { Seed = (ulong)(t.I("scatter.seed") + 7001 * (k + 1)) };
            var (above, size, patch, share, sink) = (t.FArr($"{q}.above_m"), t.FArr($"{q}.scale"), t.FArr($"{q}.patch"), t.F($"{q}.share"), t.F($"{q}.sink_m"));
            var cells = new Dictionary<(int, int), List<Transform3D>>();
            for (var x = area[0]; x < area[1]; x += cell)
                for (var z = area[2]; z < area[3]; z += cell)
                {
                    var (px, pz) = (x + rng.Randf() * cell, z + rng.Randf() * cell);
                    var (roll, yaw, scale) = (rng.Randf(), rng.Randf() * Mathf.Tau, rng.RandfRange(size[0], size[1]));
                    // Bestaende statt Teppich: Rauschen mit der Fleckengroesse patch[0], ab dem Wert patch[1]
                    if (roll > share || Noise(px / patch[0] + 17f * k, pz / patch[0] + 5f) < patch[1]) continue;
                    var up = terrain.HeightAt(px, pz) - level;
                    if (up < above[0] || up > above[1]) continue;
                    var at = new Vector3(px, t.Has($"{q}.floats") ? level + t.F($"{q}.floats") : level + up - sink * scale, pz);
                    var key = (Mathf.FloorToInt(px / chunk), Mathf.FloorToInt(pz / chunk));
                    if (!cells.TryGetValue(key, out var list)) cells[key] = list = new List<Transform3D>();
                    list.Add(new Transform3D(new Basis(Vector3.Up, yaw).Scaled(Vector3.One * scale), at) * local);
                    placed++;
                }
            var shared = Wind.For(model, mesh);
            foreach (var ((cx, cz), list) in cells)
            {
                var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, Mesh = shared, InstanceCount = list.Count };
                for (var i = 0; i < list.Count; i++) mm.SetInstanceTransform(i, list[i]);
                var node = new MultiMeshInstance3D
                {
                    Name = $"Shore_{k}_{cx}_{cz}", Multimesh = mm, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                    VisibilityRangeEnd = t.F($"{q}.visibility_m"), VisibilityRangeEndMargin = t.F("scatter.visibility_margin_m"),
                };
                RenderLayers.MarkBulk(node);
                AddChild(node);
            }
        }
        GD.Print($"[Welt] Seeufer: {placed} Pflanzen und Steine");
    }
}
