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

    /// <summary>Stand des Hauses, das einem Raum am naechsten ist: Wandkanten und gedeckte Felder, je mit dem noetigen Wert.</summary>
    public readonly record struct Progress(int Walls, int WallsNeeded, int Covered, int CoverNeeded);

    /// <summary>Bodenfelder, die ohne Wand dazwischen zusammenhaengen, mit Zahl der Aussenkanten und der Waende darauf.</summary>
    private sealed record Patch(List<(int X, int Z, int H)> Cells, int Edges, int Walled);

    /// <param name="closed">Anteil der Aussenkanten, an denen eine Wand stehen muss, und der Felder, die gedeckt sein muessen.</param>
    public static List<Box> Find(GameDb db, BuildGrid g, IEnumerable<Placed> pieces, float closed, Func<Vector3, bool> covered)
    {
        var rooms = new List<Box>();
        foreach (var (cells, edges, walled) in Patches(db, g, pieces))
        {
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

    /// <summary>Was dem Haus mit den meisten Waenden noch fehlt; null = auf keinem eigenen Boden steht eine Wand.</summary>
    public static Progress? Best(GameDb db, BuildGrid g, IEnumerable<Placed> pieces, float closed, Func<Vector3, bool> covered)
    {
        var best = Patches(db, g, pieces).Where(p => p.Walled > 0).OrderByDescending(p => Math.Min(1f, p.Walled / (p.Edges * closed))).ThenByDescending(p => p.Walled).FirstOrDefault();
        if (best is null) return null;
        var (walls, cells) = (Mathf.CeilToInt(best.Edges * closed - 0.001f), Mathf.CeilToInt(best.Cells.Count * closed - 0.001f));
        return new Progress(Math.Min(best.Walled, walls), walls, Math.Min(best.Cells.Count(c => covered(g.World(2 * c.X, 2 * c.Z, c.H))), cells), cells);
    }

    private static IEnumerable<Patch> Patches(GameDb db, BuildGrid g, IEnumerable<Placed> pieces)
    {
        var floors = new HashSet<(int X, int Z, int H)>();
        var walls = new HashSet<(int, int, int)>();
        foreach (var piece in pieces)
        {
            if (piece.Tag.Length > 0 || !db.PartById.TryGetValue(piece.Id, out var part)) continue; // der Turm hat seine eigene Sonde
            var (x2, z2, h) = g.Key(piece.Pos);
            if (part.Slot == BuildCatalog.SlotWall) { if (!BuildCatalog.OpenWork(part.Opening)) walls.Add((x2, z2, h)); }
            else if (BuildCatalog.FloorLike(part.Slot) && BuildGrid.IsCell(x2, z2)) floors.Add((x2 / 2, z2 / 2, h));
        }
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
            yield return new Patch(cells, edges, walled);
        }
    }
}
