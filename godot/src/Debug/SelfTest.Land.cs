using System;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Debug;

/// <summary>Land um die Kernkarte: See, Naht zum Fern-Gelaende, Uferwiese und Regeln des Fernwalds (far_land).</summary>
public partial class SelfTest
{
    private void TestLand()
    {
        var t = GameData.Tuning;
        float[] Read(string file) { var raw = FileAccess.GetFileAsBytes($"res://assets/map/{file}"); var h = new float[raw.Length / 4]; Buffer.BlockCopy(raw, 0, h, 0, h.Length * 4); return h; }
        var (land, core) = (Read("heights_land.bin"), Read("heights_core.bin"));
        var (n, cn) = (Mathf.RoundToInt(Mathf.Sqrt(land.Length)), Mathf.RoundToInt(Mathf.Sqrt(core.Length)));
        var half = t.F("scatter.core_half_m");
        var mesh = ResourceLoader.Load<ArrayMesh>("res://assets/map/terrain_far.res").SurfaceGetArrays(0)[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        Check(mesh.Length == land.Length && Enumerable.Range(0, land.Length).All(i => Mathf.Abs(mesh[i].Y - land[i]) < 0.01f), "terrain_far.res passt zu heights_land.bin (sonst bake_world.gd -- --only-far)");
        var (from, cell) = (mesh[0].X, mesh[1].X - mesh[0].X);
        float Far(float x, float z) => land[Mathf.RoundToInt((z - from) / cell) * n + Mathf.RoundToInt((x - from) / cell)];
        float Core(float x, float z) => core[Mathf.RoundToInt((Mathf.Clamp(z, -half, half) + half) / (2f * half) * (cn - 1)) * cn + Mathf.RoundToInt((Mathf.Clamp(x, -half, half) + half) / (2f * half) * (cn - 1))];

        // Naht: der erste Ring ausserhalb liegt auf Hoehe des Kernrands, innerhalb liegt das Fernraster darunter
        var (step, above) = (0f, 0);
        foreach (var v in mesh)
        {
            var r = Mathf.Max(Mathf.Abs(v.X), Mathf.Abs(v.Z));
            if (r < half && v.Y > Core(v.X, v.Z)) above++;
            if (r > half && r < half + cell) step = Mathf.Max(step, Mathf.Abs(v.Y - Core(v.X, v.Z)));
        }
        Check(above == 0, $"Fern-Gelaende sticht nirgends durch den Kern ({above} Stellen)");
        Check(step < 3f, $"Keine Stufe am Rand des Kerns (hoechstens {step:0.0} m)");

        var c = t.FArr("far_land.lake.center_xz");
        var size = t.FArr("far_land.lake.half_m");
        var level = t.F("far_land.lake.level_y");
        Check(Far(c[0] - size[0] * 0.5f, c[1]) < level && Far(c[0], c[1] - size[1] * 0.5f) < level, "Der See hat Wasser");
        Check(Far(c[0] + size[0] * 1.5f, c[1]) > level && Far(half + cell, c[1]) > level, "Der See hat Ufer, auch gegen den Kern");
        Check(c[0] - size[0] - t.FArr("far_land.lake.margin_m")[0] > half, "Die Wasserflaeche reicht nicht in den Kern");
        Check(ResourceLoader.Exists(t.S("far_land.lake.shader")) && t.I("fire.spawn_tries") > 1, "Wasser-Shader vorhanden, Braende suchen Land");

        // Haeuschen am Ufer der Insel: Boden knapp unter bis knapp ueber dem Wasser, Modell und Fenstermaterial vorhanden
        var hut = t.FArr("far_land.hut.at_xz");
        Check(Mathf.Abs(Far(hut[0], hut[1]) - level) < 3f, $"Haeuschen steht am Ufer (Boden {Far(hut[0], hut[1]) - level:0.0} m ueber dem See)");
        Check(ModelLib.Exists(t.S("far_land.hut.model")), "Modell des Haeuschens vorhanden");
        // Bewuchs am Seeufer: Modelle da, Bereich ausserhalb des Kerns und am Wasser
        var shore = t.FArr("far_land.shore.area");
        Check(shore[0] >= half && shore[1] > c[0] - size[0] && t.F("far_land.shore.cell_m") > 0f && t.F("far_land.shore.chunk_m") > 0f, "Seeufer liegt am Rand des Kerns und reicht ins Wasser");
        for (var i = 0; i < t.Count("far_land.shore.props"); i++)
        {
            var q = $"far_land.shore.props.{i}";
            Check(ModelLib.Exists(t.S($"{q}.model")) && t.FArr($"{q}.above_m") is { Length: 2 } a && a[0] < a[1] && t.FArr($"{q}.scale").Length == 2 && t.FArr($"{q}.patch").Length == 2
                  && t.F($"{q}.share") is > 0f and <= 1f && t.F($"{q}.sink_m") >= 0f && t.F($"{q}.visibility_m") > 0f, $"Uferpflanze {i} vollstaendig");
        }
        // Steg und Boot liegen am Weiher
        var pond = t.FArr("pond.center_xz");
        var wet = Enumerable.Range(0, t.Count("camp.gear")).Where(i => t.Has($"camp.gear.{i}.water")).ToArray();
        Check(wet.Length >= 2 && wet.All(i => new Vector2(t.FArr($"camp.gear.{i}.position_xz")[0] - pond[0], t.FArr($"camp.gear.{i}.position_xz")[1] - pond[1]).Length() < t.FArr("pond.size_m")[0] * 0.5f), "Steg und Boot liegen am Weiher");
        Check(wet.Where(i => t.Has($"camp.gear.{i}.bob")).All(i => t.FArr($"camp.gear.{i}.bob") is { Length: 3 } b && b[2] > 0f), "Schaukeln: Hub, Neigung, Dauer");

        // Bach: faellt immer, liegt im Kern in seinem Bett, muendet auf Hoehe des Sees, kein Baum im Wasser
        var line = Brook.Line;
        Check(line.Length > 100 && Brook.Half.Length == line.Length, $"Bach gebacken ({line.Length} Punkte, sonst shape_brook.py und bake_world.gd -- --brook)");
        Check(line.Zip(line.Skip(1)).All(p => p.Second.Y <= p.First.Y + 0.001f), "Der Bach fliesst nirgends bergauf");
        float Smooth(float x, float z)
        {
            var (u, v) = ((x + half) / (2f * half) * (cn - 1), (z + half) / (2f * half) * (cn - 1));
            var (i, j) = (Mathf.FloorToInt(u), Mathf.FloorToInt(v));
            return Mathf.Lerp(Mathf.Lerp(core[j * cn + i], core[j * cn + i + 1], u - i), Mathf.Lerp(core[(j + 1) * cn + i], core[(j + 1) * cn + i + 1], u - i), v - j);
        }
        Check(line.Where(p => p.X < half - 2f).All(p => Smooth(p.X, p.Z) < p.Y - 0.05f), "Das Bachbett liegt ueberall unter dem Wasserspiegel");
        Check(Mathf.Abs(line[^1].Y - level) < 0.1f && line[^1].X > half, "Der Bach muendet auf Hoehe des Sees");
        Check(Brook.InBed(line[50].X, line[50].Z, 0f) && !Brook.InBed(0f, 0f, 5f), "Lage im Bach wird erkannt");
        foreach (var i in Enumerable.Range(0, t.Count("brook.props"))) Check(ModelLib.Exists(t.S($"brook.props.{i}.model")) && t.F($"brook.props.{i}.every_m") > 0f, $"Uferbewuchs {i} vorhanden");

        // Uferwiese: fast keine Tannen, sonst sieht man vom Turm aus kein Wasser
        var m = t.FArr("far_land.core_meadow");
        var trees = 0;
        foreach (var name in new[] { "FirA", "FirB", "FirC" })
        {
            var mm = ResourceLoader.Load<MultiMesh>($"res://assets/map/forest_{name}.res");
            var (buffer, width) = (mm.Buffer, mm.Buffer.Length / mm.InstanceCount);
            for (var i = 0; i < mm.InstanceCount; i++)
                if (Mathf.Abs(buffer[i * width + 3] - m[0]) < m[2] * 0.5f && Mathf.Abs(buffer[i * width + 11] - m[1]) < m[3] * 0.5f) trees++;
        }
        Check(trees < 60 && t.F("far_land.core_meadow_trees") < 0.1f, $"Uferwiese ist frei ({trees} Tannen, sonst bake_world.gd -- --core-meadow)");

        // Rauschen: stetig, 0..1, wie im Shader an ganzen Stellen gleich dem Zufall der Zelle
        var values = Enumerable.Range(0, 400).Select(i => FarLand.Noise(i * 0.37f - 60f, i * 0.21f)).ToArray();
        Check(values.All(v => v is >= 0f and <= 1f) && values.Max() - values.Min() > 0.7f, "Rauschen des Fernwalds liegt in 0..1 und streut");
        Check(Mathf.Abs(FarLand.Noise(12.999f, 5.5f) - FarLand.Noise(13.001f, 5.5f)) < 0.01f, "Rauschen des Fernwalds ist stetig");
        foreach (var kind in new[] { "glade", "leaf" })
            Check(t.F($"far_land.forest.{kind}_m") > 10f && t.F($"far_land.forest.{kind}_from") < t.F($"far_land.forest.{kind}_to"), $"Fernwald: {kind} plausibel");
        Check(t.F("far_land.forest.glade_trees") < 0.5f && t.F("far_land.forest.leaf_share") <= 1f && t.F("far_land.forest.shore_clear_m") > 0f && t.F("far_land.forest.per_tree") < 0.5f, "Fernwald: Anteile plausibel");
        Check(t.Count("far_land.forest.meadows") > 0 && t.FArr("far_land.forest.stand_cool").Length == 3 && t.FArr("far_land.forest.stand_warm").Length == 3 && t.F("far_land.forest.stand_m") > 0f, "Fernwald: Wiesen und Farben gelesen");
    }
}
