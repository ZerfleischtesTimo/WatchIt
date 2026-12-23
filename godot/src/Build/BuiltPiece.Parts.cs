using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Kollision aus Quadern und konvexen Koerpern (Dach, Wendeltreppe), bewegliche Fluegel (Tuer, Gartentor, Falltuer) und Teile,
/// die der Neigung des Gelaendes folgen (Zaun, Weg).
/// </summary>
public partial class BuiltPiece
{
    private BuildLeaf? _leafDef;
    private Node3D? _leaf;
    private readonly List<(CollisionShape3D Node, Transform3D Base)> _leafShapes = new();
    private Tween? _swing;

    /// <summary>Tuer, Tor oder Falltuer ist zu.</summary>
    public bool Closed => Data.Flag == PartFlag.Closed;

    /// <summary>
    /// Kollision der Gestalt, Rueckgabe = Umriss. Was nichts versperrt (Einsaetze, Anbauteile, Wege), liegt nur auf dem
    /// Interaktions-Layer. Teile mit Fluegel versperren den Weg genau dann, wenn sie zu sind.
    /// </summary>
    private (Vector3 Min, Vector3 Max) AddCollision(BuildShape shape, Basis shear)
    {
        _leafDef = shape.Leaf;
        var blocks = shape.Solid.Count > 0 || shape.Ramp is not null || shape.Hulls is { Count: > 0 };
        var boxes = blocks ? shape.Solid : _leafDef is null ? shape.Visual : System.Array.Empty<BuildBox>();
        var (min, max) = (Vector3.Inf, -Vector3.Inf);
        var flat = shear.IsEqualApprox(Basis.Identity);
        foreach (var box in boxes)
        {
            AddChild(flat ? new CollisionShape3D { Shape = new BoxShape3D { Size = box.Size }, Position = box.Center }
                : new CollisionShape3D { Shape = new ConvexPolygonShape3D { Points = BuildShapes.Corners(box).Select(p => shear * p).ToArray() } });
            (min, max) = (min.Min(box.Center - box.Size / 2f), max.Max(box.Center + box.Size / 2f));
        }
        foreach (var hull in shape.Hulls ?? System.Array.Empty<BuildHull>())
        {
            var points = hull.Points.ToArray();
            AddChild(new CollisionShape3D { Shape = new ConvexPolygonShape3D { Points = points } });
            foreach (var p in points) (min, max) = (min.Min(p), max.Max(p));
        }
        foreach (var box in _leafDef?.Boxes ?? System.Array.Empty<BuildBox>())
        {
            var at = new Transform3D(Basis.Identity, box.Center);
            var node = new CollisionShape3D { Shape = new BoxShape3D { Size = box.Size }, Transform = _leafDef!.Pose(Closed) * at };
            AddChild(node);
            _leafShapes.Add((node, at));
            (min, max) = (min.Min(box.Center - box.Size / 2f), max.Max(box.Center + box.Size / 2f));
        }
        if (_leafDef is not null) blocks = Closed;
        if (!blocks) CollisionLayer = Interactor.InteractLayer;
        return (min, max);
    }

    /// <summary>Neuer eigener Stand (<see cref="Placed.Flag"/>) vom Host. Fluegel schwingen, die Kollision gilt sofort.</summary>
    public void SetFlag(int flag)
    {
        if (Data.Flag == flag) return;
        Data = Data with { Flag = flag };
        if (Function == FurnitureUse.Radio) TuneRadio();
        ShowPhoto();
        UpdateEggs();
        UpdateMail();
        if (_leafDef is not { } leaf) return;
        foreach (var (node, at) in _leafShapes) node.Transform = leaf.Pose(Closed) * at;
        CollisionLayer = Closed ? WorldLayer | Interactor.InteractLayer : Interactor.InteractLayer;
        if (_leaf is null) return;
        _swing?.Kill();
        var (from, to) = Closed == leaf.BaseClosed ? (1f, 0f) : (0f, 1f);
        _swing = CreateTween().SetTrans(Tween.TransitionType.Sine).SetEase(Tween.EaseType.Out);
        _swing.TweenMethod(Callable.From<float>(share => _leaf.Transform = leaf.Turned(share)), from, to, GameData.Tuning.F("build.door.swing_s"));
    }
}

public static partial class BuildVisual
{
    /// <summary>
    /// Modell einhaengen. Mit Fluegel: Bei einem Tuer-Einsatz ist das ganze Modell der Fluegel, sonst liegt er im eigenen Modell
    /// <c>&lt;name&gt;_Leaf</c> (Ursprung = Angel). Der Knoten «Leaf» dreht ihn.
    /// </summary>
    private static void AddModel(Node3D root, Node3D model, BuildEntry entry, BuildShape shape, string name, bool closed)
    {
        if (shape.Leaf is not { } leaf)
        {
            root.AddChild(model);
            return;
        }
        var pivot = new Node3D { Name = "Leaf", Transform = leaf.Pose(closed) };
        root.AddChild(pivot);
        if (entry.Slot == BuildCatalog.SlotInsert)
        {
            pivot.AddChild(model);
            return;
        }
        root.AddChild(model);
        if (!ModelLib.Exists(name + "_Leaf")) return;
        var wing = Res.Load<PackedScene>(ModelLib.Path(name + "_Leaf")).Instantiate<Node3D>();
        wing.Position = leaf.Hinge;
        pivot.AddChild(wing);
    }

    /// <summary>Rueckfall ohne Modell: Quader und Koerper der Gestalt, je Quader in der Farbe seines Materials.</summary>
    private static void AddFallback(Node3D root, Tuning t, BuildShape shape, Material? ghost, StandardMaterial3D main, Material glass, bool wholeIsLeaf, bool closed)
    {
        var tinted = new Dictionary<string, Material>();
        Material For(string? mat, bool isGlass)
        {
            if (ghost is not null) return ghost;
            if (isGlass) return glass;
            if (mat is null) return main;
            if (!tinted.TryGetValue(mat, out var found))
                tinted[mat] = found = new StandardMaterial3D { AlbedoColor = BuildShapes.BoxColor(t, mat, main.AlbedoColor), Roughness = 0.9f };
            return found;
        }
        void AddBox(Node3D parent, BuildBox box) => parent.AddChild(new MeshInstance3D
        {
            Mesh = new BoxMesh { Size = box.Size }, Position = box.Center, MaterialOverride = For(box.Mat, box.Glass),
        });
        if (shape.Leaf is null || !wholeIsLeaf)
            foreach (var box in shape.Visual) AddBox(root, box);
        foreach (var hull in shape.Hulls ?? System.Array.Empty<BuildHull>())
            if (hull.Visual) root.AddChild(new MeshInstance3D { Mesh = hull.ToMesh(), MaterialOverride = For(hull.Mat, false) });
        if (shape.Leaf is not { } leaf) return;
        var pivot = new Node3D { Name = "Leaf", Transform = leaf.Pose(closed) };
        root.AddChild(pivot);
        foreach (var box in leaf.Boxes) AddBox(pivot, box);
    }
}
