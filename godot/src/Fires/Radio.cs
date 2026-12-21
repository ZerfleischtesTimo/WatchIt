using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.Fires;

/// <summary>Funkgeraet: Halten meldet den aeltesten markierten Brand. Vorlaeufig ein Quader am Boden beim Turm.</summary>
public partial class Radio : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private FireSystem _owner = null!;

    public string PromptText => Tr("HUD_REPORT_FIRE");
    public float HoldTimeS => GameData.Tuning.F("report.report_time_s_without_firefinder");
    public bool Available => true;
    public void Interact() => _owner.RequestReport();

    public void Setup(FireSystem owner, Vector3 size, Color color, string model)
    {
        _owner = owner;
        Name = "FieldRadio";
        CollisionLayer = WorldLayer | Interactor.InteractLayer;
        CollisionMask = 0;
        var up = Vector3.Up * (size.Y / 2f);
        AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = up });
        AddChild(World.ModelLib.Visual(model, size, color, 0.8f));
    }
}
