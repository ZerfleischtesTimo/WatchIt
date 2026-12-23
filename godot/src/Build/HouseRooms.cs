using System;
using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Findet geschlossene Raeume in selbst gebauten Haeusern: zusammenhaengende Bodenfelder ohne Wand dazwischen, rundum (fast) mit Waenden
/// und oben gedeckt. Reine Funktion; <see cref="BuildService"/> legt in jeden Raum eine Lichtsonde, die das blaue Himmelslicht durch warmes ersetzt.
/// </summary>
public static class HouseRooms
{
    /// <summary>Rechteck aus Feldern (einschliesslich) auf einer Hoehenstufe.</summary>
    public readonly record struct Box(int MinX, int MinZ, int MaxX, int MaxZ, int H);

    /// <param name="closed">Anteil der Aussenkanten, an denen eine Wand stehen muss, und der Felder, die gedeckt sein muessen.</param>
    public static List<Box> Find(GameDb db, BuildGrid g, IEnumerable<Placed> pieces, float closed, Func<Vector3, bool> covered)
    {
        var floors = new HashSet<(int X, int Z, int H)>();
        var walls = new HashSet<(int, int, int)>();
        foreach (var piece in pieces)
        {
            if (piece.Tag.Length > 0 || !db.PartById.TryGetValue(piece.Id, out var part)) continue; // der Turm hat seine eigene Sonde
            var (x2, z2, h) = g.Key(piece.Pos);
            if (part.Slot == BuildCatalog.SlotWall) walls.Add((x2, z2, h));
            else if (BuildCatalog.FloorLike(part.Slot) && BuildGrid.IsCell(x2, z2)) floors.Add((x2 / 2, z2 / 2, h));
        }
        var rooms = new List<Box>();
        var seen = new HashSet<(int, int, int)>();
        foreach (var start in floors.OrderBy(f => f.H).ThenBy(f => f.X).ThenBy(f => f.Z))
        {
            if (!seen.Add(start)) continue;
            var (cells, edges, walled) = (new List<(int X, int Z, int H)> { start }, 0, 0);
            for (var i = 0; i < cells.Count; i++)
            {
                var (x, z, h) = cells[i];
                foreach (var (dx, dz) in new[] { (0, -1), (-1, 0), (0, 1), (1, 0) })
                {
                    var wall = walls.Contains((2 * x + dx, 2 * z + dz, h));
                    var next = (x + dx, z + dz, h);
                    if (!wall && floors.Contains(next))
                    {
                        if (seen.Add(next)) cells.Add(next);
                        continue;
                    }
                    edges++;
                    if (wall) walled++;
                }
            }
            if (walled < edges * closed || cells.Count(c => covered(g.World(2 * c.X, 2 * c.Z, c.H))) < cells.Count * closed) continue;
            var left = cells.ToHashSet();
            foreach (var (x, z, h) in cells.OrderBy(c => c.X).ThenBy(c => c.Z).ToList())
            {
                if (!left.Contains((x, z, h))) continue;
                var (maxX, maxZ) = (x, z);
                while (left.Contains((x, maxZ + 1, h))) maxZ++;
                while (Enumerable.Range(z, maxZ - z + 1).All(k => left.Contains((maxX + 1, k, h)))) maxX++;
                for (var i = x; i <= maxX; i++) for (var k = z; k <= maxZ; k++) left.Remove((i, k, h));
                rooms.Add(new Box(x, z, maxX, maxZ, h));
            }
        }
        return rooms;
    }
}
