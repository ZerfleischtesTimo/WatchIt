using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Items;

/// <summary>
/// Anschlagbrett beim Turm: die Interaktionstaste oeffnet die Bestell-Liste (<see cref="OrderService"/>).
/// Die Liste selbst zeichnet das HUD; bestellt wird beim Host.
/// </summary>
public partial class NoticeBoard : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private OrderService _owner = null!;
    private Vector3 _size;

    public string PromptText => Tr("ORDER_BOARD_PROMPT");
    public float HoldTimeS => 0f;
    public bool Available => true;
    public void Interact() => _owner.OpenMenu();

    /// <summary>Mitte der Tafel: Zielpunkt fuer Reichweite und Test-Bot.</summary>
    public Vector3 AimPoint => GlobalPosition + Vector3.Up * (_size.Y / 2f);
    /// <summary>Halbe Breite: so weit kann die getroffene Flaeche von der Mitte weg sein.</summary>
    public float Reach => new Vector2(_size.X, _size.Z).Length() / 2f;

    public void Setup(OrderService owner, Vector3 size, Color color, string model)
    {
        _owner = owner;
        _size = size;
        Name = "NoticeBoard";
        CollisionLayer = WorldLayer | Interactor.InteractLayer;
        CollisionMask = 0;
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = Vector3.Up * (size.Y / 2f) });
        AddChild(ModelLib.Visual(model, size, color));
    }
}
