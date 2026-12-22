using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Ein gesetztes Teil in der Welt (<see cref="BuildService"/>): Koerper auf dem World-Layer (steht im Weg, traegt den Spieler)
/// und auf dem Interaktions-Layer (Blickstrahl). Moebel lassen sich mit der Interaktionstaste aufheben (halten) und gehen dann
/// wieder in die Bauplanphase; kaputte Teile (Zustand <c>broken</c>, Startteile der Turmruine) repariert man mit derselben Taste
/// gegen den Reparatur-Anteil der Kosten; abgebaut wird alles ueber die Taste <c>dismantle</c> (das prueft der Dienst selbst).
/// <para>Kollision: Quader aus <see cref="BuildShapes"/>; die heile Treppe als Rampe mit Gelaender (<see cref="BuildVisual.StairShapes"/>).
/// Kaputte Treppen und haengende Gelaender nehmen das Dreiecksnetz ihres Modells: Die kaputte Treppe hat damit keine Rampe und
/// bleibt an der Luecke unpassierbar, bis sie repariert ist.</para>
/// </summary>
public partial class BuiltPiece : StaticBody3D, IInteractable, IToolUser
{
    private const uint WorldLayer = 1;

    private BuildService _owner = null!;
    private bool _furniture;
    private string _nameKey = "";

    public Placed Data { get; private set; } = null!;
    /// <summary>Mitte des Teils: Zielpunkt fuer die Reichweite und den Test-Bot.</summary>
    public Vector3 AimPoint { get; private set; }
    /// <summary>Kaputtes Bauteil: Interagieren repariert.</summary>
    public bool Repairable => !_furniture && PartState.Repairable(Data.State);

    public string PromptText => Repairable
        ? string.Format(Tr("HUD_REPAIR_PROMPT"), Tr(_nameKey), _owner.MaterialList(_owner.RepairCost(Data)))
        : string.Format(Tr(_furniture ? "BUILD_PROMPT_FURNITURE" : "BUILD_PROMPT_PART"), Tr(_nameKey),
            BuildService.KeyName(InputSetup.Interact), BuildService.KeyName(InputSetup.Dismantle));
    public float HoldTimeS => GameData.Tuning.F(Repairable ? "repair.hold_time_s" : "build.place.pickup_hold_s");
    /// <summary>
    /// Ziel der Interaktionstaste sind Moebel (aufheben; Lagerkiste, Bett und Ofen: ihre Funktion) und kaputte Bauteile (reparieren).
    /// Heile Bauteile zeigen keinen Hinweis (sonst stuende an jeder Wand einer).
    /// </summary>
    public bool Available => (_furniture || Repairable) && !_owner.Placing;
    public string? ToolId => Repairable ? "hammer" : null;

    public void Interact()
    {
        if (Repairable) _owner.RequestRepair(Data.Uid);
        else _owner.BeginMove(Data.Uid);
    }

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

