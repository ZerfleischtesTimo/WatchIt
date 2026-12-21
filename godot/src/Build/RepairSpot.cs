using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;

namespace SmokeSpotters.Build;

/// <summary>
/// Eine Reparaturstelle am Turm: unsichtbarer Quader um das kaputte Teil, bedienbar mit dem Blickstrahl.
/// Der Quader steht nicht im Weg (nur Interaktions-Layer) und ragt ueber die Turm-Geometrie hinaus,
/// damit der Blickstrahl ihn vor dem Turm trifft. Zustand kommt vom Host (<see cref="TowerRepair"/>).
/// </summary>
public partial class RepairSpot : StaticBody3D, IInteractable, IToolUser
{
    public int Index { get; private set; }
    public RepairSpotDef Def { get; private set; } = null!;
    public IReadOnlyDictionary<string, int> Cost { get; private set; } = null!;
    public bool Done { get; private set; }

    private TowerRepair _owner = null!;
    private CollisionShape3D _shape = null!;

    public string PromptText => string.Format(Tr("HUD_REPAIR_PROMPT"), Tr(Def.Label), CostText());
    public float HoldTimeS => GameData.Tuning.F("repair.hold_time_s");
    public bool Available => !Done;
    public string? ToolId => "hammer";
    public void Interact() => _owner.RequestRepair(Index);

    public void Setup(TowerRepair owner, int index, RepairSpotDef def, IReadOnlyDictionary<string, int> cost)
    {
        _owner = owner;
        Index = index;
        Def = def;
        Cost = cost;
        Name = def.Id;
        CollisionLayer = Interactor.InteractLayer;
        CollisionMask = 0;
        _shape = new CollisionShape3D { Shape = new BoxShape3D { Size = def.BoxSize } };
        AddChild(_shape);
    }

    public void SetDone(bool done)
    {
        Done = done;
        _shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, done);
    }

    /// <summary>«4 Bretter, 2 Kleinteile», in der Reihenfolge der Bauteilkosten.</summary>
    private string CostText() =>
        string.Join(", ", Cost.Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}"));
}
