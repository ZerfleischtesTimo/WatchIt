using System.Collections.Generic;
using System.Linq;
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

    // Nah-Kacheln des Waldes mit Mittelpunkt (Welt) und ihrer Schatten-Einstellung: Schatten werfen nur die Kacheln
    // im Umkreis tint.chunks.shadow_m der Kamera (die Schattenkarten aller Tannen bis 220 m kosteten ~6 ms GPU).
    private readonly List<(MultiMeshInstance3D Piece, Vector3 Center, GeometryInstance3D.ShadowCastingSetting Shadow)> _near = new();
    private float _shadowM, _shadowCheckS;
    private double _shadowLeft;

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
        // Buesche und Grasbueschel weichen den freigehaltenen Kreisen (Lagerplatz, Zelt), Baeume und Felsen nicht: die haben Kollision
        var lowGrowth = Enumerable.Range(0, t.Count("tint.low_growth")).Select(i => t.S($"tint.low_growth.{i}")).ToHashSet();
        var clearings = Enumerable.Range(0, t.Count("scatter.clearings")).Select(i => t.FArr($"scatter.clearings.{i}")).ToArray();
        for (var k = 0; k < t.Count("tint.nodes"); k++)
        {
            var name = t.S($"tint.nodes.{k}");
            if (vegetation.GetNodeOrNull<MultiMeshInstance3D>(name) is not { Multimesh: { } source } node || source.UseColors) continue;
            // Der gebackene Wald traegt eine Kopie des Meshes vom Backtag. Steht in tint.models ein Modell fuer den Knoten,
            // gilt das aktuelle Mesh aus der .glb (gleicher Pivot), damit neue Baum-Modelle ohne Neubacken ankommen.
            var fresh = t.Has($"tint.models.{name}") ? Wind.For(t.S($"tint.models.{name}"), Scatter.LoadMesh(t.S($"tint.models.{name}")).Mesh) : null;
            var tinted = Tinted(source, fresh ?? source.Mesh, node.GlobalTransform, noise, cool, warm, jitter, lowGrowth.Contains(name) ? clearings : System.Array.Empty<float[]>());
            count += source.InstanceCount;
            // Grosse Waldknoten in Kacheln teilen: nur Sichtbares wird gezeichnet, ferne Kacheln zeigen das Fernmodell.
            if (t.Has($"tint.chunks.lod.{name}")) Chunk(node, tinted, vegetation, t, t.S($"tint.chunks.lod.{name}"), _near);
            else
            {
                node.Multimesh = tinted;
                // Grosse Felsen kann man wegschlagen: ihre gezeichneten Exemplare anmelden wie die Baeume
                if (name.StartsWith("Rocks_")) Tell(TreeFelling.Current, node, node, tinted.Buffer, tinted.Buffer.Length / Mathf.Max(tinted.InstanceCount, 1), tinted.InstanceCount);
            }
        }
        GD.Print($"[Welt] Faerbung: {count} Instanzen");
        _shadowM = t.F("tint.chunks.shadow_m");
        _shadowCheckS = t.F("tint.chunks.shadow_check_s");
    }

    public override void _Process(double delta)
    {
        if (_near.Count == 0 || (_shadowLeft -= delta) > 0) return;
        _shadowLeft = _shadowCheckS;
        if (GetViewport().GetCamera3D() is not { } cam) return;
        var eye = cam.GlobalPosition;
        // Abstand bis zur naechsten Stelle der Kachel (waagrecht), nicht bis zur Mitte: sonst verliert die Kachel unter dem Spieler ihre Schatten
        var half = GameData.Tuning.F("tint.chunks.size_m") * 0.5f;
        foreach (var (piece, center, shadow) in _near)
        {
            var dx = Mathf.Max(Mathf.Abs(eye.X - center.X) - half, 0f);
            var dz = Mathf.Max(Mathf.Abs(eye.Z - center.Z) - half, 0f);
            var want = dx * dx + dz * dz <= _shadowM * _shadowM ? shadow : GeometryInstance3D.ShadowCastingSetting.Off;
            if (piece.CastShadow != want) piece.CastShadow = want;
        }
    }

    /// <summary>Kachel-Index einer Lage bei Kachelgroesse <paramref name="size"/>.</summary>
    public static (int X, int Z) ChunkOf(float x, float z, float size) => (Mathf.FloorToInt(x / size), Mathf.FloorToInt(z / size));

    /// <summary>
    /// Teilt einen gefaerbten MultiMesh in Kacheln von <c>tint.chunks.size_m</c> Metern (eigene Knoten neben <c>Vegetation</c>, damit die
    /// Kollision sie nicht doppelt liest). Bis <c>mid_begin_m</c> das volle Modell, dann das einfache (<c>mid</c>), ab <c>lod_begin_m</c> das Fernmodell (<c>lod</c>, ohne Schatten).
    /// Abstand = Mitte der Kachel, der naechste Baum steht bis zu einer halben Diagonale naeher.
    /// Der urspruengliche Knoten bleibt mit seinen Daten bestehen und wird nur unsichtbar.
    /// </summary>
    private static void Chunk(MultiMeshInstance3D node, MultiMesh tinted, Node vegetation, Tuning t, string lodModel,
        List<(MultiMeshInstance3D, Vector3, GeometryInstance3D.ShadowCastingSetting)> nearOut)
    {
        var size = t.F("tint.chunks.size_m");
        var lodBegin = t.F("tint.chunks.lod_begin_m");
        var margin = t.F("tint.chunks.lod_margin_m");
        var far = Scatter.LoadMesh(lodModel).Mesh;
        var farMesh = far is null ? null : WithInstanceColor(Wind.For(lodModel, far));
        var midPath = $"tint.chunks.mid.{node.Name}";
        var midMesh = farMesh is not null && t.Has(midPath) && Scatter.LoadMesh(t.S(midPath)).Mesh is { } mid ? WithInstanceColor(Wind.For(t.S(midPath), mid)) : null;
        var nearEnd = farMesh is null ? node.VisibilityRangeEnd : midMesh is null ? lodBegin : t.F("tint.chunks.mid_begin_m");
        // Das Fernmodell hat eine eigene Hoehe: Instanzen so skalieren, dass die Baeume gleich hoch bleiben.
        var ratio = far is null ? 1f : tinted.Mesh.GetAabb().End.Y / Mathf.Max(far.GetAabb().End.Y, 0.1f);
        var stride = tinted.Buffer.Length / Mathf.Max(tinted.InstanceCount, 1);
        var buffer = tinted.Buffer;
        var cells = new Dictionary<(int, int), List<int>>();
        for (var i = 0; i < tinted.InstanceCount; i++)
        {
            var a = i * stride;
            if (buffer[a] == 0f && buffer[a + 5] == 0f && buffer[a + 10] == 0f) continue;   // im Weiher entfernt
            var key = ChunkOf(buffer[a + 3], buffer[a + 11], size);
            if (!cells.TryGetValue(key, out var list)) cells[key] = list = new List<int>();
            list.Add(i);
        }
        var holder = new Node3D { Name = $"{node.Name}_Chunks" };
        vegetation.GetParent().AddChild(holder);
        holder.GlobalTransform = node.GlobalTransform;
        foreach (var (key, list) in cells)
        {
            var near = new float[list.Count * stride];
            var distant = new float[list.Count * stride];
            for (var n = 0; n < list.Count; n++)
            {
                System.Array.Copy(buffer, list[n] * stride, near, n * stride, stride);
                System.Array.Copy(buffer, list[n] * stride, distant, n * stride, stride);
                foreach (var k in new[] { 0, 1, 2, 4, 5, 6, 8, 9, 10 }) distant[n * stride + k] *= ratio;
            }
            var felling = TreeFelling.Current;
            var nearPiece = Piece($"N_{key.Item1}_{key.Item2}", tinted.Mesh, near, list.Count, tinted.UseCustomData, node.CastShadow, 0f, nearEnd, margin);
            holder.AddChild(nearPiece);
            Tell(felling, holder, nearPiece, near, stride, list.Count);
            var center = holder.GlobalTransform * new Vector3((key.Item1 + 0.5f) * size, 0f, (key.Item2 + 0.5f) * size);
            nearOut.Add((nearPiece, center, node.CastShadow));
            if (midMesh is not null)
            {
                var midPiece = Piece($"M_{key.Item1}_{key.Item2}", midMesh, near, list.Count, tinted.UseCustomData, node.CastShadow, nearEnd, lodBegin, margin);
                holder.AddChild(midPiece);
                Tell(felling, holder, midPiece, near, stride, list.Count);
                nearOut.Add((midPiece, center, node.CastShadow));
            }
            if (farMesh is null) continue;
            var farPiece = Piece($"F_{key.Item1}_{key.Item2}", farMesh, distant, list.Count, tinted.UseCustomData, GeometryInstance3D.ShadowCastingSetting.Off, lodBegin, node.VisibilityRangeEnd, margin);
            holder.AddChild(farPiece);
            Tell(felling, holder, farPiece, distant, stride, list.Count);
        }
        node.Visible = false;
        GD.Print($"[Welt] {node.Name}: {cells.Count} Kacheln");
    }

    /// <summary>Jeden Baum einer Kachel beim Faellen anmelden.</summary>
    private static void Tell(TreeFelling? felling, Node3D holder, MultiMeshInstance3D piece, float[] buffer, int stride, int count)
    {
        if (felling is null) return;
        for (var n = 0; n < count; n++)
        {
            var o = n * stride;
            var at = new Transform3D(new Basis(new Vector3(buffer[o], buffer[o + 4], buffer[o + 8]), new Vector3(buffer[o + 1], buffer[o + 5], buffer[o + 9]),
                new Vector3(buffer[o + 2], buffer[o + 6], buffer[o + 10])), new Vector3(buffer[o + 3], buffer[o + 7], buffer[o + 11]));
            felling.Show(holder.GlobalTransform * at.Origin, piece.Multimesh, n, at);
        }
    }

    private static MultiMeshInstance3D Piece(string name, Mesh mesh, float[] buffer, int count, bool custom, GeometryInstance3D.ShadowCastingSetting shadow, float begin, float end, float margin)
    {
        var mm = new MultiMesh { TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, UseCustomData = custom, Mesh = mesh, InstanceCount = count };
        mm.Buffer = buffer;
        var node = new MultiMeshInstance3D
        {
            Name = name, Multimesh = mm, CastShadow = shadow,
            VisibilityRangeBegin = begin, VisibilityRangeEnd = end, VisibilityRangeBeginMargin = begin > 0f ? margin : 0f, VisibilityRangeEndMargin = margin,
        };
        RenderLayers.MarkBulk(node);
        return node;
    }

    /// <summary>Farbfaktor an einer Stelle: <paramref name="patch"/> 0..1 waehlt zwischen kuehl und warm, <paramref name="tree"/> -1..1 hellt je Baum auf oder ab.</summary>
    public static Color TintAt(float patch, float tree, Color cool, Color warm, float perTree)
    {
        var c = cool.Lerp(warm, Mathf.Clamp(patch, 0f, 1f));
        var f = 1f + Mathf.Clamp(tree, -1f, 1f) * perTree;
        return new Color(c.R * f, c.G * f, c.B * f, 1f);
    }

    private static MultiMesh Tinted(MultiMesh source, Mesh mesh, Transform3D world, FastNoiseLite noise, Color cool, Color warm, float perTree, float[][] clearings)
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
            if (Pond.InClear(GameData.Tuning, pos.X, pos.Z) || Scatter.InClearing(clearings, pos.X, pos.Z))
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
