using System.Collections.Generic;
using System.Linq;
using Godot;
using SmokeSpotters.Core;

namespace SmokeSpotters.Build;

/// <summary>
/// Verkleidung der Waende mit Oeffnung (Fenster, Tuer): Sie uebernehmen Bohlen, Schindeln oder Blech der naechsten Wand im selben
/// Wandzug (<c>buildparts.json cladding</c>), Modell <c>SM_Build_&lt;id&gt;_&lt;Verkleidung&gt;</c>. Reine Funktion der gesetzten Teile, jeder
/// Peer rechnet selbst; Regeln, Kosten und Kollision bleiben gleich.
/// </summary>
public static class WallCladding
{
    /// <summary>Verkleidung je Wand mit Oeffnung (Uid). Keine Nachbarwand mit eigener Verkleidung: fehlt in der Antwort (Bretter).</summary>
    public static Dictionary<int, string> Choose(GameDb db, BuildGrid g, IEnumerable<Placed> pieces)
    {
        var walls = new Dictionary<int, (Placed Piece, BuildPartDef Part, bool AlongZ, (int, int, int) A, (int, int, int) B)>();
        var at = new Dictionary<(int, int, int), List<int>>(); // Eckpunkt -> Waende, die dort enden
        foreach (var piece in pieces)
        {
            if (!db.PartById.TryGetValue(piece.Id, out var part) || part.Slot != BuildCatalog.SlotWall) continue;
            var (x2, z2, h) = g.Key(piece.Pos);
            if (!BuildGrid.IsEdge(x2, z2)) continue;
            var alongZ = (x2 & 1) != 0;
            var (a, b) = alongZ ? ((x2, z2 - 1, h), (x2, z2 + 1, h)) : ((x2 - 1, z2, h), (x2 + 1, z2, h));
            walls[piece.Uid] = (piece, part, alongZ, a, b);
            foreach (var v in new[] { a, b })
            {
                if (!at.TryGetValue(v, out var list)) at[v] = list = new();
                list.Add(piece.Uid);
            }
        }

        var found = new Dictionary<int, string>();
        foreach (var (uid, start) in walls)
        {
            if (start.Part.Opening is null || BuildCatalog.OpenWork(start.Part.Opening)) continue;
            var seen = new HashSet<int> { uid };
            var ring = new List<int> { uid };
            while (ring.Count > 0 && !found.ContainsKey(uid))
            {
                ring = ring.SelectMany(u => at[walls[u].A].Concat(at[walls[u].B])).Where(seen.Add).ToList();
                // Naechste zuerst; gleich weit: die Wand in derselben Flucht, dann die haeufigere Verkleidung, dann die aeltere Wand
                var best = ring.Where(u => walls[u].Part.Cladding is not null).GroupBy(u => walls[u].Part.Cladding!)
                    .OrderByDescending(c => c.Any(u => walls[u].AlongZ == start.AlongZ)).ThenByDescending(c => c.Count()).ThenBy(c => c.Min()).FirstOrDefault();
                if (best is not null) found[uid] = best.Key;
            }
        }
        return found;
    }

    /// <summary>Modellname mit Verkleidung; ohne eigenes Modell bleibt es bei <paramref name="model"/>.</summary>
    public static string Model(string model, string? cladding)
    {
        if (string.IsNullOrEmpty(cladding) || model.Length == 0) return model;
        var name = $"{model}_{cladding.Capitalize()}";
        return World.ModelLib.Exists(name) ? name : model;
    }
}
