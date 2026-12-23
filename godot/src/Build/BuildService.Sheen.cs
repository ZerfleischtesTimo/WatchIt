using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;
using SmokeSpotters.World;

namespace SmokeSpotters.Build;

/// <summary>Welche Teile im Regen nass werden (<see cref="WetSheen"/>): Daecher obenauf, Aussenwaende und Tueren an der Vorderseite, Zaeune und Wege ringsum.</summary>
public partial class BuildService
{
    private void RebuildSheen()
    {
        var floors = new HashSet<(int X2, int Z2, int H)>();
        var covers = new List<(Vector3 Pos, float Half)>(); // Daecher und Decken: was darunter liegt, bleibt trocken
        foreach (var piece in _pieces.Values)
        {
            if (!GameData.Db.PartById.TryGetValue(piece.Id, out var part)) continue;
            var floor = BuildCatalog.FloorLike(part.Slot);
            if (floor) floors.Add(Grid.Key(piece.Pos));
            if (floor || part.Slot is BuildCatalog.SlotRoof or BuildCatalog.SlotRoofCabin) covers.Add((piece.Pos, (part.Footprint?.Max() ?? 1) * Grid.Cell / 2f));
        }
        foreach (var node in _nodes.Values)
            if (GameData.Db.PartById.TryGetValue(node.Data.Id, out var part)) WetSheen.Mark(node, SheenFace(part, node.Data, floors, covers));
    }

    /// <summary>Null = bleibt trocken. Eine Wand mit Boden vor der Vorderseite steht zwischen zwei Raeumen oder unter einer Veranda.</summary>
    private WetSheen.Face? SheenFace(BuildPartDef part, Placed piece, IReadOnlySet<(int X2, int Z2, int H)> floors, List<(Vector3 Pos, float Half)> covers)
    {
        if (part.Slot is BuildCatalog.SlotRoof or BuildCatalog.SlotRoofCabin or BuildCatalog.SlotRoofPatch) return WetSheen.Face.Top;
        if (part.Slot is BuildCatalog.SlotFence or BuildCatalog.SlotPath) return WetSheen.Face.All;
        if (BuildCatalog.FloorLike(part.Slot) || part.Slot is BuildCatalog.SlotStair or BuildCatalog.SlotRailing)
        {
            var head = piece.Pos.Y + Grid.Cell; // erst was ueber Kopf liegt, deckt
            if (covers.Any(c => c.Pos.Y > head && Mathf.Abs(c.Pos.X - piece.Pos.X) <= c.Half && Mathf.Abs(c.Pos.Z - piece.Pos.Z) <= c.Half)) return null;
            return part.Slot == BuildCatalog.SlotRailing ? WetSheen.Face.All : WetSheen.Face.Top;
        }
        if (part.Slot != BuildCatalog.SlotWall && !(part.Slot == BuildCatalog.SlotInsert && part.Fits == "door")) return null;
        var (x2, z2, h) = Grid.Key(piece.Pos);
        var front = new Basis(Vector3.Up, Mathf.DegToRad(piece.YawDeg)).Z;
        return floors.Contains((x2 + Mathf.RoundToInt(front.X), z2 + Mathf.RoundToInt(front.Z), h)) ? null : WetSheen.Face.Front;
    }
}
