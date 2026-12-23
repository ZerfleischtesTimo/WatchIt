using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>
/// Kollision fuer die Vegetation der fixen Welt. Die rund 45 000 Tannen liegen als MultiMesh vor; einzelne
/// Koerper waeren zu teuer. Darum bekommt nur die Umgebung des lokalen Spielers Stamm-Zylinder aus einem Pool
/// (fremde Spieler simuliert ihr eigener Client). Die wenigen Felsen sind dauerhaft fest (konvexe Huelle).
/// Positionen kommen aus dem Rohpuffer der MultiMeshes, weil <c>GetInstanceTransform</c> headless leer bleibt.
/// </summary>
public partial class ForestCollision : Node3D
{
    private const uint WorldLayer = 1;
    private const int FloatsPerInstance = 12; // Transform3D als 3x4, zeilenweise
    private const string TreePrefix = "Forest_";
    private const string RockPrefix = "Rocks_";

    [Export] public NodePath VegetationPath = "../World/Vegetation";
    [Export] public NodePath PlayersPath = "../Players";

    private readonly record struct Trunk(Vector3 Position, float Radius, float Height, string Kind = "", string Model = "", Transform3D At = default);

    /// <summary>Ein Baum, den man faellen kann (<see cref="TreeFelling"/>). Kind = Eintrag in <c>felling.kinds</c>, At = Lage des Modells.</summary>
    public readonly record struct Tree(Vector2I Key, Vector3 Position, float Radius, float Height, string Kind, string Model, Transform3D At);

    private readonly Dictionary<Vector2I, Tree> _fellable = new();
    private readonly HashSet<Vector2I> _gone = new();

    private readonly Dictionary<(int, int), List<Trunk>> _grid = new();
    // Gestreute Einzelbaeume und Struenke (Scatter.cs, Feld "collide"). Eigenes Raster, damit die Lage der
    // Sammelstellen (TrunkNear ohne scattered) nicht von der Streuung abhaengt.
    private readonly Dictionary<(int, int), List<Trunk>> _scattered = new();
    // Felsen als Ellipsen in der Draufsicht (Lage samt Drehung und Groesse, halbe Ausdehnung des Modells), fuer die Streuung.
    private readonly List<(Transform3D Inverse, Vector2 Half, Vector2 Middle)> _rocks = new();
    // Felsen im Umkreis der Station, die man wegschlagen kann: eigenes Raster (fuer Around) und ihre feste Form
    private readonly Dictionary<(int, int), List<Trunk>> _rockGrid = new();
    private readonly Dictionary<Vector2I, CollisionShape3D> _rockShapes = new();
    private readonly List<CollisionShape3D> _pool = new();
    private StaticBody3D _trees = null!, _rockBody = null!;
    private Node _players = null!;
    private Vector3 _lastCenter = Vector3.Inf;
    private float _cell, _radius, _refreshMove, _trunkRadius, _trunkHeight;

    /// <summary>Aktive Stamm-Zylinder (fuer Tests und das Debug-HUD).</summary>
    public int ActiveTrunks { get; private set; }
    public int TotalTrunks { get; private set; }
    public int ScatteredTrunks { get; private set; }

