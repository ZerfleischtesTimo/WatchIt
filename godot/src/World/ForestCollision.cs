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

    private readonly record struct Trunk(Vector3 Position, float Scale);

    private readonly Dictionary<(int, int), List<Trunk>> _grid = new();
    private readonly List<CollisionShape3D> _pool = new();
    private StaticBody3D _trees = null!;
    private Node _players = null!;
    private Vector3 _lastCenter = Vector3.Inf;
    private float _cell, _radius, _refreshMove, _trunkRadius, _trunkHeight;

    /// <summary>Aktive Stamm-Zylinder (fuer Tests und das Debug-HUD).</summary>
    public int ActiveTrunks { get; private set; }
    public int TotalTrunks { get; private set; }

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

        var rocks = new StaticBody3D { Name = "Rocks", CollisionLayer = WorldLayer, CollisionMask = 0 };
        AddChild(rocks);
        var rockCount = 0;
        foreach (var node in GetNode(VegetationPath).GetChildren().OfType<MultiMeshInstance3D>())
        {
            var name = node.Name.ToString();
            if (node.Multimesh is null) continue;
            if (name.StartsWith(TreePrefix))
            {
                foreach (var xf in Instances(node))
                {
                    var trunk = new Trunk(xf.Origin, xf.Basis.Y.Length());
                    var key = Cell(trunk.Position);
                    if (!_grid.TryGetValue(key, out var list)) _grid[key] = list = new List<Trunk>();
                    list.Add(trunk);
                    TotalTrunks++;
                }
            }
            else if (name.StartsWith(RockPrefix) && node.Multimesh.Mesh is not null)
            {
                var hull = node.Multimesh.Mesh.CreateConvexShape();
                foreach (var xf in Instances(node))
                {
                    rocks.AddChild(new CollisionShape3D { Shape = hull, Transform = xf });
                    rockCount++;
                }
            }
        }
        GD.Print($"[Welt] Kollision: {TotalTrunks} Tannen im Raster, {rockCount} Felsen fest");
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
        for (var x = cx - reach; x <= cx + reach && used < _pool.Count; x++)
        for (var z = cz - reach; z <= cz + reach && used < _pool.Count; z++)
        {
            if (!_grid.TryGetValue((x, z), out var list)) continue;
            foreach (var trunk in list)
            {
                var d = trunk.Position - center;
                if (d.X * d.X + d.Z * d.Z > limit) continue;
                if (used >= _pool.Count) break;
                var shape = _pool[used++];
                var cylinder = (CylinderShape3D)shape.Shape;
                cylinder.Radius = _trunkRadius * trunk.Scale;
                cylinder.Height = _trunkHeight * trunk.Scale;
                shape.GlobalPosition = trunk.Position + Vector3.Up * (cylinder.Height / 2f);
                shape.Disabled = false;
            }
        }
        ActiveTrunks = used;
        for (var i = used; i < _pool.Count; i++) _pool[i].Disabled = true;
    }

    /// <summary>Steht im Umkreis (waagrecht) ein Stamm? Fuer das Setzen von Sammelstellen.</summary>
    public bool TrunkNear(Vector3 p, float radius)
    {
        var (cx, cz) = Cell(p);
        var reach = Mathf.CeilToInt(radius / _cell);
        for (var x = cx - reach; x <= cx + reach; x++)
        for (var z = cz - reach; z <= cz + reach; z++)
            if (_grid.TryGetValue((x, z), out var list) &&
                list.Any(t => new Vector2(t.Position.X - p.X, t.Position.Z - p.Z).Length() < radius))
                return true;
        return false;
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
