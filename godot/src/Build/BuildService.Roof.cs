using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>Satteldach aus Feldern (<see cref="RoofForm"/>): Form nach jeder Aenderung neu bestimmen, Giebel in der Farbe der Wand darunter, Vorschau.</summary>
public partial class BuildService
{
    private RoofForm.Cell? _ghostRoof;

    private void RebuildRoofs(Tuning t)
    {
        var cells = RoofForm.Choose(GameData.Db, t, Grid, _pieces.Values);
        foreach (var (uid, cell) in cells)
            if (_nodes.TryGetValue(uid, out var node)) node.SetRoof(cell);
        if (cells.Count > 0 && CmdArgs.Has("list-corners"))
            GD.Print($"[Bau] Satteldach: {cells.Count} Felder, {cells.Values.Count(c => c.Ridge || c.Cap)} mit First, {cells.Values.Count(c => c.Left || c.Right)} mit Giebel, {cells.Values.Count(c => c.IntoLeft + c.IntoRight > 0)} mit Kehle, Hoehe {cells.Values.Max(c => c.Lift) + 1} Stufen");
    }

    /// <summary>Jedes Giebelfeld bekommt die Farbe der Wand, auf der es steht.</summary>
    private void ShareGables(Tuning t)
    {
        Dictionary<(int, int, int), Placed>? crowns = null;
        foreach (var node in _nodes.Values)
        {
            if (node.Roof is not { } cell || (!cell.Left && !cell.Right)) continue;
            crowns ??= Crowns(t);
            var key = Grid.Key(node.Data.Pos);
            var (rx, rz) = BuildGrid.Forward(Mathf.PosMod(cell.Quarter - 1, 4));
            Placed? At(int s) => crowns.TryGetValue((key.X2 + s * rx, key.Z2 + s * rz, key.H), out var wall) ? wall : null;
            node.SetGables(At(-1), At(1));
        }
    }

    /// <summary>Waende nach Kante und Hoehe ihrer Krone.</summary>
    private Dictionary<(int, int, int), Placed> Crowns(Tuning t)
    {
        var crowns = new Dictionary<(int, int, int), Placed>();
        foreach (var piece in _pieces.Values)
        {
            if (!GameData.Db.PartById.TryGetValue(piece.Id, out var part) || part.Slot != BuildCatalog.SlotWall) continue;
            var key = Grid.Key(piece.Pos);
            crowns[(key.X2, key.Z2, Grid.HeightIndex(piece.Pos.Y + BuildRules.WallHeight(t, part) + t.F("build.place.floor_thickness_m")))] = piece;
        }
        return crowns;
    }

    /// <summary>Vorschau eines Dachfelds in der Form, die es zwischen seinen Nachbarn bekommt.</summary>
    private void ShowGhostRoof(BuildEntry entry, Vector3 pos, float yaw)
    {
        if (entry.Kind != BuildKind.Part || !RoofForm.Is(GameData.Db.PartById[entry.Id])) return;
        var t = GameData.Tuning;
        var cell = RoofForm.Choose(GameData.Db, t, Grid, _pieces.Values.Where(p => p.Uid != _movedUid && Grid.Key(p.Pos) != Grid.Key(pos)).Append(new Placed(0, entry.Id, pos, yaw))).GetValueOrDefault(0, RoofForm.Single());
        cell = cell with { Quarter = Mathf.PosMod(cell.Quarter - BuildGrid.Quarter(yaw), 4) }; // die Vorschau dreht sich mit yaw
        if (_ghostRoof == cell) return;
        _ghostRoof = cell;
        foreach (var child in _ghost!.GetChildren()) child.QueueFree();
        _ghost.AddChild(BuildVisual.Roof(t, cell, Basis.Identity, _ghostMaterial));
    }
}