        var visual = BuildVisual.Create(GameData.Db, GameData.Tuning, entry, shape, ghost: null, data.State, startPart: data.Tag.Length > 0);
        var (min, max) = (Vector3.Inf, -Vector3.Inf);
        var hanging = !_furniture && data.State != PartState.Ok && (entry.Slot == BuildCatalog.SlotStair || entry.Slot == BuildCatalog.SlotRailing) &&
                      BuildVisual.ModelName(GameData.Db, entry, data.State).EndsWith(PartState.ModelSuffix(data.State));
        var meshes = hanging ? BuildVisual.TrimeshShapes(visual) : new List<CollisionShape3D>();
        if (meshes.Count > 0)
        {
            // Kaputt: Dreiecksnetz des Modells (Treppe ohne Rampe, Gelaender haengt). Umriss fuer den Zielpunkt aus der Gestalt.
            foreach (var mesh in meshes) AddChild(mesh);
            (min, max) = shape.Ramp is { } r
                ? (new Vector3(-r.Width / 2f, 0, -r.Run), new Vector3(r.Width / 2f, r.Rise, 0))
                : BuildVisual.Bounds(shape.Solid.Count > 0 ? shape.Solid : shape.Visual);
        }
        else
        {
            var solid = shape.Solid.Count > 0 || shape.Ramp is not null ? shape.Solid : shape.Visual; // Einsaetze: nur Ziel fuer den Blickstrahl
            if (shape.Solid.Count == 0 && shape.Ramp is null) CollisionLayer = Interactor.InteractLayer;
            foreach (var box in solid)
            {
                AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = box.Size }, Position = box.Center });
                (min, max) = (min.Min(box.Center - box.Size / 2f), max.Max(box.Center + box.Size / 2f));
            }
            if (shape.Ramp is { } ramp)
            {
                // Ohne Modell der kaputten Treppe gibt es auch keine Rampe: unpassierbar bis zur Reparatur.
                if (data.State == PartState.Ok)
                    foreach (var part in BuildVisual.StairShapes(ramp)) AddChild(part);
                (min, max) = (min.Min(new Vector3(-ramp.Width / 2f, 0, -ramp.Run)), max.Max(new Vector3(ramp.Width / 2f, ramp.Rise, 0)));
            }
        }
        AimPoint = data.Pos + Basis * ((min + max) / 2f);
        AddChild(visual);
    }

    /// <summary>Aufgehoben (lokal, waehrend der Bauplanphase): unsichtbar und nicht im Weg, bis gesetzt oder abgebrochen wird.</summary>
    public void SetCarried(bool carried)
    {
        Visible = !carried;
        foreach (var child in GetChildren())
            if (child is CollisionShape3D shape) shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, carried);
    }
}

/// <summary>
/// Sichtbarer Teil eines gesetzten Teils oder seiner Vorschau: das Modell <c>SM_Build_&lt;id&gt;[_Broken|_Boarded]</c> bzw.
/// <c>SM_Furn_&lt;id&gt;</c> (sonst <c>furniture.model</c>), und nur wenn keines da ist, die Quader der Gestalt.
/// </summary>
public static class BuildVisual
{
    public const string PaintA = "PAINT_A", PaintB = "PAINT_B";

    /// <summary>
    /// Name des Modells fuer einen Eintrag im Zustand <paramref name="state"/>; leer = es gibt keines (Quader als Rueckfall).
    /// Fehlt die Zustands-Variante, gilt das heile Modell.
    /// </summary>
    public static string ModelName(GameDb db, BuildEntry entry, string state = PartState.Ok)
    {
        if (entry.Kind == BuildKind.Part)
        {
            var name = $"SM_Build_{entry.Id}";
            if (PartState.ModelSuffix(state) is { Length: > 0 } suffix && ModelLib.Exists(name + suffix)) return name + suffix;
            return ModelLib.Exists(name) ? name : "";
        }
        if (entry.Kind != BuildKind.Furniture) return "";
        var own = $"SM_Furn_{entry.Id}";
        if (ModelLib.Exists(own)) return own;
        return db.FurnitureById[entry.Id].Model is { } model && ModelLib.Exists(model) ? model : "";
    }

