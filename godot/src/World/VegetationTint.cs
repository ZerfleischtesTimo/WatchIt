using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.World;

/// <summary>
/// Faerbt die gebackenen Wald-MultiMeshes je Instanz leicht ein, damit nicht jede Tanne gleich aussieht:
/// grosse Flecken (kuehler, dunkler Bestand gegen waermere, hellere Gruppen) plus eine kleine Streuung je Baum.
/// Rein aus der Lage gerechnet, also auf allen Peers gleich. Werte: <c>tuning.json</c> → <c>tint</c>.
/// Die Farbe kommt als Instanzfarbe ins MultiMesh; die Materialien der Meshes werden dafuer kopiert und lesen sie als Albedo-Faktor.
/// </summary>
public partial class VegetationTint : Node
{
    [Export] public NodePath VegetationPath = "../World/Vegetation";

    private const int TransformFloats = 12;
    private const int ColorFloats = 4;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        // Ohne Renderer (Tests) bleibt der Wald, wie er gebacken ist: dort zaehlt nur die Kollision.
        if (DisplayServer.GetName() == "headless" || GetNodeOrNull(VegetationPath) is not { } vegetation) return;
        var cool = Rgb(t.FArr("tint.cool"));
        var warm = Rgb(t.FArr("tint.warm"));
        var noise = new FastNoiseLite { Seed = t.I("tint.seed"), Frequency = 1f / t.F("tint.patch_m"), NoiseType = FastNoiseLite.NoiseTypeEnum.SimplexSmooth };
        var jitter = t.F("tint.per_tree");
        var count = 0;
        for (var k = 0; k < t.Count("tint.nodes"); k++)
        {
            var name = t.S($"tint.nodes.{k}");
            if (vegetation.GetNodeOrNull<MultiMeshInstance3D>(name) is not { Multimesh: { } source } node || source.UseColors) continue;
            // Der gebackene Wald traegt eine Kopie des Meshes vom Backtag. Steht in tint.models ein Modell fuer den Knoten,
            // gilt das aktuelle Mesh aus der .glb (gleicher Pivot), damit neue Baum-Modelle ohne Neubacken ankommen.
            var fresh = t.Has($"tint.models.{name}") ? Wind.For(t.S($"tint.models.{name}"), Scatter.LoadMesh(t.S($"tint.models.{name}")).Mesh) : null;
            node.Multimesh = Tinted(source, fresh ?? source.Mesh, node.GlobalTransform, noise, cool, warm, jitter);
            count += source.InstanceCount;
        }
        GD.Print($"[Welt] Faerbung: {count} Instanzen");
    }

    /// <summary>Farbfaktor an einer Stelle: <paramref name="patch"/> 0..1 waehlt zwischen kuehl und warm, <paramref name="tree"/> -1..1 hellt je Baum auf oder ab.</summary>
    public static Color TintAt(float patch, float tree, Color cool, Color warm, float perTree)
    {
        var c = cool.Lerp(warm, Mathf.Clamp(patch, 0f, 1f));
        var f = 1f + Mathf.Clamp(tree, -1f, 1f) * perTree;
        return new Color(c.R * f, c.G * f, c.B * f, 1f);
    }

    private static MultiMesh Tinted(MultiMesh source, Mesh mesh, Transform3D world, FastNoiseLite noise, Color cool, Color warm, float perTree)
    {
        var n = source.InstanceCount;
        var from = source.Buffer;
        var stride = TransformFloats + (source.UseCustomData ? ColorFloats : 0);
        var to = new float[n * (stride + ColorFloats)];
        for (var i = 0; i < n; i++)
        {
            var a = i * stride;
            var b = i * (stride + ColorFloats);
            System.Array.Copy(from, a, to, b, TransformFloats);
            // Lage der Instanz: vierte Spalte der 3x4-Matrix
            var pos = world * new Vector3(from[a + 3], from[a + 7], from[a + 11]);
            // Im Weiher steht nichts: Instanz auf Groesse null (die Kollision laesst sie ebenfalls aus).
            if (Pond.InClear(GameData.Tuning, pos.X, pos.Z))
                foreach (var k in new[] { 0, 1, 2, 4, 5, 6, 8, 9, 10 }) to[b + k] = 0f;
            var patch = noise.GetNoise2D(pos.X, pos.Z) * 0.5f + 0.5f;
            var tree = Hash(pos.X, pos.Z) * 2f - 1f;
            var c = TintAt(Mathf.SmoothStep(0.3f, 0.7f, patch), tree, cool, warm, perTree);
            to[b + 12] = c.R; to[b + 13] = c.G; to[b + 14] = c.B; to[b + 15] = 1f;
            if (source.UseCustomData) System.Array.Copy(from, a + TransformFloats, to, b + TransformFloats + ColorFloats, ColorFloats);
        }
        var result = new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, UseCustomData = source.UseCustomData,
            Mesh = WithInstanceColor(mesh), InstanceCount = n,
        };
        result.Buffer = to;
        return result;
    }

    /// <summary>Kopie des Meshes, deren Materialien die Instanzfarbe als Albedo-Faktor lesen.</summary>
    public static Mesh WithInstanceColor(Mesh mesh)
    {
        var copy = (Mesh)mesh.Duplicate();
        for (var s = 0; s < copy.GetSurfaceCount(); s++)
        {
            if (copy.SurfaceGetMaterial(s)?.Duplicate() is not BaseMaterial3D mat) continue;
            mat.VertexColorUseAsAlbedo = true;
            copy.SurfaceSetMaterial(s, mat);
        }
        return copy;
    }

    private static float Hash(float x, float z)
    {
        var v = Mathf.Sin(x * 12.9898f + z * 78.233f) * 43758.5453f;
        return v - Mathf.Floor(v);
    }

    private static Color Rgb(float[] v) => new(v[0], v[1], v[2]);
}
