using System.Collections.Generic;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Ein gesetztes Teil in der Welt (<see cref="BuildService"/>): Koerper auf dem World-Layer (steht im Weg, traegt den Spieler)
/// und auf dem Interaktions-Layer (Blickstrahl). Moebel lassen sich mit der Interaktionstaste aufheben (halten) und gehen dann
/// wieder in die Bauplanphase; abgebaut wird alles ueber die Taste <c>dismantle</c> (das prueft der Dienst selbst).
/// Dieselbe Klasse baut auch die Vorschau (<see cref="BuildVisual"/>), dort ohne Koerper.
/// </summary>
public partial class BuiltPiece : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private BuildService _owner = null!;
    private bool _furniture;
    private string _nameKey = "";

    public Placed Data { get; private set; } = null!;
    /// <summary>Mitte des Teils: Zielpunkt fuer die Reichweite und den Test-Bot.</summary>
    public Vector3 AimPoint { get; private set; }

    public string PromptText => string.Format(Tr(_furniture ? "BUILD_PROMPT_FURNITURE" : "BUILD_PROMPT_PART"), Tr(_nameKey),
        BuildService.KeyName(InputSetup.Interact), BuildService.KeyName(InputSetup.Dismantle));
    public float HoldTimeS => GameData.Tuning.F("build.place.pickup_hold_s");
    /// <summary>Nur Moebel sind ein Ziel der Interaktionstaste; Bauteile zeigen keinen Hinweis (sonst stuende an jeder Wand einer).</summary>
    public bool Available => _furniture && !_owner.Placing;
    public void Interact() => _owner.BeginMove(Data.Uid);

    public void Setup(BuildService owner, Placed data, BuildEntry entry, BuildShape shape)
    {
        _owner = owner;
        Data = data;
        _furniture = entry.Kind == BuildKind.Furniture;
        _nameKey = entry.NameKey;
        Name = $"Piece_{data.Uid}";
        Position = data.Pos;
        Rotation = new Vector3(0, Mathf.DegToRad(data.YawDeg), 0);
        CollisionMask = 0;
        CollisionLayer = WorldLayer | Interactor.InteractLayer;

        var solid = shape.Solid.Count > 0 || shape.Ramp is not null ? shape.Solid : shape.Visual; // Einsaetze: nur Ziel fuer den Blickstrahl
        if (shape.Solid.Count == 0 && shape.Ramp is null) CollisionLayer = Interactor.InteractLayer;
        var (min, max) = (Vector3.Inf, -Vector3.Inf);
        foreach (var box in solid)
        {
            AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = box.Size }, Position = box.Center });
            (min, max) = (min.Min(box.Center - box.Size / 2f), max.Max(box.Center + box.Size / 2f));
        }
        if (shape.Ramp is { } ramp)
        {
            AddChild(BuildVisual.RampShape(ramp));
            (min, max) = (min.Min(new Vector3(-ramp.Width / 2f, 0, -ramp.Run)), max.Max(new Vector3(ramp.Width / 2f, ramp.Rise, 0)));
        }
        AimPoint = data.Pos + Basis * ((min + max) / 2f);
        AddChild(BuildVisual.Create(GameData.Db, GameData.Tuning, entry, shape, ghost: null));
    }

    /// <summary>Aufgehoben (lokal, waehrend der Bauplanphase): unsichtbar und nicht im Weg, bis gesetzt oder abgebrochen wird.</summary>
    public void SetCarried(bool carried)
    {
        Visible = !carried;
        foreach (var child in GetChildren())
            if (child is CollisionShape3D shape) shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, carried);
    }
}

/// <summary>Sichtbarer Teil eines gesetzten Teils oder seiner Vorschau: Modell, wenn es eines gibt, sonst die Quader der Gestalt.</summary>
public static class BuildVisual
{
    /// <param name="ghost">Null = echtes Teil; sonst das halbtransparente Material der Vorschau.</param>
    public static Node3D Create(GameDb db, Tuning t, BuildEntry entry, BuildShape shape, Material? ghost)
    {
        var root = new Node3D { Name = "Visual" };
        if (entry.Kind == BuildKind.Furniture && db.FurnitureById[entry.Id].Model is { } model && ModelLib.Exists(model))
        {
            var node = ModelLib.Visual(model, Vector3.One, Colors.White);
            root.AddChild(node);
            if (ghost is not null) Tint(node, ghost);
            return root;
        }
        var main = new StandardMaterial3D { AlbedoColor = BuildShapes.MainColor(t, entry.Cost), Roughness = 0.9f };
        var glass = new StandardMaterial3D { AlbedoColor = BuildShapes.Rgb(t.FArr("build.place.colors.glass")), Roughness = 0.2f };
        foreach (var box in shape.Visual)
            root.AddChild(new MeshInstance3D
            {
                Mesh = new BoxMesh { Size = box.Size }, Position = box.Center,
                MaterialOverride = ghost ?? (box.Glass ? glass : main),
            });
        return root;
    }

    /// <summary>Material der Vorschau: halbtransparent, ohne Schatten und Licht, Farbe setzt der Dienst (gruen/rot).</summary>
    public static StandardMaterial3D GhostMaterial(float alpha) => new()
    {
        Transparency = BaseMaterial3D.TransparencyEnum.Alpha, ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
        AlbedoColor = new Color(1, 1, 1, alpha), CullMode = BaseMaterial3D.CullModeEnum.Disabled,
    };

    private static void Tint(Node node, Material material)
    {
        if (node is GeometryInstance3D geo)
        {
            geo.MaterialOverride = material;
            geo.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
        }
        foreach (var child in node.GetChildren()) Tint(child, material);
    }

    /// <summary>Kollision der Treppe als schraeger Quader, Oberseite auf der Lauflinie (wie <c>World/TowerCollision.cs</c>).</summary>
    public static CollisionShape3D RampShape(BuildRamp ramp)
    {
        var bottom = new Vector3(0, 0, ramp.LeadIn);
        var top = new Vector3(0, ramp.Rise, -ramp.Run);
        var along = top - bottom;
        // Drehung um X: die lokale −Z-Achse des Quaders zeigt die Lauflinie hinauf.
        var basis = new Basis(Vector3.Right, Mathf.Atan2(along.Y, -along.Z));
        var center = (bottom + top) / 2f - basis.Y * (ramp.Thickness / 2f);
        return new CollisionShape3D
        {
            Name = "StairRamp",
            Shape = new BoxShape3D { Size = new Vector3(ramp.Width, ramp.Thickness, along.Length()) },
            Transform = new Transform3D(basis, center),
        };
    }

    /// <summary>Umriss der Gestalt (kleinste und groesste Ecke) im Koordinatensystem des Teils.</summary>
    public static (Vector3 Min, Vector3 Max) Bounds(IEnumerable<BuildBox> boxes)
    {
        var (min, max) = (Vector3.Inf, -Vector3.Inf);
        foreach (var box in boxes) (min, max) = (min.Min(box.Center - box.Size / 2f), max.Max(box.Center + box.Size / 2f));
        return (min, max);
    }
}
