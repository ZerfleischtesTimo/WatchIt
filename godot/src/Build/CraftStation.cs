using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Der Werkplatz in der Welt, in zwei Gestalten am selben Ort: als Hinweis (Latten-Buendel, «Saegebock aufstellen · 6 Holz»,
/// steht nicht im Weg) und als aufgestellter Saegebock («Saegen: 2 Holz → 1 Brett», Haltezeit = Rezeptdauer).
/// Zwei getrennte Koerper, damit nach dem Aufstellen ein neues Ziel im Fadenkreuz liegt. Zustand kommt vom Host (<see cref="CraftService"/>).
/// </summary>
public partial class CraftStation : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private CraftService _owner = null!;
    private CollisionShape3D _shape = null!;
    private Vector3 _size;
    private bool _marker, _active;

    public string PromptText => _marker
        ? string.Format(Tr("CRAFT_SETUP"), Tr($"FURNITURE_{_owner.StationId}".ToUpperInvariant()), List(_owner.SetupCost))
        : _owner.Recipe is { } r
            ? string.Format(Tr("CRAFT_PROMPT"), Tr($"CRAFT_{r.Id}".ToUpperInvariant()), List(r.Inputs), List(r.Outputs))
            : "";
    public float HoldTimeS => _marker ? GameData.Tuning.F("craft.setup_hold_time_s") : _owner.Recipe?.TimeS ?? 0f;
    public bool Available => _active && (_marker || _owner.Recipe is not null);

    public void Interact()
    {
        if (_marker) _owner.RequestSetup();
        else if (_owner.Recipe is { } r) _owner.RequestCraft(r.Id);
    }

    /// <summary>Mitte des Koerpers: Zielpunkt fuer Reichweite und Test-Bot.</summary>
    public Vector3 AimPoint => GlobalPosition + Vector3.Up * (_size.Y / 2f);
    /// <summary>Halbe Diagonale der Grundflaeche: so weit kann die getroffene Flaeche von der Mitte weg sein.</summary>
    public float Reach => new Vector2(_size.X, _size.Z).Length() / 2f;

    public void Setup(CraftService owner, bool marker, Vector3 size, Color color, string model)
    {
        _owner = owner;
        _marker = marker;
        _size = size;
        Name = marker ? "Marker" : "Station";
        CollisionMask = 0;
        _shape = new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = Vector3.Up * (size.Y / 2f) };
        AddChild(_shape);
        AddChild(ModelLib.Visual(model, size, color));
    }

    /// <summary>Sichtbar und bedienbar oder ganz weg. Der Hinweis steht nie im Weg, der Saegebock schon.</summary>
    public void SetActive(bool active)
    {
        _active = active;
        Visible = active;
        CollisionLayer = !active ? 0 : _marker ? Interactor.InteractLayer : WorldLayer | Interactor.InteractLayer;
        _shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, !active);
    }

    /// <summary>«2 Holz», «4 Bretter, 2 Kleinteile».</summary>
    private string List(IReadOnlyDictionary<string, int> items) =>
        string.Join(", ", items.Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}"));
}
