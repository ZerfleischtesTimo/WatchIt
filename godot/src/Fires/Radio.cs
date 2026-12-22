using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;

namespace SmokeSpotters.Fires;

/// <summary>Funkgeraet: Halten meldet den aeltesten markierten Brand, sonst im Morgenfenster die Morgenmeldung. Vorlaeufig ein Quader am Boden beim Turm.</summary>
public partial class Radio : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private FireSystem _owner = null!;

    /// <summary>Rangfolge: Brand melden vor Morgenmeldung; ohne beides bleibt es beim Melden (der Host sagt dann, was fehlt).</summary>
    private bool Checkin =>
        DutyService.Current is { CheckinAvailable: true } && !System.Linq.Enumerable.Any(_owner.Fires, f => f.Marked && !f.Reported);

    public string PromptText => Tr(Checkin ? "RADIO_CHECKIN" : FireSystem.HasFirefinder ? "HUD_REPORT_FIRE_FINDER" : "HUD_REPORT_FIRE");
    public float HoldTimeS => Checkin ? GameData.Tuning.F("report.checkin_time_s") : FireRules.ReportHoldS(GameData.Tuning, FireSystem.HasFirefinder);
    public bool Available => true;

    public void Interact()
    {
        if (Checkin) DutyService.Current!.RequestCheckin();
        else _owner.RequestReport();
    }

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
