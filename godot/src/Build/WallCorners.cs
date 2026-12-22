using System;
using System.Collections.Generic;
using System.Linq;
using Godot;

namespace SmokeSpotters.Build;

/// <summary>
/// Eckleisten an gebauten Wandecken. Waende stehen mittig auf der Zellkante und enden genau am Eckpunkt; wo zwei Waende
/// rechtwinklig zusammenstossen, fehlt darum aussen ein Quadrat von halber Wanddicke ueber die ganze Hoehe (Befund 22.12.2026:
/// dunkle Kerbe in der Ecke). Die Leiste fuellt dieses Quadrat ausserhalb beider Waende, <c>build.corner_post.width_m</c> breit
/// (halbe Wanddicke: buendig mit beiden Wandflaechen). Sie beruehrt die Wandenden nur flaechig.
/// <para>Kein Wandteil weiss, dass es an einer Ecke steht: Der Bau-Dienst rechnet die Leisten nach jeder Aenderung neu
/// (<see cref="Posts"/>, reine Funktion, im Selbsttest geprueft). Gerade Wandzuege, T- und Kreuzstoesse haben keine Kerbe.</para>
/// </summary>
public static class WallCorners
{
    /// <summary>Quader einer Leiste in Weltkoordinaten; <c>Uid</c> = eine der beiden Waende (von ihr kommt das Material).</summary>
    public readonly record struct Post(Vector3 Center, Vector3 Size, int Uid);

    /// <summary>
    /// Leisten fuer die Waende <paramref name="walls"/> (Fusspunkt auf der Kantenmitte, Hoehe). <paramref name="skip"/>: Mitte einer
    /// Leiste, die schon im Modell sitzt (Ecken der Turmkabine).
    /// </summary>
    public static List<Post> Posts(BuildGrid g, IEnumerable<(Vector3 Pos, float Height, int Uid)> walls, float width, Func<Vector3, bool>? skip = null, float topInset = 0f)
    {
        // Eckpunkt (beide Schluessel ungerade) -> Richtung (vom Eckpunkt aus) jeder Wand, die dort endet, mit Fuss und Hoehe
        var at = new Dictionary<(int X2, int Z2, int H), List<(int Dx, int Dz, float Y, float Height, int Uid)>>();
        foreach (var (pos, height, uid) in walls)
        {
            var (x2, z2, h) = g.Key(pos);
            if (!BuildGrid.IsEdge(x2, z2)) continue;
            var alongZ = (x2 & 1) != 0; // x ungerade: Kante zwischen zwei Zellen in X, die Wand laeuft entlang Z
            foreach (var s in new[] { -1, 1 })
            {
                var v = alongZ ? (x2, z2 + s, h) : (x2 + s, z2, h);
                if (!at.TryGetValue(v, out var list)) at[v] = list = new();
                list.Add(alongZ ? (0, -s, pos.Y, height, uid) : (-s, 0, pos.Y, height, uid));
            }
        }

        var posts = new List<Post>();
        foreach (var (v, list) in at)
        {
            if (!list.Any(w => w.Dx != 0) || !list.Any(w => w.Dz != 0)) continue; // keine Ecke
            var foot = list.Min(w => w.Y);
            var top = list.Min(w => w.Y + w.Height) - topInset;
            var corner = g.World(v.X2, v.Z2, v.H);
            foreach (var sx in new[] { -1, 1 })
            foreach (var sz in new[] { -1, 1 })
            {
                // Das Viertel (sx, sz) am Eckpunkt deckt eine Wand in Richtung sx (entlang X) oder sz (entlang Z).
                if (list.Any(w => (w.Dx == sx && w.Dz == 0) || (w.Dx == 0 && w.Dz == sz))) continue;
                var center = new Vector3(corner.X + sx * width / 2f, (foot + top) / 2f, corner.Z + sz * width / 2f);
                if (skip?.Invoke(center) == true) continue;
                posts.Add(new Post(center, new Vector3(width, top - foot, width), list[0].Uid));
            }
        }
        return posts;
    }
}
