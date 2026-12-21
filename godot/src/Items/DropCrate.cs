using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Items;

/// <summary>
/// Abwurfkiste der Lieferung: steht nur da, solange etwas drin liegt. Halten oeffnet sie; was wer bekommt,
/// entscheidet der Host (<see cref="OrderService"/>).
/// </summary>
public partial class DropCrate : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private OrderService _owner = null!;
    private CollisionShape3D _shape = null!;
    private Vector3 _size;
    private bool _active;

    public string PromptText => Tr("ORDER_DROP_PROMPT");
    public float HoldTimeS => GameData.Tuning.F("orders.drop_hold_time_s");
    public bool Available => _active;
    public void Interact() => _owner.RequestOpen();

    /// <summary>Mitte der Kiste: Zielpunkt fuer Reichweite und Test-Bot.</summary>
    public Vector3 AimPoint => GlobalPosition + Vector3.Up * (_size.Y / 2f);
    /// <summary>Halbe Diagonale der Grundflaeche: so weit kann die getroffene Flaeche von der Mitte weg sein.</summary>
    public float Reach => new Vector2(_size.X, _size.Z).Length() / 2f;

    public void Setup(OrderService owner, Vector3 size, Color color, string model)
    {
        _owner = owner;
        _size = size;
        Name = "DropCrate";
        CollisionMask = 0;
        _shape = new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = Vector3.Up * (size.Y / 2f) };
        AddChild(_shape);
        AddChild(ModelLib.Visual(model, size, color));
        SetActive(false);
    }

    /// <summary>Sichtbar, im Weg und bedienbar, oder ganz weg.</summary>
    public void SetActive(bool active)
    {
        _active = active;
        Visible = active;
        CollisionLayer = active ? WorldLayer | Interactor.InteractLayer : 0;
        _shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, !active);
    }
}