    /// <param name="ghost">Null = echtes Teil; sonst das halbtransparente Material der Vorschau (gruen/rot, liegt ueber dem ganzen Modell).</param>
    /// <param name="startPart">Startteil des Turms: Anmal-Slots in den Farben der Ruine (<c>build.place.start_paint</c>).</param>
    public static Node3D Create(GameDb db, Tuning t, BuildEntry entry, BuildShape shape, Material? ghost, string state = PartState.Ok, bool startPart = false)
    {
        var root = new Node3D { Name = "Visual" };
        if (ModelName(db, entry, state) is { Length: > 0 } model)
        {
            var node = GD.Load<PackedScene>(ModelLib.Path(model)).Instantiate<Node3D>();
            root.AddChild(node);
            if (ghost is not null) Tint(node, ghost);
            else if (startPart && entry.Kind == BuildKind.Part)
            {
                var floorLike = entry.Slot == BuildCatalog.SlotFloor || state == PartState.Boarded;
                Paint(node, BuildShapes.Rgb(t.FArr(floorLike ? "build.place.start_paint.floor_a" : "build.place.start_paint.wall_a")),
                    BuildShapes.Rgb(t.FArr("build.place.start_paint.wall_b")));
            }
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

    /// <summary>
    /// Anmal-Slots faerben: Flaechen mit dem Material <c>PAINT_A</c> / <c>PAINT_B</c> bekommen eine Kopie in der Farbe
    /// (Godot stellt beim Import nichts voran: der Materialname ist der aus Blender).
    /// </summary>
    public static void Paint(Node node, Color a, Color b)
    {
        if (node is MeshInstance3D { Mesh: { } mesh } instance)
            for (var i = 0; i < mesh.GetSurfaceCount(); i++)
            {
                if (mesh.SurfaceGetMaterial(i) is not BaseMaterial3D material) continue;
                var slot = material.ResourceName;
                if (!slot.EndsWith(PaintA) && !slot.EndsWith(PaintB)) continue;
                var copy = (BaseMaterial3D)material.Duplicate();
                copy.AlbedoColor = slot.EndsWith(PaintA) ? a : b;
                instance.SetSurfaceOverrideMaterial(i, copy);
            }
        foreach (var child in node.GetChildren()) Paint(child, a, b);
    }

    /// <summary>Dreiecksnetze aller Meshes unter <paramref name="visual"/> als Kollision, im Koordinatensystem von <paramref name="visual"/>s Elternteil.</summary>
    public static List<CollisionShape3D> TrimeshShapes(Node3D visual)
    {
        var list = new List<CollisionShape3D>();
        Collect(visual, visual.Transform, list);
        return list;

        static void Collect(Node node, Transform3D local, List<CollisionShape3D> list)
        {
            if (node is MeshInstance3D { Mesh: { } mesh } && mesh.CreateTrimeshShape() is { } shape)
                list.Add(new CollisionShape3D { Name = $"Mesh{list.Count}", Shape = shape, Transform = local });
            foreach (var child in node.GetChildren().OfType<Node3D>()) Collect(child, local * child.Transform, list);
        }
    }

    /// <summary>Kollision der Treppe als schraeger Quader, Oberseite auf der Lauflinie (Masse wie frueher in <c>World/TowerCollision.cs</c>).</summary>
    public static CollisionShape3D RampShape(BuildRamp ramp) => Slab("StairRamp", ramp, 0f, ramp.Thickness, ramp.Width, -ramp.Thickness / 2f, ramp.LeadIn, 0f);

    /// <summary>Rampe und, wenn die Treppe eines hat, beidseits das Gelaender (beginnt erst <see cref="BuildRamp.RailStart"/> nach dem Antritt).</summary>
    public static IEnumerable<CollisionShape3D> StairShapes(BuildRamp ramp)
    {
        yield return RampShape(ramp);
        if (ramp.RailHeight <= 0f || ramp.RailThickness <= 0f) yield break;
        foreach (var side in new[] { -1f, 1f })
            yield return Slab("StairRail", ramp, side * (ramp.Width + ramp.RailThickness) / 2f, ramp.RailHeight, ramp.RailThickness, ramp.RailHeight / 2f, 0f, ramp.RailStart);
    }

    /// <summary>
    /// Quader entlang der Lauflinie (Antritt im Ursprung, Lauf nach −Z, Hoehe +Y). <paramref name="lift"/> verschiebt ihn senkrecht
    /// zur Lauflinie (negativ = Oberseite liegt auf der Linie), <paramref name="leadIn"/> verlaengert ihn vor den Antritt,
    /// <paramref name="start"/> laesst ihn erst so weit nach dem Antritt beginnen.
    /// </summary>
    private static CollisionShape3D Slab(string name, BuildRamp ramp, float sideOffset, float height, float width, float lift, float leadIn, float start)
    {
        var top = new Vector3(0, ramp.Rise + ramp.TopExtra, -ramp.Run);
        var bottom = start > 0f ? top * (start / ramp.Run) : new Vector3(0, 0, leadIn);
        var along = top - bottom;
        // Drehung um X: die lokale −Z-Achse des Quaders zeigt die Lauflinie hinauf.
        var basis = new Basis(Vector3.Right, Mathf.Atan2(along.Y, -along.Z));
        var center = (bottom + top) / 2f + basis.Y * lift + Vector3.Right * sideOffset;
        return new CollisionShape3D
        {
            Name = name,
            Shape = new BoxShape3D { Size = new Vector3(width, height, along.Length()) },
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
