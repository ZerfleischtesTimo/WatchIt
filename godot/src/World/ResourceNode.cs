using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>Eine Sammelstelle (Asthaufen, lose Steine …). Darstellung vorlaeufig als Quader, Zustand kommt vom Host.</summary>
public partial class ResourceNode : StaticBody3D, IInteractable
{
    public int Index { get; private set; }
    public ResourceNodeDef Def { get; private set; } = null!;
    public bool Depleted { get; private set; }
    /// <summary>Host: Tag, an dem die Stelle geleert wurde.</summary>
    public int DepletedDay { get; set; }

    private ResourceNodes _owner = null!;
    private CollisionShape3D _shape = null!;
    private MeshInstance3D _mesh = null!;

    public string PromptText => Tr($"WORLD_{Def.Id}".ToUpperInvariant());
    public float HoldTimeS => Def.TimeS;
    public bool Available => !Depleted;
    public void Interact() => _owner.RequestGather(Index);

    public void Setup(ResourceNodes owner, int index, ResourceNodeDef def, Vector3 size, Color color)
    {
        _owner = owner;
        Index = index;
        Def = def;
        Name = $"{def.Id}_{index}";
        CollisionLayer = Interactor.InteractLayer;
        CollisionMask = 0;
        var up = Vector3.Up * (size.Y / 2f);
        _shape = new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = up };
        _mesh = new MeshInstance3D
        {
            Mesh = new BoxMesh { Size = size },
            Position = up,
            MaterialOverride = new StandardMaterial3D { AlbedoColor = color, Roughness = 0.9f },
        };
        AddChild(_shape);
        AddChild(_mesh);
    }

    public void SetDepleted(bool depleted)
    {
        Depleted = depleted;
        _mesh.Visible = !depleted;
        _shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, depleted);
    }
}
