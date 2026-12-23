using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Items;

/// <summary>
/// Die Lagerkiste am Turm: steht im Weg und ist bedienbar («Einlagern»). Zeigt das volle Modell, sobald etwas
/// im Lager liegt. Der Bestand selbst gehoert dem <see cref="Stockpile"/>.
/// </summary>
public partial class StorageCrate : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private Stockpile _owner = null!;
    private Node3D _empty = null!;
    private Node3D _full = null!;
    private Vector3 _size;

    public string PromptText => Tr("STORAGE_DEPOSIT");
    public float HoldTimeS => 0f;
    public bool Available => true;
    public void Interact() => _owner.RequestDeposit();

    /// <summary>Mitte der Kiste: Zielpunkt fuer Reichweite und Test-Bot.</summary>
    public Vector3 AimPoint => GlobalPosition + Vector3.Up * (_size.Y / 2f);
    /// <summary>So weit kann die getroffene Flaeche von der Mitte weg sein: halbe Diagonale der Kiste, dazu der Schuppen darum (<c>storage.shed_reach_m</c>).</summary>
    public float Reach => Mathf.Max(new Vector2(_size.X, _size.Z).Length() / 2f, GameData.Tuning.F("storage.shed_reach_m"));

    public void Setup(Stockpile owner, string furnitureId, Vector3 size, Color color, string model, string modelFull)
    {
        _owner = owner;
        _size = size;
        Name = furnitureId;
        CollisionLayer = WorldLayer | Interactor.InteractLayer;
        CollisionMask = 0;
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = Vector3.Up * (size.Y / 2f) });
        _empty = ModelLib.Visual(model, size, color);
        // Platzhalter fuer «voll»: derselbe Quader, etwas heller.
        _full = ModelLib.Visual(modelFull, size, color.Lightened(0.25f));
        _full.Visible = false;
        AddChild(_empty);
        AddChild(_full);
    }

    public void SetFilled(bool filled)
    {
        _empty.Visible = !filled;
        _full.Visible = filled;
    }
}
