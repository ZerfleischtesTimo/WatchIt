using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.Player;
using SmokeSpotters.World;

namespace SmokeSpotters.Items;

/// <summary>Koerper des Schuppens: Man lagert ueberall daran ein, nicht nur an der Kiste darin.</summary>
public partial class StoreShed : StaticBody3D, IInteractable
{
    public string PromptText => Tr("STORAGE_DEPOSIT");
    public float HoldTimeS => 0f;
    public bool Available => Stockpile.Current is not null;
    public void Interact() => Stockpile.Current?.RequestDeposit();

    /// <summary>Unsichtbarer Quader ueber die offene Front, nur fuer den Blickstrahl: Sonst zielt man zwischen den Pfosten hindurch.</summary>
    public static StoreShed Front(Tuning t)
    {
        var size = t.FArr("storage.shed_size_m");
        var front = new StoreShed { Name = "Front", CollisionLayer = Interactor.InteractLayer, CollisionMask = 0 };
        front.AddChild(new CollisionShape3D { Shape = new BoxShape3D { Size = new Vector3(size[0], size[1], size[2]) }, Position = Vector3.Up * (size[1] / 2f) });
        return front;
    }
}

/// <summary>
/// Zeigt den Lagerbestand als Stapel im Schuppen am Turm (<c>tuning.storage.piles</c>): je angefangene <c>per</c> Stueck eines Materials
/// ein Stapel mehr. Reine Darstellung auf jedem Peer, der Bestand gehoert dem <see cref="Stockpile"/>.
/// </summary>
public partial class StockPiles : Node3D
{
    private sealed record Pile(string Material, string Model, int Per, float[][] Places, List<Node3D> Shown);

    private readonly List<Pile> _piles = new();
    private Stockpile? _stock;

    public override void _Ready()
    {
        var t = GameData.Tuning;
        for (var i = 0; i < t.Count("storage.piles"); i++)
        {
            var p = $"storage.piles.{i}";
            var places = Enumerable.Range(0, t.Count($"{p}.at")).Select(k => t.FArr($"{p}.at.{k}")).ToArray();
            _piles.Add(new Pile(t.S($"{p}.material"), t.S($"{p}.model"), t.I($"{p}.per"), places, new List<Node3D>()));
        }
        Callable.From(Hook).CallDeferred(); // das Lager ist evtl. erst nach diesem Knoten bereit
    }

    public override void _ExitTree()
    {
        if (_stock is not null && IsInstanceValid(_stock)) _stock.Changed -= Refresh;
        _stock = null;
    }

    /// <summary>So viele Stapel stehen da: einer je angefangene <paramref name="per"/> Stueck, hoechstens <paramref name="places"/>.</summary>
    public static int ShownCount(int have, int per, int places) => have <= 0 ? 0 : Math.Min((have + per - 1) / per, places);

    private void Hook()
    {
        if (!IsInsideTree() || Stockpile.Current is not { } stock) return;
        _stock = stock;
        stock.Changed += Refresh;
        Refresh();
    }

    private void Refresh()
    {
        if (_stock is null) return;
        foreach (var pile in _piles)
        {
            var want = ShownCount(_stock.Stock.GetValueOrDefault(pile.Material), pile.Per, pile.Places.Length);
            for (var k = pile.Shown.Count; k < want; k++)
            {
                var at = pile.Places[k];
                var node = ModelLib.Visual(pile.Model, new Vector3(0.4f, 0.2f, 0.4f), new Color(0.5f, 0.4f, 0.3f));
                (node.Position, node.Rotation) = (new Vector3(at[0], at[1], at[2]), new Vector3(0, Mathf.DegToRad(at[3]), 0));
                AddChild(node);
                pile.Shown.Add(node);
            }
            for (var k = 0; k < pile.Shown.Count; k++) pile.Shown[k].Visible = k < want;
        }
    }
}