    public override void _Ready()
    {
        var t = GameData.Tuning;
        _cell = t.F("world_collision.tree_cell_m");
        _radius = t.F("world_collision.tree_radius_m");
        _refreshMove = t.F("world_collision.tree_refresh_move_m");
        _trunkRadius = t.F("world_collision.tree_trunk_radius_m");
        _trunkHeight = t.F("world_collision.tree_trunk_height_m");
        _players = GetNode(PlayersPath);

        _trees = new StaticBody3D { Name = "Trunks", CollisionLayer = WorldLayer, CollisionMask = 0 };
        AddChild(_trees);
        var max = t.I("world_collision.tree_max_shapes");
        for (var i = 0; i < max; i++)
        {
            var shape = new CollisionShape3D
            {
                Shape = new CylinderShape3D { Radius = _trunkRadius, Height = _trunkHeight },
                Disabled = true,
            };
            _trees.AddChild(shape);
            _pool.Add(shape);
        }

        var rocks = _rockBody = new StaticBody3D { Name = "Rocks", CollisionLayer = WorldLayer, CollisionMask = 0 };
        AddChild(rocks);
        var rockCount = 0;
        foreach (var node in GetNode(VegetationPath).GetChildren().OfType<MultiMeshInstance3D>())
        {
            var name = node.Name.ToString();
            if (node.Multimesh is null) continue;
            if (name.StartsWith(TreePrefix))
            {
                var model = t.Has($"tint.models.{name}") ? t.S($"tint.models.{name}") : "";
                foreach (var xf in Instances(node))
                {
                    if (Pond.InClear(t, xf.Origin.X, xf.Origin.Z)) continue;   // im Weiher steht kein Baum
                    var scale = xf.Basis.Y.Length();
                    var trunk = new Trunk(xf.Origin, _trunkRadius * scale, _trunkHeight * scale, "fir", model, xf);
                    Learn(t, trunk);
                    var key = Cell(trunk.Position);
                    if (!_grid.TryGetValue(key, out var list)) _grid[key] = list = new List<Trunk>();
                    list.Add(trunk);
                    TotalTrunks++;
                }
            }
            else if (name.StartsWith(RockPrefix) && node.Multimesh.Mesh is not null)
            {
                var hull = node.Multimesh.Mesh.CreateConvexShape();
                var box = node.Multimesh.Mesh.GetAabb();
                var (half, middle) = (new Vector2(box.Size.X, box.Size.Z) / 2f, new Vector2(box.GetCenter().X, box.GetCenter().Z));
                foreach (var xf in Instances(node))
                {
                    var shape = new CollisionShape3D { Shape = hull, Transform = xf };
                    rocks.AddChild(shape);
                    if (TreeFelling.InReach(t, xf.Origin.X, xf.Origin.Z))
                    {
                        var rock = new Trunk(xf.Origin, (half.X + half.Y) / 2f * xf.Basis.X.Length(), box.End.Y * xf.Basis.Y.Length(), "rock", "", xf);
                        Learn(t, rock);
                        _rockShapes[TreeFelling.KeyOf(xf.Origin)] = shape;
                        var cell = Cell(xf.Origin);
                        if (!_rockGrid.TryGetValue(cell, out var near)) _rockGrid[cell] = near = new List<Trunk>();
                        near.Add(rock);
                    }
                    _rocks.Add((xf.AffineInverse(), half, middle));
                    rockCount++;
                }
            }
        }
        GD.Print($"[Welt] Kollision: {TotalTrunks} Tannen im Raster, {rockCount} Felsen fest");
        if (CmdArgs.Has("list-rocks")) // Dev: Standorte der Felsen, die man wegschlagen kann
            foreach (var rock in _rockGrid.Values.SelectMany(r => r)) GD.Print($"[Welt] Fels {rock.Position.X:0.0},{rock.Position.Y:0.0},{rock.Position.Z:0.0} r={rock.Radius:0.0} h={rock.Height:0.0}");
    }

    public override void _PhysicsProcess(double delta)
    {
        var me = _players.GetChildren().OfType<PlayerController>().FirstOrDefault(p => p.IsLocal);
        if (me is null) return;
        var center = me.GlobalPosition;
        if (center.DistanceTo(_lastCenter) < _refreshMove) return;
        _lastCenter = center;
        Refresh(center);
    }

    private void Refresh(Vector3 center)
    {
        var used = 0;
        var (cx, cz) = Cell(center);
        var reach = Mathf.CeilToInt(_radius / _cell);
        var limit = _radius * _radius;
        foreach (var grid in new[] { _scattered, _grid })
        for (var x = cx - reach; x <= cx + reach && used < _pool.Count; x++)
        for (var z = cz - reach; z <= cz + reach && used < _pool.Count; z++)
        {
            if (!grid.TryGetValue((x, z), out var list)) continue;
            foreach (var trunk in list)
            {
                var d = trunk.Position - center;
                if (d.X * d.X + d.Z * d.Z > limit || (_gone.Count > 0 && _gone.Contains(TreeFelling.KeyOf(trunk.Position)))) continue;
                if (used >= _pool.Count) break;
                var shape = _pool[used++];
                var cylinder = (CylinderShape3D)shape.Shape;
                cylinder.Radius = trunk.Radius;
                cylinder.Height = trunk.Height;
                shape.GlobalPosition = trunk.Position + Vector3.Up * (cylinder.Height / 2f);
                shape.Disabled = false;
            }
        }
        ActiveTrunks = used;
        for (var i = used; i < _pool.Count; i++) _pool[i].Disabled = true;
    }

    /// <summary>Steht im Umkreis (waagrecht) ein Stamm? Fuer das Setzen von Sammelstellen (nur Tannen) und fuer die
    /// Streuung (<paramref name="scattered"/>: auch schon gestreute Einzelbaeume).</summary>
    public bool TrunkNear(Vector3 p, float radius, bool scattered = false) =>
        Near(_grid, p, radius) || (scattered && Near(_scattered, p, radius));

    /// <summary>Liegt der Punkt (waagrecht) in einem grossen Felsen? <paramref name="share"/> = Anteil der Felsgroesse, der frei
    /// bleibt (unter 1 duerfen Pflanzen an den Rand), <paramref name="pad"/> = Zugabe in Metern fuer die eigene Grundflaeche.</summary>
    public bool RockNear(Vector3 p, float share, float pad)
    {
        foreach (var (inverse, half, middle) in _rocks)
        {
            var q = inverse * p;
            var grow = pad * inverse.Basis.X.Length();
            var d = (new Vector2(q.X, q.Z) - middle) / (half * share + new Vector2(grow, grow));
            if (d.LengthSquared() < 1f) return true;
        }
        return false;
    }

