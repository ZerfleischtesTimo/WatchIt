using Godot;
using SmokeSpotters.Player;

namespace SmokeSpotters.World;

/// <summary>Ein Bett zum Schlafen. Darstellung vorlaeufig als Quader in der Grundflaeche des Moebels.</summary>
public partial class Bed : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private SleepService _owner = null!;
    private string _nameKey = "";

    public string PromptText => _owner.LocalSleeping ? Tr("BED_WAKE") : string.Format(Tr("BED_SLEEP"), Tr(_nameKey));
    public float HoldTimeS => 0f;
    public bool Available => true;
    public void Interact() => _owner.RequestToggle();

    public void Setup(SleepService owner, string furnitureId, Vector3 size, Color color)
    {
        _owner = owner;
        _nameKey = $"FURNITURE_{furnitureId}".ToUpperInvariant();
        Name = furnitureId;
        // Das Bett steht im Weg (Welt) und ist bedienbar (Interaktion).
        CollisionLayer = WorldLayer | Interactor.InteractLayer;
        CollisionMask = 0;
        var up = Vector3.Up * (size.Y / 2f);
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = up });
        AddChild(new MeshInstance3D
        {
            Mesh = new BoxMesh { Size = size },
            Position = up,
            MaterialOverride = new StandardMaterial3D { AlbedoColor = color, Roughness = 0.9f },
        });
    }
}
