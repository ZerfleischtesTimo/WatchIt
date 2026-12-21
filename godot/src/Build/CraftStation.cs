using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Items;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>
/// Eine Station des Werkplatzes in der Welt, in zwei Gestalten am selben Ort: als Hinweis (Latten-Buendel, «Saegebock aufstellen · 6 Holz»,
/// steht nicht im Weg) und aufgestellt. Aufgestellt mit einem Rezept: «Saegen: 2 Holz → 1 Brett», Haltezeit = Rezeptdauer (Saegebock);
/// mit mehreren Rezepten oeffnet die Interaktionstaste die Liste (Werkbank).
/// Zwei getrennte Koerper, damit nach dem Aufstellen ein neues Ziel im Fadenkreuz liegt. Zustand kommt vom Host (<see cref="CraftService"/>).
/// </summary>
public partial class CraftStation : StaticBody3D, IInteractable
{
    private const uint WorldLayer = 1;

    private CraftService _owner = null!;
    private CraftService.Bench _bench = null!;
    private CollisionShape3D _shape = null!;
    private Vector3 _size;
    private bool _marker, _active, _solid = true;

    private CraftingDef? Recipe => _bench.Recipes.FirstOrDefault();

    public string PromptText => _marker
        ? string.Format(Tr("CRAFT_SETUP"), Tr($"FURNITURE_{_bench.Id}".ToUpperInvariant()), List(_bench.SetupCost))
        : _bench.Always && _owner.CookPrompt() is { Length: > 0 } cooking
            ? cooking
        : _bench.HasMenu
            ? Tr(_bench.Always ? "COOK_PROMPT" : "CRAFT_BENCH_PROMPT")
            : Recipe is { } r
                ? string.Format(Tr("CRAFT_PROMPT"), Tr($"CRAFT_{r.Id}".ToUpperInvariant()), List(r.Inputs), List(r.Outputs))
                : "";
    public float HoldTimeS => _marker ? GameData.Tuning.F("craft.setup_hold_time_s") : _bench.HasMenu ? 0f : Recipe?.TimeS ?? 0f;
    public bool Available => _active && (_marker || Recipe is not null);

    public void Interact()
    {
        if (_marker) _owner.RequestSetup(_bench.Index);
        else if (_bench.Always && _owner.CookState != CraftService.CookPhase.Idle) _owner.InteractCooking();
        else if (_bench.HasMenu) _owner.OpenMenu(_bench.Index);
        else if (Recipe is { } r) _owner.RequestCraft(r.Id);
    }

    /// <summary>Mitte des Koerpers: Zielpunkt fuer Reichweite und Test-Bot.</summary>
    public Vector3 AimPoint => GlobalPosition + Vector3.Up * (_size.Y / 2f);
    /// <summary>Halbe Diagonale der Grundflaeche: so weit kann die getroffene Flaeche von der Mitte weg sein.</summary>
    public float Reach => new Vector2(_size.X, _size.Z).Length() / 2f;

    /// <param name="model">Leer = kein eigenes Bild (Kochstelle: das Lagerfeuer zeichnet <see cref="Camp"/>).</param>
    /// <param name="solid">Falsch = nur Ziel fuer den Blickstrahl, steht nicht im Weg.</param>
    public void Setup(CraftService owner, CraftService.Bench bench, bool marker, Vector3 size, Color color, string model, bool solid = true)
    {
        _solid = solid;
        _owner = owner;
        _bench = bench;
        _marker = marker;
        _size = size;
        // Der Saegebock behaelt seine alten Knotennamen, weitere Stationen tragen ihr Moebel im Namen.
        Name = (marker ? "Marker" : "Station") + (bench.Index == 0 ? "" : "_" + bench.Id);
        CollisionMask = 0;
        _shape = new CollisionShape3D { Shape = new BoxShape3D { Size = size }, Position = Vector3.Up * (size.Y / 2f) };
        AddChild(_shape);
        if (model.Length > 0) AddChild(ModelLib.Visual(model, size, color));
    }

    /// <summary>Sichtbar und bedienbar oder ganz weg. Der Hinweis steht nie im Weg, die Station schon.</summary>
    public void SetActive(bool active)
    {
        _active = active;
        Visible = active;
        CollisionLayer = !active ? 0 : _marker || !_solid ? Interactor.InteractLayer : WorldLayer | Interactor.InteractLayer;
        _shape.SetDeferred(CollisionShape3D.PropertyName.Disabled, !active);
    }

    /// <summary>«2 Holz», «4 Bretter, 2 Kleinteile».</summary>
    private string List(IReadOnlyDictionary<string, int> items) =>
        string.Join(", ", items.Select(kv => $"{kv.Value} {Tr(Inventory.Info(GameData.Db, kv.Key).NameKey)}"));
}
