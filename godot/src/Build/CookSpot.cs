using Godot;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Interaktionskoerper der Kochstelle ueber dem Lagerfeuer (das Feuer selbst zeichnet <see cref="World.Camp"/>): nur Ziel fuer den
/// Blickstrahl, steht nicht im Weg. Frei oeffnet die Interaktionstaste die Kochliste, belegt zeigt der Hinweis den Stand
/// bzw. nimmt man das fertige Gericht. Zustand kommt vom Host (<see cref="CraftService"/>).
/// </summary>
public partial class CookSpot : StaticBody3D, IInteractable
{
    private CraftService _owner = null!;
    private Vector3 _size;

    public string PromptText => _owner.CookPrompt() is { Length: > 0 } cooking ? cooking : Tr("COOK_PROMPT");
    public float HoldTimeS => 0f;
    public bool Available => true;

    public void Interact()
    {
        if (_owner.CookState != CraftService.CookPhase.Idle) _owner.InteractCooking();
        else _owner.OpenFireMenu();
    }

    /// <summary>Mitte des Koerpers: Zielpunkt fuer Reichweite und Test-Bot.</summary>
    public Vector3 AimPoint => GlobalPosition + Vector3.Up * (_size.Y / 2f);
    /// <summary>Halbe Diagonale der Grundflaeche: so weit kann die getroffene Flaeche von der Mitte weg sein.</summary>
    public float Reach => new Vector2(_size.X, _size.Z).Length() / 2f;

    public void Setup(CraftService owner, Vector3 size)
    {
        _owner = owner;
        _size = size;
        Name = "CookSpot";
        CollisionMask = 0;
        CollisionLayer = Interactor.InteractLayer;
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = Vector3.Up * (size.Y / 2f) });
    }
}