    private bool Near(Dictionary<(int, int), List<Trunk>> grid, Vector3 p, float radius)
    {
        var (cx, cz) = Cell(p);
        var reach = Mathf.CeilToInt(radius / _cell);
        for (var x = cx - reach; x <= cx + reach; x++)
        for (var z = cz - reach; z <= cz + reach; z++)
            if (grid.TryGetValue((x, z), out var list) &&
                list.Any(t => new Vector2(t.Position.X - p.X, t.Position.Z - p.Z).Length() < radius))
                return true;
        return false;
    }

    /// <summary>Meldet einen gestreuten Stamm an (Zylinder ab Boden); er wird wie die Tannen nur nahe am Spieler fest.</summary>
    public void AddTrunk(Vector3 position, float radius, float height, string kind = "", string model = "", Transform3D at = default)
    {
        var key = Cell(position);
        if (!_scattered.TryGetValue(key, out var list)) _scattered[key] = list = new List<Trunk>();
        var trunk = new Trunk(position, radius, height, kind, model, at);
        list.Add(trunk);
        Learn(GameData.Tuning, trunk);
        ScatteredTrunks++;
        _lastCenter = Vector3.Inf;   // beim naechsten Physikschritt neu auswaehlen
    }

    private void Learn(Tuning t, Trunk trunk)
    {
        if (trunk.Kind.Length == 0 || !t.Has($"felling.kinds.{trunk.Kind}") || !TreeFelling.InReach(t, trunk.Position.X, trunk.Position.Z)) return;
        var key = TreeFelling.KeyOf(trunk.Position);
        _fellable[key] = new Tree(key, trunk.Position, trunk.Radius, trunk.Height, trunk.Kind, trunk.Model, trunk.At);
    }

    /// <summary>Baum mit dieser Kennung (auch ein gefaellter), sonst null.</summary>
    public Tree? Find(Vector2I key) => _fellable.TryGetValue(key, out var tree) ? tree : null;

    /// <summary>Ist das der Koerper der grossen Felsen (Blickstrahl)?</summary>
    public bool IsRockBody(GodotObject collider) => ReferenceEquals(collider, _rockBody);

    /// <summary>Anzahl Baeume im Umkreis der Station, die man faellen kann.</summary>
    public int Fellable => _fellable.Count;

    /// <summary>Stehende, faellbare Baeume und Felsen im Umkreis (waagrecht).</summary>
    public IEnumerable<Tree> Around(Vector3 p, float radius)
    {
        var (cx, cz) = Cell(p);
        var reach = Mathf.CeilToInt(radius / _cell);
        foreach (var grid in new[] { _scattered, _grid, _rockGrid })
        for (var x = cx - reach; x <= cx + reach; x++)
        for (var z = cz - reach; z <= cz + reach; z++)
        {
            if (!grid.TryGetValue((x, z), out var list)) continue;
            foreach (var trunk in list)
            {
                if (new Vector2(trunk.Position.X - p.X, trunk.Position.Z - p.Z).Length() > radius) continue;
                if (_fellable.TryGetValue(TreeFelling.KeyOf(trunk.Position), out var tree) && !_gone.Contains(tree.Key)) yield return tree;
            }
        }
    }

    /// <summary>Gefaellt: der Stamm ist nicht mehr fest (falsch = steht wieder).</summary>
    public void SetGone(Vector2I key, bool gone)
    {
        if (gone) _gone.Add(key);
        else _gone.Remove(key);
        if (_rockShapes.TryGetValue(key, out var rock)) rock.Disabled = gone;
        _lastCenter = Vector3.Inf;
    }

    private (int, int) Cell(Vector3 p) => (Mathf.FloorToInt(p.X / _cell), Mathf.FloorToInt(p.Z / _cell));

    /// <summary>Welt-Transformationen aller Instanzen aus dem Rohpuffer des MultiMesh.</summary>
    private static IEnumerable<Transform3D> Instances(MultiMeshInstance3D node)
    {
        var mm = node.Multimesh;
        var buffer = mm.Buffer;
        var stride = FloatsPerInstance + (mm.UseColors ? 4 : 0) + (mm.UseCustomData ? 4 : 0);
        var parent = node.GlobalTransform;
        for (var o = 0; o + FloatsPerInstance <= buffer.Length; o += stride)
        {
            var basis = new Basis(
                new Vector3(buffer[o], buffer[o + 4], buffer[o + 8]),
                new Vector3(buffer[o + 1], buffer[o + 5], buffer[o + 9]),
                new Vector3(buffer[o + 2], buffer[o + 6], buffer[o + 10]));
            yield return parent * new Transform3D(basis, new Vector3(buffer[o + 3], buffer[o + 7], buffer[o + 11]));
        }
    }
}
