using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>Eine Sammelstelle (Asthaufen, lose Steine …). Darstellung vorlaeufig als Quader, Zustand kommt vom Host.</summary>
public partial class ResourceNode : StaticBody3D, IInteractable, IToolUser
{
    public int Index { get; private set; }
    public ResourceNodeDef Def { get; private set; } = null!;
    public bool Depleted { get; private set; }
    /// <summary>Host: Tag, an dem die Stelle geleert wurde.</summary>
    public int DepletedDay { get; set; }

    private ResourceNodes _owner = null!;
    private CollisionShape3D _shape = null!;
    private Node3D _mesh = null!;

    /// <summary>Name der Stelle; braucht sie ein Werkzeug, das man nicht in der Hand hat, steht es dahinter.</summary>
    public string PromptText
    {
        get
        {
            var name = Tr($"WORLD_{Def.Id}".ToUpperInvariant());
            if (Def.Tool is null || _owner.LocalToolFits(Def)) return name;
            return string.Format(Tr("HUD_NEEDS_TOOL"), name, Tr($"EQUIPMENT_{Def.Tool}".ToUpperInvariant()));
        }
    }
    public float HoldTimeS => Def.TimeS;
    public string? ToolId => Def.Tool is null ? null : _owner.LocalBestTool(Def);
    public bool Available => !Depleted;
    public void Interact() => _owner.RequestGather(Index);

    public void Setup(ResourceNodes owner, int index, ResourceNodeDef def, Vector3 size, Color color, string model)
    {
        _owner = owner;
        Index = index;
        Def = def;
        Name = $"{def.Id}_{index}";
        CollisionLayer = Interactor.InteractLayer;
        CollisionMask = 0;
        var up = Vector3.Up * (size.Y / 2f);
        _shape = new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = up };
        _mesh = ModelLib.Visual(model, size, color);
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
