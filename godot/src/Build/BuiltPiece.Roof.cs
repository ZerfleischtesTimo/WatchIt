using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Dachfeld des Satteldachs: Bild und Kollision folgen den Nachbarfeldern (<see cref="RoofForm"/>).</summary>
public partial class BuiltPiece
{
    /// <summary>Aktuelle Form; null = kein Satteldachfeld.</summary>
    public RoofForm.Cell? Roof { get; private set; }

    private Placed? _wallLeft, _wallRight;

    public void SetRoof(RoofForm.Cell cell)
    {
        if (Roof == cell || _visual is not { } old) return;
        Roof = cell;
        var t = GameData.Tuning;
        var back = Basis.Inverse();
        var visual = BuildVisual.Roof(t, cell, back, ghost: null);
        visual.Visible = old.Visible;
        World.RenderLayers.MarkShelter(visual);
        RemoveChild(old);
        old.QueueFree();
        AddChild(visual);
        _visual = visual;
        ShowPaint(Data.Paint);
        foreach (var shape in GetChildren().OfType<CollisionShape3D>())
        {
            RemoveChild(shape);
            shape.QueueFree();
        }
        // Form in Weltrichtung, das Teil selbst ist gedreht
        var (min, max) = AddCollision(RoofForm.ShapeOf(t, cell with { Quarter = Mathf.PosMod(cell.Quarter - BuildGrid.Quarter(Data.YawDeg), 4) }), Basis.Identity);
        AimPoint = Data.Pos + Basis * ((min + max) / 2f);
        Reach = new Vector2(max.X - min.X, max.Z - min.Z).Length() / 2f;
    }

    /// <summary>Wand unter dem linken und rechten Giebel (null = keine), sie gibt die Farbe vor.</summary>
    public void SetGables(Placed? left, Placed? right)
    {
        if (_wallLeft == left && _wallRight == right) return;
        (_wallLeft, _wallRight) = (left, right);
        ShowPaint(Data.Paint);
    }

    private void PaintGables()
    {
        if (Roof is null || _visual is null) return;
        var t = GameData.Tuning;
        foreach (var (name, wall) in new[] { (BuildVisual.GableLeft, _wallLeft), (BuildVisual.GableRight, _wallRight) })
        {
            if (_visual.GetNodeOrNull<Node3D>(name) is not { } gable) continue;
            var model = $"SM_Build_{wall?.Id ?? Data.Id}";
            PaintMaterials.Apply(gable, wall?.Paint ?? 0, true, PaintMaterials.Raw(t, model), PaintMaterials.Raw(t, model, PaintSlot.Trim), null);
        }
    }
}

public static partial class BuildVisual
{
    public const string GableLeft = "GableLeft", GableRight = "GableRight";

    /// <summary>Bild eines Dachfelds aus seinen Bausteinen; <paramref name="back"/> dreht von Weltrichtung ins Teil.</summary>
    public static Node3D Roof(Tuning t, RoofForm.Cell cell, Basis back, Material? ghost)
    {
        var root = new Node3D { Name = "Visual", Basis = back };
        foreach (var (model, at, side) in RoofForm.Parts(t, cell))
        {
            var parent = root;
            if (side != 0 && ghost is null)
            {
                var name = side < 0 ? GableLeft : GableRight;
                parent = root.GetNodeOrNull<Node3D>(name);
                if (parent is null) root.AddChild(parent = new Node3D { Name = name });
            }
            var node = Res.Load<PackedScene>(ModelLib.Path($"SM_Bld_Pitch{model}")).Instantiate<Node3D>();
            node.Transform = at;
            parent.AddChild(node);
        }
        if (ghost is not null) Tint(root, ghost);
        return root;
    }
}
