using System.Linq;
using Godot;

namespace SmokeSpotters.World;

/// <summary>
/// Baut beim Start die Kollision fuer ein Turm-Modell: jedes Mesh als Trimesh.
/// <para>Im Spiel haengt das Skript am <b>Turmkern</b> (<c>scenes/tower/Tower_Ruin.tscn</c> → <c>Tower_Core_Ruin.glb</c>:
/// Stuetzgeruest mit Podesten, Kabinenpfosten, Dach, Antenne). Die Huelle (Boeden, Waende, Gelaender, Treppenlaeufe) sind
/// Startteile des Bausystems und bringen ihre Kollision selbst mit (<c>Build.BuiltPiece</c>, Treppe als Rampe mit Gelaender).
/// Nach einer Kern-Reparatur (Strebe, Dach) tauscht <c>Build.TowerRepair</c> Knoten und ruft <see cref="Rebuild"/>.</para>
/// <para>Fuer ganze Turmmodelle (<c>Tower_Restored.tscn</c> im Hauptmenue) gilt weiter: intakte Treppenlaeufe bekommen statt des
/// Trimesh eine Rampe mit Gelaender (Masse aus <c>stair_flight()</c> in <c>tools/blender/assets_style.py</c>).</para>
/// </summary>
public partial class TowerCollision : Node3D
{
    private const uint WorldLayer = 1;

    /// <summary>Mesh-Name der intakten Treppe. Varianten mit Suffix (Broken…) gelten als kaputt.</summary>
    [Export] public string IntactStairMesh = "SM_Bld_StairFlight";
    [Export] public float StairRun = 3.0f;
    /// <summary>Hoehe der Rampe am oberen Ende: Steigung 3.0 m plus Dielenstaerke.</summary>
    [Export] public float StairRise = 3.03f;
    /// <summary>Die Rampe beginnt so weit vor dem Antritt am Boden, damit kein Absatz entsteht.</summary>
    [Export] public float StairLeadIn = 0.3f;
    [Export] public float StairWidth = 0.9f;
    [Export] public float RampThickness = 0.12f;
    [Export] public float RailHeight = 1.0f;
    [Export] public float RailThickness = 0.06f;
    /// <summary>
    /// Das Gelaender beginnt erst so weit nach dem Antritt: Der schraege Quader ragt unten sonst rueckwaerts ins Podest
    /// und versperrt den Wechsel zum naechsten Lauf (User-Befund 21.12.2026).
    /// </summary>
    [Export] public float RailStart = 0.75f;

    public const string Group = "tower_core";
    /// <summary>Knoten im Kern: Dielenstreifen und Gelaender am Treppenloch der Kabine.</summary>
    public const string StairWellNode = "StairWell";
    private bool _stairWell = true;

    /// <summary>Einfassung des Treppenlochs zeigen? Weg, solange jemand Boeden in das Loch gelegt hat (dann steht die Treppe woanders).</summary>
    public bool StairWell
    {
        get => _stairWell;
        set
        {
            if (value == _stairWell) return;
            _stairWell = value;
            Rebuild();
        }
    }

    public override void _Ready()
    {
        AddToGroup(Group);
        Rebuild();
    }

    /// <summary>Baut die Kollision aus den aktuellen Meshes neu (nach einer Reparatur tauscht <c>TowerRepair</c> Knoten aus).</summary>
    public void Rebuild()
    {
        if (GetNodeOrNull("Collision") is { } old)
        {
            // Sofort aushaengen, damit der neue Koerper denselben Namen bekommt.
            RemoveChild(old);
            old.QueueFree();
        }
        var body = new StaticBody3D { Name = "Collision", CollisionLayer = WorldLayer, CollisionMask = 0 };
        AddChild(body);

        // Nach einem Tausch durch die Reparatur ist der Knoten neu: Sichtbarkeit jedes Mal setzen
        var well = FindChild(StairWellNode, true, false) as Node3D;
        if (well is not null) well.Visible = _stairWell;
        // Beine, Streben und Podeste unter der Kabine stehen im Regen
        if (IsInsideTree() && GetNodeOrNull<Node3D>("Points/CabinFloor") is { } cabin)
            foreach (var mesh in FindChildren("*", nameof(MeshInstance3D), true, false).Cast<MeshInstance3D>())
                if ((mesh.GlobalTransform * mesh.GetAabb()).End.Y < cabin.GlobalPosition.Y + 0.1f) WetSheen.Mark(mesh, WetSheen.Face.All);
        foreach (var mesh in FindChildren("*", nameof(MeshInstance3D), true, false).Cast<MeshInstance3D>())
        {
            if (mesh.Mesh is null || (!_stairWell && well is not null && (mesh == well || well.IsAncestorOf(mesh)))) continue;
            var local = mesh.Transform; // Lage im Turm; ohne Szenenbaum rechenbar (Selbsttest)
            for (var up = mesh.GetParent(); up is not null && up != this; up = up.GetParent()) if (up is Node3D frame) local = frame.Transform * local;
            // Godot stellt beim Import den Dateinamen voran (Tower_Ruin_SM_Bld_StairFlight).
            if (mesh.Mesh.ResourceName.EndsWith(IntactStairMesh))
            {
                // Rampe und Gelaender ersetzen das Trimesh: Die Vorderkanten der Stufen stehen sonst
                // ueber die Rampe hinaus und halten die Kapsel auf.
                body.AddChild(Slab("StairRamp", local, 0f, RampThickness, StairWidth, -RampThickness / 2f));
                foreach (var side in new[] { -1f, 1f })
                    body.AddChild(Slab("StairRail", local, side * (StairWidth + RailThickness) / 2f, RailHeight, RailThickness, RailHeight / 2f, RailStart));
            }
            else body.AddChild(new CollisionShape3D { Shape = mesh.Mesh.CreateTrimeshShape(), Transform = local });
        }
    }

    /// <summary>
    /// Quader entlang der Lauflinie im Koordinatensystem des Treppenlaufs (Lauf in +X, Hoehe in +Y, Pivot am Antritt).
    /// <paramref name="lift"/> verschiebt ihn senkrecht zur Lauflinie (negativ = Oberseite liegt auf der Linie).
    /// </summary>
    private CollisionShape3D Slab(string name, Transform3D flight, float sideOffset, float height, float width, float lift, float start = float.NaN)
    {
        var bottom = new Vector3(-StairLeadIn, 0, 0);
        var top = new Vector3(StairRun, StairRise, 0);
        if (!float.IsNaN(start)) bottom = top * (start / StairRun);
        var along = top - bottom;
        var basis = new Basis(Vector3.Back, Mathf.Atan2(along.Y, along.X));
        var center = (bottom + top) / 2f + basis.Y * lift + Vector3.Back * sideOffset;
        return new CollisionShape3D
        {
            Name = name,
            Shape = new BoxShape3D { Size = new Vector3(along.Length(), height, width) },
            Transform = flight * new Transform3D(basis, center),
        };
    }
}
